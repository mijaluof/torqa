# Licenças do Torqa — guia do vendedor

A chave privada fica em `vendedor/chaves/chave_privada.pem` e **não pode ir para o cliente**
(nem para o instalador, nem para o zip de entrega). O aplicativo leva apenas a chave pública
embutida em `sistema/licenca_core.py`.

> Segurança: as chaves em `vendedor/chaves/` foram geradas nesta máquina para o fluxo
> offline funcionar de ponta a ponta. Antes de vender, gere um par novo em local seguro
> (`py vendedor/licencas_torqa.py gerar-chaves --forcar`), guarde a privada em cofre/pendrive
> separado e publique a pública em `CHAVE_PUBLICA_PADRAO` (recompilando o executável).

## Emitir

```powershell
py vendedor/licencas_torqa.py emitir --cliente "Nome da loja" --plano Mensal --preco 99 --maquina ID-DO-CLIENTE --dias 30
py vendedor/licencas_torqa.py emitir --cliente "Nome da loja" --plano Anual --preco 990 --maquina ID-DO-CLIENTE --dias 365 --arquivo licenca.lic
py vendedor/licencas_torqa.py verificar --arquivo licenca.lic --maquina ID-DO-CLIENTE
```

O ID do computador aparece na tela de licença do cliente (e em Configurações → Licença).
`--preco` é apenas informativo; não há cobrança nem pagamento no software. A renovação é
outro `emitir` com `--inicio` e `--dias` novos; o cliente cola em Configurações → Licença
→ Ativar / renovar licença. `--obs` e `--inicio` permitem registrar condições e datas.

## Regras que o aplicativo verifica

- assinatura Ed25519, produto `torqa`, tipo `licenca`, campos obrigatórios;
- máquina igual ao ID do computador;
- vencimento (bloqueio total depois de vencer; aviso com ≤ 5 dias);
- teste gratuito de 7 dias (marca mais antiga entre estado, marcador e registro HKCU);
- relógio: recuo maior que 12 h bloqueia; data nunca recua.

## Limites (documentados em docs/LICENCIAMENTO.md)

Sem servidor, não há revogação nem cobrança recorrente; relógio congelado dentro da
tolerância e apagar as três marcas de teste são limites do modo offline; o token é legível
(não coloque segredo nele); o executável não é assinado.
