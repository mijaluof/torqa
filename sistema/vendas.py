"""Ponto de venda de balcão e caixa.

A venda é finalizada em uma única transação: valida, grava itens, baixa estoque,
registra pagamentos e o movimento de caixa. Se qualquer passo falhar, nada fica
gravado. A chave de idempotência impede venda duplicada por clique duplo.
"""

from __future__ import annotations

import json
from datetime import date, timedelta

import db
import estoque
import nucleo


class VendaInvalida(Exception):
    pass


FORMAS = ('dinheiro', 'pix', 'debito', 'credito', 'outros')


# --------------------------------------------------------------------------
# Caixa
# --------------------------------------------------------------------------

def caixa_aberto(con):
    return con.execute('SELECT * FROM caixas WHERE fechado_em IS NULL ORDER BY aberto_em DESC LIMIT 1').fetchone()


def abrir_caixa(con, valor_abertura, observacoes: str = '') -> str:
    nucleo.exigir('vender')
    valor = nucleo.para_centavos(valor_abertura)
    if valor < 0:
        raise ValueError('valor de abertura inválido')
    with db.transacao(con):
        if caixa_aberto(con):
            raise VendaInvalida('Já existe um caixa aberto')
        cid = db.novo_id()
        con.execute(
            'INSERT INTO caixas (id, aberto_em, valor_abertura_centavos, operador, observacoes) '
            'VALUES (?, ?, ?, ?, ?)',
            (cid, db.agora(), valor, nucleo.nome_usuario(), nucleo.texto(observacoes, 'observações', 500)),
        )
        nucleo.auditar(con, 'caixa_aberto', 'caixa', cid, nucleo.reais(valor))
    return cid


def resumo_caixa(con, caixa_id: str) -> dict:
    c = con.execute('SELECT * FROM caixas WHERE id=?', (caixa_id,)).fetchone()
    if not c:
        raise ValueError('caixa não encontrado')
    vendas_dinheiro = con.execute(
        "SELECT COALESCE(SUM(valor_centavos),0) AS v FROM pagamentos WHERE forma='dinheiro' "
        "AND venda_id IN (SELECT id FROM vendas WHERE caixa_id=? AND status='fechada')",
        (caixa_id,),
    ).fetchone()['v']
    vendas_total = con.execute(
        "SELECT COALESCE(SUM(total_centavos),0) AS v, COUNT(*) AS n FROM vendas "
        "WHERE caixa_id=? AND status='fechada'",
        (caixa_id,),
    ).fetchone()
    estornos = con.execute(
        "SELECT COALESCE(SUM(valor_centavos),0) AS v FROM caixa_movs "
        "WHERE caixa_id=? AND tipo IN ('sangria','estorno_venda')",
        (caixa_id,),
    ).fetchone()['v']
    suprimentos = con.execute(
        "SELECT COALESCE(SUM(valor_centavos),0) AS v FROM caixa_movs "
        "WHERE caixa_id=? AND tipo='suprimento'",
        (caixa_id,),
    ).fetchone()['v']
    esperado = int(c['valor_abertura_centavos']) + int(vendas_dinheiro) + int(suprimentos) - int(estornos)
    return {
        'caixa': c,
        'abertura': int(c['valor_abertura_centavos']),
        'vendas_dinheiro': int(vendas_dinheiro),
        'vendas_total': int(vendas_total['v']),
        'vendas_qtd': int(vendas_total['n']),
        'suprimentos': int(suprimentos),
        'sangrias_estornos': int(estornos),
        'esperado': esperado,
    }


def fechar_caixa(con, valor_informado, observacoes: str = '') -> dict:
    nucleo.exigir('vender')
    informado = nucleo.para_centavos(valor_informado)
    with db.transacao(con):
        c = caixa_aberto(con)
        if not c:
            raise VendaInvalida('Não há caixa aberto')
        r = resumo_caixa(con, c['id'])
        diferenca = informado - r['esperado']
        con.execute(
            'UPDATE caixas SET fechado_em=?, valor_fechamento_centavos=?, diferenca_centavos=?, '
            'observacoes=? WHERE id=?',
            (db.agora(), informado, diferenca, nucleo.texto(observacoes, 'observações', 500), c['id']),
        )
        nucleo.auditar(
            con, 'caixa_fechado', 'caixa', c['id'],
            f'esperado {nucleo.reais(r["esperado"])} / informado {nucleo.reais(informado)} '
            f'/ diferença {nucleo.reais(diferenca)}',
        )
    r['informado'] = informado
    r['diferenca'] = diferenca
    return r


def sangria(con, valor, motivo: str) -> str:
    nucleo.exigir('vender')
    v = nucleo.para_centavos(valor)
    if v <= 0:
        raise ValueError('valor inválido')
    with db.transacao(con):
        c = caixa_aberto(con)
        if not c:
            raise VendaInvalida('Não há caixa aberto')
        mid = db.novo_id()
        con.execute(
            'INSERT INTO caixa_movs (id, caixa_id, tipo, valor_centavos, motivo, quando, usuario) '
            'VALUES (?, ?, ?, ?, ?, ?, ?)',
            (mid, c['id'], 'sangria', v, nucleo.texto(motivo, 'motivo', 200, True), db.agora(), nucleo.nome_usuario()),
        )
        nucleo.auditar(con, 'caixa_sangria', 'caixa', c['id'], nucleo.reais(v))
    return mid


def suprimento(con, valor, motivo: str) -> str:
    nucleo.exigir('vender')
    v = nucleo.para_centavos(valor)
    if v <= 0:
        raise ValueError('valor inválido')
    with db.transacao(con):
        c = caixa_aberto(con)
        if not c:
            raise VendaInvalida('Não há caixa aberto')
        mid = db.novo_id()
        con.execute(
            'INSERT INTO caixa_movs (id, caixa_id, tipo, valor_centavos, motivo, quando, usuario) '
            'VALUES (?, ?, ?, ?, ?, ?, ?)',
            (mid, c['id'], 'suprimento', v, nucleo.texto(motivo, 'motivo', 200, True), db.agora(), nucleo.nome_usuario()),
        )
        nucleo.auditar(con, 'caixa_suprimento', 'caixa', c['id'], nucleo.reais(v))
    return mid


# --------------------------------------------------------------------------
# Vendas
# --------------------------------------------------------------------------

def _venda(con, venda_id: str):
    return con.execute('SELECT * FROM vendas WHERE id=?', (venda_id,)).fetchone()


def finalizar_venda(con, itens: list[dict], pagamentos: list[dict], cliente_id: str | None = None,
                    desconto=0, chave_idempotencia: str = '', observacao: str = '') -> dict:
    nucleo.exigir('vender')
    if not itens:
        raise VendaInvalida('adicione ao menos um produto')
    desconto_c = nucleo.para_centavos(desconto)
    if desconto_c < 0:
        raise ValueError('desconto inválido')
    if desconto_c > 0:
        nucleo.exigir('desconto')

    # Normaliza e valida antes de abrir a transação.
    linhas = []
    subtotal = 0
    for it in itens:
        pid = it.get('produto_id')
        qtd = nucleo.inteiro(it.get('qtd'), 'quantidade', 1, 1_000_000)
        p = con.execute('SELECT * FROM produtos WHERE id=? AND ativo=1', (pid,)).fetchone()
        if not p:
            raise VendaInvalida('produto não encontrado')
        preco = nucleo.para_centavos(it['preco_unit']) if it.get('preco_unit') not in (None, '') else int(p['preco_centavos'])
        if preco <= 0:
            raise VendaInvalida(f'"{p["nome"]}" está sem preço de venda')
        if preco != int(p['preco_centavos']):
            nucleo.exigir('desconto')
        sub = preco * qtd
        subtotal += sub
        linhas.append((p, qtd, preco, int(p['custo_centavos']), sub))
    total = subtotal - desconto_c
    if total < 0:
        raise VendaInvalida('desconto maior que o total')

    pagos = 0
    pag_validos = []
    for pg in pagamentos:
        forma = (pg.get('forma') or '').strip().lower()
        if forma not in FORMAS:
            raise VendaInvalida(f'forma de pagamento inválida: {forma}')
        valor = nucleo.para_centavos(pg.get('valor'))
        if valor <= 0:
            raise VendaInvalida('pagamento com valor zero')
        pagos += valor
        pag_validos.append((forma, valor))
    if not pag_validos:
        raise VendaInvalida('informe o pagamento')
    # Pagamento parcial: o que faltar vira uma conta a receber do cliente (saldo em aberto).
    saldo_aberto = max(0, total - pagos)
    cliente_parcial = None
    if saldo_aberto > 0:
        if not cliente_id:
            raise VendaInvalida(
                f'falta {nucleo.reais(saldo_aberto)} para fechar a venda. '
                'Selecione o cliente para lançar o saldo em Contas a receber'
            )
        cliente_parcial = con.execute(
            'SELECT id, nome FROM clientes WHERE id=? AND ativo=1', (cliente_id,)).fetchone()
        if not cliente_parcial:
            raise VendaInvalida('cliente não encontrado para lançar o saldo em Contas a receber')
    troco = max(0, pagos - total)
    if troco > 0 and all(f != 'dinheiro' for f, _ in pag_validos):
        raise VendaInvalida('troco só é possível em dinheiro')

    with db.transacao(con):
        if chave_idempotencia:
            existente = con.execute(
                'SELECT * FROM vendas WHERE chave_idempotencia=?', (chave_idempotencia,)
            ).fetchone()
            if existente:
                return _resultado(con, existente, troco=0, repetida=True)
        caixa = caixa_aberto(con)
        vid = db.novo_id()
        numero = db.proximo_numero(con, 'vendas')
        con.execute(
            'INSERT INTO vendas (id, numero, cliente_id, subtotal_centavos, desconto_centavos, '
            'total_centavos, status, caixa_id, operador, criada_em, fechada_em, chave_idempotencia) '
            'VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)',
            (vid, numero, cliente_id, subtotal, desconto_c, total, 'fechada',
             caixa['id'] if caixa else None, nucleo.nome_usuario(), db.agora(), db.agora(),
             chave_idempotencia or None),
        )
        for p, qtd, preco, custo, sub in linhas:
            con.execute(
                'INSERT INTO venda_itens (id, venda_id, produto_id, descricao, qtd, '
                'preco_unit_centavos, custo_unit_centavos, desconto_centavos) '
                'VALUES (?, ?, ?, ?, ?, ?, ?, ?)',
                (db.novo_id(), vid, p['id'], p['nome'], qtd, preco, custo, 0),
            )
            estoque.reservar_para_venda(con, p['id'], qtd, vid, custo)
        for forma, valor in pag_validos:
            con.execute(
                'INSERT INTO pagamentos (id, venda_id, forma, valor_centavos, quando) '
                'VALUES (?, ?, ?, ?, ?)',
                (db.novo_id(), vid, forma, valor, db.agora()),
            )
            if forma == 'dinheiro' and caixa:
                con.execute(
                    'INSERT INTO caixa_movs (id, caixa_id, tipo, valor_centavos, motivo, quando, usuario) '
                    'VALUES (?, ?, ?, ?, ?, ?, ?)',
                    (db.novo_id(), caixa['id'], 'venda', valor, f'Venda #{numero}', db.agora(),
                     nucleo.nome_usuario()),
                )
        if saldo_aberto > 0:
            vencimento = (date.fromisoformat(db.agora()[:10]) + timedelta(days=30)).isoformat()
            conta_id = db.novo_id()
            con.execute(
                'INSERT INTO contas (id, tipo, descricao, parceiro, origem_tipo, origem_id, criado_em) '
                "VALUES (?, 'receber', ?, ?, 'venda', ?, ?)",
                (conta_id, f'Venda #{numero} — saldo em aberto', cliente_parcial['nome'], vid, db.agora()))
            con.execute(
                'INSERT INTO conta_parcelas (id, conta_id, numero, vencimento, valor_centavos) '
                'VALUES (?, ?, 1, ?, ?)',
                (db.novo_id(), conta_id, vencimento, saldo_aberto))
            nucleo.auditar(con, 'conta_receber_criada', 'conta', conta_id,
                           f'Venda #{numero} — saldo {nucleo.reais(saldo_aberto)} '
                           f'de {cliente_parcial["nome"]} (vence {vencimento})')
        nucleo.auditar(con, 'venda_finalizada', 'venda', vid,
                       f'#{numero} {nucleo.reais(total)} ({len(linhas)} itens)')
        v = _venda(con, vid)
    return _resultado(con, v, troco=troco, repetida=False)


def _resultado(con, v, troco: int = 0, repetida: bool = False) -> dict:
    itens = con.execute(
        'SELECT vi.*, p.nome FROM venda_itens vi JOIN produtos p ON p.id=vi.produto_id '
        'WHERE vi.venda_id=?', (v['id'],)
    ).fetchall()
    pags = con.execute('SELECT * FROM pagamentos WHERE venda_id=?', (v['id'],)).fetchall()
    pagos = sum(int(p['valor_centavos']) for p in pags)
    saldo = max(0, int(v['total_centavos']) - pagos) if v['status'] == 'fechada' else 0
    conta = None
    if saldo > 0:
        conta = con.execute(
            "SELECT id FROM contas WHERE origem_tipo='venda' AND origem_id=? AND tipo='receber' "
            'AND ativo=1 ORDER BY criado_em DESC LIMIT 1', (v['id'],)).fetchone()
    return {'venda': v, 'itens': itens, 'pagamentos': pags, 'troco': troco, 'repetida': repetida,
            'saldo_aberto': saldo, 'conta_id': conta['id'] if conta else ''}


def cancelar_venda(con, venda_id: str, motivo: str) -> dict:
    nucleo.exigir('cancelar_venda')
    motivo = nucleo.texto(motivo, 'motivo', 300, True)
    with db.transacao(con):
        v = _venda(con, venda_id)
        if not v:
            raise VendaInvalida('venda não encontrada')
        if v['status'] == 'cancelada':
            raise VendaInvalida('essa venda já foi cancelada')
        itens = con.execute('SELECT * FROM venda_itens WHERE venda_id=?', (venda_id,)).fetchall()
        for it in itens:
            estoque.devolver_venda(con, it['produto_id'], int(it['qtd']), venda_id,
                                   int(it['custo_unit_centavos']))
        dinheiro = con.execute(
            "SELECT COALESCE(SUM(valor_centavos),0) AS v FROM pagamentos "
            "WHERE venda_id=? AND forma='dinheiro'", (venda_id,)
        ).fetchone()['v']
        if v['caixa_id'] and dinheiro and caixa_aberto(con):
            con.execute(
                'INSERT INTO caixa_movs (id, caixa_id, tipo, valor_centavos, motivo, quando, usuario) '
                'VALUES (?, ?, ?, ?, ?, ?, ?)',
                (db.novo_id(), v['caixa_id'], 'estorno_venda', int(dinheiro),
                 f'Cancelamento da venda #{v["numero"]}', db.agora(), nucleo.nome_usuario()),
            )
        con.execute(
            "UPDATE vendas SET status='cancelada', cancelada_em=?, motivo_cancelamento=? WHERE id=?",
            (db.agora(), motivo, venda_id),
        )
        # Se a venda gerou saldo em Contas a receber, a conta também é encerrada.
        for conta in con.execute(
                "SELECT id FROM contas WHERE origem_tipo='venda' AND origem_id=? "
                'AND tipo=\'receber\' AND ativo=1', (venda_id,)).fetchall():
            recebido = con.execute(
                'SELECT COALESCE(SUM(valor_pago_centavos),0) AS v FROM conta_parcelas '
                'WHERE conta_id=? AND pago_em IS NOT NULL', (conta['id'],)).fetchone()['v']
            con.execute('UPDATE contas SET ativo=0 WHERE id=?', (conta['id'],))
            detalhe = f'Venda #{v["numero"]} cancelada — saldo em aberto encerrado'
            if int(recebido or 0) > 0:
                detalhe += f'; valor já recebido {nucleo.reais(int(recebido))} deve ser devolvido ao cliente'
            nucleo.auditar(con, 'conta_receber_cancelada', 'conta', conta['id'], detalhe)
        nucleo.auditar(con, 'venda_cancelada', 'venda', venda_id,
                       f'#{v["numero"]} {nucleo.reais(v["total_centavos"])} — {motivo}')
    return _resultado(con, _venda(con, venda_id))


def listar_vendas(con, termo: str = '', limite: int = 200, data_ini: str = '', data_fim: str = ''):
    sql = (
        'SELECT v.*, c.nome AS cliente_nome FROM vendas v '
        'LEFT JOIN clientes c ON c.id=v.cliente_id WHERE 1=1'
    )
    args: list = []
    if termo:
        sql += ' AND (CAST(v.numero AS TEXT) LIKE ? OR c.nome LIKE ?)'
        t = f'%{termo}%'
        args += [t, t]
    if data_ini:
        sql += ' AND date(v.criada_em) >= date(?)'
        args.append(data_ini)
    if data_fim:
        sql += ' AND date(v.criada_em) <= date(?)'
        args.append(data_fim)
    sql += ' ORDER BY v.criada_em DESC LIMIT ?'
    args.append(int(limite))
    return con.execute(sql, args).fetchall()


def pagamentos_da_venda(con, venda_id: str):
    return con.execute('SELECT * FROM pagamentos WHERE venda_id=?', (venda_id,)).fetchall()
