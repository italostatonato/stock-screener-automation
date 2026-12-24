# Até onde os proventos públicos permitem recalcular o DY?

**Etapa anterior à [auditoria das lacunas por ativo](LACUNAS.md).** As tabelas desta página preservam os números de controle antes de complementar os DY ausentes. O relatório seguinte compara as duas rodadas e separa ausência documentada de pagamento, evidência de direito e falta de dados.

**Parecer de 23/12/2026 · usar a combinação para pesquisa e manter a coleta vigente.** Encontrei uma fonte em lote que muda a viabilidade do piloto, o [G20 Dados na revisão testada](https://github.com/iorb07-ica/g20-dados/tree/3cc81410b036e1f8ae5420eecf5521eedbd767a4). Com cotações locais, documentos primários e identificação dos instrumentos, já é possível simular vinte posições em todas as semanas desde **05/02/2018 nos FIIs** e **13/09/2021 nas ações** até 21/12/2026. Os filtros, pesos e desempates são os do projeto. A composição pode mudar, como permite a revisão.

Esses marcos medem capacidade de seleção com dados revistos. **Nenhuma das classes tem data certificada para publicação como histórico conhecido à época.** A principal fragilidade é quem ficou de fora. Faltam pagamentos, empresas encerradas, versões originais e autorização comprovada para o uso no site. A cobertura abaixo é condicional ao painel reconstruído, já menor que o mercado. Há outros indicadores estimados no [inventário anterior](INDICADORES.md).

## Resposta para as datas da revisão

Cada observação é um instrumento em uma segunda-feira. A mesma empresa pode ter duas classes e aparecer em várias semanas. Os totais desta tabela começam nas datas que a revisão anterior pediu para testar. As semanas anteriores foram testadas à parte, inclusive os dois cortes extras de fevereiro.

| Medida | [Ações desde 18/05/2020](resultados/proventos_semanas_acoes.csv) | [Fundos desde 19/02/2018](resultados/proventos_semanas_fiis.csv) |
|---|---:|---:|
| Segundas até 21/12/2026 | 345 | 462 |
| DY calculável no painel | 53.545 / 87.057 (61,51%) | 51.396 / 99.857 (51,47%) |
| DY calculável após os outros pisos | **21.843 / 29.807 (73,28%)** | **40.979 / 66.588 (61,54%)** |
| DY ausente após os outros pisos | 7.964 (26,72%) | 25.609 (38,46%) |
| DY após os outros pisos, cenário restrito | 20.053 (67,28%) | 32.874 (49,37%) |
| Elegíveis por semana, mínimo / mediana / máximo | 12 / 45 / 69 | 22 / 87 / 149 |
| Vinte posições, principal / restrito | 284 / 274 semanas | 462 / 434 semanas |
| Maior sequência principal, incluindo cortes anteriores | 276 semanas, 13/09/2021 a 21/12/2026 | 464 semanas, 05/02/2018 a 21/12/2026 |
| Maior sequência restrita | 268 semanas, 25/10/2021 a 07/12/2026 | 423 semanas, 19/11/2018 a 21/12/2026 |

**Ações.** Nos [124 cortes anteriores](resultados/proventos_anteriores_acoes.csv) desde 01/01/2018, os primeiros números de DY surgem em 29/01/2018. Foram 10.758 valores em 19.479 pares. No máximo cinco papéis passaram pelo seletor. Em 18/05/2020, havia 196 papéis, 100 com DY. Dos 41 que passaram pelos outros pisos, 26 tinham DY e 13 emissores foram selecionados. O cruzamento direto com o ZIP, sem as pontes de código, deu 96 valores e 11 elegíveis. PETR4 teve R$ 0,92 / R$ 17,15 = 5,3644% em doze meses. WEGE3 ficou em 1,1236%, abaixo do piso de 2%.

Dos 15 sem DY nos demais pisos em 18/05, sete tinham indício de direito na negociação, TIMP3, CRFB3, GNDI3, LAME3, LAME4, JBSS3 e ODPV3. São seis empresas adicionais. Mesmo aprovando todas nessa hipótese otimista, chegaríamos a 19. [Em treze semanas](resultados/proventos_indicios_acoes.csv) o mesmo teste fica abaixo de vinte. A marca de negociação pode falhar e não informa o valor. Também há [parcelas de LAME4](https://fundamentus.com.br/proventos.php?interface=mobile&papel=LAME4&tipo=2) de R$ 0,1680 e R$ 0,0147 que juntas, sobre R$ 26,51, dariam apenas 0,69%. Não é prova de que o restante pagou zero ou de impossibilidade com um cadastro melhor.

O primeiro Top 20 isolado em ações foi em 11/01/2021. Várias semanas seguintes falharam. O cenário restrito perde a continuidade no fim da amostra, com 16 elegíveis em 14/12 e cinco em 21/12/2026. Neste último corte, 171 dos 186 valores vieram de arquivos com data de atualização anterior ao fim exigido. Uma fonte assim requer monitoramento de defasagem antes de qualquer rotina semanal.

**FIIs.** Nos [67 cortes anteriores](resultados/proventos_anteriores_fiis.csv) desde 07/11/2016 apareceram 173 médias válidas em 4.631 pares, a primeira em 06/11/2017. Em 29/01/2018 só 11 eram elegíveis. Em 05 e 12/02, de 88 fundos por semana, 29 tinham DY e 22 passaram, 20 no cenário restrito. Em 19/02 foram 91 fundos, 56 nos demais pisos, 23 destes com DY e 22 aprovados. O ZIP sozinho, por ticker, deu 13 médias no painel e nove aprovados. Com as pontes e avisos, 29 médias, entre elas KNRI11 com 0,5817% ao mês. A combinação recuperou duas semanas frente à estimativa anterior sobre preços.

O cenário restrito perde 28 segundas consecutivas entre 07/05 e 12/11/2018. Em 23/03/2020, durante a crise, houve 48 elegíveis no principal e 33 no restrito, em 155 fundos pareados. A janela comum mais longa para um exercício de sensibilidade das duas classes é, assim, **25/10/2021 a 07/12/2026**. Usá-la apenas para comparar classificações. A medição de retorno requer eventos de saída, reinvestimento e preços posteriores independentes.

## O que foi calculado

O [piloto](proventos.py) parte do [painel semanal](disponibilidade.py), da CVM e do [COTAHIST local](B3.md). O corte D é a segunda de referência, mesmo em feriados. O fechamento é da última sessão observada anterior a D. Não transportar uma cotação individual de uma sessão mais antiga para suprir falta de negócio. Os informes e cadastros respeitam a entrega anterior ao corte nas versões recuperadas. A camada de caixa tem história revisada e pode conter informação posterior.

| Campo | Regra do piloto | Bloqueios e diferenças |
|---|---|---|
| Identidade e tempo | Ação por ticker histórico, código CVM e classe. Fundo pelo CNPJ e ISIN quando consta no ZIP. Exigir o mesmo ISIN para a ponte 11B/11. Nunca migrar o preço de um sucessor. | O [mapa de códigos](https://github.com/iorb07-ica/g20-dados/blob/3cc81410b036e1f8ae5420eecf5521eedbd767a4/dados/proventos/codigos-antigos.json) tem 69 registros, 36 sem início. Em ações o piloto só admite troca 1 para 1 se faltar o código original, com emissor e classe compatíveis. O vínculo é retrospectivo. |
| Dividend Yield das ações | Soma de DIV e JCP brutos em R$ por ação com data-com em [D menos um ano, D), aprovação anterior a D, dividida pelo fechamento sem ajuste. Piso estrito de 2% ao ano. | Recusar parcela indistinguível de duplicata, pagamento anterior à data-com, valores inválidos, lote diferente de um e evento posterior ao fechamento. A falta de pagamento conhecido limita o teste por caixa realizado. Sem parcelas, manter nulo. |
| Unidades e capital | Dividir cada parcela pelos multiplicadores de desdobramento, grupamento ou bonificação desde sua data-com, inclusive, até antes do fechamento. Exigir ISIN compatível e aprovação no prazo. | Bloquear fator inválido, incorporação ou mudança de instrumento sem reconciliação. A ausência de evento no ZIP ainda pode passar despercebida. |
| DY (12M) MÉDIA dos fundos | Em cada um dos 12 meses civis fechados, somar REND por cota dividido pelo fechamento do próprio último dia com direito. Média das 12 razões mensais, em fração. Piso superior a 0,3% ao mês. | Requer 12 meses distintos, preço positivo por data-com e parcela identificável. Excluir amortizações e recibos de outro ISIN. Não imputar zero aos meses sem anúncio. Esta escolha penaliza distribuições irregulares. Aprovação ausente em muitos avisos impede provar disponibilidade na época. |
| Nota e seleção | Aplicar [scorer](../../src/scorer.py), [seletor](../../src/filters.py) e [configuração](../../config.yaml) do Radar, com percentis na base anterior à seleção. Usar os outros pisos só para medir cobertura. | Em ações persistem estimativas de capitalização, ROIC e EV/EBITDA. Em fundos usa-se a rentabilidade efetiva mensal informada à CVM e as duas taxas ausentes recebem 50 pontos cada conforme o código. O retorno de mercado pode divergir. O painel semanal segue o regime de informes de FIIs, sem concatenar séries de outros regimes. |

O cenário **restrito** exclui também arquivos atualizados antes do último dia civil da janela e eventos não explicados por mudança de DISMES no pregão seguinte com marca ex de dividendo, JCP, rendimento, grupamento ou bonificação. Só observa a mudança se já houve ambos os pregões até o fechamento. Nem toda marca tem correspondência unívoca. O controle pode excluir pagamentos corretos e deixar outros passar. Data de atualização atual tampouco comprova divulgação histórica. Códigos e natureza constam nos Parquets locais.

| Primeira causa de ausência no painel principal | Ações | FIIs |
|---|---:|---:|
| Arquivo ausente / identidade divergente | 8.541 / 1.457 | 21.103 / 1.161 |
| Parcela incerta / evento de capital incerto | 1.210 / 399 | 89 / 0 |
| Nenhum lançamento elegível na janela da ação | 21.905 | — |
| Menos de 12 meses distintos / sem cotação na data-com | — | 14.339 / 11.769 |
| **Total sem DY** | **33.512** | **48.461** |

Os motivos são mutuamente exclusivos. Valores calculados com alerta e com defasagem podem coincidir. Os CSVs semanais permitem recalcular denominadores, corte e semanas incompletas. O arquivo local por ativo mantém motivo, alerta, último pregão, vínculo e os dois resultados. A exclusão de fundos encerrados ou papéis sem cadastro histórico tende a favorecer sobreviventes. Somente uma lista histórica independente de instrumentos, eventos e extinções permitiria medir todo esse viés.

## Fontes, licenças e conferência documental

| Fonte e tipo de acesso | O que foi possível comprovar | Limite para implantação |
|---|---|---|
| [G20 Dados, ZIP fixado](https://codeload.github.com/iorb07-ica/g20-dados/zip/3cc81410b036e1f8ae5420eecf5521eedbd767a4), público sem chave | 13.393.077 bytes. 1.163 arquivos por código, 49.720 parcelas, 941 eventos de capital, 753 com multiplicador. Primeiras datas-com nominais em 28/12/1995 nas ações e 08/06/2016 nos FIIs. | [O coletor](https://github.com/iorb07-ica/g20-dados/blob/3cc81410b036e1f8ae5420eecf5521eedbd767a4/scripts/proventos_br.mjs) combina B3, brapi, Dados de Mercado, Playinvest e Fundos.NET. Há reconciliação de datas, inferências e substituição de avisos. Faltam versões datadas por evento, garantia de continuidade e licença de redistribuição identificada. |
| [COIR](https://coir.com.br/fontes.html), CSV público sem chave | O histórico B3 desde 2016 tem 4.740 JCP e 41 restituições, nenhum dividendo. O arquivo recente tem 591 dividendos. Desde 18/05/2019, há 3.536 grupos de JCP por radical do papel, classe e data-com, somadas as parcelas. O G20 tem 3.433 correspondências e 3.253 totais iguais a até R$ 0,000001. | Faltam 103 chaves e 180 somas divergem. Compartilham origens. Serve para conferência, sem completar o caixa. Ver [licença dos dados](https://github.com/MarceloPCF/COIR/blob/1dbc267affb1e693a290d351fd3441872bbc60d3/data/LICENCA_DADOS.md). |
| [CVM IPE, ENET, RI e SEC](PROV_RI.md) | 3.594 relatórios específicos de proventos, primeiro em 07/10/2022. Três PDFs de Petrobras e Vale confirmam 11 de 11 parcelas. Planilha da Petrobras desde 2008 permite conferir 134 parcelas desde maio de 2019. | Só 111 de 134 coincidem por classe, bruto, tipo e datas. Ações em tesouraria podem alterar o valor. Informes genéricos exigem exame de anexos e revisões. |
| [Fundos.NET, CVM e administradores](FNET.md) | Documentos de janeiro de 2017 em diante, incluindo recibos, fundos de papel, tijolo, fundos de fundos e liquidação. Há rendimento e amortização no mesmo aviso. | Os índices públicos da CVM examinados não enumeram todos os avisos. Gerenciador com desafio de imagem. A consulta individual não comprova direito de automação ou de distribuição. |
| [Canais da B3](PROV_B3.md) | BDI identifica créditos por espécie. DISMES e marcas ex detectam transições. B3SA3 teve dividendo e JCP em uma mesma marca. UP2DATA descreve cancelamentos. | O crédito não prova quando o valor foi anunciado. O Hub restringe coleta automática. UP2DATA exige contratação e condições de uso para derivados. Sem licença ou cotação adquirida. |
| [Fundamentus, ação](https://www.fundamentus.com.br/proventos.php?papel=PETR4) e [fundo](https://www.fundamentus.com.br/fii_proventos.php?papel=HGLG11&tipo=2) | Tabelas públicas indexadas com último dia com e valor arredondado. Para [CRFB3](https://www.fundamentus.com.br/proventos.php?papel=CRFB3), R$ 0,1184 em 21/08/2019 aparece duas vezes, com créditos em 27/09 e 29/11. Deduplicar só por valor e data-com perde uma parcela. | Sem lote verificado. Consulta à política de robôs retornou 403. Não houve varredura. [Termos](https://www.fundamentus.com.br/termos-uso.php) sem permissão expressa identificada para republicação. |
| [Dados B3](https://dadosb3.com/termos?lang=pt), serviço de terceiros | [OpenAPI](https://dadosb3.com/openapi.json) descreve janela recente de um ano para FIIs. Plano gratuito com chave, 200 chamadas/dia e uso próprio de pesquisa. Pro com 10 mil/dia. | Não validei por credencial. Exportação de CSV não resolve automaticamente direito de divulgação em site aberto. |
| [Fintz](https://docs.fintz.com.br/endpoints/bolsa/), [Bolsai](https://api.usebolsai.com/docs), [OkaneBox](https://www.okanebox.com.br/uncategorized/api-dividendos-fundos-imobiliarios/), [Dados de Mercado](https://api.dadosdemercado.com.br/api/docs/empresas/dividendos) e [brapi](https://brapi.dev/faq/posso-usar-a-brapi-para-construir-um-app-comercial-ou-para-minha-empresa) | Fintz anuncia histórico desde 2010. Bolsai distingue séries ajustadas e fundos. OkaneBox indica modalidade premium. Dados de Mercado usa token. A demonstração anterior da brapi cobriu quatro ações. | Declarações comerciais ou documentação, sem validação de lote, cobertura de deslistados, versões e licenças para o Radar. Nenhum serviço contratado ou proteção contornada. |

O [manifesto](resultados/proventos_manifesto.json) separa ações (613 arquivos, 22.266 parcelas), FIIs (468 e 24.914), FIAGRO (43 e 1.947) e infraestrutura (39 e 593). Isso mede o acervo do fornecedor. A entrada em cada corte depende do vínculo no painel. Há 57 arquivos sem pagamentos registrados, 6.897 parcelas de ações sem data de crédito, quatro pagamentos de FIIs anteriores à data-com e 19 aprovações posteriores à data-com entre ações e FIIs. Em FIIs, 20.058 parcelas não têm aprovação. O agregador registra 2.570 avisos ignorados e 15 falhas em FIIs. Isso não equivale a contar 2.585 rendimentos perdidos.

Não identifiquei licença de dados no ZIP examinado. [O GitHub explica as consequências da ausência de licença](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/licensing-a-repository). A autorização de cada origem para coleta, armazenamento, cálculo, divulgação de derivados e redistribuição precisa ser demonstrada separadamente. Sem quota ou disponibilidade garantida para o agregado, preservar a captura e seu hash em ambiente privado autorizado. Não executar o código de terceiros.

### Onde os avisos fazem diferença

Transcrevi onze avisos, com o ISIN e a unidade da cota da época, para janelas que o ZIP não fechava. Para 24/02/2017 foram [HGLG11](https://fnet.bmfbovespa.com.br/fnet/publico/exibirDocumento?cvm=true&id=9811), [HGRE11](https://fnet.bmfbovespa.com.br/fnet/publico/exibirDocumento?cvm=true&id=9810), [HGCR11](https://fnet.bmfbovespa.com.br/fnet/publico/exibirDocumento?cvm=true&id=9816), [HGBS11](https://fnet.bmfbovespa.com.br/fnet/publico/exibirDocumento?cvm=true&id=9809), [JSRE11](https://fnet.bmfbovespa.com.br/fnet/publico/exibirDocumento?cvm=true&id=9765), [VRTA11](https://fnet.bmfbovespa.com.br/fnet/publico/exibirDocumento?cvm=true&id=9823), [FIGS11](https://fnet.bmfbovespa.com.br/fnet/publico/exibirDocumento?cvm=true&id=9824), [PQDP11](https://fnet.bmfbovespa.com.br/fnet/publico/exibirDocumento?cvm=true&id=9750), [CPTS11B](https://fnet.bmfbovespa.com.br/fnet/publico/exibirDocumento?cvm=true&id=9726) e [MXRF11](https://fnet.bmfbovespa.com.br/fnet/publico/exibirDocumento?cvm=true&id=9746). Para 31/03 usei uma só vez o [aviso de MXRF11](https://fnet.bmfbovespa.com.br/fnet/publico/exibirDocumento?cvm=true&id=10938). O piloto interrompe o suplemento se já houver rendimento no mesmo dia. São casos selecionados para recuperar lacunas, logo há viés de amostragem.

- [VRTA11](https://fnet.bmfbovespa.com.br/fnet/publico/downloadDocumento?id=52924) registra R$ 0,97 em 28/06/2019 e R$ 1,02 após correção em 04/07. O piloto conserva R$ 0,97 até o corte de 04/07 inclusive. Para [BTWR11](https://fnet.bmfbovespa.com.br/fnet/publico/exibirDocumento?id=1245864) bloqueia o valor de 30/06/2026 até 13/07 inclusive, pois a versão anterior não foi recuperada. Só corrigi esses casos documentados. Não existe um arquivo geral de versões no agregado.
- Em [SPTW11](https://fnet.bmfbovespa.com.br/fnet/publico/exibirDocumento?id=79055), R$ 0,74 de renda e R$ 0,56 de amortização virariam R$ 1,30 na inversão patrimonial. Na [liquidação de BCFF11](https://fnet.bmfbovespa.com.br/fnet/publico/exibirDocumento?id=802825), a entrega de cotas de BTHF11 não consta como evento de capital no arquivo testado. Somar apenas caixa pode distorcer muito o retorno total.

## Quanto o DY muda o ranking

Comparei [25 datas de ações](resultados/proventos_paridade_acoes.csv) a partir de 26/08/2026 e [64 datas de fundos](resultados/proventos_paridade_fiis.csv) a partir de 04/07/2026 com universos arquivados. Cada teste reaplica o score vigente aos dois lados. São 356 comparações. A interseção usa somente códigos sem duplicidade na base observada. Os cortes adicionais incluem dias da coleta fora das segundas. As colunas mostram médias por data. A última mede erro absoluto de score nos códigos comparáveis antes da seleção.

| Teste | Classe | Comuns no Top 20 | Mesma posição | Mesma posição e nota | Erro de score |
|---|---|---:|---:|---:|---:|
| Universos integrais, todos os insumos externos | Ações | 9,68 | 1,24 | 0 | 9,76 |
| Universos integrais, todos os insumos externos | FIIs | 5,70 | 0,94 | 0,03 | 7,56 |
| Mesmos códigos, todos os insumos externos | Ações | 12,32 | 1,96 | 0 | 5,48 |
| Mesmos códigos, todos os insumos externos | FIIs | 7,67 | 1,00 | 0,06 | 6,21 |
| Mesmos códigos, trocar só DY, inclusive faltantes | Ações | 17,84 | 3,92 | 0 | 3,04 |
| Mesmos códigos, trocar só DY, inclusive faltantes | FIIs | 17,39 | 4,80 | 0,31 | 2,24 |
| Trocar só DY com valor nos dois lados | Ações | **19,56** | 12,00 | 4,28 | 0,46 |
| Trocar só DY com valor nos dois lados | FIIs | **18,69** | 9,75 | 1,52 | 0,56 |

Em 21/12, com os mesmos códigos, as ações passaram de 87 a 58 elegíveis, com corte de 65,5 para 58,5 e 15 nomes em comum. Nos fundos foram 149 a 144 elegíveis, corte de 63,4 para 63,2 e oito nomes em comum. Com apenas o DY substituído e pares válidos, o efeito médio sobre a composição é pequeno. Excluir as lacunas facilita o teste e muda os percentis. A comparação integral mostra o impacto conjunto de cadastro, datas, preços, demais indicadores e cobertura.

### Validação pelo ponto de entrada e efeito no site

Em 21/12/2026 executei o [mesmo main()](../../main.py) em diretórios temporários, primeiro com os universos observados completos e depois com as [duas variantes sobre códigos comuns](dry_run_dy.py). Nas variantes usei exatamente as mesmas 294 ações e 253 cotas e alterei só as colunas de DY usadas para seleção, incluindo os nulos. Cada execução passou pela limpeza, score, filtros, histórico, Excel, lake, JSON e controles de qualidade. A ordem e as notas das 40 posições e os 17 KPIs corresponderam ao controle esperado de cada execução. Nos dois ensaios sobre códigos comuns, a referência é o recálculo direto com as funções de produção. É um teste de integração. Os dados de rede, a data e os indicadores foram congelados, sem envio, treinamento de modelos ou backtest online.

| Métrica na interseção | Captura | Trocar o DY do ranking |
|---|---:|---:|
| DY médio das ações selecionadas | 9,33% | 9,67% |
| Score médio das ações selecionadas | 71,94 | 70,30 |
| DY mensal médio dos FIIs selecionados | 1,29% | 1,32% |
| Score médio dos FIIs selecionados | 67,735 | 66,82 |
| DY mensal médio dos FIIs do universo comum | 4,39% | 4,39% |

[Todos os KPIs](resultados/proventos_kpis.csv). O [exportador](../../src/exporter.py) calcula o cartão de FIIs com `DIVIDEND YIELD` mensal. O seletor usa `DY (12M) MÉDIA`. O cartão da carteira mudou porque dois fundos mudaram. O mensal de cada fundo permaneceu o da captura. Para o site histórico ainda é preciso reconstruir o mensal e o acumulado de cada competência, conferir a unidade dos valores extremos e validar os gráficos separadamente. Não preencher o cartão mensal com a média usada na nota.

### Hipóteses testadas, sem mudar a regra

No recorte comum havia 4.298 pares de DY utilizáveis em 6.369 nas ações e 11.504 em 16.146 nos FIIs. Sem arredondamento, a tolerância de 1e−8 na razão produziu dois e zero acertos. Abaixo usei quatro casas na fração, equivalentes a duas no percentual exibido. Os erros são médias absolutas ponderadas pela quantidade de pares das datas. [Código das hipóteses](hipoteses_dy.py) e [242 resultados](resultados/proventos_hipoteses.csv).

| Hipótese | Iguais ao snapshot | Erro médio, p.p. |
|---|---:|---:|
| Ações, preço do último pregão | 2.552 / 4.298 (59,38%) | 0,7680 |
| Ações, preço do próprio snapshot, só como controle | 2.742 / 4.298 | 0,7587 |
| FIIs, média simples | 70 / 11.504 | 0,1350 |
| FIIs, produto de (1 + rendimento mensal), menos um, dividido por 12 | 2.581 / 11.504 (22,44%) | 0,0950 |
| FIIs, arredondar esse acumulado antes da divisão | 2.592 / 11.504 | 0,0950 |

O [teste anterior](FIIS.md) mostrou a relação do acumulado com a média exibida. Em 21/12 a composição coincidiu em 101 de 187 contra um da média simples. Retirando a data que motivou a hipótese, houve 2.480 de 11.317 contra 69. As janelas se sobrepõem, portanto não são observações independentes. A variante composta e arredondada ainda [preencheu as 462 semanas](resultados/proventos_semanas_composto.csv) e manteve [7,67 nomes em comum](resultados/proventos_paridade_composto.csv) no teste com os mesmos códigos. Em BTYU11 em 07/09/2026, o registro de 111,38% divergiu da média simples de 1,0306% após o grupamento de fator 0,01 em 31/08. A unidade merece auditoria. Não há prova de causalidade ou da fórmula proprietária.

O [teste de naturezas de caixa](naturezas_dy.py) separa o efeito de reclassificar parcelas. Em ações, incluir restituição de capital afetou 119 pares, acrescentou 62 acertos (2.614) e reduziu o erro para 0,3243 p.p. Em SYNE3 em 07/09/2026, R$ 0,419275 de dividendo mais R$ 2,161887 de restituição sobre R$ 3,78 explicam 68,28% em vez de 11,09%. Com restituição e rendimentos diversos a coincidência foi 2.668. Em fundos, somar amortizações à variante composta afetou 222 pares, sem nenhum novo acerto e com três perdidos. O erro médio caiu para 0,0858 p.p. **Mantive devoluções de principal separadas do rendimento.** Melhorar uma estatística não justifica alterar o conceito econômico. [Resultados por data](resultados/proventos_naturezas.csv).

## Reprodução e decisão de implantação

Preparar os insumos da [operação offline](OPERACAO.md) e os painéis de ações, fundos e mercado. Na raiz da proposta, com o ambiente Python do projeto, executar os comandos abaixo. O parâmetro de download em proventos lê três arquivos públicos de revisões fixas no GitHub e reaproveita os existentes. Os módulos posteriores são locais. Para repetir com o mesmo cache, retirar o parâmetro. Os ensaios [do Fundos.NET](FNET.md) e [dos emissores](PROV_RI.md) têm instruções próprias.

```powershell
python -m research.radar.disponibilidade
python -m research.radar.proventos --download
python -m research.radar.hipoteses_dy
python -m research.radar.naturezas_dy
python -m research.radar.dry_run
python -m research.radar.dry_run_dy
python -m pytest tests/ -q
node --test tests/*.test.cjs
```

O piloto valida o hash do conteúdo dos arquivos por ticker e registra as demais assinaturas no manifesto. Comparar também o hash do mapa, dos CSVs e dos painéis. Repeti o cálculo offline com os mesmos insumos e comparei os hashes dos resultados preexistentes, sem mudança. O ensaio local de regressão passou em 250 testes Python e 77 de JavaScript. Há 11 avisos de depreciação no Python. O [dry run pelo ponto de entrada do Radar](OPERACAO.md) continua sendo o controle com captura congelada. A fonte nova entra pelo módulo de pesquisa e chama o mesmo score e seletor. Não fiz uma publicação nem uma coleta ao vivo com ela.

Os dados detalhados e carteiras dos intervalos principais ficam em `.radar-cache/proventos`, fora da distribuição. As duas faixas anteriores têm diagnósticos semanais agregados. Os dois painéis detalhados somam cerca de 16 MiB no ensaio, além do ZIP de 12,8 MiB, dos arquivos de controle e do acervo de preços e informes. A rodada offline de proventos levou cerca de quatro minutos na máquina local. Não extrapolar esse tempo para o Actions. [Limites e controles de segurança](OPERACAO.md) permanecem aplicáveis.

**Proposta de aceitação para uma série recalculada**, distinta dos [critérios de reprodução exata](CRITERIOS.md).

1. Fixar a definição de DY antes de examinar nova amostra. Documentar janela, bruto ou líquido, data de direito, reversões, precisão e natureza das parcelas. Exigir autorização de automação e divulgação para todas as origens usadas no produto.
2. Reconciliar em cada semana 100% dos papéis que passam os demais pisos com parcelas verificadas ou ausência de direito documentada. Auditar o universo pré-filtro que determina percentis, mudanças de códigos, entradas e baixas. Rejeitar janelas com incerteza material sobre a seleção. Vinte posições sozinhas são insuficientes.
3. Conservar por evento fonte, identificador, versão, ISIN, CNPJ, classe, natureza, moeda, unidade, aprovação, publicação e captura com fuso, data-com, ex, pagamento e fator de conversão. Manter retificações e cancelamentos encadeados. Exigir zero evento antecipado, ambíguo ou sem explicação documental nos selecionados. Fechar casos como BCFF11 antes de calcular retorno.
4. Em execução paralela autorizada, testar 12 semanas futuras fora da amostra. Exigir reprocessamento determinístico e reconciliação de todas as discrepâncias que mudem o corte. Conservar as diferenças legítimas da metodologia aprovada. O MBA deve separar o período de calibração do período de avaliação e apresentar a sensibilidade à exclusão de ativos e a custos.
5. Só após aprovação do Ítalo, gravar brutos pelo [processo protegido](../../RAW_ARCHIVE.md), separar os históricos observado, reconstruído com versões públicas e retrospectivo, e materializar uma versão independente de gráficos e backtest. Para atualização incremental, recomputar as janelas afetadas por cada entrega ou correção a partir da publicidade efetiva, incluindo ajustes de unidade e todos os percentis da semana. Preservar a versão anterior. Até lá, o piloto relê integralmente os painéis locais.

**Reversão.** Nenhuma rotina semanal, credencial, arquivo oficial, publicação ou configuração foi trocada. Para descartar o piloto basta manter a proposta fora da produção. Se houver implantação posterior, voltar o leitor à versão observada, desativar a nova ingestão, regenerar os derivados pelo processo anterior e conferir os hashes e posições do controle. A pesquisa atual não aprova a migração.
