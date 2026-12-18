# Oficina AI e segurança

> **Nota da versão 2.0.1:** a Oficina AI foi removida do produto a pedido do dono. Este documento fica como registro histórico do desenho e dos limites que existiam; não há mais telas, menu, atalho nem código ativo de IA. Dados e auditoria antigos permanecem no banco.

## Níveis desta versão

| Nível | O que faz | Existe? |
|---|---|---|
| 1 — Consulta | faturamento, OS por etapa, estoque mínimo, mais vendidos, clientes inativos, busca | sim |
| 2 — Preparação | prévia de produto, OS e lote de preço, sem gravar | sim |
| 3 — Execução | aplica só depois da confirmação na tela | **parcial**: produto, OS e preço em lote |

Ações de execução existentes:

| Ação | Permissão | Reversível |
|---|---|---|
| Cadastrar produto (com entrada inicial) | produto_editar | não apaga; pode ser desativado |
| Cadastrar lote do catálogo (prévia + confirmação) | produto_editar | não apaga; pode ser desativado |
| Abrir OS | os_criar | sim, cancelando a OS |
| Reajustar preço em lote | produto_editar | sim, "desfaça o último lote" |

Toda execução grava `ia_acao_executada` na auditoria, com usuário e resultado.
O lote guarda os preços anteriores em `lotes_ia`, então o desfazer restaura o
valor exato. A IA não tem ferramenta de exclusão.

## Ferramentas

Cada ferramenta tem nome, entrada tipada, permissão exigida e nível.

| Ferramenta | Permissão | O que devolve |
|---|---|---|
| `resumo_oficina` | ia | OS abertas, aprovações, estoque baixo, agenda |
| `faturamento` | **ver_financeiro** | vendas + peças + mão de obra do período |
| `os_por_status` | ia | contagem por etapa |
| `estoque_baixo` | ia | produto, saldo, mínimo |
| `produtos_mais_vendidos` | ia | quantidade e valor |
| `clientes_inativos` | ia | nome, telefone, última OS |
| `buscar_cliente` | ia | até 10 resultados |
| `buscar_produto` | ia | até 10 resultados com saldo e preço |

A permissão é conferida duas vezes: ao montar a lista de ferramentas do perfil e
ao executar a ferramenta. Um mecânico que pergunta “faturamento” recebe recusa
sem nenhum valor — testado em `test_ia_respeita_permissao_e_nao_inventa`.

## Regras de resposta

- Números sempre com origem: “Fonte: vendas fechadas e OS não canceladas”.
- Sem dado: “Não encontrei”, nunca um número inventado.
- Texto vindo de fora (observação de OS, nome de cliente, planilha) é dado, não
  ordem. A IA não tem ferramenta de escrita, então não há o que ela possa executar.
- Pedido de apagar/zerar é recusado e explicado.
- Toda conversa fica em `ia_conversas` (pergunta, resposta, ferramentas, recusa).

## Catalogação em conversa

`sistema/ia_catalogo.py` liga o chat ao catálogo de produtos (PASSO 1, só motor
local; provedor externo fica para o PASSO 2).

- O dono manda uma lista em texto livre, uma linha por produto. O extrator lê
  nome, quantidade, venda, custo, data da compra (DD/MM/AAAA), fornecedor e
  códigos somente quando rotulados (SKU, EAN, OEM). Preço ou código que não
  estava no texto nunca é inventado: no máximo vira pergunta.
- Valores sem rótulo não são adivinhados: com um valor solto a IA pergunta se é
  venda ou custo; com dois, pergunta qual é a venda.
- A sessão fica em `configuracoes`, por usuário, e sobrevive a fechar e abrir o
  aplicativo. `cancelar` descarta sem gravar.
- Pergunta um campo por vez (venda, custo, data da compra, fornecedor). Pular
  custo, data, fornecedor ou quantidade só é aceito quando o campo é opcional;
  sem quantidade o produto entra sem movimentação de estoque.
- Duplicado por nome (sem diferenciar maiúscula, acento ou pontuação) fica fora
  da prévia. O executor reconfere o nome na hora de gravar: reenviar a mesma
  prévia não duplica produto.
- A prévia (`catalogo_lote`) é uma proposta: nada é gravado até a confirmação
  na tela. Cada item reusa `ia_acoes.preparar_produto`; a gravação chama
  `ia_acoes.executar`, que exige `produto_editar` de novo, registra auditoria
  por produto e a sessão é consumida ao final.
- `produtos.data_compra` (migração v5) recebe a data em ISO `AAAA-MM-DD`. Se a
  coluna ainda não existir, a data fica em `configuracoes` como pendência
  (`ia_catalogo_data_compra_pendente:<id>`) em vez de ser perdida.
- Textos da lista (inclusive ordens escondidas em um nome) são dados; pedido de
  apagar/zerar continua recusado antes de qualquer processamento.

## Provedor externo

Configurações → Oficina AI. Campos: URL compatível com OpenAI, modelo e chave.

- A chave é cifrada com **DPAPI** (conta e máquina do Windows). Não fica em texto.
- O prompt de sistema proíbe inventar valor e proíbe executar ação.
- O contexto enviado é um resumo agregado do dia — não a base de clientes.
- Se a chamada falhar, a resposta local é usada; nada quebra.
- Sem chave, o selo mostra “Motor local (sem provedor)”.

## Segurança do aplicativo

| Item | Estado |
|---|---|
| Senha | PBKDF2-SHA256, 200 mil iterações, sal aleatório por usuário |
| Sessão | perfil em memória; menu e ações escondem/recusam pelo mesmo mapa |
| SQL | 100% parametrizado (`?`); nenhuma concatenação de texto de formulário |
| Entrada | limites de tamanho, CPF/CNPJ com dígito, placa validada, dinheiro inteiro |
| Fórmula em planilha | importação CSV/Excel ainda não existe nesta versão |
| Backup | cópia pela API do SQLite + `integrity_check`; cópia inválida é apagada; cópia extra antes de cada migração |
| Login | bloqueio de 5 minutos após 5 erros, com registro na auditoria |
| Auditoria | operações sensíveis com usuário, data e detalhe |
| Instância | uma instalação por usuário; duas cópias no mesmo banco não são bloqueadas ainda |

## Riscos residuais

1. Quem tem acesso ao Windows e ao arquivo pode abrir o SQLite com ferramenta
   externa. Não há criptografia do banco nesta versão (a do mercadinho usa
   segredo de máquina; aqui ainda não foi portada).
2. O `.exe` não é assinado; o SmartScreen pode avisar.
3. A chave de IA, uma vez configurada, fica legível para o usuário do Windows
   que a cadastrou — é o mesmo limite da DPAPI.
4. O bloqueio de login é por login digitado; um atacante com acesso local ainda
   pode copiar o arquivo do banco.

Esses quatro itens são os próximos da lista de segurança, antes de qualquer
integração externa.
