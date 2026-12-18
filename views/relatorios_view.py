from datetime import datetime
import os
import customtkinter as ctk

from reports.pdf_generator import gerar_relatorio_vendas_pdf, OUTPUT_DIR as PDF_DIR
from reports.excel_generator import exportar_relatorio_excel


class RelatoriosView(ctk.CTkFrame):
    def __init__(self, master, sessao, navegar, contexto=None):
        super().__init__(master, fg_color="transparent")
        self.sessao = sessao
        self.navegar = navegar
        self.contexto = contexto or {}

        ctk.CTkLabel(self, text="Relatórios PDF & Excel", font=ctk.CTkFont(size=22, weight="bold")).pack(
            anchor="w", pady=(0, 14)
        )

        card = ctk.CTkFrame(self, fg_color="#1E2230", corner_radius=12)
        card.pack(fill="x", pady=(0, 12))

        hoje = datetime.now().strftime("%Y-%m-%d")
        self.entry_ini = ctk.CTkEntry(card, width=130)
        self.entry_ini.insert(0, hoje)
        self.entry_ini.pack(side="left", padx=(14, 6), pady=16)

        self.entry_fim = ctk.CTkEntry(card, width=130)
        self.entry_fim.insert(0, hoje)
        self.entry_fim.pack(side="left", padx=6)

        ctk.CTkButton(
            card, text="Gerar PDF", fg_color="#F59E0B", text_color="#111827", command=self._gerar_pdf
        ).pack(side="left", padx=8)

        ctk.CTkButton(
            card,
            text="Exportar Excel (.xlsx)",
            fg_color="#10B981",
            text_color="#111827",
            command=self._gerar_excel,
        ).pack(side="left", padx=4)

        ctk.CTkButton(card, text="Abrir Pasta", fg_color="#334155", command=self._abrir_pasta).pack(
            side="right", padx=14
        )

        self.lbl_status = ctk.CTkLabel(
            self, text="", text_color="#34D399", wraplength=820, justify="left"
        )
        self.lbl_status.pack(anchor="w", padx=4)

    def _gerar_pdf(self) -> None:
        try:
            caminho = gerar_relatorio_vendas_pdf(self.entry_ini.get().strip(), self.entry_fim.get().strip())
            self.lbl_status.configure(text=f"PDF gerado em: {caminho}", text_color="#34D399")
        except Exception as exc:
            self.lbl_status.configure(text=f"Erro ao gerar PDF: {exc}", text_color="#F87171")

    def _gerar_excel(self) -> None:
        try:
            caminho = exportar_relatorio_excel(self.entry_ini.get().strip(), self.entry_fim.get().strip())
            self.lbl_status.configure(text=f"Excel gerado em: {caminho}", text_color="#34D399")
        except Exception as exc:
            self.lbl_status.configure(text=f"Erro ao exportar Excel: {exc}", text_color="#F87171")

    def _abrir_pasta(self) -> None:
        PDF_DIR.mkdir(parents=True, exist_ok=True)
        os.startfile(str(PDF_DIR))