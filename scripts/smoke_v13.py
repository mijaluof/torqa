"""Verificação visual da versão 1.3: banco protegido, impressão e etiquetas."""

import ctypes
import os
import sys
import tempfile
import time
from ctypes import wintypes

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SISTEMA = os.path.join(BASE, 'sistema')
sys.path.insert(0, SISTEMA)

PASTA = tempfile.mkdtemp(prefix='oficina360_v13_')
os.environ['OFICINA360_DADOS'] = PASTA
CAPTURAS = os.path.join(BASE, 'docs', 'capturas')
os.makedirs(CAPTURAS, exist_ok=True)

import db
import demo
import impressao
import nucleo

caminho = os.path.join(PASTA, 'oficina360.db')
con = db.abrir(caminho)
demo.carregar(con)
nucleo.entrar({'id': '1', 'nome': 'Miguel', 'papel': 'dono', 'login': 'dono'})
nucleo.criar_usuario(con, 'Miguel', 'dono', '123456', 'dono')
nucleo.entrar(None)

# documentos para conferir no navegador
os_modulo_os = con.execute('SELECT id FROM ordens ORDER BY numero LIMIT 1').fetchone()
if os_modulo_os:
    texto = impressao.html_os(con, os_modulo_os['id'])
    with open(os.path.join(PASTA, 'os.html'), 'w', encoding='utf-8') as f:
        f.write(texto)
produtos = con.execute('SELECT * FROM produtos ORDER BY nome LIMIT 9').fetchall()
with open(os.path.join(PASTA, 'etiquetas.html'), 'w', encoding='utf-8') as f:
    f.write(impressao.html_etiquetas(con, produtos))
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

_user32 = ctypes.windll.user32
_gdi32 = ctypes.windll.gdi32


class _RECT(ctypes.Structure):
    _fields_ = [('left', wintypes.LONG), ('top', wintypes.LONG),
                ('right', wintypes.LONG), ('bottom', wintypes.LONG)]


class _BITHDR(ctypes.Structure):
    _fields_ = [('biSize', wintypes.DWORD), ('biWidth', wintypes.LONG),
                ('biHeight', wintypes.LONG), ('biPlanes', wintypes.WORD),
                ('biBitCount', wintypes.WORD), ('biCompression', wintypes.DWORD),
                ('biSizeImage', wintypes.DWORD), ('biXPelsPerMeter', wintypes.LONG),
                ('biYPelsPerMeter', wintypes.LONG), ('biClrUsed', wintypes.DWORD),
                ('biClrImportant', wintypes.DWORD)]


class _BMI(ctypes.Structure):
    _fields_ = [('bmiHeader', _BITHDR), ('bmiColors', wintypes.DWORD * 3)]


def capturar(janela, nome):
    janela.update()
    hwnd = janela.winfo_id()
    r = _RECT()
    _user32.GetClientRect(hwnd, ctypes.byref(r))
    w, h = r.right - r.left, r.bottom - r.top
    hdc = _user32.GetWindowDC(hwnd)
    mdc = _gdi32.CreateCompatibleDC(hdc)
    bmp = _gdi32.CreateCompatibleBitmap(hdc, w, h)
    _gdi32.SelectObject(mdc, bmp)
    _user32.PrintWindow(hwnd, mdc, 2)
    bmi = _BMI()
    bmi.bmiHeader.biSize = ctypes.sizeof(_BITHDR)
    bmi.bmiHeader.biWidth = w
    bmi.bmiHeader.biHeight = -h
    bmi.bmiHeader.biPlanes = 1
    bmi.bmiHeader.biBitCount = 32
    bmi.bmiHeader.biCompression = 0
    buf = ctypes.create_string_buffer(w * h * 4)
    _gdi32.GetDIBits(mdc, bmp, 0, h, buf, ctypes.byref(bmi), 0)
    Image.frombuffer('RGBA', (w, h), buf, 'raw', 'BGRA', 0, 1).convert('RGB').save(
        os.path.join(CAPTURAS, nome))
    _gdi32.DeleteObject(bmp)
    _gdi32.DeleteDC(mdc)
    _user32.ReleaseDC(hwnd, hdc)


def pausa(n=8):
    for _ in range(n):
        aplicativo.update()
        time.sleep(0.05)


falhas = []
for rota in ('visao', 'os', 'produtos', 'config'):
    aplicativo.navegar(rota)
    pausa()
    capturar(aplicativo, f'v13-{rota}.png')
    tela = aplicativo.tela_atual
    for wdg in tela.winfo_children():
        try:
            if wdg.cget('text').startswith('Não foi possível'):
                falhas.append(rota)
        except Exception:
            pass
    print('captura', rota, 'ok')

aplicativo.navegar('config')
pausa()
aplicativo.tela_atual.abas.select(2)
pausa()
capturar(aplicativo, 'v13-config-backup.png')
print('protecao:', aplicativo.tela_atual.lbl_protecao.cget('text').replace('\n', ' | '))

aplicativo.navegar('os')
pausa()
from ui_os import DetalheOS

oid = aplicativo.con.execute('SELECT id FROM ordens ORDER BY numero LIMIT 1').fetchone()['id']
d = DetalheOS(aplicativo, oid)
d.attributes('-topmost', True)
d.lift()
pausa()
capturar(d, 'v13-os-detalhe.png')
d.destroy()

aplicativo.destroy()
print('falhas:', falhas)
print('pasta:', PASTA)
