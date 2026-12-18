"""Atualização segura: versão, cópia antes de migrar e volta atrás."""

import os
import shutil

import pytest

import atualizacao
import cadastros
import caminhos
import db


def test_comparar_versoes():
    assert atualizacao.comparar_versoes('2.0.0', '1.9.9') == 1
    assert atualizacao.comparar_versoes('1.5.0', '1.5.0') == 0
    assert atualizacao.comparar_versoes('1.4.0', '1.5.0') == -1
    assert atualizacao.comparar_versoes('1.10.0', '1.9.9') == 1


def test_verificar_sem_url_e_offline_nao_quebra():
    r = atualizacao.verificar_nova_versao('')
    assert r['ok'] is False and r['motivo'] == 'sem_url'
    r = atualizacao.verificar_nova_versao('http://127.0.0.1:9/versao.json', timeout=1)
    assert r['ok'] is False and r['motivo'] == 'offline'
    assert 'continua funcionando' in r['mensagem']


def test_backup_antes_de_migrar_lista_e_restaura(con, dados, tmp_path):
    # Monta o banco no caminho oficial da pasta temporária e tira uma cópia
    # equivalente à que db.abrir grava antes de migrar.
    caminho_banco = caminhos.banco()
    con.execute('PRAGMA wal_checkpoint(FULL)')
    destino = db.conexao_copia(caminho_banco)
    try:
        con.backup(destino)
    finally:
        destino.close()
    for sufixo in ('-wal', '-shm'):
        try:
            os.remove(caminho_banco + sufixo)
        except OSError:
            pass
    copia = caminho_banco + '.antes_v6_de_v5'
    shutil.copy2(caminho_banco, copia)

    assert len(cadastros.buscar_produtos(con, '')) == 1
    cadastros.salvar_produto(con, {'nome': 'Produto Posterior', 'preco': '10,00'})
    assert len(cadastros.buscar_produtos(con, '')) == 2

    est = atualizacao.estado(con)
    assert est['pode_voltar'] is True
    assert est['backups_pre_migracao'][0]['nome'] == 'oficina360.db.antes_v6_de_v5'
    assert est['versao_banco'] == db.VERSAO_ESQUEMA

    # Caminho estranho é recusado: só restaura cópias que o próprio Torqa fez.
    outra_pasta = tmp_path / 'outra_pasta'
    outra_pasta.mkdir()
    with pytest.raises(ValueError):
        atualizacao.restaurar_pre_migracao(con, str(outra_pasta / 'oficina360.db.antes_v6_de_v5'))

    atualizacao.restaurar_pre_migracao(con, copia)
    restantes = [p['nome'] for p in cadastros.buscar_produtos(con, '')]
    assert restantes == ['Pastilha de freio']
