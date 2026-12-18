# Torqa

**Torqa** é o produto (nome de trabalho; conferir marca e domínio antes de vender): um
sistema local para Windows de gestão para **oficinas mecânicas e autopeças**, que funciona
sem internet. Cada cliente configura a própria marca (nome da loja, logotipo, cor de
destaque, rodapé e tipo de negócio). A FMG Peças é a primeira cliente, não a marca do
produto. O Oficina 360 foi o nome anterior; os dados continuam em
`%LOCALAPPDATA%\Oficina360` de propósito para não perder banco, backups nem a chave do
computador.

Versão entregue: **2.0.1** (base 2.0.0 + correções de interface e pedidos do dono: CRUD completo, financeiro com impressão e recebimento parcial, balcão com pagamento parcial, planilhas para migrar do sistema antigo, aviso de pedidos do Mercado Livre e remoção da Oficina AI).

## O que está funcionando

| Área | Recurso |
|---|---|
| Acesso | Login com logo/nome da loja, PBKDF2, 6 perfis, bloqueio após 5 erros; assistente de primeiro uso em 5 telas, maior, centralizado e com rótulos que não cortam |
| Empresa e marca | Nome, logotipo PNG, cor de destaque, rodapé, contato, tipo de negócio (oficina, autopeças ou os dois); logo Torqa limpo sem caixa branca |
| Navegação | Menu com ícones padronizados e grupos recolhíveis, Visão geral com cartões clicáveis e quatro quadros úteis, busca global (F2), "+ Novo", atalhos; A−/A+ e Tela cheia em Configurações → Aparência (F11) |
| Clientes e veículos | CRUD completo com Novo/Editar/Excluir seguros, PF/PJ, CPF/CNPJ validado, autorização de contato exibida, placa antiga/Mercosul, histórico, saldo a receber visível |
| Produtos | CRUD completo, SKU, EAN, OEM, NCM, custo, venda, mínimo/máximo, fornecedor, data da compra, compatibilidade, exclusão segura (desativar/reativar) |
| Serviços | Catálogo de mão de obra novo com CRUD completo; serviço usado em OS é desativado |
| Fornecedores e agenda | CRUD completo com confirmação e auditoria; agenda recusa conflito de horário |
| Planilhas | Exportar CSV (`;`, UTF-8) ou XLSX em Produtos, Clientes, Veículos, Fornecedores e Contas a pagar/receber; importar Produtos, Clientes e Veículos com prévia (novos/atualizados/inválidos), mapeamento de colunas, atualização sem duplicar e sem apagar; baixar modelos em branco |
| Estoque | Livro imutável de movimentações (entrada, baixa, ajuste, estorno) |
| Balcão | Leitor em destaque, carrinho, total grande, valor recebido e desconto, **pagamento parcial vira conta a receber do cliente**, troco grande no cupom |
| Caixa e vendas | Abertura, sangria, suprimento, fechamento com diferença, cancelamento com estorno e encerramento da conta em aberto |
| Ordens de serviço | Ficha em 6 passos, orçamento com versões e aprovação, checklist, execução com baixa única, exclusão de OS encerrada |
| Compras e financeiro | Pedido, recebimento conferido, contas parceladas, DRE, Painel (CMV, margem, giro, tops, CSV), **imprimir relatório e contas com logo/dados da loja (impressora ou PDF)**, marcar como recebido/pago total ou parcial |
| Impressão | OS, orçamento, etiquetas, cupom, relatório e contas direto na impressora (GDI) com logo, cores e rodapé da loja; prévia e PDF; conferida por PDFs reais do "Microsoft Print to PDF" |
| Marketplace | Núcleo do Mercado Livre (OAuth, vínculo, estoque, pedidos), ajuda em janela, checagem a cada 2 min, aviso de pedido novo com janela e som, comprovante automático opcional (ou PDF); sem credenciais reais |
| Licença | Token Ed25519 por computador, teste de 7 dias, aviso, bloqueio, renovação manual; ferramenta do vendedor |
| Atualização | Cópia antes de migrar, verificação opcional sem baixar, restauração da cópia anterior |
| Suporte | Diagnóstico sem dados do cliente, ajuda F1, acesso remoto documentado |
| Segurança | Banco SQLCipher preso ao computador, backups criptografados, auditoria, migrações até a v7 com cópia prévia |

## Como abrir

Instalação normal: execute `entrega\Instalar_Torqa.exe` (não pede administrador). Ele copia
o `Torqa.exe` para `%LOCALAPPDATA%\Oficina360` (mesma pasta de dados das versões antigas) e
cria atalhos. Sem instalar: `entrega\Torqa.exe`.

No primeiro acesso, o assistente guia: Empresa → Acesso do dono → Produtos (importar
planilha e/ou dados de demonstração removíveis) → Impressora → Backup.

## Onde ficam os dados

`%LOCALAPPDATA%\Oficina360\oficina360.db`, `...\backups\`, `...\documentos\`, `...\licenca\`.
O banco é criptografado com o ID deste computador; o caminho antigo foi mantido de
propósito. Antes de cada migração é gravada uma cópia `oficina360.db.antes_vN_de_vM` ao
lado do banco. Guarde o ID do computador (Configurações → Backup ou Licença).

## Atalhos

`F1` ajuda · `F2` busca global · `F4` balcão · `F5` atualizar · `F6` OS · `F11` tela cheia ·
`Ctrl+N` nova OS · `Ctrl+B` nova venda · `Ctrl+P` novo produto · `Alt+←` voltar ·
`Enter` confirma / `Esc` fecha nos diálogos. A−/A+ e tela cheia: Configurações → Aparência.

## Testes

```
py -m pytest testes -q
```

Suíte atual: **120 testes** passando: núcleo, estoque, OS, orçamento, exclusão de OS, produtos
(data da compra, migrações, exclusão segura), CRUD completo de clientes/veículos/produtos/
fornecedores/serviços/agenda, venda e liquidação parciais, planilhas (exportar, ida e volta,
mapeamento, modelos), marca do cliente e impressos, licença, atualização/restauração,
diagnóstico sem dados, assistente de primeiro uso, notificações e comprovante do Mercado Livre
(HTTP mockado), painel, importação, segurança e impressão. Capturas:
`py scripts/smoke_visual.py --dir docs/capturas/v2.0.1` (42 telas, zero suspeitas de área
preta e zero textos cortados).

## Limites conhecidos e pendências

- "Torqa" é nome de trabalho: falta conferir/registrar marca e domínio.
- O `.exe` não é assinado: o Windows pode avisar na primeira execução.
- Licença offline: relógio congelado dentro da tolerância e apagar as três marcas de teste
  são limites conhecidos; não há servidor de licenças, revogação nem cobrança automática.
- Marketplace: sem credenciais reais, sem webhook público (checagem a cada 2 minutos com aviso
  na tela e som), sem publicação automática; comprovante automático é interno e não é nota
  fiscal. Fiscal/NFC-e não foi iniciado e aguarda o contador.
- Planos e valores em `docs/APRESENTACAO.md` / `docs/apresentacao.html` são sugestões a
  validar; a política de privacidade é minuta para revisão jurídica.
- A Oficina AI foi removida na 2.0.1 a pedido do dono; dados e auditoria antigos continuam no
  banco, sem telas nem código ativo.

Detalhes em `docs/NOTAS-VERSAO-2.0.1.md`, `docs/LICENCIAMENTO.md`, `docs/ATUALIZACAO.md`,
`docs/ROADMAP.md` e demais arquivos de `docs/`.
