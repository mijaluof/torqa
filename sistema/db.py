"""Banco local do Oficina 360.

Decisões que valem para o projeto inteiro:

* valores monetários em centavos (inteiros);
* ids em texto (UUID) para permitir sincronização futura sem renumerar;
* estoque como livro de movimentações: nada é editado, correção vira estorno;
* exclusão lógica (`ativo = 0`) e auditoria de quem mudou o quê.

O esquema é versionado em `migracoes`. Cada versão roda uma única vez, dentro
de uma transação; se falhar, o banco volta ao estado anterior.
"""

from __future__ import annotations

import os
import shutil
import sqlite3
import uuid
from datetime import datetime, timezone

import seguranca_banco

try:  # SQLCipher: mesmo SQLite, com o arquivo cifrado
    from sqlcipher3 import dbapi2 as _sqlcipher
except Exception:  # pragma: no cover - só acontece se a dependência faltar
    _sqlcipher = None

VERSAO_ESQUEMA = 7


class ChaveInvalida(Exception):
    """O arquivo é de outro computador (ou a chave não confere)."""


class BancoCorrompido(Exception):
    pass


def criptografia_disponivel() -> bool:
    return _sqlcipher is not None


def agora() -> str:
    """Data/hora local em texto ordenável (ISO-8601)."""
    return datetime.now().replace(microsecond=0).isoformat(sep=' ')


def novo_id() -> str:
    return uuid.uuid4().hex


ESQUEMA_V1 = """
CREATE TABLE meta (
    chave TEXT PRIMARY KEY,
    valor TEXT NOT NULL
);

CREATE TABLE empresa (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    nome TEXT NOT NULL DEFAULT '',
    cnpj TEXT NOT NULL DEFAULT '',
    telefone TEXT NOT NULL DEFAULT '',
    whatsapp TEXT NOT NULL DEFAULT '',
    email TEXT NOT NULL DEFAULT '',
    endereco TEXT NOT NULL DEFAULT '',
    horario TEXT NOT NULL DEFAULT '',
    logo_path TEXT NOT NULL DEFAULT '',
    cor_primaria TEXT NOT NULL DEFAULT '#111827',
    cor_secundaria TEXT NOT NULL DEFAULT '#FF6A00'
);

CREATE TABLE usuarios (
    id TEXT PRIMARY KEY,
    nome TEXT NOT NULL,
    login TEXT NOT NULL UNIQUE COLLATE NOCASE,
    senha_hash TEXT NOT NULL,
    sal TEXT NOT NULL,
    papel TEXT NOT NULL,
    ativo INTEGER NOT NULL DEFAULT 1,
    criado_em TEXT NOT NULL
);

CREATE TABLE auditoria (
    id TEXT PRIMARY KEY,
    quando TEXT NOT NULL,
    usuario TEXT NOT NULL DEFAULT '',
    acao TEXT NOT NULL,
    entidade TEXT NOT NULL DEFAULT '',
    entidade_id TEXT NOT NULL DEFAULT '',
    detalhe TEXT NOT NULL DEFAULT ''
);
CREATE INDEX ix_auditoria_quando ON auditoria (quando);

CREATE TABLE clientes (
    id TEXT PRIMARY KEY,
    nome TEXT NOT NULL,
    tipo TEXT NOT NULL DEFAULT 'PF',
    documento TEXT NOT NULL DEFAULT '',
    telefone TEXT NOT NULL DEFAULT '',
    whatsapp TEXT NOT NULL DEFAULT '',
    email TEXT NOT NULL DEFAULT '',
    endereco TEXT NOT NULL DEFAULT '',
    observacoes TEXT NOT NULL DEFAULT '',
    consentimento INTEGER NOT NULL DEFAULT 0,
    ativo INTEGER NOT NULL DEFAULT 1,
    criado_em TEXT NOT NULL
);
CREATE INDEX ix_clientes_nome ON clientes (nome);
CREATE INDEX ix_clientes_doc ON clientes (documento);

CREATE TABLE veiculos (
    id TEXT PRIMARY KEY,
    cliente_id TEXT NOT NULL REFERENCES clientes(id),
    placa TEXT NOT NULL,
    marca TEXT NOT NULL DEFAULT '',
    modelo TEXT NOT NULL DEFAULT '',
    ano_fab INTEGER,
    ano_mod INTEGER,
    versao TEXT NOT NULL DEFAULT '',
    motor TEXT NOT NULL DEFAULT '',
    combustivel TEXT NOT NULL DEFAULT '',
    cambio TEXT NOT NULL DEFAULT '',
    km INTEGER,
    chassi TEXT NOT NULL DEFAULT '',
    cor TEXT NOT NULL DEFAULT '',
    observacoes TEXT NOT NULL DEFAULT '',
    ativo INTEGER NOT NULL DEFAULT 1,
    criado_em TEXT NOT NULL
);
CREATE INDEX ix_veiculos_cliente ON veiculos (cliente_id);
CREATE INDEX ix_veiculos_placa ON veiculos (placa);

CREATE TABLE produtos (
    id TEXT PRIMARY KEY,
    sku TEXT NOT NULL DEFAULT '',
    ean TEXT NOT NULL DEFAULT '',
    cod_fabricante TEXT NOT NULL DEFAULT '',
    oem TEXT NOT NULL DEFAULT '',
    nome TEXT NOT NULL,
    marca TEXT NOT NULL DEFAULT '',
    categoria TEXT NOT NULL DEFAULT '',
    unidade TEXT NOT NULL DEFAULT 'UN',
    custo_centavos INTEGER NOT NULL DEFAULT 0,
    preco_centavos INTEGER NOT NULL DEFAULT 0,
    estoque_min INTEGER NOT NULL DEFAULT 0,
    estoque_max INTEGER NOT NULL DEFAULT 0,
    localizacao TEXT NOT NULL DEFAULT '',
    fornecedor TEXT NOT NULL DEFAULT '',
    ativo INTEGER NOT NULL DEFAULT 1,
    criado_em TEXT NOT NULL
);
CREATE INDEX ix_produtos_nome ON produtos (nome);
CREATE INDEX ix_produtos_ean ON produtos (ean);
CREATE INDEX ix_produtos_sku ON produtos (sku);

CREATE TABLE produto_compat (
    id TEXT PRIMARY KEY,
    produto_id TEXT NOT NULL REFERENCES produtos(id),
    marca_veiculo TEXT NOT NULL DEFAULT '',
    modelo TEXT NOT NULL DEFAULT '',
    ano_de INTEGER,
    ano_ate INTEGER,
    motorizacao TEXT NOT NULL DEFAULT '',
    posicao TEXT NOT NULL DEFAULT ''
);

CREATE TABLE movimentos (
    id TEXT PRIMARY KEY,
    produto_id TEXT NOT NULL REFERENCES produtos(id),
    delta INTEGER NOT NULL,
    custo_unit_centavos INTEGER NOT NULL DEFAULT 0,
    tipo TEXT NOT NULL,
    origem_tipo TEXT NOT NULL DEFAULT '',
    origem_id TEXT NOT NULL DEFAULT '',
    motivo TEXT NOT NULL DEFAULT '',
    usuario TEXT NOT NULL DEFAULT '',
    quando TEXT NOT NULL
);
CREATE INDEX ix_mov_produto ON movimentos (produto_id);
CREATE INDEX ix_mov_quando ON movimentos (quando);

CREATE TABLE vendas (
    id TEXT PRIMARY KEY,
    numero INTEGER NOT NULL,
    cliente_id TEXT REFERENCES clientes(id),
    subtotal_centavos INTEGER NOT NULL DEFAULT 0,
    desconto_centavos INTEGER NOT NULL DEFAULT 0,
    total_centavos INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'aberta',
    caixa_id TEXT,
    operador TEXT NOT NULL DEFAULT '',
    criada_em TEXT NOT NULL,
    fechada_em TEXT,
    cancelada_em TEXT,
    motivo_cancelamento TEXT NOT NULL DEFAULT '',
    chave_idempotencia TEXT UNIQUE
);
CREATE UNIQUE INDEX ux_vendas_numero ON vendas (numero);

CREATE TABLE venda_itens (
    id TEXT PRIMARY KEY,
    venda_id TEXT NOT NULL REFERENCES vendas(id),
    produto_id TEXT NOT NULL REFERENCES produtos(id),
    descricao TEXT NOT NULL,
    qtd INTEGER NOT NULL,
    preco_unit_centavos INTEGER NOT NULL,
    custo_unit_centavos INTEGER NOT NULL DEFAULT 0,
    desconto_centavos INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX ix_itens_venda ON venda_itens (venda_id);

CREATE TABLE pagamentos (
    id TEXT PRIMARY KEY,
    venda_id TEXT REFERENCES vendas(id),
    os_id TEXT,
    forma TEXT NOT NULL,
    valor_centavos INTEGER NOT NULL,
    quando TEXT NOT NULL
);

CREATE TABLE caixas (
    id TEXT PRIMARY KEY,
    aberto_em TEXT NOT NULL,
    fechado_em TEXT,
    valor_abertura_centavos INTEGER NOT NULL DEFAULT 0,
    valor_fechamento_centavos INTEGER,
    diferenca_centavos INTEGER,
    operador TEXT NOT NULL DEFAULT '',
    observacoes TEXT NOT NULL DEFAULT ''
);

CREATE TABLE caixa_movs (
    id TEXT PRIMARY KEY,
    caixa_id TEXT NOT NULL REFERENCES caixas(id),
    tipo TEXT NOT NULL,
    valor_centavos INTEGER NOT NULL,
    motivo TEXT NOT NULL DEFAULT '',
    quando TEXT NOT NULL,
    usuario TEXT NOT NULL DEFAULT ''
);

CREATE TABLE ordens (
    id TEXT PRIMARY KEY,
    numero INTEGER NOT NULL,
    cliente_id TEXT NOT NULL REFERENCES clientes(id),
    veiculo_id TEXT NOT NULL REFERENCES veiculos(id),
    km_entrada INTEGER,
    queixa TEXT NOT NULL DEFAULT '',
    diagnostico TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'aberta',
    responsavel TEXT NOT NULL DEFAULT '',
    mecanico TEXT NOT NULL DEFAULT '',
    prazo TEXT,
    aberta_em TEXT NOT NULL,
    concluida_em TEXT,
    entregue_em TEXT,
    cancelada_em TEXT,
    motivo_cancelamento TEXT NOT NULL DEFAULT '',
    observacoes TEXT NOT NULL DEFAULT ''
);
CREATE UNIQUE INDEX ux_ordens_numero ON ordens (numero);
CREATE INDEX ix_ordens_status ON ordens (status);

CREATE TABLE os_servicos (
    id TEXT PRIMARY KEY,
    os_id TEXT NOT NULL REFERENCES ordens(id),
    descricao TEXT NOT NULL,
    horas REAL NOT NULL DEFAULT 0,
    valor_mao_obra_centavos INTEGER NOT NULL DEFAULT 0,
    responsavel TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'previsto',
    aprovado INTEGER NOT NULL DEFAULT 0,
    executado_em TEXT
);
CREATE INDEX ix_serv_os ON os_servicos (os_id);

CREATE TABLE os_pecas (
    id TEXT PRIMARY KEY,
    os_id TEXT NOT NULL REFERENCES ordens(id),
    produto_id TEXT NOT NULL REFERENCES produtos(id),
    descricao TEXT NOT NULL,
    qtd INTEGER NOT NULL,
    preco_unit_centavos INTEGER NOT NULL,
    custo_unit_centavos INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'prevista',
    baixada INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX ix_pecas_os ON os_pecas (os_id);

CREATE TABLE os_checklist (
    id TEXT PRIMARY KEY,
    os_id TEXT NOT NULL REFERENCES ordens(id),
    item TEXT NOT NULL,
    estado TEXT NOT NULL DEFAULT 'ok',
    observacao TEXT NOT NULL DEFAULT ''
);
CREATE INDEX ix_check_os ON os_checklist (os_id);

CREATE TABLE orcamentos (
    id TEXT PRIMARY KEY,
    os_id TEXT NOT NULL REFERENCES ordens(id),
    versao INTEGER NOT NULL,
    total_pecas_centavos INTEGER NOT NULL DEFAULT 0,
    total_mao_centavos INTEGER NOT NULL DEFAULT 0,
    desconto_centavos INTEGER NOT NULL DEFAULT 0,
    total_centavos INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'rascunho',
    criado_em TEXT NOT NULL,
    valido_ate TEXT,
    token TEXT,
    aprovado_em TEXT,
    aprovado_por TEXT NOT NULL DEFAULT ''
);
CREATE INDEX ix_orc_os ON orcamentos (os_id);

CREATE TABLE agenda (
    id TEXT PRIMARY KEY,
    cliente_id TEXT REFERENCES clientes(id),
    veiculo_id TEXT REFERENCES veiculos(id),
    inicio TEXT NOT NULL,
    fim TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'solicitado',
    descricao TEXT NOT NULL DEFAULT '',
    os_id TEXT,
    criado_em TEXT NOT NULL
);

CREATE TABLE sync_outbox (
    id TEXT PRIMARY KEY,
    tipo TEXT NOT NULL,
    payload TEXT NOT NULL,
    criado_em TEXT NOT NULL,
    tentativas INTEGER NOT NULL DEFAULT 0,
    ultimo_erro TEXT NOT NULL DEFAULT '',
    enviado_em TEXT,
    chave_idempotencia TEXT NOT NULL UNIQUE
);

CREATE TABLE ia_conversas (
    id TEXT PRIMARY KEY,
    quando TEXT NOT NULL,
    usuario TEXT NOT NULL DEFAULT '',
    pergunta TEXT NOT NULL,
    resposta TEXT NOT NULL,
    ferramentas TEXT NOT NULL DEFAULT '',
    recusada INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE configuracoes (
    chave TEXT PRIMARY KEY,
    valor TEXT NOT NULL DEFAULT ''
);
"""

MIGRACOES = {1: ESQUEMA_V1}


ESQUEMA_V2 = """
CREATE TABLE fornecedores (
    id TEXT PRIMARY KEY,
    nome TEXT NOT NULL,
    cnpj TEXT NOT NULL DEFAULT '',
    telefone TEXT NOT NULL DEFAULT '',
    email TEXT NOT NULL DEFAULT '',
    contato TEXT NOT NULL DEFAULT '',
    prazo_dias INTEGER NOT NULL DEFAULT 0,
    observacoes TEXT NOT NULL DEFAULT '',
    ativo INTEGER NOT NULL DEFAULT 1,
    criado_em TEXT NOT NULL
);
CREATE INDEX ix_forn_nome ON fornecedores (nome);

CREATE TABLE compras (
    id TEXT PRIMARY KEY,
    numero INTEGER NOT NULL,
    fornecedor_id TEXT NOT NULL REFERENCES fornecedores(id),
    status TEXT NOT NULL DEFAULT 'pedido',
    data_pedido TEXT NOT NULL,
    previsao TEXT,
    data_recebimento TEXT,
    total_centavos INTEGER NOT NULL DEFAULT 0,
    observacoes TEXT NOT NULL DEFAULT '',
    usuario TEXT NOT NULL DEFAULT ''
);
CREATE UNIQUE INDEX ux_compras_numero ON compras (numero);

CREATE TABLE compra_itens (
    id TEXT PRIMARY KEY,
    compra_id TEXT NOT NULL REFERENCES compras(id),
    produto_id TEXT NOT NULL REFERENCES produtos(id),
    descricao TEXT NOT NULL,
    qtd_pedida INTEGER NOT NULL,
    qtd_recebida INTEGER NOT NULL DEFAULT 0,
    custo_unit_centavos INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX ix_compra_itens ON compra_itens (compra_id);

CREATE TABLE contas (
    id TEXT PRIMARY KEY,
    tipo TEXT NOT NULL,
    descricao TEXT NOT NULL,
    parceiro TEXT NOT NULL DEFAULT '',
    origem_tipo TEXT NOT NULL DEFAULT '',
    origem_id TEXT NOT NULL DEFAULT '',
    criado_em TEXT NOT NULL,
    ativo INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE conta_parcelas (
    id TEXT PRIMARY KEY,
    conta_id TEXT NOT NULL REFERENCES contas(id),
    numero INTEGER NOT NULL,
    vencimento TEXT NOT NULL,
    valor_centavos INTEGER NOT NULL,
    pago_em TEXT,
    valor_pago_centavos INTEGER NOT NULL DEFAULT 0,
    forma TEXT NOT NULL DEFAULT ''
);
CREATE INDEX ix_parc_conta ON conta_parcelas (conta_id);
CREATE INDEX ix_parc_venc ON conta_parcelas (vencimento);

CREATE TABLE despesas (
    id TEXT PRIMARY KEY,
    descricao TEXT NOT NULL,
    categoria TEXT NOT NULL DEFAULT '',
    valor_centavos INTEGER NOT NULL,
    data TEXT NOT NULL,
    conta_id TEXT,
    criado_em TEXT NOT NULL
);
"""

MIGRACOES[2] = ESQUEMA_V2


ESQUEMA_V3 = """
CREATE TABLE lotes_ia (
    id TEXT PRIMARY KEY,
    quando TEXT NOT NULL,
    usuario TEXT NOT NULL DEFAULT '',
    descricao TEXT NOT NULL,
    dados TEXT NOT NULL,
    desfeito INTEGER NOT NULL DEFAULT 0,
    desfeito_em TEXT
);
"""

MIGRACOES[3] = ESQUEMA_V3


# Mercado Livre: vínculo do anúncio, canal da venda e idempotência do pedido.
# O esquema estava na v3 quando esta fatia entrou; por isso ela é a v4.
ESQUEMA_V4 = """
ALTER TABLE produtos ADD COLUMN ml_item_id TEXT NOT NULL DEFAULT '';
ALTER TABLE produtos ADD COLUMN ml_variation_id TEXT NOT NULL DEFAULT '';
ALTER TABLE produtos ADD COLUMN ml_status TEXT NOT NULL DEFAULT '';
ALTER TABLE vendas ADD COLUMN canal TEXT NOT NULL DEFAULT 'balcao';
ALTER TABLE vendas ADD COLUMN venda_externa_id TEXT;
CREATE UNIQUE INDEX ux_vendas_externa ON vendas (venda_externa_id);
CREATE INDEX ix_produtos_ml ON produtos (ml_item_id);

CREATE TABLE ml_config (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    client_id TEXT NOT NULL DEFAULT '',
    client_secret_cifrado TEXT NOT NULL DEFAULT '',
    redirect_uri TEXT NOT NULL DEFAULT '',
    access_token_cifrado TEXT NOT NULL DEFAULT '',
    refresh_token_cifrado TEXT NOT NULL DEFAULT '',
    expira_em TEXT,
    user_id TEXT NOT NULL DEFAULT '',
    conectado_em TEXT,
    atualizado_em TEXT,
    ultima_sync TEXT,
    ultimo_erro TEXT NOT NULL DEFAULT ''
);

CREATE TABLE ml_pedidos (
    order_id TEXT PRIMARY KEY,
    status TEXT NOT NULL DEFAULT '',
    payload TEXT NOT NULL DEFAULT '',
    importado_em TEXT,
    venda_id TEXT,
    ultimo_erro TEXT NOT NULL DEFAULT ''
);
CREATE INDEX ix_ml_pedidos_importado ON ml_pedidos (importado_em);
"""

MIGRACOES[4] = ESQUEMA_V4


# Produtos: data da compra para o dono acompanhar quando a peça foi adquirida.
# Texto ISO 'AAAA-MM-DD'; vazio = não informada. Excluir produto é exclusão
# lógica (ativo = 0), então nenhuma coluna nova é necessária para isso.
ESQUEMA_V5 = """
ALTER TABLE produtos ADD COLUMN data_compra TEXT NOT NULL DEFAULT '';
"""

MIGRACOES[5] = ESQUEMA_V5


# Marca do cliente: rodapé dos impressos, tipo de negócio e cores padrão Torqa.
# Bancos antigos que ainda estavam com a dupla azul antiga passam para preto/laranja;
# quem já personalizou as cores mantém as suas.
ESQUEMA_V6 = """
ALTER TABLE empresa ADD COLUMN rodape TEXT NOT NULL DEFAULT '';
ALTER TABLE empresa ADD COLUMN tipo_negocio TEXT NOT NULL DEFAULT 'ambos';
UPDATE empresa SET cor_primaria='#111827', cor_secundaria='#FF6A00'
 WHERE cor_primaria='#1B2A41' AND cor_secundaria='#2563EB';
"""

MIGRACOES[6] = ESQUEMA_V6


# Catálogo de serviços (mão de obra) para o CRUD de Serviços e para preencher a OS.
ESQUEMA_V7 = """
CREATE TABLE IF NOT EXISTS servicos (
    id TEXT PRIMARY KEY,
    nome TEXT NOT NULL,
    descricao TEXT NOT NULL DEFAULT '',
    horas REAL NOT NULL DEFAULT 1,
    preco_centavos INTEGER NOT NULL DEFAULT 0,
    ativo INTEGER NOT NULL DEFAULT 1,
    criado_em TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_servicos_nome ON servicos (nome);
ALTER TABLE produtos ADD COLUMN ncm TEXT NOT NULL DEFAULT '';
"""

MIGRACOES[7] = ESQUEMA_V7


def _abrir_cripto(caminho: str, timeout: int = 15):
    """Abre um banco criptografado. A primeira leitura valida a chave."""
    if _sqlcipher is None:
        raise ChaveInvalida('SQLCipher não está disponível nesta instalação.')
    con = _sqlcipher.connect(caminho, timeout=timeout, isolation_level=None)
    try:
        con.execute(f"PRAGMA key = '{seguranca_banco.chave_banco()}'")
        con.execute('SELECT count(*) FROM sqlite_master').fetchone()
    except Exception as exc:
        con.close()
        raise ChaveInvalida(
            'banco protegido: a chave deste computador não confere. '
            'Se o computador foi trocado, fale com o suporte (Configurações → Backup).'
        ) from exc
    con.row_factory = _sqlcipher.Row
    return con


def conectar(caminho: str) -> sqlite3.Connection:
    pasta = os.path.dirname(os.path.abspath(caminho))
    os.makedirs(pasta, exist_ok=True)
    if _sqlcipher is not None:
        con = _abrir_cripto(caminho)
    else:  # instalação sem SQLCipher: mantém SQLite comum (menos protegido)
        con = sqlite3.connect(caminho, timeout=15, isolation_level=None)
        con.row_factory = sqlite3.Row
    con.execute('PRAGMA journal_mode=WAL')
    con.execute('PRAGMA foreign_keys=ON')
    con.execute('PRAGMA busy_timeout=15000')
    return con


def conexao_copia(caminho: str):
    """Conexão de destino para backup: já nasce com a mesma proteção do banco."""
    if _sqlcipher is not None:
        return _abrir_cripto(caminho)
    con = sqlite3.connect(caminho)
    con.row_factory = sqlite3.Row
    return con


def abrir_qualquer(caminho: str, timeout: int = 15):
    """Abre criptografado; aceita SQLite comum apenas para bancos antigos."""
    if seguranca_banco.banco_criptografado(caminho):
        con = _abrir_cripto(caminho, timeout)
        con.row_factory = _sqlcipher.Row
        return con
    con = sqlite3.connect(caminho, timeout=timeout)
    con.row_factory = sqlite3.Row
    return con


def _migrar_arquivo_plano(caminho: str) -> None:
    """Converte um SQLite comum em criptografado, sem perder dados.

    Escreve num arquivo temporário, confere e só então substitui o original —
    se qualquer etapa falhar, o banco antigo continua intacto.
    """
    tmp = caminho + '.cripto'
    for sufixo in ('', '-wal', '-shm'):
        try:
            os.remove(tmp + sufixo)
        except OSError:
            pass
    origem = sqlite3.connect(caminho, timeout=15)
    destino = _abrir_cripto(tmp)
    try:
        destino.execute('BEGIN IMMEDIATE')
        try:
            for linha in origem.iterdump():
                if linha.startswith('BEGIN TRANSACTION') or linha.startswith('COMMIT'):
                    continue
                destino.execute(linha)
            destino.execute('COMMIT')
        except Exception:
            destino.execute('ROLLBACK')
            raise
    finally:
        destino.close()
        origem.close()
    ok, problemas = verificar_integridade(tmp, rapido=False)
    if not ok:
        for sufixo in ('', '-wal', '-shm'):
            try:
                os.remove(tmp + sufixo)
            except OSError:
                pass
        raise BancoCorrompido('Falha ao criptografar o banco: ' + '; '.join(problemas[:2]))
    for sufixo in ('-wal', '-shm'):
        try:
            os.remove(caminho + sufixo)
        except OSError:
            pass
    os.replace(tmp, caminho)


def migrar_backups(pasta: str) -> int:
    """Criptografa backups antigos (em SQLite comum) que estejam na pasta."""
    if _sqlcipher is None or not os.path.isdir(pasta):
        return 0
    total = 0
    for nome in os.listdir(pasta):
        if not nome.lower().endswith('.db'):
            continue
        caminho = os.path.join(pasta, nome)
        if seguranca_banco.banco_criptografado(caminho):
            continue
        try:
            _migrar_arquivo_plano(caminho)
            total += 1
        except Exception:
            pass
    return total


def verificar_integridade(caminho: str, rapido: bool = True) -> tuple[bool, list[str]]:
    """Devolve (ok, problemas). `rapido=False` faz a checagem completa."""
    if not os.path.exists(caminho):
        return False, ['arquivo do banco não existe']
    try:
        con = abrir_qualquer(caminho, timeout=10)
        try:
            pragma = 'PRAGMA quick_check' if rapido else 'PRAGMA integrity_check'
            linhas = [str(r[0]) for r in con.execute(pragma).fetchall()]
        finally:
            con.close()
    except ChaveInvalida:
        return False, ['banco protegido: a chave deste computador não confere']
    except Exception as exc:
        return False, [str(exc)]
    problemas = [x for x in linhas if x.strip().lower() != 'ok']
    return (not problemas), problemas


def exportar_plano(destino: str, con) -> str:
    """Grava uma cópia legível (SQLite comum) — suporte e integrações."""
    import copia_banco
    if os.path.exists(destino):
        os.remove(destino)
    alvo = sqlite3.connect(destino)
    try:
        copia_banco.exportar_plano(con, alvo)
    finally:
        alvo.close()
    return destino


def status_banco(caminho: str) -> dict:
    existe = os.path.exists(caminho)
    return {
        'existe': existe,
        'criptografado': seguranca_banco.banco_criptografado(caminho) if existe else False,
        'cofre': _sqlcipher is not None,
        'maquina': seguranca_banco._maquina_atual(),
    }


def versao(con: sqlite3.Connection) -> int:
    try:
        row = con.execute("SELECT valor FROM meta WHERE chave='schema'").fetchone()
        return int(row['valor']) if row else 0
    except Exception:
        return 0


def migrar(con: sqlite3.Connection) -> int:
    """Aplica as migrações pendentes e devolve a versão final."""
    atual = versao(con)
    for numero in sorted(MIGRACOES):
        if numero <= atual:
            continue
        con.execute('BEGIN IMMEDIATE')
        try:
            for parte in MIGRACOES[numero].split(';'):
                if parte.strip():
                    con.execute(parte)
            con.execute(
                "INSERT INTO meta (chave, valor) VALUES ('schema', ?) "
                'ON CONFLICT(chave) DO UPDATE SET valor=excluded.valor',
                (str(numero),),
            )
            con.execute('COMMIT')
        except Exception:
            con.execute('ROLLBACK')
            raise
        atual = numero
    return atual


def abrir(caminho: str) -> sqlite3.Connection:
    if (os.path.exists(caminho) and _sqlcipher is not None
            and not seguranca_banco.banco_criptografado(caminho)):
        _migrar_arquivo_plano(caminho)
    con = conectar(caminho)
    v = versao(con)
    if v == 0 and not _tem_tabelas(con):
        _semear(con)
    pendente = max(MIGRACOES)
    if v and v < pendente:
        _backup_antes_de_migrar(con, caminho, v, pendente)
    migrar(con)
    return con


def _backup_antes_de_migrar(con: sqlite3.Connection, caminho: str, de: int, para: int) -> str:
    """Cópia consistente do banco antes de aplicar uma migração de esquema."""
    try:
        con.execute('PRAGMA wal_checkpoint(FULL)')
    except sqlite3.Error:
        pass
    alvo = f'{caminho}.antes_v{para}_de_v{de}'
    shutil.copy2(caminho, alvo)
    return alvo


def _tem_tabelas(con: sqlite3.Connection) -> bool:
    row = con.execute(
        "SELECT COUNT(*) AS n FROM sqlite_master WHERE type='table'"
    ).fetchone()
    return bool(row['n'])


def _semear(con: sqlite3.Connection) -> None:
    con.execute('BEGIN IMMEDIATE')
    try:
        for parte in ESQUEMA_V1.split(';'):
            if parte.strip():
                con.execute(parte)
        con.execute("INSERT INTO meta (chave, valor) VALUES ('schema', '1')")
        con.execute('INSERT INTO empresa (id) VALUES (1)')
        con.execute('COMMIT')
    except Exception:
        con.execute('ROLLBACK')
        raise


def transacao(con: sqlite3.Connection):
    """Contexto de transação com escrita serializada (BEGIN IMMEDIATE)."""
    class _T:
        def __enter__(self):
            con.execute('BEGIN IMMEDIATE')
            return con

        def __exit__(self, exc_type, exc, tb):
            if exc_type:
                con.execute('ROLLBACK')
            else:
                con.execute('COMMIT')
            return False
    return _T()


def saldo(con: sqlite3.Connection, produto_id: str) -> int:
    row = con.execute(
        'SELECT COALESCE(SUM(delta), 0) AS s FROM movimentos WHERE produto_id=?',
        (produto_id,),
    ).fetchone()
    return int(row['s'])


def proximo_numero(con: sqlite3.Connection, tabela: str) -> int:
    if tabela not in ('vendas', 'ordens'):
        raise ValueError('tabela inválida')
    row = con.execute(f'SELECT COALESCE(MAX(numero), 0) + 1 AS n FROM {tabela}').fetchone()
    return int(row['n'])


def config(con: sqlite3.Connection, chave: str, padrao: str = '') -> str:
    row = con.execute('SELECT valor FROM configuracoes WHERE chave=?', (chave,)).fetchone()
    return row['valor'] if row else padrao


def definir_config(con: sqlite3.Connection, chave: str, valor: str) -> None:
    con.execute(
        'INSERT INTO configuracoes (chave, valor) VALUES (?, ?) '
        'ON CONFLICT(chave) DO UPDATE SET valor=excluded.valor',
        (chave, str(valor)),
    )
