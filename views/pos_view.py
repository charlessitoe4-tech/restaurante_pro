import customtkinter as ctk
from database.db import get_connection
from models.caixa import obter_turno_aberto, abrir_turno, fechar_turno, registar_pagamento
from models.pedidos import abrir_pedido, adicionar_item_pedido


class PosView(ctk.CTkFrame):
    def __init__(self, master, sessao, navegar, contexto=None):
        super().__init__(master, fg_color="transparent")
        self.sessao = sessao
        self.navegar = navegar
        self.contexto = contexto or {}
        self.pedido_atual_id = self.contexto.get("pedido_id")
        self.filtro_mesa_id = self.contexto.get("filtro_mesa")
        self.eh_caixa = self.sessao.perfil == "caixa"
        self.pode_lancar = self.sessao.perfil == "garcom"

        self._pedidos_map = {}
        self._pratos_map = {}
        self._mesas_filtro_map = {"Todas as Mesas": None}

        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x", pady=(0, 10))
        titulo = "Caixa — Validação de Pagamentos e Turnos" if self.eh_caixa else "Pedidos / Lançamento"
        ctk.CTkLabel(top, text=titulo, font=ctk.CTkFont(size=22, weight="bold")).pack(side="left")

        self.lbl_turno = ctk.CTkLabel(top, text="", text_color="#38BDF8", font=ctk.CTkFont(weight="bold"))
        self.lbl_turno.pack(side="right", padx=8)

        if self.eh_caixa:
            turno_bar = ctk.CTkFrame(self, fg_color="#1E2230", corner_radius=10)
            turno_bar.pack(fill="x", pady=(0, 8))

            self.entry_fundo = ctk.CTkEntry(turno_bar, placeholder_text="Fundo inicial (MT)", width=150)
            self.entry_fundo.pack(side="left", padx=(10, 6), pady=8)
            ctk.CTkButton(
                turno_bar, text="Abrir Turno", width=110, fg_color="#10B981", text_color="#111827",
                command=self._abrir_turno
            ).pack(side="left", padx=4)

            self.entry_contado = ctk.CTkEntry(turno_bar, placeholder_text="Valor contado (MT)", width=150)
            self.entry_contado.pack(side="left", padx=(18, 6))
            ctk.CTkButton(
                turno_bar, text="Fechar Turno", width=115, fg_color="#7F1D1D",
                command=self._fechar_turno
            ).pack(side="left", padx=4)

        if self.pode_lancar:
            delivery_bar = ctk.CTkFrame(self, fg_color="#1E2230", corner_radius=10)
            delivery_bar.pack(fill="x", pady=(0, 8))

            ctk.CTkLabel(delivery_bar, text="Delivery:", font=ctk.CTkFont(weight="bold"), text_color="#F59E0B").pack(
                side="left", padx=(10, 4), pady=8
            )
            self.entry_del_nome = ctk.CTkEntry(delivery_bar, placeholder_text="Cliente", width=140)
            self.entry_del_nome.pack(side="left", padx=4)
            self.entry_del_tel = ctk.CTkEntry(delivery_bar, placeholder_text="Tel. (84...)", width=115)
            self.entry_del_tel.pack(side="left", padx=4)
            self.entry_del_morada = ctk.CTkEntry(delivery_bar, placeholder_text="Morada / Bairro", width=210)
            self.entry_del_morada.pack(side="left", padx=4)
            self.entry_del_taxa = ctk.CTkEntry(delivery_bar, placeholder_text="Taxa (MT)", width=95)
            self.entry_del_taxa.insert(0, "100")
            self.entry_del_taxa.pack(side="left", padx=4)
            ctk.CTkButton(
                delivery_bar, text="+ Delivery", width=105, fg_color="#38BDF8", text_color="#111827",
                font=ctk.CTkFont(weight="bold"), command=self._novo_delivery
            ).pack(side="left", padx=6)

        self.lbl_msg = ctk.CTkLabel(self, text="", text_color="#34D399")
        self.lbl_msg.pack(anchor="w", pady=(0, 4))

        painel = ctk.CTkFrame(self, fg_color="#1E2230", corner_radius=12)
        painel.pack(fill="both", expand=True)

        sel_bar = ctk.CTkFrame(painel, fg_color="transparent")
        sel_bar.pack(fill="x", padx=12, pady=(12, 6))

        self.combo_filtro_mesa = ctk.CTkComboBox(
            sel_bar, values=["Todas as Mesas"], width=165, command=self._selecionar_filtro_mesa
        )
        self.combo_filtro_mesa.pack(side="left", padx=(0, 6))

        self.combo_pedido = ctk.CTkComboBox(sel_bar, values=[], width=300, command=self._selecionar_pedido)
        self.combo_pedido.pack(side="left", padx=(0, 6))

        if self.pode_lancar:
            ctk.CTkButton(sel_bar, text="Takeaway", width=95, fg_color="#334155", command=self._novo_takeaway).pack(
                side="left", padx=3
            )
        ctk.CTkButton(sel_bar, text="Atualizar", width=85, fg_color="#282E42", command=self._refresh_all).pack(
            side="left", padx=3
        )

        self.lbl_destino = ctk.CTkLabel(painel, text="", text_color="#94A3B8", anchor="w")
        self.lbl_destino.pack(fill="x", padx=14, pady=(0, 4))

        if self.pode_lancar:
            add_bar = ctk.CTkFrame(painel, fg_color="transparent")
            add_bar.pack(fill="x", padx=12, pady=6)

            self.combo_prato = ctk.CTkComboBox(add_bar, values=[], width=230)
            self.combo_prato.pack(side="left", padx=(0, 6))
            self.entry_qtd = ctk.CTkEntry(add_bar, width=60)
            self.entry_qtd.insert(0, "1")
            self.entry_qtd.pack(side="left", padx=4)
            self.entry_obs = ctk.CTkEntry(add_bar, placeholder_text="Obs. (ex.: sem picante)", width=180)
            self.entry_obs.pack(side="left", padx=4)
            ctk.CTkButton(
                add_bar, text="+ Item", width=85, fg_color="#F59E0B", text_color="#111827",
                command=self._adicionar_item
            ).pack(side="left", padx=4)

        self.box_itens = ctk.CTkScrollableFrame(painel, fg_color="#14161F", height=240)
        self.box_itens.pack(fill="both", expand=True, padx=12, pady=8)

        self.lbl_totais = ctk.CTkLabel(
            painel, text="Subtotal: 0.00 | Entrega: 0.00 | Serviço: 0.00 | IVA: 0.00 | Total: 0.00 MT",
            font=ctk.CTkFont(size=13, weight="bold"), text_color="#F8FAFC"
        )
        self.lbl_totais.pack(anchor="w", padx=14, pady=(0, 8))

        if self.eh_caixa:
            pay_bar = ctk.CTkFrame(painel, fg_color="transparent")
            pay_bar.pack(fill="x", padx=12, pady=(0, 14))

            self.combo_metodo = ctk.CTkComboBox(
                pay_bar, values=["dinheiro", "pos_cartao", "mpesa", "emola", "transferencia"], width=155
            )
            self.combo_metodo.pack(side="left", padx=(0, 6))
            self.entry_pago = ctk.CTkEntry(pay_bar, placeholder_text="Valor pago (MT)", width=150)
            self.entry_pago.pack(side="left", padx=6)
            ctk.CTkButton(
                pay_bar, text="Validar Pagamento", fg_color="#10B981", text_color="#111827",
                font=ctk.CTkFont(weight="bold"), command=self._pagar
            ).pack(side="left", padx=8)

        self._refresh_all()

    def _set_msg(self, texto: str, ok: bool = True) -> None:
        self.lbl_msg.configure(text=texto, text_color="#34D399" if ok else "#F87171")

    def _refresh_all(self) -> None:
        turno = obter_turno_aberto()
        if turno:
            self.lbl_turno.configure(text=f"Turno #{turno['id']} ABERTO ({turno['operador']})")
        else:
            self.lbl_turno.configure(text="Turno FECHADO")

        with get_connection() as conn:
            mesas = conn.execute("SELECT id, numero FROM mesas ORDER BY numero").fetchall()
            self._mesas_filtro_map = {"Todas as Mesas": None, "Delivery / Takeaway": -1}
            for m in mesas:
                self._mesas_filtro_map[f"Mesa {m['numero']}"] = m["id"]
            self.combo_filtro_mesa.configure(values=list(self._mesas_filtro_map.keys()))

            label_filtro = "Todas as Mesas"
            for lbl, mid in self._mesas_filtro_map.items():
                if mid == self.filtro_mesa_id:
                    label_filtro = lbl
                    break
            self.combo_filtro_mesa.set(label_filtro)

            if self.pode_lancar:
                pratos = conn.execute("SELECT id, nome, preco FROM pratos WHERE disponivel = 1 ORDER BY nome").fetchall()
                self._pratos_map = {f"{p['nome']} ({p['preco']:.0f} MT)": p["id"] for p in pratos}
                self.combo_prato.configure(values=list(self._pratos_map.keys()))
                if self._pratos_map and self.combo_prato.get() not in self._pratos_map:
                    self.combo_prato.set(next(iter(self._pratos_map.keys())))

            sql = """
                SELECT p.id, p.tipo, p.mesa_id, p.cliente_nome, p.estado, p.total, m.numero AS mesa_num
                FROM pedidos p
                LEFT JOIN mesas m ON m.id = p.mesa_id
                WHERE p.estado IN ('aberto', 'em_preparo', 'pronto', 'entregue')
            """
            params = []
            if isinstance(self.filtro_mesa_id, int) and self.filtro_mesa_id > 0:
                sql += " AND p.mesa_id = ?"
                params.append(self.filtro_mesa_id)
            elif self.filtro_mesa_id == -1:
                sql += " AND p.mesa_id IS NULL"
            sql += " ORDER BY p.id DESC"
            pedidos = conn.execute(sql, params).fetchall()

        self._pedidos_map = {}
        labels = []
        for p in pedidos:
            if p["mesa_num"]:
                alvo = f"Mesa {p['mesa_num']}"
            elif p["tipo"] == "delivery":
                alvo = f"Delivery ({p['cliente_nome'] or 'Cliente'})"
            else:
                alvo = "Takeaway"
            lbl = f"#{p['id']} · {alvo} · {p['total']:.2f} MT ({p['estado']})"
            self._pedidos_map[lbl] = p["id"]
            labels.append(lbl)

        self.combo_pedido.configure(values=labels)
        if labels:
            if self.pedido_atual_id not in self._pedidos_map.values():
                self.pedido_atual_id = pedidos[0]["id"]
                self.combo_pedido.set(labels[0])
            else:
                for lbl, pid in self._pedidos_map.items():
                    if pid == self.pedido_atual_id:
                        self.combo_pedido.set(lbl)
                        break
        else:
            self.pedido_atual_id = None
            self.combo_pedido.set("")

        self._carregar_itens_pedido()

    def _selecionar_filtro_mesa(self, label: str) -> None:
        self.filtro_mesa_id = self._mesas_filtro_map.get(label)
        self.pedido_atual_id = None
        self._refresh_all()

    def _selecionar_pedido(self, label: str) -> None:
        self.pedido_atual_id = self._pedidos_map.get(label)
        self._carregar_itens_pedido()

    def _novo_takeaway(self) -> None:
        if not self.pode_lancar:
            return
        ok, msg, pid = abrir_pedido(self.sessao.id, None, "takeaway")
        self._set_msg(msg, ok)
        if ok:
            self.filtro_mesa_id = -1
            self.pedido_atual_id = pid
            self._refresh_all()

    def _novo_delivery(self) -> None:
        if not self.pode_lancar:
            return
        try:
            taxa = float(self.entry_del_taxa.get() or "0")
        except ValueError:
            self._set_msg("Taxa de entrega inválida.", False)
            return
        ok, msg, pid = abrir_pedido(
            self.sessao.id,
            None,
            "delivery",
            cliente_nome=self.entry_del_nome.get(),
            telefone_entrega=self.entry_del_tel.get(),
            endereco_entrega=self.entry_del_morada.get(),
            taxa_entrega=taxa,
        )
        self._set_msg(msg, ok)
        if ok:
            self.entry_del_nome.delete(0, "end")
            self.entry_del_tel.delete(0, "end")
            self.entry_del_morada.delete(0, "end")
            self.filtro_mesa_id = -1
            self.pedido_atual_id = pid
            self._refresh_all()

    def _adicionar_item(self) -> None:
        if not self.pode_lancar or not self.pedido_atual_id:
            return
        prato_id = self._pratos_map.get(self.combo_prato.get())
        if not prato_id:
            self._set_msg("Selecione um prato válido.", False)
            return
        try:
            qtd = int(self.entry_qtd.get())
        except ValueError:
            self._set_msg("Quantidade inválida.", False)
            return
        ok, msg = adicionar_item_pedido(self.sessao.id, self.pedido_atual_id, prato_id, qtd, self.entry_obs.get())
        self._set_msg(msg, ok)
        if ok:
            self.entry_obs.delete(0, "end")
            self._refresh_all()

    def _carregar_itens_pedido(self) -> None:
        for w in self.box_itens.winfo_children():
            w.destroy()

        if not self.pedido_atual_id:
            self.lbl_destino.configure(text="")
            ctk.CTkLabel(
                self.box_itens,
                text="Nenhum pedido aberto neste filtro.",
                text_color="#94A3B8",
            ).pack(pady=24)
            self.lbl_totais.configure(text="Subtotal: 0.00 | Entrega: 0.00 | Serviço: 0.00 | IVA: 0.00 | Total: 0.00 MT")
            return

        with get_connection() as conn:
            pedido = conn.execute(
                """
                SELECT p.*, m.numero AS mesa_num
                FROM pedidos p LEFT JOIN mesas m ON m.id = p.mesa_id
                WHERE p.id = ?
                """,
                (self.pedido_atual_id,),
            ).fetchone()
            itens = conn.execute(
                """
                SELECT ip.*, pr.nome
                FROM itens_pedido ip JOIN pratos pr ON pr.id = ip.prato_id
                WHERE ip.pedido_id = ?
                """,
                (self.pedido_atual_id,),
            ).fetchall()

        if pedido and pedido["tipo"] == "mesa":
            self.lbl_destino.configure(text=f"Origem: Mesa {pedido['mesa_num']} · Pedido #{pedido['id']}")
        elif pedido and pedido["tipo"] == "delivery":
            self.lbl_destino.configure(
                text=f"Entrega: {pedido['cliente_nome'] or '-'} · {pedido['telefone_entrega'] or '-'} · {pedido['endereco_entrega'] or '-'}"
            )
        else:
            self.lbl_destino.configure(text="Origem: Takeaway")

        for it in itens:
            txt = f"{it['quantidade']}x {it['nome']} — {it['quantidade'] * it['preco_unitario']:.2f} MT [{it['estado_cozinha']}]"
            if it["observacao"]:
                txt += f" ({it['observacao']})"
            ctk.CTkLabel(self.box_itens, text=txt, anchor="w").pack(fill="x", padx=8, pady=3)

        if pedido:
            taxa_ent = float(pedido["taxa_entrega"] or 0.0)
            self.lbl_totais.configure(
                text=(
                    f"Subtotal: {pedido['subtotal']:.2f} | Entrega: {taxa_ent:.2f} | "
                    f"Serviço: {pedido['taxa_servico']:.2f} | IVA: {pedido['iva']:.2f} | Total: {pedido['total']:.2f} MT"
                )
            )
            if self.eh_caixa and hasattr(self, "entry_pago"):
                self.entry_pago.delete(0, "end")
                if float(pedido["total"]) > 0:
                    self.entry_pago.insert(0, f"{float(pedido['total']):.2f}")

    def _pagar(self) -> None:
        if not self.eh_caixa:
            self._set_msg("Apenas o Caixa pode validar pagamentos.", False)
            return
        if not self.pedido_atual_id:
            self._set_msg("Selecione um pedido para pagar.", False)
            return
        try:
            valor = float(self.entry_pago.get())
        except ValueError:
            self._set_msg("Valor pago inválido.", False)
            return

        ok, msg, troco = registar_pagamento(self.sessao.id, self.pedido_atual_id, self.combo_metodo.get(), valor)
        if ok:
            self._set_msg(f"{msg} Troco: {troco:.2f} MT", True)
            self.entry_pago.delete(0, "end")
            self.pedido_atual_id = None
            self._refresh_all()
        else:
            self._set_msg(msg, False)

    def _abrir_turno(self) -> None:
        if not self.eh_caixa:
            return
        try:
            fundo = float(self.entry_fundo.get() or "0")
        except ValueError:
            self._set_msg("Fundo inicial inválido.", False)
            return
        ok, msg, _tid = abrir_turno(self.sessao.id, fundo)
        self._set_msg(msg, ok)
        if ok:
            self.entry_fundo.delete(0, "end")
            self._refresh_all()

    def _fechar_turno(self) -> None:
        if not self.eh_caixa:
            return
        try:
            contado = float(self.entry_contado.get())
        except ValueError:
            self._set_msg("Valor contado inválido.", False)
            return
        ok, msg, resumo = fechar_turno(self.sessao.id, contado)
        if ok and resumo:
            self._set_msg(
                f"{msg} Esperado: {resumo['total_esperado']:.2f} | Contado: {resumo['total_contado']:.2f} | Dif: {resumo['diferenca']:.2f} MT",
                True,
            )
            self.entry_contado.delete(0, "end")
            self._refresh_all()
        else:
            self._set_msg(msg, False)