"""Entrada de teste: impressão nativa com logo dentro de um .exe congelado."""

import os
import tempfile


def main():
    pasta = os.path.join(tempfile.gettempdir(), 'of360_frozen')
    os.makedirs(pasta, exist_ok=True)
    os.environ['OFICINA360_DADOS'] = pasta

    from PIL import Image, ImageDraw, ImageFont

    import db
    import demo
    import impressao
    import impressao_nativa
    import nucleo

    logo = os.path.join(pasta, 'logo.png')
    img = Image.new('RGBA', (600, 200), (255, 255, 255, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, 599, 199), radius=30, fill=(15, 27, 45, 255))
    img.save(logo)

    con = db.abrir(os.path.join(pasta, 'teste.db'))
    if con.execute('SELECT COUNT(*) FROM ordens').fetchone()[0] == 0:
        demo.carregar(con)
    nucleo.entrar({'id': '1', 'nome': 'Teste', 'papel': 'dono', 'login': 'teste'})
    con.execute('UPDATE empresa SET logo_path=? WHERE id=1', (logo,))
    con.commit()
    osid = con.execute('SELECT id FROM ordens ORDER BY numero LIMIT 1').fetchone()['id']
    modelo = impressao.documento_os(con, osid)

    saida = os.path.join(pasta, 'saida.pdf')
    if os.path.exists(saida):
        os.remove(saida)
    impressao_nativa.imprimir_os(modelo, 'Microsoft Print to PDF', 1, saida)
    print('pdf:', os.path.getsize(saida))
    print('criptografia:', db.criptografia_disponivel())


if __name__ == '__main__':
    main()
