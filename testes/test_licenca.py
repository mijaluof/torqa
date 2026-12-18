"""Licença e teste do Torqa: token Ed25519, máquina, validade, relógio e marcas."""

from datetime import date, datetime, timedelta

import pytest

import licenca_core
import licenciamento
from licenca_core import LicencaInvalida

MAQ = 'AAAA-BBBB-CCCC-DDDD'
D0 = datetime(2026, 1, 1, 10, 0, 0)


@pytest.fixture()
def amb(tmp_path, monkeypatch):
    monkeypatch.setenv('OFICINA360_DADOS', str(tmp_path))
    monkeypatch.setenv('TORQA_LICENCA_SEM_REGISTRO', '1')
    priv, pub = licenca_core.gerar_chaves()
    monkeypatch.setattr(licenca_core, 'CHAVE_PUBLICA_PADRAO', pub)
    monkeypatch.setattr(licenciamento, 'maquina', lambda: MAQ)
    return priv, pub


def _token(priv, maq=MAQ, dias=30, inicio=date(2026, 1, 1), **kw):
    payload = licenca_core.novo_payload('Oficina Teste', 'Mensal', 99.0, maq, dias,
                                        inicio=inicio, **kw)
    return licenca_core.assinar(payload, priv)


def test_teste_de_sete_dias_avisa_e_depois_bloqueia(amb):
    info = licenciamento.status(agora=D0)
    assert info['situacao'] == 'teste' and info['ok'] and info['dias_restantes'] == 7
    info = licenciamento.status(agora=D0 + timedelta(days=4))
    assert info['situacao'] == 'teste' and info['dias_restantes'] == 3
    info = licenciamento.status(agora=D0 + timedelta(days=5))
    assert info['situacao'] == 'aviso_teste' and info['ok'] and info['dias_restantes'] == 2
    assert 'restam 2' in info['aviso']
    info = licenciamento.status(agora=D0 + timedelta(days=7))
    assert info['situacao'] == 'teste_encerrado'
    assert licenciamento.bloqueado(info)


def test_apagar_so_o_estado_nao_reinicia_o_teste(amb, tmp_path):
    assert licenciamento.status(agora=D0)['situacao'] == 'teste'
    (tmp_path / 'licenca' / 'estado.json').unlink()
    info = licenciamento.status(agora=D0 + timedelta(days=3))
    assert info['situacao'] == 'teste' and info['dias_restantes'] == 4
    (tmp_path / 'licenca' / '.instalacao').unlink()
    info = licenciamento.status(agora=D0 + timedelta(days=3))
    assert info['dias_restantes'] == 4


def test_relogio_voltado_bloqueia(amb):
    assert licenciamento.status(agora=D0 + timedelta(days=2))['ok']
    info = licenciamento.status(agora=D0 + timedelta(days=2) - timedelta(hours=13))
    assert info['situacao'] == 'relogio' and not info['ok']
    # pequena diferença dentro da tolerância não bloqueia, mas a data nunca recua
    info = licenciamento.status(agora=D0 + timedelta(days=3) - timedelta(hours=2))
    assert info['ok']


def test_licenca_valida_aviso_vencimento_e_renovacao(amb):
    priv, _pub = amb
    tok = _token(priv, dias=30)
    payload = licenciamento.ativar(tok, agora=D0)
    assert payload['cliente'] == 'Oficina Teste' and payload['maquina'] == MAQ
    info = licenciamento.status(agora=D0 + timedelta(days=1))
    assert info['situacao'] == 'licenca' and info['ok'] and info['dias_restantes'] == 29
    assert info['cliente'] == 'Oficina Teste'
    info = licenciamento.status(agora=D0 + timedelta(days=28))
    assert info['situacao'] == 'aviso_renovacao' and info['ok'] and info['dias_restantes'] == 2
    info = licenciamento.status(agora=D0 + timedelta(days=31))
    assert info['situacao'] == 'vencida' and not info['ok']
    # renovação manual: token novo emitido depois do vencimento
    novo = _token(priv, dias=30, inicio=date(2026, 2, 1))
    licenciamento.ativar(novo, agora=D0 + timedelta(days=31))
    info = licenciamento.status(agora=D0 + timedelta(days=32))
    assert info['situacao'] == 'licenca' and info['ok'] and info['dias_restantes'] == 29


def test_licenca_de_outra_maquina_e_recusada(amb):
    priv, _pub = amb
    tok = _token(priv, maq='OUTR-AAAA-BBBB-CCCC')
    with pytest.raises(LicencaInvalida) as exc:
        licenciamento.ativar(tok, agora=D0)
    assert exc.value.motivo == 'maquina'
    assert licenciamento.ler_licenca_salva() == ''
    assert licenciamento.status(agora=D0)['situacao'] == 'teste'


def test_licenca_vencida_nao_ativa(amb):
    priv, _pub = amb
    with pytest.raises(LicencaInvalida) as exc:
        licenciamento.ativar(_token(priv, dias=5), agora=D0 + timedelta(days=10))
    assert exc.value.motivo == 'vencida'


def test_token_adulterado_outra_chave_outro_produto_e_tipo(amb):
    priv, _pub = amb
    tok = _token(priv, dias=30)
    # assinatura alterada
    ruim = tok[:-2] + ('AA' if not tok.endswith('AA') else 'BB')
    with pytest.raises(LicencaInvalida) as exc:
        licenca_core.verificar_token(ruim)
    assert exc.value.motivo == 'assinatura'
    # outra chave privada
    outra, _ = licenca_core.gerar_chaves()
    with pytest.raises(LicencaInvalida) as exc:
        licenca_core.verificar_token(_token(outra))
    assert exc.value.motivo == 'assinatura'
    # produto errado, assinado pela chave certa
    payload = licenca_core.novo_payload('X', 'Mensal', 1, MAQ, 30, inicio=date(2026, 1, 1))
    payload['produto'] = 'outro'
    with pytest.raises(LicencaInvalida) as exc:
        licenca_core.verificar_token(licenca_core.assinar(payload, priv))
    assert exc.value.motivo == 'produto'
    # token de resposta não vale como licença
    with pytest.raises(LicencaInvalida) as exc:
        licenca_core.verificar_token(_token(priv, tipo='resposta'))
    assert exc.value.motivo == 'tipo'
    with pytest.raises(LicencaInvalida) as exc:
        licenca_core.verificar_token('MKD1.qualquer.coisa')
    assert exc.value.motivo == 'formato'


def test_token_dentro_de_arquivo_lic_e_copiado(amb):
    priv, _pub = amb
    tok = _token(priv)
    texto = f'Licença Torqa\nCliente: Oficina Teste\n\n{tok}\nObrigado.'
    assert licenca_core.token_do_arquivo(texto) == tok
    payload = licenciamento.ativar(texto, agora=D0)
    assert payload['plano'] == 'Mensal'
    assert licenciamento.ler_licenca_salva() == tok
