import re
from typing import Optional
from database.db import get_connection
from models.auth import registrar_auditoria

TAXA_SERVICO_PADRAO = 0.05  # 5%
IVA_PADRAO = 0.16           # 16%
TELEFONE_RE = re.compile(r"^(?:\+?258)?\s?8[2-7]\d{7}$")


def abrir_pedido(
    usuario_id: int,
    mesa_id: Optional[int],
    tipo: str = "mesa",
    cliente_nome: str = "",
    telefone_entrega: str = "",
    endereco_entrega: str = "",
    taxa_entrega: float = 0.0,
) -> tuple[bool, str, Optional[int]]:
    if tipo not in {"mesa", "takeaway", "delivery"}:
        return False, "Tipo de pedido inválido.", None

    if tipo == "mesa":
        if not mesa_id:
            return False, "Selecione uma mesa válida para pedidos de mesa.", None
    else:
        # Garante que takeaway/delivery nunca fiquem associados a uma mesa
        mesa_id = None

    nome_limpo = (cliente_nome or "").strip()
    tel_limpo = re.sub(r"[\s\-()]", "", telefone_entrega or "")
    morada_limpa = (endereco_entrega or "").strip()

    if taxa_entrega < 0:
        return False, "A taxa de entrega não pode ser negativa.", None

    if tipo == "delivery":
        if len(nome_limpo) < 2:
            return False, "Informe o nome do cliente para delivery.", None
        if not TELEFONE_RE.match(tel_limpo):
            return False, "Telefone de delivery inválido (ex.: 841234567).", None
        if len(morada_limpa) < 5:
            return False, "Informe a morada completa para delivery.", None

    with get_connection() as conn:
        if tipo == "mesa":
            mesa = conn.execute("SELECT id, numero FROM mesas WHERE id = ?", (mesa_id,)).fetchone()
            if not mesa:
                return False, "A mesa selecionada não existe.", None

        turno = conn.execute(
            "SELECT id FROM turnos_caixa WHERE estado = 'aberto' ORDER BY id DESC LIMIT 1"
        ).fetchone()
        turno_id = turno["id"] if turno else None

        if mesa_id:
            pedido_existente = conn.execute(
                """
                SELECT id FROM pedidos
                WHERE mesa_id = ? AND tipo = 'mesa'
                  AND estado IN ('aberto', 'em_preparo', 'pronto', 'entregue')
                ORDER BY id DESC LIMIT 1
                """,
                (mesa_id,),
            ).fetchone()
            if pedido_existente:
                conn.execute("UPDATE mesas SET estado = 'ocupada' WHERE id = ?", (mesa_id,))
                conn.commit()
                return True, "Pedido já aberto para esta mesa.", pedido_existente["id"]

        cur = conn.execute(
            """
            INSERT INTO pedidos (
                mesa_id, usuario_id, turno_id, tipo,
                cliente_nome, telefone_entrega, endereco_entrega, taxa_entrega, estado
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'aberto')
            """,
            (
                mesa_id,
                usuario_id,
                turno_id,
                tipo,
                nome_limpo or None,
                tel_limpo or None,
                morada_limpa or None,
                round(float(taxa_entrega), 2) if tipo == "delivery" else 0.0,
            ),
        )
        if mesa_id:
            conn.execute("UPDATE mesas SET estado = 'ocupada' WHERE id = ?", (mesa_id,))
        conn.commit()
        pedido_id = cur.lastrowid

    registrar_auditoria(
        usuario_id,
        "PEDIDO_ABERTO",
        f"Pedido #{pedido_id} (mesa={mesa_id}, tipo={tipo}, destino={morada_limpa or '-'})",
    )
    return True, "Pedido aberto.", pedido_id


def obter_pedidos_abertos_por_mesa(mesa_id: int) -> list[dict]:
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT id, mesa_id, estado, subtotal, desconto, taxa_servico, iva, total, criado_em
            FROM pedidos
            WHERE mesa_id = ? AND tipo = 'mesa'
              AND estado IN ('aberto', 'em_preparo', 'pronto', 'entregue')
            ORDER BY id ASC
            """,
            (mesa_id,),
        ).fetchall()
    return [dict(r) for r in rows]


def total_aberto_mesa(mesa_id: int) -> tuple[int, float]:
    with get_connection() as conn:
        row = conn.execute(
            """
            SELECT COUNT(*) AS qtd, COALESCE(SUM(total), 0) AS total
            FROM pedidos
            WHERE mesa_id = ? AND tipo = 'mesa'
              AND estado IN ('aberto', 'em_preparo', 'pronto', 'entregue')
            """,
            (mesa_id,),
        ).fetchone()
    return int(row["qtd"]), float(row["total"])


def adicionar_item_pedido(
    usuario_id: int,
    pedido_id: int,
    prato_id: int,
    quantidade: int,
    observacao: str = "",
    aplicar_iva: bool = True,
    aplicar_servico: bool = True,
) -> tuple[bool, str]:
    if quantidade <= 0:
        return False, "A quantidade deve ser maior que zero."

    with get_connection() as conn:
        pedido = conn.execute(
            "SELECT id, tipo, mesa_id, estado, desconto FROM pedidos WHERE id = ?", (pedido_id,)
        ).fetchone()
        if not pedido or pedido["estado"] in {"pago", "cancelado"}:
            return False, "Pedido inexistente ou já encerrado."

        if pedido["tipo"] == "mesa" and not pedido["mesa_id"]:
            return False, "Pedido de mesa sem mesa associada. Reabra o pedido pela mesa."

        prato = conn.execute(
            "SELECT id, nome, preco, disponivel FROM pratos WHERE id = ?",
            (prato_id,),
        ).fetchone()
        if not prato or not prato["disponivel"]:
            return False, "Prato indisponível no cardápio."

        receita = conn.execute(
            """
            SELECT ft.ingrediente_id, ft.quantidade AS qtd_receita, i.nome, i.stock_atual, i.unidade
            FROM ficha_tecnica ft
            JOIN ingredientes i ON i.id = ft.ingrediente_id
            WHERE ft.prato_id = ?
            """,
            (prato_id,),
        ).fetchall()

        for item in receita:
            necessario = item["qtd_receita"] * quantidade
            if item["stock_atual"] < necessario:
                return (
                    False,
                    f"Stock insuficiente de {item['nome']} (precisa {necessario:.2f} {item['unidade']}, tem {item['stock_atual']:.2f}).",
                )

        conn.execute(
            """
            INSERT INTO itens_pedido (pedido_id, prato_id, quantidade, preco_unitario, observacao)
            VALUES (?, ?, ?, ?, ?)
            """,
            (pedido_id, prato_id, quantidade, prato["preco"], (observacao or "").strip()),
        )

        for item in receita:
            conn.execute(
                "UPDATE ingredientes SET stock_atual = stock_atual - ? WHERE id = ?",
                (item["qtd_receita"] * quantidade, item["ingrediente_id"]),
            )

        recalcular_totais_pedido(conn, pedido_id, aplicar_iva=aplicar_iva, aplicar_servico=aplicar_servico)
        conn.commit()

    registrar_auditoria(usuario_id, "ITEM_ADICIONADO", f"Pedido #{pedido_id}: {quantidade}x {prato['nome']}")
    return True, "Item adicionado ao pedido."


def recalcular_totais_pedido(conn, pedido_id: int, aplicar_iva: bool = True, aplicar_servico: bool = True) -> None:
    subtotal = conn.execute(
        """
        SELECT COALESCE(SUM(quantidade * preco_unitario), 0) AS total
        FROM itens_pedido
        WHERE pedido_id = ? AND estado_cozinha != 'cancelado'
        """,
        (pedido_id,),
    ).fetchone()["total"]

    pedido = conn.execute("SELECT desconto, taxa_entrega FROM pedidos WHERE id = ?", (pedido_id,)).fetchone()
    desconto = min(float(pedido["desconto"] or 0.0), float(subtotal))
    taxa_entrega = float(pedido["taxa_entrega"] or 0.0)
    base = max(float(subtotal) - desconto, 0.0)
    taxa_servico = round(base * TAXA_SERVICO_PADRAO, 2) if aplicar_servico else 0.0
    iva = round((base + taxa_servico) * IVA_PADRAO, 2) if aplicar_iva else 0.0
    total = round(base + taxa_servico + iva + taxa_entrega, 2)

    conn.execute(
        """
        UPDATE pedidos
        SET subtotal = ?, taxa_servico = ?, iva = ?, total = ?
        WHERE id = ?
        """,
        (subtotal, taxa_servico, iva, total, pedido_id),
    )


def cancelar_pedido(usuario_id: int, perfil_usuario: str, pedido_id: int, motivo: str) -> tuple[bool, str]:
    if perfil_usuario != "admin":
        return False, "Apenas o Administrador pode cancelar pedidos."
    motivo_limpo = (motivo or "").strip()
    if len(motivo_limpo) < 5:
        return False, "Informe um motivo detalhado para o cancelamento."

    with get_connection() as conn:
        pedido = conn.execute("SELECT mesa_id, estado FROM pedidos WHERE id = ?", (pedido_id,)).fetchone()
        if not pedido:
            return False, "Pedido não encontrado."
        if pedido["estado"] == "pago":
            return False, "Não é possível cancelar um pedido já pago."

        conn.execute(
            """
            UPDATE pedidos
            SET estado = 'cancelado', motivo_cancelamento = ?, fechado_em = datetime('now', 'localtime')
            WHERE id = ?
            """,
            (motivo_limpo, pedido_id),
        )
        conn.execute(
            "UPDATE itens_pedido SET estado_cozinha = 'cancelado' WHERE pedido_id = ?",
            (pedido_id,),
        )
        if pedido["mesa_id"]:
            restantes = conn.execute(
                """
                SELECT COUNT(*) AS c FROM pedidos
                WHERE mesa_id = ? AND id != ? AND estado IN ('aberto', 'em_preparo', 'pronto', 'entregue')
                """,
                (pedido["mesa_id"], pedido_id),
            ).fetchone()["c"]
            if restantes == 0:
                conn.execute("UPDATE mesas SET estado = 'livre' WHERE id = ?", (pedido["mesa_id"],))
        conn.commit()

    registrar_auditoria(usuario_id, "PEDIDO_CANCELADO", f"Pedido #{pedido_id} | Motivo: {motivo_limpo}")
    return True, "Pedido cancelado."