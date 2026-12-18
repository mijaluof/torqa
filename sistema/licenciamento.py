"""Licença, teste e bloqueio do Torqa (desenho reaproveitado do Mercadinho).

Regras (reforçadas em relação ao Mercadinho):
* licença = token Ed25519 por cliente e por máquina, verificado com a chave
  pública embutida em `licenca_core`; o aplicativo nunca confia em chave de disco;
* teste de 7 dias contados da marca mais antiga de instalação, guardada em três
  lugares (estado local, marcador na pasta de dados e registro HKCU do Windows);
  apagar só um deles não reinicia o teste;
* relógio: a data efetiva nunca fica antes do último uso; recuo maior que 12 h
  bloqueia com aviso;
* vencido ou teste encerrado = bloqueio total: só abre a tela de ativação;
* renovação é manual: o vendedor emite um token novo e o cliente cola na tela
  de licença. Não há servidor de cobrança nem cobrança real;
* carência offline (5 dias) só valerá quando existir servidor; hoje o modo é
  totalmente offline, e isso está documentado em docs/LICENCIAMENTO.md.

Limites conhecidos do modo offline: relógio congelado dentro da tolerância e
apagar as três marcas ao mesmo tempo. Sem assinatura de código, o executável
continua extraível. Nada disso é resolvido aqui.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import sys
from datetime import date, datetime, timedelta

import caminhos
import licenca_core
from licenca_core import LicencaInvalida

TRIAL_DIAS = 7
AVISO_DIAS = 5
TOLERANCIA_RELOGIO_H = 12
CARENCIA_OFFLINE_DIAS = 5  # reservado para quando existir servidor
LIMITE_TESTE_DIAS = 30
_SAL_HMAC = b'torqa-estado-licenca-v1/2026'
_SAL_MARCA = b'torqa-instalacao-v1/2026'
_CHAVE_REGISTRO = r'Software\Torqa\Licenca'


def maquina() -> str:
    try:
        import seguranca_banco
        return licenca_core.normalizar_maquina(seguranca_banco._maquina_atual())
    except Exception:
        return 'MAQUINA-DESCONHECIDA'


def _dir() -> str:
    p = os.path.join(caminhos.dados(), 'licenca')
    os.makedirs(p, exist_ok=True)
    return p


def _arquivo_licenca() -> str:
    return os.path.join(_dir(), 'licenca.dat')


def _arquivo_estado() -> str:
    return os.path.join(_dir(), 'estado.json')


def _arquivo_marca() -> str:
    return os.path.join(_dir(), '.instalacao')


def _registro_ativo() -> bool:
    return sys.platform == 'win32' and not os.environ.get('TORQA_LICENCA_SEM_REGISTRO')


# ---------------- marcas de instalação (teste) ----------------

def _marca_registro_ler() -> str:
    if not _registro_ativo():
        return ''
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _CHAVE_REGISTRO) as k:
            valor, _tipo = winreg.QueryValueEx(k, 'instalacao')
            return str(valor or '')
    except Exception:
        return ''


def _marca_registro_gravar(valor: str) -> None:
    if not _registro_ativo():
        return
    try:
        import winreg
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, _CHAVE_REGISTRO) as k:
            winreg.SetValueEx(k, 'instalacao', 0, winreg.REG_SZ, valor)
    except Exception:
        pass


def _marca_arquivo_ler() -> str:
    try:
        with open(_arquivo_marca(), 'r', encoding='utf-8') as f:
            return f.read().strip()
    except OSError:
        return ''


def _marca_arquivo_gravar(valor: str) -> None:
    try:
        with open(_arquivo_marca(), 'w', encoding='utf-8') as f:
            f.write(valor)
    except OSError:
        pass


def _marca_derivada_para_estado() -> str:
    return hashlib.sha256(_SAL_MARCA + b'|' + maquina().encode('utf-8')).hexdigest()[:40]


# ---------------- estado local (HMAC com a máquina) ----------------

def _chave_estado() -> bytes:
    return hashlib.sha256(_SAL_HMAC + b'|' + maquina().encode('utf-8')).digest()


def _assinar_estado(dados: dict) -> str:
    corpo = json.dumps(dados, sort_keys=True, separators=(',', ':')).encode('utf-8')
    return hmac.new(_chave_estado(), corpo, hashlib.sha256).hexdigest()


def _ler_estado() -> dict | None:
    try:
        with open(_arquivo_estado(), 'r', encoding='utf-8') as f:
            bruto = json.load(f)
        if not isinstance(bruto, dict):
            return None
        assinatura = bruto.pop('assinatura', '')
        if not hmac.compare_digest(assinatura, _assinar_estado(bruto)):
            return None
        return bruto
    except Exception:
        return None


def _gravar_estado(dados: dict) -> None:
    dados = dict(dados)
    dados['assinatura'] = _assinar_estado({k: v for k, v in dados.items() if k != 'assinatura'})
    tmp = _arquivo_estado() + '.tmp'
    try:
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump(dados, f, ensure_ascii=False)
        os.replace(tmp, _arquivo_estado())
    except OSError:
        pass


def _data_ou_none(txt):
    try:
        return date.fromisoformat(str(txt)[:10])
    except Exception:
        return None


def _marcas_validas() -> list[date]:
    """Todas as marcas de instalação existentes, normalizadas como datas."""
    marcas = []
    for txt in (_marca_arquivo_ler(), _marca_registro_ler()):
        d = _data_ou_none(txt)
        if d:
            marcas.append(d)
    estado = _ler_estado()
    if estado:
        d = _data_ou_none(estado.get('instalacao'))
        if d:
            marcas.append(d)
    return marcas


def _marca_mais_antiga(hoje: date) -> date:
    """Marca mais antiga entre as três fontes; cria as que faltam (só se nenhuma existe)."""
    marcas = _marcas_validas()
    if marcas:
        instalacao = min(marcas)
    else:
        instalacao = hoje
    # Regrava as três marcas com a mais antiga: apagar uma delas não rejuvenesce o teste.
    iso = instalacao.isoformat()
    _marca_arquivo_gravar(iso)
    _marca_registro_gravar(iso)
    estado = _ler_estado() or {}
    if estado.get('instalacao') != iso:
        estado['instalacao'] = iso
        _gravar_estado(estado)
    return instalacao


def _registrar_uso(agora: datetime) -> None:
    estado = _ler_estado() or {}
    anterior = None
    try:
        anterior = datetime.fromisoformat(str(estado.get('ultimo_uso_ts', '')))
    except Exception:
        anterior = None
    if anterior is None or agora > anterior:
        estado['ultimo_uso_ts'] = agora.replace(microsecond=0).isoformat(sep=' ')
        estado['ultimo_uso'] = agora.date().isoformat()
        _gravar_estado(estado)


def _ultimo_uso() -> datetime | None:
    estado = _ler_estado() or {}
    try:
        return datetime.fromisoformat(str(estado.get('ultimo_uso_ts', '')))
    except Exception:
        return None


# ---------------- leitura e ativação da licença ----------------

def ler_licenca_salva() -> str:
    try:
        with open(_arquivo_licenca(), 'r', encoding='utf-8') as f:
            return f.read().strip()
    except OSError:
        return ''


def ativar(token: str, agora: datetime | None = None) -> dict:
    """Valida o token para esta máquina, grava e devolve o conteúdo da licença."""
    agora = agora or datetime.now()
    bruto = (token or '').strip()
    if not bruto:
        raise LicencaInvalida('formato', 'Cole o código da licença.')
    token_limpo = licenca_core.token_do_arquivo(bruto)
    payload = licenca_core.verificar_token(token_limpo)
    esperada = maquina()
    if payload.get('maquina') != esperada:
        raise LicencaInvalida(
            'maquina',
            'Esta licença foi emitida para outro computador. '
            f'O ID desta máquina é {esperada}.')
    vence = licenca_core.vencimento(payload)
    if (vence - agora.date()).days < 0:
        raise LicencaInvalida('vencida', f'Esta licença venceu em {vence.strftime("%d/%m/%Y")}.')
    _dir()
    tmp = _arquivo_licenca() + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        f.write(token_limpo)
    os.replace(tmp, _arquivo_licenca())
    _marca_mais_antiga(agora.date())
    _registrar_uso(agora)
    return payload


# ---------------- situação ----------------

def status(agora: datetime | None = None) -> dict:
    """Situação atual da licença/teste. Nunca inventa: tudo vem do token ou do estado."""
    agora = agora or datetime.now()
    hoje_sistema = agora.date()
    anterior = _ultimo_uso()
    recuo_horas = 0.0
    if anterior is not None:
        recuo_horas = (anterior - agora).total_seconds() / 3600.0
    base = {'maquina': maquina(), 'cliente': '', 'plano': '', 'vence': '',
            'dias_restantes': None, 'trial': False, 'aviso': ''}

    if recuo_horas > TOLERANCIA_RELOGIO_H:
        return {**base, 'ok': False, 'situacao': 'relogio',
                'mensagem': 'O relógio do computador voltou. Ajuste a data e a hora e abra o Torqa de novo.'}

    # A data efetiva nunca fica antes do último uso (voltar o relógio não estica prazo).
    hoje = max(hoje_sistema, anterior.date()) if anterior is not None else hoje_sistema
    _registrar_uso(max(agora, anterior) if anterior is not None else agora)

    token = ler_licenca_salva()
    if token:
        try:
            payload = licenca_core.verificar_token(token)
        except LicencaInvalida as exc:
            return {**base, 'ok': False, 'situacao': 'invalida', 'mensagem': exc.detalhe}
        if payload.get('maquina') != maquina():
            return {**base, 'ok': False, 'situacao': 'outra_maquina',
                    'mensagem': 'A licença salva é de outro computador. Ative novamente.'}
        vence = licenca_core.vencimento(payload)
        restantes = (vence - hoje).days
        dados = {**base, 'cliente': payload.get('cliente', ''), 'plano': payload.get('plano', ''),
                 'vence': vence.isoformat(), 'dias_restantes': restantes}
        if restantes < 0:
            return {**dados, 'ok': False, 'situacao': 'vencida',
                    'mensagem': f'Licença vencida em {vence.strftime("%d/%m/%Y")}. '
                                'Cole uma licença nova para continuar.'}
        if restantes <= AVISO_DIAS:
            return {**dados, 'ok': True, 'situacao': 'aviso_renovacao',
                    'aviso': f'Licença vence em {restantes} dia(s). Renove para não parar.'}
        return {**dados, 'ok': True, 'situacao': 'licenca', 'mensagem': 'Licença ativa.'}

    instalacao = _marca_mais_antiga(hoje)
    fim = instalacao + timedelta(days=TRIAL_DIAS)
    restantes = (fim - hoje).days
    dados = {**base, 'trial': True, 'vence': fim.isoformat(), 'dias_restantes': restantes,
             'plano': 'Teste gratuito'}
    if restantes <= 0:
        return {**dados, 'ok': False, 'situacao': 'teste_encerrado',
                'mensagem': f'Os {TRIAL_DIAS} dias de teste terminaram. '
                            'Ative uma licença para continuar usando.'}
    if restantes <= 2:
        return {**dados, 'ok': True, 'situacao': 'aviso_teste',
                'aviso': f'Teste gratuito: restam {restantes} dia(s). Ative uma licença para não parar.'}
    return {**dados, 'ok': True, 'situacao': 'teste',
            'mensagem': f'Teste gratuito: restam {restantes} dia(s).'}


def bloqueado(info: dict) -> bool:
    return not bool(info.get('ok'))


def texto_situacao(info: dict) -> str:
    sit = info.get('situacao')
    if sit in ('licenca', 'aviso_renovacao'):
        texto = f'Licença {info.get("plano") or "Torqa"} · cliente {info.get("cliente") or "—"}'
        if info.get('vence'):
            texto += f' · válida até {date.fromisoformat(info["vence"]).strftime("%d/%m/%Y")}'
        return texto
    if sit in ('teste', 'aviso_teste'):
        return f'Teste gratuito · {info.get("dias_restantes")} dia(s) restante(s)'
    return info.get('mensagem') or 'Licença necessária'
