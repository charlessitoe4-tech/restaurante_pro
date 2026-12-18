import customtkinter as ctk
from database.db import get_connection
from models.auth import registrar_auditoria


class CozinhaView(ctk.CTkFrame):
    def __init__(self, master, sessao, navegar, contexto=None):
        super().__init__(master, fg_color="transparent")
        self.sessao = sessao
        self.navegar = navegar
        self.contexto = contexto or {}

        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x", pady=(0, 10))
        ctk.CTkLabel(
            top, text="Cozinha (KDS) — Preparação de Pedidos", font=ctk.CTkFont(size=22, weight="bold")
        ).pack(side="left")
        ctk.CTkButton(top, text="Atualizar", width=95, fg_color="#282E42", command=self._carregar).pack(
            side="right"
        )

        self.box = ctk.CTkScrollableFrame(self, fg_color="#1E2230", corner_radius=12)
        self.box.pack(fill="both", expand=True)
        self._carregar()

    def _carregar(self) -> None:
        for w in self.box.winfo_children():
            w.destroy()

        with get_connection() as conn:
            rows = conn.execute(
                """
                SELECT ip.id, ip.quantidade, ip.observacao, ip.estado_cozinha, pr.nome,
                       p.id AS pedido_id, p.tipo, p.cliente_nome, m.numero AS mesa_num
                FROM itens_pedido ip
                JOIN pratos pr ON pr.id = ip.prato_id
                JOIN pedidos p ON p.id = ip.pedido_id
                LEFT JOIN mesas m ON m.id = p.mesa_id
                WHERE p.estado NOT IN ('pago', 'cancelado')
                  AND ip.estado_cozinha IN ('pendente', 'em_preparo', 'pronto')
                ORDER BY ip.id ASC
                """
            ).fetchall()

        if not rows:
            ctk.CTkLabel(self.box, text="Sem pedidos pendentes na cozinha.", text_color="#94A3B8").pack(
                pady=24
            )
            return

        for r in rows:
            card = ctk.CTkFrame(self.box, fg_color="#262B3D", corner_radius=10)
            card.pack(fill="x", padx=10, pady=6)

            if r["mesa_num"]:
                origem = f"Mesa {r['mesa_num']}"
            elif r["tipo"] == "delivery":
                origem = f"Delivery #{r['pedido_id']} ({r['cliente_nome'] or 'Cliente'})"
            else:
                origem = f"Takeaway #{r['pedido_id']}"

            ctk.CTkLabel(
                card,
                text=f"{origem} · {r['quantidade']}x {r['nome']}  [{r['estado_cozinha'].upper()}]",
                font=ctk.CTkFont(size=14, weight="bold"),
                anchor="w",
            ).pack(fill="x", padx=12, pady=(8, 2))

            if r["observacao"]:
                ctk.CTkLabel(
                    card, text=f"Obs.: {r['observacao']}", text_color="#FBBF24", anchor="w"
                ).pack(fill="x", padx=12)

            transicoes = {
                "pendente": ("Iniciar Preparo", "em_preparo", "#F59E0B"),
                "em_preparo": ("Marcar Pronto", "pronto", "#10B981"),
                "pronto": ("Enviar p/ Entrega/Caixa", "entregue", "#38BDF8"),
            }
            if r["estado_cozinha"] in transicoes:
                lbl, novo, cor = transicoes[r["estado_cozinha"]]
                ctk.CTkButton(
                    card,
                    text=lbl,
                    text_color="#111827",
                    fg_color=cor,
                    height=30,
                    command=lambda iid=r["id"], est=novo: self._mudar(iid, est),
                ).pack(anchor="e", padx=12, pady=(4, 10))

    def _mudar(self, item_id: int, novo_estado: str) -> None:
        with get_connection() as conn:
            conn.execute("UPDATE itens_pedido SET estado_cozinha = ? WHERE id = ?", (novo_estado, item_id))
            conn.commit()
        registrar_auditoria(self.sessao.id, "KDS_ESTADO", f"Item #{item_id} -> {novo_estado}")
        self._carregar()