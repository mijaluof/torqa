# Torqa — pacote de venda (rascunho para validação do dono)

**Nome de trabalho:** Torqa. Antes de vender ou registrar, conferir disponibilidade de
marca e domínio (e trocar se necessário). Alternativas levantadas: Mecaniq, Pitstop Gestão,
Garagem360. A página estática pronta para revisão é `docs/apresentacao.html` (abra em
qualquer navegador; sem scripts e sem internet).

## O que é

Sistema local para Windows que atende **oficina mecânica, autopeças ou os dois**. Cada
cliente coloca a própria marca (nome, logotipo, cor de destaque, rodapé e tipo de negócio).
Funciona offline: OS, orçamento, agenda, balcão, estoque em livro, caixa, compras, contas,
financeiro, painel com indicadores, etiquetas e impressão direta.

## Para quem

- Oficinas de bairro e centros automotivos que ainda controlam OS em caderno/planilha.
- Autopeças de balcão que querem estoque, caixa e recibo sem mensalidade de sistema online.
- Lojas que vendem peças em marketplace (Mercado Livre tem núcleo pronto, dependente de
  credenciais reais e backend para webhook).

## Diferenciais honestos

- **Seus dados ficam na sua máquina**, com banco criptografado e backup verificado.
- **Funciona sem internet**; queda de conexão não impede vender, abrir OS ou fechar caixa.
- **Ordem de serviço em 6 passos** e balcão com leitor de código de barras; troco grande
  no cupom.
- **Marcas por cliente** nos impressos, não a marca do fornecedor.
- **Licença offline por computador**, teste de 7 dias, sem cobrança automática.
- **Sem sequestro de dados:** backup diário e cópia antes de cada migração.

## Planos (estrutura sugerida, valores a validar)

Os números abaixo são **sugestões de referência para conversa comercial**, não uma oferta
publicada. O vendedor define valores finais na proposta; o software não processa pagamento.

| Plano | Período | Sugestão de preço (validar) | Observação |
|---|---|---|---|
| Teste | 7 dias | R$ 0 | Ligado a um computador |
| Mensal | 30 dias | R$ 99,00/mês (sugerido) | Renovação manual por código novo |
| Anual | 365 dias | R$ 990,00/ano (sugerido) | Equivale a 2 meses de cortesia; renovação manual |
| Multicaixa | sob consulta | sob consulta | Mais de um computador: uma licença por máquina |

Custos que o dono deve considerar à parte: registro de marca/domínio, assinatura de código
do `.exe` (evita aviso do Windows), hospedagem (se houver portal/backend no futuro),
suporte e contador/advogado. Nada disso está contratado nesta entrega.

## O que o cliente recebe

`Instalar_Torqa.exe`, `Torqa.exe` guardado na pasta de dados para restauração, `LEIA-ME.txt`,
pasta `docs` com ajuda e licença. O executável anterior fica como `*_anterior.exe` para
volta atrás (ver `docs/ATUALIZACAO.md`).

## O que ainda não está incluso (não vender como pronto)

- Assinatura digital do executável e registro do nome Torqa.
- Servidor de licenças/cobrança recorrente e revogação automática.
- Backend para webhook do Mercado Livre, portal do cliente e PWA do mecânico.
- Emissão fiscal (NFC-e/satélite), integração WhatsApp/e-mail e app celular.
- Revisão jurídica da política de privacidade e dos contratos.
- Help desk/CRM de suporte; existe apenas diagnóstico sem dados e documentação.

## Privacidade em uma frase

O Torqa não envia dados ao fabricante: o banco fica no computador da loja; o diagnóstico de
suporte é opcional, gerado pela própria loja e contém só versões, ambiente e contagens
(minuta em `docs/POLITICA-PRIVACIDADE.md`, para revisão de advogado).
