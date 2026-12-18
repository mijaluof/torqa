import os
import sys

import pytest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE, 'sistema'))


@pytest.fixture()
def con(tmp_path, monkeypatch):
    monkeypatch.setenv('OFICINA360_DADOS', str(tmp_path))
    import db
    import nucleo
    conexao = db.abrir(str(tmp_path / 'teste.db'))
    nucleo.entrar({'id': 't', 'nome': 'Teste', 'papel': 'dono', 'login': 'teste'})
    yield conexao
    conexao.close()


@pytest.fixture()
def dados(con):
    import cadastros
    cid = cadastros.salvar_cliente(con, {'nome': 'Cliente Teste', 'telefone': '11999999999'})
    vid = cadastros.salvar_veiculo(con, {
        'cliente_id': cid, 'placa': 'ABC1234', 'marca': 'VW', 'modelo': 'Gol',
    })
    pid = cadastros.salvar_produto(con, {
        'nome': 'Pastilha de freio', 'marca': 'Bosch', 'sku': 'P1',
        'custo': '50,00', 'preco': '100,00', 'estoque_min': 2,
    })
    return {'cliente': cid, 'veiculo': vid, 'produto': pid}
