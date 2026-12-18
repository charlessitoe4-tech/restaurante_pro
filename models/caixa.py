from typing import Optional
from database.db import get_connection
from models.auth import registrar_auditoria

METODOS_VALIDOS = {"dinheiro", "pos_cartao", "mpesa", "emola", "transferencia"}


def obter_turno_aberto() -> Optional[dict]:
    with get_connection() as conn:
        row = conn.execute(
            """
            SELECT t.*, u.nome AS operador
            FROM turnos_caixa t
            JOIN usuarios u ON u.id = t.usuario_id
            WHERE t.estado = 'aberto'
            ORDER BY t.id DESC LIMIT 1
            """
        ).fetchone()
        return dict(row) if row else None


def abrir_turno(usuario_id: int, fundo_inicial: float) -> tuple[bool, str, Optional[int]]:
    if fundo_inicial < 0:
        return False, "O fundo inicial não pode ser negativo.", None
    if obter_turno_aberto() is not None:
        return False, "Já existe um turno de caixa aberto.", None

    with get_connection() as conn:
        cur = conn.execute(
            "INSERT INTO turnos_caixa (usuario_id, fundo_inicial, estado) VALUES (?, ?, 'aberto')",
            (usuario_id, round(fundo_inicial, 2)),
        )
        conn.commit()
        turno_id = cur.lastrowid

    registrar_auditoria(usuario_id, "TURNO_ABERTO", f"Turno #{turno_id} | Fundo: {fundo_inicial:.2f}")
    return True, "Turno aberto com sucesso.", turno_id


def registar_pagamento(
    usuario_id: int,
    pedido_id: int,
    metodo: str,
    valor_pago: float,
) -> tuple[bool, str, float]:
    metodo_limpo = (metodo or "").strip().lower()
    if metodo_limpo not in METODOS_VALIDOS:
        return False, "Método de pagamento inválido.", 0.0
    if valor_pago <= 0:
        return False, "O valor pago deve ser maior que zero.", 0.0

    turno = obter_turno_aberto()
    if not turno:
        return False, "Abra um turno de caixa antes de registar pagamentos.", 0.0

    with get_connection() as conn:
        pedido = conn.execute("SELECT id, mesa_id, total, estado FROM pedidos WHERE id = ?", (pedido_id,)).fetchone()
        if not pedido:
            return False, "Pedido não encontrado.", 0.0
        if pedido["estado"] in {"pago", "cancelado"}:
            return False, "Pedido já está encerrado.", 0.0

        total_pedido = float(pedido["total"])
        if metodo_limpo != "dinheiro" and valor_pago < total_pedido:
            return False, "Pagamentos digitais/POS não podem ser inferiores ao total do pedido.", 0.0
        if metodo_limpo == "dinheiro" and valor_pago < total_pedido:
            return False, "Valor em dinheiro insuficiente para fechar o pedido.", 0.0

        troco = round(valor_pago - total_pedido, 2) if metodo_limpo == "dinheiro" else 0.0

        conn.execute(
            """
            INSERT INTO pagamentos (pedido_id, turno_id, metodo, valor_pago, troco)
            VALUES (?, ?, ?, ?, ?)
            """,
            (pedido_id, turno["id"], metodo_limpo, round(valor_pago, 2), troco),
        )
        conn.execute(
            """
            UPDATE pedidos
            SET estado = 'pago', fechado_em = datetime('now', 'localtime')
            WHERE id = ?
            """,
            (pedido_id,),
        )
        if pedido["mesa_id"]:
            conn.execute("UPDATE mesas SET estado = 'limpeza' WHERE id = ?", (pedido["mesa_id"],))
        conn.commit()

    registrar_auditoria(
        usuario_id,
        "PAGAMENTO_REGISTADO",
        f"Pedido #{pedido_id} | {metodo_limpo} | Pago: {valor_pago:.2f} | Troco: {troco:.2f}",
    )
    return True, "Pagamento concluído.", troco


def fechar_turno(usuario_id: int, total_contado: float) -> tuple[bool, str, Optional[dict]]:
    if total_contado < 0:
        return False, "O valor contado não pode ser negativo.", None

    turno = obter_turno_aberto()
    if not turno:
        return False, "Não há nenhum turno aberto para fechar.", None

    with get_connection() as conn:
        entradas = conn.execute(
            """
            SELECT COALESCE(SUM(valor_pago - troco), 0) AS liquido
            FROM pagamentos
            WHERE turno_id = ?
            """,
            (turno["id"],),
        ).fetchone()["liquido"]

        total_esperado = round(float(turno["fundo_inicial"]) + float(entradas), 2)
        diferenca = round(float(total_contado) - total_esperado, 2)

        conn.execute(
            """
            UPDATE turnos_caixa
            SET fechado_em = datetime('now', 'localtime'),
                total_esperado = ?,
                total_contado = ?,
                diferenca = ?,
                estado = 'fechado'
            WHERE id = ?
            """,
            (total_esperado, round(total_contado, 2), diferenca, turno["id"]),
        )
        conn.commit()

    resumo = {
        "turno_id": turno["id"],
        "fundo_inicial": float(turno["fundo_inicial"]),
        "entradas_liquidas": float(entradas),
        "total_esperado": total_esperado,
        "total_contado": round(total_contado, 2),
        "diferenca": diferenca,
    }
    registrar_auditoria(
        usuario_id,
        "TURNO_FECHADO",
        f"Turno #{turno['id']} | Esperado: {total_esperado:.2f} | Contado: {total_contado:.2f} | Dif: {diferenca:.2f}",
    )
    return True, "Turno fechado com sucesso.", resumo