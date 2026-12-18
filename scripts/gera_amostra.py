import os
import sys
import tempfile

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE, 'sistema'))

dados = os.path.join(tempfile.gettempdir(), 'of360_print')
os.makedirs(dados, exist_ok=True)
os.environ['OFICINA360_DADOS'] = dados

import cadastros
import db
import demo
import nucleo
import os_modulo
import impressao

caminho_db = os.path.join(dados, 'teste.db')
if os.path.exists(caminho_db):
    os.remove(caminho_db)
con = db.abrir(caminho_db)
nucleo.entrar({'id': 't', 'nome': 'Teste', 'papel': 'dono', 'login': 'teste'})

cid = cadastros.salvar_cliente(con, {
    'nome': 'João Pereira da Silva', 'telefone': '11 98888-7777',
    'documento': '529.982.247-25',
    'endereco': 'Rua das Palmeiras, 123 - Jardim Paulista, São Paulo/SP',
})
vid = cadastros.salvar_veiculo(con, {
    'cliente_id': cid, 'placa': 'ABC1D23', 'marca': 'Volkswagen',
    'modelo': 'Gol 1.0', 'ano_fab': 2019, 'ano_mod': 2020, 'motor': '1.0',
    'cor': 'Prata', 'chassi': '9BWAG45U0LT000000',
})
osid = os_modulo.criar_os(con, cid, vid,
                          queixa='Ruído ao frear em baixa velocidade.',
                          km=84500)
os_modulo.adicionar_servico(con, osid, 'Troca do jogo de pastilhas dianteiras', 1.0, '120,00', 'Carlos')
os_modulo.adicionar_servico(con, osid, 'Retífica dos discos dianteiros', 0.5, '90,00', 'Carlos')
pid = cadastros.salvar_produto(con, {
    'nome': 'Pastilha de freio dianteira Bosch', 'marca': 'Bosch', 'sku': 'PST-001',
    'ean': '7891234567890', 'custo': '85,00', 'preco': '139,90', 'estoque_min': 2,
})
os_modulo.adicionar_peca(con, osid, pid, 1)
print('os', osid)

html = impressao.html_os(con, osid)
saida = os.path.join(dados, 'os.html')
with open(saida, 'w', encoding='utf-8') as f:
    f.write(html)
print(saida)

etq = os.path.join(dados, 'etiquetas.html')
with open(etq, 'w', encoding='utf-8') as f:
    f.write(impressao.html_etiquetas(con, con.execute('SELECT * FROM produtos').fetchall()))
print(etq)
