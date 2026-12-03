---
name: baixar-nfs-caju
description: Baixa as NFs de um mês no portal Caju (empresa.caju.com.br) empresa por empresa, em Pedidos > Premiações > Detalhes > Baixar nota fiscal em PDF, e copia os PDFs para PROVISONAMENTO\<MÊS>\Escrituração. Use quando pedirem as NFs do Caju de um mês para contabilidade.
---

# Baixar NFs do Caju por mês

As NFs ficam em **Pedidos > Premiações**, não em "Financeiro > Faturas e boletos" (esse mostra R$ 0,00 e NF desabilitada nas empresas verificadas).

## Passo a passo

1. Abrir `https://empresa.caju.com.br` no Chrome do usuário (já logado). Criar aba nova com `tabs_context_mcp` / `tabs_create_mcp`.
2. Trocar de empresa: avatar no canto inferior esquerdo (x≈42, y≈700) > **Trocar Empresa** (x≈350, y≈237) > escolher a empresa. Use `find` para pegar a referência e clique por `ref`.
3. Depois de trocar, ir direto para `https://empresa.caju.com.br/classic/#/rewards/list?status=ALL&page=1&per_page=50` (aguardar ~4 s).
4. Rolar 4 cliques para baixo e tirar screenshot. A lista vem ordenada por data de criação (mais recente primeiro), então os pedidos do mês ficam no topo.
5. Pegar só pedidos com **Situação "Pago"** e data do mês. Ignorar **Rascunho** e **Cancelado**.
6. Para cada pedido, na linha (Detalhes x≈1380, linhas em y≈490, 554, 618, 682, 746...):
   - clicar em **Detalhes**, esperar 2 s e tirar screenshot para conferir **nome, valor e data** no painel;
   - clicar em **Baixar nota fiscal em PDF** (x≈1255, y≈470). Se houver o item **"Dados do Pix para pagamento"** acima, o botão PDF desce para y≈566. Conferir na screenshot antes de clicar;
   - fechar com **Escape**.
7. Os arquivos caem em `C:\Users\Samsung\Downloads` como `NF_<ID do pedido>.pdf`.

## Cuidados (aprendidos em 06/11/2026)

- **Não usar `find` nem JavaScript para clicar no Detalhes ou no PDF.** As referências ficam obsoletas e o JS não abriu o painel de forma confiável. Clique por coordenada com screenshot antes de cada clique.
- Ao clicar de novo em um botão de referência antiga, o painel pode abrir o pedido anterior e baixar a NF errada (aconteceu com o FD79DB27, que foi baixado 4 vezes).
- Linha na borda inferior da tela: se o painel não abrir, clicar de novo um pouco mais acima (y≈724).
- Um pedido pode baixar também o **XML** se o clique cair no item errado. Conferir o nome do arquivo depois.
- Depois de cada lote, listar os arquivos novos e conferir o ID de cada pedido.

## Copiar para a contabilidade

- Destino: `C:\Users\Samsung\OneDrive - NUCLEO SERVICE COMERCIO E SERVICOS EM TELECOMUNICACOES LTDA\NUCLEO SERVICE-SAMSUNG\FINANCEIRO\PROVISONAMENTO\<MÊS>\Escrituração`.
- Copiar só os `NF_*.pdf` do mês. Excluir duplicatas `NF_xxx (1).pdf` e comparar por MD5. Não copiar os XML.
- Não mover os originais de Downloads.

## Empresas do portal (CNPJ base, para trocar)

| Empresa no seletor | Status em outubro/2026 |
|---|---|
| Nucleo Service Comercio e Serviços em Telecomunicações LTDA 0001-34 | verificada, 10 NFs |
| Nucleo Service 0003-04 | **não verificada** |
| AXT Goiânia 0001-48 | verificada, 2 NFs |
| AXT Goiânia 0002-29 | verificada, 1 NF |
| AXT Goiânia 0003-00 | verificada, 13 NFs |
| AXT Vitória 0001-13 | verificada, 5 NFs |
| AXT Vitória 0002-02 | verificada, 2 NFs |
| TXM Vitória | verificada, 1 NF |
| AXT Anápolis | **não verificada** |
| AXT VIA DIGITAL | **não verificada** |

Antes de dizer que um mês está completo, verificar as três empresas não verificadas (ou perguntar ao usuário se elas entram no pedido).

## Resultado de referência: outubro/2026

34 PDFs, copiados para `PROVISONAMENTO\10 OUTUBRO\Escrituração`. Usuário confirmou como correto em 06/11/2026.
