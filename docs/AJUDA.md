# Ajuda rápida do Torqa

## Primeiros passos

1. **Configurações → Empresa e marca:** nome da loja, tipo de negócio (oficina, autopeças
   ou os dois), logotipo PNG, cor de destaque, rodapé dos impressos e contato. O logotipo
   Torqa é do produto; o nome, o logo e as cores da loja são de cada cliente.
2. **Cadastros:** clientes, veículos, produtos, serviços e fornecedores têm **Novo, Editar e
   Excluir** com confirmação e auditoria. Quem tem histórico é desativado (cliente também é
   anonimizado) e o histórico fica guardado; sem histórico, o cadastro é apagado de verdade.
   As telas de cadastro também **exportam e importam planilhas** (CSV com `;` em UTF-8 ou XLSX),
   com prévia, mapeamento de colunas e modelo em branco para baixar.
3. **Ordens de serviço (F6):** a ficha tem seis passos — Cliente, Carro, Problema, Peças e
   serviços, Valor, Concluir. O botão principal do rodapé diz o próximo passo certo. Cancelar
   e excluir OS encerrada ficam em "Mais ações".
4. **Balcão (F4):** leia o código de barras ou digite o nome; Enter adiciona o primeiro
   produto. No pagamento em dinheiro, o troco aparece grande no cupom. Se o cliente pagar
   menos que o total (pagamento parcial), selecione o cliente: o saldo entra sozinho em
   Contas a receber e aparece no Financeiro e na ficha do cliente.
5. **Estoque:** entrada, baixa e ajuste viram movimentações; correção é estorno, nunca se
   edita o saldo.
6. **Backup:** Configurações → Backup; diário automático, manual, pasta externa opcional.

## Atalhos

| Tecla | Ação |
|---|---|
| F1 | Ajuda rápida |
| F2 | Buscar cliente, placa, peça ou OS |
| F4 | Balcão / venda rápida |
| F5 | Atualizar a tela atual |
| F6 | Ordens de serviço |
| F11 | Tela cheia (liga/desliga) |
| Ctrl+N | Nova OS |
| Ctrl+B | Nova venda (Balcão) |
| Ctrl+P | Novo produto |
| Alt+← | Voltar à tela anterior |
| Enter / Esc | Confirmar / fechar nos diálogos |
| Tab | Percorrer campos e botões com foco visível |

O tamanho das letras (A− / A+) e a tela cheia ficam em **Configurações → Aparência**.

## Impressos

OS, orçamento, etiquetas, cupom, relatório do período e contas a pagar/receber usam nome,
logo, cor de destaque e rodapé da loja. A impressão é nativa no Windows (lista de
impressoras, cópias, prévia e PDF). Sem impressora instalada, use "Salvar PDF".

O Torqa não tem mais Oficina AI: o atendimento por IA foi removido a pedido do dono na
versão 2.0.1. A importação por planilha continua em Produtos, Clientes e Veículos.

## Onde ficam os dados

`%LOCALAPPDATA%\Oficina360\oficina360.db` (criptografado com o ID deste computador) e
`...\backups\`. O caminho é mantido desde as versões anteriores para não perder dados ou a
chave. Antes de cada migração de estrutura, o sistema grava `oficina360.db.antes_vN_de_vM`
ao lado do banco. Guarde o ID do computador: é o que o suporte usa para recuperação.

## Licença

Teste gratuito de 7 dias. Depois, ative uma licença em Configurações → Licença ou em
"Sobre o Torqa". A renovação é manual: cole o código novo enviado pelo vendedor.

## Suporte

- **Configurações → Suporte → Gerar e salvar diagnóstico:** arquivo com versões, ambiente e
  contagens. Não contém nomes, documentos, telefones, preços nem nome da loja. Nada é
  enviado automaticamente.
- **Acesso remoto:** veja `docs/ACESSO-REMOTO.md`. O suporte só acessa com autorização da
  loja, pelo programa de acesso remoto escolhido por ela.

## Mais detalhes

`ARQUITETURA.md`, `IMPRESSAO.md`, `MERCADO-LIVRE.md`, `PAINEL.md`, `LICENCIAMENTO.md`,
`ATUALIZACAO.md`, `POLITICA-PRIVACIDADE.md`, `NOTAS-VERSAO-2.0.1.md`.
