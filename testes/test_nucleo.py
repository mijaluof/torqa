import os

import pytest

import backup
import cadastros
import db
import estoque
import nucleo
import os_modulo
import relatorios
import vendas


def test_dinheiro_e_formatacao():
    assert nucleo.para_centavos('1.234,56') == 123456
    assert nucleo.para_centavos('1234.56') == 123456
    assert nucleo.para_centavos(12) == 1200
    assert nucleo.reais(123456) == 'R$ 1.234,56'
    assert nucleo.reais(-500) == '-R$ 5,00'


def test_validacao_documento_e_placa():
    assert nucleo.cpf_valido('12345678909')
    assert not nucleo.cpf_valido('12345678900')
    assert nucleo.cnpj_valido('11222333000181')
    assert not nucleo.cnpj_valido('11222333000180')
    assert nucleo.placa_normalizada('abc-1234') == 'ABC1234'
    assert nucleo.placa_normalizada('abc1d23') == 'ABC1D23'
    with pytest.raises(ValueError):
        nucleo.placa_normalizada('XX1')


def test_estoque_livro_nao_edita(con, dados):
    pid = dados['produto']
    estoque.entrada(con, pid, 10, 5000, 'Carga')
    assert db.saldo(con, pid) == 10
    estoque.saida_manual(con, pid, 3, 'Uso interno')
    assert db.saldo(con, pid) == 7
    estoque.ajustar(con, pid, 5, 'Inventário')
    assert db.saldo(con, pid) == 5
    movs = estoque.movimentos(con, pid)
    assert len(movs) == 3  # histórico preservado, nada apagado
    with pytest.raises(estoque.EstoqueInsuficiente):
        estoque.saida_manual(con, pid, 99, 'Erro')


def test_venda_baixa_uma_vez_e_idempotencia(con, dados):
    pid = dados['produto']
    estoque.entrada(con, pid, 10, 5000)
    res = vendas.finalizar_venda(
        con, [{'produto_id': pid, 'qtd': 3}],
        [{'forma': 'dinheiro', 'valor': '300,00'}],
        chave_idempotencia='chave-1')
    assert res['venda']['numero'] == 1
    assert db.saldo(con, pid) == 7
    # reenvio da mesma chave não duplica
    res2 = vendas.finalizar_venda(
        con, [{'produto_id': pid, 'qtd': 3}],
        [{'forma': 'dinheiro', 'valor': '300,00'}],
        chave_idempotencia='chave-1')
    assert res2['venda']['id'] == res['venda']['id']
    assert db.saldo(con, pid) == 7
    assert res['troco'] == 0


def test_duas_vendas_com_uma_unidade_so_uma_passa(con, dados):
    pid = dados['produto']
    estoque.entrada(con, pid, 1, 5000)
    vendas.finalizar_venda(con, [{'produto_id': pid, 'qtd': 1}],
                           [{'forma': 'pix', 'valor': '100,00'}])
    with pytest.raises(estoque.EstoqueInsuficiente):
        vendas.finalizar_venda(con, [{'produto_id': pid, 'qtd': 1}],
                               [{'forma': 'pix', 'valor': '100,00'}])
    assert db.saldo(con, pid) == 0
    assert len(vendas.listar_vendas(con)) == 1


def test_cancelar_venda_devolve_e_preserva(con, dados):
    pid = dados['produto']
    estoque.entrada(con, pid, 5, 5000)
    res = vendas.finalizar_venda(con, [{'produto_id': pid, 'qtd': 2}],
                                 [{'forma': 'dinheiro', 'valor': '200,00'}])
    vendas.cancelar_venda(con, res['venda']['id'], 'Cliente desistiu')
    assert db.saldo(con, pid) == 5
    v = con.execute('SELECT * FROM vendas WHERE id=?', (res['venda']['id'],)).fetchone()
    assert v['status'] == 'cancelada'
    assert v['motivo_cancelamento'] == 'Cliente desistiu'
    with pytest.raises(vendas.VendaInvalida):
        vendas.cancelar_venda(con, res['venda']['id'], 'de novo')


def test_caixa_abre_fecha_e_diferenca(con, dados):
    pid = dados['produto']
    estoque.entrada(con, pid, 5, 5000)
    caixa = vendas.abrir_caixa(con, '100,00')
    with pytest.raises(vendas.VendaInvalida):
        vendas.abrir_caixa(con, '50,00')
    vendas.finalizar_venda(con, [{'produto_id': pid, 'qtd': 1}],
                           [{'forma': 'dinheiro', 'valor': '100,00'}])
    r = vendas.resumo_caixa(con, caixa)
    assert r['esperado'] == 20000
    fech = vendas.fechar_caixa(con, '195,00')
    assert fech['diferenca'] == -500


def test_os_peca_baixa_uma_vez_e_cancelamento_estorna(con, dados):
    pid = dados['produto']
    estoque.entrada(con, pid, 4, 5000)
    oid = os_modulo.criar_os(con, dados['cliente'], dados['veiculo'], 'Freio')
    os_modulo.adicionar_servico(con, oid, 'Troca de pastilha', 1, '150,00')
    os_modulo.adicionar_peca(con, oid, pid, 2)
    orc = os_modulo.gerar_orcamento(con, oid, '0')
    os_modulo.aprovar_orcamento(con, orc['id'])
    os_modulo.iniciar_execucao(con, oid)
    assert db.saldo(con, pid) == 2
    # chamar de novo não baixa outra vez
    os_modulo.iniciar_execucao(con, oid)
    assert db.saldo(con, pid) == 2
    os_modulo.cancelar_os(con, oid, 'Cliente cancelou')
    assert db.saldo(con, pid) == 4
    o = os_modulo.os(con, oid)
    assert o['status'] == 'cancelada'


def test_servico_adicional_nao_executa_sem_aprovacao(con, dados):
    oid = os_modulo.criar_os(con, dados['cliente'], dados['veiculo'], 'Revisão')
    s1 = os_modulo.adicionar_servico(con, oid, 'Troca de óleo', 1, '100,00')
    orc = os_modulo.gerar_orcamento(con, oid, '0')
    os_modulo.aprovar_orcamento(con, orc['id'])
    # serviço novo depois da aprovação nasce pendente
    s2 = os_modulo.adicionar_servico(con, oid, 'Alinhamento', 1, '80,00')
    with pytest.raises(os_modulo.OSErrorNegocio):
        os_modulo.concluir_servico(con, s2)
    os_modulo.concluir_servico(con, s1)
    # e a execução da OS fica bloqueada enquanto houver serviço pendente
    with pytest.raises(os_modulo.OSErrorNegocio):
        os_modulo.iniciar_execucao(con, oid)


def test_orcamento_versoes(con, dados):
    oid = os_modulo.criar_os(con, dados['cliente'], dados['veiculo'], 'Barulho')
    os_modulo.adicionar_servico(con, oid, 'Diagnóstico', 1, '100,00')
    v1 = os_modulo.gerar_orcamento(con, oid, '0')
    os_modulo.adicionar_servico(con, oid, 'Reparo', 2, '200,00')
    v2 = os_modulo.gerar_orcamento(con, oid, '0')
    assert (v1['versao'], v2['versao']) == (1, 2)
    assert v2['total'] == 30000
    hist = os_modulo.orcamentos(con, oid)
    assert len(hist) == 2


def test_permissoes_escondem_custo_e_financeiro(con, dados):
    nucleo.entrar({'id': 'm', 'nome': 'Mecânico', 'papel': 'mecanico', 'login': 'mec'})
    assert not nucleo.pode('ver_custo')
    assert not nucleo.pode('ver_financeiro')
    assert nucleo.pode('os_criar')
    with pytest.raises(nucleo.SemPermissao):
        relatorios.faturamento(con)
    nucleo.entrar({'id': 'd', 'nome': 'Dono', 'papel': 'dono', 'login': 'dono'})
    assert nucleo.pode('ver_financeiro')


def test_oficina_ai_foi_removida_do_produto():
    """A IA saiu a pedido do dono; os módulos não existem mais e os dados antigos ficam no banco."""
    import importlib.util
    for nome in ('ia', 'ia_acoes', 'ia_catalogo', 'ui_ia'):
        assert importlib.util.find_spec(nome) is None


def test_backup_cria_verifica_e_restaura(con, dados, tmp_path):
    estoque.entrada(con, dados['produto'], 7, 5000)
    caminho = backup.criar(con, str(tmp_path / 'bkp'), 'teste')
    assert os.path.exists(caminho)
    assert backup.verificar(caminho)
    estoque.entrada(con, dados['produto'], 5, 5000)
    assert db.saldo(con, dados['produto']) == 12
    backup.restaurar(con, caminho)
    assert db.saldo(con, dados['produto']) == 7


def test_dre_confere_com_vendas_e_os(con, dados):
    pid = dados['produto']
    estoque.entrada(con, pid, 10, 5000)
    vendas.finalizar_venda(con, [{'produto_id': pid, 'qtd': 1}],
                           [{'forma': 'pix', 'valor': '100,00'}])
    oid = os_modulo.criar_os(con, dados['cliente'], dados['veiculo'], 'Serviço')
    os_modulo.adicionar_servico(con, oid, 'Mão de obra', 1, '200,00')
    os_modulo.adicionar_peca(con, oid, pid, 1)
    orc = os_modulo.gerar_orcamento(con, oid, '0')
    os_modulo.aprovar_orcamento(con, orc['id'])
    d = relatorios.dre(con)
    assert d['receita_pecas'] == 20000  # 100 balcão + 100 peça da OS
    assert d['receita_mao_obra'] == 20000
    assert d['receita_total'] == 40000
    assert d['custo_pecas'] == 10000
    assert d['resultado'] == 30000


def test_demo_carrega_e_remove(con):
    import demo
    demo.carregar(con)
    assert con.execute('SELECT COUNT(*) AS n FROM produtos').fetchone()['n'] == 8
    assert con.execute('SELECT COUNT(*) AS n FROM clientes').fetchone()['n'] == 3
    demo.remover(con)
    assert con.execute('SELECT COUNT(*) AS n FROM produtos').fetchone()['n'] == 0
    assert con.execute('SELECT COUNT(*) AS n FROM clientes').fetchone()['n'] == 0


def test_auditoria_registra_operacoes(con, dados):
    pid = dados['produto']
    estoque.entrada(con, pid, 2, 5000)
    vendas.finalizar_venda(con, [{'produto_id': pid, 'qtd': 1}],
                           [{'forma': 'pix', 'valor': '100,00'}])
    acoes = [r['acao'] for r in nucleo.listar_auditoria(con, 50)]
    assert 'estoque_entrada' in acoes
    assert 'venda_finalizada' in acoes
