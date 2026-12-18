"""Verificação visual da versão 1.4: janela de impressão nativa."""

import ctypes
import os
import sys
import tempfile
import time
from ctypes import wintypes

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SISTEMA = os.path.join(BASE, 'sistema')
sys.path.insert(0, SISTEMA)

PASTA = tempfile.mkdtemp(prefix='oficina360_v14_')
os.environ['OFICINA360_DADOS'] = PASTA
CAPTURAS = os.path.join(BASE, 'docs', 'capturas')
os.makedirs(CAPTURAS, exist_ok=True)

import db
import demo
import impressao_nativa
import nucleo

con = db.abrir(os.path.join(PASTA, 'oficina360.db'))
demo.carregar(con)
nucleo.entrar({'id': '1', 'nome': 'Miguel', 'papel': 'dono', 'login': 'dono'})
con.close()

import app as appmod

appmod.App._autenticar = lambda self: nucleo.entrar(
    {'id': '1', 'nome': 'Miguel', 'papel': 'dono', 'login': 'dono'})
aplicativo = appmod.App()
aplicativo.attributes('-topmost', True)
aplicativo.lift()
aplicativo.focus_force()
aplicativo.update()

from PIL import Image


class _RECT(ctypes.Structure):
    _fields_ = [('left', wintypes.LONG), ('top', wintypes.LONG),
                ('right', wintypes.LONG), ('bottom', wintypes.LONG)]


def capturar(janela, nome):
    janela.update()
    janela.lift()
    hwnd = janela.winfo_id()
    r = _RECT()
    ctypes.windll.user32.GetClientRect(hwnd, ctypes.byref(r))
    w, h = r.right - r.left, r.bottom - r.top
    hdc = ctypes.windll.user32.GetWindowDC(hwnd)
    mdc = ctypes.windll.gdi32.CreateCompatibleDC(hdc)
    bmp = ctypes.windll.gdi32.CreateCompatibleBitmap(hdc, w, h)
    ctypes.windll.gdi32.SelectObject(mdc, bmp)
    ctypes.windll.user32.PrintWindow(hwnd, mdc, 2)

    class _BITHDR(ctypes.Structure):
        _fields_ = [('biSize', wintypes.DWORD), ('biWidth', wintypes.LONG),
                    ('biHeight', wintypes.LONG), ('biPlanes', wintypes.WORD),
                    ('biBitCount', wintypes.WORD), ('biCompression', wintypes.DWORD),
                    ('biSizeImage', wintypes.DWORD), ('biXPelsPerMeter', wintypes.LONG),
                    ('biYPelsPerMeter', wintypes.LONG), ('biClrUsed', wintypes.DWORD),
                    ('biClrImportant', wintypes.DWORD)]

    class _BMI(ctypes.Structure):
        _fields_ = [('bmiHeader', _BITHDR), ('bmiColors', wintypes.DWORD * 3)]

    bmi = _BMI()
    bmi.bmiHeader.biSize = ctypes.sizeof(_BITHDR)
    bmi.bmiHeader.biWidth = w
    bmi.bmiHeader.biHeight = -h
    bmi.bmiHeader.biPlanes = 1
    bmi.bmiHeader.biBitCount = 32
    bmi.bmiHeader.biCompression = 0
    buf = ctypes.create_string_buffer(w * h * 4)
    ctypes.windll.gdi32.GetDIBits(mdc, bmp, 0, h, buf, ctypes.byref(bmi), 0)
    Image.frombuffer('RGBA', (w, h), buf, 'raw', 'BGRA', 0, 1).convert('RGB').save(
        os.path.join(CAPTURAS, nome))
    ctypes.windll.gdi32.DeleteObject(bmp)
    ctypes.windll.gdi32.DeleteDC(mdc)
    ctypes.windll.user32.ReleaseDC(hwnd, hdc)


def pausa(n=10):
    for _ in range(n):
        aplicativo.update_if_exists() if False else aplicativo.update()
        time.sleep(0.05)


aplicativo.navegar('os')
pausa()
from ui_os import DetalheOS

oid = aplicativo.con.execute('SELECT id FROM ordens ORDER BY numero LIMIT 1').fetchone()['id']
d = DetalheOS(aplicativo, oid)
d.attributes('-topmost', True)
d.lift()
pausa()

from ui_impressao import DialogoImpressao
from ui_impressao import _enviar_os
import impressao

modelo = impressao.documento_os(aplicativo.con, oid)
html = impressao.html_os(aplicativo.con, oid)
dlg = DialogoImpressao(d, 'Imprimir OS', modelo, html, 'os_teste', _enviar_os)
dlg.attributes('-topmost', True)
dlg.lift()
pausa()
print('impressoras:', impressao_nativa.impressoras())
print('escolhida:', dlg.combo.get())
capturar(dlg, 'v14-impressao.png')
dlg.destroy()
d.destroy()
aplicativo.destroy()
print('pasta:', PASTA)
