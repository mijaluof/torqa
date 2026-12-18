"""Ferramenta do vendedor para emitir e conferir licenças do Torqa (offline).

Não vai no instalador do cliente. A chave privada fica em
`vendedor/chaves/chave_privada.pem` (ou na variável TORQA_CHAVE_PRIVADA);
o aplicativo do cliente leva só a chave pública embutida em licenca_core.py.

Exemplos:
    py vendedor/licencas_torqa.py gerar-chaves
    py vendedor/licencas_torqa.py emitir --cliente "Oficina do Zé" --plano Mensal --preco 99 --maquina AAAA-BBBB-CCCC-DDDD --dias 30
    py vendedor/licencas_torqa.py emitir --cliente "Auto Center Silva" --plano Anual --preco 990 --maquina AAAA-BBBB-CCCC-DDDD --dias 365 --arquivo licenca_silva.lic
    py vendedor/licencas_torqa.py verificar --arquivo licenca_silva.lic
    py vendedor/licencas_torqa.py exemplo

A cobrança é combinada fora do sistema; esta ferramenta não processa pagamentos.
"""

from __future__ import annotations

import argparse
import os
import sys
from datetime import date

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE, 'sistema'))

import licenca_core  # noqa: E402
from licenca_core import LicencaInvalida  # noqa: E402

CHAVE_PRIVADA = os.path.join(BASE, 'vendedor', 'chaves', 'chave_privada.pem')


def _ler_privada(caminho: str = '') -> str:
    caminho = caminho or os.environ.get('TORQA_CHAVE_PRIVADA') or CHAVE_PRIVADA
    with open(caminho, 'r', encoding='ascii') as f:
        return f.read()


def cmd_gerar_chaves(args):
    if os.path.exists(CHAVE_PRIVADA) and not args.forcar:
        print('Já existe chave privada em', CHAVE_PRIVADA)
        print('Use --forcar só se souber o que está fazendo: licenças antigas deixam de valer '
              'até você colar a chave pública nova em sistema/licenca_core.py.')
        return 1
    os.makedirs(os.path.dirname(CHAVE_PRIVADA), exist_ok=True)
    priv, pub = licenca_core.gerar_chaves()
    with open(CHAVE_PRIVADA, 'w', encoding='ascii') as f:
        f.write(priv)
    with open(os.path.join(os.path.dirname(CHAVE_PRIVADA), 'chave_publica.pem'), 'w', encoding='ascii') as f:
        f.write(pub)
    print('Chaves novas gravadas em', os.path.dirname(CHAVE_PRIVADA))
    print('Publique no código (sistema/licenca_core.py → CHAVE_PUBLICA_PADRAO):')
    print(pub)
    return 0


def cmd_emitir(args):
    try:
        priv = _ler_privada(args.chave)
    except OSError as exc:
        print('Não consegui ler a chave privada:', exc)
        return 1
    dias = int(args.dias)
    if dias < 1 or dias > 3660:
        print('Dias deve ficar entre 1 e 3660.')
        return 1
    inicio = date.fromisoformat(args.inicio) if args.inicio else date.today()
    payload = licenca_core.novo_payload(
        args.cliente, args.plano, args.preco, args.maquina, dias,
        inicio=inicio, observacao=args.obs, tipo='licenca')
    token = licenca_core.assinar(payload, priv)
    if args.arquivo:
        with open(args.arquivo, 'w', encoding='utf-8') as f:
            f.write(f'Licença {licenca_core.PRODUTO} · {payload["cliente"]} · {payload["plano"]}\n')
            f.write(f'Emitida em {payload["emitida"]} · válida até {payload["vence"]}\n')
            f.write(f'Computador: {payload["maquina"]}\n\n{token}\n')
        print('Arquivo gravado em', args.arquivo)
    print('Cliente :', payload['cliente'])
    print('Plano   :', payload['plano'], '| preço combinado:', payload['preco'])
    print('Máquina :', payload['maquina'])
    print('Validade:', payload['emitida'], 'a', payload['vence'], f'({dias} dias)')
    print('\nCole este código em Configurações > Licença > Ativar / renovar licença:\n')
    print(token)
    return 0


def _conferir(token: str, maquina: str = '', publica: str = '') -> None:
    # O vendedor confere com a chave pública do par dele (pode diferir da embutida em teste).
    chave = publica
    if not chave:
        pub_path = os.path.join(os.path.dirname(CHAVE_PRIVADA), 'chave_publica.pem')
        if os.path.exists(pub_path):
            chave = open(pub_path, 'r', encoding='ascii').read()
    payload = licenca_core.verificar_token(token, chave or None)
    restantes = licenca_core.dias_restantes(payload)
    print('VÁLIDA na assinatura:', payload['cliente'], '|', payload['plano'],
          '| computador', payload['maquina'], '| vence', payload['vence'],
          f'({restantes} dia(s))')
    if maquina and licenca_core.normalizar_maquina(maquina) != payload['maquina']:
        print('ATENÇÃO: a licença é de outra máquina.')


def cmd_verificar(args):
    try:
        if args.arquivo:
            with open(args.arquivo, 'r', encoding='utf-8') as f:
                bruto = f.read()
        else:
            bruto = args.token or sys.stdin.read()
        token = licenca_core.token_do_arquivo(bruto)
        _conferir(token, args.maquina, args.publica)
        return 0
    except (LicencaInvalida, OSError) as exc:
        print('INVÁLIDA:', exc)
        return 1


def cmd_exemplo(args):
    """Gera um par de chaves só na memória e mostra uma licença de exemplo (não salva nada)."""
    priv, pub = licenca_core.gerar_chaves()
    payload = licenca_core.novo_payload(
        'Oficina Exemplo (exemplo, não vale)', 'Mensal', 0, '0000-0000-0000-0000',
        30, observacao='exemplo')
    token = licenca_core.assinar(payload, priv)
    print('Token de exemplo (assinado por chave temporária, NÃO ativa em instalação real):\n')
    print(token)
    print('\nConferindo com a chave pública temporária:')
    _conferir(token, publica=pub)
    return 0


def main(argv=None):
    for fluxo in (sys.stdout, sys.stderr):
        try:
            fluxo.reconfigure(encoding='utf-8', errors='replace')
        except Exception:
            pass
    p = argparse.ArgumentParser(description='Licenças offline do Torqa (ferramenta do vendedor)')
    sub = p.add_subparsers(dest='cmd', required=True)

    g = sub.add_parser('gerar-chaves', help='gera um par Ed25519 novo (cuidado: invalida o par anterior)')
    g.add_argument('--forcar', action='store_true')
    g.set_defaults(func=cmd_gerar_chaves)

    e = sub.add_parser('emitir', help='emite uma licença para um cliente e um computador')
    e.add_argument('--cliente', required=True)
    e.add_argument('--plano', default='Mensal')
    e.add_argument('--preco', type=float, default=0.0, help='preço combinado, só informativo')
    e.add_argument('--maquina', required=True, help='ID do computador mostrado no sistema do cliente')
    e.add_argument('--dias', type=int, default=30)
    e.add_argument('--inicio', default='', help='AAAA-MM-DD (padrão: hoje)')
    e.add_argument('--obs', default='')
    e.add_argument('--arquivo', default='', help='grava também um .lic para enviar ao cliente')
    e.add_argument('--chave', default='', help='caminho da chave privada (padrão: vendedor/chaves/chave_privada.pem)')
    e.set_defaults(func=cmd_emitir)

    v = sub.add_parser('verificar', help='confere assinatura e validade de um token ou arquivo .lic')
    v.add_argument('--arquivo', default='')
    v.add_argument('--token', default='')
    v.add_argument('--maquina', default='')
    v.add_argument('--publica', default='', help='PEM público alternativo (testes)')
    v.set_defaults(func=cmd_verificar)

    x = sub.add_parser('exemplo', help='mostra um token de exemplo, sem gravar nada')
    x.set_defaults(func=cmd_exemplo)

    args = p.parse_args(argv)
    return args.func(args)


if __name__ == '__main__':
    raise SystemExit(main())
