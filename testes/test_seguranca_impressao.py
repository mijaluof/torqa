import os
import sqlite3

import pytest

import copia_banco
import db
import estoque
import impressao
import nucleo
import os_modulo
import seguranca_banco


def _caminho_banco(con) -> str:
    return con.execute('PRAGMA database_list').fetchone()[2]


def test_banco_nasce_criptografado(con):
    caminho = _caminho_banco(con)
    assert seguranca_banco.banco_criptografado(caminho)
    with open(caminho, 'rb') as f:
        assert f.read(16) != b'SQLite format 3\x00'
    # SQLite comum recusa o arquivo
    with pytest.raises(sqlite3.DatabaseError):
        c = sqlite3.connect(caminho)
        c.execute('SELECT COUNT(*) FROM sqlite_master').fetchone()


def test_chave_de_outra_maquina_nao_abre(con):
    from sqlcipher3 import dbapi2 as sqlcipher
    caminho = _caminho_banco(con)
    c = sqlcipher.connect(caminho)
    try:
        c.execute(f"PRAGMA key = '{seguranca_banco.chave_banco('OUTRA-MAQUINA-0000')}'")
        with pytest.raises(Exception):
            c.execute('SELECT COUNT(*) FROM sqlite_master').fetchone()
    finally:
        c.close()


def test_migracao_de_banco_plano_preserva_dados(tmp_path):
    caminho = str(tmp_path / 'antigo.db')
    plano = sqlite3.connect(caminho)
    for parte in db.ESQUEMA_V1.split(';'):
        if parte.strip():
            plano.execute(parte)
    plano.execute("INSERT INTO meta (chave, valor) VALUES ('schema', '1')")
    plano.execute('INSERT INTO empresa (id) VALUES (1)')
    plano.execute(
        "INSERT INTO produtos (id, nome, preco_centavos, criado_em) "
        "VALUES ('p1', 'Filtro de óleo', 4500, '2026-01-01 08:00:00')")
    plano.commit()
    plano.close()
    assert not seguranca_banco.banco_criptografado(caminho)

    con = db.abrir(caminho)
    try:
        assert seguranca_banco.banco_criptografado(caminho)
        row = con.execute("SELECT nome FROM produtos WHERE id='p1'").fetchone()
        assert row['nome'] == 'Filtro de óleo'
        assert db.versao(con) == db.VERSAO_ESQUEMA
        assert row is not None
    finally:
        con.close()


def test_backup_antigo_em_sqlite_comum_e_criptografado(tmp_path):
    pasta = tmp_path / 'backups'
    pasta.mkdir()
    antigo = str(pasta / 'oficina360_velho.db')
    plano = sqlite3.connect(antigo)
    for parte in db.ESQUEMA_V1.split(';'):
        if parte.strip():
            plano.execute(parte)
    plano.execute("INSERT INTO meta (chave, valor) VALUES ('schema', '1')")
    plano.execute('INSERT INTO empresa (id) VALUES (1)')
    plano.commit()
    plano.close()
    assert db.migrar_backups(str(pasta)) == 1
    assert seguranca_banco.banco_criptografado(antigo)
    ok, problemas = db.verificar_integridade(antigo)
    assert ok, problemas


def test_exportacao_do_suporte_abre_o_banco(con, dados, tmp_path):
    estoque.entrada(con, dados['produto'], 3, 5000)
    caminho = _caminho_banco(con)
    saida = str(tmp_path / 'aberto.db')
    from sqlcipher3 import dbapi2 as sqlcipher
    origem = sqlcipher.connect(caminho)
    try:
        origem.execute(f"PRAGMA key = '{seguranca_banco.chave_banco()}'")
        origem.execute('SELECT count(*) FROM sqlite_master').fetchone()
        origem.row_factory = sqlcipher.Row
        alvo = sqlite3.connect(saida)
        try:
            copia_banco.exportar_plano(origem, alvo)
        finally:
            alvo.close()
    finally:
        origem.close()
    assert not seguranca_banco.banco_criptografado(saida)
    plano = sqlite3.connect(saida)
    try:
        assert plano.execute('SELECT COUNT(*) FROM produtos').fetchone()[0] == 1
        assert plano.execute('SELECT COUNT(*) FROM movimentos').fetchone()[0] == 1
    finally:
        plano.close()


def test_html_da_os_tem_cliente_veiculo_e_totais(con, dados):
    estoque.entrada(con, dados['produto'], 5, 5000)
    oid = os_modulo.criar_os(con, dados['cliente'], dados['veiculo'],
                             'Ruído ao frear', 88000, 'Carlos')
    os_modulo.adicionar_servico(con, oid, 'Troca de pastilhas', 1.5, '150,00')
    os_modulo.adicionar_peca(con, oid, dados['produto'], 2)
    orc = os_modulo.gerar_orcamento(con, oid, '20,00')
    os_modulo.aprovar_orcamento(con, orc['id'])
    texto = impressao.html_os(con, oid)
    assert 'Cliente Teste' in texto
    assert 'ABC1234' in texto
    assert 'Ruído ao frear' in texto
    assert 'Troca de pastilhas' in texto
    assert 'Pastilha de freio' in texto
    assert 'R$ 150,00' in texto  # mão de obra
    assert 'R$ 200,00' in texto  # peças
    assert 'R$ 330,00' in texto  # total com desconto de 20
    assert 'ORDEM DE SERVIÇO' in texto
    assert '<!doctype html>' in texto


def test_html_do_orcamento_mostra_versao_e_validade(con, dados):
    oid = os_modulo.criar_os(con, dados['cliente'], dados['veiculo'], 'Revisão')
    os_modulo.adicionar_servico(con, oid, 'Revisão completa', 2, '200,00')
    orc = os_modulo.gerar_orcamento(con, oid, '0')
    texto = impressao.html_os(con, oid, orc['id'])
    assert 'ORÇAMENTO' in texto
    assert 'versão 1' in texto
    assert 'só começa após a aprovação' in texto


def test_etiquetas_escapam_html_e_mostram_preco(con, dados):
    pid = dados['produto']
    con.execute("UPDATE produtos SET nome='Pastilha <script>alert(1)</script>' WHERE id=?",
                (pid,))
    p = con.execute('SELECT * FROM produtos WHERE id=?', (pid,)).fetchone()
    texto = impressao.html_etiquetas(con, [p])
    assert '&lt;script&gt;' in texto
    assert '<script>alert(1)</script>' not in texto
    assert 'R$ 100,00' in texto
    assert 'repeat(3, 1fr)' in texto


def test_salvar_documento_usa_pasta_de_documentos(con, dados, tmp_path, monkeypatch):
    monkeypatch.setenv('OFICINA360_DADOS', str(tmp_path))
    caminho = impressao.salvar('<html>ok</html>', 'teste')
    assert os.path.isfile(caminho)
    assert caminho.startswith(str(tmp_path))
    with open(caminho, encoding='utf-8') as f:
        assert f.read() == '<html>ok</html>'
