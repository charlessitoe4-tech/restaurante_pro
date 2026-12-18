import customtkinter as ctk
from database.db import get_connection
from models.auth import registrar_auditoria


class MenuStockView(ctk.CTkFrame):
    def __init__(self, master, sessao, navegar):
        super().__init__(master, fg_color="transparent")
        self.sessao = sessao
        self.navegar = navegar
        self._cat_map = {}
        self._pratos_map = {}
        self._ing_map = {}

        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x", pady=(0, 10))
        ctk.CTkLabel(
            top, text="Cardápio, Stock & Ficha Técnica", font=ctk.CTkFont(size=22, weight="bold")
        ).pack(side="left")

        self.lbl_msg = ctk.CTkLabel(top, text="", text_color="#34D399")
        self.lbl_msg.pack(side="right", padx=8)

        tabs = ctk.CTkTabview(self, fg_color="#1E2230")
        tabs.pack(fill="both", expand=True)

        tab_pratos = tabs.add("Pratos")
        tab_stock = tabs.add("Stock")
        tab_ficha = tabs.add("Ficha Técnica")

        self._montar_tab_pratos(tab_pratos)
        self._montar_tab_stock(tab_stock)
        self._montar_tab_ficha(tab_ficha)

        self._refresh_all()

    def _set_msg(self, texto: str, ok: bool = True) -> None:
        self.lbl_msg.configure(text=texto, text_color="#34D399" if ok else "#F87171")

    # ---------------- ABA PRATOS ----------------
    def _montar_tab_pratos(self, parent) -> None:
        form = ctk.CTkFrame(parent, fg_color="#14161F", corner_radius=10)
        form.pack(fill="x", padx=8, pady=8)

        self.combo_cat = ctk.CTkComboBox(form, values=[], width=165)
        self.combo_cat.pack(side="left", padx=6, pady=10)

        self.entry_prato_nome = ctk.CTkEntry(form, placeholder_text="Nome do prato", width=190)
        self.entry_prato_nome.pack(side="left", padx=6)

        self.entry_prato_preco = ctk.CTkEntry(form, placeholder_text="Preço (MT)", width=105)
        self.entry_prato_preco.pack(side="left", padx=6)

        self.entry_prato_tempo = ctk.CTkEntry(form, placeholder_text="Min.", width=65)
        self.entry_prato_tempo.insert(0, "15")
        self.entry_prato_tempo.pack(side="left", padx=6)

        ctk.CTkButton(
            form, text="+ Adicionar", fg_color="#F59E0B", text_color="#111827", command=self._criar_prato
        ).pack(side="left", padx=8)

        self.lista_pratos = ctk.CTkScrollableFrame(parent, fg_color="#14161F", corner_radius=10)
        self.lista_pratos.pack(fill="both", expand=True, padx=8, pady=(0, 8))

    def _criar_prato(self) -> None:
        if self.sessao.perfil != "admin":
            self._set_msg("Apenas o Administrador pode adicionar pratos.", False)
            return

        cat_id = self._cat_map.get(self.combo_cat.get())
        nome = self.entry_prato_nome.get().strip()
        if not cat_id or len(nome) < 2:
            self._set_msg("Selecione uma categoria e informe o nome do prato.", False)
            return

        try:
            preco = float(self.entry_prato_preco.get())
            tempo = int(self.entry_prato_tempo.get() or "15")
        except ValueError:
            self._set_msg("Preço ou tempo de preparo inválido.", False)
            return

        if preco < 0 or tempo <= 0:
            self._set_msg("Preço e tempo devem ser válidos.", False)
            return

        with get_connection() as conn:
            conn.execute(
                """
                INSERT INTO pratos (categoria_id, nome, preco, tempo_preparo_min, disponivel)
                VALUES (?, ?, ?, ?, 1)
                """,
                (cat_id, nome, round(preco, 2), tempo),
            )
            conn.commit()

        registrar_auditoria(self.sessao.id, "PRATO_CRIADO", f"{nome} ({preco:.2f} MT)")
        self.entry_prato_nome.delete(0, "end")
        self.entry_prato_preco.delete(0, "end")
        self._set_msg("Prato adicionado ao cardápio.", True)
        self._refresh_all()

    def _alternar_disponibilidade(self, prato_id: int, atual: int) -> None:
        if self.sessao.perfil != "admin":
            self._set_msg("Apenas o Administrador pode alterar disponibilidade.", False)
            return
        novo = 0 if atual else 1
        with get_connection() as conn:
            conn.execute("UPDATE pratos SET disponivel = ? WHERE id = ?", (novo, prato_id))
            conn.commit()
        registrar_auditoria(self.sessao.id, "PRATO_DISPONIBILIDADE", f"Prato #{prato_id} -> {novo}")
        self._refresh_all()

    # ---------------- ABA STOCK ----------------
    def _montar_tab_stock(self, parent) -> None:
        form_novo = ctk.CTkFrame(parent, fg_color="#14161F", corner_radius=10)
        form_novo.pack(fill="x", padx=8, pady=(8, 4))

        self.entry_ing_nome = ctk.CTkEntry(form_novo, placeholder_text="Novo ingrediente", width=180)
        self.entry_ing_nome.pack(side="left", padx=6, pady=10)
        self.combo_ing_un = ctk.CTkComboBox(form_novo, values=["kg", "g", "L", "ml", "un"], width=85)
        self.combo_ing_un.pack(side="left", padx=6)
        self.entry_ing_min = ctk.CTkEntry(form_novo, placeholder_text="Stock mín.", width=95)
        self.entry_ing_min.insert(0, "2")
        self.entry_ing_min.pack(side="left", padx=6)
        self.entry_ing_custo = ctk.CTkEntry(form_novo, placeholder_text="Custo un. (MT)", width=115)
        self.entry_ing_custo.insert(0, "0")
        self.entry_ing_custo.pack(side="left", padx=6)
        ctk.CTkButton(
            form_novo, text="+ Ingrediente", fg_color="#10B981", text_color="#111827", command=self._criar_ingrediente
        ).pack(side="left", padx=8)

        form_rep = ctk.CTkFrame(parent, fg_color="#14161F", corner_radius=10)
        form_rep.pack(fill="x", padx=8, pady=(0, 8))

        self.combo_ing_rep = ctk.CTkComboBox(form_rep, values=[], width=240)
        self.combo_ing_rep.pack(side="left", padx=6, pady=10)
        self.entry_rep_qtd = ctk.CTkEntry(form_rep, placeholder_text="Qtd. a repor", width=120)
        self.entry_rep_qtd.pack(side="left", padx=6)
        ctk.CTkButton(
            form_rep, text="Repor Stock", fg_color="#38BDF8", text_color="#111827", command=self._repor_stock
        ).pack(side="left", padx=8)

        self.lista_stock = ctk.CTkScrollableFrame(parent, fg_color="#14161F", corner_radius=10)
        self.lista_stock.pack(fill="both", expand=True, padx=8, pady=(0, 8))

    def _criar_ingrediente(self) -> None:
        if self.sessao.perfil != "admin":
            self._set_msg("Apenas o Administrador pode cadastrar ingredientes.", False)
            return
        nome = self.entry_ing_nome.get().strip()
        if len(nome) < 2:
            self._set_msg("Informe o nome do ingrediente.", False)
            return
        try:
            minimo = float(self.entry_ing_min.get() or "0")
            custo = float(self.entry_ing_custo.get() or "0")
        except ValueError:
            self._set_msg("Valores numéricos inválidos.", False)
            return
        if minimo < 0 or custo < 0:
            self._set_msg("Stock mínimo e custo não podem ser negativos.", False)
            return

        with get_connection() as conn:
            conn.execute(
                """
                INSERT OR IGNORE INTO ingredientes (nome, unidade, stock_atual, stock_minimo, custo_unitario)
                VALUES (?, ?, 0, ?, ?)
                """,
                (nome, self.combo_ing_un.get(), minimo, custo),
            )
            conn.commit()
        registrar_auditoria(self.sessao.id, "INGREDIENTE_CRIADO", nome)
        self.entry_ing_nome.delete(0, "end")
        self._set_msg("Ingrediente registado.", True)
        self._refresh_all()

    def _repor_stock(self) -> None:
        if self.sessao.perfil != "admin":
            self._set_msg("Apenas o Administrador pode repor stock.", False)
            return
        ing_id = self._ing_map.get(self.combo_ing_rep.get())
        if not ing_id:
            self._set_msg("Selecione um ingrediente.", False)
            return
        try:
            qtd = float(self.entry_rep_qtd.get())
        except ValueError:
            self._set_msg("Quantidade inválida.", False)
            return
        if qtd <= 0:
            self._set_msg("A quantidade a repor deve ser maior que zero.", False)
            return

        with get_connection() as conn:
            conn.execute("UPDATE ingredientes SET stock_atual = stock_atual + ? WHERE id = ?", (qtd, ing_id))
            conn.commit()
        registrar_auditoria(self.sessao.id, "STOCK_REPOSTO", f"Ingrediente #{ing_id} +{qtd}")
        self.entry_rep_qtd.delete(0, "end")
        self._set_msg("Stock atualizado.", True)
        self._refresh_all()

    # ---------------- ABA FICHA TÉCNICA ----------------
    def _montar_tab_ficha(self, parent) -> None:
        form = ctk.CTkFrame(parent, fg_color="#14161F", corner_radius=10)
        form.pack(fill="x", padx=8, pady=8)

        self.combo_ft_prato = ctk.CTkComboBox(form, values=[], width=220)
        self.combo_ft_prato.pack(side="left", padx=6, pady=10)
        self.combo_ft_ing = ctk.CTkComboBox(form, values=[], width=220)
        self.combo_ft_ing.pack(side="left", padx=6)
        self.entry_ft_qtd = ctk.CTkEntry(form, placeholder_text="Qtd. por prato", width=120)
        self.entry_ft_qtd.pack(side="left", padx=6)
        ctk.CTkButton(
            form, text="Guardar na Ficha", fg_color="#F59E0B", text_color="#111827", command=self._guardar_ficha
        ).pack(side="left", padx=8)

        self.lista_ficha = ctk.CTkScrollableFrame(parent, fg_color="#14161F", corner_radius=10)
        self.lista_ficha.pack(fill="both", expand=True, padx=8, pady=(0, 8))

    def _guardar_ficha(self) -> None:
        if self.sessao.perfil != "admin":
            self._set_msg("Apenas o Administrador pode editar a ficha técnica.", False)
            return
        prato_id = self._pratos_map.get(self.combo_ft_prato.get())
        ing_id = self._ing_map.get(self.combo_ft_ing.get())
        if not prato_id or not ing_id:
            self._set_msg("Selecione o prato e o ingrediente.", False)
            return
        try:
            qtd = float(self.entry_ft_qtd.get())
        except ValueError:
            self._set_msg("Quantidade inválida.", False)
            return
        if qtd <= 0:
            self._set_msg("A quantidade deve ser maior que zero.", False)
            return

        with get_connection() as conn:
            conn.execute(
                """
                INSERT INTO ficha_tecnica (prato_id, ingrediente_id, quantidade)
                VALUES (?, ?, ?)
                ON CONFLICT(prato_id, ingrediente_id) DO UPDATE SET quantidade = excluded.quantidade
                """,
                (prato_id, ing_id, qtd),
            )
            conn.commit()
        registrar_auditoria(self.sessao.id, "FICHA_TECNICA", f"Prato #{prato_id} <- Ing #{ing_id} ({qtd})")
        self.entry_ft_qtd.delete(0, "end")
        self._set_msg("Ficha técnica atualizada.", True)
        self._refresh_all()

    # ---------------- REFRESH ----------------
    def _refresh_all(self) -> None:
        with get_connection() as conn:
            cats = conn.execute("SELECT id, nome FROM categorias ORDER BY ordem, nome").fetchall()
            pratos = conn.execute(
                """
                SELECT p.id, p.nome, p.preco, p.disponivel, p.tempo_preparo_min, c.nome AS categoria
                FROM pratos p JOIN categorias c ON c.id = p.categoria_id
                ORDER BY c.ordem, p.nome
                """
            ).fetchall()
            ings = conn.execute("SELECT * FROM ingredientes ORDER BY nome").fetchall()
            fichas = conn.execute(
                """
                SELECT p.nome AS prato, i.nome AS ingrediente, i.unidade, ft.quantidade
                FROM ficha_tecnica ft
                JOIN pratos p ON p.id = ft.prato_id
                JOIN ingredientes i ON i.id = ft.ingrediente_id
                ORDER BY p.nome, i.nome
                """
            ).fetchall()

        self._cat_map = {c["nome"]: c["id"] for c in cats}
        self.combo_cat.configure(values=list(self._cat_map.keys()))
        if cats and self.combo_cat.get() not in self._cat_map:
            self.combo_cat.set(cats[0]["nome"])

        self._pratos_map = {p["nome"]: p["id"] for p in pratos}
        self.combo_ft_prato.configure(values=list(self._pratos_map.keys()))
        if pratos and self.combo_ft_prato.get() not in self._pratos_map:
            self.combo_ft_prato.set(pratos[0]["nome"])

        self._ing_map = {f"{i['nome']} ({i['unidade']})": i["id"] for i in ings}
        ing_labels = list(self._ing_map.keys())
        self.combo_ing_rep.configure(values=ing_labels)
        self.combo_ft_ing.configure(values=ing_labels)
        if ing_labels:
            if self.combo_ing_rep.get() not in self._ing_map:
                self.combo_ing_rep.set(ing_labels[0])
            if self.combo_ft_ing.get() not in self._ing_map:
                self.combo_ft_ing.set(ing_labels[0])

        for w in self.lista_pratos.winfo_children():
            w.destroy()
        for p in pratos:
            linha = ctk.CTkFrame(self.lista_pratos, fg_color="#262B3D")
            linha.pack(fill="x", padx=6, pady=3)
            estado = "Disponível" if p["disponivel"] else "Indisponível"
            cor = "#34D399" if p["disponivel"] else "#F87171"
            ctk.CTkLabel(
                linha,
                text=f"{p['nome']} · {p['categoria']} · {p['preco']:.2f} MT · {p['tempo_preparo_min']} min",
                anchor="w",
            ).pack(side="left", padx=10, pady=7)
            ctk.CTkButton(
                linha, text=estado, width=105, fg_color="#14161F", text_color=cor,
                command=lambda pid=p["id"], disp=p["disponivel"]: self._alternar_disponibilidade(pid, disp)
            ).pack(side="right", padx=8)

        for w in self.lista_stock.winfo_children():
            w.destroy()
        for i in ings:
            baixo = i["stock_atual"] <= i["stock_minimo"]
            linha = ctk.CTkFrame(self.lista_stock, fg_color="#262B3D")
            linha.pack(fill="x", padx=6, pady=3)
            ctk.CTkLabel(
                linha,
                text=f"{i['nome']}: {i['stock_atual']:.2f} {i['unidade']} (mín. {i['stock_minimo']:.2f}) · Custo: {i['custo_unitario']:.2f} MT",
                text_color="#FBBF24" if baixo else "#E2E8F0",
                anchor="w",
            ).pack(side="left", padx=10, pady=7)

        for w in self.lista_ficha.winfo_children():
            w.destroy()
        for f in fichas:
            linha = ctk.CTkFrame(self.lista_ficha, fg_color="#262B3D")
            linha.pack(fill="x", padx=6, pady=3)
            ctk.CTkLabel(
                linha,
                text=f"{f['prato']}  →  {f['quantidade']:.2f} {f['unidade']} de {f['ingrediente']}",
                anchor="w",
            ).pack(side="left", padx=10, pady=7)