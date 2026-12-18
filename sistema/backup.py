"""Backup verificado e restauração.

A cópia usa a API de backup do SQLite (consistente mesmo com o banco aberto),
depois abre a cópia e roda `PRAGMA integrity_check`. Uma cópia que não passa no
teste é apagada: melhor não ter backup do que ter um backup falso.
"""

from __future__ import annotations

import os
import shutil
from datetime import datetime

import caminhos
import db


def criar(con, destino_pasta: str | None = None, rotulo: str = '') -> str:
    pasta = destino_pasta or caminhos.backups()
    os.makedirs(pasta, exist_ok=True)
    nome = f'oficina360_{datetime.now():%Y-%m-%d_%H-%M-%S}{("_" + rotulo) if rotulo else ""}.db'
    alvo = os.path.join(pasta, nome)
    con.execute('PRAGMA wal_checkpoint(FULL)')
    destino = db.conexao_copia(alvo)
    try:
        con.backup(destino)
    finally:
        destino.close()
    for sufixo in ('-wal', '-shm'):
        try:
            os.remove(alvo + sufixo)
        except OSError:
            pass
    if not verificar(alvo):
        os.remove(alvo)
        raise OSError('a cópia não passou na verificação de integridade')
    _purgar(pasta, manter=30)
    externa = caminhos.pasta_externa()
    if externa and os.path.abspath(externa) != os.path.abspath(pasta):
        try:
            shutil.copy2(alvo, os.path.join(externa, nome))
        except OSError:
            pass
    db.definir_config(con, 'ultimo_backup', db.agora())
    return alvo


def verificar(caminho: str) -> bool:
    """Abre a cópia com a chave correta e confere a integridade."""
    ok, _problemas = db.verificar_integridade(caminho)
    if not ok:
        return False
    try:
        c = db.abrir_qualquer(caminho)
        try:
            c.execute('SELECT COUNT(*) FROM produtos').fetchone()
            return True
        finally:
            c.close()
    except Exception:
        return False


def listar() -> list[dict]:
    pasta = caminhos.backups()
    itens = []
    for nome in sorted(os.listdir(pasta), reverse=True):
        if not nome.endswith('.db'):
            continue
        p = os.path.join(pasta, nome)
        itens.append({'nome': nome, 'caminho': p, 'tamanho': os.path.getsize(p),
                      'quando': datetime.fromtimestamp(os.path.getmtime(p))})
    return itens


def restaurar(con, caminho: str) -> None:
    """Restaura por cima do banco atual. Quem chama deve fechar o programa."""
    if not verificar(caminho):
        raise OSError('o arquivo escolhido não é um backup válido')
    origem = db.abrir_qualquer(caminho)
    try:
        con.execute('PRAGMA wal_checkpoint(TRUNCATE)')
        origem.backup(con)
    finally:
        origem.close()


def _purgar(pasta: str, manter: int) -> None:
    arquivos = sorted(
        [f for f in os.listdir(pasta) if f.endswith('.db')],
        reverse=True,
    )
    for nome in arquivos[manter:]:
        try:
            os.remove(os.path.join(pasta, nome))
        except OSError:
            pass


def backup_do_dia_feito(con) -> bool:
    ultimo = db.config(con, 'ultimo_backup')
    return bool(ultimo and ultimo[:10] == db.agora()[:10])


def idade_dias(con) -> int | None:
    ultimo = db.config(con, 'ultimo_backup')
    if not ultimo:
        return None
    try:
        d = datetime.fromisoformat(ultimo)
    except ValueError:
        return None
    return (datetime.now() - d).days
