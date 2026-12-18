import os
import sys
import tempfile

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE, 'sistema'))

dados = os.path.join(tempfile.gettempdir(), 'of360_print')
os.environ['OFICINA360_DADOS'] = dados

import impressao
import impressao_nativa
import db

con = db.abrir(os.path.join(dados, 'teste.db'))
osid = con.execute('SELECT id FROM ordens LIMIT 1').fetchone()[0]
modelo = impressao.documento_os(con, osid)

saida = os.path.join(dados, 'os_nativa.pdf')
if os.path.exists(saida):
    os.remove(saida)
impressao_nativa.imprimir_os(modelo, 'Microsoft Print to PDF', 1, saida)
print('pdf', os.path.getsize(saida))

produtos = con.execute('SELECT * FROM produtos').fetchall()
etq = impressao.documento_etiquetas(con, produtos)
saida2 = os.path.join(dados, 'etiquetas_nativa.pdf')
if os.path.exists(saida2):
    os.remove(saida2)
impressao_nativa.imprimir_etiquetas(etq, 'Microsoft Print to PDF', 1, saida2)
print('pdf etiquetas', os.path.getsize(saida2))
