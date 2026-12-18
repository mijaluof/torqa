import os

import pytest

import compras
import db
import estoque
import importacao
import nucleo


def test_migracao_v2_criou_tabelas(con):
    nomes = {r['name'] for r in con.execute(
        "SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
    assert {'fornecedores', 'compras', 'compra_itens', 'contas',
            'conta_parcelas', 'lotes_ia'} <= nomes
    assert db.versao(con) == db.VERSAO_ESQUEMA


def test_migracao_faz_copia_do_banco_anterior(tmp_path):
    caminho = str(tmp_path / 'antigo.db')
    bruto = db.conectar(caminho)
    for parte in db.ESQUEMA_V1.split(';'):
        if parte.strip():
            bruto.execute(parte)
    bruto.execute("INSERT INTO meta (chave, valor) VALUES ('schema', '1')")
    bruto.execute("INSERT INTO empresa (id) VALUES (1)")
    bruto.close()
    con = db.abrir(caminho)
    assert db.versao(con) == db.VERSAO_ESQUEMA
    con.close()
    assert os.path.exists(f'{caminho}.antes_v{db.VERSAO_ESQUEMA}_de_v1')


def test_compra_recebida_com_divergencia(con, dados):
    pid = dados['produto']
    fid = compras.salvar_fornecedor(con, {'nome': 'Peças Silva', 'prazo_dias': '30'})
    cid = compras.criar_compra(con, fid, [{'produto_id': pid, 'qtd': 10,
                                           'custo': '50,00'}])
    itens = compras.itens_compra(con, cid)
    # chegaram só 7
    r = compras.receber_compra(con, cid, {itens[0]['id']: 7}, 'faltaram 3')
    assert r['estoque'] == 7
    assert r['divergencia'] is True
    assert db.saldo(con, pid) == 7
    c = compras.compra(con, cid)
    assert c['status'] == 'parcial'
    # conta a pagar do que foi recebido: 7 x 50
    parcelas = compras.listar_parcelas(con, 'pagar')
    assert len(parcelas) == 1
    assert int(parcelas[0]['valor_centavos']) == 35000
    # receber o restante não duplica o que já entrou
    r2 = compras.receber_compra(con, cid, {itens[0]['id']: 10}, '')
    assert r2['estoque'] == 3
    assert db.saldo(con, pid) == 10
    assert compras.compra(con, cid)['status'] == 'recebido'


def test_compra_cancelada_nao_aceita_recebimento(con, dados):
    fid = compras.salvar_fornecedor(con, {'nome': 'Fornecedor X'})
    cid = compras.criar_compra(con, fid, [{'produto_id': dados['produto'],
                                           'qtd': 2, 'custo': '10,00'}])
    compras.cancelar_compra(con, cid, 'desisti')
    itens = compras.itens_compra(con, cid)
    with pytest.raises(compras.CompraInvalida):
        compras.receber_compra(con, cid, {itens[0]['id']: 2})


def test_compra_nao_pode_reduzir_recebido(con, dados):
    fid = compras.salvar_fornecedor(con, {'nome': 'Fornecedor Y'})
    cid = compras.criar_compra(con, fid, [{'produto_id': dados['produto'],
                                           'qtd': 5, 'custo': '10,00'}])
    itens = compras.itens_compra(con, cid)
    compras.receber_compra(con, cid, {itens[0]['id']: 3})
    with pytest.raises(compras.CompraInvalida):
        compras.receber_compra(con, cid, {itens[0]['id']: 1})


def test_contas_parcelas_somam_e_liquidam(con):
    cid = compras.lancar_conta(con, 'pagar', 'Aluguel', '1000,00',
                               ['2026-01-10', '2026-02-10', '2026-03-10'])
    parcelas = compras.parcelas_da_conta(con, cid)
    assert len(parcelas) == 3
    assert sum(int(p['valor_centavos']) for p in parcelas) == 100000
    r = compras.liquidar_parcela(con, parcelas[0]['id'], '333,00')
    assert r['diferenca'] == -33
    with pytest.raises(ValueError):
        compras.liquidar_parcela(con, parcelas[0]['id'], '100,00')


def test_conta_vencida_aparece_no_resumo(con):
    compras.lancar_conta(con, 'pagar', 'Boleto antigo', '200,00', ['2020-01-01'])
    r = compras.resumo_contas(con)
    assert r['pagar']['vencido'] == 20000


def test_importacao_previa_e_importa_so_novo(con, tmp_path, dados):
    caminho = tmp_path / 'pecas.csv'
    caminho.write_text(
        'nome;sku;ean;marca;custo;preco;quantidade\n'
        'Filtro de ar;FA-1;7890000000001;Tecfil;20,00;45,00;5\n'
        'Pastilha de freio;P1;;Bosch;50,00;100,00;2\n'
        ';SEMNOME;;X;1,00;2,00;1\n'
        'Peça sem preço;SP-9;;Y;10,00;0,00;1\n',
        encoding='utf-8')
    previa = importacao.prever(con, str(caminho))
    assert previa['novos'] == 1
    assert previa['duplicados'] == 1
    assert previa['invalidos'] == 2
    r = importacao.importar(con, previa['linhas'])
    assert r['criados'] == 1
    assert r['unidades'] == 5
    n = con.execute("SELECT COUNT(*) AS n FROM produtos WHERE sku='FA-1'").fetchone()['n']
    assert n == 1
    assert db.saldo(con, con.execute("SELECT id FROM produtos WHERE sku='FA-1'").fetchone()['id']) == 5


def test_importacao_le_data_da_compra_e_preco_de_venda(con, tmp_path):
    caminho = tmp_path / 'com_data.csv'
    caminho.write_text(
        'nome;sku;marca;custo;preço de venda;quantidade;fornecedor;data da compra\n'
        'Correia dentada;CD-1;Gates;30,00;65,00;2;Distribuidora X;05/03/2026\n'
        'Vela de ignição;VI-1;NGK;12,00;28,00;4;Distribuidora Y;2026-02-10\n'
        'Óleo 5W30;OL-1;Mobil;25,00;49,90;1;Distribuidora Z;31/02/2026\n'
        'Correia dentada;CD-1;Gates;30,00;65,00;2;Distribuidora X;05/03/2026\n'
        'Filtro ruim;FR-1;Tecfil;20,00;40,00;muitas;Distribuidora X;01/01/2026\n',
        encoding='utf-8')
    previa = importacao.prever(con, str(caminho))
    status = [(i['dados'].get('sku'), i['status'], i['motivo']) for i in previa['linhas']]
    assert status == [
        ('CD-1', 'novo', ''),
        ('VI-1', 'novo', ''),
        ('OL-1', 'invalido', 'data da compra inválida'),
        ('CD-1', 'duplicado', 'repetido no arquivo'),
        ('FR-1', 'invalido', 'quantidade inválida'),
    ]
    r = importacao.importar(con, previa['linhas'])
    assert r['criados'] == 2 and r['unidades'] == 6 and not r['erros']
    cd = con.execute("SELECT * FROM produtos WHERE sku='CD-1'").fetchone()
    assert cd['data_compra'] == '2026-03-05' and cd['fornecedor'] == 'Distribuidora X'
    assert cd['preco_centavos'] == 6500
    vi = con.execute("SELECT * FROM produtos WHERE sku='VI-1'").fetchone()
    assert vi['data_compra'] == '2026-02-10'
    assert con.execute("SELECT COUNT(*) n FROM produtos WHERE sku='FR-1'").fetchone()['n'] == 0


def test_importacao_arquivo_grande_recusado(con, tmp_path):
    p = tmp_path / 'grande.csv'
    p.write_bytes(b'nome;preco\n' + b'x;1\n' * 1_500_000)
    with pytest.raises(ValueError):
        importacao.prever(con, str(p))


def test_login_bloqueia_apos_tentativas(con):
    nucleo.entrar({'nome': 'Dono', 'papel': 'dono'})
    nucleo.criar_usuario(con, 'Dono', 'dono', '123456', 'dono')
    nucleo.entrar(None)
    for i in range(nucleo.TENTATIVAS_MAX - 1):
        u, msg = nucleo.tentar_login(con, 'dono', 'errada')
        assert u is None
    u, msg = nucleo.tentar_login(con, 'dono', 'errada')
    assert u is None and 'Bloqueado' in msg
    # mesmo com a senha certa, continua bloqueado
    u, msg = nucleo.tentar_login(con, 'dono', '123456')
    assert u is None and 'Muitas tentativas' in msg


def test_login_correto_zera_falhas(con):
    nucleo.entrar({'nome': 'Dono', 'papel': 'dono'})
    nucleo.criar_usuario(con, 'Dono', 'dono', '123456', 'dono')
    nucleo.entrar(None)
    nucleo.tentar_login(con, 'dono', 'errada')
    u, _ = nucleo.tentar_login(con, 'dono', '123456')
    assert u and u['papel'] == 'dono'
