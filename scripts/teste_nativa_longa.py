import os
import sys
import tempfile

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE, 'sistema'))

dados = os.path.join(tempfile.gettempdir(), 'of360_print')
os.environ['OFICINA360_DADOS'] = dados

import cadastros
import impressao
import impressao_nativa
import os_modulo

import db

con = db.abrir(os.path.join(dados, 'teste.db'))
cid = con.execute('SELECT id FROM clientes LIMIT 1').fetchone()[0]
vid = con.execute('SELECT id FROM veiculos LIMIT 1').fetchone()[0]

osid = os_modulo.criar_os(con, cid, vid,
                          queixa='Barulho na suspensão dianteira ao passar em lombada, '
                                 'principalmente com o carro carregado e em baixa velocidade. ' * 3,
                          km=84500)
for i in range(1, 31):
    os_modulo.adicionar_servico(con, osid, f'Serviço de teste {i} — verificação completa do '
                                          f'sistema {i}', 0.5 + i / 10, f'{120 + i},00')
    os_modulo.adicionar_servico(con, osid, f'Outro serviço longo de número {i} para conferir '
                                          f'quebra de linha na descrição da tabela', 1, '90,00')
modelo = impressao.documento_os(con, osid)
saida = os.path.join(dados, 'os_longa.pdf')
if os.path.exists(saida):
    os.remove(saida)
impressao_nativa.imprimir_os(modelo, 'Microsoft Print to PDF', 1, saida)
print('pdf longo', os.path.getsize(saida))

for i in range(1, 81):
    cadastros.salvar_produto(con, {
        'nome': f'Pastilha de freio modelo {i} linha pesada reforçada',
        'marca': 'Bosch', 'sku': f'PST-{i:03d}', 'ean': f'789123456{i:04d}',
        'custo': '10,00', 'preco': f'{50 + i},90', 'estoque_min': 1,
    })
produtos = con.execute('SELECT * FROM produtos').fetchall()
etq = impressao.documento_etiquetas(con, produtos)
saida2 = os.path.join(dados, 'etiquetas_longa.pdf')
if os.path.exists(saida2):
    os.remove(saida2)
impressao_nativa.imprimir_etiquetas(etq, 'Microsoft Print to PDF', 1, saida2)
print('pdf etiquetas longas', os.path.getsize(saida2))
