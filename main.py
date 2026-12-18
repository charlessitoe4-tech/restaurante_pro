import customtkinter as ctk
from database.db import init_db
from database.seed import seed
from views.theme import guardar_tema, obter_tema_atual
from views.login_view import LoginView
from views.main_window import MainWindow


class RestauranteApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("Restaurante PRO — Gestão Desktop")
        self.geometry("1200x740")
        guardar_tema(obter_tema_atual())

        init_db()
        seed()
        self._atual = None
        self._mostrar_login()

    def _limpar(self):
        if self._atual is not None:
            self._atual.destroy()
            self._atual = None

    def _mostrar_login(self):
        self._limpar()
        self._atual = LoginView(self, on_login_success=self._mostrar_principal)
        self._atual.pack(fill="both", expand=True)

    def _mostrar_principal(self, sessao):
        self._limpar()
        self._atual = MainWindow(self, sessao=sessao, on_logout=self._mostrar_login)
        self._atual.pack(fill="both", expand=True)


if __name__ == "__main__":
    app = RestauranteApp()
    app.mainloop()