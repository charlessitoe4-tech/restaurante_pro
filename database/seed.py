import bcrypt
from database.db import get_connection, init_db


def _hash_senha(senha: str) -> str:
    return bcrypt.hashpw(senha.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def seed() -> None:
    init_db()
    with get_connection() as conn:
        usuarios = [
            ("Administrador", "admin", _hash_senha("Admin@123"), "admin", "assets/usuarios/admin/avatar.png"),
            ("Garçom Principal", "garcom", _hash_senha("Garcom@123"), "garcom", "assets/usuarios/garcom/avatar.png"),
            ("Operador de Caixa", "caixa", _hash_senha("Caixa@123"), "caixa", "assets/usuarios/caixa/avatar.png"),
            ("Chef de Cozinha", "cozinha", _hash_senha("Chef@123"), "cozinha", "assets/usuarios/cozinha/avatar.png"),
        ]
        conn.executemany(
            """
            INSERT OR IGNORE INTO usuarios (nome, username, senha_hash, perfil, avatar_path)
            VALUES (?, ?, ?, ?, ?)
            """,
            usuarios,
        )

        mesas = [
            (1, 2, "Varanda", "livre"),
            (2, 2, "Varanda", "livre"),
            (3, 4, "Salão", "livre"),
            (4, 4, "Salão", "livre"),
            (5, 6, "Salão", "livre"),
            (6, 8, "VIP", "livre"),
        ]
        conn.executemany(
            "INSERT OR IGNORE INTO mesas (numero, capacidade, zona, estado) VALUES (?, ?, ?, ?)",
            mesas,
        )

        categorias = [
            ("Entradas", 1),
            ("Pratos Principais", 2),
            ("Bebidas", 3),
            ("Sobremesas", 4),
        ]
        conn.executemany(
            "INSERT OR IGNORE INTO categorias (nome, ordem) VALUES (?, ?)",
            categorias,
        )

        cat_map = {
            row["nome"]: row["id"]
            for row in conn.execute("SELECT id, nome FROM categorias").fetchall()
        }

        pratos_existentes = {
            row["nome"] for row in conn.execute("SELECT nome FROM pratos").fetchall()
        }
        pratos = [
            (cat_map["Entradas"], "Rissóis de Camarão (4 un.)", "Crocantes, servidos com limão", 350.0, 10),
            (cat_map["Pratos Principais"], "Frango à Zambeziana", "Grelhado com coco, alho e piripiri", 980.0, 25),
            (cat_map["Pratos Principais"], "Bife da Casa com Batata", "Grelhado no ponto com manteiga de ervas", 1150.0, 20),
            (cat_map["Bebidas"], "Sumo Natural de Manga", "Feito na hora", 180.0, 5),
            (cat_map["Sobremesas"], "Mousse de Chocolate", "Chocolate negro com raspas", 290.0, 8),
        ]
        for p in pratos:
            if p[1] not in pratos_existentes:
                conn.execute(
                    """
                    INSERT INTO pratos (categoria_id, nome, descricao, preco, tempo_preparo_min)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    p,
                )

        ingredientes = [
            ("Peito de Frango", "kg", 15.0, 4.0, 320.0),
            ("Batata", "kg", 25.0, 6.0, 75.0),
            ("Manga", "kg", 10.0, 3.0, 90.0),
        ]
        conn.executemany(
            """
            INSERT OR IGNORE INTO ingredientes (nome, unidade, stock_atual, stock_minimo, custo_unitario)
            VALUES (?, ?, ?, ?, ?)
            """,
            ingredientes,
        )

        conn.commit()
    print("Seed concluído com sucesso.")


if __name__ == "__main__":
    seed()