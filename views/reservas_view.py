from datetime import datetime
import customtkinter as ctk
from database.db import get_connection
from models.reservas import criar_reserva, alterar_estado_reserva


class ReservasView(ctk.CTkFrame):
    def __init__(self, master, sessao, navegar, contexto=None):
        super().__init__(master, fg_color="transparent")
        self.sessao = sessao
        self.navegar = navegar
        self.contexto = contexto or {}

        ctk.CTkLabel(self, text="Reservas de Mesas", font=ctk.CTkFont(size=22, weight="bold")).pack(
            anchor="w", pady=(0, 12)
        )

        # Formulário
        form = ctk.CTkFrame(self, fg_color="#1E2230", corner_radius=12)
        form.pack(fill="x", pady=(0, 14))

        self.nome = ctk.CTkEntry(form, placeholder_text="Nome do cliente", width=180)
        self.tel = ctk.CTkEntry(form, placeholder_text="Telefone (84...)", width=130)
        self.data = ctk.CTkEntry(form, placeholder_text="AAAA-MM-DD", width=115)
        self.data.insert(0, datetime.now().strftime("%Y-%m-%d"))
        self.hora = ctk.CTkEntry(form, placeholder_text="HH:MM", width=85)
        self.hora.insert(0, "19:30")
        self.pessoas = ctk.CTkEntry(form, placeholder_text="Pessoas", width=75)
        self.pessoas.insert(0, "2")

        self._mesas_map = self._carregar_mesas_map()
        self.mesa_combo = ctk.CTkComboBox(form, values=list(self._mesas_map.keys()), width=140)

        for widget in (self.nome, self.tel, self.mesa_combo, self.data, self.hora, self.pessoas):
            widget.pack(side="left", padx=6, pady=12)

        ctk.CTkButton(
            form, text="Reservar", fg_color="#F59E0B", text_color="#111827", command=self._salvar
        ).pack(side="left", padx=8)

        self.lbl_msg = ctk.CTkLabel(self, text="", text_color="#34D399")
        self.lbl_msg.pack(anchor="w", pady=(0, 8))

        self.lista = ctk.CTkScrollableFrame(self, fg_color="#1E2230", corner_radius=12)
        self.lista.pack(fill="both", expand=True)
        self._atualizar_lista()

    def _carregar_mesas_map(self) -> dict[str, int]:
        with get_connection() as conn:
            rows = conn.execute("SELECT id, numero, capacidade FROM mesas ORDER BY numero").fetchall()
        return {f"Mesa {r['numero']} ({r['capacidade']} lug.)": r["id"] for r in rows}

    def _salvar(self) -> None:
        mesa_id = self._mesas_map.get(self.mesa_combo.get())
        if not mesa_id:
            self.lbl_msg.configure(text="Selecione uma mesa.", text_color="#F87171")
            return
        try:
            num_pessoas = int(self.pessoas.get())
        except ValueError:
            self.lbl_msg.configure(text="Número de pessoas inválido.", text_color="#F87171")
            return

        ok, msg, _rid = criar_reserva(
            self.sessao.id,
            self.nome.get(),
            self.tel.get(),
            mesa_id,
            self.data.get(),
            self.hora.get(),
            num_pessoas,
        )
        self.lbl_msg.configure(text=msg, text_color="#34D399" if ok else "#F87171")
        if ok:
            self.nome.delete(0, "end")
            self.tel.delete(0, "end")
            self._atualizar_lista()

    def _atualizar_lista(self) -> None:
        for w in self.lista.winfo_children():
            w.destroy()

        with get_connection() as conn:
            rows = conn.execute(
                """
                SELECT r.*, m.numero AS mesa_num
                FROM reservas r JOIN mesas m ON m.id = r.mesa_id
                ORDER BY r.data_reserva DESC, r.hora_inicio DESC LIMIT 30
                """
            ).fetchall()

        for r in rows:
            linha = ctk.CTkFrame(self.lista, fg_color="#262B3D")
            linha.pack(fill="x", padx=6, pady=4)
            texto = (
                f"#{r['id']} · {r['nome_cliente']} ({r['telefone']}) · Mesa {r['mesa_num']} · "
                f"{r['data_reserva']} {r['hora_inicio']} · {r['num_pessoas']} pax · [{r['estado']}]"
            )
            ctk.CTkLabel(linha, text=texto).pack(side="left", padx=10, pady=8)

            if r["estado"] in ("pendente", "confirmada"):
                ctk.CTkButton(
                    linha,
                    text="Check-in",
                    width=80,
                    fg_color="#10B981",
                    text_color="#111827",
                    command=lambda rid=r["id"]: self._mudar(rid, "checkin"),
                ).pack(side="right", padx=4)
                ctk.CTkButton(
                    linha,
                    text="Cancelar",
                    width=80,
                    fg_color="#7F1D1D",
                    command=lambda rid=r["id"]: self._mudar(rid, "cancelada"),
                ).pack(side="right", padx=4)

    def _mudar(self, reserva_id: int, estado: str) -> None:
        ok, msg = alterar_estado_reserva(self.sessao.id, reserva_id, estado)
        self.lbl_msg.configure(text=msg, text_color="#34D399" if ok else "#F87171")
        self._atualizar_lista()