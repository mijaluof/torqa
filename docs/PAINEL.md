# Painel financeiro

Aba **Painel** (`sistema/painel.py` + `sistema/ui_painel.py`), disponível para
dono, gerente e financeiro. Filtros: Hoje, 7 dias, 30 dias e mês atual.

## De onde vem cada número

| Indicador | Fonte |
|---|---|
| Receita bruta | `SUM(vendas.total_centavos)` das vendas `status='fechada'` no período |
| CMV | `SUM(venda_itens.qtd * custo_unit_centavos)` — custo congelado no item vendido |
| Lucro bruto | receita − CMV |
| Margem | lucro ÷ receita |
| Nº de vendas / ticket / peças | contagem de vendas, receita ÷ vendas e soma das quantidades |
| Canais | agrupamento por `vendas.canal` (`balcao` ou `ml`) |
| Formas | `pagamentos` das vendas fechadas (valores recebidos, como no cupom) |
| Top 10 | `venda_itens` agrupado por produto, por receita ou quantidade |
| Estoque a custo/venda | saldo do livro de movimentações × custo/preço atual do produto |
| Abaixo do mínimo | saldo ≤ `estoque_min` (somente produtos com mínimo definido) |
| Contas vencidas | `compras.resumo_contas` (parcelas abertas com vencimento anterior a hoje) |
| Caixa | `vendas.resumo_caixa` do caixa aberto + dinheiro recebido hoje |
| Série de 30 dias | receita de vendas por dia, independente do filtro |
| OS no período | `relatorios.faturamento` (OS abertas no período; não entram na margem) |

## As duas aproximações, declaradas na tela

1. **Estoque médio**: média entre o valor a custo no início e no fim do período.
   O saldo de cada peça em cada data vem do livro de movimentações; o valor usa o
   último custo de entrada conhecido até aquela data (ou o custo atual do
   cadastro, se não houver entrada).
2. **Giro do estoque** = CMV ÷ estoque médio. Sem estoque no período, aparece
   `—` em vez de dividir por zero.

Nenhum valor é digitado ou estimado por fora do banco. Serviços de OS aparecem
separados para não misturar mão de obra com a margem de peças.

## CSV

O botão **Exportar CSV** grava um arquivo com separador `;` e BOM UTF-8 (abre
direto no Excel), com as seções: resumo, OS, canais, formas, dois tops, estoque e
giro, contas vencidas, caixa e série diária. Valores em reais com vírgula decimal.

## Testes

`testes/test_painel.py` monta vendas de balcão, Mercado Livre, dinheiro/pix,
venda antiga fora do período, contas vencidas e caixa; confere todos os
indicadores, o giro, o CSV e a permissão. Outro teste usa `demo.carregar` para
garantir que o painel abre com o banco de demonstração.
