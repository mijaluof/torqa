import os
import sys
import tempfile

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE, 'sistema'))

dados = os.path.join(tempfile.gettempdir(), 'of360_logo')
os.makedirs(dados, exist_ok=True)
os.environ['OFICINA360_DADOS'] = dados

from PIL import Image, ImageDraw, ImageFont

logo = os.path.join(dados, 'logo.png')
img = Image.new('RGBA', (600, 200), (255, 255, 255, 0))
d = ImageDraw.Draw(img)
d.rounded_rectangle((0, 0, 599, 199), radius=30, fill=(15, 27, 45, 255))
d.text((40, 45), 'MECÂNICA STOP', font=ImageFont.truetype('segoeuib.ttf', 62),
       fill=(255, 255, 255, 255))
img.save(logo)

import cadastros
import db
import demo
import impressao
import impressao_nativa
import nucleo
import os_modulo

con = db.abrir(os.path.join(dados, 'teste.db'))
if con.execute('SELECT COUNT(*) FROM ordens').fetchone()[0] == 0:
    demo.carregar(con)
nucleo.entrar({'id': '1', 'nome': 'Teste', 'papel': 'dono', 'login': 'teste'})
con.execute("UPDATE empresa SET nome='Mecânica Stop', cnpj='12345678000199', "
            "endereco='Av. Brasil, 1000 - São Paulo/SP', telefone='11 3333-4444', "
            "email='contato@stop.com.br', logo_path=? WHERE id=1", (logo,))
con.commit()
osid = con.execute('SELECT id FROM ordens ORDER BY numero LIMIT 1').fetchone()['id']
modelo = impressao.documento_os(con, osid)
saida = os.path.join(dados, 'com_logo.pdf')
if os.path.exists(saida):
    os.remove(saida)
impressao_nativa.imprimir_os(modelo, 'Microsoft Print to PDF', 1, saida)
print('pdf', os.path.getsize(saida))
