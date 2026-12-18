import customtkinter as ctk
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

from database.db import get_connection
from views.theme import cores_tema


class DashboardView(ctk.CTkFrame):
    def __init__(self, master, sessao, navegar, contexto=None):
        super().__init__(master, fg_color="transparent")
        self.sessao = sessao
        self.navegar = navegar
        self.contexto = contexto or {}
        paleta = cores_tema()

        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", pady=(0, 14))
        ctk.CTkLabel(
            header,
            text="Dashboard em Tempo Real",
            font=ctk.CTkFont(size=22, weight="bold"),
            text_color=paleta["text_title"],
        ).pack(side="left")

        ctk.CTkButton(
            header,
            text="+ Nova Reserva",
            fg_color=paleta["accent"],
            hover_color=paleta["accent_hover"],
            text_color=paleta["accent_text"],
            command=lambda: self.navegar("reservas"),
        ).pack(side="right", padx=(8, 0))
        ctk.CTkButton(
            header,
            text="Ver Mesas",
            fg_color=paleta["btn_secondary"],
            hover_color=paleta["hover_nav"],
            text_color=paleta["text_title"],
            command=lambda: self.navegar("mesas"),
        ).pack(side="right")

        metricas = self._carregar_metricas()

        cards_frame = ctk.CTkFrame(self, fg_color="transparent")
        cards_frame.pack(fill="x", pady=(0, 16))
        for i in range(4):
            cards_frame.grid_columnconfigure(i, weight=1)

        kpis = [
            ("Faturação Hoje", f"{metricas['faturacao_hoje']:.2f} MT", "#10B981"),
            ("Pedidos Pagos", str(metricas["pedidos_pagos"]), "#38BDF8"),
            ("Mesas Ocupadas", f"{metricas['mesas_ocupadas']}/{metricas['total_mesas']}", "#F59E0B"),
            ("Reservas Hoje", str(metricas["reservas_hoje"]), "#A78BFA"),
        ]
        for idx, (titulo, valor, cor) in enumerate(kpis):
            card = ctk.CTkFrame(cards_frame, fg_color=paleta["bg_card"], corner_radius=12)
            card.grid(row=0, column=idx, sticky="ew", padx=6)
            ctk.CTkLabel(
                card, text=titulo, text_color=paleta["text_muted"], font=ctk.CTkFont(size=12)
            ).pack(anchor="w", padx=14, pady=(12, 2))
            ctk.CTkLabel(card, text=valor, text_color=cor, font=ctk.CTkFont(size=22, weight="bold")).pack(
                anchor="w", padx=14, pady=(0, 12)
            )

        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True)
        body.grid_columnconfigure(0, weight=2)
        body.grid_columnconfigure(1, weight=1)
        body.grid_rowconfigure(0, weight=1)

        grafico_card = ctk.CTkFrame(body, fg_color=paleta["bg_card"], corner_radius=12)
        grafico_card.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        self._desenhar_grafico(grafico_card, metricas["serie_dias"], paleta)

        alertas_card = ctk.CTkFrame(body, fg_color=paleta["bg_card"], corner_radius=12)
        alertas_card.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        ctk.CTkLabel(
            alertas_card,
            text="Alertas de Stock Baixo",
            font=ctk.CTkFont(size=15, weight="bold"),
            text_color=paleta["text_title"],
        ).pack(anchor="w", padx=14, pady=(14, 8))

        if not metricas["alertas_stock"]:
            ctk.CTkLabel(alertas_card, text="Sem ruturas críticas.", text_color="#10B981").pack(
                anchor="w", padx=14
            )
        else:
            for item in metricas["alertas_stock"]:
                ctk.CTkLabel(
                    alertas_card,
                    text=f"• {item['nome']}: {item['stock_atual']:.1f} {item['unidade']} (mín. {item['stock_minimo']:.1f})",
                    text_color="#D97706",
                    wraplength=240,
                    justify="left",
                ).pack(anchor="w", padx=14, pady=3)

    def _carregar_metricas(self) -> dict:
        with get_connection() as conn:
            faturacao = conn.execute(
                """
                SELECT COALESCE(SUM(valor_pago - troco), 0) AS total
                FROM pagamentos
                WHERE date(pago_em) = date('now', 'localtime')
                """
            ).fetchone()["total"]

            pedidos_pagos = conn.execute(
                "SELECT COUNT(*) AS c FROM pedidos WHERE estado = 'pago' AND date(fechado_em) = date('now', 'localtime')"
            ).fetchone()["c"]

            total_mesas = conn.execute("SELECT COUNT(*) AS c FROM mesas").fetchone()["c"]
            mesas_ocupadas = conn.execute(
                "SELECT COUNT(*) AS c FROM mesas WHERE estado = 'ocupada'"
            ).fetchone()["c"]
            reservas_hoje = conn.execute(
                "SELECT COUNT(*) AS c FROM reservas WHERE data_reserva = date('now', 'localtime') AND estado != 'cancelada'"
            ).fetchone()["c"]

            alertas = [
                dict(r)
                for r in conn.execute(
                    "SELECT nome, unidade, stock_atual, stock_minimo FROM ingredientes WHERE stock_atual <= stock_minimo"
                ).fetchall()
            ]

            rows = conn.execute(
                """
                SELECT date(pago_em) AS dia, SUM(valor_pago - troco) AS total
                FROM pagamentos
                GROUP BY date(pago_em)
                ORDER BY dia DESC LIMIT 7
                """
            ).fetchall()

        serie = list(reversed([(r["dia"][-5:], float(r["total"])) for r in rows])) or [
            ("Hoje", float(faturacao))
        ]
        return {
            "faturacao_hoje": float(faturacao),
            "pedidos_pagos": pedidos_pagos,
            "total_mesas": total_mesas,
            "mesas_ocupadas": mesas_ocupadas,
            "reservas_hoje": reservas_hoje,
            "alertas_stock": alertas,
            "serie_dias": serie,
        }

    def _desenhar_grafico(self, parent, serie: list[tuple[str, float]], paleta: dict[str, str]) -> None:
        fig = Figure(figsize=(5, 3), dpi=100, facecolor=paleta["chart_bg"])
        ax = fig.add_subplot(111)
        ax.set_facecolor(paleta["chart_bg"])
        labels = [x[0] for x in serie]
        valores = [x[1] for x in serie]
        ax.bar(labels, valores, color=paleta["accent"], width=0.55)
        ax.set_title("Faturação Recente (MT)", color=paleta["text_title"], fontsize=11)
        ax.tick_params(colors=paleta["chart_tick"], labelsize=9)
        for spine in ax.spines.values():
            spine.set_visible(False)

        canvas = FigureCanvasTkAgg(fig, master=parent)
        canvas.draw()
        canvas.get_tk_widget().pack(fill="both", expand=True, padx=10, pady=10)