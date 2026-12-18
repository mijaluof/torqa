import os
import sys
import tempfile

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE, 'sistema'))
dados = os.path.join(tempfile.gettempdir(), 'of360_print')
os.environ['OFICINA360_DADOS'] = dados

import db
import impressao

con = db.abrir(os.path.join(dados, 'teste.db'))
osid = con.execute('SELECT id FROM ordens LIMIT 1').fetchone()[0]
html = impressao.html_os(con, osid)
caminho = impressao.exportar_pdf(html, 'os_export')
print('pdf:', caminho, os.path.getsize(caminho) if caminho else 0)
