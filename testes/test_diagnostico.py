"""Diagnóstico para suporte: contagens e versões, nunca dados do cliente."""

import json

import diagnostico
import marca


def test_diagnostico_nao_contem_dados_do_cliente(con, dados, tmp_path):
    marca.salvar_empresa(con, {'nome': 'Loja Secreta do Zé', 'telefone': '11988887777'})
    con.execute(
        "UPDATE clientes SET nome='Cliente Confidencial', documento='12345678909', "
        "telefone='11977776666', email='segredo@exemplo.com' WHERE id=?", (dados['cliente'],))
    rel = diagnostico.gerar(con)
    texto = diagnostico.texto_relatorio(rel)
    for segredo in ('Cliente Confidencial', '12345678909', '11977776666', 'segredo@exemplo.com',
                    'Loja Secreta', 'Pastilha de freio', 'P1', '11999999999', 'Bosch'):
        assert segredo not in texto
    assert rel['contagens']['clientes'] == 1
    assert rel['contagens']['produtos'] == 1
    assert rel['contagens']['veiculos'] == 1
    assert rel['produto'] == 'Torqa'
    assert rel['versao_produto'] and rel['versao_banco'] >= 6
    assert rel['sistema'] and rel['criptografia_disponivel'] in (True, False)
    assert rel['licenca']['situacao'] in ('teste', 'aviso_teste', 'teste_encerrado', 'sem_registro')
    caminho = tmp_path / 'diagnostico.json'
    diagnostico.salvar(con, str(caminho))
    salvo = json.loads(caminho.read_text(encoding='utf-8'))
    assert salvo['contagens']['produtos'] == 1
    assert 'Cliente Confidencial' not in caminho.read_text(encoding='utf-8')
