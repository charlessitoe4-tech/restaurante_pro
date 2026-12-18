from dataclasses import dataclass
from typing import Optional
import bcrypt

from database.db import get_connection


PERMISSOES = {
    "admin": {"dashboard", "mesas", "reservas", "menu_stock", "relatorios", "usuarios"},
    "garcom": {"mesas", "pos", "reservas"},
    "caixa": {"pos", "caixa", "relatorios"},
    "cozinha": {"cozinha"},
}


@dataclass
class SessaoUsuario:
    id: int
    nome: str
    username: str
    perfil: str
    avatar_path: Optional[str] = None

    def pode(self, modulo: str) -> bool:
        return modulo in PERMISSOES.get(self.perfil, set())


def registrar_auditoria(usuario_id: Optional[int], acao: str, detalhes: str = "") -> None:
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO auditoria_logs (usuario_id, acao, detalhes) VALUES (?, ?, ?)",
            (usuario_id, acao, detalhes),
        )
        conn.commit()


def autenticar(username: str, senha: str) -> tuple[bool, str, Optional[SessaoUsuario]]:
    username_limpo = (username or "").strip().lower()
    if not username_limpo or not senha:
        return False, "Preencha o utilizador e a senha.", None

    with get_connection() as conn:
        row = conn.execute(
            """
            SELECT id, nome, username, senha_hash, perfil, avatar_path, ativo
            FROM usuarios
            WHERE lower(username) = ?
            """,
            (username_limpo,),
        ).fetchone()

    if not row or not row["ativo"]:
        registrar_auditoria(None, "LOGIN_FALHOU", f"Tentativa inválida para '{username_limpo}'")
        return False, "Utilizador inexistente ou inativo.", None

    ok = bcrypt.checkpw(senha.encode("utf-8"), row["senha_hash"].encode("utf-8"))
    if not ok:
        registrar_auditoria(row["id"], "SENHA_INVALIDA", f"Falha de senha em '{username_limpo}'")
        return False, "Senha incorreta.", None

    sessao = SessaoUsuario(
        id=row["id"],
        nome=row["nome"],
        username=row["username"],
        perfil=row["perfil"],
        avatar_path=row["avatar_path"],
    )
    registrar_auditoria(sessao.id, "LOGIN_OK", f"Perfil: {sessao.perfil}")
    return True, "Sessão iniciada.", sessao