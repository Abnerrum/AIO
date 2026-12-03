---
name: monitorar-os-pagamento-50
description: Rotina semanal (sexta-feira) que monitora no COS as OS de Venda, Pedido, Fora da Garantia e Aprovado Balcao sem o pagamento de 50% apos a aprovacao do orcamento. Baixa o relatorio Download Ordem Servico, calcula o percentual pago, separa faturados e confere o Historico das OS duvidosas. Use quando o usuario pedir para monitorar OS sem pagamento dos 50% ou rodar a rotina de sexta-feira.
---

# Monitorar OS sem pagamento de 50% (COS)

Somente leitura. Nao clicar em Validar caixa, Liberar, Salvar, Criar venda GSPN nem em qualquer botao que altere a OS. Nao enviar mensagem sozinha: so apresentar o quadro no chat.

## 1. Relatorio
1. COS (Chrome do usuario, ja logado) > Ordem de Servico > Download Ordem Servico. A tela esta num iframe; os campos tem nome: SelectTipoData1 (valor DataAprovacao), DataInicial, DataFinal (dd/mm/aaaa), botao BtnEditar (Buscar). Maximo 3000 OS por busca.
2. Periodo padrao: 30 dias pelo filtro de Aprovacao (ou o que o usuario indicar). Nao filtrar Tipo de Atendimento no COS (so aceita um); filtrar depois.
3. O Chrome so baixa o .xls sozinho se o usuario liberou "Conteudo inseguro" para http://192.168.25.131:8080 (o COS e http). Sem isso o arquivo fica "Nao confirmado". Se o download nao aparecer em C:\Users\Samsung\Downloads (Lista OS-AAAA-MM-DD-hh-mm-ss.xls), parar e pedir ao usuario.
4. Se a aba do COS travar (screenshot/JS nao respondem), abrir aba nova; nao insistir em loop.

## 2. Leitura do arquivo
- E um .xls real (BIFF). Copiar para uma pasta temporaria, converter para .xlsx pelo Excel (COM, SaveAs formato 51) e ler com pandas no venv do projeto (python -I). Apagar a pasta temporaria no fim. Nunca alterar o original.
- Colunas usadas (normalizar acentos e espacos): OS Interna, Atendimento, Status, Tipo Servico, Tecnico, Nome, Sobrenome, Aprovacao (dd-mm-aaaa hh:mm:ss), Valor Orc., Pagamento FG (texto com virgula de milhar, ex. 2,300.00), Aprovado, Ultima observacao, Defeito, Reparo, Descricao peca.

## 3. Regras
- Entram: Atendimento = Venda, Pedido, Fora da Garantia, Aprovado Balcao (nunca Garantia Samsung). Excluir Status Cancelada. So OS com data de Aprovacao e Valor Orc. maior que zero.
- Percentual = Pagamento FG / Valor Orc.
- Regra do arredondamento (usuario, 29/10/2026): 45,5% ou mais conta como pago. Abaixo de 45,5% informar.
- Prazo: entra no quadro principal a OS com mais de 3 dias desde a aprovacao. As mais novas podem aparecer so como informacao.
- Clientes faturados (quadro separado, para o usuario confirmar pagamento em conta): FUJIOKA, GAZIN, MAGAZINE LUIZA e CARREFOUR. Sao os unicos da regra. Mostrar tambem Tipo Servico (Reparo de estoque costuma ser faturado). Demais clientes empresariais (Moura Service, Gleibor, SR Solutions etc.) ficam no quadro normal e o usuario confere com a Paula do Caixa.
- Destacar Fora da Garantia em Pronto ou Tecnico Designado abaixo de 45,5%, com o tecnico.

## 4. OS duvidosas: abrir o Historico
A coluna Ultima observacao mostra so o ultimo evento e engana. Para toda OS duvidosa (Venda ou Pedido entregue com pago zero, pelicula, observacao estranha, orcamento muito baixo como R$ 1,00), abrir a OS e ler o historico completo:
1. Abrir http://192.168.25.131:8080/COS_CSO/app/ordens-de-servico/NUMERO, esperar carregar, rolar ate o fim e clicar no botao Historico da barra inferior (Admin, NF Venda, NF Vinculada, Geral, Produto, Datas, Historico, Entrega, Liberar). So esse botao; nunca Liberar.
2. Ler os eventos: PAGAMENTO, ESTORNO, "OS VENDA" e referencias a outra OS. Exemplo: OS 383130 teve PAGAMENTO em dinheiro de R$ 50 em 14/10, ESTORNO em 21/10 com o texto "383437 OS VENDA" (cobrado na OS 383437) e entregue em seguida; nao e pendencia.
3. Se o valor foi estornado e cobrado em outra OS, conferir o pagamento na OS de destino e marcar como resolvida citando a OS. Peliculas costumam ser cobradas em outra OS (ex.: 382454, 383229): citar a OS de destino.
4. Se nao houver pagamento nem estorno, fica como pendente. Assuntos de caixa vao para a Paula do Caixa (o usuario conversa com ela).
- A tela de orcamento (Quotation.jsp) de OS tipo Venda pode vir vazia; nao usar como prova de falta de pagamento.
- Se o Historico nao carregar (pagina fica cinza), recarregar uma vez; se persistir, informar ao usuario sem inventar.

## 5. Saida
Quadros curtos em portugues: (a) principal abaixo de 45,5% e acima de 3 dias; (b) faturados; (c) Fora da Garantia em Pronto/Tecnico Designado; (d) OS resolvidas pelo historico (com OS de destino); (e) pendentes para a Paula. Valores em R$. Nao gravar na memoria sem autorizacao.

## 6. Aviso de leitura obrigatoria e popups (aprendido em 29/10/2026)
- Algumas OS abrem com a tela cinza e um popup de comentario de LEITURA OBRIGATORIA (usuario, data, observacao, botao "Lido"). Enquanto nao for marcado como lido, o botao Historico nao abre a tabela. O usuario autorizou marcar como lido: clicar so em "Lido" (nunca no X de "Remover", que apaga o comentario).
- Esse comentario costuma ja dizer onde o valor foi cobrado (ex.: OS 383229: "pagamento esta nesta OS 383225", por Paula em 16/10).
- Depois do Lido pode aparecer o popup "Criar venda" (ID peca + botao "Criar Venda GSPN"): fechar so no X, nunca clicar em Criar Venda GSPN.
- Se a aba interna da OS ficar presa, recarregar a OS pela URL; o aviso volta se ainda nao foi lido.
- Historico: apos clicar no botao, rolar ate o fim; a tabela aparece abaixo da barra de botoes.
- Casos resolvidos: 383130 (estorno cobrado na 383437), 383229 (pagamento na 383225), 382454 (pelicula paga, valor incluso em aprovacao de troca de display na OS 382046).

## 7. Desconto no orcamento por peca em Garantia (aprendido em 23/11/2026, indicado pelo usuario)
- No orcamento (Quotation.jsp) cada peca tem a coluna Cobertura (Orcamento ou Garantia). Peca com Cobertura = Garantia e paga pela Samsung: o Desconto da linha e igual ao Valor Un e o Subtotal fica R$ 0,00. So as pecas com Cobertura = Orcamento sao cobradas do cliente.
- Por isso Subtotal alto com Total baixo (desconto grande) NAO e anomalia nem desconto indevido quando o desconto vem de pecas em Garantia. Nao pedir aprovacao de desconto nesse caso; apenas conferir a coluna Cobertura das linhas com desconto.
- A regra dos 50% usa o Total do bloco Totais (valor cobrado do cliente, ja sem as pecas em Garantia) e o Pago. Exemplo: OS 384651, subtotal R$ 9.670,00, desconto R$ 9.170,00 (placa principal, Octa S26 Ultra, bateria, kit cola UB e kit cola tampa em Garantia), so o aro GH82-38876F em Orcamento (R$ 520 - R$ 20 de desconto): Total R$ 500,00, Pago R$ 500,00 = 100%, apta.
- Desconto comercial real (linha com Cobertura = Orcamento e Desconto > 0) continua sendo ponto de atencao para confirmar aprovacao.
- Retorno em garantia do servico prestado (desconto no total = subtotal, comentario "GARANTIA DE 90 DIAS DA OS xxxxxx", Total R$ 0,00): conferir a OS de origem; dentro de 90 dias do servico, liberar sem os 50%. Ver memoria do Financeiro (12/11/2026).
- Leitura no layout novo: ao abrir ordens-de-servico/NUMERO?pagina=new/so/Quotation.jsp?so=NUMERO a pagina acumula iframes de Quotation de OS lidas antes; ler os campos total, subtotal, paid/payTotalFooter somente do iframe cujo endereco contem so=NUMERO, senao vem valor de outra OS. Campos de valor sao inputs (nao aparecem em innerText).
