---
name: atualizar-estorno-os-cos
description: Atualiza no COS (Núcleo Service) a OS com o comprovante de estorno (Pix do BB, cancelamento Cielo etc.): confere o comprovante contra a OS, anexa o PDF (Tipo Outros, GSPN Não) e lança o comentário "ESTORNO REALIZADO FINANCEIRO". Também serve para verificar OS com estorno solicitado. Use quando o usuário enviar comprovante de estorno com o número da OS e pedir para atualizar a OS.
---

# Atualizar OS no COS com comprovante de estorno

Fonte: Skill_Atualizar_Estorno_OS_COS.docx (usuário, 18/11/2026) + execução da OS 383504 no mesmo dia.

## Pré-requisitos
- COS logado no Chrome (http://192.168.25.131:8080/COS_CSO/). Se cair no login, o usuário entra (nunca digitar senha) e avisa "pronto".
- O arquivo de upload precisa estar em `anexos\AAAA-MM-DD` (enviado pelo usuário no chat). Arquivo gerado por mim não sobe.

## Passo a passo
1. **Ler o comprovante** (Read no PDF/imagem). Pix: valor, data, pagador, recebedor (nome, CNPJ), ID. Cielo: código de cancelamento, status, data da venda e da efetivação, valor, final do cartão, AUT, NSU, estabelecimento. Conferir que o arquivo é mesmo de estorno (já veio comprovante de condomínio por engano: parar e avisar).
2. **Converter para PDF se for imagem** (Pillow, `convert('RGB').save(pdf,'PDF',resolution=150)`, mesmo nome). Às vezes o ".pdf" é JPG renomeado. O usuário precisa reanexar o PDF gerado no chat antes do upload.
3. **Abrir a OS na tela clássica**: navegar direto para `http://192.168.25.131:8080/COS_CSO/EditarOrdemServico.jsp?NumeroOSBusca=<n>`. No layout novo (app/ordens-de-servico/...) a tela fica num iframe e o campo de arquivo não é alcançável pelo upload. Conferir o cliente/valor antes de gravar.
4. **Contexto (somente leitura)**: orçamento > bloco Pagamento (valor, forma, AUT, data) e botão Histórico (pagamento, NF, motivo do estorno, status/rota). Ignorar "OS Acessada"/"Resumo acessado". Não expor CPF/telefone completos.
5. **Aviso de leitura obrigatória**: se abrir pop-up bloqueando a tela, clicar em "Lido" (usuário autorizou sempre marcar lido em 18/11/2026) e avisar que ficou marcado no usuário dele. Ler o conteúdo do aviso e citá-lo.
6. **Anexar**: `find` "botão Escolher arquivo (input file id Arquivo)" retorna um `file-input` (ref); `file_upload` nesse ref com o PDF de `anexos\...`; clicar em radio **Outros** e **GSPN = Não** (pelos refs) e em **Enviar**. Conferir a linha na tabela de anexos (Tipo Outros, pdf, tamanho, data).
7. **Comentário**: campo "Inserir Comentário" (máx. 340), Leitura obrigatória = Não, digitar **ESTORNO REALIZADO FINANCEIRO** (texto padrão; só acrescentar forma/data se o usuário pedir) e Salvar (o campo limpa ao salvar).
8. **Conferir no Histórico**: devem aparecer "Anexo inserido: <arquivo>" e o comentário, com data/hora e usuário Salatiel.

## Conferências obrigatórias (apontar o fato, sem afirmar irregularidade)
- Recebedor = cliente da OS? Se for terceiro (ex.: PJ do cliente), perguntar se há pedido formal por escrito indicando a conta.
- Valor do estorno x pago no COS x orçamento (desconto pode explicar diferença; estorno parcial ok se a venda for compartilhada).
- Empresa: estabelecimento Cielo/pagador diferente da empresa da OS (ex.: OS Núcleo, venda na AXT Goiânia) = risco de conciliação entre empresas no Conta Azul.
- Financeiro da OS: pagamento/orçamento continuam ativos? NF emitida precisa de cancelamento ou NF de devolução?
- Operação: OS ainda ativa (técnico, rota, visita) com estorno pedido: a rota precisa ser cancelada.
- Cielo: PDF liga à OS pelo código de autorização (AUT), não só pelo nome do arquivo.

## Verificar OS com estorno solicitado (sem comprovante)
Checar peças vinculadas (requisitadas, autorização, pedidas no GSPN, usadas), anexos, motivo do estorno no histórico, pagamento, NF e status/rota. Sem motivo registrado: recomendar que o solicitante registre o motivo e anexe o termo assinado pelo cliente.

## Regras
- Só comentário e anexo. Não alterar orçamento, pagamento ou status; nunca Liberar nem Validar caixa.
- Resposta final curta em português: o que foi lançado em cada OS (tabela se forem várias) e pontos de atenção.
