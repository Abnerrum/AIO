---
name: atualizar-analise-estoque-tecnico
description: Atualiza a planilha ANALISE ESTOQUE (ESTOQUE TECNICO CSP) com as pecas usadas de um periodo novo. Baixa mes a mes o Relatorio Estoque > Status pagamento pecas e o Download Lista Pecas em Estoque no COS, descarta OS a desconsiderar e IDs repetidos, calcula UPC (Recebida / Nao Recebida), ajusta Seguro e Contigo, cola numa copia da planilha e atualiza as tabelas dinamicas. Use quando o usuario pedir para atualizar a analise de estoque tecnico ate um mes.
---

# Atualizar ANALISE ESTOQUE (Estoque Tecnico CSP)

Planilha base: `NUCLEO SERVICE-SAMSUNG\ESTOQUE\ESTOQUE TECNICO CSP\AAAA-MM-DD ANALISE ESTOQUE.xlsx` (abas OS Desconsiderar, ESTOQUE TECNICO com Tabela1 A5:AI, DASHBOARD com ~20 tabelas dinamicas). Nunca alterar o original: trabalhar numa copia e salvar na mesma pasta com o nome `AAAA-MM-DD ANALISE ESTOQUE.xlsx` (data do dia). Primeira execucao: 04/11/2026 (base ate 26/01/2026; novas linhas 27/01 a 31/10/2026 = 19.155).

## 1. Dados do COS (Chrome do usuario, logado; somente leitura)
1. Relatorio de pecas: COS > Relatorios > Relatorio Estoque > aba "Status pagamento pecas". Filtro Data = "Saida peca", datas dd/mm/aaaa digitadas (clicar no dia e digitar 8 digitos), Atendimento e Tipo de servico vazios, "Atualizar dados GSPN" desmarcado, Buscar. Baixa `Status garantia pecas (n).xls` (30 colunas = as da base; Observacao = OBS).
   - Baixar mes a mes. LIMITE DE 5.000 LINHAS: se vier com exatamente 5.000, esta cortado; refazer em quinzenas (fev e abr/2026 precisaram). Conferir que as metades somam mais do que o mes cheio e que o cheio esta dentro da uniao.
   - Outubro/2026 o usuario baixou 01/10 a 31/10 (Saida peca).
2. UPC: COS > Devolucao de Pecas > Pecas Usadas > Download Lista Pecas em Estoque. Status Peca = "Peca usada", Saida (SaidaDataInicial/Final), Codigo peca VAZIO (o asterisco nao bloqueia), Buscar. Baixa `Lista Pecas Estoque-...xls`. Coluna "Recebimento UPC" preenchida = recebida; vazia = pendente. Limite de 10.000 registros por busca; baixar por periodos (usei 12).
3. O Chrome pode bloquear downloads multiplos do COS (http); o usuario libera uma vez em "Conteudo inseguro". Para campos do formulario o COS usa iframe: ler/preencher por JS no iframe e clicar em Buscar com clique real. Esperar ~25 s entre downloads.
4. Os .xls sao BIFF reais: copiar para pasta temporaria, converter para .xlsx pelo Excel (COM, SaveAs 51) e ler com pandas (venv do projeto, python -I). Apagar temporarios no fim.

## 2. Regras de consolidacao
- Juntar todos os meses, deduplicar por ID peca.
- Descartar OS da aba "OS Desconsiderar" (344386, 347083, 347085, 347086 e as que a aba listar).
- Descartar ID peca que ja esta na base (conferir tambem contra a base atual da pasta, que o usuario pode ter salvo de novo).
- Colunas na ordem da base: A..AD = 30 colunas do relatorio (OS interna = "OS interna22", Observacao = "OBS"); AE = UPC; AF..AI = formulas da tabela (nao alterar: Valor pago na OS 2, Mes, Status Peca Garantia2, Semana). Coluna AJ (Mes) da base e rascunho: ignorar.
- Custo e Valor pago na OS em numero. Datas (Data Emissao, Data utilizacao, Data Entrega) ficam como TEXTO dd/mm/aaaa hh:mm:ss, como na base (formatar as colunas F, G, R das novas linhas como texto antes de colar).
- UPC (AE) nas novas linhas: `=IFERROR(IF(ISNUMBER(VLOOKUP(A2,UPC!$A:$B,2,FALSE)),"Recebida","Nao Recebida"),"Nao Recebida")`. Aba UPC nova: ID peca, Recebimento UPC (data ou "Pendente"), Status.
- Seguro e Contigo (coluna X = Tipo Servico, olhando a coluna Y = Seguro): Cardif, Care +, Luizaseg, Zurich e Assurant => X = "Seguro"; Contigo => X = "Contigo". Apenas nas linhas novas.

## 3. Montar e entregar
1. Gerar a planilha de novas linhas (aba NOVAS LINHAS + RESUMO + UPC) em Downloads\Financeiro para o usuario conferir.
2. Copia da base: abrir no Excel (COM, em segundo plano), copiar a aba UPC, colar valores A:AD abaixo da ultima linha da Tabela1, redimensionar a tabela ate AI, aplicar a formula de UPC, confirmar que AF:AI calcularam, RefreshAll e SaveAs formato 51 em `ESTOQUE TECNICO CSP\AAAA-MM-DD ANALISE ESTOQUE.xlsx`.
3. Conferir: ultima linha da tabela, Recebida/Nao Recebida, Seguro/Contigo e um pivot com os meses novos.
4. Informar ao usuario: contagens, limites, pendencias. Nao gravar na memoria sem autorizacao.

## Resultado da primeira execucao (04/11/2026)
Baixadas 38.830 linhas de pecas; 23.086 unicas; 3.607 em OS desconsiderar; 329 ja na base; 19.155 novas (11.754 Recebida). X: 228 Seguro e 1.724 Contigo. Tabela1 ate a linha 38.663; 20 tabelas dinamicas atualizadas. Meses ainda incompletos na base antiga: out a dez/2025 (49, 58 e 131 pecas).
