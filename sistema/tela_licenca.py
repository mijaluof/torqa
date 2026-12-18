"""Tela de ativação de licença do Torqa (bloqueio total quando vencida)."""

from __future__ import annotations

import tkinter as tk
from datetime import date

import licenciamento
import produto
from licenca_core import LicencaInvalida
from ui_base import COR, FONTE, botao, carregar_imagem, fs


class TelaLicenca(tk.Toplevel):
    def __init__(self, app, bloqueado=False, ao_ativar=None, info=None):
        super().__init__(app)
        self.app = app
        self.bloqueado = bloqueado
        self.ao_ativar = ao_ativar
        self.info = info or licenciamento.status()
        self.title(f'{produto.PRODUTO_NOME} — Licença')
        self.configure(bg=COR['card'])
        self.geometry('860x560')
        self.minsize(760, 520)
        if app.winfo_viewable():
            self.transient(app)
        self.protocol('WM_DELETE_WINDOW', self._fechar)
        self.grab_set()

        esq = tk.Frame(self, bg='#000000', width=290)
        esq.pack(side='left', fill='y')
        esq.pack_propagate(False)
        logo = carregar_imagem(self, produto.arquivo_marca('torqa_marca_220.png'))
        if logo is not None:
            lbl = tk.Label(esq, image=logo, bg='#000000', bd=0)
            lbl.image = logo
            lbl.pack(anchor='w', padx=20, pady=(34, 10))
        tk.Label(esq, text=produto.PRODUTO_SLOGAN, bg='#000000', fg='#D1D5DB',
                 font=(FONTE, fs(9)), wraplength=250, justify='left').pack(anchor='w', padx=18)
        tk.Label(esq, text='Licença por computador.\nFunciona sem internet.', bg='#000000',
                 fg='#9CA3AF', font=(FONTE, fs(9)), justify='left').pack(anchor='w', padx=18, pady=(18, 0))
        tk.Label(esq, text=f'Versão {produto.PRODUTO_VERSAO}', bg='#000000', fg='#6B7280',
                 font=(FONTE, fs(8))).pack(anchor='w', padx=18, side='bottom', pady=16)

        dirr = tk.Frame(self, bg=COR['card'])
        dirr.pack(side='left', fill='both', expand=True, padx=26, pady=22)
        tk.Label(dirr, text='Ativar licença' if bloqueado else 'Licença do ' + produto.PRODUTO_NOME,
                 bg=COR['card'], fg=COR['texto'], font=(FONTE, fs(18), 'bold')).pack(anchor='w')
        sit = licenciamento.texto_situacao(self.info)
        tk.Label(dirr, text=sit, bg=COR['card'], fg=COR['alerta'] if bloqueado else COR['texto'],
                 font=(FONTE, fs(10)), wraplength=490, justify='left').pack(anchor='w', pady=(4, 10))
        if bloqueado:
            tk.Label(dirr, text='Para continuar, cole abaixo o código enviado pelo vendedor '
                               'ou importe o arquivo .lic.',
                     bg=COR['card'], fg=COR['fraco'], font=(FONTE, fs(9)),
                     wraplength=490, justify='left').pack(anchor='w', pady=(0, 8))
        tk.Label(dirr, text='Código da licença (TRQ1...) ou conteúdo do arquivo .lic',
                 bg=COR['card'], fg=COR['fraco'], font=(FONTE, fs(8))).pack(anchor='w', pady=(6, 2))
        self.txt = tk.Text(dirr, height=4, font=('Consolas', fs(9)), bg=COR['zebra'], fg=COR['texto'],
                           relief='solid', bd=1, wrap='char', highlightthickness=1,
                           highlightbackground=COR['borda'], highlightcolor=COR['laranja'])
        self.txt.pack(fill='x')
        self.lbl_msg = tk.Label(dirr, text='', bg=COR['card'], fg=COR['erro'], font=(FONTE, fs(9)),
                                wraplength=490, justify='left')
        self.lbl_msg.pack(anchor='w', pady=(8, 4))
        linha = tk.Frame(dirr, bg=COR['card'])
        linha.pack(fill='x', pady=(6, 0))
        botao(linha, 'Ativar licença', self._ativar, 'primaria').pack(side='left')
        botao(linha, 'Colar da área de transferência', self._colar, 'neutro').pack(side='left', padx=6)
        if not bloqueado:
            botao(linha, 'Fechar', self._fechar, 'fantasma').pack(side='right')

        caixa = tk.Frame(dirr, bg=COR['primaria_suave'], highlightbackground=COR['borda'],
                         highlightthickness=1)
        caixa.pack(fill='x', pady=(16, 0))
        tk.Label(caixa, text='ID deste computador (informe ao vendedor para emitir a licença)',
                 bg=COR['primaria_suave'], fg=COR['texto'], font=(FONTE, fs(8))).pack(anchor='w', padx=10, pady=(8, 0))
        self.lbl_maquina = tk.Label(caixa, text=self.info.get('maquina', ''), bg=COR['primaria_suave'],
                                    fg=COR['texto'], font=('Consolas', fs(11), 'bold'))
        self.lbl_maquina.pack(anchor='w', padx=10, pady=(0, 4))
        botao(caixa, 'Copiar ID do computador', self._copiar_id, 'neutro').pack(anchor='w', padx=10, pady=(0, 10))
        self.deiconify()
        self.lift()
        self.attributes('-topmost', True)
        self.after(400, lambda: self._soltar_topo())
        self.txt.focus_set()

    def _soltar_topo(self):
        try:
            self.attributes('-topmost', False)
        except tk.TclError:
            pass

    def _copiar_id(self):
        try:
            self.clipboard_clear()
            self.clipboard_append(self.info.get('maquina', ''))
            self.lbl_msg.configure(text='ID copiado. Envie ao vendedor junto com o nome da loja.',
                                   fg=COR['sucesso'])
        except tk.TclError:
            pass

    def _colar(self):
        try:
            self.txt.delete('1.0', 'end')
            self.txt.insert('1.0', self.clipboard_get())
        except tk.TclError:
            self.lbl_msg.configure(text='A área de transferência está vazia.', fg=COR['erro'])

    def _ativar(self):
        token = self.txt.get('1.0', 'end').strip()
        try:
            payload = licenciamento.ativar(token)
        except LicencaInvalida as exc:
            self.lbl_msg.configure(text=str(exc), fg=COR['erro'])
            return
        vence = date.fromisoformat(payload['vence']).strftime('%d/%m/%Y')
        self.lbl_msg.configure(text=f'Licença ativada para {payload["cliente"]} até {vence}.',
                               fg=COR['sucesso'])
        self.bloqueado = False
        if self.ao_ativar:
            self.after(500, self._concluir)

    def _concluir(self):
        cb = self.ao_ativar
        self.ao_ativar = None
        try:
            self.grab_release()
            self.destroy()
        except tk.TclError:
            pass
        if cb:
            cb()

    def _fechar(self):
        if self.ao_ativar is None and self.bloqueado:
            self._sair()
            return
        try:
            self.grab_release()
        except tk.TclError:
            pass
        self.destroy()

    def _sair(self):
        try:
            self.grab_release()
        except tk.TclError:
            pass
        self.destroy()
        try:
            self.app.destroy()
        except Exception:
            pass
