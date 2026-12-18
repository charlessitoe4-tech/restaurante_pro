import sqlite3
import customtkinter as ctk
from database.db import get_connection
from models.auth import registrar_auditoria
from models.pedidos import abrir_pedido, total_aberto_mesa

CORES_ESTADO = {
    "livre": "#10B981",
    "ocupada": "#EF4444",
    "reservada": "#F59E0B",
    "aguardar_conta": "#38BDF8",
    "limpeza": "#64748B",
}


class MesasView(ctk.CTkFrame):
    def __init__(self, master, sessao, navegar, contexto=None):
        super().__init__(master, fg_color="transparent")
        self.sessao = sessao
        self.navegar = navegar
        self.contexto = contexto or {}

        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x", pady=(0, 10))
        ctk.CTkLabel(top, text="Mapa de Mesas", font=ctk.CTkFont(size=22, weight="bold")).pack(side="left")

        self.lbl_status = ctk.CTkLabel(top, text="", text_color="#34D399")
        self.lbl_status.pack(side="right", padx=12)

        add_bar = ctk.CTkFrame(self, fg_color="#1E2230", corner_radius=12)
        add_bar.pack(fill="x", pady=(0, 12))

        ctk.CTkLabel(add_bar, text="Nova Mesa:", font=ctk.CTkFont(weight="bold")).pack(
            side="left", padx=(14, 6), pady=10
        )

        self.entry_numero = ctk.CTkEntry(add_bar, placeholder_text="Nº (ex.: 7)", width=90)
        self.entry_numero.pack(side="left", padx=4)

        self.entry_capacidade = ctk.CTkEntry(add_bar, placeholder_text="Lugares", width=95)
        self.entry_capacidade.insert(0, "4")
        self.entry_capacidade.pack(side="left", padx=4)

        self.combo_zona = ctk.CTkComboBox(
            add_bar, values=["Salão", "Varanda", "Esplanada", "VIP", "Balcão"], width=130
        )
        self.combo_zona.pack(side="left", padx=4)

        ctk.CTkButton(
            add_bar,
            text="+ Adicionar Mesa",
            fg_color="#F59E0B",
            hover_color="#D97706",
            text_color="#111827",
            font=ctk.CTkFont(weight="bold"),
            command=self._adicionar_mesa,
        ).pack(side="left", padx=8)

        self.grid_frame = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.grid_frame.pack(fill="both", expand=True)
        self._carregar_mesas()

    def _set_status(self, texto: str, ok: bool = True) -> None:
        self.lbl_status.configure(text=texto, text_color="#34D399" if ok else "#F87171")

    def _adicionar_mesa(self) -> None:
        if self.sessao.perfil != "admin":
            self._set_status("Apenas o Administrador pode adicionar mesas.", False)
            return

        try:
            numero = int(self.entry_numero.get().strip())
            capacidade = int(self.entry_capacidade.get().strip())
        except ValueError:
            self._set_status("Número e capacidade da mesa devem ser inteiros.", False)
            return

        if numero <= 0 or capacidade <= 0:
            self._set_status("Número e capacidade devem ser maiores que zero.", False)
            return

        zona = self.combo_zona.get().strip() or "Salão"

        try:
            with get_connection() as conn:
                conn.execute(
                    "INSERT INTO mesas (numero, capacidade, zona, estado) VALUES (?, ?, ?, 'livre')",
                    (numero, capacidade, zona),
                )
                conn.commit()
        except sqlite3.IntegrityError:
            self._set_status(f"Já existe uma Mesa {numero} cadastrada.", False)
            return

        registrar_auditoria(self.sessao.id, "MESA_CRIADA", f"Mesa {numero} ({capacidade} lug., {zona})")
        self.entry_numero.delete(0, "end")
        self._set_status(f"Mesa {numero} adicionada com sucesso.", True)
        self._carregar_mesas()

    def _carregar_mesas(self) -> None:
        for w in self.grid_frame.winfo_children():
            w.destroy()

        with get_connection() as conn:
            mesas = conn.execute("SELECT * FROM mesas ORDER BY numero").fetchall()

        cols = 3
        for c in range(cols):
            self.grid_frame.grid_columnconfigure(c, weight=1)

        for idx, m in enumerate(mesas):
            r, c = divmod(idx, cols)
            cor = CORES_ESTADO.get(m["estado"], "#475569")
            qtd_pedidos, total_aberto = total_aberto_mesa(m["id"])

            card = ctk.CTkFrame(
                self.grid_frame, fg_color="#1E2230", corner_radius=12, border_width=2, border_color=cor
            )
            card.grid(row=r, column=c, sticky="nsew", padx=8, pady=8)

            ctk.CTkLabel(
                card, text=f"Mesa {m['numero']}", font=ctk.CTkFont(size=18, weight="bold")
            ).pack(anchor="w", padx=14, pady=(12, 2))
            ctk.CTkLabel(
                card, text=f"{m['zona']} · {m['capacidade']} lug.", text_color="#94A3B8"
            ).pack(anchor="w", padx=14)
            ctk.CTkLabel(
                card,
                text=m["estado"].replace("_", " ").upper(),
                text_color=cor,
                font=ctk.CTkFont(weight="bold"),
            ).pack(anchor="w", padx=14, pady=(6, 2))

            resumo_txt = (
                f"Em aberto: {total_aberto:.2f} MT ({qtd_pedidos} pedido(s))"
                if qtd_pedidos > 0
                else "Sem pedidos em aberto"
            )
            ctk.CTkLabel(card, text=resumo_txt, text_color="#E2E8F0", font=ctk.CTkFont(size=12)).pack(
                anchor="w", padx=14, pady=(0, 8)
            )

            ctk.CTkButton(
                card,
                text="Abrir / Ver Pedido",
                height=32,
                command=lambda mid=m["id"]: self._abrir_mesa(mid),
            ).pack(fill="x", padx=12, pady=(0, 6))

            if qtd_pedidos > 0 and self.sessao.perfil in {"admin", "caixa"}:
                ctk.CTkButton(
                    card,
                    text=f"Pagar Mesa ({total_aberto:.0f} MT)",
                    height=30,
                    fg_color="#10B981",
                    hover_color="#059669",
                    text_color="#111827",
                    font=ctk.CTkFont(weight="bold"),
                    command=lambda mid=m["id"], num=m["numero"]: self._ir_pagar_mesa(mid, num),
                ).pack(fill="x", padx=12, pady=(0, 6))

            if m["estado"] == "limpeza":
                ctk.CTkButton(
                    card,
                    text="Marcar Livre",
                    height=28,
                    fg_color="#334155",
                    command=lambda mid=m["id"]: self._marcar_livre(mid),
                ).pack(fill="x", padx=12, pady=(0, 12))
            elif m["estado"] == "livre" and qtd_pedidos == 0 and self.sessao.perfil == "admin":
                ctk.CTkButton(
                    card,
                    text="Remover Mesa",
                    height=26,
                    fg_color="#3B1D24",
                    hover_color="#5A2632",
                    text_color="#FCA5A5",
                    command=lambda mid=m["id"], num=m["numero"]: self._remover_mesa(mid, num),
                ).pack(fill="x", padx=12, pady=(0, 12))

    def _abrir_mesa(self, mesa_id: int) -> None:
        ok, msg, pedido_id = abrir_pedido(self.sessao.id, mesa_id, "mesa")
        self._set_status(msg, ok)
        if ok:
            self.navegar("pos", {"pedido_id": pedido_id, "mesa_id": mesa_id, "filtro_mesa": mesa_id})

    def _ir_pagar_mesa(self, mesa_id: int, numero: int) -> None:
        self.navegar("pos", {"mesa_id": mesa_id, "filtro_mesa": mesa_id, "foco_pagamento": True})

    def _marcar_livre(self, mesa_id: int) -> None:
        with get_connection() as conn:
            conn.execute("UPDATE mesas SET estado = 'livre' WHERE id = ?", (mesa_id,))
            conn.commit()
        self._carregar_mesas()

    def _remover_mesa(self, mesa_id: int, numero: int) -> None:
        with get_connection() as conn:
            tem_reserva = conn.execute(
                "SELECT 1 FROM reservas WHERE mesa_id = ? AND estado IN ('pendente', 'confirmada', 'checkin') LIMIT 1",
                (mesa_id,),
            ).fetchone()
            if tem_reserva:
                self._set_status(f"Mesa {numero} tem reservas ativas e não pode ser removida.", False)
                return
            tem_pedido = conn.execute(
                "SELECT 1 FROM pedidos WHERE mesa_id = ? LIMIT 1",
                (mesa_id,),
            ).fetchone()
            if tem_pedido:
                self._set_status(f"Mesa {numero} já tem histórico de pedidos; mantenha-a no mapa.", False)
                return
            conn.execute("DELETE FROM mesas WHERE id = ?", (mesa_id,))
            conn.commit()
        registrar_auditoria(self.sessao.id, "MESA_REMOVIDA", f"Mesa {numero}")
        self._set_status(f"Mesa {numero} removida.", True)
        self._carregar_mesas()