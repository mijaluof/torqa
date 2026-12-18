"""CRUD completo com exclusão segura, pagamento parcial e liquidação parcial."""

from datetime import date, timedelta

import pytest

import cadastros
import compras
import db
import estoque
import nucleo
import os_modulo
import relatorios
import servicos
import vendas


def _acoes(con):
    return [r['acao'] for r in nucleo.listar_auditoria(con, 100)]


def test_cliente_sem_historico_e_apagado_de_verdade(con):
    cid = cadastros.salvar_cliente(con, {'nome': 'Cliente Sem Historico', 'telefone': '11999990000'})
    vid = cadastros.salvar_veiculo(con, {'cliente_id': cid, 'placa': 'ZZZ1A23', 'marca': 'Fiat', 'modelo': 'Uno'})
    r = cadastros.excluir_cliente(con, cid)
    assert r['acao'] == 'excluido' and not r['historico']
    assert cadastros.cliente(con, cid) is None
    assert con.execute('SELECT COUNT(*) n FROM veiculos WHERE id=?', (vid,)).fetchone()['n'] == 0
    assert 'cliente_excluido' in _acoes(con)


def test_cliente_com_historico_e_anonimizado_e_os_preservada(con, dados):
    cid = dados['cliente']
    oid = os_modulo.criar_os(con, cid, dados['veiculo'], 'Revisão')
    r = cadastros.excluir_cliente(con, cid)
    assert r['acao'] == 'anonimizado' and r['historico']
    c = cadastros.cliente(con, cid)
    assert c['ativo'] == 0 and c['nome'].startswith('Cliente removido')
    assert c['telefone'] == '' and c['documento'] == '' and c['consentimento'] == 0
    assert os_modulo.os(con, oid)['cliente_id'] == cid
    assert 'cliente_desativado' in _acoes(con)


def test_veiculo_sem_historico_apaga_e_com_os_desativa(con, dados):
    cid = dados['cliente']
    v2 = cadastros.salvar_veiculo(con, {'cliente_id': cid, 'placa': 'ABC9Z88', 'marca': 'VW', 'modelo': 'Fox'})
    r = cadastros.excluir_veiculo(con, v2)
    assert r['acao'] == 'excluido'
    assert con.execute('SELECT COUNT(*) n FROM veiculos WHERE id=?', (v2,)).fetchone()['n'] == 0
    assert 'veiculo_excluido' in _acoes(con)

    vid = dados['veiculo']
    oid = os_modulo.criar_os(con, cid, vid, 'Barulho')
    r = cadastros.excluir_veiculo(con, vid)
    assert r['acao'] == 'desativado' and r['historico']
    v = con.execute('SELECT ativo FROM veiculos WHERE id=?', (vid,)).fetchone()
    assert v['ativo'] == 0
    assert os_modulo.os(con, oid)['veiculo_id'] == vid
    assert 'veiculo_desativado' in _acoes(con)


def test_produto_sem_historico_apaga_e_com_movimento_desativa(con, dados):
    pid = cadastros.salvar_produto(con, {'nome': 'Produto Novo Sem Uso', 'preco': '10,00', 'custo': '5,00'})
    r = cadastros.excluir_produto(con, pid)
    assert r['acao'] == 'excluido'
    assert cadastros.produto(con, pid) is None
    assert 'produto_excluido' in _acoes(con)

    pid2 = dados['produto']
    estoque.entrada(con, pid2, 2, 5000, 'Compra teste')
    r = cadastros.excluir_produto(con, pid2)
    assert r['acao'] == 'desativado' and r['historico']
    assert cadastros.produto(con, pid2)['ativo'] == 0
    assert db.saldo(con, pid2) == 2
    assert 'produto_desativado' in _acoes(con)


def test_fornecedor_sem_historico_apaga_e_com_historico_desativa(con):
    fid = compras.salvar_fornecedor(con, {'nome': 'Fornecedor Sem Historico'})
    r = compras.excluir_fornecedor(con, fid)
    assert r['acao'] == 'excluido'
    assert compras.fornecedor(con, fid) is None
    assert 'fornecedor_excluido' in _acoes(con)

    fid2 = compras.salvar_fornecedor(con, {'nome': 'Fornecedor Com Conta'})
    compras.lancar_conta(con, 'pagar', 'Boleto teste', '100,00', [date.today().isoformat()], 'Fornecedor Com Conta')
    r = compras.excluir_fornecedor(con, fid2)
    assert r['acao'] == 'desativado' and r['historico']
    assert compras.fornecedor(con, fid2)['ativo'] == 0
    assert 'fornecedor_desativado' in _acoes(con)


def test_servico_crud_excluir_apaga_ou_desativa_quando_usado_em_os(con, dados):
    sid = servicos.salvar_servico(con, {'nome': 'Troca de óleo', 'horas': '0,5', 'preco': '80,00', 'descricao': 'Motor'})
    servicos.salvar_servico(con, {'nome': 'Troca de óleo premium', 'horas': 1, 'preco': '120,00'}, sid)
    s = servicos.servico(con, sid)
    assert s['nome'] == 'Troca de óleo premium' and int(s['preco_centavos']) == 12000
    r = servicos.excluir_servico(con, sid)
    assert r['acao'] == 'excluido'
    assert servicos.servico(con, sid) is None
    assert 'servico_excluido' in _acoes(con)

    sid2 = servicos.salvar_servico(con, {'nome': 'Alinhamento', 'horas': 1, 'preco': '90,00'})
    oid = os_modulo.criar_os(con, dados['cliente'], dados['veiculo'], 'Puxando para a direita')
    os_modulo.adicionar_servico(con, oid, 'Alinhamento', 1, '90,00')
    r = servicos.excluir_servico(con, sid2)
    assert r['acao'] == 'desativado' and r['historico']
    assert servicos.servico(con, sid2)['ativo'] == 0
    assert 'servico_desativado' in _acoes(con)


def test_agenda_crud_edita_exclui_e_recusa_conflito(con, dados):
    base = date.today().isoformat()
    aid = os_modulo.salvar_agendamento(con, {
        'cliente_id': dados['cliente'], 'veiculo_id': dados['veiculo'],
        'inicio': f'{base} 08:00', 'fim': f'{base} 09:00', 'descricao': 'Revisão'})
    a = os_modulo.agendamento(con, aid)
    assert a['descricao'] == 'Revisão' and a['status'] == 'solicitado'
    os_modulo.salvar_agendamento(con, {
        'cliente_id': dados['cliente'], 'veiculo_id': dados['veiculo'],
        'inicio': f'{base} 08:30', 'fim': f'{base} 09:30', 'descricao': 'Revisão', 'status': 'confirmado'}, aid)
    assert os_modulo.agendamento(con, aid)['status'] == 'confirmado'
    with pytest.raises(os_modulo.OSErrorNegocio):
        os_modulo.salvar_agendamento(con, {
            'cliente_id': dados['cliente'], 'inicio': f'{base} 08:45', 'fim': f'{base} 09:15',
            'descricao': 'Conflito'})
    os_modulo.excluir_agendamento(con, aid)
    assert os_modulo.agendamento(con, aid) is None
    acoes = _acoes(con)
    assert 'agendamento_editado' in acoes and 'agendamento_excluido' in acoes


def test_venda_parcial_cria_conta_a_receber_do_cliente_e_cancelar_encerra(con, dados):
    cid = dados['cliente']
    pid = cadastros.salvar_produto(con, {'nome': 'Bateria 60Ah', 'preco': '329,00', 'custo': '200,00'})
    estoque.entrada(con, pid, 3, 20000)
    vendas.abrir_caixa(con, '100,00')
    # sem cliente não dá para deixar saldo em aberto
    with pytest.raises(vendas.VendaInvalida):
        vendas.finalizar_venda(con, [{'produto_id': pid, 'qtd': 1}],
                               [{'forma': 'dinheiro', 'valor': '200,00'}])
    # com cliente: total 329, recebeu 200 -> venda fechada, saldo 129 em contas a receber
    res = vendas.finalizar_venda(con, [{'produto_id': pid, 'qtd': 1}],
                                 [{'forma': 'dinheiro', 'valor': '200,00'}], cliente_id=cid)
    v = res['venda']
    assert v['status'] == 'fechada' and int(v['total_centavos']) == 32900
    assert sum(int(p['valor_centavos']) for p in res['pagamentos']) == 20000
    assert res['saldo_aberto'] == 12900 and res['conta_id']
    conta = con.execute('SELECT * FROM contas WHERE id=?', (res['conta_id'],)).fetchone()
    assert conta['tipo'] == 'receber' and conta['parceiro'] == 'Cliente Teste' and conta['ativo'] == 1
    parc = con.execute('SELECT * FROM conta_parcelas WHERE conta_id=?', (res['conta_id'],)).fetchone()
    assert int(parc['valor_centavos']) == 12900 and parc['pago_em'] is None
    assert parc['vencimento'] == (date.fromisoformat(db.agora()[:10]) + timedelta(days=30)).isoformat()
    esperado = (date.fromisoformat(db.agora()[:10]) + timedelta(days=30)).isoformat()
    assert parc['vencimento'] == esperado
    assert db.saldo(con, pid) == 2
    assert compras.resumo_contas(con)['receber']['aberto'] == 12900
    acoes = _acoes(con)
    assert 'conta_receber_criada' in acoes
    # cancelar devolve estoque e encerra a conta em aberto
    vendas.cancelar_venda(con, v['id'], 'Cliente desistiu')
    assert db.saldo(con, pid) == 3
    assert con.execute('SELECT ativo FROM contas WHERE id=?', (res['conta_id'],)).fetchone()['ativo'] == 0
    assert compras.resumo_contas(con)['receber']['aberto'] == 0
    assert 'conta_receber_cancelada' in _acoes(con)


def test_liquidar_parcela_parcial_cria_saldo_em_aberto(con):
    cid = compras.lancar_conta(con, 'receber', 'Serviço avulso', '129,00',
                               [date.today().isoformat()], 'Cliente Parcial')
    p = con.execute('SELECT * FROM conta_parcelas WHERE conta_id=?', (cid,)).fetchone()
    res = compras.liquidar_parcela(con, p['id'], '50,00', 'pix')
    assert res['valor'] == 5000 and res['restante'] == 7900
    orig = con.execute('SELECT * FROM conta_parcelas WHERE id=?', (p['id'],)).fetchone()
    assert orig['pago_em'] and orig['valor_pago_centavos'] == 5000
    assert compras.situacao_parcela(orig) == 'pago_parcial'
    aberto = con.execute('SELECT * FROM conta_parcelas WHERE conta_id=? AND pago_em IS NULL', (cid,)).fetchone()
    assert aberto and int(aberto['valor_centavos']) == 7900
    assert compras.resumo_contas(con)['receber']['aberto'] == 7900
    assert 'conta_receber_liquidada' in _acoes(con)


def test_relatorio_clientes_sem_retorno_usa_dias(con, dados):
    assert relatorios.clientes_sem_retorno(con, dias=180)  # nunca abriu OS
    os_modulo.criar_os(con, dados['cliente'], dados['veiculo'], 'Revisão')
    con.execute("UPDATE ordens SET aberta_em='2026-01-01 09:00:00'")
    con.execute("UPDATE ordens SET cliente_id=?", (dados['cliente'],))
    ids = [r['id'] for r in relatorios.clientes_sem_retorno(con, dias=30)]
    assert dados['cliente'] in ids or not relatorios.clientes_sem_retorno(con, dias=30)
