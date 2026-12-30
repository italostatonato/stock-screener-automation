# Radar Semanal da Psyche · revisão do Top 15

**Decisão recomendada em 29/12/2026 — manter o Top 20 em produção e o Top 15 em prévia privada.** O classificador V2 pôde ser conferido nas 260 segundas de 03/01/2022 a 21/12/2026. O principal obstáculo à operação é demonstrar quais instrumentos, informes e proventos estavam disponíveis em cada corte. Em 21/12, exigir vínculo exato e atualização recente do arquivo de proventos derruba a seleção simulada de 15 FIIs para zero. Nenhuma semana foi registrada como coleta efetiva V2.

- **Produção V1** em [cbc4099](https://github.com/italostatonato/stock-screener-automation/commit/cbc409951612d50b1c56ea6199ad4e82b8cf89e9). [GitHub Pages](https://italostatonato.github.io/stock-screener-automation/) e [segundo endereço](https://radar-semanal-italo.italo-st.chatgpt.site/). A [execução manual 52354416384](https://github.com/italostatonato/stock-screener-automation/actions/runs/52354416384) de 28/12 gerou a [coleta 4b9a454](https://github.com/italostatonato/stock-screener-automation/commit/4b9a454) da V1. Preservar as seleções observadas, o [histórico recalculado V1](https://italostatonato.github.io/stock-screener-automation/historico-recalculado.html) e o [ML existente](ML_AUDITORIA.md).
- **Fontes gratuitas já usadas no Top 20.** O [cruzamento com o painel CVM](PSYCHE_REUSO.md) confere os preços de 4.205 dos 4.206 pares do Fundamentus e 3.352 dos 6.041 de fundos. A substituição do DY agregado altera a composição simulada em 5 das 16 semanas do Fundamentus e 10 das 24 de fundos. Não é fonte suficiente de proventos recorrentes, identidade ou calendário para produção.
- **Simulação retrospectiva V2** com código [do método](../../src/psyche15.py), [da reconstrução](psyche_backfill.py) e [da interface](../../docs/psyche15.html). Abrir localmente `.radar-cache/psyche15/Radar-Psyche-15.html`. A cópia portátil incorpora fichas privadas e pode ser consultada sem rede. Não a redistribuir. Não se criou sinal em 28/12 por repetição do dia 21.
- **Avaliação do MBA.** Os resultados permitem estudar cobertura, estabilidade da seleção e sensibilidade dos critérios. Não estimam o desempenho de uma estratégia que se sabe ter sido executável na época. As janelas, os pesos, os pisos e o limite foram mantidos sem otimização pelos retornos. A comparação prospectiva começa com insumos arquivados antes de cada realização.

## Operação verificada em 29/12/2026

Os PRs [5](https://github.com/italostatonato/stock-screener-automation/pull/5), [6](https://github.com/italostatonato/stock-screener-automation/pull/6) e [7](https://github.com/italostatonato/stock-screener-automation/pull/7) alinharam a apresentação de ML, o diagnóstico da CVM e o guia operacional com a [wiki](https://github.com/italostatonato/stock-screener-automation/wiki). O [deploy 52489036899](https://github.com/italostatonato/stock-screener-automation/actions/runs/52489036899) manteve a observação de 28/12. Foram conferidos o marcador, os conteúdos e o guia nos dois endereços. O ensaio de interface da V1 percorreu sete abas e 168 combinações do gráfico ML em cada endereço, incluindo 390 e 320 px.

O [ensaio CVM 52447647962](https://github.com/italostatonato/stock-screener-automation/actions/runs/52447647962) encontrou qualidade e solidez calculáveis para 227/295 emissores e 352/1.103 FIIs. A conciliação documental dos cinco informes foi possível para 338 fundos e caiu para 337 na nova captura de 29/12 às 09h13 UTC. Onze ZIPs permaneceram idênticos. O SHA-256 de `fi_entrega_documento_202611.zip` mudou de `6c19088dae54bac5b01e79887d881616027d1e902391924671a428c0b5217835` para `333b7a8f81a244c62ea2e05fac55774be21b2bbc24dd53a447e761b4c7aed8b1`. A versão anterior foi recuperada do cache pelo hash e cifrada separadamente. Os bytes dos 12 ZIPs do primeiro ensaio são recuperáveis, mas seus envelopes temporários originais não foram preservados. Ambas as capturas são posteriores ao corte. O [fluxo de diagnóstico](../../.github/workflows/diagnostico_cvm.yml) retém os envelopes por 14 dias. É necessário arquivamento privado durável para cada execução.

O [cruzamento de instrumentos](PSYCHE_MERCADO.md) encontrou ISIN no CDA para 20 das 20 ações selecionadas e 43 das 50 de ML, com versões posteriores ao corte. Nos mensais de fundos, dez ISINs de classes marcadas para bolsa apontam a múltiplos CNPJs. A [triagem de anúncios IPE](PSYCHE_IPE.md) encontrou 37 de 103 emissores com possíveis avisos em outras categorias sem relatório específico no período. Na janela de doze meses de entregas até a véspera de 21/12/26, 86 dos 88 emissores da base e os 15 selecionados têm relatório específico. Entre os selecionados foram 55 relatórios, dos quais 21 versões superiores à primeira, e 44 datas-com no painel. Houve correspondência numérica em apenas três emissores. Uma empresa pode anunciar várias datas em um único cronograma e reapresentá-lo várias vezes. A ausência de relatório no período, como em MDIA3, não comprova zero. Nenhum desses testes resolve isoladamente a data de validade do vínculo, liquidez, ajustes e completude de proventos. Bancos e seguradoras continuam segregados até validar equivalência de escopo, divulgação e série por emissor entre demonstrações e capital regulatório do [BCB](https://www3.bcb.gov.br/ifdata/) e da [Susep](https://www.gov.br/susep/pt-br/central-de-conteudos/noticias/2026/novembro/susep-publica-manual-com-orientacoes-sobre-patrimonio-liquido-ajustado).

### Coleta em paralelo e conferência da revisão de dezembro

O [PR 9](https://github.com/italostatonato/stock-screener-automation/pull/9) incorporou a [verificação semanal](PSYCHE_SOMBRA.md) à operação em nuvem. O [ensaio do PR](https://github.com/italostatonato/stock-screener-automation/actions/runs/52540963947) encontrou 339 códigos de ações com qualidade e 307 com solidez. Em FIIs foram 352 e 1.084. Em ambas as classes, valor e DY ficaram sem comprovação. Zero linhas com quatro fatores completos não constitui uma seleção vazia válida. O teste comprovou a ingestão na nuvem, sem produzir uma observação V2. A primeira cópia externa automática ainda depende da execução vinculada ao Weekly e da conferência de seu manifesto no destino.

A divergência de 308 para 307 códigos com DL/PL foi isolada em **NEOE3**. Para o mesmo sinal de 28/12, reconstruíram-se os dois painéis contábeis a partir das revisões de 20 e 27/12 dos quatro ZIPs. A [FCA de 2026](https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/FCA/DADOS/fca_cia_aberta_2026.zip) com SHA-256 `4fbe3bcc7d248df49162a1d30e9a9e08aead495bc59988b9fd8e1b2426d86e27` traz o protocolo 156958, versão 3, entregue em 08/05, com NEOE3 e fim de negociação vazio. Na cópia `df4411fea5dcb55d945263f2c29a99adcccd7b774bd9822c190a590720fb6bd9`, o protocolo 163274, versão 4, entregue em 22/12, já não traz esse código na tabela de valores mobiliários. O cadastro passou de 384 para 383 códigos, de 296 para 295 emissores e de 228 para 227 emissores com ambos os indicadores. Nenhum DL/PL dos códigos comuns divergiu na comparação numérica. A [comunicação de resgate de maio](https://www.rad.cvm.gov.br/ENET/frmDownloadDocumento.aspx?Tela=ext&descTipo=IPE&CodigoInstituicao=1&numProtocolo=1521284&numSequencia=1045990&numVersao=1) reforça a necessidade de exigir negociação e vínculo válidos independentemente da FCA. A mudança de arquivo não determina a data final de negociação.

Para reproduzir, usar `stock_audit(date(2026, 12, 28), load, panels={})` do [módulo semanal](psyche_cvm_semanal.py) com dois leitores de bytes por chave do `plan("acoes", day)`. A primeira leitura usa os quatro ZIPs em `.radar-cache/acoes` apontados pelos JSONs da captura de 23/12. A segunda usa as cópias de mesmo nome em `.radar-cache/psyche15/pit`, conferidas com os quatro hashes da captura posterior no arquivo privado. Comparar conjuntos de `ticker` com `solidez` finita e verificar a aba `valor_mobiliario` por CNPJ, protocolo e versão. O denominador desse ensaio não é a base elegível.

A prévia passou a rotular o segundo fator das ações como **ROIC antes de impostos**. Mantém-se EBIT de doze meses e capital final. A [referência conceitual de Damodaran](https://pages.stern.nyu.edu/~adamodar/pdfiles/papers/returnmeasures.pdf#page=7) descreve o ajuste para lucro operacional após impostos e uma base de capital no início do período. Não houve alteração numérica, troca por NOPAT nem otimização. A avaliação de [brapi](PSYCHE_BRAPI.md) e [BolsAI, Cedro e distribuição D−1](PSYCHE_DISTRIBUICAO.md) registra os limites técnicos e de uso.

## Método e oito cortes

A V1 usa sete indicadores de mesmo peso, percentil neutro 50 para ausências e seleção de até 20. Na V2, cada classe tem um universo por segunda-feira D, inclusive em feriados. Usam-se o último pregão anterior e documentos entregues **antes de D**. O fechamento de execução ocorre depois do sinal.

| Fator e peso | Ações | Manter | FIIs | Manter |
|---|---|---|---|---|
| Valor · 25% | EBIT operacional 12 meses / EV | ≥ P25 | Preço / VPA na unidade vigente | ≤ P75 |
| Qualidade · 25% | EBIT operacional 12 meses / capital investido | ≥ P25 | Caixa recorrente de quatro trimestres / PL mensal | ≥ P25 |
| Solidez · 25% | Dívida líquida / PL | ≤ P75 | (Ativo total − PL) / ativo total | ≤ P75 |
| DY · 25% | Dividendos e JCP regulares brutos por ação / preço | ≥ P25 | Rendimentos regulares brutos por cota / preço | ≥ P25 |

**[Ações](PSYCHE_ACOES.md).** Na DRE, EBIT = 3.03 + 3.04.01 + 3.04.02 com os sinais publicados. Na anual usa-se o exercício. Nas ITRs usa-se a DFP anterior + acumulado corrente − acumulado homólogo da mesma ITR, com escopo compatível. Dívida líquida = 2.01.04 + 2.02.01 − caixa 1.01.01 − aplicações 1.01.02. PL = 2.03 descontada a participação de não controladores no consolidado. EV = capitalização + dívida líquida. Capital investido = ativo − fornecedores − caixa − aplicações. Qualidade aproxima ROIC antes de impostos com saldo final, sem imputar alíquota ou calcular NOPAT. EBIT e dívida líquida podem ser negativos. EV, PL e capital investido precisam ser positivos. Segregam-se financeiras sem equivalência e unidades sem composição comprovada.

**[FIIs](PSYCHE_FIIS.md).** O ativo, PL e VPA vêm do mesmo mensal. O passivo inclui obrigações não financeiras. Exigem-se P/VP positivo e passivo/ativo em [0, 1). O VPA é dividido pelo fator de mudança da quantidade de cotas desde a competência. Somam-se quatro trimestres consecutivos, nas rubricas financeiras de aluguéis, manutenção, juros de títulos e aplicações e subtotal geral de receitas e despesas. Conferem-se subtotais a R$ 0,01. Excluem-se estoques, vendas, ajustes de valor justo e derivativos. O subtotal geral pode conter receitas ocasionais. Dos 13.149 pares sem bloqueio técnico, 12.897 têm componentes diretos e 252 admitem apuração por diferença documentada. Não se preenche trimestre ausente. Prazos nominais de 15 e 45 dias e pregões aproximam o vencimento dos mensais e trimestrais. O prazo nunca antecipa a entrega.

**Ordem da seleção**

1. Identificar por CNPJ histórico, ticker e ISIN, com preço positivo em reais. Ações exigem volume financeiro diário médio de dois meses acima de R$ 500 mil e capitalização acima de R$ 200 milhões. FIIs exigem média diária nos 120 dias civis acima de R$ 100 mil e PL acima de R$ 50 milhões. Os limites são estritos. A capitalização multiplica preço, quantidade integralizada, escala e ajustes de quantidade. Aplicar o preço da classe à quantidade total aproxima emissores com ON e PN.
2. Exigir quatro valores finitos, sem impedimento técnico, e DY positivo com origem. Rejeitar os vínculos repetidos por ticker e depois ISIN. Por CNPJ, fica o papel mais líquido, desempate por ticker e ISIN crescentes. Esse grupo de tamanho N é a base comum aos quatro fatores.
3. Ordenar cada fator em ordem crescente e interpolar linearmente na posição `(N − 1) × p`, contando de zero, para p de 25%, 50% e 75%. Aplicar os quatro cortes simultaneamente. Igualdade passa. A contagem de falhas por fator pode incluir o mesmo ativo várias vezes.
4. Classificar do pior ao melhor **na base N**, com posições de 1 a N e posição média em empates. Percentil = 100 × posição / N. Nota = média dos quatro percentis. Ordenar os aprovados pela soma exata das posições, decrescente, depois pelo ticker crescente. Arredondar para oito casas na saída. Escolher até 15, sem reposição de reprovados. A nota de corte da 15ª posição é nula quando faltam nomes.

## Cobertura da simulação

A unidade é um **par sinal e ticker**. O denominador já depende do cruzamento de preços, códigos e demonstrações do [painel de lacunas](LACUNAS.md). São 487 códigos e 348 CNPJs de ações e 509 códigos, 499 ISINs e 477 CNPJs de fundos. Faltam instrumentos sem vínculo ou sem arquivo recuperável, inclusive possíveis deslistados. A contagem inclui candidatos depois rejeitados, como 4.681 registros de 28 códigos com indícios de FIAGRO. Não se conhece a fração de todo o mercado coberta.

| Indicador disponível antes dos pisos | Ações · 68.685 | FIIs · 69.076 |
|---|---:|---:|
| Valor | 53.086 (77,29%) | 68.845 (99,67%) |
| Qualidade | 58.236 (84,79%) | 21.541 (31,18%) |
| Solidez | 55.140 (80,28%) | 69.072 (99,99%) |
| DY | 40.911 (59,56%) | 42.828 (62,00%) |
| Quatro simultâneos | 33.005 (48,05%) | 14.072 (20,37%) |
| Sem impedimento técnico | 31.098 (45,28%) | 13.149 (19,04%) |

Um campo numérico pode existir em uma linha impedida por outro motivo. O DY disponível inclui 92 zeros retrospectivos em ações e nenhum zero em FIIs. Sem DY numérico ficaram 27.774 pares de ações e 26.248 de fundos. Nos fundos, o diagnóstico separado do caixa encontra 31.281 janelas sem conciliação e 8.960 com trimestre vencido.

| Funil acumulado na ordem do classificador | Ações | FIIs | Ações em 21/12/26 | FIIs em 21/12/26 |
|---|---:|---:|---:|---:|
| Candidatos, identificados e com preço positivo | 68.685 | 69.076 | 295 | 269 |
| Após liquidez | 46.785 | 46.506 | 202 | 169 |
| Após porte | 39.065 | 45.716 | 181 | 164 |
| Válidos | 23.368 | 9.082 | 95 | 56 |
| DY positivo com origem, ticker e ISIN únicos | 23.283 | 9.082 | 95 | 56 |
| Base de emissores | 21.653 | 9.082 | 88 | 56 |
| Passaram nos quatro cortes | 8.017 | 3.203 | 35 | 18 |
| Selecionados | 3.900 | 3.052 | 15 | 15 |

Nos descartes anteriores à base, só se conta o primeiro motivo. Após os pisos, 10.375 pares de ações saíram por DY indisponível, 3.435 por financeira sem equivalência e 1.630 por outro papel do emissor. Entre os fundos, 17.859 saíram por caixa não reconciliado, 5.171 por trimestre vencido e 2.340 por direito sem evento identificado. Cada corte isolado eliminou 5.446 pares de ações e 2.297 de FIIs. O efeito conjunto foi de 13.636 e 5.879, respectivamente.

| Ano | Sinais | Ações · candidatos / base / aprovados / selecionados | FIIs · candidatos / base / aprovados / selecionados |
|---|---:|---:|---:|
| 2022 | 52 | 12.987 / 3.998 / 1.547 / 780 | 12.356 / 1.000 / 308 / 308 |
| 2023 | 52 | 14.424 / 4.327 / 1.646 / 780 | 13.413 / 1.515 / 570 / 570 |
| 2024 | 53 | 14.477 / 4.328 / 1.551 / 795 | 14.837 / 1.889 / 761 / 733 |
| 2025 | 52 | 13.607 / 4.641 / 1.690 / 780 | 14.860 / 2.143 / 693 / 681 |
| 2026 até 21/12 | 51 | 13.190 / 4.359 / 1.583 / 765 | 13.610 / 2.535 / 871 / 760 |

As ações preencheram 15 posições em todas as semanas. Os FIIs preencheram 15 em 93 semanas e menos em 167, com mediana 13 e mínimo de dois em 21/02, 25/04 e 09/05/2022. Em 16 semanas a base já continha menos de 15 FIIs antes dos quartis. Nenhuma seleção principal foi vazia. Houve ao menos um empate de nota entre aprovados em 249 datas de ações e 189 de FIIs.

| Cortes de 21/12/2026 arredondados para leitura | Valor | Qualidade | Solidez | DY | Nota da 15ª |
|---|---:|---:|---:|---:|---:|
| Ações | ≥ 10,5487% | ≥ 9,0694% | ≤ 0,805796 | ≥ 2,8666% | 67,89772727 |
| FIIs | ≤ 0,796555 | ≥ 6,5216% | ≤ 6,0870% | ≥ 12,3195% | 53,125 |

Em 21/12, cada fator eliminou 22 ações e 14 FIIs isoladamente. A aplicação conjunta retirou 53 e 38 da base. O painel apresenta esses oito cortes, a série e os empates, separados da nota da 15ª posição.

## O que explica a diferença do DY

Por instrumento e data-com em `[D − 12 meses, D)`, somam-se montantes brutos em reais por unidade. Cada parcela é dividida pelos multiplicadores de quantidade desde a própria data-com, inclusive, até o fechamento usado, exclusive. Divide-se a soma pelo preço desse fechamento. Uma parcela pode ser paga depois do sinal. Amortizações, devoluções de capital e extraordinários identificados ficam fora. Eventos de natureza incerta, duplicados ou sem ajuste confiável podem invalidar a janela. A classificação como regular é parcial. Uma única data-com é sinalizada nas ações e permanece no cenário principal, que admite distribuições anuais.

O cenário estrito substitui apenas a entrada do DY e reaplica todo o método, inclusive os quartis. Para ações exige duas datas-com. Nos FIIs exige vínculo exato de CNPJ e ISIN e arquivo atualizado até o último pregão. É uma análise de sensibilidade, ainda sujeita a revisões.

| Cenário nas 260 semanas | Base | Aprovados | Posições | Semanas abaixo de 15 | Sem seleção |
|---|---:|---:|---:|---:|---:|
| Ações principal | 21.653 | 8.017 | 3.900 | 0 | 0 |
| Ações estrito | 14.046 | 5.144 | 3.884 | 11 | 0 |
| FIIs principal | 9.082 | 3.203 | 3.052 | 167 | 0 |
| FIIs estrito | 8.383 | 2.947 | 2.841 | 198 | 1 |

**Comparação com a operação.** A [auditoria de prontidão](PSYCHE_PRONTIDAO.md) abrange 23 partições V1 de 31/08 a 28/12, com 22.005 linhas de ações e 12.675 de fundos. Há 16 datas comuns sem deslocar coletas para a segunda mais próxima. Dos 4.239 pares V2 de ações e 4.194 de FIIs, coincidem por data e ticker 4.206 e 4.027. Faltam chaves no lake para provar identidade por ISIN. As diferenças em liquidez, porte e DY cruzam isoladamente os pisos em 1, 8 e 16 ações e em 267, 13 e 21 FIIs. A V1 não fornece caixa trimestral e ativo total suficientes para reproduzir os fatores dos fundos. O confronto mede divergência de insumos, sem atribuir a diferença de classificação apenas à nova regra.

**Candidatos de 21/12.** Entre os 269 FIIs reconstruídos, o DY passa de 177 disponíveis para nove no teste estrito. Das 168 perdas, uma decorre só de vínculo, uma de ambos os requisitos e 166 apenas de atualização. Estes 166 incluem 20 indícios de FIAGRO, 70 linhas sem veto técnico, 52 dos 56 integrantes da base, os 18 aprovados e os 15 da seleção. A base estrita cai para quatro e nenhum passa nos quatro cortes. Em 07 e 14/12 a sensibilidade ainda selecionava nove e cinco. Nas 16 datas em comum, foram 486 perdas de DY em FIIs, 477 apenas por atualização.

O [diagnóstico de defasagem](psyche_defasagem.py) distingue a regravação do [arquivo por código](https://github.com/iorb07-ica/g20-dados/blob/3cc81410b036e1f8ae5420eecf5521eedbd767a4/scripts/proventos_br.mjs#L771-L822) de uma consulta bem-sucedida por instrumento. No cenário principal, um arquivo anterior pode ser aceito se todas as sessões posteriores estiverem presentes, com pelo menos duas observações e distribuição estável. Ainda pode faltar um direito do último pregão. Uma data antiga no arquivo tampouco prova que faltou pagamento.

### Verificações de casos

- **VGIR11**, 5º em 21/12, teve 12 parcelas conciliadas nos [avisos estruturados](psyche_avisos.py), a última com data-com de 10/12. O DY retrospectivo de 19,3544% coincide com o painel. Nenhum desses avisos estava no cache até o corte. A evidência de consulta integral é `sem_consulta` e o DY verificado continua nulo. Os IDs vieram da [lista de proventos](https://carteira3.com.br/fundos/VGIR11/proventos), com conferência no Fundos.NET. O [comunicado 1387147](https://fnet.bmfbovespa.com.br/fnet/publico/exibirDocumento?id=1387147) remete ao [aviso 1379870](https://fnet.bmfbovespa.com.br/fnet/publico/exibirDocumento?id=1379870). Contá-los como dois rendimentos duplicaria o evento.
- **Amostra dirigida de 18 documentos e 22 parcelas.** O [índice de protocolos](psyche_indice_avisos.py) verificou 17 primeiras versões e [CPSH11 V02](https://fnet.bmfbovespa.com.br/fnet/publico/visualizarProtocoloDocumentoCVM?idDocumento=1414271) de 16/12, com primeira entrega desconhecida. [ICNE11](https://fnet.bmfbovespa.com.br/fnet/publico/downloadDocumento?id=1415158) separa R$ 7,72205773 de rendimento de R$ 4,63902719 de amortização. A [entrega](https://fnet.bmfbovespa.com.br/fnet/publico/visualizarProtocoloDocumentoCVM?idDocumento=1415158) de 17/12 às 17h28 antecede o pagamento em 28/12. [BTSI11](https://fnet.bmfbovespa.com.br/fnet/publico/downloadDocumento?id=1417971) teve [entrega](https://fnet.bmfbovespa.com.br/fnet/publico/visualizarProtocoloDocumentoCVM?idDocumento=1417971) em 21/12 às 18h03. Os R$ 4,45 com pagamento em 30/12 ficam fora do sinal de 21/12. [HGLG11 e HGLG13](https://fnet.bmfbovespa.com.br/fnet/publico/downloadDocumento?id=1397199) e [MXRF11, MXRF13 e MXRF14](https://fnet.bmfbovespa.com.br/fnet/publico/downloadDocumento?id=1272055) exigem separação por ISIN.
- **Pesquisa de ausência.** Os 28 ZIPs de [entregas CVM](https://dados.cvm.gov.br/dataset/fi-doc-entrega) e o [arquivo de eventuais](https://dados.cvm.gov.br/dataset/fi-doc-eventual) de 2026 não localizaram nenhum dos 18 IDs, apesar de conterem outros documentos dos fundos. Sem um índice completo de avisos, a busca não prova zero. Registrar instrumento, janela, hora de consulta, páginas, status, versões, vínculo, contagem e hash. Distinguir `sem_consulta`, `indisponivel`, `vazia_valida` e `com_avisos`. Para confirmar zero ainda é preciso demonstrar que a janela e a natureza do evento estão cobertas.
- **BRFS3** teve 92 zeros confirmados posteriormente pelo [20-F](https://www.sec.gov/Archives/edgar/data/1122491/000129281424001448/brfform20f_2023.htm), marcados como retrospectivos e fora da base. Em FIIs, 154 evidências posteriores ficaram com DY nulo. No contrato de coleta, zero exige comprovação contemporânea e reprova no piso de DY.
- **PETR4** ainda mostra 80,03% em 28/11/2022 após excluir extraordinários identificados, sem teto para o indicador. **HBRE3** teve o aparente 95,53% em 23/11/2026 segregado pela natureza incerta. Os [casos de ações](PSYCHE_ACOES.md) documentam as parcelas. Nos [fundos](PSYCHE_FIIS.md), RDLI11 exigiu exclusões ligadas à venda de imóvel, CYLD11 ficou com distribuição incerta e BTWR11 precisou de controle de retificação.
- **VALE3** em 25/04/2022 exigiu escala de milhares na [DFP 112054](https://www.rad.cvm.gov.br/ENETCONSULTA/frmDownloadDocumento.aspx?CodigoInstituicao=1&NumeroSequencialDocumento=112054). A capitalização correta no critério é cerca de R$ 413 bilhões. Ficaram 9.354 pares sem escala resolvida no universo. **KEPL3** mudou de 1 para 3 em 06/05/2022. **NCHB11** mudou de 1 para 9 em 19/01/2024 e tornou-se FYTO11 em 17/03/2025. Conferir preço, quantidade, VPA e parcelas na mesma unidade evita contar o desdobramento duas vezes.

## Versões conhecidas por data

A referência econômica, a entrega do protocolo, a divulgação pública e a captura local são instantes distintos. Os testes abaixo seguem o conteúdo anterior, entre versões e depois. Uma entrega no próprio corte ainda fica fora. A recuperação pontual preserva diferenças perdidas nos consolidados, sem demonstrar o que estava acessível para cada emissor da simulação.

| Documento | Antes | Entre | Depois | Resultado |
|---|---|---|---|---|
| Energisa ITR 3T24 | 04/11/24, ainda 2T | 11/11 e 14/11, [142693](https://www.rad.cvm.gov.br/ENETCONSULTA/frmDownloadDocumento.aspx?CodigoInstituicao=1&NumeroSequencialDocumento=142693) de 07/11 | 18/11, [143317](https://www.rad.cvm.gov.br/ENETCONSULTA/frmDownloadDocumento.aspx?CodigoInstituicao=1&NumeroSequencialDocumento=143317) de 14/11 | Texto e hash mudaram. EBIT 12m e PL iguais entre as versões do 3T. |
| BRCR11 mensal de julho/26 | 13/08/26, ausente | 15/08, 1294433 | 01/09, 1304875 | VPA de 81,008213 para 80,710453. |
| HGLG11 trimestral 2T21 | 10/08/21, ausente | 12/08, 202715 | 18/08, 207111 | Mudou o rendimento declarado acumulado. Não serve como caixa trimestral nem como rendimento por cota. |

Nos [testes de entrega dos FIIs](PSYCHE_ENTREGAS.md), foram examinados 13 XMLs de seis sequências, quatro resolvidas, incluindo mais duas de BRCR11. Os consolidados guardaram apenas V02 nesses quatro pares. TORD11 e DVFF11 ficaram segregados por conflitos de numeração ou conteúdo. Ver [evidência por protocolo](resultados/psyche_entregas.json) e [teste da ITR](PSYCHE_ACOES.md). Não se estendeu a recuperação desses casos a todos os mensais, trimestrais e ITRs.

## Execução, curvas e uso do painel

Pelo [simulador](retornos.py), o sinal de segunda entra no fechamento do **primeiro pregão estritamente posterior** e sai no fechamento equivalente do sinal seguinte. O sinal de 03/01/2022 mede 04/01 a 11/01. O de 14/12/2026 mede 15/12 a 22/12. O de 21/12 identifica a nova carteira e ainda não tem retorno. Não se usou o fechamento de execução para classificar o próprio sinal.

Para cada posição, `r = (preço de saída / preço de entrada) × produto dos fatores de quantidade − 1`. Entram os eventos com data-com desde a entrada, inclusive, até a saída, exclusive. A classe rende a média das posições efetivamente escolhidas, com pesos iguais a cada semana. Trata-se de **variação por preço**, sem proventos em dinheiro, custos, impostos ou restrições de lote. Os proventos do DY são informação para o ranking. Não se somam à curva.

- **Ações** têm 259 de 259 intervalos completos. **FIIs** têm 253. Os seis intervalos interrompidos começam nos sinais de 03/10/22 (MBRF11), 10/10/22 (BMLC11 e MBRF11), 25/12/23 e 01/01/24 (EXES11), 07 e 14/12/26 (OUJP11).
- Sem preço, continuidade ou ajuste validado de qualquer posição, o intervalo fica nulo. Seleção vazia também não rende zero. O gráfico reinicia a base no próximo trecho válido e não calcula desempenho contínuo atravessando lacunas. Uma seleção de 12 com 12 posições verificadas é válida.
- BOVA11, XFIX11 e IVVB11 são preços de ETFs em reais. Não reproduzem necessariamente os índices. O CDI usa `produto(1 + taxa diária / 100) − 1` do início inclusive ao fim exclusive, inclusive a taxa de 21/12 até a execução em 22/12. As quatro referências cobrem 259 intervalos.
- No [painel](../../docs/assets/psyche/psyche15.js), a carteira mista retoma 50% por classe semanalmente, comparada à média das duas referências. A híbrida distribui os pesos **iniciais** entre ações, FIIs, CDI e IVVB11, deixa os blocos evoluírem e compara com CDI. Uma lacuna em bloco com peso positivo interrompe o trecho. O planejador de aportes trimestrais é separado da curva, que não simula novos aportes.
- As sete abas são Sobre a Psyche, Comece aqui, Radar Semanal, Carteira Híbrida, Modelos ML, Top 15 e Indicadores. Os recortes de 4, 13, 26, 52 ou 104 semanas e a série inteira terminam no sinal escolhido. Selecionar a origem antes de comparar funil, cobertura, ranking, movimentações, ficha e CSV. **ML em sombra** não altera pesos ou seleção. Não há previsões realizadas da V2. Somente previsões arquivadas antes da realização, com saída em unidade comparável, poderão ser avaliadas. Não alimentar treino com esta simulação.

## Fontes e direitos de uso

| Fonte e finalidade | Condição encontrada e limite |
|---|---|
| CVM [DFP](https://dados.cvm.gov.br/dataset/cia_aberta-doc-dfp), [ITR](https://dados.cvm.gov.br/dataset/cia_aberta-doc-itr), [FRE](https://dados.cvm.gov.br/dataset/cia_aberta-doc-fre), [FCA](https://dados.cvm.gov.br/dataset/cia_aberta-doc-fca), [mensais](https://dados.cvm.gov.br/dataset/fii-doc-inf_mensal), [trimestrais](https://dados.cvm.gov.br/dataset/fii-doc-inf_trimestral), entregas e eventuais | Arquivos públicos do portal de dados abertos, com indicação de [ODbL](https://opendatacommons.org/licenses/odbl/1-0/). Manter atribuição, origem, revisão e hash. Conferir condições aplicáveis à base derivada e às outras fontes antes de distribuí-la. |
| ENET, Fundos.NET, documentos de RI e SEC | Conferência dirigida de conteúdo, versões e natureza dos eventos. Não se demonstrou licença geral para redistribuir anexos ou consultar o gerenciador em massa. Não automatizar consultas protegidas. |
| [B3 COTAHIST](https://www.b3.com.br/pt_br/market-data-e-indices/servicos-de-dados/market-data/historico/mercado-a-vista/cotacoes-historicas/), preços, volumes, direitos e calendário | Leitura exclusiva de [arquivos locais](B3.md). A página restringe coleta automatizada. Exigir canal autorizado para atualização, calendário, uso e [distribuição](https://b3.com.br/pt_br/market-data-e-indices/servicos-de-dados/market-data/distribuidores/perguntas-frequentes/) antes de operar. |
| [G20 Dados na revisão congelada](https://github.com/iorb07-ica/g20-dados/tree/3cc81410b036e1f8ae5420eecf5521eedbd767a4), [proventos](PROVENTOS.md) e eventos de capital | Arquivo público com diversas origens, substituições e inferências. Sem prova de completude por sinal ou autorização de redistribuição da combinação. |
| [BCB, SGS 12](https://api.bcb.gov.br/dados/serie/bcdata.sgs.12/dados?formato=json&dataInicial=01/12/2026&dataFinal=21/12/2026) | Série diária pública, usada no cache local com atribuição ao Banco Central. A consulta não resolve os direitos das séries de bolsa. |

Os acessos públicos pesquisados não garantem disponibilidade futura, cota de requisições, frequência de atualização ou autorização dos agregados. Preservar originais, fichas e diagnósticos individualizados em área privada. Os indicadores de autorização no manifesto são declarações que exigem evidência externa.

## Aceite e operação

No [ensaio semanal da CVM](PSYCHE_CVM_SEMANAL.md) para 28/12, executado após o corte, 12 arquivos somaram 166,3 MB. Houve dados simultâneos de qualidade e solidez para 227 de 295 CNPJs de ações e 352 de 1.103 de fundos. Nenhum tinha os quatro fatores completos só com a CVM. Esses denominadores são contábeis e incluem emissores sem prova de negociação. Não se somam ao funil de candidatos nem constituem uma coleta do Top 15.

| Item | Evidência | Estado |
|---|---|---|
| 1 e 2 · fatores, elegibilidade, cortes e ranking | [Verificação independente](psyche_verificar.py) de 520 conjuntos por data e classe, 6.952 posições, hashes de entrada, fórmulas a partir dos painéis, filtros, empates e sensibilidade | Conferido localmente. Não audita de novo cada rubrica e parcela original. |
| 3 · histórico e ML | 260 sinais, 259 janelas, 6 interrupções nos fundos, origens separadas | Simulação validada quanto ao calendário. Sem desempenho observado V2. |
| 4 a 6 · interface, cortes, funil e cobertura | [Teste local no Chrome](../../scripts/check_psyche15_browser.py) em 1.440, 390 e 320 px, sete abas, 45 CSVs e 63 capturas, sem erros de console ou transbordamento | Prévia local. Fichas completas ficam privadas. |
| 7 · CI, ensaio, integridade e dois sites | [Testes de CI](../../.github/workflows/tests.yml), [diagnóstico V1](../../scripts/psyche15_readiness.py), [ensaio CVM](PSYCHE_CVM_SEMANAL.md), [healthcheck](../../scripts/healthcheck_data.py) e [verificação de publicação](../../scripts/dashboard_release.py) | Diagnóstico disponível. Não existe alimentação integral V2 ou publicação V2 nos dois sites. |
| 8 · versões originais | ITR, mensal e trimestral testados antes, entre e depois das entregas, inclusive ausência e conflito | Prova parcial por documento. Não há certificação de todo o universo. |
| 9 · acréscimo sem alterar V1 | [Dois ciclos sintéticos](../../tests/test_psyche15.py) de 15 ações e 12 FIIs, depois 15 e zero, reexecução idempotente, arquivos V1 preservados, falhas de fonte, marcador e divergência em um espelho. CSV conferido contra JSON no navegador | Contrato exercitado em ambiente isolado, sem converter os exemplos em observações. |

O [armazenamento](../../src/psyche15_store.py) usa esquema 2 e versão `PSYCHE_15_V2`. O SHA-256 do código do classificador identifica o método. O SHA-256 da entrada canônica identifica cada classe e data. Em `psyche15/`, `simulacao.json` e `retornos.json` pertencem à origem `SIMULACAO_RETROSPECTIVA`. `coletas.json` começa com zero datas na origem `COLETA_V2` e admite `observados.json` somente com curvas compatíveis. O arquivo de retorno identifica a seleção por hash. Uma versão incompatível exige pasta isolada e revisão, sem sobrescrever a anterior.

O [ponto de entrada](../../main.py) V2 consome `manifesto.json`, `acoes.json` e `fiis.json` privados para o dia real, com fonte, quantidade, status, hash, declaração de janela verificada, preços e autorização. O [arquivo protegido](../../RAW_ARCHIVE.md) guarda os insumos por execução antes da classificação. Validar evidências, vigência, negócios, protocolos, rubricas e fatores. Fonte ausente, vazia, inteiramente incompleta ou inconsistente deve gerar erro, sem acrescentar sinal. Uma classe comprovada pode ter zero aprovados. A mesma data com os mesmos hashes não cria nova observação. Data retroativa ou revisão conflitante é recusada.

### Reprodução

Na raiz do projeto, usar Python 3.11 com [dependências](../../requirements.txt), Node para os testes JavaScript e Chrome com Selenium para interface. O repositório sozinho permite testes portáteis. A reprodução histórica requer os caches autorizados de [negociação](B3.md), [ações](ACOES.md), [fundos](PSYCHE_FIIS.md), [lacunas](LACUNAS.md), proventos, SGS e documentos. Manter a revisão original e executar a reconstrução somente em uma cópia isolada. Os comandos abaixo não disparam coleta de produção.

**Conferir o que já existe**, com os painéis, ZIPs e arquivos privados presentes. O primeiro teste cobre também os cenários sintéticos com OpenSSL disponível. O diagnóstico semanal verifica a data mínima do recorte auditado.

```sh
python -m pytest -q tests/
python scripts/healthcheck_data.py --read-only
python scripts/psyche15_readiness.py --weekly --minimum-date 2026-12-28
python scripts/psyche15_readiness.py --compare .radar-cache/psyche15
python -m research.radar.psyche_verificar
python -m research.radar.psyche_defasagem --ativo VGIR11
python -m research.radar.psyche_indice_avisos
python -c "from src.psyche15_store import health; print(health('.radar-cache/psyche15/preview/data'))"
```

**Regenerar somente os derivados privados**, na ordem abaixo. As etapas de entregas e avisos dependem do cache de protocolos e XMLs e são verificações documentais separadas da classificação. Não se deve fornecer `docs/data` como destino do backfill.

```sh
python -m research.radar.psyche_acoes
python -m research.radar.psyche_fiis
python -m research.radar.psyche_backfill
python -m research.radar.psyche_verificar
python -m research.radar.psyche_entregas
python -m research.radar.psyche_avisos
python scripts/preview_psyche15.py
python scripts/check_psyche15_browser.py
```

Os CSVs de totais, diagnósticos pré-score, fichas e `hashes.json` ficam em `.radar-cache/psyche15/auditoria/`. O pacote da prévia fica em `.radar-cache/psyche15/preview/data/psyche15/`. Na rodada conferida, os três JSONs somam aproximadamente 1,46 MB. Os 28 ZIPs de entregas, sozinhos, ocupam 1,39 GB. Manter o processamento histórico fora do fluxo semanal. Para examinar o ensaio contábil com acesso à rede, consultar o [adaptador CVM](psyche_cvm_semanal.py) e o [ensaio semanal](PSYCHE_CVM_SEMANAL.md). O comando `python -m research.radar.psyche_cvm_semanal --dry-run --data 2026-12-28` consulta arquivos que podem ser revisados posteriormente. Ele não fornece preços, liquidez ou eventos completos.

**Teste negativo de produção.** Ambos os comandos devem falhar na prévia sem coletas. A validação de simulação no bloco anterior deve passar.

```sh
python scripts/healthcheck_data.py --read-only --psyche15 .radar-cache/psyche15/preview/data
python scripts/dashboard_release.py --data-dir .radar-cache/psyche15/preview/data --psyche15 validate --minimum-date 2026-12-28
```

### Contrato de entrada da próxima coleta

A [ingestão V2](../../src/psyche15_store.py) lê `manifesto.json`, `acoes.json` e `fiis.json` em área privada. O [exemplo de integração](../../tests/test_psyche15.py) gera as três entradas sintéticas e os originais de teste. Cada original referenciado deve existir em `originais/<sha256>`, com esse hash em bytes. O coletor confere os bytes, rejeita links simbólicos e arquiva as respostas únicas por classe com o manifesto e o universo pré-filtro cifrados. O hash de um extrato normalizado é calculado à parte sobre JSON canônico. O fornecedor continua responsável por demonstrar a origem e a completude dos originais e a extração fiel de cada rubrica. A mera correspondência de um hash não prova essas propriedades.

- [Documentos](../../src/psyche15_documents.py) exigem protocolos, versões positivas, emissores e datas. Reconciliar a DFP anual ou a DFP e a ITR com acumulado homólogo e mesmo escopo. Para os fundos, conferir o mensal e quatro trimestres sucessivos, com o mesmo ISIN e o mesmo CNPJ, e refazer as pontes de caixa. Uma competência vencida impede a coleta quando a linha se apresenta como completa. A vigência civil segue a convenção do diagnóstico. Exceções de calendário e de exercício dependem de validação.
- [Mercado](../../src/psyche15_market.py) exige lista de fechamentos em fuso conhecido, ausência de sessões duplicadas e janela completa por instrumento até o último pregão anterior. O controle de intervalo máximo de sete dias detecta defasagem grosseira. A fonte tem de fornecer o calendário oficial, inclusive feriados e interrupções. Usar valores financeiros em reais, preço nominal por unidade e número de negócios inteiro. A média usa sessões com negociação na janela aberta à esquerda e fechada no último pregão, com dois meses para ações ou 120 dias para FIIs. Uma sessão sem negócio precisa estar explicitamente identificada. A validação da identidade inclui o dígito do ISIN. Havendo mudança de vínculo sem ponte verificada para a mesma unidade, segregar a observação.
- A consulta completa deve ser bem-sucedida após o fechamento e até o instante do sinal. Cada parcela tem direito canônico, protocolo, versão, data-com, situação e datas de publicação e captura. Recalcular o valor bruto por unidade vigente. Rejeitar revisões fora de ordem, misturas de ISIN, natureza desconhecida e divergência de caixa. Somente a última versão comprovada de cada direito pode entrar. O zero exige confirmação específica e correspondência exata de sinal entre caixa e DY. Ajustar separadamente VPA ou quantidade de ações, capitalização e cada parcela de caixa. Os [testes sintéticos](../../tests/test_psyche15_market.py) incluem fatores de 10, 37 e 150 e a fronteira da data-com. Esses testes não são evidência de um evento histórico específico.
- O [verificador de lançamento](../../scripts/dashboard_release.py) bloqueia pacote V2 no caminho de publicação da V1 e exige coleta efetiva no caminho V2. Resultados de ensaio, ainda que todos os testes matemáticos passem, permanecem fora dos dois sites.

### Condições para ativação e reversão

1. Manter o [fluxo V1](../../.github/workflows/run_screener.yml) e seu diagnóstico independente. O êxito de `psyche15_readiness` significa que a inspeção rodou. Os campos `pronto` e `publicavel` seguem falsos.
2. Antes de qualquer mudança, obter autorização das fontes e fechar o universo por data, calendário, escala, versões contemporâneas e consulta completa de eventos por instrumento. Reconciliar os quatro fatores, cada divergência de piso e as posições contra os insumos congelados. Tratar indisponibilidade como falha de aquisição. Não exigir 15 nomes como prova de sucesso.
3. Com fornecedor validado, testar em paralelo, fora do diretório público, `python main.py --psyche15 ORIGEM_PRIVADA --dashboard DADOS_DE_ENSAIO --arquivo COFRE_PRIVADO`. Os três caminhos são distintos. Verificar o certificado de arquivo, o par de classes, identificação da execução, integridade e data mínima real. Repetir o teste de idempotência. Não há adaptador semanal completo que produza esse manifesto hoje.
4. Após demonstrar todos os critérios de aceite, validar um pacote privado de homologação, preparar `publication.json` com commit, data e hashes e conferir nos dois endereços o mesmo marcador e conteúdo, além dos CSVs exportados. As provas locais usam espelhos simulados. Nenhum deploy da V2 foi feito.
5. **Reversão.** Hoje basta manter a V1 e deixar a prévia fora dos sites. Se houver ativação futura, suspender somente o caminho V2, restaurar o último pacote V1 íntegro com seu marcador e coletas posteriores preservadas, validar os dois endereços e registrar a divergência. Não apagar originais, sobrescrever sinais, reaproveitar o marcador V2 ou restaurar uma cópia antiga por cima de dados recentes.
