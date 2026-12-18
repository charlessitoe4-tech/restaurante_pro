import traceback
import customtkinter as ctk
from models.auth import SessaoUsuario
from views.dashboard_view import DashboardView
from views.mesas_view import MesasView
from views.reservas_view import ReservasView
from views.pos_view import PosView
from views.cozinha_view import CozinhaView
from views.menu_stock_view import MenuStockView
from views.relatorios_view import RelatoriosView


class MainWindow(ctk.CTkFrame):
    def __init__(self, master, sessao: SessaoUsuario, on_logout):
        super().__init__(master, fg_color="#14161F")
        self.sessao = sessao
        self.on_logout = on_logout
        self.botoes_nav = {}
        self.contexto_nav = {}

        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        sidebar = ctk.CTkFrame(self, fg_color="#1B1F2C", width=230, corner_radius=0)
        sidebar.grid(row=0, column=0, sticky="nsew")
        sidebar.grid_propagate(False)

        ctk.CTkLabel(
            sidebar,
            text="RESTAURANTE PRO",
            font=ctk.CTkFont(size=18, weight="bold"),
            text_color="#F59E0B",
        ).pack(pady=(24, 2))

        ctk.CTkLabel(
            sidebar,
            text=f"{sessao.nome} · {sessao.perfil.upper()}",
            font=ctk.CTkFont(size=11),
            text_color="#94A3B8",
        ).pack(pady=(0, 20))

        modulos = [
            ("dashboard", "Dashboard", DashboardView),
            ("mesas", "Mesas", MesasView),
            ("pos", "Pedidos / Caixa", PosView),
            ("cozinha", "Cozinha (KDS)", CozinhaView),
            ("reservas", "Reservas", ReservasView),
            ("menu_stock", "Menu & Stock", MenuStockView),
            ("relatorios", "Relatórios", RelatoriosView),
        ]

        for chave, titulo, view_cls in modulos:
            if not sessao.pode(chave):
                continue
            btn = ctk.CTkButton(
                sidebar,
                text=titulo,
                anchor="w",
                height=38,
                fg_color="transparent",
                hover_color="#282E42",
                text_color="#E2E8F0",
                command=lambda k=chave: self.mostrar_view(k),
            )
            btn.pack(fill="x", padx=14, pady=4)
            self.botoes_nav[chave] = (btn, view_cls)

        ctk.CTkButton(
            sidebar,
            text="Terminar Sessão",
            fg_color="#3B1D24",
            hover_color="#5A2632",
            text_color="#FCA5A5",
            command=self.on_logout,
        ).pack(side="bottom", fill="x", padx=14, pady=18)

        self.content = ctk.CTkFrame(self, fg_color="#14161F", corner_radius=0)
        self.content.grid(row=0, column=1, sticky="nsew", padx=18, pady=18)
        self.content.grid_columnconfigure(0, weight=1)
        self.content.grid_rowconfigure(0, weight=1)

        primeira = next(iter(self.botoes_nav.keys()), None)
        if primeira:
            self.mostrar_view(primeira)

    def mostrar_view(self, chave: str, contexto: dict | None = None) -> None:
        if chave not in self.botoes_nav:
            return
        if contexto is not None:
            self.contexto_nav[chave] = contexto

        for widget in self.content.winfo_children():
            widget.destroy()

        for k, (btn, _cls) in self.botoes_nav.items():
            btn.configure(
                fg_color="#F59E0B" if k == chave else "transparent",
                text_color="#111827" if k == chave else "#E2E8F0",
            )

        _btn, view_cls = self.botoes_nav[chave]
        ctx = self.contexto_nav.get(chave, {})
        try:
            view = view_cls(self.content, sessao=self.sessao, navegar=self.mostrar_view, contexto=ctx)
            view.grid(row=0, column=0, sticky="nsew")
        except Exception as exc:
            erro_box = ctk.CTkFrame(self.content, fg_color="#1E2230", corner_radius=12)
            erro_box.grid(row=0, column=0, sticky="nsew")
            ctk.CTkLabel(
                erro_box,
                text=f"Erro ao abrir '{chave}': {exc}",
                text_color="#F87171",
                font=ctk.CTkFont(size=15, weight="bold"),
                wraplength=760,
            ).pack(anchor="w", padx=20, pady=(20, 8))
            ctk.CTkLabel(
                erro_box,
                text=traceback.format_exc(),
                text_color="#CBD5E1",
                justify="left",
                wraplength=760,
            ).pack(anchor="w", padx=20, pady=(0, 20))