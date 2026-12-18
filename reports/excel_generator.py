from datetime import datetime
from pathlib import Path
import pandas as pd

from database.db import BASE_DIR, get_connection

OUTPUT_DIR = BASE_DIR / "reports" / "output"


def exportar_relatorio_excel(data_inicio: str, data_fim: str) -> Path:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    nome_arq = f"relatorio_restaurante_{data_inicio}_a_{data_fim}_{datetime.now().strftime('%H%M%S')}.xlsx"
    caminho = OUTPUT_DIR / nome_arq

    with get_connection() as conn:
        df_pag = pd.read_sql_query(
            """
            SELECT id, pedido_id, metodo, valor_pago, troco, (valor_pago - troco) AS liquido, pago_em
            FROM pagamentos
            WHERE date(pago_em) BETWEEN ? AND ?
            ORDER BY pago_em DESC
            """,
            conn,
            params=(data_inicio, data_fim),
        )
        df_res = pd.read_sql_query(
            """
            SELECT r.id, r.nome_cliente, r.telefone, m.numero AS mesa, r.data_reserva, r.hora_inicio, r.num_pessoas, r.estado
            FROM reservas r JOIN mesas m ON m.id = r.mesa_id
            WHERE r.data_reserva BETWEEN ? AND ?
            ORDER BY r.data_reserva DESC, r.hora_inicio DESC
            """,
            conn,
            params=(data_inicio, data_fim),
        )
        df_stk = pd.read_sql_query(
            "SELECT id, nome, unidade, stock_atual, stock_minimo, custo_unitario FROM ingredientes ORDER BY nome",
            conn,
        )

    with pd.ExcelWriter(caminho, engine="openpyxl") as writer:
        df_pag.to_excel(writer, sheet_name="Pagamentos", index=False)
        df_res.to_excel(writer, sheet_name="Reservas", index=False)
        df_stk.to_excel(writer, sheet_name="Stock", index=False)

    return caminho