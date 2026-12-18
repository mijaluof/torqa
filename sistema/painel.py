"""Números do Painel financeiro.

Tudo é lido do banco local: vendas fechadas (balcão e Mercado Livre), itens com
custo congelado na venda, livro de movimentações, contas e caixa. Nada é
estimado por chute; as duas únicas aproximações são explicitadas no resultado:

* estoque médio = média do valor a custo no início e no fim do período, avaliando
  o saldo de cada produto pelo último custo de entrada conhecido até a data;
* giro = CMV ÷ estoque médio (None quando não há estoque para dividir).
"""

from __future__ import annotations

import csv
from datetime import date, timedelta

import compras
import db
import nucleo
import produto
import relatorios
import vendas

PERIODOS = {
    'hoje': 'Hoje',
    '7': '7 dias',
    '30': '30 dias',
    'mes': 'Mês atual',
}


class PeriodoInvalido(ValueError):
    pass


def intervalo(periodo: str = '30') -> dict:
    """Datas (ISO) do filtro escolhido, sempre terminando hoje."""
    hoje = date.today()
    if periodo == 'hoje':
        ini = fim = hoje
    elif periodo == '7':
        ini, fim = hoje - timedelta(days=6), hoje
    elif periodo == '30':
        ini, fim = hoje - timedelta(days=29), hoje
    elif periodo == 'mes':
        ini, fim = hoje.replace(day=1), hoje
    else:
        raise PeriodoInvalido(f'período inválido: {periodo}')
    return {
        'chave': periodo,
        'rotulo': PERIODOS[periodo],
        'inicio': ini.isoformat(),
        'fim': fim.isoformat(),
        'inicio_br': ini.strftime('%d/%m/%Y'),
        'fim_br': fim.strftime('%d/%m/%Y'),
    }


def _vendas_periodo(con, p: dict) -> dict:
    resumo = con.execute(
        "SELECT COUNT(*) AS n, COALESCE(SUM(total_centavos),0) AS receita "
        "FROM vendas WHERE status='fechada' "
        'AND date(criada_em) BETWEEN date(?) AND date(?)',
        (p['inicio'], p['fim']),
    ).fetchone()
    itens = con.execute(
        'SELECT COALESCE(SUM(vi.qtd),0) AS pecas, '
        'COALESCE(SUM(vi.qtd*vi.custo_unit_centavos),0) AS cmv, '
        'COALESCE(SUM(vi.qtd*vi.preco_unit_centavos),0) AS bruto_itens '
        'FROM venda_itens vi JOIN vendas v ON v.id=vi.venda_id '
        "WHERE v.status='fechada' AND date(v.criada_em) BETWEEN date(?) AND date(?)",
        (p['inicio'], p['fim']),
    ).fetchone()
    receita = int(resumo['receita'])
    cmv = int(itens['cmv'])
    lucro = receita - cmv
    qtd = int(resumo['n'])
    return {
        'receita': receita,
        'cmv': cmv,
        'lucro': lucro,
        'margem': (lucro / receita * 100.0) if receita else None,
        'vendas': qtd,
        'ticket': int(round(receita / qtd)) if qtd else 0,
        'pecas': int(itens['pecas']),
        'bruto_itens': int(itens['bruto_itens']),
    }


def _canais(con, p: dict) -> list[dict]:
    receitas = con.execute(
        "SELECT COALESCE(NULLIF(canal,''),'balcao') AS canal, COUNT(*) AS n, "
        'COALESCE(SUM(total_centavos),0) AS receita '
        "FROM vendas WHERE status='fechada' "
        'AND date(criada_em) BETWEEN date(?) AND date(?) GROUP BY 1',
        (p['inicio'], p['fim']),
    ).fetchall()
    custos = {r['canal']: int(r['cmv']) for r in con.execute(
        "SELECT COALESCE(NULLIF(v.canal,''),'balcao') AS canal, "
        'COALESCE(SUM(vi.qtd*vi.custo_unit_centavos),0) AS cmv '
        'FROM venda_itens vi JOIN vendas v ON v.id=vi.venda_id '
        "WHERE v.status='fechada' AND date(v.criada_em) BETWEEN date(?) AND date(?) "
        'GROUP BY 1',
        (p['inicio'], p['fim']),
    ).fetchall()}
    nomes = {'balcao': 'Balcão', 'ml': 'Mercado Livre'}
    itens = [{
        'canal': r['canal'],
        'nome': nomes.get(r['canal'], r['canal'] or 'Balcão'),
        'vendas': int(r['n']),
        'receita': int(r['receita']),
        'lucro': int(r['receita']) - custos.get(r['canal'], 0),
    } for r in receitas]
    itens.sort(key=lambda x: x['receita'], reverse=True)
    return itens


def _formas(con, p: dict) -> list[dict]:
    linhas = con.execute(
        'SELECT p.forma, COUNT(DISTINCT v.id) AS n, '
        'COALESCE(SUM(p.valor_centavos),0) AS valor '
        'FROM pagamentos p JOIN vendas v ON v.id=p.venda_id '
        "WHERE v.status='fechada' AND date(v.criada_em) BETWEEN date(?) AND date(?) "
        'GROUP BY p.forma ORDER BY valor DESC',
        (p['inicio'], p['fim']),
    ).fetchall()
    return [{'forma': r['forma'], 'vendas': int(r['n']), 'valor': int(r['valor'])}
            for r in linhas]


def _top_produtos(con, p: dict, ordem: str, limite: int = 10) -> list[dict]:
    if ordem not in ('receita', 'qtd'):
        raise ValueError('ordem inválida')
    linhas = con.execute(
        'SELECT vi.produto_id, MAX(vi.descricao) AS descricao, '
        'SUM(vi.qtd) AS qtd, '
        'SUM(vi.qtd*vi.preco_unit_centavos) AS receita, '
        'SUM(vi.qtd*vi.custo_unit_centavos) AS cmv '
        'FROM venda_itens vi JOIN vendas v ON v.id=vi.venda_id '
        "WHERE v.status='fechada' AND date(v.criada_em) BETWEEN date(?) AND date(?) "
        f'GROUP BY vi.produto_id ORDER BY {ordem} DESC, qtd DESC LIMIT ?',
        (p['inicio'], p['fim'], int(limite)),
    ).fetchall()
    return [{
        'produto_id': r['produto_id'], 'descricao': r['descricao'],
        'qtd': int(r['qtd']), 'receita': int(r['receita']), 'cmv': int(r['cmv']),
        'lucro': int(r['receita']) - int(r['cmv']),
    } for r in linhas]


def _saldo_produtos(con) -> list[dict]:
    linhas = con.execute(
        'SELECT p.id, p.nome, p.custo_centavos, p.preco_centavos, p.estoque_min, '
        'COALESCE((SELECT SUM(m.delta) FROM movimentos m WHERE m.produto_id=p.id),0) AS saldo '
        'FROM produtos p WHERE p.ativo=1'
    ).fetchall()
    return [{'id': r['id'], 'nome': r['nome'],
             'custo': int(r['custo_centavos']), 'preco': int(r['preco_centavos']),
             'minimo': int(r['estoque_min']), 'saldo': int(r['saldo'])} for r in linhas]


def _valor_estoque(con, data_iso: str) -> int:
    """Valor a custo do estoque numa data: saldo × último custo de entrada."""
    linhas = con.execute(
        'SELECT p.id, p.custo_centavos, '
        'COALESCE((SELECT SUM(m.delta) FROM movimentos m '
        '  WHERE m.produto_id=p.id AND date(m.quando)<=date(?) ),0) AS saldo, '
        'COALESCE((SELECT m.custo_unit_centavos FROM movimentos m '
        '  WHERE m.produto_id=p.id AND m.custo_unit_centavos>0 AND date(m.quando)<=date(?) '
        '  ORDER BY date(m.quando) DESC, m.rowid DESC LIMIT 1), p.custo_centavos) AS custo '
        'FROM produtos p WHERE p.ativo=1',
        (data_iso, data_iso),
    ).fetchall()
    total = 0
    for r in linhas:
        saldo = max(int(r['saldo']), 0)
        total += saldo * int(r['custo'])
    return total


def _estoque(con, p: dict, cmv: int) -> dict:
    produtos = _saldo_produtos(con)
    custo = sum(max(x['saldo'], 0) * x['custo'] for x in produtos)
    venda = sum(max(x['saldo'], 0) * x['preco'] for x in produtos)
    unidades = sum(max(x['saldo'], 0) for x in produtos)
    abaixo = [x for x in produtos if x['minimo'] > 0 and x['saldo'] <= x['minimo']]
    inicio = _valor_estoque(con, p['inicio'])
    fim = _valor_estoque(con, p['fim'])
    medio = (inicio + fim) // 2
    return {
        'custo': custo,
        'venda': venda,
        'unidades': unidades,
        'abaixo_min': len(abaixo),
        'abaixo_min_itens': abaixo[:10],
        'medio': medio,
        'giro': (cmv / medio) if medio > 0 else None,
    }


def _contas(con) -> dict:
    r = compras.resumo_contas(con)
    return {
        'pagar_vencido': r['pagar']['vencido'],
        'pagar_vencido_qtd': r['pagar']['vencido_qtd'],
        'receber_vencido': r['receber']['vencido'],
        'receber_vencido_qtd': r['receber']['vencido_qtd'],
        'pagar_aberto': r['pagar']['aberto'],
        'receber_aberto': r['receber']['aberto'],
    }


def _caixa(con) -> dict:
    c = vendas.caixa_aberto(con)
    hoje = db.agora()[:10]
    dinheiro_hoje = con.execute(
        "SELECT COALESCE(SUM(p.valor_centavos),0) AS v FROM pagamentos p "
        'JOIN vendas v ON v.id=p.venda_id '
        "WHERE v.status='fechada' AND p.forma='dinheiro' AND date(v.criada_em)=date(?)",
        (hoje,),
    ).fetchone()['v']
    if not c:
        return {'aberto': False, 'aberto_em': '', 'esperado': 0,
                'dinheiro_hoje': int(dinheiro_hoje)}
    r = vendas.resumo_caixa(con, c['id'])
    return {'aberto': True, 'aberto_em': c['aberto_em'], 'esperado': r['esperado'],
            'dinheiro_hoje': int(dinheiro_hoje)}


def _serie(con, dias: int = 30) -> list[dict]:
    """Receita diária dos últimos `dias` (independente do filtro)."""
    fim = date.today()
    ini = fim - timedelta(days=dias - 1)
    mapa = {r['dia']: int(r['v']) for r in con.execute(
        "SELECT date(criada_em) AS dia, COALESCE(SUM(total_centavos),0) AS v "
        "FROM vendas WHERE status='fechada' "
        'AND date(criada_em) BETWEEN date(?) AND date(?) GROUP BY dia',
        (ini.isoformat(), fim.isoformat()),
    ).fetchall()}
    serie = []
    for i in range(dias):
        d = ini + timedelta(days=i)
        serie.append({'dia': d.isoformat(), 'br': d.strftime('%d/%m'), 'valor': mapa.get(d.isoformat(), 0)})
    return serie


def _oficina(con, p: dict) -> dict:
    """OS abertas no período, separadas da venda de peças (não entram na margem)."""
    f = relatorios.faturamento(con, p['inicio'], p['fim'])
    return {'pecas': int(f['os_pecas']), 'mao_obra': int(f['os_mao_obra']),
            'total': int(f['os_pecas']) + int(f['os_mao_obra']),
            'qtd': int(f['os_qtd'])}


def dados(con, periodo: str = '30') -> dict:
    """Todos os números do painel para o período escolhido."""
    nucleo.exigir('ver_financeiro')
    p = intervalo(periodo)
    v = _vendas_periodo(con, p)
    return {
        'gerado_em': db.agora(),
        'periodo': p,
        'vendas': v,
        'oficina': _oficina(con, p),
        'canais': _canais(con, p),
        'formas': _formas(con, p),
        'top_receita': _top_produtos(con, p, 'receita'),
        'top_qtd': _top_produtos(con, p, 'qtd'),
        'estoque': _estoque(con, p, v['cmv']),
        'contas': _contas(con),
        'caixa': _caixa(con),
        'serie': _serie(con),
    }


def _reais_csv(centavos: int) -> str:
    sinal = '-' if centavos < 0 else ''
    centavos = abs(int(centavos))
    return f'{sinal}{centavos // 100},{centavos % 100:02d}'


def exportar_csv(d: dict, caminho: str) -> str:
    """Grava o painel em CSV (separador ';', UTF-8 com BOM para o Excel)."""
    p = d['periodo']
    v = d['vendas']
    with open(caminho, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.writer(f, delimiter=';')
        w.writerow([f'Painel {produto.PRODUTO_NOME}'])
        w.writerow(['Período', p['inicio_br'], 'a', p['fim_br']])
        w.writerow(['Gerado em', d['gerado_em']])
        w.writerow([])

        w.writerow(['Indicador', 'Valor'])
        w.writerow(['Receita bruta (vendas)', _reais_csv(v['receita'])])
        w.writerow(['CMV', _reais_csv(v['cmv'])])
        w.writerow(['Lucro bruto', _reais_csv(v['lucro'])])
        margem = '' if v['margem'] is None else f"{v['margem']:.1f}".replace('.', ',')
        w.writerow(['Margem (%)', margem])
        w.writerow(['Nº de vendas', v['vendas']])
        w.writerow(['Ticket médio', _reais_csv(v['ticket'])])
        w.writerow(['Peças vendidas', v['pecas']])
        w.writerow([])

        w.writerow(['OS abertas no período', 'Peças', 'Mão de obra', 'Total', 'Qtd'])
        o = d['oficina']
        w.writerow(['Serviços', _reais_csv(o['pecas']), _reais_csv(o['mao_obra']),
                    _reais_csv(o['total']), o['qtd']])
        w.writerow([])

        w.writerow(['Canal', 'Vendas', 'Receita', 'Lucro bruto'])
        for c in d['canais']:
            w.writerow([c['nome'], c['vendas'], _reais_csv(c['receita']),
                        _reais_csv(c['lucro'])])
        w.writerow([])

        w.writerow(['Forma de pagamento', 'Vendas', 'Valor recebido'])
        for x in d['formas']:
            w.writerow([x['forma'], x['vendas'], _reais_csv(x['valor'])])
        w.writerow([])

        for titulo, chave in (('Top 10 por receita', 'top_receita'),
                              ('Top 10 por quantidade', 'top_qtd')):
            w.writerow([titulo, 'Qtd', 'Receita', 'CMV', 'Lucro bruto'])
            for t in d[chave]:
                w.writerow([t['descricao'], t['qtd'], _reais_csv(t['receita']),
                            _reais_csv(t['cmv']), _reais_csv(t['lucro'])])
            w.writerow([])

        e = d['estoque']
        w.writerow(['Estoque', 'Valor'])
        w.writerow(['Valor a custo', _reais_csv(e['custo'])])
        w.writerow(['Valor a venda', _reais_csv(e['venda'])])
        w.writerow(['Unidades', e['unidades']])
        w.writerow(['Itens abaixo do mínimo', e['abaixo_min']])
        w.writerow(['Estoque médio no período (custo)', _reais_csv(e['medio'])])
        w.writerow(['Giro do estoque', '' if e['giro'] is None else f"{e['giro']:.2f}".replace('.', ',')])
        w.writerow([])

        c = d['contas']
        w.writerow(['Contas vencidas', 'Valor', 'Parcelas'])
        w.writerow(['A pagar', _reais_csv(c['pagar_vencido']), c['pagar_vencido_qtd']])
        w.writerow(['A receber', _reais_csv(c['receber_vencido']), c['receber_vencido_qtd']])
        w.writerow([])

        cx = d['caixa']
        w.writerow(['Caixa', 'Valor'])
        w.writerow(['Aberto', 'sim' if cx['aberto'] else 'não'])
        w.writerow(['Saldo esperado', _reais_csv(cx['esperado'])])
        w.writerow(['Dinheiro recebido hoje', _reais_csv(cx['dinheiro_hoje'])])
        w.writerow([])

        w.writerow(['Série dos últimos 30 dias', 'Receita'])
        for s in d['serie']:
            w.writerow([s['dia'], _reais_csv(s['valor'])])
    return caminho
