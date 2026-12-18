"""Fornecedores, compras e contas a pagar/receber.

Regras:

* compra recebida entra no estoque **só na quantidade conferida**; a diferença
  fica registrada como divergência;
* recebimento parcial pode ser repetido: cada conferência lança apenas o
  incremento, nunca duas vezes a mesma peça;
* compra mais cara não altera o custo de vendas já realizadas (o custo fica
  congelado no item da venda);
* conta a pagar nasce do valor efetivamente recebido, com o prazo do fornecedor.
"""

from __future__ import annotations

from datetime import date, timedelta

import db
import estoque
import nucleo
from nucleo import LIMITES, inteiro, texto


class CompraInvalida(Exception):
    pass


# --------------------------------------------------------------------------
# Fornecedores
# --------------------------------------------------------------------------

def salvar_fornecedor(con, dados: dict, fornecedor_id: str | None = None) -> str:
    nucleo.exigir('compras')
    nome = texto(dados.get('nome'), 'nome', LIMITES['nome'], True)
    doc = nucleo.somente_digitos(dados.get('cnpj'))
    if doc and not nucleo.cnpj_valido(doc):
        raise ValueError('CNPJ inválido')
    campos = (
        nome, doc,
        texto(dados.get('telefone'), 'telefone', LIMITES['telefone']),
        texto(dados.get('email'), 'e-mail', LIMITES['email']),
        texto(dados.get('contato'), 'contato', 80),
        inteiro(dados.get('prazo_dias'), 'prazo', 0, 365),
        texto(dados.get('observacoes'), 'observações', LIMITES['observacao']),
    )
    with db.transacao(con):
        if fornecedor_id:
            con.execute(
                'UPDATE fornecedores SET nome=?, cnpj=?, telefone=?, email=?, contato=?, '
                'prazo_dias=?, observacoes=? WHERE id=?', campos + (fornecedor_id,))
            nucleo.auditar(con, 'fornecedor_editado', 'fornecedor', fornecedor_id, nome)
        else:
            fornecedor_id = db.novo_id()
            con.execute(
                'INSERT INTO fornecedores (nome, cnpj, telefone, email, contato, prazo_dias, '
                'observacoes, criado_em, id) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)',
                campos + (db.agora(), fornecedor_id))
            nucleo.auditar(con, 'fornecedor_criado', 'fornecedor', fornecedor_id, nome)
    return fornecedor_id


def buscar_fornecedores(con, termo: str = '', limite: int = 300):
    sql = 'SELECT * FROM fornecedores WHERE ativo=1'
    args: list = []
    if termo:
        sql += ' AND (nome LIKE ? OR cnpj LIKE ? OR contato LIKE ?)'
        t = f'%{termo}%'
        args += [t, t, t]
    sql += ' ORDER BY nome LIMIT ?'
    args.append(int(limite))
    return con.execute(sql, args).fetchall()


def fornecedor(con, fid: str):
    return con.execute('SELECT * FROM fornecedores WHERE id=?', (fid,)).fetchone()


def fornecedor_tem_historico(con, fid: str) -> bool:
    f = fornecedor(con, fid)
    if not f:
        return False
    for sql, arg in (
        ('SELECT 1 FROM compras WHERE fornecedor_id=? LIMIT 1', (fid,)),
        ("SELECT 1 FROM contas WHERE parceiro=? COLLATE NOCASE AND tipo='pagar' LIMIT 1", (f['nome'],)),
    ):
        if con.execute(sql, arg).fetchone():
            return True
    return False


def excluir_fornecedor(con, fid: str) -> dict:
    """Com histórico (compras/contas), desativa; sem histórico, apaga de verdade."""
    nucleo.exigir('compras')
    f = fornecedor(con, fid)
    if not f:
        raise ValueError('fornecedor inexistente')
    historico = fornecedor_tem_historico(con, fid)
    with db.transacao(con):
        if historico:
            con.execute('UPDATE fornecedores SET ativo=0 WHERE id=?', (fid,))
            nucleo.auditar(con, 'fornecedor_desativado', 'fornecedor', fid,
                           f'{f["nome"]} · histórico de compras/financeiro preservado')
            return {'acao': 'desativado', 'historico': True, 'nome': f['nome']}
        con.execute('DELETE FROM fornecedores WHERE id=?', (fid,))
        nucleo.auditar(con, 'fornecedor_excluido', 'fornecedor', fid,
                       f'{f["nome"]} · excluído definitivamente (sem histórico)')
    return {'acao': 'excluido', 'historico': False, 'nome': f['nome']}


# --------------------------------------------------------------------------
# Compras
# --------------------------------------------------------------------------

def criar_compra(con, fornecedor_id: str, itens: list[dict], previsao: str = '',
                 observacoes: str = '') -> str:
    nucleo.exigir('compras')
    f = fornecedor(con, fornecedor_id)
    if not f:
        raise CompraInvalida('selecione o fornecedor')
    if not itens:
        raise CompraInvalida('adicione ao menos um item')
    linhas = []
    total = 0
    for it in itens:
        p = con.execute('SELECT * FROM produtos WHERE id=? AND ativo=1',
                        (it.get('produto_id'),)).fetchone()
        if not p:
            raise CompraInvalida('produto não encontrado')
        qtd = inteiro(it.get('qtd'), 'quantidade', 1, 1_000_000)
        custo = nucleo.para_centavos(it.get('custo')) if it.get('custo') not in (None, '') \
            else int(p['custo_centavos'])
        if custo <= 0:
            raise CompraInvalida(f'"{p["nome"]}" sem custo informado')
        linhas.append((p, qtd, custo))
        total += qtd * custo
    with db.transacao(con):
        cid = db.novo_id()
        numero = con.execute('SELECT COALESCE(MAX(numero),0)+1 AS n FROM compras').fetchone()['n']
        con.execute(
            'INSERT INTO compras (id, numero, fornecedor_id, status, data_pedido, previsao, '
            'total_centavos, observacoes, usuario) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)',
            (cid, int(numero), fornecedor_id, 'pedido', db.agora()[:10], previsao or None,
             total, texto(observacoes, 'observações', LIMITES['observacao']),
             nucleo.nome_usuario()))
        for p, qtd, custo in linhas:
            con.execute(
                'INSERT INTO compra_itens (id, compra_id, produto_id, descricao, qtd_pedida, '
                'custo_unit_centavos) VALUES (?, ?, ?, ?, ?, ?)',
                (db.novo_id(), cid, p['id'], p['nome'], qtd, custo))
        nucleo.auditar(con, 'compra_criada', 'compra', cid,
                       f'#{numero} {f["nome"]} — {nucleo.reais(total)}')
    return cid


def compra(con, compra_id: str):
    return con.execute(
        'SELECT c.*, f.nome AS fornecedor_nome, f.prazo_dias FROM compras c '
        'JOIN fornecedores f ON f.id=c.fornecedor_id WHERE c.id=?', (compra_id,)
    ).fetchone()


def itens_compra(con, compra_id: str):
    return con.execute(
        'SELECT ci.*, p.unidade FROM compra_itens ci JOIN produtos p ON p.id=ci.produto_id '
        'WHERE ci.compra_id=? ORDER BY ci.rowid', (compra_id,)).fetchall()


def listar_compras(con, termo: str = '', status: str = '', limite: int = 300):
    sql = ('SELECT c.*, f.nome AS fornecedor_nome FROM compras c '
           'JOIN fornecedores f ON f.id=c.fornecedor_id WHERE 1=1')
    args: list = []
    if termo:
        sql += ' AND (CAST(c.numero AS TEXT) LIKE ? OR f.nome LIKE ?)'
        t = f'%{termo}%'
        args += [t, t]
    if status:
        sql += ' AND c.status=?'
        args.append(status)
    sql += ' ORDER BY c.numero DESC LIMIT ?'
    args.append(int(limite))
    return con.execute(sql, args).fetchall()


def receber_compra(con, compra_id: str, conferencia: dict[str, int],
                   motivo_divergencia: str = '') -> dict:
    """Grava a quantidade conferida de cada item.

    `conferencia` = {item_id: total_conferido}. Pode ser chamado mais de uma vez;
    cada chamada lança só a diferença em relação ao já recebido.
    """
    nucleo.exigir('compras')
    c = compra(con, compra_id)
    if not c:
        raise CompraInvalida('compra não encontrada')
    if c['status'] == 'cancelado':
        raise CompraInvalida('compra cancelada')
    itens = itens_compra(con, compra_id)
    if not itens:
        raise CompraInvalida('compra sem itens')
    movs = []
    valor_novo = 0
    with db.transacao(con):
        for it in itens:
            if it['id'] not in conferencia:
                continue
            total_conf = inteiro(conferencia[it['id']], 'quantidade conferida', 0, 1_000_000)
            if total_conf < int(it['qtd_recebida']):
                raise CompraInvalida(
                    f'"{it["descricao"]}": a quantidade conferida não pode diminuir')
            delta = total_conf - int(it['qtd_recebida'])
            if delta:
                estoque._registrar(
                    con, it['produto_id'], delta, 'compra', 'compra', compra_id,
                    f'Recebimento da compra #{c["numero"]}', int(it['custo_unit_centavos']))
                valor_novo += delta * int(it['custo_unit_centavos'])
                movs.append(delta)
            con.execute('UPDATE compra_itens SET qtd_recebida=? WHERE id=?',
                        (total_conf, it['id']))
        atualizadas = itens_compra(con, compra_id)
        completo = all(int(i['qtd_recebida']) >= int(i['qtd_pedida']) for i in atualizadas)
        algum = any(int(i['qtd_recebida']) > 0 for i in atualizadas)
        status = 'recebido' if completo else ('parcial' if algum else 'pedido')
        con.execute(
            'UPDATE compras SET status=?, data_recebimento=? WHERE id=?',
            (status, db.agora() if algum else None, compra_id))
        divergencia = any(int(i['qtd_recebida']) != int(i['qtd_pedida']) for i in atualizadas)
        detalhe = f'#{c["numero"]}: {sum(movs)} un, {nucleo.reais(valor_novo)}'
        if divergencia:
            detalhe += f' — divergência: {motivo_divergencia or "não informada"}'
        nucleo.auditar(con, 'compra_recebida', 'compra', compra_id, detalhe)
        if valor_novo > 0:
            venc = (date.today() + timedelta(days=int(c['prazo_dias'] or 0))).isoformat()
            _criar_conta(
                con, 'pagar', f'Compra #{c["numero"]} — {c["fornecedor_nome"]}',
                valor_novo, [venc], parceiro=c['fornecedor_nome'],
                origem_tipo='compra', origem_id=compra_id)
    return {'status': status, 'divergencia': divergencia, 'valor': valor_novo,
            'estoque': sum(movs)}


def cancelar_compra(con, compra_id: str, motivo: str) -> None:
    nucleo.exigir('compras')
    c = compra(con, compra_id)
    if not c:
        raise CompraInvalida('compra não encontrada')
    if c['status'] in ('recebido', 'parcial'):
        raise CompraInvalida('compra já recebida não pode ser cancelada; devolva os itens')
    with db.transacao(con):
        con.execute("UPDATE compras SET status='cancelado' WHERE id=?", (compra_id,))
        nucleo.auditar(con, 'compra_cancelada', 'compra', compra_id, motivo)


# --------------------------------------------------------------------------
# Contas a pagar / receber
# --------------------------------------------------------------------------

def _dividir(total: int, n: int) -> list[int]:
    base = total // n
    partes = [base] * n
    partes[-1] += total - base * n
    return partes


def _criar_conta(con, tipo: str, descricao: str, valor: int, vencimentos: list[str],
                 parceiro: str = '', origem_tipo: str = '', origem_id: str = '') -> str:
    partes = _dividir(valor, len(vencimentos))
    cid = db.novo_id()
    con.execute(
        'INSERT INTO contas (id, tipo, descricao, parceiro, origem_tipo, origem_id, criado_em) '
        'VALUES (?, ?, ?, ?, ?, ?, ?)',
        (cid, tipo, texto(descricao, 'descrição', 160, True), parceiro,
         origem_tipo, origem_id, db.agora()))
    for i, (venc, p) in enumerate(zip(vencimentos, partes), start=1):
        con.execute(
            'INSERT INTO conta_parcelas (id, conta_id, numero, vencimento, valor_centavos) '
            'VALUES (?, ?, ?, ?, ?)',
            (db.novo_id(), cid, i, venc, p))
    return cid


def lancar_conta(con, tipo: str, descricao: str, valor_total, vencimentos: list[str],
                 parceiro: str = '', origem_tipo: str = '', origem_id: str = '') -> str:
    """Cria a conta e uma parcela por vencimento informado."""
    if tipo not in ('pagar', 'receber'):
        raise ValueError('tipo de conta inválido')
    valor = nucleo.para_centavos(valor_total)
    if valor <= 0:
        raise ValueError('valor da conta deve ser positivo')
    if not vencimentos:
        raise ValueError('informe ao menos um vencimento')
    with db.transacao(con):
        cid = _criar_conta(con, tipo, descricao, valor, vencimentos, parceiro,
                           origem_tipo, origem_id)
        nucleo.auditar(con, f'conta_{tipo}_criada', 'conta', cid,
                       f'{descricao} — {nucleo.reais(valor)} em {len(vencimentos)}x')
    return cid


def conta(con, conta_id: str):
    return con.execute('SELECT * FROM contas WHERE id=?', (conta_id,)).fetchone()


def parcelas_da_conta(con, conta_id: str):
    return con.execute(
        'SELECT * FROM conta_parcelas WHERE conta_id=? ORDER BY numero', (conta_id,)
    ).fetchall()


def listar_parcelas(con, tipo: str = '', situacao: str = '', limite: int = 400):
    sql = (
        'SELECT p.*, c.tipo, c.descricao, c.parceiro FROM conta_parcelas p '
        'JOIN contas c ON c.id=p.conta_id WHERE c.ativo=1'
    )
    args: list = []
    if tipo:
        sql += ' AND c.tipo=?'
        args.append(tipo)
    hoje = db.agora()[:10]
    if situacao == 'aberto':
        sql += ' AND p.pago_em IS NULL'
    elif situacao == 'vencido':
        sql += ' AND p.pago_em IS NULL AND date(p.vencimento) < date(?)'
        args.append(hoje)
    elif situacao == 'pago':
        sql += ' AND p.pago_em IS NOT NULL'
    sql += ' ORDER BY p.vencimento, p.numero LIMIT ?'
    args.append(int(limite))
    return con.execute(sql, args).fetchall()


def situacao_parcela(p, hoje: str | None = None) -> str:
    if p['pago_em']:
        valor_pago = int(p['valor_pago_centavos'] or 0)
        devido = int(p['valor_centavos'] or 0)
        if 0 < valor_pago < devido:
            return 'pago_parcial'
        return 'pago'
    hoje = hoje or db.agora()[:10]
    return 'vencido' if str(p['vencimento'])[:10] < hoje else 'aberto'


def liquidar_parcela(con, parcela_id: str, valor_pago=None, forma: str = 'dinheiro') -> dict:
    nucleo.exigir('financeiro')
    p = con.execute('SELECT * FROM conta_parcelas WHERE id=?', (parcela_id,)).fetchone()
    if not p:
        raise ValueError('parcela não encontrada')
    if p['pago_em']:
        raise ValueError('parcela já liquidada')
    valor = nucleo.para_centavos(valor_pago) if valor_pago not in (None, '') \
        else int(p['valor_centavos'])
    if valor <= 0:
        raise ValueError('valor pago inválido')
    devido = int(p['valor_centavos'])
    restante = devido - valor if valor < devido else 0
    parcela_restante = ''
    with db.transacao(con):
        con.execute(
            'UPDATE conta_parcelas SET pago_em=?, valor_pago_centavos=?, forma=? WHERE id=?',
            (db.agora(), valor, texto(forma, 'forma', 20), parcela_id))
        c = conta(con, p['conta_id'])
        detalhe = f'parcela {p["numero"]} — {nucleo.reais(valor)}'
        if restante > 0:
            # Recebimento/pagamento parcial: a parcela original fica quitada pelo valor pago
            # e o saldo vira uma nova parcela em aberto, com o mesmo vencimento.
            prox = con.execute(
                'SELECT COALESCE(MAX(numero), 0) + 1 AS n FROM conta_parcelas WHERE conta_id=?',
                (p['conta_id'],)).fetchone()['n']
            parcela_restante = db.novo_id()
            con.execute(
                'INSERT INTO conta_parcelas (id, conta_id, numero, vencimento, valor_centavos) '
                'VALUES (?, ?, ?, ?, ?)',
                (parcela_restante, p['conta_id'], int(prox), p['vencimento'], restante))
            detalhe += f' (parcial; saldo {nucleo.reais(restante)} em aberto)'
        nucleo.auditar(con, f'conta_{c["tipo"]}_liquidada', 'conta', p['conta_id'], detalhe)
    return {'parcela': p, 'valor': valor, 'diferenca': valor - devido,
            'restante': restante, 'parcela_restante': parcela_restante}


def resumo_contas(con) -> dict:
    hoje = db.agora()[:10]
    r = {}
    for tipo in ('pagar', 'receber'):
        aberto = con.execute(
            "SELECT COALESCE(SUM(p.valor_centavos),0) AS v, COUNT(*) AS n "
            "FROM conta_parcelas p JOIN contas c ON c.id=p.conta_id "
            "WHERE c.tipo=? AND c.ativo=1 AND p.pago_em IS NULL", (tipo,)
        ).fetchone()
        vencido = con.execute(
            "SELECT COALESCE(SUM(p.valor_centavos),0) AS v, COUNT(*) AS n "
            "FROM conta_parcelas p JOIN contas c ON c.id=p.conta_id "
            "WHERE c.tipo=? AND c.ativo=1 AND p.pago_em IS NULL AND date(p.vencimento) < date(?)",
            (tipo, hoje)
        ).fetchone()
        pago = con.execute(
            "SELECT COALESCE(SUM(p.valor_pago_centavos),0) AS v "
            "FROM conta_parcelas p JOIN contas c ON c.id=p.conta_id "
            "WHERE c.tipo=? AND c.ativo=1 AND p.pago_em IS NOT NULL", (tipo,)
        ).fetchone()
        r[tipo] = {'aberto': int(aberto['v']), 'aberto_qtd': int(aberto['n']),
                   'vencido': int(vencido['v']), 'vencido_qtd': int(vencido['n']),
                   'pago': int(pago['v'])}
    return r
