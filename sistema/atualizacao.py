"""Atualização segura do Torqa: versão, cópia antes de migrar e volta atrás.

O Torqa nunca se atualiza sozinho e nunca baixa executável da internet.
* antes de qualquer migração de esquema, `db.abrir` grava uma cópia
  `oficina360.db.antes_vN_de_vM` ao lado do banco;
* `verificar_nova_versao` só consulta (se houver um endereço configurado) um
  JSON com a versão mais recente; sem internet ou sem endereço, avisa e segue;
* para atualizar, o cliente instala o `Instalar_Torqa.exe` novo por cima; o
  banco é migrado com a cópia de segurança já feita;
* para voltar atrás: fechar o Torqa, restaurar a cópia anterior à migração e
  abrir com o executável anterior guardado pelo suporte (`_anterior`).
"""

from __future__ import annotations

import glob
import json
import os
import re
import urllib.request
from datetime import datetime

import backup
import caminhos
import db
import produto


def _versao_tupla(v: str) -> tuple[int, ...]:
    nums = [int(x) for x in re.findall(r'\d+', v or '')]
    while len(nums) < 3:
        nums.append(0)
    return tuple(nums[:4])


def comparar_versoes(a: str, b: str) -> int:
    """-1 se a < b, 0 se iguais, 1 se a > b."""
    ta, tb = _versao_tupla(a), _versao_tupla(b)
    return (ta > tb) - (ta < tb)


def backups_pre_migracao() -> list[dict]:
    base = caminhos.banco()
    itens = []
    for caminho in glob.glob(base + '.antes_v*_de_v*'):
        m = re.search(r'\.antes_v(\d+)_de_v(\d+)$', caminho)
        if not m:
            continue
        itens.append({
            'caminho': caminho,
            'nome': os.path.basename(caminho),
            'para': int(m.group(1)),
            'de': int(m.group(2)),
            'quando': datetime.fromtimestamp(os.path.getmtime(caminho)),
            'tamanho': os.path.getsize(caminho),
        })
    return sorted(itens, key=lambda x: x['quando'], reverse=True)


def estado(con) -> dict:
    copias = backups_pre_migracao()
    return {
        'produto': produto.PRODUTO_NOME,
        'versao_produto': produto.PRODUTO_VERSAO,
        'versao_banco': db.versao(con),
        'versao_esperada_banco': db.VERSAO_ESQUEMA,
        'backups_pre_migracao': copias,
        'pode_voltar': bool(copias),
    }


def verificar_nova_versao(url: str = '', timeout: int = 4) -> dict:
    """Consulta um JSON {'versao': 'x.y.z', 'notas': '...', 'instalador': 'https://...'}.

    Nunca baixa nem executa nada. Sem endereço ou sem internet, devolve um aviso
    amigável e o programa continua funcionando normalmente.
    """
    url = (url or '').strip()
    if not url:
        return {'ok': False, 'motivo': 'sem_url',
                'mensagem': 'Nenhum endereço de atualização configurado. '
                            'Para atualizar, peça o instalador novo ao revendedor.'}
    try:
        req = urllib.request.Request(url, headers={'User-Agent': f'{produto.PRODUTO_NOME}/{produto.PRODUTO_VERSAO}'})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            dados = json.loads(resp.read(20000).decode('utf-8'))
        remota = str(dados.get('versao', '')).strip()
        if not re.fullmatch(r'\d+(\.\d+){1,3}', remota):
            return {'ok': False, 'motivo': 'invalido',
                    'mensagem': 'O endereço respondeu, mas sem uma versão válida.'}
        cmp = comparar_versoes(remota, produto.PRODUTO_VERSAO)
        return {'ok': True, 'versao_remota': remota, 'nova': cmp > 0,
                'notas': str(dados.get('notas', ''))[:500],
                'instalador': str(dados.get('instalador', ''))[:300],
                'mensagem': (f'Há uma versão nova disponível: {remota}. '
                             'Baixe o instalador novo pelo canal oficial e execute por cima desta instalação.'
                             if cmp > 0 else f'Você já está na versão mais recente ({remota}).')}
    except Exception as exc:
        return {'ok': False, 'motivo': 'offline',
                'mensagem': f'Não foi possível verificar agora ({exc}). '
                            'O sistema continua funcionando normalmente offline.'}


def restaurar_pre_migracao(con, caminho_copia: str) -> str:
    """Restaura uma cópia feita antes de migrar. Exige fechar e abrir com o exe anterior."""
    permitidos = {os.path.abspath(i['caminho']) for i in backups_pre_migracao()}
    if os.path.abspath(caminho_copia) not in permitidos:
        raise ValueError('esta cópia não é um backup anterior à migração desta instalação')
    if not backup.verificar(caminho_copia):
        raise ValueError('a cópia anterior não passou na verificação de integridade')
    backup.restaurar(con, caminho_copia)
    return caminho_copia
