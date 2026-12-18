# Notas da versão 2.0.1 — Torqa

Data: 18/12/2026 · Produto: **Torqa** (nome de trabalho). Pacote de correções e pedidos do dono
sobre a base 2.0.0, incluindo a rodada de UX/UI e os pedidos de cadastro, financeiro,
marketplace e planilhas. O banco continua em `%LOCALAPPDATA%\Oficina360\oficina360.db`; nenhuma
base real de cliente foi aberta nos testes.

## Ajustes de interface (pedido 1)
- **Assistente de primeiro uso:** rótulos encurtados e com quebra automática de linha
  ("Nome da loja", "Cor de destaque…"), todos os passos revisados; janela aberta em tamanho
  confortável (≈1040×690 em 100% e proporcional em 125%/150%, centralizada na tela).
- **Logo limpo:** `scripts/gerar_logo_limpo.py` gera `torqa_limpo.png` (transparente), `torqa_menu.png`
  (176 px) e `torqa_marca_220.png` (220 px) a partir de `torqa_escuro.png`, sem a caixa branca.
  Usado no menu lateral, assistente, login, licença e instalador.
- **Ícones do menu lateral:** mesma família (Segoe MDL2 Assets), mesmo tamanho e traço, cinza
  claro nos itens normais e laranja no ativo; grupos com setas padronizadas.
- **Visão geral:** quadro "OS em andamento" e "Estoque no mínimo" mais baixos; novos quadros
  "Últimas vendas de hoje" e "Contas a vencer (próximos 7 dias)" com dados do banco. Quadros
  financeiros respeitam a permissão de quem não vê o financeiro.
- **Rótulos de formulários:** `Formulario` e `campo` (ui_base) quebram o texto na largura da
  coluna em vez de cortar; usado em todos os cadastros e configurações.
- Rótulo do slogan na tela de licença ajustado para não cortar.

## Pedidos do dono (itens 1 a 11)
1. **Oficina AI removida:** saíram do sistema o menu, a tela, a aba em Configurações, o atalho F7,
   o botão "Catalogar produtos" e os módulos `ia.py`, `ia_acoes.py`, `ia_catalogo.py`, `ui_ia.py`
   e seus testes. Dados e auditoria antigos continuam intactos no banco; a importação por
   planilha continua.
2. **Barra superior e Aparência:** A−/A+ saiu do topo e foi para **Configurações → Aparência**,
   junto com a opção **Tela cheia**; **F11** liga/desliga a tela cheia em qualquer tela. O botão
   "+ Novo" continua no topo.
3. **CRUD completo:** botões Novo, Editar e Excluir visíveis em Clientes (com autorização de
   contato e coluna "A receber"), Veículos, Produtos, Serviços (catálogo novo, migração v7),
   Fornecedores e Agenda. Excluir sempre confirma e audita: com histórico (OS, venda, estoque,
   financeiro ou uso em OS) o cadastro é desativado (cliente também é anonimizado); sem histórico
   é apagado de verdade.
4. **Financeiro:** botão "Imprimir relatório" no Resumo e "Imprimir" em Contas a pagar/receber,
   com logo e dados da loja, direto na impressora ou em PDF; "Marcar como recebido" (e "Marcar
   como pago") aceita valor total ou parcial. Pagamento parcial quita a parcela pelo valor pago
   e cria automaticamente o saldo restante em aberto.
5. **Balcão com pagamento parcial:** o pagamento aceita valor recebido menor que o total e
   desconto. Com cliente selecionado, a venda é registrada, o estoque baixa uma vez e o saldo
   vira conta a receber do cliente com vencimento em 30 dias, visível no Financeiro e na ficha
   do cliente. Sem cliente, o sistema pede para selecioná-lo. Cancelar a venda devolve o estoque
   e encerra a conta em aberto (auditoria `conta_receber_cancelada`).
6. **Impressão conferida em PDF:** cupom, OS, relatório do período e contas a pagar/receber foram
   gerados pela impressora "Microsoft Print to PDF" (mesma rota da impressão real) e as páginas
   renderizadas foram olhadas visualmente. O cupom agora também imprime/salva PDF com o cabeçalho
   da loja, em vez de abrir apenas um arquivo de texto.
7. **Layout:** cabeçalhos padronizados com título, subtítulo e ações principais em destaque;
   ações secundárias reunidas em "Mais ações ▾" em Clientes, Veículos, Produtos, Serviços,
   Fornecedores e Compras; barras de busca rotuladas; Financeiro, Agenda, Compras, Estoque e
   Relatórios reorganizados. Relatórios traz "Produtos mais vendidos", "OS por etapa" e
   "Clientes sem retorno" com filtro de dias (padrão 180).
8. **Marketplace:** texto longo de instruções saiu da tela; botão **Ajuda** abre uma janela com
   o passo a passo (salvar aplicativo, gerar URL, autorizar, colar code, conectar).
9. **Pedido novo do Mercado Livre:** a checagem em segundo plano passou de 5 para **2 minutos**
   (`INTERVALO_SYNC = 120`); sem webhook público, essa é a forma de avisar. Quando entra pedido
   novo, aparece uma janela na frente com som (`notificacoes.py`). Em **Configurações →
   Marketplace** há a opção de imprimir automaticamente um comprovante por pedido (ou salvar
   PDF em Documentos se a impressora for virtual). Nenhuma chamada real à API do ML foi feita.
10. **Fiscal/NFC-e:** não foi tocado; aguarda o contador.
11. **Planilhas para migrar do sistema antigo:**
    - **Exportar planilha** (CSV com `;` e UTF-8 com BOM, ou XLSX) em Produtos, Clientes, Veículos,
      Fornecedores e Financeiro (contas a pagar e receber), com todas as colunas do cadastro,
      incluindo custo, preço, estoque/saldo, localização, fornecedor, data da compra e NCM.
    - **Importar planilha** em Produtos, Clientes e Veículos com prévia de novos, atualizados,
      duplicados e inválidos; só grava depois de confirmar; nunca apaga; atualiza os campos
      preenchidos sem zerar o que ficou em branco; auditoria `importacao_*`.
    - **Títulos tolerantes:** reconhece nomes comuns (descrição/produto, código/ref, preço
      venda/valor, custo/preço de compra, qtd/estoque, marca, NCM etc.) e permite **mapear
      colunas** na tela quando o título não é reconhecido.
    - **Baixar modelo de planilha** em branco para produtos, clientes e veículos (o de produtos
      usa como base o modelo existente em `Shared/oficina360/modelo_produtos.csv`).

## Testes e verificações
- `py -m pytest testes -q` → **120 passed** (suíte completa, banco temporário).
- Novos testes: `test_crud_completo.py` (exclusão segura de cliente, veículo, produto, fornecedor,
  serviço e agenda; venda parcial; liquidação parcial; clientes sem retorno),
  `test_planilhas.py` (exportação CSV/XLSX, ida e volta de produtos/clientes/veículos,
  atualização sem duplicar, títulos tolerantes, mapeamento manual, modelos) e
  `test_notificacoes_ml.py` (intervalo de 2 min, aviso, comprovante, opção em Configurações).
- Capturas: `py scripts/smoke_visual.py --dir docs/capturas/v2.0.1` → **42 capturas**, **0
  suspeitas** de área preta, **0 textos cortados** (o smoke agora mede rótulos cortados).
- PDFs conferidos: `cupom.pdf`, `os.pdf`, `relatorio_periodo.pdf`, `contas_receber.pdf` e
  `contas_pagar.pdf` gerados em pasta temporária com "Microsoft Print to PDF" e renderizados
  para conferência visual (cabeçalho com logo/dados da loja, totais, saldo parcial e listas).

## Arquivos principais alterados/criados
- Núcleo: `db.py` (migração v7: `servicos`, `produtos.ncm`), `cadastros.py` (excluir seguro,
  NCM), `compras.py` (fornecedor seguro, liquidação parcial), `servicos.py` (novo),
  `os_modulo.py` (agenda CRUD), `vendas.py` (pagamento parcial e cancelamento da conta),
  `relatorios.py` (vendas do dia, contas a vencer, clientes sem retorno),
  `exportacao.py` (novo), `importacao.py` (produtos/clientes/veículos, mapeamento, modelos),
  `mercado_livre.py` (2 min, lista de pedidos novos), `notificacoes.py` (novo).
- Interface: `ui_base.py` (rótulos adaptáveis, menu de ações), `app.py` (sem IA, F11, eventos ML),
  `assistente.py`, `ui_cadastros.py`, `ui_compras.py`, `ui_os.py`, `ui_balcao.py`,
  `ui_marketplace.py` (Ajuda e aviso), `ui_admin.py` (Aparência, Marketplace, Financeiro,
  Relatórios, Visão geral), `ui_planilhas.py` (novo), `ui_impressao.py` (diálogo de texto/PDF),
  `impressao_nativa.py` (relatórios, listas e cupom), `tela_licenca.py`, `ui_sobre.py`,
  `nucleo.py`, `produto.py` (2.0.1).
- Marca e distribuição: `instalador/marca/torqa_limpo.png`, `torqa_menu.png`,
  `torqa_marca_220.png`; `scripts/gerar_logo_limpo.py`; `instalador/instalar.py`;
  `instalador/versao.txt` (2.0.1); `scripts/smoke_visual.py`.
- Docs: `README.md`, `LEIA-ME.txt`, `ROADMAP.md`, `AJUDA.md`, `MERCADO-LIVRE.md`,
  `apresentacao.html`, estas notas.

## O que ficou de fora / pendências
- **Fiscal/NFC-e:** fora de escopo por pedido do dono; aguarda o contador.
- **Marketplace:** sem App ID/Secret/Redirect URI reais, sem webhook público e sem chamadas
  reais à API; o aviso depende da checagem de 2 em 2 minutos enquanto o programa está aberto.
  O comprovante automático é um comprovante interno, não é nota fiscal.
- **Atualização/instalação:** o instalador não foi executado nesta máquina para não sobrescrever
  a instalação local; os executáveis foram conferidos por metadados e o `Torqa.exe` aberto com
  pasta de dados temporária. Testar em computador limpo antes de entregar ao cliente.
- **Assinatura de código:** o `.exe` continua sem assinatura; o Windows pode avisar.
- **Marca Torqa:** nome de trabalho; falta conferência/registro de marca e domínio e revisão
  jurídica da política de privacidade.
- **Protocolo de teste de licença:** os limites offline conhecidos continuam os mesmos.
- **Importação de veículos:** exige que o cliente já exista (importe clientes antes); placas
  repetidas no mesmo arquivo são apontadas como duplicadas.
