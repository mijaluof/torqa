"""Indicadores e relatórios gerenciais.

Todos os números vêm do banco; nada é estimado aqui. O DRE é gerencial e não
substitui a contabilidade oficial — o texto aparece junto do valor.
"""

from __future__ import annotations

from datetime import date, timedelta

import db
import nucleo

# Nomes de exibição das formas de pagamento guardadas em `pagamentos.forma`.
FORMAS_PAGAMENTO = {
    'dinheiro': 'Dinheiro', 'pix': 'Pix', 'debito': 'Débito', 'credito': 'Crédito',
    'outros': 'Outros',
}


def vendas_do_dia(con, limite: int = 20) -> list[dict]:
    """Últimas vendas fechadas de hoje (mais recentes primeiro), direto do banco."""
    hoje = db.agora()[:10]
    linhas = con.execute(
        'SELECT v.id, v.numero, COALESCE(c.nome, \'\') AS cliente, v.total_centavos, v.criada_em, '
        "COALESCE((SELECT GROUP_CONCAT(DISTINCT p.forma) FROM pagamentos p WHERE p.venda_id=v.id), '') AS formas "
        'FROM vendas v LEFT JOIN clientes c ON c.id=v.cliente_id '
        "WHERE v.status='fechada' AND date(v.criada_em)=date(?) "
        'ORDER BY v.criada_em DESC, v.numero DESC LIMIT ?',
        (hoje, int(limite)),
    ).fetchall()
    return [dict(r) for r in linhas]


def contas_a_vencer(con, dias: int = 7, limite: int = 20) -> list[dict]:
    """Parcelas em aberto que vencem de hoje até daqui a `dias` dias (inclusive)."""
    hoje = date.fromisoformat(db.agora()[:10])
    fim = hoje + timedelta(days=int(dias))
    linhas = con.execute(
        'SELECT p.id, p.vencimento, p.valor_centavos, p.numero, c.tipo, c.descricao, c.parceiro '
        'FROM conta_parcelas p JOIN contas c ON c.id=p.conta_id '
        'WHERE c.ativo=1 AND p.pago_em IS NULL AND date(p.vencimento) >= date(?) '
        'AND date(p.vencimento) <= date(?) ORDER BY date(p.vencimento), p.numero LIMIT ?',
        (hoje.isoformat(), fim.isoformat(), int(limite)),
    ).fetchall()
    return [dict(r) for r in linhas]


def _periodo_sql(data_ini: str, data_fim: str, coluna: str = 'criada_em'):
    sql = ''
    args: list = []
    if data_ini:
        sql += f' AND date({coluna}) >= date(?)'
        args.append(data_ini)
    if data_fim:
        sql += f' AND date({coluna}) <= date(?)'
        args.append(data_fim)
    return sql, args


def resumo(con) -> dict:
    hoje = db.agora()[:10]
    faturamento = con.execute(
        "SELECT COALESCE(SUM(total_centavos),0) AS v, COUNT(*) AS n FROM vendas "
        "WHERE status='fechada' AND date(criada_em)=date(?)", (hoje,)
    ).fetchone()
    os_abertas = con.execute(
        "SELECT COUNT(*) AS n FROM ordens WHERE status NOT IN ('entregue','cancelada')"
    ).fetchone()['n']
    os_hoje = con.execute(
        "SELECT COUNT(*) AS n FROM ordens WHERE date(aberta_em)=date(?)", (hoje,)
    ).fetchone()['n']
    estoque_baixo = con.execute(
        'SELECT COUNT(*) AS n FROM produtos p WHERE p.ativo=1 AND p.estoque_min>0 AND '
        'COALESCE((SELECT SUM(delta) FROM movimentos m WHERE m.produto_id=p.id),0) <= p.estoque_min'
    ).fetchone()['n']
    unidades = con.execute(
        'SELECT COALESCE(SUM(CASE WHEN s.saldo > 0 THEN s.saldo ELSE 0 END),0) AS u, '
        'COUNT(*) AS n FROM (SELECT COALESCE(SUM(m.delta),0) AS saldo FROM produtos p '
        'LEFT JOIN movimentos m ON m.produto_id=p.id WHERE p.ativo=1 GROUP BY p.id) s'
    ).fetchone()
    aguardando_aprov = con.execute(
        "SELECT COUNT(*) AS n FROM ordens WHERE status='aguardando_aprovacao'"
    ).fetchone()['n']
    agenda_hoje = con.execute(
        "SELECT COUNT(*) AS n FROM agenda WHERE date(inicio)=date(?) "
        "AND status NOT IN ('cancelado','nao_compareceu')", (hoje,)
    ).fetchone()['n']
    caixa = con.execute(
        'SELECT * FROM caixas WHERE fechado_em IS NULL ORDER BY aberto_em DESC LIMIT 1'
    ).fetchone()
    return {
        'faturamento_hoje': int(faturamento['v']),
        'vendas_hoje': int(faturamento['n']),
        'os_abertas': int(os_abertas),
        'os_hoje': int(os_hoje),
        'estoque_baixo': int(estoque_baixo),
        'unidades_estoque': int(unidades['u']),
        'produtos_ativos': int(unidades['n']),
        'aguardando_aprovacao': int(aguardando_aprov),
        'agenda_hoje': int(agenda_hoje),
        'caixa_aberto': dict(caixa) if caixa else None,
    }


def faturamento(con, data_ini: str = '', data_fim: str = '') -> dict:
    nucleo.exigir('ver_financeiro')
    p, args = _periodo_sql(data_ini, data_fim)
    vendas = con.execute(
        f"SELECT COALESCE(SUM(total_centavos),0) AS v, COUNT(*) AS n FROM vendas "
        f"WHERE status='fechada'{p}", args
    ).fetchone()
    po, argso = _periodo_sql(data_ini, data_fim, 'aberta_em')
    os_conc = con.execute(
        f"SELECT COUNT(*) AS n FROM ordens WHERE status NOT IN ('cancelada'){po}", argso
    ).fetchone()['n']
    pecas = 0
    mao = 0
    os_ids = con.execute(
        f"SELECT id FROM ordens WHERE status NOT IN ('cancelada'){po}", argso
    ).fetchall()
    for r in os_ids:
        t = _totais_os(con, r['id'])
        pecas += t['pecas']
        mao += t['mao_obra']
    return {
        'vendas': int(vendas['v']), 'vendas_qtd': int(vendas['n']),
        'os_qtd': int(os_conc), 'os_pecas': pecas, 'os_mao_obra': mao,
        'total': int(vendas['v']) + pecas + mao,
    }


def _totais_os(con, os_id: str) -> dict:
    pecas = con.execute(
        'SELECT COALESCE(SUM(qtd*preco_unit_centavos),0) AS v, COALESCE(SUM(qtd*custo_unit_centavos),0) AS c '
        'FROM os_pecas WHERE os_id=?', (os_id,)
    ).fetchone()
    mao = con.execute(
        'SELECT COALESCE(SUM(valor_mao_obra_centavos),0) AS v FROM os_servicos WHERE os_id=?', (os_id,)
    ).fetchone()
    return {'pecas': int(pecas['v']), 'custo': int(pecas['c']), 'mao_obra': int(mao['v'])}


def os_por_status(con):
    return con.execute(
        'SELECT status, COUNT(*) AS n FROM ordens GROUP BY status ORDER BY n DESC'
    ).fetchall()


def produtos_mais_vendidos(con, limite: int = 10, data_ini: str = '', data_fim: str = ''):
    p, args = _periodo_sql(data_ini, data_fim, 'v.criada_em')
    sql = (
        'SELECT vi.descricao, SUM(vi.qtd) AS qtd, SUM(vi.qtd*vi.preco_unit_centavos) AS valor '
        'FROM venda_itens vi JOIN vendas v ON v.id=vi.venda_id '
        f"WHERE v.status='fechada'{p} GROUP BY vi.descricao ORDER BY qtd DESC LIMIT ?"
    )
    args.append(int(limite))
    return con.execute(sql, args).fetchall()


def clientes_inativos(con, meses: int = 6, limite: int = 50):
    sql = (
        "SELECT c.id, c.nome, c.telefone, MAX(o.aberta_em) AS ultima "
        "FROM clientes c LEFT JOIN ordens o ON o.cliente_id=c.id "
        "WHERE c.ativo=1 GROUP BY c.id "
        "HAVING ultima IS NULL OR date(ultima) < date('now', ?) "
        "ORDER BY ultima LIMIT ?"
    )
    return con.execute(sql, (f'-{int(meses)} months', int(limite))).fetchall()


def clientes_sem_retorno(con, dias: int = 180, limite: int = 300):
    """Clientes sem OS há mais de `dias` dias (inclui quem nunca voltou)."""
    dias = max(1, int(dias))
    hoje = date.fromisoformat(db.agora()[:10])
    corte = (hoje - timedelta(days=dias)).isoformat()
    sql = (
        'SELECT c.id, c.nome, c.telefone, MAX(o.aberta_em) AS ultima '
        'FROM clientes c LEFT JOIN ordens o ON o.cliente_id=c.id '
        'WHERE c.ativo=1 GROUP BY c.id '
        'HAVING ultima IS NULL OR date(ultima) < date(?) '
        'ORDER BY (ultima IS NOT NULL), ultima, c.nome LIMIT ?'
    )
    return con.execute(sql, (corte, int(limite))).fetchall()


def dre(con, data_ini: str = '', data_fim: str = '') -> dict:
    nucleo.exigir('ver_financeiro')
    f = faturamento(con, data_ini, data_fim)
    p, args = _periodo_sql(data_ini, data_fim)
    custo_vendas = con.execute(
        f"SELECT COALESCE(SUM(vi.qtd*vi.custo_unit_centavos),0) AS c FROM venda_itens vi "
        f"JOIN vendas v ON v.id=vi.venda_id WHERE v.status='fechada'{p}", args
    ).fetchone()['c']
    po, argso = _periodo_sql(data_ini, data_fim, 'aberta_em')
    custo_os = 0
    for r in con.execute(
        f"SELECT id FROM ordens WHERE status NOT IN ('cancelada'){po}", argso
    ).fetchall():
        custo_os += _totais_os(con, r['id'])['custo']
    receita = f['total']
    custo = int(custo_vendas) + custo_os
    return {
        'receita_pecas': f['vendas'] + f['os_pecas'],
        'receita_mao_obra': f['os_mao_obra'],
        'receita_total': receita,
        'custo_pecas': custo,
        'resultado': receita - custo,
        'aviso': 'DRE gerencial; não substitui a escrituração contábil oficial.',
    }
