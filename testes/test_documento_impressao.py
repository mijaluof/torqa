"""Testes do documento único (usado pelo HTML e pela impressão nativa)."""

import impressao


def test_documento_os_traz_tudo_que_a_impressora_precisa(con, dados):
    import estoque
    import os_modulo

    estoque.entrada(con, dados['produto'], 5, 5000)
    oid = os_modulo.criar_os(con, dados['cliente'], dados['veiculo'],
                             'Ruído ao frear', 88000, 'Carlos')
    os_modulo.adicionar_servico(con, oid, 'Troca de pastilhas', 1.5, '150,00')
    os_modulo.adicionar_peca(con, oid, dados['produto'], 2)
    orc = os_modulo.gerar_orcamento(con, oid, '20,00')
    os_modulo.aprovar_orcamento(con, orc['id'])

    d = impressao.documento_os(con, oid)
    assert d['tipo'] == 'ORDEM DE SERVIÇO'
    assert d['cliente']['nome'] == 'Cliente Teste'
    assert d['veiculo']['placa'] == 'ABC1234'
    assert d['servicos'][0]['descricao'] == 'Troca de pastilhas'
    assert d['pecas'][0]['qtd'] == 2
    assert d['total_pecas'] == 20000
    assert d['total_mao_obra'] == 15000
    assert d['desconto'] == 2000
    assert d['total'] == 33000
    assert d['rotulo'].startswith('os_')
    assert d['emitido_em']


def test_documento_os_de_orcamento_tem_versao_e_validade(con, dados):
    import os_modulo

    oid = os_modulo.criar_os(con, dados['cliente'], dados['veiculo'], 'Revisão')
    os_modulo.adicionar_servico(con, oid, 'Revisão completa', 2, '200,00')
    orc = os_modulo.gerar_orcamento(con, oid, '0')

    d = impressao.documento_os(con, oid, orc['id'])
    assert d['tipo'] == 'ORÇAMENTO'
    assert d['versao'] == 1
    assert 'aprovação' in d['termo']
    assert 'valido_ate' in d


def test_documento_etiquetas_organiza_codigos_e_preco(con, dados):
    p = con.execute('SELECT * FROM produtos WHERE id=?', (dados['produto'],)).fetchone()
    d = impressao.documento_etiquetas(con, [p], 4)
    assert d['colunas'] == 4
    assert d['itens'][0]['nome'] == 'Pastilha de freio'
    assert d['itens'][0]['preco'] == 10000
    assert 'P1' in d['itens'][0]['codigos']


def test_html_e_documento_contam_a_mesma_historia(con, dados):
    import os_modulo

    oid = os_modulo.criar_os(con, dados['cliente'], dados['veiculo'], 'Barulho')
    os_modulo.adicionar_servico(con, oid, 'Alinhamento', 1, '80,00')
    d = impressao.documento_os(con, oid)
    texto = impressao.html_os(con, oid)
    assert d['numero'] in texto
    assert d['cliente']['nome'] in texto
    assert 'R$ 80,00' in texto
