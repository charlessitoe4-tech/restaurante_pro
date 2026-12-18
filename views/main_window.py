import traceback
import customtkinter as ctk
from models.auth import SessaoUsuario
from views.theme import cores_tema, guardar_tema, obter_tema_atual
from views.dashboard_view import DashboardView
from views.mesas_view import MesasView
from views.reservas_view import ReservasView
from views.pos_view import PosView
from views.cozinha_view import CozinhaView
from views.menu_stock_view import MenuStockView
from views.relatorios_view import RelatoriosView


class MainWindow(ctk.CTkFrame):
    def __init__(self, master, sessao: SessaoUsuario, on_logout):
        self.tema_atual = obter_tema_atual()
        guardar_tema(self.tema_atual)
        paleta = cores_tema(self.tema_atual)

        super().__init__(master, fg_color=paleta["bg_app"])
        self.sessao = sessao
        self.on_logout = on_logout
        self.botoes_nav = {}
        self.contexto_nav = {}
        self.modulo_ativo = None

        self._montar_layout()

    def _montar_layout(self) -> None:
        for w in self.winfo_children():
            w.destroy()
        self.botoes_nav.clear()

        paleta = cores_tema(self.tema_atual)
        self.configure(fg_color=paleta["bg_app"])

        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        sidebar = ctk.CTkFrame(self, fg_color=paleta["bg_sidebar"], width=230, corner_radius=0)
        sidebar.grid(row=0, column=0, sticky="nsew")
        sidebar.grid_propagate(False)

        ctk.CTkLabel(
            sidebar,
            text="RESTAURANTE PRO",
            font=ctk.CTkFont(size=18, weight="bold"),
            text_color=paleta["accent"],
        ).pack(pady=(24, 2))

        ctk.CTkLabel(
            sidebar,
            text=f"{self.sessao.nome} · {self.sessao.perfil.upper()}",
            font=ctk.CTkFont(size=11),
            text_color=paleta["text_muted"],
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
            if not self.sessao.pode(chave):
                continue
            btn = ctk.CTkButton(
                sidebar,
                text=titulo,
                anchor="w",
                height=38,
                fg_color="transparent",
                hover_color=paleta["hover_nav"],
                text_color=paleta["text_main"],
                command=lambda k=chave: self.mostrar_view(k),
            )
            btn.pack(fill="x", padx=14, pady=4)
            self.botoes_nav[chave] = (btn, view_cls)

        # Rodapé da sidebar: Terminar Sessão + Alternar Tema
        rodape = ctk.CTkFrame(sidebar, fg_color="transparent")
        rodape.pack(side="bottom", fill="x", padx=14, pady=18)

        texto_tema = "Tema Claro" if self.tema_atual == "dark" else "Tema Escuro"
        ctk.CTkButton(
            rodape,
            text=texto_tema,
            fg_color=paleta["btn_secondary"],
            hover_color=paleta["hover_nav"],
            text_color=paleta["text_title"],
            command=self._alternar_tema,
        ).pack(fill="x", pady=(0, 8))

        ctk.CTkButton(
            rodape,
            text="Terminar Sessão",
            fg_color=paleta["danger_bg"],
            hover_color=paleta["danger_hover"],
            text_color=paleta["danger_text"],
            command=self.on_logout,
        ).pack(fill="x")

        self.content = ctk.CTkFrame(self, fg_color=paleta["bg_app"], corner_radius=0)
        self.content.grid(row=0, column=1, sticky="nsew", padx=18, pady=18)
        self.content.grid_columnconfigure(0, weight=1)
        self.content.grid_rowconfigure(0, weight=1)

        alvo = self.modulo_ativo if self.modulo_ativo in self.botoes_nav else next(iter(self.botoes_nav.keys()), None)
        if alvo:
            self.mostrar_view(alvo)

    def _alternar_tema(self) -> None:
        self.tema_atual = "light" if self.tema_atual == "dark" else "dark"
        guardar_tema(self.tema_atual)
        self._montar_layout()

    def mostrar_view(self, chave: str, contexto: dict | None = None) -> None:
        if chave not in self.botoes_nav:
            return
        self.modulo_ativo = chave
        if contexto is not None:
            self.contexto_nav[chave] = contexto

        paleta = cores_tema(self.tema_atual)

        for widget in self.content.winfo_children():
            widget.destroy()

        for k, (btn, _cls) in self.botoes_nav.items():
            btn.configure(
                fg_color=paleta["accent"] if k == chave else "transparent",
                text_color=paleta["accent_text"] if k == chave else paleta["text_main"],
            )

        _btn, view_cls = self.botoes_nav[chave]
        ctx = self.contexto_nav.get(chave, {})
        try:
            view = view_cls(self.content, sessao=self.sessao, navegar=self.mostrar_view, contexto=ctx)
            view.grid(row=0, column=0, sticky="nsew")
        except Exception as exc:
            erro_box = ctk.CTkFrame(self.content, fg_color=paleta["bg_card"], corner_radius=12)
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
                text_color=paleta["text_main"],
                justify="left",
                wraplength=760,
            ).pack(anchor="w", padx=20, pady=(0, 20))