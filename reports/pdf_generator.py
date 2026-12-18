from datetime import datetime
from pathlib import Path
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from database.db import BASE_DIR, get_connection

OUTPUT_DIR = BASE_DIR / "reports" / "output"


def gerar_relatorio_vendas_pdf(data_inicio: str, data_fim: str) -> Path:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    nome_arq = f"relatorio_vendas_{data_inicio}_a_{data_fim}_{datetime.now().strftime('%H%M%S')}.pdf"
    caminho = OUTPUT_DIR / nome_arq

    with get_connection() as conn:
        pagamentos = conn.execute(
            """
            SELECT p.id, p.pedido_id, p.metodo, p.valor_pago, p.troco, p.pago_em
            FROM pagamentos p
            WHERE date(p.pago_em) BETWEEN ? AND ?
            ORDER BY p.pago_em DESC
            """,
            (data_inicio, data_fim),
        ).fetchall()

    total_liquido = sum(float(r["valor_pago"]) - float(r["troco"]) for r in pagamentos)

    c = canvas.Canvas(str(caminho), pagesize=A4)
    _largura, altura = A4

    y = altura - 50
    c.setFont("Helvetica-Bold", 16)
    c.drawString(45, y, "RESTAURANTE PRO — RELATÓRIO DE VENDAS E CAIXA")
    y -= 24

    c.setFont("Helvetica", 10)
    c.drawString(45, y, f"Período: {data_inicio} a {data_fim}   |   Gerado em: {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    y -= 18
    c.drawString(45, y, f"Total de pagamentos: {len(pagamentos)}   |   Receita líquida: {total_liquido:.2f} MT")
    y -= 26

    c.setFont("Helvetica-Bold", 10)
    c.drawString(45, y, "Pag.")
    c.drawString(95, y, "Pedido")
    c.drawString(155, y, "Método")
    c.drawString(260, y, "Pago (MT)")
    c.drawString(340, y, "Troco")
    c.drawString(405, y, "Data/Hora")
    y -= 14
    c.line(45, y, 550, y)
    y -= 16

    c.setFont("Helvetica", 9)
    for r in pagamentos:
        if y < 70:
            c.showPage()
            y = altura - 50
            c.setFont("Helvetica", 9)
        c.drawString(45, y, str(r["id"]))
        c.drawString(95, y, f"#{r['pedido_id']}")
        c.drawString(155, y, r["metodo"])
        c.drawRightString(325, y, f"{float(r['valor_pago']):.2f}")
        c.drawRightString(390, y, f"{float(r['troco']):.2f}")
        c.drawString(405, y, str(r["pago_em"])[:16])
        y -= 15

    c.save()
    return caminho