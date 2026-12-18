"""Exportar, modelos e importar planilhas de produtos, clientes e veículos (ida e volta)."""

import csv
import os
from datetime import date

import pytest

import cadastros
import compras
import db
import estoque
import exportacao
import importacao
import nucleo


def _ler_csv(caminho):
    with open(caminho, encoding='utf-8-sig', newline='') as f:
        return list(csv.reader(f, delimiter=';'))


def _abrir(monkeypatch, tmp_path, nome='outro.db'):
    monkeypatch.setenv('OFICINA360_DADOS', str(tmp_path / 'novo'))
    con = db.abrir(str(tmp_path / nome))
    nucleo.entrar({'id': 't', 'nome': 'Teste', 'papel': 'dono', 'login': 'teste'})
    return con


def test_exportar_produtos_clientes_veiculos_fornecedores_e_contas(con, dados, tmp_path):
    pid = dados['produto']
    estoque.entrada(con, pid, 7, 5000)
    con.execute("UPDATE produtos SET data_compra='2026-03-05', fornecedor='Bosch', localizacao='P1', ncm='87083090' WHERE id=?", (pid,))
    cid = cadastros.salvar_cliente(con, {'nome': 'Maria Export', 'telefone': '11988887777', 'consentimento': 1})
    cadastros.salvar_veiculo(con, {'cliente_id': cid, 'placa': 'EXP1A23', 'marca': 'Chevrolet', 'modelo': 'Onix', 'ano_fab': 2020})
    fid = compras.salvar_fornecedor(con, {'nome': 'Distribuidora Export', 'contato': 'João'})
    compras.lancar_conta(con, 'receber', 'Parcela cliente', '150,00', [date.today().isoformat()], 'Maria Export')

    r = exportacao.exportar(con, 'produtos', str(tmp_path / 'produtos.csv'))
    assert r['linhas'] == 1
    bruto = open(tmp_path / 'produtos.csv', 'rb').read()
    assert bruto.startswith(b'\xef\xbb\xbf') and b';' in bruto
    linhas = _ler_csv(str(tmp_path / 'produtos.csv'))
    cab = linhas[0]
    for col in ('nome', 'custo', 'preço venda', 'quantidade', 'data da compra', 'fornecedor',
                'localizacao', 'ncm', 'codigo fabricante'):
        assert col in cab
    reg = dict(zip(cab, linhas[1]))
    assert reg['nome'] == 'Pastilha de freio' and reg['quantidade'] == '7'
    assert reg['custo'] == '50,00' and reg['preço venda'] == '100,00'
    assert reg['data da compra'] == '2026-03-05' and reg['localizacao'] == 'P1' and reg['ncm'] == '87083090'

    # XLSX
    r2 = exportacao.exportar(con, 'clientes', str(tmp_path / 'clientes.xlsx'))
    assert r2['linhas'] == 2
    linhas_x = importacao.ler(str(tmp_path / 'clientes.xlsx'))
    assert linhas_x[0][0] == 'nome' and 'consentimento' in linhas_x[0]
    # demais entidades em CSV
    for ent in ('clientes', 'veiculos', 'fornecedores', 'contas_pagar', 'contas_receber'):
        rr = exportacao.exportar(con, ent, str(tmp_path / f'{ent}.csv'))
        assert os.path.isfile(tmp_path / f'{ent}.csv')
        if ent != 'contas_pagar':
            assert rr['linhas'] >= 1
    veic = _ler_csv(str(tmp_path / 'veiculos.csv'))
    assert any(l[0] == 'Maria Export' and l[1] == 'EXP1A23' for l in veic[1:])
    contas = _ler_csv(str(tmp_path / 'contas_receber.csv'))
    assert any('Parcela cliente' in l and l[1] == 'Parcela cliente' for l in contas[1:])


def test_ida_e_volta_produtos_csv_e_atualizacao_sem_duplicar(con, tmp_path, monkeypatch):
    pid = cadastros.salvar_produto(con, {
        'nome': 'Correia dentada', 'marca': 'Gates', 'categoria': 'Motor', 'unidade': 'UN',
        'sku': 'CD-10', 'ean': '7890000000010', 'oem': 'OEM10', 'cod_fabricante': 'GF10',
        'ncm': '84835010', 'custo': '30,00', 'preco': '65,00', 'estoque_min': 1,
        'estoque_max': 20, 'localizacao': 'A1', 'fornecedor': 'Distribuidora X',
        'data_compra': '05/03/2026'})
    estoque.entrada(con, pid, 6, 3000, 'Carga inicial')
    arq = str(tmp_path / 'produtos.csv')
    exportacao.exportar(con, 'produtos', arq)

    con2 = _abrir(monkeypatch, tmp_path)
    try:
        prev = importacao.prever_entidade(con2, 'produtos', arq, atualizar=True)
        assert not prev['erro'] and prev['novos'] == 1 and prev['atualizados'] == 0 and prev['invalidos'] == 0
        r = importacao.importar_entidade(con2, 'produtos', prev['linhas'], atualizar=True)
        assert r['criados'] == 1 and r['unidades'] == 6
        p = con2.execute("SELECT * FROM produtos WHERE sku='CD-10'").fetchone()
        assert p['nome'] == 'Correia dentada' and p['data_compra'] == '2026-03-05'
        assert p['custo_centavos'] == 3000 and p['preco_centavos'] == 6500
        assert p['estoque_min'] == 1 and p['estoque_max'] == 20 and p['localizacao'] == 'A1'
        assert p['fornecedor'] == 'Distribuidora X' and p['ncm'] == '84835010'
        assert db.saldo(con2, p['id']) == 6
        # reimportar o mesmo arquivo atualiza sem duplicar e sem mexer no estoque
        prev2 = importacao.prever_entidade(con2, 'produtos', arq, atualizar=True)
        assert prev2['novos'] == 0 and prev2['atualizados'] == 1
        r2 = importacao.importar_entidade(con2, 'produtos', prev2['linhas'], atualizar=True)
        assert r2['atualizados'] == 1 and r2['criados'] == 0
        assert con2.execute('SELECT COUNT(*) n FROM produtos').fetchone()['n'] == 1
        assert db.saldo(con2, p['id']) == 6
        # mudar preço na planilha atualiza o produto existente
        linhas = _ler_csv(arq)
        linhas[1][linhas[0].index('preço venda')] = '70,00'
        with open(arq, 'w', encoding='utf-8-sig', newline='') as f:
            csv.writer(f, delimiter=';').writerows(linhas)
        prev3 = importacao.prever_entidade(con2, 'produtos', arq, atualizar=True)
        importacao.importar_entidade(con2, 'produtos', prev3['linhas'], atualizar=True)
        p2 = con2.execute("SELECT preco_centavos, custo_centavos FROM produtos WHERE sku='CD-10'").fetchone()
        assert p2['preco_centavos'] == 7000 and p2['custo_centavos'] == 3000
        assert any(r['acao'] == 'importacao_produtos' for r in nucleo.listar_auditoria(con2, 20))
    finally:
        con2.close()


def test_clientes_ida_e_volta_csv_e_xlsx_com_atualizacao(con, tmp_path, monkeypatch):
    cadastros.salvar_cliente(con, {
        'nome': 'João da Silva', 'tipo': 'PF', 'documento': '529.982.247-25', 'telefone': '11999990001',
        'whatsapp': '11999990001', 'email': 'joao@exemplo.com', 'endereco': 'Rua A, 10',
        'observacoes': 'Cliente antigo', 'consentimento': 1})
    arq = str(tmp_path / 'clientes.csv')
    exportacao.exportar(con, 'clientes', arq)
    con2 = _abrir(monkeypatch, tmp_path)
    try:
        prev = importacao.prever_entidade(con2, 'clientes', arq, atualizar=True)
        assert prev['novos'] == 1 and prev['invalidos'] == 0
        r = importacao.importar_entidade(con2, 'clientes', prev['linhas'], atualizar=True)
        assert r['criados'] == 1 and not r['erros']
        c = con2.execute('SELECT * FROM clientes').fetchone()
        assert c['nome'] == 'João da Silva' and c['documento'] == '52998224725'
        assert c['telefone'] == '11999990001' and c['email'] == 'joao@exemplo.com'
        assert c['consentimento'] == 1 and c['observacoes'] == 'Cliente antigo'
        # reimportar atualiza e não duplica
        prev2 = importacao.prever_entidade(con2, 'clientes', arq, atualizar=True)
        assert prev2['novos'] == 0 and prev2['atualizados'] == 1
        importacao.importar_entidade(con2, 'clientes', prev2['linhas'], atualizar=True)
        assert con2.execute('SELECT COUNT(*) n FROM clientes').fetchone()['n'] == 1
        # XLSX e mudança de telefone
        linhas = _ler_csv(arq)
        linhas[1][linhas[0].index('telefone')] = '11888887777'
        xlsx = str(tmp_path / 'clientes_edit.xlsx')
        exportacao._gravar(linhas[0], linhas[1:], xlsx)
        prev3 = importacao.prever_entidade(con2, 'clientes', xlsx, atualizar=True)
        assert prev3['atualizados'] == 1
        importacao.importar_entidade(con2, 'clientes', prev3['linhas'], atualizar=True)
        assert con2.execute('SELECT telefone FROM clientes').fetchone()['telefone'] == '11888887777'
        acoes = [r['acao'] for r in nucleo.listar_auditoria(con2, 20)]
        assert 'importacao_clientes' in acoes
    finally:
        con2.close()


def test_veiculos_ida_e_volta_depende_do_cliente_e_atualiza_por_placa(con, tmp_path, monkeypatch):
    cid = cadastros.salvar_cliente(con, {'nome': 'Carlos Veículos', 'telefone': '11977776666'})
    cadastros.salvar_veiculo(con, {
        'cliente_id': cid, 'placa': 'VEI1C23', 'marca': 'Ford', 'modelo': 'Ka', 'versao': 'SE',
        'ano_fab': 2019, 'ano_mod': 2020, 'motor': '1.5', 'combustivel': 'Flex', 'cambio': 'Manual',
        'km': 45000, 'chassi': 'CH123', 'cor': 'Prata', 'observacoes': 'Revisado'})
    arq_cli = str(tmp_path / 'clientes.csv')
    arq_vei = str(tmp_path / 'veiculos.csv')
    exportacao.exportar(con, 'clientes', arq_cli)
    exportacao.exportar(con, 'veiculos', arq_vei)
    con2 = _abrir(monkeypatch, tmp_path)
    try:
        # sem cliente cadastrado, a prévia aponta inválido e não grava
        prev = importacao.prever_entidade(con2, 'veiculos', arq_vei, atualizar=True)
        assert prev['novos'] == 0 and prev['invalidos'] == 1
        assert 'cliente não encontrado' in prev['linhas'][0]['motivo']
        pc = importacao.prever_entidade(con2, 'clientes', arq_cli, atualizar=True)
        importacao.importar_entidade(con2, 'clientes', pc['linhas'], atualizar=True)
        prev = importacao.prever_entidade(con2, 'veiculos', arq_vei, atualizar=True)
        assert prev['novos'] == 1 and prev['invalidos'] == 0
        r = importacao.importar_entidade(con2, 'veiculos', prev['linhas'], atualizar=True)
        assert r['criados'] == 1 and not r['erros']
        v = con2.execute('SELECT v.*, c.nome AS cliente_nome FROM veiculos v JOIN clientes c ON c.id=v.cliente_id').fetchone()
        assert v['placa'] == 'VEI1C23' and v['cliente_nome'] == 'Carlos Veículos'
        assert v['marca'] == 'Ford' and v['modelo'] == 'Ka' and v['ano_fab'] == 2019 and v['km'] == 45000
        prev2 = importacao.prever_entidade(con2, 'veiculos', arq_vei, atualizar=True)
        assert prev2['novos'] == 0 and prev2['atualizados'] == 1
        importacao.importar_entidade(con2, 'veiculos', prev2['linhas'], atualizar=True)
        assert con2.execute('SELECT COUNT(*) n FROM veiculos').fetchone()['n'] == 1
        acoes = [r['acao'] for r in nucleo.listar_auditoria(con2, 20)]
        assert 'importacao_veiculos' in acoes
    finally:
        con2.close()


def test_importacao_tolerante_reconhece_titulos_comuns_e_mapeamento_manual(con, tmp_path):
    arq = tmp_path / 'antigo.csv'
    arq.write_text('Descrição;Ref;Valor;Preço de compra;Qtde;Marca;NCM\n'
                   'Bomba de combustível;BOM-1;180,00;90,00;3;Bosch;84133090\n',
                   encoding='utf-8')
    prev = importacao.prever_entidade(con, 'produtos', str(arq), atualizar=True)
    assert not prev['erro'] and prev['novos'] == 1
    d = prev['linhas'][0]['dados']
    assert d['nome'] == 'Bomba de combustível' and d['sku'] == 'BOM-1' and d['marca'] == 'Bosch'
    assert d['preco'] == '180,00' and d['custo'] == '90,00' and d['quantidade'] == '3' and d['ncm'] == '84133090'
    importacao.importar_entidade(con, 'produtos', prev['linhas'], atualizar=True)
    p = con.execute("SELECT * FROM produtos WHERE sku='BOM-1'").fetchone()
    assert p and p['ncm'] == '84133090' and p['preco_centavos'] == 18000
    assert db.saldo(con, p['id']) == 3

    estranho = tmp_path / 'estranho.csv'
    estranho.write_text('Coisa;Outra coisa\nChave de roda;49,90\n', encoding='utf-8')
    prev2 = importacao.prever_entidade(con, 'produtos', str(estranho), atualizar=True)
    assert prev2['erro'] and prev2['novos'] == 0
    # o usuário mapeia a coluna 0 como nome e a coluna 1 como preço na tela
    prev3 = importacao.prever_entidade(con, 'produtos', str(estranho), atualizar=True,
                                        mapeamento={0: 'nome', 1: 'preco'})
    assert not prev3['erro'] and prev3['novos'] == 1
    assert prev3['linhas'][0]['dados']['nome'] == 'Chave de roda'


def test_modelos_em_branco_e_nada_e_apagado(con, dados, tmp_path):
    for ent in ('produtos', 'clientes', 'veiculos'):
        caminho = str(tmp_path / f'modelo_{ent}.csv')
        gerado = exportacao.gerar_modelo(ent, caminho)
        assert gerado == caminho
        linhas = _ler_csv(caminho)
        assert len(linhas) == 1 and len(linhas[0]) >= 5
    assert 'preço venda' in _ler_csv(str(tmp_path / 'modelo_produtos.csv'))[0]
    # importar planilha de outro cliente não mexe no produto já existente
    arq = tmp_path / 'clientes.csv'
    arq.write_text('nome;telefone\nNovo Cliente;11912345678\n', encoding='utf-8')
    prev = importacao.prever_entidade(con, 'clientes', str(arq), atualizar=True)
    importacao.importar_entidade(con, 'clientes', prev['linhas'], atualizar=True)
    assert cadastros.produto(con, dados['produto']) is not None
    assert con.execute('SELECT COUNT(*) n FROM produtos').fetchone()['n'] == 1
