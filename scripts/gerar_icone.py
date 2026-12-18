"""Gera o ícone do Oficina 360 (não depende de internet)."""

import os

from PIL import Image, ImageDraw, ImageFont

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DESTINO = os.path.join(BASE, 'instalador', 'oficina360.ico')

AZUL = (37, 99, 235)
AZUL_ESCURO = (29, 78, 216)
NAVY = (15, 27, 45)
BRANCO = (255, 255, 255)


def fonte(tamanho):
    for nome in ('segoeuib.ttf', 'arialbd.ttf', 'calibrib.ttf'):
        try:
            return ImageFont.truetype(nome, tamanho)
        except OSError:
            continue
    return ImageFont.load_default()


def desenhar(tamanho=512):
    img = Image.new('RGBA', (tamanho, tamanho), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    raio = int(tamanho * 0.22)
    d.rounded_rectangle((0, 0, tamanho - 1, tamanho - 1), radius=raio, fill=NAVY)
    # faixa azul na base, como um elevador de oficina
    d.rounded_rectangle((int(tamanho * 0.16), int(tamanho * 0.74),
                         int(tamanho * 0.84), int(tamanho * 0.86)),
                        radius=int(tamanho * 0.05), fill=AZUL)
    f = fonte(int(tamanho * 0.44))
    texto = 'O'
    caixa = d.textbbox((0, 0), texto, font=f)
    x = (tamanho - (caixa[2] - caixa[0])) / 2 - caixa[0]
    y = (tamanho - (caixa[3] - caixa[1])) / 2 - caixa[1] - int(tamanho * 0.06)
    d.text((x, y), texto, font=f, fill=BRANCO)
    # ponto de destaque
    r = int(tamanho * 0.045)
    cx, cy = int(tamanho * 0.72), int(tamanho * 0.26)
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=AZUL)
    return img


def main():
    os.makedirs(os.path.dirname(DESTINO), exist_ok=True)
    grande = desenhar(512)
    grande.save(DESTINO, sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64),
                                (128, 128), (256, 256)])
    print(DESTINO, os.path.getsize(DESTINO))


if __name__ == '__main__':
    main()
