import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "database" / "restaurante.db"


def get_connection() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def _garantir_colunas_pedidos(conn: sqlite3.Connection) -> None:
    colunas_existentes = {
        row["name"] for row in conn.execute("PRAGMA table_info(pedidos)").fetchall()
    }
    novas_colunas = {
        "cliente_nome": "TEXT",
        "telefone_entrega": "TEXT",
        "endereco_entrega": "TEXT",
        "taxa_entrega": "REAL NOT NULL DEFAULT 0",
    }
    for coluna, definicao in novas_colunas.items():
        if coluna not in colunas_existentes:
            conn.execute(f"ALTER TABLE pedidos ADD COLUMN {coluna} {definicao};")


def init_db() -> None:
    schema = """
    CREATE TABLE IF NOT EXISTS usuarios (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nome TEXT NOT NULL,
        username TEXT NOT NULL UNIQUE,
        senha_hash TEXT NOT NULL,
        perfil TEXT NOT NULL CHECK (perfil IN ('admin', 'garcom', 'caixa', 'cozinha')),
        avatar_path TEXT,
        ativo INTEGER NOT NULL DEFAULT 1,
        criado_em TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
    );

    CREATE TABLE IF NOT EXISTS mesas (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        numero INTEGER NOT NULL UNIQUE,
        capacidade INTEGER NOT NULL CHECK (capacidade > 0),
        zona TEXT NOT NULL DEFAULT 'Salão',
        estado TEXT NOT NULL DEFAULT 'livre' CHECK (
            estado IN ('livre', 'ocupada', 'reservada', 'aguardar_conta', 'limpeza')
        )
    );

    CREATE TABLE IF NOT EXISTS categorias (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nome TEXT NOT NULL UNIQUE,
        ordem INTEGER NOT NULL DEFAULT 0
    );

    CREATE TABLE IF NOT EXISTS pratos (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        categoria_id INTEGER NOT NULL REFERENCES categorias(id),
        nome TEXT NOT NULL,
        descricao TEXT,
        preco REAL NOT NULL CHECK (preco >= 0),
        imagem_path TEXT,
        disponivel INTEGER NOT NULL DEFAULT 1,
        tempo_preparo_min INTEGER NOT NULL DEFAULT 15
    );

    CREATE TABLE IF NOT EXISTS ingredientes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nome TEXT NOT NULL UNIQUE,
        unidade TEXT NOT NULL,
        stock_atual REAL NOT NULL DEFAULT 0 CHECK (stock_atual >= 0),
        stock_minimo REAL NOT NULL DEFAULT 0 CHECK (stock_minimo >= 0),
        custo_unitario REAL NOT NULL DEFAULT 0 CHECK (custo_unitario >= 0)
    );

    CREATE TABLE IF NOT EXISTS ficha_tecnica (
        prato_id INTEGER NOT NULL REFERENCES pratos(id) ON DELETE CASCADE,
        ingrediente_id INTEGER NOT NULL REFERENCES ingredientes(id),
        quantidade REAL NOT NULL CHECK (quantidade > 0),
        PRIMARY KEY (prato_id, ingrediente_id)
    );

    CREATE TABLE IF NOT EXISTS clientes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nome TEXT NOT NULL,
        telefone TEXT,
        email TEXT,
        notas TEXT,
        criado_em TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
    );

    CREATE TABLE IF NOT EXISTS reservas (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        cliente_id INTEGER REFERENCES clientes(id),
        nome_cliente TEXT NOT NULL,
        telefone TEXT NOT NULL,
        mesa_id INTEGER NOT NULL REFERENCES mesas(id),
        data_reserva TEXT NOT NULL,
        hora_inicio TEXT NOT NULL,
        duracao_min INTEGER NOT NULL DEFAULT 90 CHECK (duracao_min >= 30),
        num_pessoas INTEGER NOT NULL CHECK (num_pessoas > 0),
        estado TEXT NOT NULL DEFAULT 'confirmada' CHECK (
            estado IN ('pendente', 'confirmada', 'checkin', 'concluida', 'cancelada', 'no_show')
        ),
        observacoes TEXT,
        criado_em TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
    );

    CREATE TABLE IF NOT EXISTS turnos_caixa (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        usuario_id INTEGER NOT NULL REFERENCES usuarios(id),
        aberto_em TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
        fechado_em TEXT,
        fundo_inicial REAL NOT NULL DEFAULT 0 CHECK (fundo_inicial >= 0),
        total_esperado REAL,
        total_contado REAL,
        diferenca REAL,
        estado TEXT NOT NULL DEFAULT 'aberto' CHECK (estado IN ('aberto', 'fechado'))
    );

    CREATE TABLE IF NOT EXISTS pedidos (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        mesa_id INTEGER REFERENCES mesas(id),
        usuario_id INTEGER NOT NULL REFERENCES usuarios(id),
        turno_id INTEGER REFERENCES turnos_caixa(id),
        tipo TEXT NOT NULL DEFAULT 'mesa' CHECK (tipo IN ('mesa', 'takeaway', 'delivery')),
        cliente_nome TEXT,
        telefone_entrega TEXT,
        endereco_entrega TEXT,
        taxa_entrega REAL NOT NULL DEFAULT 0,
        estado TEXT NOT NULL DEFAULT 'aberto' CHECK (
            estado IN ('aberto', 'em_preparo', 'pronto', 'entregue', 'pago', 'cancelado')
        ),
        subtotal REAL NOT NULL DEFAULT 0,
        desconto REAL NOT NULL DEFAULT 0,
        taxa_servico REAL NOT NULL DEFAULT 0,
        iva REAL NOT NULL DEFAULT 0,
        total REAL NOT NULL DEFAULT 0,
        motivo_cancelamento TEXT,
        criado_em TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
        fechado_em TEXT
    );

    CREATE TABLE IF NOT EXISTS itens_pedido (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        pedido_id INTEGER NOT NULL REFERENCES pedidos(id) ON DELETE CASCADE,
        prato_id INTEGER NOT NULL REFERENCES pratos(id),
        quantidade INTEGER NOT NULL CHECK (quantidade > 0),
        preco_unitario REAL NOT NULL CHECK (preco_unitario >= 0),
        observacao TEXT,
        estado_cozinha TEXT NOT NULL DEFAULT 'pendente' CHECK (
            estado_cozinha IN ('pendente', 'em_preparo', 'pronto', 'entregue', 'cancelado')
        )
    );

    CREATE TABLE IF NOT EXISTS pagamentos (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        pedido_id INTEGER NOT NULL REFERENCES pedidos(id),
        turno_id INTEGER REFERENCES turnos_caixa(id),
        metodo TEXT NOT NULL CHECK (
            metodo IN ('dinheiro', 'pos_cartao', 'mpesa', 'emola', 'transferencia')
        ),
        valor_pago REAL NOT NULL CHECK (valor_pago > 0),
        troco REAL NOT NULL DEFAULT 0 CHECK (troco >= 0),
        pago_em TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
    );

    CREATE TABLE IF NOT EXISTS auditoria_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        usuario_id INTEGER REFERENCES usuarios(id),
        acao TEXT NOT NULL,
        detalhes TEXT,
        criado_em TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
    );

    CREATE INDEX IF NOT EXISTS idx_reservas_mesa_data ON reservas(mesa_id, data_reserva);
    CREATE INDEX IF NOT EXISTS idx_pedidos_estado ON pedidos(estado);
    CREATE INDEX IF NOT EXISTS idx_itens_pedido_cozinha ON itens_pedido(estado_cozinha);
    """
    with get_connection() as conn:
        conn.executescript(schema)
        _garantir_colunas_pedidos(conn)
        conn.commit()


if __name__ == "__main__":
    init_db()
    print(f"Base de dados inicializada em: {DB_PATH}")