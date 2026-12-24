# FIIs e FIAGRO · competência, versões e comparabilidade

[Adaptador](fiis.py) · [54 ZIPs e hashes](resultados/fiis_arquivos.csv) · [linhas e versões](resultados/fiis_inventario.csv) · [nulos e zeros por campo](resultados/fiis_campos.csv) · [painéis por data](resultados/fiis_datas.csv)

## Cobertura confirmada

| Fonte aberta | Registros efetivamente lidos | Uso e lacuna |
|---|---:|---|
| [Informe mensal de FII](https://dados.cvm.gov.br/dataset/fii-doc-inf_mensal), 2016–2026 | 86.445 | 1.789 CNPJs, 86.427 pares CNPJ/competência. PL, VPA, cotas, cotistas, DY, amortização e rentabilidade. Primeira competência set/16, primeira entrega 04/11/16. Há 7.829 pares sem v1 e 30 linhas ambíguas no cruzamento |
| [Trimestral](https://dados.cvm.gov.br/dados/FII/DOC/INF_TRIMESTRAL/DADOS/), 2016–2026 | 28.342 | 2.722 pares sem v1. Valores contábeis de administração, desempenho e rendimentos declarados têm 1.133, 15.760 e 5 nulos. Despesa realizada não identifica taxa de contrato |
| [Anual](https://dados.cvm.gov.br/dados/FII/DOC/INF_ANUAL/DADOS/), 2016–2026 | 6.883 | 552 pares sem v1. Política de remuneração em texto, 3.212 linhas com um percentual simples associado a administração e sem menção a desempenho. Exclui fórmulas mistas do experimento |
| [Mensal FIAGRO](https://dados.cvm.gov.br/dataset/fiagro-doc-inf_mensal), mai/25–nov/26 | 3.785 | 19 ZIPs. 3.754 pares, 255 sem v1, 52 linhas ambíguas. Escala /100 como hipótese e cautela com subclasses. Não costurar janelas entre regimes |
| [Cadastro histórico e registro](https://dados.cvm.gov.br/dados/FI/CAD/DADOS/) | 2 ZIPs | Entre os CNPJs mensais de FII, cadastro de administração tem 11 com valor, desempenho 12. O registro identifica 723 cancelados, dos quais 341 estão nos mensais e 88 no painel amostral, 87 exclusivamente cancelados no cadastro. Só diagnóstico ex post |

A [Resolução CVM 175, suplemento de FIIs](https://conteudo.cvm.gov.br/cvm_institucional/export/sites/cvm/legislacao/resolucoes/anexos/100/resol175consolid.pdf#page=362) usa rendimentos declarados por cota divididos pelo VPA do último dia útil do mês anterior para o DY mensal. Amortização é conceito distinto. Conferir também a [Instrução 571](https://conteudo.cvm.gov.br/legislacao/instrucoes/inst571.html) conforme o período. Um arquivo preenchido pode divergir da definição. No caso SPTW11, [aviso de janeiro de 2020](https://fnet.bmfbovespa.com.br/fnet/publico/exibirDocumento?id=79055), há R$ 0,74 de rendimento e R$ 0,56 de amortização. O produto DY × VPA anterior fica próximo de R$ 1,30. Não usar a inversão como provento exato.

## Seleção temporal e qualidade

Normalizar CNPJ_Fundo e CNPJ_Fundo_Classe. Cruzar geral e complemento por CNPJ, competência e versão. Bloquear duplicidades de Fundo/Classe quando o complemento não identifica o tipo. Exigir fechamento do mês e entrega antes de D. Selecionar a última versão disponível por competência e depois a última competência. Sem carregar cotações antigas. Para o painel exigir ISIN único em cada lado e código único no pregão anterior. No arquivo completo há 535 pares ISIN/mês ligados a mais de um CNPJ, até sete. A seleção não resolve vínculos econômicos ausentes.

Na [comparação de versões](resultados/fiis_versoes.csv), as 12 capturas originais da reconstrução anterior foram conferidas contra o manifesto de origem, seis delas da CVM. Nos arquivos mensais de 2025 e 2026 desapareceram 15 e 181 chaves CNPJ/competência/versão/entrega. Ao preservar essas versões em [cenário separado](resultados/fiis_datas_retidas.csv), o PL coincidente cresce de 9.570 para 9.694 linhas. Nenhuma hipótese resolve revisões perdidas antes da primeira captura local. Entrega sem horário não prova a hora de divulgação.

Os [primeiros cruzamentos](resultados/fiis_resumo.json) percorrem os pregões no início da série. PL, VPA e preço em três registros no sinal de 10/11/16 e 27 em 17/11. Exigir 12 referências consecutivas com o mesmo CNPJ e ISIN e DY patrimonial completo adia o primeiro caso para 09/10/17, com 22 em 17/10. Para estimar rendimento por VPA anterior e dividir pelo fechamento mensal, a série precisa de 13 competências e negócios nos fechamentos. O primeiro ocorre em 10/11/17, os primeiros 20 em 16/01/18. São marcos de insumos, anteriores aos pisos. A [simulação](resultados/anteriores.csv) com DY patrimonial tem 13 elegíveis em 17/10/17, 18 em 29/12 e 45 em 16/01/18. Não há prova de que o último dia seja o primeiro com 20 elegíveis.

Em 23/03/20 o cruzamento alcança 155 fundos com 70 elegíveis experimentais. Entre os informes de fevereiro estão HGLG11 (logística), HGRE11 (lajes), HSML11 (shopping), KNRI11 e MXRF11 (híbridos), KNCR11 e BCFF11 (títulos e valores mobiliários). Em 31/01/25, 291 casados, 149 elegíveis. Há 230 médias de DY patrimonial e 201 no exercício por preço.

## Por que a troca falha

- Dos 34.924 registros de origem, 16.146 têm ticker/data em comum. Entre 6.575 PL divergentes, 4.475 coincidem em centavos com competência anterior já entregue, 562 com diferença de pelo menos três meses. Diagnóstico de defasagem, sem escolher retrospectivamente o mês de maior coincidência.
- A combinação com FIAGRO mais recente e mesmo CNPJ aumenta os pares de 16.146 para 16.219 e os PL exatos de 9.570 para 10.940. Em 21/12, cai de 27 para um o número de informes defasados mais de 90 dias no painel e o PL exato sobe de 226 para 255. AAZQ11 ficava em ago/25 pelo fluxo FII. O informe FIAGRO de nov/26 corrige o PL e a contagem de cotistas.
- [Teste de precisão](resultados/fiis_comparacoes.csv). Mesmo arredondando o preço/VPA a duas casas, 9.803 de 16.122 coincidem. A média do DY patrimonial confere a quatro casas em 607/14.985, o DY inferido por preço em 544/12.932, a rentabilidade efetiva em 121/16.094 e a taxa simples do texto anual em 3.801/5.578. Nada autoriza preencher com zero as demais taxas.
- Dentro do próprio lake, DY acumulado / 12 arredondado acerta 31.986/34.732 médias. A composição (1 + variação do preço) × (1 + DY mensal) − 1 arredondada acerta 27.703/34.714 rentabilidades. Podem faltar precisão, competência ou conceitos. Não há identidade demonstrada.
- A [rotina anterior](../../src/point_in_time.py) admite entrega no próprio dia, conserva o último negócio em até 120 dias e não separa todas as colisões. Em 31/07/24, PQDP11 aparece duas vezes com o mesmo ISIN e CNPJs distintos. O motor elimina tickers repetidos, mesmo que o manifesto chame 20 linhas de carteira completa. Não aplicar esse seletor na expansão.
