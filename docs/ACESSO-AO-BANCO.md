# Acesso ao banco de dados (suporte)

O banco do Oficina 360 é **criptografado com o ID deste computador** mais um
segredo do fabricante. Na prática:

- o arquivo `oficina360.db` não abre em DB Browser, Excel, Python nem em outro
  PC — o conteúdo parece ruído;
- copiar o arquivo ou um backup não entrega os dados;
- se o computador for trocado, a tela avisa "banco protegido" e não apaga nada.

## O que o cliente vê

Configurações → Backup mostra:

```
Proteção: banco criptografado · ID desta máquina: 6168-8AA7-6E82-138D-6AC2
```

O botão **Copiar ID do computador** coloca o código na área de transferência.
Esse código não é segredo: serve para o suporte identificar a máquina.

## O que o suporte faz

A ferramenta está em `vendedor/abrir_banco.py` (fora do executável entregue ao
cliente).

```
py vendedor/abrir_banco.py --info "C:\Cliente\oficina360.db"

py vendedor/abrir_banco.py --banco "C:\Cliente\oficina360.db" ^
    --maquina 6168-8AA7-6E82-138D-6AC2 ^
    --saida "C:\Temp\cliente_aberto.db"
```

A saída é um SQLite comum, legível em DB Browser/Excel/Python. **Não devolva
esse arquivo ao cliente**: ele perde a proteção.

## Regras de operação

1. **Guarde o ID de cada cliente** no cadastro/planilha comercial. Sem ele o
   banco é irrecuperável, inclusive para nós.
2. O backup diário, manual e o da pasta externa saem **já criptografados**.
3. Backups antigos, feitos em SQLite comum, são criptografados
   automaticamente na primeira abertura da versão 1.3.0.
4. A conversão do banco antigo para criptografado é **irreversível**: uma
   versão anterior do programa não abre mais o arquivo. Faça uma cópia de
   segurança antes de testar downgrade.
5. A chave deriva de `ID da máquina + segredo do fabricante`. Quem fizer
   engenharia reversa **e** tiver o ID da própria máquina pode chegar à chave:
   é dissuasão forte, não DRM matemático.

## Se o cliente trocou de computador

1. Peça o banco antigo e o ID do computador antigo.
2. Exporte com o ID antigo (comando acima).
3. Importe no computador novo (a chave nova usa o ID novo) ou entregue a
   exportação conforme o combinado.
