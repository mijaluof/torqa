"""Produtos: data da compra (migração v5) e exclusão segura (exclusão lógica)."""

import pytest

import cadastros
import db
import estoque
import nucleo
import os_modulo
import vendas


def test_migracao_v5_preserva_produtos_movimentos_e_vendas(tmp_path, monkeypatch):
    monkeypatch.setenv('OFICINA360_DADOS', str(tmp_path))
    caminho = str(tmp_path / 'antigo.db')
    salvas = dict(db.MIGRACOES)
    try:
        # Simula um banco parado na v4 (antes de existir data_compra).
        for numero in [n for n in db.MIGRACOES if n > 4]:
            del db.MIGRACOES[numero]
        con = db.abrir(caminho)
        assert db.versao(con) == 4
        # Grava com o SQL da v4 (sem data_compra), como um banco de cliente real.
        pid = 'p-antigo'
        con.execute(
            'INSERT INTO produtos (id, sku, nome, fornecedor, custo_centavos, '
            'preco_centavos, criado_em) VALUES (?, ?, ?, ?, ?, ?, ?)',
            (pid, 'F1', 'Filtro de óleo', 'Bosch', 2000, 4000, db.agora()))
        con.execute(
            'INSERT INTO movimentos (id, produto_id, delta, custo_unit_centavos, tipo, '
            'motivo, quando) VALUES (?, ?, ?, ?, ?, ?, ?)',
            ('m1', pid, 3, 2000, 'entrada', 'Carga', db.agora()))
        con.execute(
            'INSERT INTO vendas (id, numero, subtotal_centavos, total_centavos, status, '
            'criada_em) VALUES (?, ?, ?, ?, ?, ?)',
            ('v1', 1, 4000, 4000, 'fechada', db.agora()))
        con.execute(
            'INSERT INTO venda_itens (id, venda_id, produto_id, descricao, qtd, '
            'preco_unit_centavos, custo_unit_centavos) VALUES (?, ?, ?, ?, ?, ?, ?)',
            ('i1', 'v1', pid, 'Filtro de óleo', 1, 4000, 2000))
        con.close()
    finally:
        db.MIGRACOES.clear()
        db.MIGRACOES.update(salvas)

    con = db.abrir(caminho)
    try:
        assert db.versao(con) == db.VERSAO_ESQUEMA
        colunas = [r['name'] for r in con.execute('PRAGMA table_info(produtos)')]
        assert 'data_compra' in colunas
        # a migração v6 (marca do cliente) roda na sequência sem perder dados
        assert 'rodape' in [r['name'] for r in con.execute('PRAGMA table_info(empresa)')]
        p = cadastros.produto(con, pid)
        assert p['nome'] == 'Filtro de óleo'
        assert p['fornecedor'] == 'Bosch'
        assert p['data_compra'] == ''
        assert p['preco_centavos'] == 4000
        assert db.saldo(con, pid) == 3
        assert len(estoque.movimentos(con, pid)) == 1
        assert con.execute('SELECT COUNT(*) n FROM venda_itens WHERE produto_id=?', (pid,)).fetchone()['n'] == 1
        # uma cópia antes de migrar, do estado antigo (v4) para a versão atual
        assert (tmp_path / f'antigo.db.antes_v{db.VERSAO_ESQUEMA}_de_v4').exists()
    finally:
        con.close()


def test_data_compra_aceita_formatos_e_recusa_data_invalida(con, dados):
    pid = dados['produto']
    produto = {
        'nome': 'Pastilha de freio', 'marca': 'Bosch', 'sku': 'P1',
        'custo': '50,00', 'preco': '100,00', 'estoque_min': '2',
        'data_compra': '05/03/2026', 'fornecedor': 'Distribuidora Central',
    }
    cadastros.salvar_produto(con, produto, pid)
    p = cadastros.produto(con, pid)
    assert p['data_compra'] == '2026-03-05'
    assert p['fornecedor'] == 'Distribuidora Central'
    assert p['estoque_min'] == 2 and p['custo_centavos'] == 5000 and p['preco_centavos'] == 10000

    produto['data_compra'] = '2026-04-10'
    cadastros.salvar_produto(con, produto, pid)
    assert cadastros.produto(con, pid)['data_compra'] == '2026-04-10'

    for ruim in ('31/02/2026', '2026-13-01', 'ontem', '10/13/2026'):
        produto['data_compra'] = ruim
        with pytest.raises(ValueError):
            cadastros.salvar_produto(con, produto, pid)
    assert cadastros.produto(con, pid)['data_compra'] == '2026-04-10'

    produto['data_compra'] = ''
    cadastros.salvar_produto(con, produto, pid)
    assert cadastros.produto(con, pid)['data_compra'] == ''


def test_data_compra_tambem_no_cadastro_novo(con):
    pid = cadastros.salvar_produto(con, {
        'nome': 'Correia dentada', 'custo': '30,00', 'preco': '60,00',
        'fornecedor': 'Fornecedor XPTO', 'data_compra': '18/12/2026',
    })
    p = cadastros.produto(con, pid)
    assert p['data_compra'] == '2026-12-18'
    assert p['fornecedor'] == 'Fornecedor XPTO'
    assert p['ativo'] == 1


def test_desativar_preserva_historico_e_reativar_devolve(con, dados):
    pid = dados['produto']
    estoque.entrada(con, pid, 5, 5000, 'Carga')
    venda = vendas.finalizar_venda(con, [{'produto_id': pid, 'qtd': 2}],
                                   [{'forma': 'pix', 'valor': '200,00'}])
    movs_antes = len(estoque.movimentos(con, pid))
    assert db.saldo(con, pid) == 3

    cadastros.desativar_produto(con, pid, 'Não trabalho mais com esta marca')

    p = cadastros.produto(con, pid)
    assert p is not None and p['ativo'] == 0
    assert p['nome'] == 'Pastilha de freio'
    assert db.saldo(con, pid) == 3
    assert len(estoque.movimentos(con, pid)) == movs_antes
    assert pid not in [r['id'] for r in cadastros.buscar_produtos(con, 'Pastilha')]
    assert pid in [r['id'] for r in cadastros.buscar_produtos(
        con, 'Pastilha', incluir_inativos=True)]
    # Venda antiga continua legível, com o nome da peça.
    item = con.execute('SELECT * FROM venda_itens WHERE venda_id=?', (venda['venda']['id'],)).fetchone()
    assert item['descricao'] == 'Pastilha de freio'
    audit = nucleo.listar_auditoria(con, 10)
    registro = next(r for r in audit if r['acao'] == 'produto_desativado')
    assert 'saldo preservado: 3' in registro['detalhe']

    with pytest.raises(ValueError):
        cadastros.desativar_produto(con, pid)

    # Produto inativo não entra em venda nova nem em OS nova.
    with pytest.raises(vendas.VendaInvalida):
        vendas.finalizar_venda(con, [{'produto_id': pid, 'qtd': 1}],
                               [{'forma': 'pix', 'valor': '100,00'}])
    oid = os_modulo.criar_os(con, dados['cliente'], dados['veiculo'], 'Revisão')
    with pytest.raises(os_modulo.OSErrorNegocio):
        os_modulo.adicionar_peca(con, oid, pid, 1)

    cadastros.reativar_produto(con, pid)
    assert cadastros.produto(con, pid)['ativo'] == 1
    assert db.saldo(con, pid) == 3
    assert pid in [r['id'] for r in cadastros.buscar_produtos(con, 'Pastilha')]
    assert 'produto_reativado' in [r['acao'] for r in nucleo.listar_auditoria(con, 10)]
    with pytest.raises(ValueError):
        cadastros.reativar_produto(con, pid)
    # E pode ser vendido de novo com o mesmo histórico.
    vendas.finalizar_venda(con, [{'produto_id': pid, 'qtd': 1}],
                           [{'forma': 'pix', 'valor': '100,00'}])
    assert db.saldo(con, pid) == 2
    assert len(estoque.movimentos(con, pid)) == movs_antes + 1


def test_desativar_exige_permissao(con, dados):
    pid = dados['produto']
    nucleo.entrar({'id': 'm', 'nome': 'Mecânico', 'papel': 'mecanico', 'login': 'mec'})
    with pytest.raises(nucleo.SemPermissao):
        cadastros.desativar_produto(con, pid)
    assert cadastros.produto(con, pid)['ativo'] == 1
    nucleo.entrar({'id': 'd', 'nome': 'Dono', 'papel': 'dono', 'login': 'dono'})
    cadastros.desativar_produto(con, pid)
    nucleo.entrar({'id': 'm', 'nome': 'Mecânico', 'papel': 'mecanico', 'login': 'mec'})
    with pytest.raises(nucleo.SemPermissao):
        cadastros.reativar_produto(con, pid)
