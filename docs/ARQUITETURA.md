# Arquitetura implementada

> **Nota da versão 2.0.1:** a Oficina AI foi removida do produto a pedido do dono. As menções a IA abaixo são histórico do desenho anterior; o núcleo de permissões e a auditoria continuam valendo para todo o sistema.

## Stack escolhida e por quê

O documento mestre sugeria Tauri 2 + Rust + React/TypeScript. Nesta máquina não
existe toolchain Rust, e o alvo declarado é computador modesto de oficina. A
alternativa entregue mantém a arquitetura em camadas, mas troca a casca:

| Camada | Escolha | Motivo |
|---|---|---|
| Interface | Python + Tkinter (ttk) | já instalado, inicia em ~1 s, sem runtime extra |
| Banco local | SQLite (WAL) | transacional, arquivo único, backup simples |
| Regras | pacote Python único (`db`, `nucleo`, módulos) | uma só implementação para tela e IA |
| Distribuição | PyInstaller one-file + instalador | não exige administrador |

O que se perde: aparência web e componentes React. O que se ganha: um programa
que abre rápido, roda offline e não depende de Node nem de WebView2 atualizado.

Se a oficina crescer para várias máquinas, o caminho é manter as regras e trocar
a persistência para PostgreSQL, como o documento prevê. Nada de SQL específico
de SQLite está espalhado na interface.

## Camadas

```
app.py  (janela, menu, login, atalhos)
  └── ui_*.py        telas; chamam módulos, nunca SQL direto de regra
        └── módulos de negócio
              vendas.py · os_modulo.py · estoque.py · cadastros.py
              relatorios.py · ia.py · nucleo.py
                    └── db.py  (esquema, transações, migrações)
```

A IA usa exatamente as mesmas funções de consulta e as mesmas permissões.
Nenhuma tela e nenhuma ferramenta da IA reimplementam cálculo.

## Decisões de dados

- **Dinheiro em centavos** (`INTEGER`). Nenhum `float` em valor monetário.
- **Ids em texto (UUID)** em todos os registros: sincronização futura não precisa renumerar.
- **Estoque é livro**: `movimentos.delta` só cresce; saldo = `SUM(delta)`.
  Correção é um movimento de estorno; nada é editado ou apagado.
- **Exclusão lógica**: `ativo = 0` em clientes, veículos e produtos.
- **Auditoria** em toda operação sensível: quem, quando, ação, entidade, detalhe.
- **Concorrência**: escrita com `BEGIN IMMEDIATE` e checagem de saldo dentro da
  mesma transação. Duas vendas da última unidade não passam as duas.
- **Idempotência**: `vendas.chave_idempotencia UNIQUE`; reenvio devolve a venda original.
- **Migração**: `meta.schema` + `MIGRACOES`; cada versão roda em transação fechada.
  Backup automático ocorre antes de abrir o dia, não no meio de uma migração.

## Autoridade do estoque (o risco central do projeto)

Enquanto não existe marketplace, o desktop é a única fonte da verdade. O desenho
para quando a nuvem entrar:

1. O desktop calcula a **cota publicável** por canal:
   `físico − reservado oficina − reservado pedidos − margem de segurança`.
2. A nuvem só pode vender até a cota; o decremento é atômico (`UPDATE ... WHERE cota >= 1`).
3. Ao zerar, o anúncio é pausado; nunca se vende além da cota.
4. Pedido que chega com desktop offline consome cota e entra na fila de eventos.
5. Ao reconectar, o desktop grava a baixa com a chave de idempotência do pedido.
6. Se a peça foi usada na oficina nesse meio-tempo, o pedido vai para
   **“Exige tratamento”** com alerta — nunca em silêncio.

Caso concreto de 1 unidade: físico 1, margem 0, cota publicada 1. Dois webhooks
quase simultâneos: o primeiro `UPDATE` afeta 1 linha e vende; o segundo afeta 0
linhas porque a cota já é 0, e o pedido vai para tratamento. O desktop depois
aplica um único movimento de saída, com a chave do primeiro pedido.

## Conflito desktop × celular

Cada registro terá `versao`. Campos de acúmulo (fotos, checklist, apontamento)
são mesclados; campos sensíveis (preço, status financeiro, aprovação) prevalecem
pelo perfil de maior autoridade; conflito não resolvido vira pendência com as
duas versões guardadas. A Fase 7 implementa isso — hoje só existe desktop.

## IA: onde é chamada e onde fica a chave

- O motor local roda dentro do programa e responde às consultas operacionais.
- Se um provedor for configurado, a chamada sai do desktop com a chave cifrada
  pela DPAPI do Windows (`cofre.py`); a chave nunca vai para o banco em texto.
- O provedor recebe apenas o resumo agregado do dia, nunca a base inteira.
- Limite de uso: uma chamada por pergunta, `max_tokens` fixo no código.
- A IA não tem ferramenta de escrita. Ela não pode apagar, alterar preço nem
  publicar anúncio nesta versão.

## Offline × internet

| Recurso | Offline | Internet |
|---|---|---|
| Clientes, veículos, produtos | sim | — |
| Estoque, balcão, caixa | sim | — |
| OS, orçamento, agenda | sim | — |
| Relatórios e backup local | sim | — |
| Oficina AI (motor local) | sim | — |
| Oficina AI (provedor externo) | não | sim |
| Mercado Livre / Amazon / Shopee | não | sim |
| Portal do cliente e PWA | não | sim |
| WhatsApp oficial e e-mail | não | sim |
| Sincronização com a nuvem | fila local | sim |

A queda de internet nunca impede vender, abrir OS ou fechar caixa.

## O que ainda não existe

Fases 4 e 7 do documento (marketplace, portal do cliente e PWA do mecânico),
impressão A4 dos documentos, fiscal e múltiplas unidades. Compras, fornecedores
e contas a pagar/receber entraram na versão 1.1.0. O esquema já tem
`sync_outbox` e a interface de canal está prevista, mas não há integração fingida.
