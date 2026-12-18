"""Marca do cliente: nome da loja, logo, cores, rodapé e tipo de negócio.

O Torqa é o produto; cada oficina ou autopeças configura a própria marca nas
Configurações. O banco guarda tudo na tabela `empresa` (uma linha só).
"""

from __future__ import annotations

import os
import re
import shutil

import caminhos
import db
import nucleo

COR_PRIMARIA_PADRAO = '#111827'
COR_DESTAQUE_PADRAO = '#FF6A00'

TIPOS_NEGOCIO = {
    'ambos': 'Oficina e autopeças (os dois)',
    'oficina': 'Oficina mecânica',
    'autopecas': 'Autopeças e balcão',
}

# Rotas que cada tipo de negócio mostra no menu.
MENUS_TIPO = {
    'ambos': None,  # tudo
    'oficina': {'vendas'},  # esconde o balcão de peças
    'autopecas': {'os', 'agenda', 'veiculos'},  # esconde a parte de oficina
}


def empresa(con) -> dict:
    row = con.execute('SELECT * FROM empresa WHERE id=1').fetchone()
    dados = dict(row) if row else {}
    dados.setdefault('nome', '')
    dados.setdefault('logo_path', '')
    dados.setdefault('cor_primaria', COR_PRIMARIA_PADRAO)
    dados.setdefault('cor_secundaria', COR_DESTAQUE_PADRAO)
    dados.setdefault('rodape', '')
    dados.setdefault('tipo_negocio', 'ambos')
    dados.setdefault('site', '')
    return dados


def nome_loja(con, padrao: str = '') -> str:
    nome = (empresa(con).get('nome') or '').strip()
    return nome or padrao


def tipo_negocio(con) -> str:
    t = (empresa(con).get('tipo_negocio') or 'ambos').strip().lower()
    return t if t in TIPOS_NEGOCIO else 'ambos'


def rota_visivel(tipo: str, rota: str) -> bool:
    ocultas = MENUS_TIPO.get(tipo or 'ambos')
    return True if ocultas is None else rota not in ocultas


def logo_path(con) -> str:
    p = (empresa(con).get('logo_path') or '').strip()
    return p if p and os.path.exists(p) else ''


def cores(con) -> dict:
    e = empresa(con)
    prim = normalizar_cor(e.get('cor_primaria'), COR_PRIMARIA_PADRAO)
    dest = normalizar_cor(e.get('cor_secundaria'), COR_DESTAQUE_PADRAO)
    return {'primaria': prim, 'destaque': dest}


def rodape(con) -> str:
    e = empresa(con)
    configurado = (e.get('rodape') or '').strip()
    if configurado:
        return configurado
    partes = [p for p in (e.get('nome'), e.get('telefone') or e.get('whatsapp'),
                          e.get('endereco')) if p]
    return ' · '.join(partes)


def normalizar_cor(valor, padrao: str) -> str:
    s = (valor or '').strip()
    if re.fullmatch(r'[0-9A-Fa-f]{6}', s):
        s = '#' + s
    if re.fullmatch(r'#[0-9A-Fa-f]{6}', s):
        return s.upper()
    return padrao


def cor_legivel(cor, fundo: str = '#FFFFFF') -> str:
    """Escurece a cor de destaque até ficar legível como texto sobre o fundo."""
    from ui_base import contraste, misturar
    c = normalizar_cor(cor, COR_DESTAQUE_PADRAO)
    for _ in range(24):
        if contraste(c, fundo) >= 4.5:
            break
        c = misturar(c, '#000000', 0.08)
    return c


def salvar_empresa(con, dados: dict) -> None:
    """Grava os dados da empresa/unidade do cliente (uma única linha)."""
    nucleo.exigir('config')
    texto = nucleo.texto
    nome = texto(dados.get('nome'), 'nome da loja', 120)
    cnpj = nucleo.somente_digitos(dados.get('cnpj'))
    email = texto(dados.get('email'), 'e-mail', 160)
    if not nucleo.email_valido(email):
        raise ValueError('e-mail inválido')
    tipo = (dados.get('tipo_negocio') or 'ambos').strip().lower()
    if tipo not in TIPOS_NEGOCIO:
        raise ValueError('tipo de negócio inválido')
    prim = normalizar_cor(dados.get('cor_primaria'), COR_PRIMARIA_PADRAO)
    dest = normalizar_cor(dados.get('cor_secundaria'), COR_DESTAQUE_PADRAO)
    valores = (
        nome, cnpj, texto(dados.get('telefone'), 'telefone', 25),
        texto(dados.get('whatsapp'), 'whatsapp', 25), email,
        texto(dados.get('endereco'), 'endereço', 200),
        texto(dados.get('horario'), 'horário', 120),
        texto(dados.get('rodape'), 'rodapé', 300),
        prim, dest, tipo,
    )
    with db.transacao(con):
        con.execute(
            'UPDATE empresa SET nome=?, cnpj=?, telefone=?, whatsapp=?, email=?, endereco=?, '
            'horario=?, rodape=?, cor_primaria=?, cor_secundaria=?, tipo_negocio=? WHERE id=1',
            valores,
        )
        nucleo.auditar(con, 'empresa_editada', 'empresa', '1', nome or 'sem nome')


def salvar_logo(con, origem: str) -> str:
    """Copia a imagem do logo para a pasta de dados e guarda o caminho."""
    nucleo.exigir('config')
    if not origem or not os.path.isfile(origem):
        raise ValueError('escolha um arquivo de imagem PNG')
    ext = os.path.splitext(origem)[1].lower()
    if ext not in ('.png', '.gif', '.ppm', '.pgm'):
        raise ValueError('use uma imagem PNG (o Tkinter não lê JPG sem conversão)')
    destino = os.path.join(caminhos.dados(), 'marca_cliente' + ext)
    try:
        if os.path.abspath(origem) != os.path.abspath(destino):
            shutil.copy2(origem, destino)
    except OSError as exc:
        raise ValueError(f'não foi possível copiar o logo: {exc}')
    with db.transacao(con):
        con.execute('UPDATE empresa SET logo_path=? WHERE id=1', (destino,))
        nucleo.auditar(con, 'empresa_logo', 'empresa', '1', os.path.basename(origem))
    return destino


def remover_logo(con) -> None:
    nucleo.exigir('config')
    with db.transacao(con):
        con.execute("UPDATE empresa SET logo_path='' WHERE id=1")
        nucleo.auditar(con, 'empresa_logo_removido', 'empresa', '1', '')


def salvar_preferencia(con, chave: str, valor: str) -> None:
    db.definir_config(con, chave, valor)
