from datetime import date, timedelta

import pytest

import cadastros
import compras
import demo
import estoque
import nucleo
import painel
import vendas


def _vender(con, itens, forma, valor):
    return vendas.finalizar_venda(
        con, itens, [{'forma': forma, 'valor': valor}],
    )['venda']['id']


@pytest.fixture()
def loja(con, dados):
    p1 = dados['produto']
    p2 = cadastros.salvar_produto(con, {
        'nome': 'Filtro de óleo', 'marca': 'Tecfil', 'sku': 'P2',
        'custo': '20,00', 'preco': '50,00', 'estoque_min': 0,
    })
    estoque.entrada(con, p1, 10, 5000, 'Carga')
    estoque.entrada(con, p2, 10, 2000, 'Carga')
    con.execute('UPDATE produtos SET estoque_min=20 WHERE id=?', (p2,))
    vendas.abrir_caixa(con, '100,00')

    # Balcão, pix: 2 pastilhas (100) + 1 filtro (50)
    _vender(con, [{'produto_id': p1, 'qtd': 2}, {'produto_id': p2, 'qtd': 1}],
            'pix', '250,00')
    # Venda do Mercado Livre: 1 pastilha
    vid_ml = _vender(con, [{'produto_id': p1, 'qtd': 1}], 'outros', '100,00')
    con.execute("UPDATE vendas SET canal='ml', venda_externa_id='ML-1' WHERE id=?",
                (vid_ml,))
    # Balcão, dinheiro: 1 filtro
    _vender(con, [{'produto_id': p2, 'qtd': 1}], 'dinheiro', '50,00')

    # Venda antiga (40 dias): fora do período e antes do estoque inicial do painel
    antiga = (date.today() - timedelta(days=40)).isoformat() + ' 10:00:00'
    vid_antiga = _vender(con, [{'produto_id': p1, 'qtd': 1}], 'pix', '100,00')
    con.execute('UPDATE vendas SET criada_em=? WHERE id=?', (antiga, vid_antiga))
    con.execute('UPDATE movimentos SET quando=? WHERE origem_id=?', (antiga, vid_antiga))

    compras.lancar_conta(con, 'pagar', 'Aluguel', '500,00',
                         [(date.today() - timedelta(days=2)).isoformat()])
    compras.lancar_conta(con, 'receber', 'Cliente antigo', '300,00',
                         [(date.today() - timedelta(days=1)).isoformat()])
    return {'p1': p1, 'p2': p2}


def test_painel_hoje_confere_todos_os_indicadores(con, loja):
    d = painel.dados(con, 'hoje')
    v = d['vendas']
    assert v['receita'] == 40000
    assert v['cmv'] == 19000
    assert v['lucro'] == 21000
    assert round(v['margem'], 1) == 52.5
    assert v['vendas'] == 3
    assert v['ticket'] == 13333
    assert v['pecas'] == 5

    canais = {c['canal']: c for c in d['canais']}
    assert canais['balcao']['receita'] == 30000
    assert canais['balcao']['lucro'] == 16000
    assert canais['ml']['receita'] == 10000

    formas = {x['forma']: x for x in d['formas']}
    assert formas['pix']['valor'] == 25000
    assert formas['dinheiro']['valor'] == 5000
    assert formas['outros']['valor'] == 10000

    assert d['top_receita'][0]['produto_id'] == loja['p1']
    assert d['top_receita'][0]['qtd'] == 3
    assert d['top_receita'][0]['receita'] == 30000
    assert d['top_qtd'][0]['qtd'] == 3
    assert d['top_qtd'][1]['qtd'] == 2

    e = d['estoque']
    assert e['custo'] == 46000
    assert e['venda'] == 100000
    assert e['unidades'] == 14
    assert e['abaixo_min'] == 1

    c = d['contas']
    assert c['pagar_vencido'] == 50000 and c['pagar_vencido_qtd'] == 1
    assert c['receber_vencido'] == 30000 and c['receber_vencido_qtd'] == 1

    cx = d['caixa']
    assert cx['aberto'] is True
    assert cx['esperado'] == 15000
    assert cx['dinheiro_hoje'] == 5000

    assert len(d['serie']) == 30
    assert d['serie'][-1]['valor'] == 40000
    assert sum(s['valor'] for s in d['serie']) == 40000


def test_giro_usa_estoque_medio_do_periodo(con, loja):
    d = painel.dados(con, '30')
    e = d['estoque']
    assert e['medio'] == 23000
    assert e['giro'] == pytest.approx(19000 / 23000, rel=1e-6)
    # venda de 40 dias atrás não entra nos indicadores do período
    assert d['vendas']['receita'] == 40000
    assert d['vendas']['vendas'] == 3


def test_periodos_possiveis_e_rotulos(con, loja):
    assert painel.intervalo('hoje')['inicio'] == painel.intervalo('hoje')['fim']
    assert painel.intervalo('7')['inicio'] == (
        date.today() - timedelta(days=6)).isoformat()
    assert painel.intervalo('30')['inicio'] == (
        date.today() - timedelta(days=29)).isoformat()
    assert painel.intervalo('mes')['inicio'] == date.today().replace(day=1).isoformat()
    with pytest.raises(painel.PeriodoInvalido):
        painel.intervalo('ano')


def test_exportar_csv_tem_todas_as_secoes(con, loja, tmp_path):
    d = painel.dados(con, '30')
    caminho = tmp_path / 'painel.csv'
    painel.exportar_csv(d, str(caminho))
    texto = caminho.read_text(encoding='utf-8-sig')
    assert 'Painel Torqa' in texto
    assert 'Receita bruta (vendas);400,00' in texto
    assert 'CMV;190,00' in texto
    assert 'Lucro bruto;210,00' in texto
    assert 'Margem (%);52,5' in texto
    assert 'Balcão;2;300,00;160,00' in texto
    assert 'Mercado Livre;1;100,00;50,00' in texto
    assert 'Top 10 por receita' in texto
    assert 'Top 10 por quantidade' in texto
    assert 'Giro do estoque' in texto
    assert 'A pagar;500,00;1' in texto
    assert 'Série dos últimos 30 dias' in texto


def test_painel_respeita_permissao_financeira(con, loja):
    nucleo.entrar({'id': 'm', 'nome': 'Mecânico', 'papel': 'mecanico', 'login': 'mec'})
    try:
        with pytest.raises(nucleo.SemPermissao):
            painel.dados(con, 'hoje')
    finally:
        nucleo.entrar({'id': 't', 'nome': 'Teste', 'papel': 'dono', 'login': 'teste'})


def test_painel_com_banco_de_demonstracao(con):
    demo.carregar(con)
    d = painel.dados(con, '30')
    assert d['vendas']['vendas'] == 0
    assert d['estoque']['unidades'] > 0
    assert d['estoque']['custo'] > 0
    assert len(d['serie']) == 30
    assert d['oficina']['qtd'] >= 1
    assert d['caixa']['aberto'] is False
    assert d['contas']['pagar_vencido'] == 0
