---
name: atualizar-dre-mensal
description: Rotina mensal do DRE do Grupo Núcleo: baixa os relatórios do Conta Azul (Despesas e Receitas) das 9 empresas, monta os DRE Núcleo e Vitória sem transferências entre empresas, reclassifica a folha por colaborador conferindo com os PDFs e leva o BD ao painel (Google Sheets). Use quando pedirem para atualizar o DRE/painel de um mês.
---

# Atualizar DRE mensal (Grupo Núcleo)

Pasta base: `...\CONTROLADORIA\01 DRE GRUPO\DRE 2026\` (BD\<NN Mês>\ , BD GOOGLE SHEET\). Scripts em `assistente-web\`.
Nunca digitar senha; troca de empresa no Conta Azul e login Google são do usuário.

## 1. Baixar relatórios do Conta Azul
- Relatórios Personalizados > Análise Financeira > DRE Despesas e DRE Receitas, filtro Competência = mês, export XLS (`pivot (N).xlsx`).
- 9 empresas: NUCLEO MATRIZ, NUCLEO FILIAL, AXT ANAPOLIS, AXT VIA, AXT GOIANIA FILIAL, AXT GOIANIA MATRIZ, AXT BURITI, TXM VITORIA, AXT VITORIA.
- Montar uma ordem de abertura; o usuário troca a empresa e escreve "logado"; salvar em `BD\<mês>\NN_EMPRESA_..._MESANO.xlsx`. Controle em `CONTROLE_BAIXA_<MES>.xlsx`.

## 2. Montar os dois DRE
- Núcleo = todas menos Vitória; Vitória = TXM VITORIA + AXT VITORIA.
- `gerar_dre_outubro_stage.py` gera stage_nucleo/vitoria.xlsx (exclui transferências entre empresas; transferências para TXL só sinalizar, podem ser antecipação de lucro). `colar_dre_outubro.ps1 -Alvo -Stage -Estilo nucleo|vitoria` cola na Tabela1 do DRE anterior copiado, adiciona DePara e dá RefreshAll.
- Excel COM: Sleep após Open, tentativas, nunca reatribuir SourceData de pivô com slicer, `AutoFilter.ShowAllData()` antes de apagar linhas, não encerrar processos Excel do usuário.

## 3. Folha por colaborador
- Uma linha por colaborador, líquido do PDF, dia 01 da competência, pró-labore fora, líquido zero não gera linha.
- `extrair_folha_pdf.py` -> CSV por PDF; `montar_folha_outubro.py` (CC: classificação anterior > planilha de cargos > organograma/loja; OVERRIDE para novos); `folha_dre_outubro.ps1` troca os lotes do mês; `gerar_conferencia_folha_outubro.py` gera a planilha de conferência. PDFs de imagem: ler por imagem reduzida.
- Pagos por PIX (fora dos lotes) e folha do mês anterior paga no mês: conferir com o usuário. Perguntar CC dos novos colaboradores.
- Vitória: `colaboradores_vitoria.py` lista colaboradores (CPF/plano de cargos vêm do usuário).

## 4. Painel (Google Sheets)
- Usuário revisa o DRE Núcleo. Gerar BD: `python -I gerar_bd_painel.py <DRE Núcleo xlsx> <saida.xlsx>` -> salvar como `BD GOOGLE SHEET\AAAA-MM-DD BD DRE BI.xlsx` (guardar o anterior renomeado "(anterior)").
- Comparar o BD novo com o anterior (linhas que saíram/entraram, totais por mês) e mostrar ao usuário.
- Importar (testado em 11/11/2026): copiar o xlsx para `G:\Meu Drive\BD DRE Painel` (Google Drive para computador, conta ind.planejamento; pasta no Drive ID `163eZQECSTpDApaFYe-4Lb4D57VnoiGZD`), depois no Apps Script projeto "DRE BI Dashboard" (script.google.com/home/projects/13hEsGB0mkVIKR6zumrfVX_dQ8ydlhNx8dumQd8i3TABX4uBEBPKHsILy) arquivo `ImportarDoDrive.gs`: rodar `limparTrava` e depois `importarDoDrive` (sem limparTrava ele responde "Nada novo" se o xlsx não for mais novo que a última importação). O usuário roda no Apps Script; o Chrome do Claude não opera essa tela.
- Planilha do painel = "2026-10-31 BD DRE BI P1" (ID `12ILnNMx9YWtSbh2F6BIjyPkKJflvsaXDSR7pHbn_rbw`, mesmo ID gravado na linha `SpreadsheetApp.openById(...)` do ImportarDoDrive.gs). Existem outras cópias com o mesmo nome (P2, P3, P4 e 17tYG98...): não são as do painel. Para achar a planilha ligada ao painel, comparar `?action=meta` da URL /exec (`spreadsheetName`) com os nomes; nunca usar o ID de palpite.
- Manual (alternativa): Arquivo > Importar > Substituir planilha na aba BD-DRE da P1.
- Testar `?action=meta` da URL /exec (lastRow) e abrir o painel (Azure, senha só do usuário).
- Aviso: API do painel é pública (TOKEN vazio no Code.gs).
