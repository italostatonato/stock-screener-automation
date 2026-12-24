# Até onde é possível estender o Radar Semanal?

**Atualização de 24/12/2026** · A [publicação e auditoria](PUBLICACAO.md) descreve a etapa posterior aprovada. O site distingue as classificações retrospectivas dos recálculos de coletas. A análise de viabilidade abaixo registra a decisão anterior e continua válida para a substituição de fornecedores e o uso em backtest.

**Resultado mais recente · [quem ficou sem DY e quanto foi recuperado](LACUNAS.md).** Com os filtros e o score atuais, a simulação retrospectiva preenche vinte posições sem interrupção desde 06/11/2017 nos fundos e 23/08/2021 nas ações até 21/12/2026. Com verificações adicionais, o maior intervalo comum vai de 04/10/2021 a 07/12/2026. Persistem lacunas, revisões posteriores e direitos de uso pendentes. Ver o [piloto de proventos](PROVENTOS.md) e as evidências [da B3](PROV_B3.md), [dos emissores](PROV_RI.md) e [do Fundos.NET](FNET.md).

O [levantamento anterior dos indicadores](INDICADORES.md) mede disponibilidade antes da incorporação desses eventos, sem exigir paridade de posições. A análise a seguir trata da questão separada de preservar integralmente a série anterior.

**Decisão de 23/12/2026 · manter a coleta atual e usar CVM e SGS como complementos de validação.** Não há data aprovada para refazer integralmente o método atual com fontes públicas independentes, em nenhuma das classes. O impedimento persiste em 21/12/2026. Nas ações, o universo e os proventos por classe são decisivos. Nos FIIs, o DY patrimonial, a defasagem dos informes e as taxas contratuais mudam a classificação. A autorização de automação de preços também precisa ser resolvida.

A proposta parte de [ea33cfd](https://github.com/italostatonato/stock-screener-automation/tree/ea33cfd840294cbc4ba5fa20223d286eff169e4f). A coleta, o código de produção, os dados oficiais, o Pages e a réplica permanecem intactos. O recálculo integral por ativo e os experimentos ficam em diretório local ignorado. Os resultados versionados são estatísticas e manifestos de pesquisa.

[Critérios prévios](CRITERIOS.md) · [dicionário e matriz](MATRIZ.md) · [ações](ACOES.md) · [fundos](FIIS.md) · [mercado e eventos](B3.md) · [reproduzir e reverter](OPERACAO.md)

## Datas que podem ser defendidas

| Evidência | Ações | FIIs | Interpretação |
|---|---|---|---|
| Carteira registrada | 17/06/26 com 19, 18/06 com 20 | 17/06/26 com 2, 18/06 com 20 | [Consolidado observado anterior](../../data/backtest/observed_history_manifest.json), com Excel. A partir de 21/06 há JSON de site. Top sem universo não permite refazer percentis |
| Primeiro recálculo em base completa preservada | 21/06/26, 303 linhas | 21/06/26, 537 linhas, 528 identificadas | Excel local. Ações em regime legado. Fundos com nove linhas sem código, mantidas no universo. Não comprova retrospectivamente o provedor atual |
| Recálculo portátil somente com o repositório | 04/07 a 21/12, 61 datas. Fundamentus desde 26/08, 25 datas | 04/07 a 21/12, 64 datas. Sem linhas anônimas desde 07/07 | [Lake](../../data/lake/manifest.json) de 64 partições, 320 hashes verificados |
| Método atual conferido contra o resultado da época | **31/08 a 21/12, 22 coletas em 17 semanas** | **31/08 a 21/12, 22 coletas em 17 semanas** | 440 posições e notas por classe. Todos os 21.047 scores de ações e 12.118 de fundos conferem |
| Recálculo possível incluindo Excel local | 66 de 76 datas, uma em conflito com CSV | 70 de 76 datas, uma em conflito com preços do JSON final | 28 semanas ISO por classe. Manter em revisão 24/06 para ações e 23/06 para FIIs. Restam 65 e 69 datas sem esses conflitos identificados. Não são 65/69 execuções observadas da regra vigente |
| Insumo externo mais antigo testado com negociação | 23/01/18, uma associação FCA e preço. Capital no arquivo padrão em 2020+ | 10/11/16, três cruzamentos. Primeira janela com ≥20 DY patrimoniais de 12 meses em 17/10/17 | [Cortes anteriores](resultados/anteriores.csv). Nenhum habilita ranking equivalente |
| Extensão validada antes de 21/06/26 para a regra completa | **Zero datas** | **Zero datas** | Não interpolar semanas, transportar notas ou gerar histórico pela lista de hoje |

A tabela de [coletas](resultados/coletas.csv) é o inventário das 76 datas do site. Sem universo de nenhuma classe em 22, 26 e 30/06 e 01–03/07. Também sem ações em 23/06 e 21, 24 e 25/08. São lacunas no acervo examinado. A recuperação exigiria um original contemporâneo adicional. As ausências de agosto são conhecidas pelo healthcheck. A partir de julho, 34.179 de 34.782 linhas de ações e 9.768 de 34.924 de fundos têm os sete valores conhecidos. As demais continuam sujeitas à nota neutra prevista no código.

### Reconciliação com as versões anteriores

- O [CSV recalculado do site](../../docs/data/historico-recalculado-acoes.csv) termina em 07/12 e inclui 64 datas. A reaplicação reproduz 63 integralmente, 1.261/1.280 pares posição–ticker–nota. Em 24/06 há 17 nomes comuns, nove nas mesmas posições e um também com nota igual. Na quarta posição o Excel produz PETR3 enquanto o CSV tem PETR4. Os 20 preços do JSON final conferem com o Excel. Existem [três gravações](https://github.com/italostatonato/stock-screener-automation/commits/ea33cfd/docs/data/2026-06-24.json) daquele JSON. Não foi identificada a versão de entrada exata do CSV. Em 14 e 21/12 os dois recálculos adicionais de ações conferem com o lake. Não atualizei a página.
- Em 23/06 o Excel de fundos reproduz 20 preços de [ed37692](https://github.com/italostatonato/stock-screener-automation/commit/ed37692) e só quatro do último JSON. Preservar como execução diferente. Entre 28 Parquets da [pesquisa de outubro](resultados/capturas.csv), 26 são idênticos ao lake. Em 26/10 mudam 423 linhas do universo de fundos e um integrante do Top 20. Há commits às 13h58, 17h48 e 19h03 UTC. Data civil sozinha é uma chave insuficiente.
- Conferi a estrutura dos [quatro envelopes CMS](resultados/envelopes.csv) de 14 e 21/12, 416.604 bytes. Não houve abertura dos brutos reais com chave privada. A recuperação foi exercitada com chaves sintéticas. As comparações dessas datas usam as entradas persistidas no lake, posteriores à normalização e, nas ações, à possível deduplicação. Não demonstram igualdade byte a byte do HTML/DOM. Os ZIPs públicos das reconstruções antigas foram lidos e comparados.

## O que muda o Top 20

O [piloto](replay.py) executou os mesmos scorers e seletores, sem reponderação, em 136 bases originais e **628 comparações**. Primeiro mediu o efeito de restringir a coleta aos tickers comuns. Na sequência, recalculou ambos os lados nessa mesma interseção. Uma comparação por ticker não comprova continuidade jurídica. Não foram unidas carteiras de períodos diferentes. As variantes que retêm campos originais medem sensibilidade no período observado e são inviáveis como preenchimento histórico.

| Regime e experimento | Pares ticker/data | Nomes comuns no Top 20, média | Mesma posição, média | Erro médio de nota no universo |
|---|---:|---:|---:|---:|
| Fundamentus, só restringir o universo | 6.369 / 23.915 | 16,04 | 2,44 | 8,56 |
| Fundamentus, só campos públicos | 6.369 | 0 | 0 | 5,69 |
| Fundamentus, devolver o DY original | 6.369 | 13,08 | 1,72 | 4,31 |
| Fundamentus, trocar somente liquidez | 6.369 | 20,00 | 19,92 | 0,04 |
| Legado, devolver o DY original | 5.854 / 10.867 | 12,69 | 0,44 | 6,27 |
| FIIs, só restringir o universo | 16.146 / 34.924 | 15,20 | 4,03 | 5,45 |
| FIIs, mensal CVM e B3 | 16.146 | 3,17 | 0,17 | 7,16 |
| FIIs, devolver taxas originais | 16.146 | 5,84 | 0,55 | 6,38 |
| FIIs, estimar DY por preço, retorno e liquidez 30 dias | 16.146 | 6,67 | 1,27 | 6,42 |
| FIIs, trocar somente liquidez por 30 dias | 16.146 | 19,73 | 17,11 | 0,09 |
| FIIs, trocar somente PL | 16.146 | 19,78 | 15,89 | 0,11 |

Médias simples das datas em [cenários](resultados/cenarios.csv). Cada número de erro é a média do erro absoluto nas notas pareadas por execução. Linha de interseção comparada com universo completo. Demais linhas comparadas com a interseção original. Nas 61 coletas de ações, os 5.246 elegíveis da interseção caem para zero sem DY. Nas 64 de FIIs, 9.828 passam a 8.559, com 2.765 mudanças de elegibilidade. Dos 1.280 lugares, houve 203 nomes comuns, 11 na mesma posição e apenas **uma** posição com nome e nota iguais. As taxas indisponíveis aparecem como nulas e recebem 50 para medir a divergência. A classificação inteira continua bloqueada.

### Exemplo auditável em 21/12

| Classe e universo | Linhas | Elegíveis após deduplicação aplicável | Nota 20º / 21º | Média do Top |
|---|---:|---:|---:|---:|
| Ações preservadas | 958 | 91 | 71,1 / 70,8 | 75,465 |
| Ações na interseção | 294 | 87 | 65,5 / 65,4 | 71,940 |
| Ações candidatas com DY original | 294 | 60 | 60,8 / 60,0 | 67,235 |
| FIIs preservados | 557 | 179 | 70,3 / 69,8 | 73,105 |
| FIIs na interseção | 253 | 149 | 63,4 / 63,2 | 67,735 |
| FIIs candidatos | 253 | 114 | 65,1 / 65,1 | 68,575 |

Em ações, o [primeiro motivo de eliminação](resultados/filtros.csv) foi P/VPA para 208, EV/EBITDA para 175, liquidez para 391, capitalização para 3 e DY para 81. Mais nove duplicidades. Nos fundos foram 87 por P/VP, 2 por média de DY nula, 12 por liquidez nula e 121, 151 e 5 pelos pisos respectivos de DY, liquidez e PL. O empate no corte alternativo de FIIs é decidido pelo ticker. O DY médio mensal do Top original é 1,347% e o anual de ações 11,88%. O KPI mensal de fundos não foi improvisado com DY patrimonial.

## Validade para o Business Case

**Não usar o retorno sintético anterior como evidência da regra vigente.** Na reconstrução offline de 2021–26 com os mesmos 12 hashes de ZIPs, a versão de estratégia gravada permaneceu igual apesar de uma mudança completa na ordenação. O [teste histórico](resultados/legado.csv) identifica empiricamente a origem.

| Seletor aplicado aos 67 universos | Carteiras idênticas, incluindo nota e ordem |
|---|---:|
| [84b84f8](https://github.com/italostatonato/stock-screener-automation/tree/84b84f8) com quartis e ordenação por DY, P/VP e liquidez | 67 |
| [fec31d2](https://github.com/italostatonato/stock-screener-automation/tree/fec31d2) com quartis e ordenação por score | 5 |
| Regra atual chamada pelo script anterior, DY mensal no piso e quatro fatores neutros | 0 |

O [resultado armazenado](../../data/point_in_time/backtest/fii_summary.json) tinha 62 carteiras completas, cinco parciais, 61 períodos, cobertura média ajustada 72,04% e retorno líquido acumulado +29,219%. O novo processamento em cópia gerou 67 completas, 66 períodos, cobertura 51,29% e −8,842%. O cache Yahoo é o mesmo e termina em 27/08/26. A cobertura de substitutos é desigual e os ativos sem preço ficam em caixa. Não interpretar a diferença como efeito econômico isolado da estratégia.

No [teste de curvas em datas comuns](resultados/sensibilidade.json), a cobertura média com preço ajustado caiu de 100% para 71,57% em ações e de 95,66% para 71,71% em FIIs após recálculo. O COTAHIST alcançou 100% e 93,61% respectivamente nos recálculos até dezembro, sem tratar eventos. As duas bases têm horizontes distintos. Há mais sinais do que intervalos válidos, pois sinais podem compartilhar a entrada ou não ter saída posterior. A interface usa outra convenção de preços. Não oferecer essas curvas como retorno total.

Para o MBA, congelar previamente a regra, fonte, calendário e hipótese de teste. Usar como observação prospectiva a série de 31/08 em diante, separando a parcela já consultada no desenvolvimento. Há só 17 semanas ISO e nenhuma interseção desse regime com o cache ajustado atual. Coletar retornos totais e baixas antes da avaliação. Comparar contra universo elegível equiponderado e índices coerentes por classe, conservar a entrada posterior ao sinal, informar giro, custos, cobertura e sensibilidade a impostos. Avaliar também correlação de ordem com retorno futuro e diferença entre faixas de nota. Para horizontes sobrepostos usar blocos temporais e separar treinamento e avaliação pelo vencimento dos alvos. Evitar inferência de desempenho com a amostra atual.

## Fontes e condições de uso

- [CVM DFP](https://dados.cvm.gov.br/dataset/cia_aberta-doc-dfp), [mensal de FII](https://dados.cvm.gov.br/dataset/fii-doc-inf_mensal) e [FIAGRO](https://dados.cvm.gov.br/dataset/fiagro-doc-inf_mensal). Dados públicos, sem chave nos 145 ZIPs testados. Os catálogos informam licença aberta e atualização de arquivos sujeitos a reapresentações. Para as bases ODbL, preservar atribuição, licença e obrigações aplicáveis à base derivada e à obra produzida, conforme [resumo da licença](https://opendatacommons.org/licenses/odbl/summary/). Examinar separadamente documentos anexos e dados pessoais. Não foi aferida cota de requisições nem garantido nível de serviço.
- [B3](B3.md). Arquivos históricos acessíveis, sem licença de automação e republicação do canal demonstrada. Evitar programar o coletor legado sem resolver o canal. [Yahoo](https://legal.yahoo.com/us/en/yahoo/terms/otos/index.html) e yfinance ficam restritos à avaliação do cache existente. Não assumi direito de redistribuir séries.
- [Fundamentus](https://fundamentus.com.br/termos-uso.php) tem aviso de limitação de responsabilidade. Não localizei licença expressa de redistribuição nem arquivo público completo de universos por execução. Os [termos do Funds Explorer](https://www.fundsexplorer.com.br/termos-de-uso) contêm restrições de armazenamento e reprodução. Revisar a autorização específica do ranking e do uso já existente antes de ampliar o site. A manutenção técnica do fluxo original não certifica seus direitos.
- [brapi](https://brapi.dev/pricing). Na consulta, gratuito até três meses, mil requisições/mês e um ativo por chamada. Pro anunciado com mais de dez anos, 500 mil/mês e 20 ativos por chamada, R$ 1.399,90 cobrados por ano na oferta exibida. Os [termos](https://brapi.dev/terms-of-use) restringem redistribuição, salvo condições próprias de parceria. [Dados de Mercado](https://www.dadosdemercado.com.br/api/docs) exige Bearer em todas as chamadas, limites ampliados sob consulta. [Status Invest](https://statusinvest.com.br/condicoes-de-uso) não apresentou licença aberta de base histórica equivalente. Sem assinatura, chave de terceiros ou contorno. Bibliotecas como [rb3](https://www.rdocumentation.org/packages/rb3/versions/0.1.1/topics/cotahist_get) reaproveitam canais existentes e não resolvem a proveniência.
- [BCB SGS](https://dadosabertos.bcb.gov.br/pt_BR/dataset/11-taxa-de-juros---selic). Acesso público por intervalos de até dez anos para séries diárias. No [inventário](resultados/sgs_fontes.csv) os primeiros registros recuperados são CDI 06/03/1986, IPCA jan/80, IGP-M jun/89, Selic meta 05/03/1999 e IPCA 12m dez/80. As três consultas iniciais sem série deram 404. Dos 717 pontos presentes no recorte publicado de 21/12, [717 conferiram](resultados/sgs_comparacao.csv), inclusive acumulação e arredondamento. Datas mensais são competências, sem prova da primeira divulgação. Para validação independente do IPCA há o [IBGE](https://www.ibge.gov.br/explica/inflacao.php), não cotejado aqui. IGP-M exige também examinar condições da instituição de origem antes de ampliar a redistribuição.

**Recomendação operacional.** Preservar o histórico observado. Preparar para revisão a extensão local de ações até 21/12 e a série recalculada de fundos em espaço próprio. Manter as divergências de junho em quarentena e identificar mudanças de fonte. Usar CVM para auditar PL, defasagens, cancelamentos e contas empresariais, e SGS para indicadores. O [plano de operação](OPERACAO.md) condiciona qualquer corte de produção à reconciliação e à autorização das fontes.
