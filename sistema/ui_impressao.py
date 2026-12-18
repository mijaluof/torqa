"""Janela de impressão: escolhe a impressora e manda direto para ela."""

from __future__ import annotations

import json
import os
import tkinter as tk
from tkinter import ttk

import caminhos
import impressao
import impressao_nativa
from ui_base import COR, FONTE, Dialogo, aviso, botao, fs


def _preferencias() -> str:
    caminho = os.path.join(caminhos.dados(), 'impressao.json')
    try:
        with open(caminho, encoding='utf-8') as f:
            return json.load(f).get('impressora', '')
    except (OSError, ValueError):
        return ''


def _salvar_preferencia(nome: str):
    try:
        with open(os.path.join(caminhos.dados(), 'impressao.json'), 'w',
                  encoding='utf-8') as f:
            json.dump({'impressora': nome}, f)
    except OSError:
        pass


class DialogoImpressao(Dialogo):
    def __init__(self, app, titulo, modelo, html, nome_base, enviar):
        super().__init__(app, titulo, 560, 360)
        self.modelo = modelo
        self.html = html
        self.nome_base = nome_base
        self.enviar = enviar
        self.impressoras = []
        try:
            self.impressoras = impressao_nativa.impressoras()
        except Exception:
            self.impressoras = []

        corpo = self.corpo
        tk.Label(corpo, text=titulo, bg=COR['fundo'], fg=COR['texto'],
                 font=(FONTE, fs(14), 'bold')).pack(anchor='w')
        tk.Label(corpo, text='O documento vai direto para a impressora, '
                             'sem abrir o navegador.',
                 bg=COR['fundo'], fg=COR['fraco'], font=(FONTE, fs(9))).pack(anchor='w',
                                                                        pady=(0, 12))

        resumo = (f'{len(modelo["itens"])} etiqueta(s) · folha A4'
                  if 'itens' in modelo else
                  f'{modelo["tipo"]} {modelo["numero"]} — {modelo["cliente"]["nome"]}')
        caixa = tk.Frame(corpo, bg=COR['card'], highlightthickness=1,
                         highlightbackground=COR['borda'])
        caixa.pack(fill='x', pady=(0, 12))
        tk.Label(caixa, text=resumo, bg=COR['card'], fg=COR['texto'],
                 font=(FONTE, fs(10), 'bold'), anchor='w').pack(fill='x', padx=12, pady=(9, 0))
        tk.Label(caixa, text='Folha A4 · retrato', bg=COR['card'], fg=COR['fraco'],
                 font=(FONTE, fs(8)), anchor='w').pack(fill='x', padx=12, pady=(0, 9))

        grade = tk.Frame(corpo, bg=COR['fundo'])
        grade.pack(fill='x')
        tk.Label(grade, text='Impressora', bg=COR['fundo'], fg=COR['fraco'],
                 font=(FONTE, fs(8))).grid(row=0, column=0, sticky='w', padx=(0, 6))
        self.combo = ttk.Combobox(grade, values=self.impressoras, state='readonly',
                                  font=(FONTE, fs(10)), width=34)
        self.combo.grid(row=1, column=0, sticky='w', pady=(2, 10))
        preferida = _preferencia_valida(_preferencias(), self.impressoras)
        if not preferida:
            try:
                preferida = _preferencia_valida(impressao_nativa.impressora_padrao(),
                                                self.impressoras)
            except Exception:
                preferida = ''
        if preferida:
            self.combo.set(preferida)
        elif self.impressoras:
            self.combo.current(0)

        tk.Label(grade, text='Cópias', bg=COR['fundo'], fg=COR['fraco'],
                 font=(FONTE, fs(8))).grid(row=0, column=1, sticky='w', padx=(16, 6))
        self.copias = tk.Spinbox(grade, from_=1, to=20, width=4, font=(FONTE, fs(10)),
                                 relief='solid', bd=1)
        self.copias.grid(row=1, column=1, sticky='w', padx=(16, 0), pady=(2, 10))

        self.status = tk.Label(corpo, text='', bg=COR['fundo'], fg=COR['fraco'],
                               font=(FONTE, fs(9)), wraplength=480, justify='left')
        self.status.pack(fill='x', pady=(6, 0))

        if not self.impressoras:
            self.status.configure(
                text='Nenhuma impressora instalada neste computador.\n'
                     'Use “Salvar PDF” e imprima o arquivo depois.')

        botao(self.rodape, 'Cancelar', self.fechar, 'neutro').pack(side='right', padx=4)
        self.bt_imprimir = botao(self.rodape, 'Imprimir', self.imprimir, 'primaria')
        self.bt_imprimir.pack(side='right')
        if not self.impressoras:
            self.bt_imprimir.configure(state='disabled')
        botao(self.rodape, 'Ver prévia', self.previa, 'neutro').pack(side='left', padx=4)
        botao(self.rodape, 'Salvar PDF', self.salvar_pdf, 'neutro').pack(side='left')

    # -- ações

    def _nome(self) -> str:
        return (self.combo.get() or '').strip()

    def _copias(self) -> int:
        try:
            return max(1, min(20, int(self.copias.get())))
        except ValueError:
            return 1

    def imprimir(self):
        nome = self._nome()
        if not nome:
            self.status.configure(text='Escolha uma impressora.', fg=COR['erro'])
            return
        self.status.configure(text=f'Enviando para “{nome}”…', fg=COR['fraco'])
        self.update_idletasks()
        try:
            usado = self.enviar(self.modelo, nome, self._copias())
        except Exception as e:
            self.status.configure(text=f'Falha ao imprimir: {e}', fg=COR['erro'])
            return
        _salvar_preferencia(nome)
        self.fechar()
        aviso('Impressão', f'Documento enviado para “{usado}”.', 'info')

    def salvar_pdf(self):
        caminho = impressao.exportar_pdf(self.html, self.nome_base)
        if not caminho:
            caminho = impressao.salvar(self.html, self.nome_base)
            impressao.abrir(caminho)
            self.status.configure(text='PDF indisponível; abri o documento no navegador '
                                       'para você usar Ctrl+P.', fg=COR['erro'])
            return
        self.fechar()
        impressao.abrir(caminho)
        aviso('PDF', f'PDF salvo em:\n{caminho}', 'info')

    def previa(self):
        caminho = impressao.exportar_pdf(self.html, self.nome_base + '_previa')
        if not caminho:
            caminho = impressao.salvar(self.html, self.nome_base + '_previa')
        impressao.abrir(caminho)


def _preferencia_valida(nome: str, disponiveis: list[str]) -> str:
    if nome and nome in disponiveis:
        return nome
    return ''


# ------------------------------------------------------------ atalhos

def imprimir_os(app, con, os_id: str, orcamento_id=None):
    try:
        if orcamento_id is None:
            o = con.execute('SELECT numero FROM ordens WHERE id=?', (os_id,)).fetchone()
            nome_base = f'os_{o["numero"]}' if o else 'os'
        else:
            nome_base = 'orcamento'
        modelo = impressao.documento_os(con, os_id, orcamento_id)
        html = impressao.html_os(con, os_id, orcamento_id)
    except Exception as e:
        aviso('Impressão', str(e), 'erro')
        return
    DialogoImpressao(app, 'Imprimir OS' if orcamento_id is None else 'Imprimir orçamento',
                     modelo, html, modelo['rotulo'], _enviar_os)


def _enviar_os(modelo, nome, copias):
    return impressao_nativa.imprimir_os(modelo, nome, copias)


def imprimir_etiquetas(app, con, produtos, por_linha=3):
    try:
        modelo = impressao.documento_etiquetas(con, produtos, por_linha)
        html = impressao.html_etiquetas(con, produtos, por_linha)
    except Exception as e:
        aviso('Etiquetas', str(e), 'erro')
        return
    DialogoImpressao(app, f'Imprimir {len(modelo["itens"])} etiqueta(s)', modelo, html,
                     'etiquetas', _enviar_etiquetas)


def _enviar_etiquetas(modelo, nome, copias):
    return impressao_nativa.imprimir_etiquetas(modelo, nome, copias)


class DialogoImpressaoTexto(Dialogo):
    """Impressão de relatórios, listas e cupons (A4) com logo e dados da loja."""

    def __init__(self, app, titulo, linhas, empresa, resumo='', nome_base='relatorio',
                 subtitulo='', fonte='Segoe UI', pt=9.5, centralizar_bloco=False):
        super().__init__(app, titulo, 580, 370)
        self.titulo_doc = titulo
        self.linhas = list(linhas)
        self.empresa = empresa or {}
        self.nome_base = nome_base
        self.subtitulo = subtitulo
        self.fonte_doc = fonte
        self.pt_doc = pt
        self.centralizar_bloco = centralizar_bloco
        self.impressoras = []
        try:
            self.impressoras = impressao_nativa.impressoras()
        except Exception:
            self.impressoras = []
        corpo = self.corpo
        tk.Label(corpo, text=titulo, bg=COR['fundo'], fg=COR['texto'],
                 font=(FONTE, fs(14), 'bold')).pack(anchor='w')
        tk.Label(corpo, text='Sai direto na impressora, com o logotipo e os dados da loja. '
                             'Ou salve em PDF para enviar ou arquivar.',
                 bg=COR['fundo'], fg=COR['fraco'], font=(FONTE, fs(9)), justify='left',
                 wraplength=520).pack(anchor='w', pady=(2, 10))
        caixa = tk.Frame(corpo, bg=COR['card'], highlightthickness=1, highlightbackground=COR['borda'])
        caixa.pack(fill='x', pady=(0, 12))
        tk.Label(caixa, text=resumo or titulo, bg=COR['card'], fg=COR['texto'],
                 font=(FONTE, fs(10), 'bold'), anchor='w', justify='left').pack(fill='x', padx=12, pady=(9, 0))
        tk.Label(caixa, text='Folha A4 · retrato', bg=COR['card'], fg=COR['fraco'],
                 font=(FONTE, fs(8)), anchor='w').pack(fill='x', padx=12, pady=(0, 9))
        grade = tk.Frame(corpo, bg=COR['fundo'])
        grade.pack(fill='x')
        tk.Label(grade, text='Impressora', bg=COR['fundo'], fg=COR['fraco'],
                 font=(FONTE, fs(8))).grid(row=0, column=0, sticky='w', padx=(0, 6))
        self.combo = ttk.Combobox(grade, values=self.impressoras, state='readonly',
                                  font=(FONTE, fs(10)), width=34)
        self.combo.grid(row=1, column=0, sticky='w', pady=(2, 10))
        preferida = _preferencia_valida(_preferencias(), self.impressoras)
        if not preferida:
            try:
                preferida = _preferencia_valida(impressao_nativa.impressora_padrao(), self.impressoras)
            except Exception:
                preferida = ''
        if preferida:
            self.combo.set(preferida)
        elif self.impressoras:
            self.combo.current(0)
        tk.Label(grade, text='Cópias', bg=COR['fundo'], fg=COR['fraco'],
                 font=(FONTE, fs(8))).grid(row=0, column=1, sticky='w', padx=(16, 6))
        self.copias = tk.Spinbox(grade, from_=1, to=20, width=4, font=(FONTE, fs(10)),
                                 relief='solid', bd=1)
        self.copias.grid(row=1, column=1, sticky='w', padx=(16, 0), pady=(2, 10))
        self.status = tk.Label(corpo, text='', bg=COR['fundo'], fg=COR['fraco'],
                               font=(FONTE, fs(9)), wraplength=500, justify='left')
        self.status.pack(fill='x', pady=(6, 0))
        if not self.impressoras:
            self.status.configure(text='Nenhuma impressora instalada. Use “Salvar PDF”.')
        botao(self.rodape, 'Cancelar', self.fechar, 'neutro').pack(side='right', padx=4)
        self.bt_imprimir = botao(self.rodape, 'Imprimir', self.imprimir, 'primaria')
        self.bt_imprimir.pack(side='right')
        if not self.impressoras:
            self.bt_imprimir.configure(state='disabled')
        botao(self.rodape, 'Salvar PDF', self.salvar_pdf, 'neutro').pack(side='left')

    def _copias(self) -> int:
        try:
            return max(1, min(20, int(self.copias.get())))
        except ValueError:
            return 1

    def imprimir(self):
        nome = (self.combo.get() or '').strip()
        if not nome:
            self.status.configure(text='Escolha uma impressora.', fg=COR['erro'])
            return
        self.status.configure(text=f'Enviando para “{nome}”…', fg=COR['fraco'])
        self.update_idletasks()
        try:
            usado = impressao_nativa.imprimir_texto(
                self.titulo_doc, self.linhas, empresa=self.empresa, subtitulo=self.subtitulo,
                impressora=nome, copias=self._copias(), fonte=self.fonte_doc, pt=self.pt_doc,
                centralizar_bloco=self.centralizar_bloco)
        except Exception as e:
            self.status.configure(text=f'Falha ao imprimir: {e}', fg=COR['erro'])
            return
        _salvar_preferencia(nome)
        self.fechar()
        aviso('Impressão', f'Documento enviado para “{usado}”.', 'info')

    def salvar_pdf(self):
        pdf = ''
        try:
            import tempfile
            base = ''.join(c if c.isalnum() or c in '-_' else '_' for c in self.nome_base)[:50] or 'relatorio'
            destino = os.path.join(caminhos.documentos(), base + '_v2.0.1.pdf')
            temp = os.path.join(tempfile.gettempdir(), base + f'_{os.getpid()}.pdf')
            for caminho in (temp, destino):
                if os.path.exists(caminho):
                    try:
                        os.remove(caminho)
                    except OSError:
                        pass
            impressao_nativa.imprimir_texto(
                self.titulo_doc, self.linhas, empresa=self.empresa, subtitulo=self.subtitulo,
                impressora='Microsoft Print to PDF', copias=1, saida=temp, fonte=self.fonte_doc,
                pt=self.pt_doc, centralizar_bloco=self.centralizar_bloco)
            if not os.path.isfile(temp):
                raise RuntimeError('o driver “Microsoft Print to PDF” não está disponível')
            destino = os.path.join(caminhos.documentos(),
                                   base + '_' + __import__('datetime').datetime.now().strftime('%Y-%m-%d_%H-%M-%S') + '.pdf')
            os.replace(temp, destino)
            pdf = destino
        except Exception as e:
            self.status.configure(text=f'Não consegui salvar o PDF: {e}', fg=COR['erro'])
            return
        self.fechar()
        impressao.abrir(pdf)
        aviso('PDF', f'PDF salvo em:\n{pdf}', 'info')


def abrir_impressao_texto(app, titulo, linhas, empresa, resumo='', nome_base='relatorio',
                          subtitulo='', fonte='Segoe UI', pt=9.5, centralizar_bloco=False):
    return DialogoImpressaoTexto(app, titulo, linhas, empresa, resumo=resumo, nome_base=nome_base,
                                subtitulo=subtitulo, fonte=fonte, pt=pt,
                                centralizar_bloco=centralizar_bloco)
