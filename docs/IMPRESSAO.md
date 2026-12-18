# Impressão

## Como funciona

O botão **Imprimir OS**, o de etiquetas em Produtos, o **Imprimir** do cupom no Balcão e os
botões **Imprimir relatório** / **Imprimir** do Financeiro (contas a pagar e receber) abrem uma janela com:

- lista das impressoras instaladas no Windows;
- quantidade de cópias;
- botões **Imprimir**, **Ver prévia** e **Salvar PDF**.

A impressão é feita pelo próprio programa, desenhando a folha A4 no driver da
impressora (GDI do Windows). Não abre navegador e não exige programa externo.
Funciona em impressora comum, laser, jato de tinta e matricial com driver A4.

A última impressora usada fica guardada em `impressao.json`, na pasta de dados.

## O que sai na folha

**OS / orçamento (A4 retrato):** logo e dados da empresa, tipo do documento e
número, data e status, cliente e veículo, queixa, diagnóstico, serviços com horas
e mão de obra, peças com quantidade e subtotal, totais, checklist de entrada,
observações, termo e campos de assinatura. Em documento grande, o cabeçalho da
tabela se repete na página seguinte e o rodapé mostra "Página N".

**Etiquetas (A4):** 3 por linha (ajustável até 5), com nome da loja, nome do
produto, códigos e preço. A quebra de página é automática.

**Cupom, relatórios e contas (A4):** o cupom da venda sai em bloco centralizado com o
cabeçalho da loja, itens, pagamentos, troco e saldo em aberto (quando há pagamento parcial).
O relatório do período e as listas de contas a pagar/receber saem com logotipo, nome, CNPJ,
endereço, contato, cor de destaque e rodapé da loja, em impressora comum ou PDF.

## Prévia e PDF

- **Ver prévia** gera um PDF e abre no visualizador padrão.
- **Salvar PDF** gera o PDF e mostra o caminho do arquivo.

Os arquivos ficam em `%LOCALAPPDATA%\Oficina360\documentos\`. A geração usa o
Microsoft Edge já instalado no Windows, em modo invisível; se o Edge não existir,
o programa abre o HTML para impressão manual.

## Sem impressora

Se o Windows não tiver nenhuma impressora instalada, o botão **Imprimir** fica
desativado e a janela avisa. Nesse caso, use **Salvar PDF** e imprima o arquivo
em outro computador ou depois de instalar a impressora.

## Requisitos

- Driver da impressora instalado no Windows (o mesmo que aparece em
  Configurações → Impressoras).
- Impressora de rede sem driver instalado precisa ser adicionada antes.

## Testes automáticos

Os testes cobrem o documento (dados que alimentam HTML e impressão) e o HTML.
A impressão em si é conferida gerando um PDF pela impressora "Microsoft Print to
PDF" — o mesmo caminho de código que envia para uma impressora real.
