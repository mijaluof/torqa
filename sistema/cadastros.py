"""Cadastros: clientes, veículos, produtos e compatibilidade automotiva."""

from __future__ import annotations

import re
import unicodedata
from datetime import datetime

import db
import nucleo
from nucleo import LIMITES, inteiro, texto


def sem_acento(s: str) -> str:
    s = unicodedata.normalize('NFKD', s or '')
    return ''.join(c for c in s if not unicodedata.combining(c)).lower()


# --------------------------------------------------------------------------
# Clientes
# --------------------------------------------------------------------------

def salvar_cliente(con, dados: dict, cliente_id: str | None = None) -> str:
    nucleo.exigir('cliente_editar')
    nome = texto(dados.get('nome'), 'nome', LIMITES['nome'], True)
    doc = nucleo.somente_digitos(dados.get('documento'))
    if not nucleo.documento_valido(doc):
        raise ValueError('CPF/CNPJ inválido')
    tel = texto(dados.get('telefone'), 'telefone', LIMITES['telefone'])
    email = texto(dados.get('email'), 'e-mail', LIMITES['email'])
    if not nucleo.email_valido(email):
        raise ValueError('e-mail inválido')
    obs = texto(dados.get('observacoes'), 'observações', LIMITES['observacao'])
    campos = (
        nome,
        texto(dados.get('tipo') or 'PF', 'tipo', 4),
        doc,
        tel,
        texto(dados.get('whatsapp'), 'WhatsApp', LIMITES['telefone']),
        email,
        texto(dados.get('endereco'), 'endereço', LIMITES['endereco']),
        obs,
        1 if dados.get('consentimento') else 0,
    )
    with db.transacao(con):
        if cliente_id:
            con.execute(
                'UPDATE clientes SET nome=?, tipo=?, documento=?, telefone=?, whatsapp=?, '
                'email=?, endereco=?, observacoes=?, consentimento=? WHERE id=?',
                campos + (cliente_id,),
            )
            nucleo.auditar(con, 'cliente_editado', 'cliente', cliente_id, nome)
        else:
            cliente_id = db.novo_id()
            con.execute(
                'INSERT INTO clientes (nome, tipo, documento, telefone, whatsapp, email, '
                'endereco, observacoes, consentimento, criado_em, id) '
                'VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)',
                campos + (db.agora(), cliente_id),
            )
            nucleo.auditar(con, 'cliente_criado', 'cliente', cliente_id, nome)
    return cliente_id


def buscar_clientes(con, termo: str = '', limite: int = 200):
    sql = 'SELECT * FROM clientes WHERE ativo=1'
    args: list = []
    if termo:
        sql += ' AND (nome LIKE ? OR documento LIKE ? OR telefone LIKE ?)'
        t = f'%{termo.strip()}%'
        args += [t, t, t]
    sql += ' ORDER BY nome LIMIT ?'
    args.append(int(limite))
    return con.execute(sql, args).fetchall()


def cliente(con, cliente_id: str):
    return con.execute('SELECT * FROM clientes WHERE id=?', (cliente_id,)).fetchone()


def desativar_cliente(con, cliente_id: str) -> None:
    nucleo.exigir('cliente_editar')
    with db.transacao(con):
        con.execute('UPDATE clientes SET ativo=0 WHERE id=?', (cliente_id,))
        nucleo.auditar(con, 'cliente_desativado', 'cliente', cliente_id, '')


def cliente_tem_historico(con, cliente_id: str) -> bool:
    """Histórico = OS, venda ou conta financeira ligada ao cliente."""
    c = cliente(con, cliente_id)
    if not c:
        return False
    for sql, arg in (
        ('SELECT 1 FROM ordens WHERE cliente_id=? LIMIT 1', (cliente_id,)),
        ('SELECT 1 FROM vendas WHERE cliente_id=? LIMIT 1', (cliente_id,)),
        ('SELECT 1 FROM contas WHERE parceiro=? COLLATE NOCASE AND tipo=\'receber\' LIMIT 1', (c['nome'],)),
    ):
        if con.execute(sql, arg).fetchone():
            return True
    return False


def excluir_cliente(con, cliente_id: str) -> dict:
    """Exclui cliente: com histórico, desativa e anonimiza; sem histórico, apaga de verdade."""
    nucleo.exigir('cliente_editar')
    c = cliente(con, cliente_id)
    if not c:
        raise ValueError('cliente inexistente')
    historico = cliente_tem_historico(con, cliente_id)
    with db.transacao(con):
        if historico:
            anon = f'Cliente removido #{cliente_id[:6]}'
            con.execute(
                'UPDATE clientes SET nome=?, documento=?, telefone=?, whatsapp=?, email=?, '
                'endereco=?, observacoes=?, consentimento=0, ativo=0 WHERE id=?',
                (anon, '', '', '', '', '', '', cliente_id),
            )
            nucleo.auditar(con, 'cliente_desativado', 'cliente', cliente_id,
                           'histórico preservado; dados pessoais anonimizados')
            return {'acao': 'anonimizado', 'historico': True, 'nome': anon}
        con.execute(
            'DELETE FROM agenda WHERE cliente_id=? OR veiculo_id IN '
            '(SELECT id FROM veiculos WHERE cliente_id=?)', (cliente_id, cliente_id))
        con.execute('DELETE FROM veiculos WHERE cliente_id=?', (cliente_id,))
        con.execute('DELETE FROM clientes WHERE id=?', (cliente_id,))
        nucleo.auditar(con, 'cliente_excluido', 'cliente', cliente_id, f'{c["nome"]} · excluído definitivamente')
    return {'acao': 'excluido', 'historico': False, 'nome': c['nome']}


# --------------------------------------------------------------------------
# Veículos
# --------------------------------------------------------------------------

def salvar_veiculo(con, dados: dict, veiculo_id: str | None = None) -> str:
    nucleo.exigir('cliente_editar')
    cliente_id = dados.get('cliente_id')
    if not cliente_id or not cliente(con, cliente_id):
        raise ValueError('selecione o cliente do veículo')
    placa = nucleo.placa_normalizada(dados.get('placa'))
    if not placa:
        raise ValueError('placa é obrigatória')
    campos = (
        cliente_id,
        placa,
        texto(dados.get('marca'), 'marca', 40),
        texto(dados.get('modelo'), 'modelo', 60),
        inteiro(dados.get('ano_fab'), 'ano', 1900, 2100) if dados.get('ano_fab') else None,
        inteiro(dados.get('ano_mod'), 'ano', 1900, 2100) if dados.get('ano_mod') else None,
        texto(dados.get('versao'), 'versão', 60),
        texto(dados.get('motor'), 'motor', 40),
        texto(dados.get('combustivel'), 'combustível', 20),
        texto(dados.get('cambio'), 'câmbio', 20),
        inteiro(dados.get('km'), 'quilometragem', 0, 5_000_000) if dados.get('km') else None,
        texto(dados.get('chassi'), 'chassi', 30),
        texto(dados.get('cor'), 'cor', 30),
        texto(dados.get('observacoes'), 'observações', LIMITES['observacao']),
    )
    with db.transacao(con):
        if veiculo_id:
            con.execute(
                'UPDATE veiculos SET cliente_id=?, placa=?, marca=?, modelo=?, ano_fab=?, '
                'ano_mod=?, versao=?, motor=?, combustivel=?, cambio=?, km=?, chassi=?, '
                'cor=?, observacoes=? WHERE id=?',
                campos + (veiculo_id,),
            )
            nucleo.auditar(con, 'veiculo_editado', 'veiculo', veiculo_id, placa)
        else:
            veiculo_id = db.novo_id()
            con.execute(
                'INSERT INTO veiculos (cliente_id, placa, marca, modelo, ano_fab, ano_mod, '
                'versao, motor, combustivel, cambio, km, chassi, cor, observacoes, '
                'criado_em, id) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)',
                campos + (db.agora(), veiculo_id),
            )
            nucleo.auditar(con, 'veiculo_criado', 'veiculo', veiculo_id, placa)
    return veiculo_id


def buscar_veiculos(con, termo: str = '', cliente_id: str | None = None, limite: int = 200):
    sql = (
        'SELECT v.*, c.nome AS cliente_nome FROM veiculos v '
        'JOIN clientes c ON c.id = v.cliente_id WHERE v.ativo=1'
    )
    args: list = []
    if cliente_id:
        sql += ' AND v.cliente_id=?'
        args.append(cliente_id)
    if termo:
        sql += ' AND (v.placa LIKE ? OR v.modelo LIKE ? OR v.marca LIKE ? OR c.nome LIKE ?)'
        t = f'%{termo.strip()}%'
        args += [t, t, t, t]
    sql += ' ORDER BY c.nome, v.placa LIMIT ?'
    args.append(int(limite))
    return con.execute(sql, args).fetchall()


def veiculo(con, veiculo_id: str):
    return con.execute(
        'SELECT v.*, c.nome AS cliente_nome FROM veiculos v '
        'JOIN clientes c ON c.id=v.cliente_id WHERE v.id=?',
        (veiculo_id,),
    ).fetchone()


def veiculo_tem_historico(con, veiculo_id: str) -> bool:
    return bool(con.execute('SELECT 1 FROM ordens WHERE veiculo_id=? LIMIT 1', (veiculo_id,)).fetchone())


def excluir_veiculo(con, veiculo_id: str) -> dict:
    """Exclui veículo: com OS no histórico, só desativa; sem histórico, apaga de verdade."""
    nucleo.exigir('cliente_editar')
    v = veiculo(con, veiculo_id)
    if not v:
        raise ValueError('veículo inexistente')
    historico = veiculo_tem_historico(con, veiculo_id)
    with db.transacao(con):
        if historico:
            con.execute('UPDATE veiculos SET ativo=0 WHERE id=?', (veiculo_id,))
            nucleo.auditar(con, 'veiculo_desativado', 'veiculo', veiculo_id,
                           f'{v["placa"]} · histórico de OS preservado')
            return {'acao': 'desativado', 'historico': True}
        con.execute('DELETE FROM agenda WHERE veiculo_id=?', (veiculo_id,))
        con.execute('DELETE FROM veiculos WHERE id=?', (veiculo_id,))
        nucleo.auditar(con, 'veiculo_excluido', 'veiculo', veiculo_id,
                       f'{v["placa"]} · {v["marca"]} {v["modelo"]} · excluído definitivamente')
    return {'acao': 'excluido', 'historico': False}


# --------------------------------------------------------------------------
# Produtos
# --------------------------------------------------------------------------

def data_iso(valor, campo: str = 'data') -> str:
    """Aceita 'AAAA-MM-DD' ou 'DD/MM/AAAA' e devolve sempre 'AAAA-MM-DD'.

    Vazio continua vazio (data não informada). Data impossível é recusada.
    """
    s = '' if valor is None else str(valor).strip()
    if not s:
        return ''
    for formato in ('%Y-%m-%d', '%d/%m/%Y', '%d-%m-%Y',
                    '%Y-%m-%d %H:%M:%S', '%d/%m/%Y %H:%M:%S'):
        try:
            d = datetime.strptime(s, formato)
            break
        except ValueError:
            continue
    else:
        raise ValueError(f'{campo} inválida; use DD/MM/AAAA')
    if not (1900 <= d.year <= 2100):
        raise ValueError(f'{campo} fora do intervalo aceito (1900 a 2100)')
    return d.strftime('%Y-%m-%d')


def salvar_produto(con, dados: dict, produto_id: str | None = None) -> str:
    nucleo.exigir('produto_editar')
    nome = texto(dados.get('nome'), 'nome', LIMITES['nome'], True)
    custo = nucleo.para_centavos(dados.get('custo'))
    preco = nucleo.para_centavos(dados.get('preco'))
    if custo < 0 or preco < 0:
        raise ValueError('custo e preço não podem ser negativos')
    if preco > 0 and custo > preco * 10:
        raise ValueError('custo absurdo em relação ao preço de venda')
    campos = (
        texto(dados.get('sku'), 'SKU', LIMITES['codigo']),
        texto(dados.get('ean'), 'EAN', LIMITES['codigo']),
        texto(dados.get('cod_fabricante'), 'código do fabricante', LIMITES['codigo']),
        texto(dados.get('oem'), 'código OEM', LIMITES['codigo']),
        texto(dados.get('ncm'), 'NCM', 20),
        nome,
        texto(dados.get('marca'), 'marca', 60),
        texto(dados.get('categoria'), 'categoria', LIMITES['categoria']),
        texto(dados.get('unidade') or 'UN', 'unidade', 6),
        custo,
        preco,
        inteiro(dados.get('estoque_min'), 'estoque mínimo', 0, 1_000_000),
        inteiro(dados.get('estoque_max'), 'estoque máximo', 0, 1_000_000),
        texto(dados.get('localizacao'), 'localização', 60),
        texto(dados.get('fornecedor'), 'fornecedor', 80),
        data_iso(dados.get('data_compra'), 'data da compra'),
    )
    with db.transacao(con):
        if produto_id:
            con.execute(
                'UPDATE produtos SET sku=?, ean=?, cod_fabricante=?, oem=?, ncm=?, nome=?, marca=?, '
                'categoria=?, unidade=?, custo_centavos=?, preco_centavos=?, estoque_min=?, '
                'estoque_max=?, localizacao=?, fornecedor=?, data_compra=? WHERE id=?',
                campos + (produto_id,),
            )
            nucleo.auditar(con, 'produto_editado', 'produto', produto_id, nome)
        else:
            produto_id = db.novo_id()
            con.execute(
                'INSERT INTO produtos (sku, ean, cod_fabricante, oem, ncm, nome, marca, categoria, '
                'unidade, custo_centavos, preco_centavos, estoque_min, estoque_max, '
                'localizacao, fornecedor, data_compra, criado_em, id) '
                'VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)',
                campos + (db.agora(), produto_id),
            )
            nucleo.auditar(con, 'produto_criado', 'produto', produto_id, nome)
    return produto_id


def produto(con, produto_id: str):
    return con.execute('SELECT * FROM produtos WHERE id=?', (produto_id,)).fetchone()


def desativar_produto(con, produto_id: str, motivo: str = '') -> None:
    """Exclui o produto do catálogo sem apagar o histórico (exclusão lógica).

    `ativo = 0` tira o produto das buscas, vendas, OS e compras novas. O cadastro,
    o saldo e todos os movimentos de estoque continuam intactos, então vendas,
    OS e relatórios antigos seguem sabendo o nome e o custo da peça. A ação pode
    ser revertida em `reativar_produto` e fica na auditoria.
    """
    nucleo.exigir('produto_editar')
    motivo_txt = texto(motivo, 'motivo', 300)
    with db.transacao(con):
        p = con.execute('SELECT * FROM produtos WHERE id=?', (produto_id,)).fetchone()
        if not p:
            raise ValueError('produto inexistente')
        if not p['ativo']:
            raise ValueError('produto já está desativado')
        con.execute('UPDATE produtos SET ativo=0 WHERE id=?', (produto_id,))
        saldo = db.saldo(con, produto_id)
        detalhe = f'{p["nome"]} · saldo preservado: {saldo} un. · histórico mantido'
        if motivo_txt:
            detalhe += f' · motivo: {motivo_txt}'
        nucleo.auditar(con, 'produto_desativado', 'produto', produto_id, detalhe)


def produto_tem_historico(con, produto_id: str) -> bool:
    """Histórico = movimentação de estoque, venda, OS ou compra."""
    for tabela in ('movimentos', 'venda_itens', 'os_pecas', 'compra_itens'):
        if con.execute(f'SELECT 1 FROM {tabela} WHERE produto_id=? LIMIT 1', (produto_id,)).fetchone():
            return True
    return False


def excluir_produto(con, produto_id: str) -> dict:
    """Com histórico, desativa (histórico intacto); sem histórico, apaga o cadastro de verdade."""
    nucleo.exigir('produto_editar')
    p = produto(con, produto_id)
    if not p:
        raise ValueError('produto inexistente')
    if produto_tem_historico(con, produto_id):
        if p['ativo']:
            desativar_produto(con, produto_id)
        return {'acao': 'desativado', 'historico': True, 'nome': p['nome']}
    with db.transacao(con):
        con.execute('DELETE FROM produto_compat WHERE produto_id=?', (produto_id,))
        con.execute('DELETE FROM produtos WHERE id=?', (produto_id,))
        nucleo.auditar(con, 'produto_excluido', 'produto', produto_id,
                       f'{p["nome"]} · excluído definitivamente (sem histórico)')
    return {'acao': 'excluido', 'historico': False, 'nome': p['nome']}


def reativar_produto(con, produto_id: str) -> None:
    """Devolve ao catálogo um produto desativado, com o mesmo id e histórico."""
    nucleo.exigir('produto_editar')
    with db.transacao(con):
        p = con.execute('SELECT * FROM produtos WHERE id=?', (produto_id,)).fetchone()
        if not p:
            raise ValueError('produto inexistente')
        if p['ativo']:
            raise ValueError('produto já está ativo')
        con.execute('UPDATE produtos SET ativo=1 WHERE id=?', (produto_id,))
        nucleo.auditar(con, 'produto_reativado', 'produto', produto_id, p['nome'])


def saldo_produto(con, produto_id: str) -> int:
    return db.saldo(con, produto_id)


def buscar_produtos(con, termo: str = '', limite: int = 300, compat_veiculo: dict | None = None,
                    incluir_inativos: bool = False):
    """Busca tolerante por nome, códigos, marca, categoria e compatibilidade.

    Por padrão só devolve produtos ativos (vendas, OS, IA e importação dependem
    disso). A tela de Produtos pode pedir `incluir_inativos=True` para mostrar e
    reativar itens excluídos.
    """
    filtro = '' if incluir_inativos else 'p.ativo=1 AND '
    sql = ('SELECT p.*, COALESCE((SELECT SUM(delta) FROM movimentos m WHERE m.produto_id=p.id),0) AS saldo '
           f'FROM produtos p WHERE {filtro}1=1')
    args: list = []
    termo = (termo or '').strip()
    if termo:
        palavras = [sem_acento(p) for p in re.split(r'\s+', termo) if p]
        # Pré-filtro amplo no SQL; o ranqueamento fino é feito abaixo.
        sql += ' AND (' + ' OR '.join(
            ['p.nome LIKE ? OR p.marca LIKE ? OR p.categoria LIKE ? OR p.ean LIKE ? OR p.sku LIKE ? OR p.oem LIKE ?']
            * len(palavras)
        ) + ')'
        for p in palavras:
            t = f'%{p}%'
            args += [t] * 6
    sql += ' ORDER BY p.nome LIMIT ?'
    args.append(int(max(limite * 5, 500)))
    linhas = con.execute(sql, args).fetchall()

    if compat_veiculo:
        ids = {
            r['produto_id'] for r in con.execute(
                'SELECT produto_id FROM produto_compat WHERE (?=\'\' OR marca_veiculo=\'\' OR marca_veiculo=?) '
                'AND (?=\'\' OR modelo=\'\' OR modelo=?)',
                (
                    compat_veiculo.get('marca', ''), compat_veiculo.get('marca', ''),
                    compat_veiculo.get('modelo', ''), compat_veiculo.get('modelo', ''),
                ),
            ).fetchall()
        }
        if ids:
            linhas = [r for r in linhas if r['id'] in ids] or linhas

    if termo:
        palavras = [sem_acento(p) for p in re.split(r'\s+', termo) if p]

        def pontuar(r):
            alvo = sem_acento(' '.join([
                r['nome'], r['marca'], r['categoria'], r['ean'], r['sku'], r['oem'],
                r['cod_fabricante'],
            ]))
            if all(p in alvo for p in palavras):
                base = 10
            else:
                base = sum(1 for p in palavras if p in alvo)
                if base == 0:
                    return -1
            if alvo.startswith(palavras[0]):
                base += 3
            return base

        linhas = sorted(
            [(pontuar(r), r) for r in linhas if pontuar(r) > 0],
            key=lambda x: (-x[0], x[1]['nome']),
        )
        linhas = [r for _, r in linhas]
    return linhas[:limite]


def compatibilidades(con, produto_id: str):
    return con.execute(
        'SELECT * FROM produto_compat WHERE produto_id=? ORDER BY marca_veiculo, modelo',
        (produto_id,),
    ).fetchall()


def salvar_compatibilidade(con, produto_id: str, dados: dict) -> str:
    nucleo.exigir('produto_editar')
    if not produto(con, produto_id):
        raise ValueError('produto inexistente')
    cid = db.novo_id()
    with db.transacao(con):
        con.execute(
            'INSERT INTO produto_compat (id, produto_id, marca_veiculo, modelo, ano_de, '
            'ano_ate, motorizacao, posicao) VALUES (?, ?, ?, ?, ?, ?, ?, ?)',
            (
                cid, produto_id,
                texto(dados.get('marca_veiculo'), 'marca do veículo', 40),
                texto(dados.get('modelo'), 'modelo', 60),
                inteiro(dados.get('ano_de'), 'ano inicial', 1900, 2100) if dados.get('ano_de') else None,
                inteiro(dados.get('ano_ate'), 'ano final', 1900, 2100) if dados.get('ano_ate') else None,
                texto(dados.get('motorizacao'), 'motorização', 40),
                texto(dados.get('posicao'), 'posição', 40),
            ),
        )
    return cid


def produtos_abaixo_minimo(con):
    return con.execute(
        'SELECT p.*, COALESCE((SELECT SUM(delta) FROM movimentos m WHERE m.produto_id=p.id),0) AS saldo '
        'FROM produtos p WHERE p.ativo=1 AND p.estoque_min > 0 '
        'AND COALESCE((SELECT SUM(delta) FROM movimentos m WHERE m.produto_id=p.id),0) <= p.estoque_min '
        'ORDER BY (p.estoque_min - COALESCE((SELECT SUM(delta) FROM movimentos m WHERE m.produto_id=p.id),0)) DESC'
    ).fetchall()
