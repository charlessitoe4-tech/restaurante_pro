import customtkinter as ctk
from models.auth import autenticar, SessaoUsuario


class LoginView(ctk.CTkFrame):
    def __init__(self, master, on_login_success):
        super().__init__(master, fg_color="#14161F")
        self.on_login_success = on_login_success

        card = ctk.CTkFrame(self, fg_color="#1E2230", corner_radius=16, width=400)
        card.place(relx=0.5, rely=0.5, anchor="center")

        ctk.CTkLabel(
            card,
            text="Restaurante PRO",
            font=ctk.CTkFont(size=26, weight="bold"),
            text_color="#F8FAFC",
        ).pack(pady=(32, 4))

        ctk.CTkLabel(
            card,
            text="Gestão de Salão, Reservas e Caixa",
            font=ctk.CTkFont(size=13),
            text_color="#94A3B8",
        ).pack(pady=(0, 24))

        self.entry_user = ctk.CTkEntry(
            card, placeholder_text="Utilizador (ex.: admin)", width=320, height=40
        )
        self.entry_user.pack(pady=(0, 12))
        self.entry_user.insert(0, "admin")

        self.entry_pass = ctk.CTkEntry(
            card, placeholder_text="Senha", show="*", width=320, height=40
        )
        self.entry_pass.pack(pady=(0, 8))
        self.entry_pass.bind("<Return>", lambda _e: self._entrar())

        self.lbl_erro = ctk.CTkLabel(
            card, text="", font=ctk.CTkFont(size=12), text_color="#F87171", wraplength=320
        )
        self.lbl_erro.pack(pady=(4, 10))

        ctk.CTkButton(
            card,
            text="Entrar",
            width=320,
            height=42,
            fg_color="#F59E0B",
            hover_color="#D97706",
            text_color="#111827",
            font=ctk.CTkFont(weight="bold"),
            command=self._entrar,
        ).pack(pady=(0, 28))

    def _entrar(self) -> None:
        ok, msg, sessao = autenticar(self.entry_user.get(), self.entry_pass.get())
        if not ok or not isinstance(sessao, SessaoUsuario):
            self.lbl_erro.configure(text=msg)
            return
        self.lbl_erro.configure(text="")
        self.on_login_success(sessao)