"""Marca do cliente (nome, logo, cores, rodapé), tipo de negócio e impressos."""

import os

import pytest

import cadastros
import marca
import nucleo
import os_modulo
import ui_base


def test_salvar_empresa_grava_marca_e_audita(con):
    marca.salvar_empresa(con, {
        'nome': 'Auto Center Silva', 'tipo_negocio': 'autopecas',
        'cor_secundaria': '#0ea5e9', 'rodape': 'Obrigado pela preferência!',
        'telefone': '(11) 9999-0000',
    })
    e = marca.empresa(con)
    assert e['nome'] == 'Auto Center Silva'
    assert e['tipo_negocio'] == 'autopecas'
    assert e['cor_secundaria'] == '#0EA5E9'
    assert marca.nome_loja(con) == 'Auto Center Silva'
    assert marca.rodape(con) == 'Obrigado pela preferência!'
    acoes = [r['acao'] for r in nucleo.listar_auditoria(con, 10)]
    assert 'empresa_editada' in acoes


def test_tipo_negocio_escolhe_menus():
    assert marca.rota_visivel('ambos', 'os') and marca.rota_visivel('ambos', 'vendas')
    assert marca.rota_visivel('oficina', 'os') and not marca.rota_visivel('oficina', 'vendas')
    assert marca.rota_visivel('autopecas', 'vendas')
    assert not marca.rota_visivel('autopecas', 'os')
    assert not marca.rota_visivel('autopecas', 'agenda')
    assert not marca.rota_visivel('autopecas', 'veiculos')


def test_cor_invalida_usa_padrao_e_aplicar_marca_muda_paleta(con):
    marca.salvar_empresa(con, {'nome': 'Loja X', 'cor_secundaria': 'azul'})
    assert marca.cores(con)['destaque'] == '#FF6A00'
    marca.salvar_empresa(con, {'nome': 'Loja X', 'cor_secundaria': '#2563EB'})
    paleta = ui_base.aplicar_marca(con)
    assert paleta['laranja'] == '#2563EB'
    # texto branco sobre o botão precisa de contraste confortável
    assert ui_base.contraste(paleta['primaria'], '#FFFFFF') >= 4.5
    ui_base.aplicar_marca(None)
    assert ui_base.COR['laranja'] == '#FF6A00'
    assert ui_base.contraste(ui_base.COR['primaria'], '#FFFFFF') >= 4.5
    ui_base.aplicar_marca(con)


def test_logo_copiado_removido_e_permissao(con, tmp_path):
    origem = tmp_path / 'logo.png'
    origem.write_bytes(b'\x89PNG\r\n\x1a\nfake')
    destino = marca.salvar_logo(con, str(origem))
    assert os.path.exists(destino) and marca.logo_path(con) == destino
    assert os.path.basename(destino).startswith('marca_cliente')
    acoes = [r['acao'] for r in nucleo.listar_auditoria(con, 10)]
    assert 'empresa_logo' in acoes
    marca.remover_logo(con)
    assert marca.logo_path(con) == ''
    jpg = tmp_path / 'logo.jpg'
    jpg.write_bytes(b'fake')
    with pytest.raises(ValueError):
        marca.salvar_logo(con, str(jpg))
    nucleo.entrar({'nome': 'Atendente', 'papel': 'atendente'})
    with pytest.raises(nucleo.SemPermissao):
        marca.salvar_empresa(con, {'nome': 'Não pode'})


def test_impressos_usam_marca_do_cliente(con, dados):
    import impressao
    marca.salvar_empresa(con, {
        'nome': 'Oficina do Zé', 'cor_secundaria': '#10B981', 'rodape': 'Zé · Obrigado!',
    })
    oid = os_modulo.criar_os(con, dados['cliente'], dados['veiculo'], 'Revisão')
    html = impressao.html_os(con, oid)
    assert 'Oficina do Zé' in html and 'Zé · Obrigado!' in html
    assert '#10B981' in html
    assert 'FMG' not in html and 'Oficina 360' not in html
    etiquetas = impressao.html_etiquetas(con, [cadastros.produto(con, dados['produto'])])
    assert 'Oficina do Zé' in etiquetas and 'Zé · Obrigado!' in etiquetas
    assert '#10B981' in etiquetas and 'Oficina 360' not in etiquetas


def test_demo_nao_apaga_marca_da_loja(con):
    import demo
    marca.salvar_empresa(con, {'nome': 'Minha Loja Real', 'cor_secundaria': '#7C3AED'})
    demo.carregar(con)
    assert marca.nome_loja(con) == 'Minha Loja Real'
    assert marca.cores(con)['destaque'] == '#7C3AED'
    demo.remover(con)
    assert marca.nome_loja(con) == 'Minha Loja Real'
