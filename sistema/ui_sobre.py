"""Sobre o Torqa, licença e ajuda rápida (F1)."""

from __future__ import annotations

import tkinter as tk
from datetime import date

import licenciamento
import marca
import produto
from tela_licenca import TelaLicenca
from ui_base import (COR, FONTE, botao, carregar_imagem, fs, imagem_limitada)


class SobreDialogo(tk.Toplevel):
    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.title(f'Sobre o {produto.PRODUTO_NOME}')
        self.configure(bg=COR['card'])
        self.geometry('680x640')
        self.minsize(600, 560)
        if app.winfo_viewable():
            self.transient(app)
        self.grab_set()
        self.bind('<Escape>', lambda e: self._fechar())

        topo = tk.Frame(self, bg=COR['card'])
        topo.pack(fill='x', padx=26, pady=(22, 6))
        logo = carregar_imagem(self, produto.arquivo_marca('torqa_horizontal_300.png'))
        if logo is not None:
            lbl = tk.Label(topo, image=logo, bg=COR['card'], bd=0)
            lbl.image = logo
            lbl.pack(anchor='w')
        tk.Label(topo, text=f'Versão {produto.PRODUTO_VERSAO}', bg=COR['card'], fg=COR['fraco'],
                 font=(FONTE, fs(10), 'bold')).pack(anchor='w', pady=(6, 0))

        corpo = tk.Frame(self, bg=COR['card'])
        corpo.pack(fill='both', expand=True, padx=26, pady=6)
        tk.Label(corpo, text=produto.PRODUTO_DESCRICAO, bg=COR['card'], fg=COR['texto'],
                 font=(FONTE, fs(10)), wraplength=610, justify='left').pack(anchor='w', pady=(4, 10))

        loja = marca.nome_loja(self.app.con, 'Loja ainda sem nome nas Configurações')
        info = licenciamento.status()
        caixa = tk.Frame(corpo, bg=COR['primaria_suave'], highlightbackground=COR['borda'],
                         highlightthickness=1)
        caixa.pack(fill='x', pady=4)
        self.lbl_lic = tk.Label(caixa, text='', bg=COR['primaria_suave'], fg=COR['texto'],
                                font=(FONTE, fs(9)), justify='left', wraplength=590)
        self.lbl_lic.pack(anchor='w', padx=12, pady=10)
        self.lbl_loja = tk.Label(corpo, text=f'Loja: {loja}', bg=COR['card'], fg=COR['texto'],
                                 font=(FONTE, fs(9)))
        self.lbl_loja.pack(anchor='w', pady=(8, 0))
        tk.Label(corpo, text=f'ID deste computador: {info.get("maquina", "")}', bg=COR['card'],
                 fg=COR['fraco'], font=('Consolas', fs(9))).pack(anchor='w', pady=(2, 0))
        tk.Label(corpo,
                 text='"Torqa" é o nome de trabalho deste produto. Antes de vender, conferir '
                      'marca e domínio. O logotipo Torqa é do produto; o nome, o logotipo e as '
                      'cores da loja ficam nas Configurações de cada cliente.',
                 bg=COR['card'], fg=COR['fraco'], font=(FONTE, fs(8)), wraplength=610,
                 justify='left').pack(anchor='w', pady=(12, 0))
        self._atualizar_licenca()

        rodape = tk.Frame(self, bg=COR['card'])
        rodape.pack(fill='x', padx=26, pady=(4, 18))
        botao(rodape, 'Licença e renovação', self._licenca, 'neutro').pack(side='left')
        botao(rodape, 'Copiar ID do computador', self._copiar_id, 'neutro').pack(side='left', padx=6)
        botao(rodape, 'Fechar', self._fechar, 'primaria').pack(side='right')
        self._topo()
        self.after(120, lambda: self.focus_force())

    def _topo(self):
        self.lift()
        self.attributes('-topmost', True)
        self.after(350, lambda: self.attributes('-topmost', False))

    def _atualizar_licenca(self):
        info = licenciamento.status()
        situacao = licenciamento.texto_situacao(info)
        detalhe = ''
        if info.get('situacao') in ('licenca', 'aviso_renovacao'):
            detalhe = f'\nCliente: {info.get("cliente") or "—"} · Plano: {info.get("plano") or "—"}'
            if info.get('vence'):
                detalhe += f' · Válida até {date.fromisoformat(info["vence"]).strftime("%d/%m/%Y")}'
        elif info.get('trial'):
            detalhe = '\nTeste gratuito em andamento. Ative uma licença quando quiser continuar.'
        self.lbl_lic.configure(text='Licença: ' + situacao + detalhe)

    def _licenca(self):
        d = TelaLicenca(self.app, bloqueado=False, ao_ativar=self._apos_licenca,
                        info=licenciamento.status())
        self.wait_window(d)
        try:
            self._atualizar_licenca()
        except tk.TclError:
            pass

    def _apos_licenca(self):
        try:
            self.app.atualizar_licenca_na_tela()
            self._atualizar_licenca()
        except Exception:
            pass

    def _copiar_id(self):
        info = licenciamento.status()
        self.clipboard_clear()
        self.clipboard_append(info.get('maquina', ''))
        self.lbl_lic.configure(text='ID copiado: ' + info.get('maquina', ''))

    def _fechar(self):
        try:
            self.grab_release()
        except tk.TclError:
            pass
        self.destroy()


class AjudaDialogo(tk.Toplevel):
    TEXTO = """PRIMEIROS PASSOS
1. Configurações → Empresa: nome da loja, logo, cor de destaque, rodapé e tipo de negócio.
2. Cadastros: clientes, veículos, produtos e serviços; Novo, Editar e Excluir em cada tela (com confirmação e histórico preservado).
3. Ordens de serviço: seis passos simples (cliente, carro, problema, peças e serviços, valor, concluir).
4. Balcão (F4): busque ou leia o código de barras, monte o carrinho e finalize a venda.
5. Estoque é um livro: entrada, baixa e ajuste geram movimentações; correção vira estorno.

ATALHOS DE TECLADO
F1 ................. esta ajuda
F2 ................. buscar cliente, placa, peça ou OS
F4 ................. abrir o Balcão (nova venda)
F5 ................. atualizar a tela atual
F6 ................. Ordens de serviço
F11 ................ tela cheia (liga/desliga)
Ctrl+N ............. nova OS
Ctrl+B ............. nova venda (Balcão)
Ctrl+P ............. novo produto
Alt+← .............. voltar para a tela anterior
Nos diálogos: Enter confirma o botão principal e Esc fecha.
A− / A+ ............ tamanho das letras em Configurações → Aparência.

SEGURANÇA E DADOS
O banco fica em %LOCALAPPDATA%\\Oficina360\\oficina360.db (criptografado com o ID deste computador).
Cada migração de esquema guarda uma cópia antes de alterar: ...\\oficina360.db.antes_vN_de_vM.
Faça backup em Configurações → Backup; a pasta externa é opcional.
Nunca envie o banco nem dados de clientes para suporte: use Configurações → Suporte → Enviar diagnóstico (só contagens e versões).

LICENÇA
Teste gratuito de 7 dias. Depois, ative a licença em Configurações → Licença ou em "Sobre o Torqa".
A licença é presa a este computador (ID acima); renovação é manual: cole o código novo.

MAIS DETALHES
A pasta docs do produto tem: ARQUITETURA.md, IMPRESSAO.md, MERCADO-LIVRE.md, PAINEL.md,
LICENCIAMENTO.md, ATUALIZACAO.md, ACESSO-REMOTO.md, AJUDA.md e POLITICA-PRIVACIDADE.md.
"""

    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.title(f'Ajuda · {produto.PRODUTO_NOME}')
        self.configure(bg=COR['fundo'])
        self.geometry('820x680')
        self.minsize(700, 520)
        if app.winfo_viewable():
            self.transient(app)
        self.grab_set()
        self.bind('<Escape>', lambda e: self._fechar())
        topo = tk.Frame(self, bg=COR['fundo'])
        topo.pack(fill='x', padx=20, pady=(16, 6))
        tk.Label(topo, text='Ajuda rápida', bg=COR['fundo'], fg=COR['texto'],
                 font=(FONTE, fs(17), 'bold')).pack(side='left')
        botao(topo, 'Fechar', self._fechar, 'neutro').pack(side='right')
        texto = tk.Text(self, font=(FONTE, fs(10)), bg=COR['card'], fg=COR['texto'],
                        relief='solid', bd=1, padx=16, pady=12, wrap='word',
                        highlightbackground=COR['borda'], highlightthickness=1)
        texto.pack(fill='both', expand=True, padx=20, pady=(0, 16))
        texto.insert('1.0', self.TEXTO)
        texto.configure(state='disabled')
        self.lift()
        self.attributes('-topmost', True)
        self.after(350, lambda: self.attributes('-topmost', False))
        self.after(120, lambda: self.focus_force())

    def _fechar(self):
        try:
            self.grab_release()
        except tk.TclError:
            pass
        self.destroy()
