# Licença e planos do Torqa

Modelo reaproveitado do Sistema do Mercadinho (agente `mercado licenças`), com chave,
produto e prefixo próprios. **Não há cobrança automática, cartão, servidor de pagamento
nem envio de dados.** A cobrança é combinada fora do sistema pelo vendedor.

## Como funciona

- **Token:** `TRQ1.<conteúdo base64url>.<assinatura base64url>`. O conteúdo é um JSON
  canônico (produto, cliente, plano, preço combinado, ID da máquina, data de emissão,
  vencimento, observação). Assinatura **Ed25519**.
- **Chave pública** fica embutida em `sistema/licenca_core.py` (`CHAVE_PUBLICA_PADRAO`);
  nada de chave lida do disco é aceito. A **chave privada** fica só com o vendedor em
  `vendedor/chaves/chave_privada.pem`, que não entra no executável.
- **ID da máquina:** o mesmo que já identifica o computador no banco criptografado
  (`maquina.maquina_id()`), exibido na tela de licença, em Configurações → Licença e em
  Backup. A licença é recusada em outro computador.
- **Onde fica no cliente:** `%LOCALAPPDATA%\Oficina360\licenca\licenca.dat` (token) e
  `estado.json` (marcas e último uso, com HMAC derivado da máquina). Não há licença dentro
  do banco de dados.
- **Teste gratuito:** 7 dias a partir da primeira instalação. A marca de instalação é
  gravada em três lugares (estado local, marcador `.instalacao` na pasta de licença e
  registro `HKCU\Software\Torqa\Licenca`). A data vale é a **mais antiga** encontrada;
  apagar só uma ou duas marcas não reinicia o teste.
- **Avisos e bloqueio:** licença a até 5 dias do vencimento ou teste com 2 dias ou menos
  mostram aviso na barra superior, mas o sistema continua abrindo. Licença vencida, teste
  encerrado ou relógio voltado mais de 12 h abrem **somente a tela de ativação** (bloqueio
  total, sem modo parcial).
- **Relógio:** a data efetiva nunca é anterior ao último uso registrado; voltar o relógio
  não estica prazo.
- **Renovação:** manual. O vendedor emite um token novo com nova validade e o cliente cola
  em Configurações → Licença → **Ativar / renovar licença** (ou na tela de bloqueio).
- **Carência offline:** 5 dias reservados para quando existir servidor de licenças. Hoje
  o modo é 100% offline; não há consulta a servidor.

## Emitir uma licença (vendedor)

```powershell
py vendedor/licencas_torqa.py emitir --cliente "Oficina do Zé" --plano Mensal --preco 99 --maquina AAAA-BBBB-CCCC-DDDD --dias 30
py vendedor/licencas_torqa.py emitir --cliente "Auto Center Silva" --plano Anual --preco 0 --maquina AAAA-BBBB-CCCC-DDDD --dias 365 --arquivo licenca_silva.lic
py vendedor/licencas_torqa.py verificar --arquivo licenca_silva.lic --maquina AAAA-BBBB-CCCC-DDDD
py vendedor/licencas_torqa.py exemplo   # token de exemplo, não vale em instalação real
```

`--preco` é só informativo (entra no token). Não há processamento de pagamento.
Para trocar o par de chaves: `gerar-chaves --forcar` e publique a chave pública nova em
`licenca_core.py`; licenças antigas deixam de valer até os clientes receberem tokens novos.

## Planos

Os planos, valores e condições comerciais são definidos na proposta do vendedor.
Sugestão de estrutura (sem preço fechado): **Mensal**, **Anual** e **Vitalícia sob
consulta**, sempre por computador. Não há renovação automática nem fidelidade.

## Limites conhecidos (modo offline)

- Relógio congelado dentro da tolerância de 12 h no último dia pode manter o teste ativo
  enquanto o computador não avançar a data; é limite do modo offline.
- Apagar as três marcas de instalação ao mesmo tempo reinicia o teste.
- O `estado.json` tem HMAC derivado da máquina; é recalculável por quem tem acesso local.
- Não há revogação de licença emitida nem assinatura de código no `.exe`.
- O conteúdo do token é legível (cliente, plano, preço combinado); não coloque segredo nele.

Esses limites estão documentados de propósito e não são "simulados": o produto não
finge ter servidor, cobrança ou bloqueio online.
