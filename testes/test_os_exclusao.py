import pytest

import cadastros
import nucleo
import os_modulo


def _os(con, dados):
    return os_modulo.criar_os(con, dados['cliente'], dados['veiculo'], 'teste')


def test_nao_exclui_os_em_andamento(con, dados):
    oid = _os(con, dados)
    with pytest.raises(os_modulo.OSErrorNegocio):
        os_modulo.excluir_os(con, oid)
    assert os_modulo.os(con, oid) is not None


def test_exclui_os_concluida_e_audita(con, dados):
    oid = _os(con, dados)
    os_modulo.mudar_status(con, oid, 'concluida')
    os_modulo.excluir_os(con, oid)
    assert os_modulo.os(con, oid) is None
    assert con.execute('SELECT COUNT(*) n FROM os_checklist WHERE os_id=?', (oid,)).fetchone()['n'] == 0
    assert 'os_excluida' in [r['acao'] for r in nucleo.listar_auditoria(con, 20)]


def test_mecanico_nao_exclui(con, dados):
    oid = _os(con, dados)
    os_modulo.mudar_status(con, oid, 'concluida')
    nucleo.entrar({'nome': 'Mec', 'papel': 'mecanico'})
    with pytest.raises(nucleo.SemPermissao):
        os_modulo.excluir_os(con, oid)


def test_diagnostico_salva_audita_e_trava_os_encerrada(con, dados):
    oid = _os(con, dados)
    os_modulo.salvar_diagnostico(con, oid, 'Barulho na roda', 'Rolamento gasto')
    o = os_modulo.os(con, oid)
    assert o['queixa'] == 'Barulho na roda' and o['diagnostico'] == 'Rolamento gasto'
    acoes = [r['acao'] for r in nucleo.listar_auditoria(con, 20)]
    assert 'os_diagnostico' in acoes
    os_modulo.cancelar_os(con, oid, 'Cliente desistiu')
    with pytest.raises(os_modulo.OSErrorNegocio):
        os_modulo.salvar_diagnostico(con, oid, 'Outra', 'Outro')
