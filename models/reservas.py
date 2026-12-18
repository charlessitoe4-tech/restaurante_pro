from datetime import datetime, timedelta
import re
from typing import Optional

from database.db import get_connection
from models.auth import registrar_auditoria

TELEFONE_RE = re.compile(r"^(?:\+?258)?\s?8[2-7]\d{7}$")
ESTADOS_ATIVOS = ("pendente", "confirmada", "checkin")


def _validar_telefone(telefone: str) -> tuple[bool, str]:
    limpo = re.sub(r"[\s\-()]", "", telefone or "")
    if not TELEFONE_RE.match(limpo):
        return False, "Telefone inválido. Use o formato moçambicano (ex.: 841234567 ou +258841234567)."
    return True, limpo


def _parse_inicio(data_str: str, hora_str: str) -> tuple[bool, str, Optional[datetime]]:
    try:
        dt = datetime.strptime(f"{data_str.strip()} {hora_str.strip()}", "%Y-%m-%d %H:%M")
        return True, "", dt
    except ValueError:
        return False, "Data ou hora inválida. Use AAAA-MM-DD e HH:MM (ex.: 2026-12-20 19:30).", None


def criar_reserva(
    usuario_id: int,
    nome_cliente: str,
    telefone: str,
    mesa_id: int,
    data_reserva: str,
    hora_inicio: str,
    num_pessoas: int,
    duracao_min: int = 90,
    observacoes: str = "",
) -> tuple[bool, str, Optional[int]]:
    nome_limpo = (nome_cliente or "").strip()
    if len(nome_limpo) < 2:
        return False, "Informe o nome do cliente.", None

    ok_tel, tel_ou_erro = _validar_telefone(telefone)
    if not ok_tel:
        return False, tel_ou_erro, None

    if num_pessoas <= 0:
        return False, "O número de pessoas deve ser maior que zero.", None

    if duracao_min < 30:
        return False, "A duração mínima da reserva é de 30 minutos.", None

    ok_dt, msg_dt, inicio_dt = _parse_inicio(data_reserva, hora_inicio)
    if not ok_dt or inicio_dt is None:
        return False, msg_dt, None

    if inicio_dt < datetime.now() - timedelta(minutes=5):
        return False, "Não é permitido criar reservas no passado.", None

    fim_dt = inicio_dt + timedelta(minutes=duracao_min)

    with get_connection() as conn:
        mesa = conn.execute(
            "SELECT id, numero, capacidade, estado FROM mesas WHERE id = ?",
            (mesa_id,),
        ).fetchone()
        if not mesa:
            return False, "Mesa não encontrada.", None

        if num_pessoas > mesa["capacidade"]:
            return (
                False,
                f"A Mesa {mesa['numero']} comporta no máximo {mesa['capacidade']} pessoas.",
                None,
            )

        # Verifica conflito de horários na mesma mesa
        reservas_dia = conn.execute(
            """
            SELECT id, hora_inicio, duracao_min
            FROM reservas
            WHERE mesa_id = ? AND data_reserva = ? AND estado IN ('pendente', 'confirmada', 'checkin')
            """,
            (mesa_id, inicio_dt.strftime("%Y-%m-%d")),
        ).fetchall()

        for r in reservas_dia:
            r_ini = datetime.strptime(f"{data_reserva.strip()} {r['hora_inicio']}", "%Y-%m-%d %H:%M")
            r_fim = r_ini + timedelta(minutes=r["duracao_min"])
            if inicio_dt < r_fim and fim_dt > r_ini:
                return (
                    False,
                    f"Conflito de horário na Mesa {mesa['numero']} (já reservada às {r['hora_inicio']}).",
                    None,
                )

        cur = conn.execute(
            """
            INSERT INTO reservas (
                nome_cliente, telefone, mesa_id, data_reserva, hora_inicio,
                duracao_min, num_pessoas, estado, observacoes
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, 'confirmada', ?)
            """,
            (
                nome_limpo,
                tel_ou_erro,
                mesa_id,
                inicio_dt.strftime("%Y-%m-%d"),
                inicio_dt.strftime("%H:%M"),
                duracao_min,
                num_pessoas,
                (observacoes or "").strip(),
            ),
        )

        # Se a reserva for para hoje e a mesa estiver livre, marca como reservada
        if inicio_dt.date() == datetime.now().date() and mesa["estado"] == "livre":
            conn.execute("UPDATE mesas SET estado = 'reservada' WHERE id = ?", (mesa_id,))

        conn.commit()
        reserva_id = cur.lastrowid

    registrar_auditoria(
        usuario_id,
        "RESERVA_CRIADA",
        f"Reserva #{reserva_id} para {nome_limpo} na Mesa {mesa['numero']} ({data_reserva} {hora_inicio})",
    )
    return True, "Reserva confirmada com sucesso.", reserva_id


def alterar_estado_reserva(usuario_id: int, reserva_id: int, novo_estado: str) -> tuple[bool, str]:
    estados_validos = {"pendente", "confirmada", "checkin", "concluida", "cancelada", "no_show"}
    if novo_estado not in estados_validos:
        return False, "Estado de reserva inválido."

    with get_connection() as conn:
        reserva = conn.execute("SELECT * FROM reservas WHERE id = ?", (reserva_id,)).fetchone()
        if not reserva:
            return False, "Reserva não encontrada."

        conn.execute("UPDATE reservas SET estado = ? WHERE id = ?", (novo_estado, reserva_id))

        if novo_estado == "checkin":
            conn.execute("UPDATE mesas SET estado = 'ocupada' WHERE id = ?", (reserva["mesa_id"],))
        elif novo_estado in {"cancelada", "no_show", "concluida"}:
            outras_ativas = conn.execute(
                """
                SELECT COUNT(*) AS total FROM reservas
                WHERE mesa_id = ? AND data_reserva = ? AND id != ?
                  AND estado IN ('pendente', 'confirmada', 'checkin')
                """,
                (reserva["mesa_id"], reserva["data_reserva"], reserva_id),
            ).fetchone()["total"]
            if outras_ativas == 0:
                conn.execute(
                    "UPDATE mesas SET estado = 'livre' WHERE id = ? AND estado = 'reservada'",
                    (reserva["mesa_id"],),
                )
        conn.commit()

    registrar_auditoria(usuario_id, "RESERVA_ESTADO", f"Reserva #{reserva_id} -> {novo_estado}")
    return True, f"Estado atualizado para '{novo_estado}'."