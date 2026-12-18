"""Diagnóstico para suporte: SÓ versões, ambiente e contagens.

Regra de privacidade: este relatório nunca inclui nome de cliente, CPF/CNPJ,
telefone, endereço, nome de produto, preço, nome da loja nem qualquer texto
digitado pelo usuário. Só quantidades e estados. Quem envia decide quando e
para quem; o Torqa não envia nada sozinho.
"""

from __future__ import annotations

import json
import os
import platform
import sys

import backup
import caminhos
import db
import licenciamento
import marca
import produto

TABELAS = (
    'clientes', 'veiculos', 'produtos', 'movimentos', 'vendas', 'venda_itens',
    'pagamentos', 'ordens', 'os_servicos', 'os_pecas', 'orcamentos', 'agenda',
    'fornecedores', 'compras', 'compra_itens', 'contas', 'conta_parcelas',
    'despesas', 'produtos_inativos', 'usuarios_ativos', 'auditoria',
)


def contagens(con) -> dict:
    resultado = {}
    for tabela in TABELAS:
        try:
            if tabela == 'produtos_inativos':
                n = con.execute("SELECT COUNT(*) AS n FROM produtos WHERE ativo=0").fetchone()['n']
            elif tabela == 'usuarios_ativos':
                n = con.execute("SELECT COUNT(*) AS n FROM usuarios WHERE ativo=1").fetchone()['n']
            else:
                n = con.execute(f'SELECT COUNT(*) AS n FROM {tabela}').fetchone()['n']
            resultado[tabela] = int(n)
        except Exception:
            resultado[tabela] = None
    return resultado


def gerar(con) -> dict:
    st = db.status_banco(caminhos.banco())
    try:
        lic = licenciamento.status()
        licenca = {'situacao': lic.get('situacao'), 'trial': bool(lic.get('trial')),
                   'dias_restantes': lic.get('dias_restantes')}
    except Exception:
        licenca = {'situacao': 'desconhecida'}
    try:
        tipo = marca.tipo_negocio(con)
        e = marca.empresa(con)
        marca_info = {
            'tipo_negocio': tipo,
            'logo_configurado': bool(marca.logo_path(con)),
            'cor_destaque_personalizada': (e.get('cor_secundaria') or '').upper() != marca.COR_DESTAQUE_PADRAO,
            'rodape_configurado': bool((e.get('rodape') or '').strip()),
        }
    except Exception:
        marca_info = {}
    return {
        'gerado_em': db.agora(),
        'produto': produto.PRODUTO_NOME,
        'versao_produto': produto.PRODUTO_VERSAO,
        'versao_banco': db.versao(con),
        'versao_esperada_banco': db.VERSAO_ESQUEMA,
        'sistema': platform.platform(),
        'python': platform.python_version(),
        'arquitetura': platform.machine(),
        'executavel': bool(getattr(sys, 'frozen', False)),
        'criptografia_disponivel': db.criptografia_disponivel(),
        'banco_criptografado': bool(st.get('criptografado')),
        'backup_dias': backup.idade_dias(con),
        'backups_pre_migracao': len([1 for i in __import__('atualizacao').backups_pre_migracao()]),
        'contagens': contagens(con),
        'licenca': licenca,
        'marca': marca_info,
    }


def texto_relatorio(dados: dict) -> str:
    return json.dumps(dados, ensure_ascii=False, indent=2)


def salvar(con, destino: str) -> str:
    dados = gerar(con)
    pasta = os.path.dirname(os.path.abspath(destino))
    if pasta:
        os.makedirs(pasta, exist_ok=True)
    with open(destino, 'w', encoding='utf-8') as f:
        f.write(texto_relatorio(dados))
    return destino
