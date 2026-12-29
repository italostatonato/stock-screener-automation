# Psyche 15 · avaliação da brapi para ações e FIIs

**Decisão em 29/12/2026 — manter a brapi como candidata a conferência privada.** O plano Pro seria o primeiro com profundidade nominal para estudar as duas classes. Ainda faltam evidência de versões conhecidas no sinal, calendário e liquidez comparável, caixa financeiro trimestral dos FIIs e autorização para o formato de publicação do Radar. Não há data inicial certificada para reproduzir os quatro fatores por esta fonte em nenhuma classe.

Foi feita uma consulta de demonstração permitida para FIIs. Para ações, foram reutilizados os resultados já arquivados. Não houve cadastro, contratação, uso de chaves, ingestão na carteira ou publicação. Os planos pagos e os arquivos completos foram avaliados pela documentação.

## O risco específico do DY

A [documentação de dividendos de FIIs](https://brapi.dev/docs/fiis/dividendos) informa que, quando faltam as datas reais, **`lastDatePrior` (data-com) e `paymentDate` (pagamento) podem receber a data de referência do informe mensal**. A origem é indicada em `remarks`. O próprio exemplo traz a marca `backfilled from FiiMonthlyReports`. Duas datas preenchidas podem, portanto, representar uma só competência contábil. Atribuir o direito ao primeiro dia desse mês pode antecipar o evento para um sinal anterior à divulgação.

Para os [FIIs](PSYCHE_FIIS.md) e as [ações](PSYCHE_ACOES.md), a janela usa datas-com em `[D − 12 meses, D)`, com D igual ao dia do sinal. Os [proventos em dinheiro de ações](https://brapi.dev/docs/acoes/dividendos) e os de FIIs são filtrados pela API **por pagamento**. Um filtro que termine em D pode perder direitos anteriores pagos depois. Um pagamento no intervalo pode corresponder a um direito mais antigo. Na consulta de FIIs, a omissão de `endDate` permite pagamentos futuros anunciados. Isso tampouco garante que os eventos já estivessem públicos no sinal histórico.

| Informação | Controle necessário antes de aceitar uma parcela |
|---|---|
| Datas e divulgação | Segregar substituições indicadas em `remarks`, datas desconhecidas e conflitos. Procurar documento original e protocolo por versão. Não inferir disponibilidade pública de aprovação, competência ou data de captura posterior. |
| Identidade e completude | Conferir CNPJ, ISIN e ticker vigentes, natureza e multiplicidade. Revisar `verified=false` e ISIN ausente. Mesmo `verified=true` não documenta o instante em que a versão se tornou pública nem a integralidade da busca. Lista vazia, ativo desconhecido e zero comprovado são estados distintos. |
| Valor e unidade | Conferir `rawRate` na unidade da época, reconciliar bruto e classe, dividir pelos fatores aplicáveis até o fechamento anterior a D. Evitar reaplicar o fator a `rate` já ajustado. Ações aceitam dividendos e JCP regulares. FIIs aceitam rendimentos regulares. Excluir amortizações e extraordinários identificados e bloquear natureza incerta. |
| Eventos de capital | A rota de rendimentos de FIIs não fornece o histórico completo de mudanças de quantidade. A documentação remete a `dividendsData.stockDividends` e `subscriptions` em `/api/quote/{tickers}?dividends=true`. Subscrições exigem tratamento próprio. Conferir sucessores e datas efetivas antes de unir séries. |

### Uma consulta pública de FIIs

O [ambiente de demonstração](https://brapi.dev/docs/fiis) permite MXRF11 e HGLG11 sem token. Fizemos **um GET** ao [endpoint de dividendos com os dois fundos](https://brapi.dev/api/v2/fii/dividends?symbols=HGLG11%2CMXRF11&startDate=2016-09-01&endDate=2026-12-21), com pagamentos de 01/09/2016 a 21/12/2026. HTTP 200, campo `requestedAt` igual a `2026-12-29T14:17:38.583Z`, 65.693 bytes e SHA-256 do conteúdo da resposta `a0d9ebb8b582c3eb19e427f9a46dd6cdb78452cb87dde4dd603e9fd16fcbd18f`. A conferência foi em memória. Não foram guardados eventos individuais. Metadados dinâmicos e revisões podem mudar o hash em nova chamada.

| Medida na resposta | HGLG11 | MXRF11 |
|---|---:|---:|
| Rendimentos | 124 | 117 |
| Primeiro pagamento retornado | 15/09/2016 | 15/05/2017 |
| Último pagamento retornado | 14/12/2026 | 14/12/2026 |
| Aprovação nula | 58 (46,77%) | 52 (44,44%) |
| ISIN nulo | 7 | 1 |
| `verified=false` | 7 | 1 |
| Sem data-com, pagamento ou `rawRate` | 0 | 0 |
| Marca de preenchimento por informe mensal em `remarks` | 0 | 0 |

As 241 linhas vieram como rendimento. Nenhuma tinha a mesma data civil para direito e pagamento. O risco de substituição é **documentado, sem ocorrência identificada nessa amostra**. Nos pagamentos de 21/12/2025 até o fim da consulta, cada FII trouxe 12 parcelas. As 24 tinham ISIN e `verified=true` e as 24 estavam sem `approvedOn`. Não há prova de 12 meses integralmente conhecidos em 21/12/2026. As primeiras datas da tabela são os primeiros pagamentos retornados para os parâmetros usados, sem inferir a estreia dos fundos ou a primeira semana utilizável.

### Controle de ações já executado

O [ensaio anterior](eventos.py) comparou a soma dos valores `rate` no ano móvel por data-com, com aprovação anterior a D, dividida pelo preço da própria coleta, com o DY observado no Fundamentus arredondado a quatro casas. Os [agregados e hashes](resultados/eventos.csv) mostram igualdade em 0/25 cortes de PETR4, 25/25 de MGLU3, 2/25 de ITUB4 e 11/25 de VALE3. Foram **38 coincidências em 100 pares**. O ensaio usou a rota original, sem reconciliação completa de eventos, versões e bruto histórico. Mede a diferença para a V1 nesse teste, sem validar o DY da V2 ou atribuir o erro a uma fonte. A [rota de ações atual](https://brapi.dev/docs/acoes/dividendos) diferencia classes e admite histórico de alguns códigos sem cotação atual. Ainda falta medir a cobertura de encerrados e mudanças de código no universo reconstruído.

## O que seria possível calcular

| Classe e fator | Insumos indicados pela documentação | Avaliação para a V2 |
|---|---|---|
| Ações · valor | [DRE](https://brapi.dev/docs/acoes/dre), [balanço](https://brapi.dev/docs/acoes/balanco-patrimonial), [ações por espécie](https://brapi.dev/docs/acoes/acoes-por-especie) e [preços](https://brapi.dev/docs/acoes/historico) | Reconciliar `grossProfit`, `salesExpenses` e `sellingGeneralAdministrative` com 3.03, 3.04.01 e 3.04.02 e respectivos sinais antes de montar EBIT 12m / (capitalização + dívida líquida). `cleanEbit` inclui itens não recorrentes. As contagens são trimestrais desde 2020 e anuais antes, sem ajustes posteriores. Confirmar escala, data de entrega e quantidade integralizada. |
| Ações · qualidade | DRE e balanço | EBIT 12m / (ativo − fornecedores − caixa − aplicações). Candidatos a conferir são `totalAssets`, `providers`, `cash` e `shortTermInvestments`. A DRE entrega trimestres isolados. A soma de quatro só equivale ao período móvel se escopo, versões e rubricas coincidirem com a conta DFP + ITR corrente − ITR homóloga. |
| Ações · solidez | Balanço | Conferir empréstimos e financiamentos de curto e longo prazo, menos caixa e aplicações, sobre PL dos controladores. Evitar somar de novo as debêntures e os arrendamentos já incluídos. `controllerShareholdersEquity` é candidato no consolidado. |
| Ações · DY | [Dividendos e eventos](https://brapi.dev/docs/acoes/dividendos) | `includeRaw=true` no Pro permite valor histórico. Falta resolver a janela de direito e divulgação, a regularidade e as revisões por instrumento. |
| FIIs · valor | [Mensais](https://brapi.dev/docs/fiis/relatorios) e [indicadores históricos](https://brapi.dev/docs/fiis/indicadores-historico) | Preço da última sessão anterior a D / VPA convertido à mesma unidade. A série mensal desde setembro de 2016 usa preço no fim do mês e escala atual de cotas. Não substituir o preço do sinal por esse fechamento. |
| FIIs · qualidade | [Demonstrações auditadas](https://brapi.dev/docs/fiis/financeiros) e [rotas de FIIs](https://brapi.dev/docs/fiis) | Não foi encontrada a decomposição financeira reconciliável dos quatro trimestres consecutivos exigidos para caixa recorrente / PL. Demonstrações anuais, saldos mensais, carteira trimestral e proventos não resolvem essa lacuna. Manter [informes trimestrais originais da CVM](https://dados.cvm.gov.br/dataset/fii-doc-inf_trimestral). |
| FIIs · solidez | Relatório mensal, `totalAssets` e `equity` | (Ativo − PL) / ativo é derivável se ambos vierem da mesma versão válida e a identidade estiver conciliada. A consulta padrão privilegia a versão mais recente. Solicitar `allVersions=true` e localizar a entrega de cada versão. |
| FIIs · DY | [Rendimentos](https://brapi.dev/docs/fiis/dividendos) | O `dividendYield12m` mensal usa pagamentos e preço de fim de mês. Para o ranking é necessária a reconstrução por direito e preço anterior ao sinal, com as restrições acima. |

**Risco temporal das ações.** No balanço e na DRE a documentação distingue o encerramento do período da primeira entrega (`filingDate`) e admite valores de uma reapresentação posterior nessa mesma linha. Filtrar apenas `filingDate < D` pode introduzir informação futura. Confirmar o conteúdo de cada versão no ENET/CVM e as [entregas e reapresentações de FIIs](https://dados.cvm.gov.br/dataset/fi-doc-entrega). Uma revisão recuperada hoje não deve herdar a primeira data de entrega.

**Universo, preço e liquidez.** [Preços diários](https://brapi.dev/docs/acoes/historico) com `includeRaw=true` podem trazer `rawClose` nulo. `adjustedClose` considera proventos e não serve para a curva da V2 por preço. Não foi comprovada a equivalência de `volume` do histórico ao volume financeiro efetivamente negociado em reais. Multiplicar o fechamento pela quantidade ignora os preços intradiários. Verificar as médias de dois meses e 120 dias civis, pregões sem negócios, instrumentos encerrados, classes e códigos vigentes antes de aplicar os pisos.

## Planos, operação e autorização

Valores publicados na [página comercial](https://brapi.dev/pricing) em 29/12/2026. A coluna mensal usa a cobrança mensal, sem converter a anuidade em parcelas fictícias. Os prazos são a oferta nominal, sem garantia de cobertura por ativo.

| Plano | Mensal | Anual total | Requisições/mês | Simultâneas | Ações por chamada | Limite relevante |
|---|---:|---:|---:|---:|---:|---|
| Gratuito | R$ 0 | — | 1.000 | 1 | 1 | Até três meses de histórico. A demonstração sem token é separada. |
| Startup | R$ 119,99 | R$ 1.199,90 | 150.000 | 4 | 10 | Até um ano de preços e proventos, balanço e DRE anuais dos últimos cinco anos. |
| Pro | R$ 139,99 | R$ 1.399,90 | 500.000 | 16 | 20 | Mais de dez anos de preços e eventos, FIIs detalhados, balanço e DRE anuais e trimestrais anunciados desde 2009. |
| Business | R$ 1.399,99 | R$ 13.999,90 | 10.000.000 | 32 | 100 | Mais capacidade, sem prova de resolver as restrições metodológicas ou de redistribuição. |

A [documentação específica dos FIIs](https://brapi.dev/docs/fiis) limita `symbols` a 20 códigos. A página de planos indica 20 consultas por minuto por IP na demonstração pública. As contas normais têm cota mensal e limite de concorrência. Tratar HTTP 429, erro de rede, ticker desconhecido, lista incompleta ou mudança de esquema como falha de aquisição. Na escala de 295 candidatos de ações e 269 de fundos de 21/12, uma passagem por uma rota de cada classe em lotes de 20 custaria no mínimo 15 + 14 chamadas, antes de paginação, reconciliação, rejeições e demais rotas.

Os [arquivos completos](https://brapi.dev/docs/arquivos-completos) constam para Pro **anual** e Business. São três CSVs gzip diários com preços, proventos em dinheiro e eventos em ações. A lista informa hash SHA-256. A geração de link consome uma requisição e há limite de 20 links por arquivo a cada 24 horas. O lote pode reduzir o custo da reconstrução, mas não preserva por si só o que constava em cada segunda histórica. Para eventual ensaio autorizado, registrar horário, URL sem credenciais, hash, versão, cobertura por ativo e divergências contra os originais. Usar chave apenas no servidor.

A [FAQ sobre uso comercial](https://brapi.dev/faq/posso-usar-a-brapi-para-construir-um-app-comercial-ou-para-minha-empresa) admite integração a produtos sob as condições do plano e das fontes. Os [termos, seções 2 a 4](https://brapi.dev/legal/terms-of-use), restringem redistribuição, sublicenciamento, revenda e espelhamento público da API. Há exceções nos limites de acordo escrito com parceiros. Não foi identificada licença aberta ou permissão expressa para o conjunto específico de fichas, JSONs e CSVs públicos do Radar. A assinatura paga, por si só, não comprova esse direito.

**Antes de ativar**, obter confirmação escrita sobre retenção de históricos e versões, uso acadêmico, exibição de métricas derivadas e exportação nos dois sites. Confirmar eventuais direitos adicionais das fontes. Testar amostra independente de reestruturações, encerramentos e original versus retificação. Manter as coletas observadas separadas e não publicar uma janela sem confirmação de identidade, entrega, natureza e preço. Não foi atribuída à brapi nenhuma semana de histórico observado.
