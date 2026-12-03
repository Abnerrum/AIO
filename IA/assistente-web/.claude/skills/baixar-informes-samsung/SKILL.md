---
name: baixar-informes-samsung
description: Rotina semanal (segunda-feira) que baixa do Outlook (projetos@gruponucleoservice.com.br, pasta FECHAMENTO SAMSUNG) os informes 2446971_Informe.xls da ASC 2446971 recebidos na semana e salva em ESTOQUE\01 ESTOQUE TÉCNICO CSP\Fechamentos Samsung, sem repetir os já baixados. Use quando pedirem para baixar/atualizar os informativos Samsung.
---

# Baixar informes Samsung (ASC 2446971)

Escopo: só o informe **2446971_Informe.xls** (ASC 2446971, decisão 20) dos e-mails "ENC: NF fechamento do dia X" na pasta FECHAMENTO SAMSUNG. Não baixar PDFs nem "ESG Preenchimento da NF" (ignorar anexos que não sejam o Informe).

Destino: `C:\Users\Samsung\OneDrive - NUCLEO SERVICE COMERCIO E SERVICOS EM TELECOMUNICACOES LTDA\NUCLEO SERVICE-SAMSUNG\ESTOQUE\01 ESTOQUE TÉCNICO CSP\Fechamentos Samsung\` (achar com Glob/Get-ChildItem por causa do acento).

## Passo a passo

1. Listar os e-mails novos: conector Microsoft 365 `outlook_email_search` (pasta FECHAMENTO SAMSUNG, assunto "NF fechamento do dia", últimos 10 dias). Anotar data e ID de cada e-mail. Ele não lê anexos.
2. Ver o que já existe na pasta de destino. Nome padrão dos arquivos salvos: `2446971_Informe AAAA-MM-DD.xls` (data do e-mail ou do fechamento). Pular e-mails cuja data já tem arquivo.
3. Chrome do usuário (Claude in Chrome), aba nova no Outlook web (já logado). Abrir **cada e-mail pelo ID** com `https://outlook.office365.com/owa/?ItemID=<ID codificado>&exvsurl=1&viewmodel=ReadMessageItem`. Não varrer a lista rolando: a lista é virtualizada e já pulou e-mails (falha de 05/11/2026).
4. Com o e-mail aberto, no cartão do anexo `2446971_Informe.xls` clicar em **Mais ações > Baixar**. Pedir ao usuário, uma vez, para liberar "downloads automáticos" no Chrome; sem isso nada é salvo. JS `.click()` não abre os menus do Outlook: precisa da sequência completa de eventos de ponteiro (pointerdown, mousedown, pointerup, mouseup, click).
5. O arquivo cai em `Downloads` como `2446971_Informe.xls` (ou `(1)`, `(2)`...). Mover para a pasta de destino já renomeando com a data do e-mail. Conferir que o número de arquivos novos = número de e-mails novos.
6. Abrir 1 arquivo novo por amostra (Excel COM, somente leitura): conferir colunas `Fiscal Month`, `WTY Claim`, `Decision Code`. Informar quantos arquivos novos foram baixados, as datas e quantos claims.

## Cuidados

- **Clicar em "Baixar", nunca em "Salvar no OneDrive".** No menu do anexo (Mais ações) os dois ficam próximos; em 09/11/2026 o clique errado deixou uma cópia no OneDrive do usuário (pasta de anexos do Outlook). Ler o texto do item antes de clicar.
- **Conferir por data de fechamento, não só pelos últimos e-mails.** Em 06/11/2026 faltou o informe de 04/11. Para cada e-mail dos últimos 10 dias, confirmar que existe `2446971_Informe AAAA-MM-DD.xls` com a data do fechamento; se não existir, baixar. Se o conteúdo for igual ao de outro arquivo já salvo (mesmo mês fiscal, primeiro claim e número de linhas), não salvar duplicado.
- Não fechar processos do Excel nem criar pastas de teste em Downloads. Se precisar comparar um arquivo, usar a pasta TEMP e apagar depois.

- Não enviar nem responder e-mails; só abrir e baixar anexos. Não apagar nada.
- Arquivo com layout diferente (ex.: `Informe (61)` de 05/11/2026, com a coluna de claim em outro lugar): não ler; avisar o usuário.
- Se cair a tela de login do Outlook, parar e pedir ao usuário para logar.
- Esta pasta alimenta o confronto de pagamentos (projeto ANALISE ESTOQUE): informe com claim = NF emitida e paga pela Samsung.
