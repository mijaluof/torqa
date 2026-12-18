"""Instalador do Torqa: copia o programa, cria atalhos e abre (sem administrador).

A pasta de dados do cliente continua `%LOCALAPPDATA%\\Oficina360` de propósito:
manter o caminho evita perder o banco, os backups e a chave ligada ao computador
nas atualizações. O nome e a versão do produto vêm de `produto.py`.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tkinter as tk
from tkinter import messagebox

try:
    import produto
except Exception:  # execução direta em desenvolvimento
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'sistema'))
    import produto

PRODUTO = produto.PRODUTO_NOME
VERSAO = produto.PRODUTO_VERSAO
NOME_EXE = f'{PRODUTO}.exe'
PASTA_DADOS = 'Oficina360'  # legado mantido para não perder dados nas atualizações
ORIGEM = os.path.join(getattr(sys, '_MEIPASS', os.path.dirname(os.path.abspath(__file__))), NOME_EXE)
DESTINO = os.path.join(os.environ.get('LOCALAPPDATA', os.path.expanduser('~')), PASTA_DADOS)

COR_FUNDO = '#F3F4F6'
COR_TEXTO = '#111827'
COR_FRACO = '#6B7280'
COR_LARANJA = '#FF6A00'
COR_BOTAO = '#C2410C'
FONTE = 'Segoe UI'


def _dpi_consciente():
    try:
        import ctypes
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass


def criar_atalho(caminho_lnk, alvo):
    pasta, nome = os.path.split(caminho_lnk)
    os.makedirs(pasta, exist_ok=True)
    script = (
        '$ws = New-Object -ComObject WScript.Shell; '
        f'$s = $ws.CreateShortcut("{caminho_lnk}"); '
        f'$s.TargetPath = "{alvo}"; '
        f'$s.WorkingDirectory = "{os.path.dirname(alvo)}"; '
        '$s.Save()'
    )
    subprocess.run(['powershell', '-NoProfile', '-Command', script],
                   capture_output=True, creationflags=0x08000000)


def instalar():
    if not os.path.exists(ORIGEM):
        messagebox.showerror('Instalação', f'O arquivo {NOME_EXE} não foi encontrado ao lado do instalador.')
        return None
    os.makedirs(DESTINO, exist_ok=True)
    alvo = os.path.join(DESTINO, NOME_EXE)
    shutil.copy2(ORIGEM, alvo)
    menu = os.path.join(os.environ.get('APPDATA', ''), 'Microsoft', 'Windows',
                        'Start Menu', 'Programs')
    criar_atalho(os.path.join(menu, f'{PRODUTO}.lnk'), alvo)
    desktop = os.path.join(os.path.expanduser('~'), 'Desktop')
    if os.path.isdir(desktop):
        criar_atalho(os.path.join(desktop, f'{PRODUTO}.lnk'), alvo)
    return alvo


class Janela(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f'Instalar {PRODUTO} {VERSAO}')
        self.geometry('580x360')
        self.resizable(False, False)
        self.configure(bg=COR_FUNDO)
        faixa = tk.Frame(self, bg='#000000', height=112)
        faixa.pack(fill='x')
        faixa.pack_propagate(False)
        logo = self._logo()
        if logo is not None:
            tk.Label(faixa, image=logo, bg='#000000', bd=0).pack(anchor='w', padx=22, pady=12)
        else:
            tk.Label(faixa, text=PRODUTO, bg='#000000', fg=COR_LARANJA,
                     font=(FONTE, 24, 'bold')).pack(anchor='w', padx=20, pady=16)
        tk.Label(self, text=f'{PRODUTO} {VERSAO}', bg=COR_FUNDO, fg=COR_TEXTO,
                 font=(FONTE, 16, 'bold')).pack(anchor='w', padx=24, pady=(16, 0))
        tk.Label(self, text='Gestão para oficinas e autopeças: OS, balcão, estoque e financeiro.\n'
                            'Instala sem pedir senha de administrador.',
                 bg=COR_FUNDO, fg=COR_FRACO, font=(FONTE, 10),
                 justify='left').pack(anchor='w', padx=24, pady=(4, 10))
        tk.Label(self, text=f'Pasta de instalação:\n{DESTINO}', bg=COR_FUNDO, fg=COR_TEXTO,
                 font=(FONTE, 9), justify='left').pack(anchor='w', padx=24)
        self.status = tk.Label(self, text='Seus dados e backups existentes são mantidos.', bg=COR_FUNDO,
                               fg=COR_FRACO, font=(FONTE, 9))
        self.status.pack(anchor='w', padx=24, pady=8)
        b = tk.Button(self, text='Instalar e abrir', command=self.instalar,
                      bg=COR_BOTAO, fg='white', activebackground=COR_LARANJA,
                      font=(FONTE, 10, 'bold'), relief='flat', padx=18, pady=8,
                      cursor='hand2', bd=0)
        b.pack(anchor='w', padx=24, pady=4)
        self.alvo = None
        self.after(300, self.instalar)

    def _logo(self):
        base = getattr(sys, '_MEIPASS', os.path.dirname(os.path.abspath(__file__)))
        for p in (os.path.join(base, 'marca', 'torqa_marca_220.png'),
                  os.path.join(os.path.dirname(base), 'marca', 'torqa_marca_220.png')):
            try:
                if os.path.exists(p):
                    img = tk.PhotoImage(master=self, file=p)
                    self._logo_ref = img
                    return img
            except Exception:
                continue
        return None

    def instalar(self):
        try:
            self.alvo = instalar()
        except Exception as e:
            messagebox.showerror('Erro', str(e))
            return
        if not self.alvo:
            return
        self.status.configure(text=f'{PRODUTO} instalado. Abrindo o programa...', fg=COR_TEXTO)
        self.update()
        subprocess.Popen([self.alvo], close_fds=True)
        self.after(900, self.destroy)


if __name__ == '__main__':
    _dpi_consciente()
    Janela().mainloop()
