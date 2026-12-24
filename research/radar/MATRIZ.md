# Dicionário e matriz de cobertura

Corte da coleta em 21/12/2026. Código base [ea33cfd](https://github.com/italostatonato/stock-screener-automation/tree/ea33cfd840294cbc4ba5fa20223d286eff169e4f). Para filtrar por data, classe, regime ou campo use [campos.csv](resultados/campos.csv). As contagens abaixo usam apenas as partições do lake, antes dos pisos. O arquivo também cobre os Excels locais de junho, sem painel candidato nessas datas.

**Como ler.** O indica valor originalmente arquivado. D indica operação matemática exata, condicionada à igualdade dos insumos. P indica uma hipótese que muda o conceito ou o instante. N indica disponibilidade nominal sem série equivalente auditada. Ausente indica que a informação não foi usada por falta de base. Pares são valores não nulos nos dois lados do cruzamento por código e data. Iguais requer diferença absoluta até 1e−8 sem arredondar novamente. Igualdade numérica isolada não prova definição nem identidade. Os identificadores foram pareados por construção.

## Regras comuns

A rotina usa [configuração](../../config.yaml), [coleta](../../src/scraper.py), [limpeza](../../src/cleaner.py), [score](../../src/scorer.py) e [seleção](../../src/filters.py), nessa ordem. Ações já chegam normalizadas. FIIs têm percentuais de texto brasileiro divididos por 100, números preservados, moeda em reais, inteiros sem separadores e taxas negativas anuladas. A limpeza antiga de três campos de FII foi reaplicada a partir das tabelas preservadas. A fonte semanal é uma fotografia e pode reunir várias datas contábeis ou de cotação.

- S↑ e S↓ indicam fatores de score. Para cada campo com n valores conhecidos, nota direta = 100 × posição crescente média / n. Nota inversa = 100 menos a direta. Ausente recebe 50, zero válido participa. A média dos sete pesos iguais é limitada a 0–100 e arredondada a uma decimal. O denominador é o universo anterior aos filtros, inclusive as linhas que eles rejeitam.
- F denota filtro ou identificação. Os limites são estritos. A primeira falha determina Status. Ordenação por nota decrescente e ticker crescente. O corte é a nota da 20ª posição após deduplicação aplicável. Empate com a 21ª é possível. A produção aborta se qualquer classe ficar vazia. A pesquisa registra o zero, sem criar carteira.
- E denota Excel, J exportador/JSON e fichas, K indicadores agregados, C séries de preço/carteiras, M conjunto de variáveis numéricas de ML sujeito às exclusões do modelo. Percentuais financeiros internos são frações, exceto quando indicado. Nulos não viram zero. Os campos que a fonte entrega prontos têm sua fórmula de referência identificada separadamente da hipótese testada.
- [coletas.csv](resultados/coletas.csv) inclui hash, linhas, códigos distintos, sete conhecidos, elegíveis, nota seguinte, comparação com Top salvo e CSV recalculado. [filtros.csv](resultados/filtros.csv) contabiliza as razões do próprio seletor e aprovados fora do Top. Quando nenhuma ação passa, o seletor usa “dados insuficientes” para todas. O DY totalmente ausente basta para descartar todas, mas não foi necessariamente a primeira falha de cada uma.

## Ações

O regime de 04/07 a 20/08 soma 36 universos legados e 10.867 linhas. Há três coletas sem ações em agosto. De 26/08 a 21/12 há 25 universos do [Fundamentus](https://www.fundamentus.com.br/resultado.php), 23.915 linhas e 6.369 pares de ticker/dia com FCA, documentos financeiros e/ou preço. O legado e a fonte padrão têm precisão, campos e universos diferentes. Não converter a coluna antiga de três meses em uma série homogênea. Fontes externas por período em [Ações](ACOES.md) e [Mercado](B3.md).

| Campo atual e uso | Definição operacional, unidade, janela e requisito | CVM + B3 | Nulos O, regime atual | Iguais / pares |
|---|---|---|---:|---:|
| Ação F E J C | Papel, quatro letras e 1–2 dígitos, caixa alta. Manter classe, data de admissão e baixa | P FCA vigente × negócio D−1, cadastro parcial em 2018+ | 0 | 6.369 / 6.369 |
| Empresa F E J | Na fonte padrão é o próprio ticker. Após ordenar, deduz emissor do radical sem 11 ou 3–8. Nome real, se distinto, é normalizado sem sufixos de classe | D repetir ticker no modo padrão, P para identidade jurídica | 0 | 6.369 / 6.369 |
| Preço F E J C M | Cotação em R$/papel maior que zero no adaptador. Remover preço/ticker nulo e duplicata por ticker no seletor | P último pregão completo, fator de cotação normalizado | 0 | 5.928 / 6.369 |
| Dividend Yield S↑ F K J E M | Div.Yield informado, referência proventos anuais por papel / preço. >0,02. Exige janela 12m, datas, base de ações e regra de JCP do provedor | Ausente em escala. FRE incompleto e [demo separada](resultados/eventos.csv) | 0 | 0 / 0 |
| Preço/VPA S↓ F J E M | P/VP do provedor em vezes, >0. Preço / PL atribuível por ação da mesma base e data | P preço × ações / PL, conferir classes, escala e tesouraria | 0 | 3.332 / 5.649 |
| EV/EBITDA S↓ F J E M | Múltiplo pronto, >0. Valor da firma / geração operacional antes de juros, tributos, depreciação e amortização, referência de 12m | P capitalização + dívida líquida sobre EBITDA estimado, exceções setoriais | 0 | 2.502 / 5.428 |
| Margem Líquida S↑ J E M | Mrg. Líq. em fração, lucro líquido / receita líquida, 12m. Negativa é admitida | P DRE acumulada, somente contas reconhecidas | 0 | 4.513 / 5.516 |
| RPL S↑ J E M | ROE informado, lucro atribuível 12m / PL. Sem piso | P denominador de fechamento, escopo coerente | 0 | 3.995 / 5.589 |
| ROInvC S↑ E M | ROIC do provedor em fração, resultado operacional / capital empregado, 12m. Sem piso | P EBIT reconstruído / (ativo − fornecedores − disponibilidades) | 0 | 4.462 / 5.589 |
| Volume Diário Médio (3 meses) S↑ F E M | Liq.2meses, R$/dia >500.000. Janela da [fonte](https://www.fundamentus.com.br/buscaavancada.php) de dois meses | P média nos dias com negócio, outra base de dias em [B3](B3.md) | 0 | 39 / 6.369 |
| Market Cap Empresa F J E M | R$ >200 milhões. P/VP publicado × Patrim. Líq. publicado, ambos contemporâneos | D produto, P se trocar o PL ou múltiplo | 0 | 1.226 / 5.649 |
| Preço/Lucro J E M | P/L pronto em vezes, preço / lucro por ação 12m | P lucro da controladora e quantidade da composição de capital | 0 | 2.300 / 5.066 |
| EV/EBIT J E M | Valor da firma / EBIT 12m em vezes | P mesmo EV hipotético | 0 | 2.527 / 5.485 |
| ROA J E M | P/Ativo dividido por P/L, sem denominador zero, fração | D operação, P múltiplos arredondados | 1.394 | 235 / 4.602 |
| Passivo/Patrimônio Líquido E M | Na prática dívida líquida / PL, vezes, data do balanço | P empréstimos menos caixa e aplicações | 150 | 5.669 / 5.703 |
| Alavancagem Financeira E M | 1 + razão anterior, vezes | D se razão igual | 150 | 5.669 / 5.703 |

Fonte Dados é o rótulo da origem. Para o modo alternativo brapi a implementação usa listagem e fundamentos com cache de 30 dias, inclusive NOPAT estimado para ROIC. O legado Investsite lê planilha e remove a legenda. Campos extras históricos de balanço, outras margens, quantidades e múltiplos não são novas exigências do seletor atual. No Excel de junho e no lake antigo, usar nomes de empresa históricos tal como capturados.

## Fundos

[Funds Explorer](https://www.fundsexplorer.com.br/ranking) ou Excel local prioritário. 64 partições de 04/07 a 21/12, 34.924 linhas. Existem 18 linhas sem código em 04 e 06/07. Mantidas no denominador do score integral, excluídas do cruzamento. A rotina não deduplica fundos por gestor ou CNPJ. Cobertura por arquivo de 2016 em diante em [FIIs](FIIS.md). Pares abaixo com a variante mensal sem FIAGRO adicional.

| Campo e uso | Definição, unidade, janela e requisito | Candidato CVM + B3 | Nulos O | Iguais / pares |
|---|---|---|---:|---:|
| FUNDOS F J E C | Código vigente. Exigir histórico de ISIN e classe para ligar períodos | P ISIN único no pregão, ticker exato na comparação | 18 | 16.146 / 16.146 |
| DY (12M) MÉDIA S↑ F E M | Média mensal divulgada, fração >0,003, 12 meses. Sem substituir por DY mensal | P média de 12 DY patrimoniais contíguos | 192 | 531 / 14.985 |
| P/VP S↓ F K J E M | Preço / VPA informado em vezes, >0. Não confundir com a outra coluna P/VPA | D divisão, P preço e competência testados | 5.203 | 0 / 16.122 |
| LIQUIDEZ DIÁRIA (R$) S↑ F J E M | R$/dia >100 mil. Janela e tratamento de pregões sem negócio não verificados na tabela | P 120 dias civis na base, 30 em sensibilidade | 3.336 | 3 / 16.145 |
| PATRIMÔNIO LÍQUIDO S↑ F J E M | R$ >50 milhões, ativo menos passivo exigível, último informe disponível para a classe | Mensal direto, P se competência difere | 3.135 | 9.570 / 16.145 |
| RENTAB. PERÍODO S↑ E M | Fração da rentabilidade do período da fonte. Mês efetivo e reinvestimento não demonstrados por ativo | P rentabilidade efetiva mensal do informe | 192 | 63 / 16.094 |
| TAX. ADMINISTRAÇÃO S↓ E M | Taxa contratada divulgada, fração com base anual quando indicada. Requer vigência, base e faixas | N texto anual e despesas trimestrais. Não compõem a variante básica | 13.748 | 0 / 0 |
| TAX. PERFORMANCE S↓ E M | Percentual contratual sobre excedente, com referência, gatilho e vigência próprios | N regulamento e texto, montante apropriado não basta | 23.312 | 0 / 0 |
| PREÇO ATUAL (R$) J C E M | R$/cota na coleta. Necessário para curvas, sem piso no seletor | P cotação D−1 sem ajuste | 2.391 | 11.655 / 16.146 |
| VPA J E M | R$/cota, PL / cotas da mesma classe e competência | Mensal direto, P defasagem e precisão | 17.838 | 0 / 11.127 |
| NUM. COTISTAS J E M | Pessoas na data do informe, inteiro, sem tratar zero como ausente | Mensal direto, conferir classe | 128 | 9.751 / 16.123 |
| DIVIDEND YIELD K J E M | DY corrente mensal, fração. Entra no KPI. Só substitui média no filtro legado se faltar a coluna inteira | P DY patrimonial com outro denominador, não injetado | 210 | 0 / 0 |
| DY (12M) ACUMULADO J E M | Fração acumulada divulgada no ano móvel. Não inverter para deduzir a média sem validar | N série de pagamentos e preços de referência | 192 | 0 / 0 |
| ÚLTIMO DIVIDENDO J E | R$/cota mais recente, inclusive campo textual de origem | N aviso de rendimento por evento, separar amortização | 18 | 0 / 0 |
| VOLATILIDADE J E M | Escala entregue pelo ranking, tratada como número, sem janela confirmada | P desvio amostral de retornos simples × √252 × 100 em 120 dias | 3.089 | 0 / 16.123 |
| SETOR J E | Taxonomia textual da coleta | N mandato e segmento CVM são outra taxonomia | 226 | 0 / 0 |

Informações adicionais do Excel seguem o provedor. DY 3/6 meses acumulado e médio, DY ano e patrimonial usam frações. Quantidade de ativos é inteira. Variação de preço, rentabilidade acumulada, P/VPA, variação e retornos patrimoniais e taxa de gestão podem permanecer texto. Não atribuir pesos a esses campos. A taxa de administração e a de performance ficam nulas se negativas. A taxa de gestão não as substitui.

## Calendário, saídas e dependências

| Informação | Periodicidade, janela e unidade | Fonte, consumo e validação |
|---|---|---|
| Data_Execucao, Data Preco, Score, Status, Posicao | Data civil São Paulo, score 0–100, posição 1–20 | [main](../../main.py) e [lake](../../src/data_lake.py). Data da execução não certifica hora do negócio. Chave de arquivo inclui execução, tentativa e hash |
| Indicadores e fichas | Preço, DY mensal ou anual conforme classe, médias de Top e de universo, P/VP de FII, notas, contagens, nome e tendências | [Exportador](../../src/exporter.py). brapi/Yahoo podem enriquecer nomes. Valores atuais não devem resolver identidades passadas. Mudanças de ranking usam data disponível em ou antes de D−7 |
| Carteira e comparativos do site | Top no início do intervalo, preços positivos, último disponível até cada data, retorno médio e encadeamento base 100. Híbrida 30% ações, 30% FIIs, 20% CDI, 20% IVVB11 | Arquivos de carteiras e históricos reconstruídos do lake. Rebalanceamento teórico por datas da curva. Manter sinal e preço separados. O planejador trimestral é outra ferramenta |
| Retornos de pesquisa | D no fechamento, entrada no próximo pregão, saída na entrada seguinte, pesos iguais. Custo 0,001 × metade da soma das diferenças absolutas de pesos, primeira entrada 100% de giro. Retorno líquido = (1 + bruto) × (1 − custo) − 1 | [Motor](../../src/backtest_engine.py). Sem preço inicial fica em caixa, saída usa último preço no intervalo, flag acima de sete dias. Calendário é a união de datas da matriz de preços. Conferir contra B3, observar sinais com mesma entrada. Falta de benchmark invalida o acumulado. Drawdown desde 100, CAGR em dias corridos |
| Proventos e eventos | Por ISIN e data, deliberação, publicidade, último dia com direito, ex, pagamento, unidade, bruto/líquido, fator e sucessor | [Casos de mercado](B3.md). COTAHIST é bruto. Preço ajustado não recebe dividendo outra vez. O [backtest legado](../../src/backtest.py) usa fechamento ajustado Yahoo entre snapshots e calcula média só entre retornos disponíveis |
| Benchmarks | 13 meses no painel, 31 dias por mês para a janela. IBOV e IMOB em pontos, IVVB11 e XFIX11 em R$, último como proxy IFIX. CDI diário 12, IPCA mensal 433 e IGP-M mensal 189 em % | [benchmark](../../src/benchmark.py), Yahoo ajustado e SGS. Para taxas, 100 × produto de (1 + taxa / 100). Saída em quatro casas. Não usar IPCA por competência como sinal antes da divulgação. IMOB vazio em 21/12 |
| Indicadores de mercado | IPCA 12m SGS 13522, Selic meta anual 432, IGP-M 189, séries de 13 meses. USD/EUR/GBP em BRL e variação %, cinco criptos por capitalização em BRL com variação 24h | [market_data](../../src/market_data.py). AwesomeAPI, fallback Frankfurter com referência anterior, CoinGecko. SGS 1 está configurado, fora do caminho principal. Sem histórico verificado da composição cripto ou do câmbio intradiário. Nenhum altera o score |
| ML e recorrência | Preço e score anteriores por ticker. Alvo = preço no primeiro registro ≥ D+h dividido pelo preço em D menos 1. h = 7, 30, 60, 90 dias corridos. Produção aciona 7 | [Dataset](../../src/dataset_builder.py), [modelos](../../src/ml_models.py) e exportador. São preços das capturas, sem garantia de retorno total. Exigir alvos já realizados, treino temporal, universo congelado e preservação dos dias sem negociação. Recorrência conta presença nas carteiras salvas |
| Publicação | Segunda 10h07, contingências 10h17 e 11h17, Brasília. Execuções manuais podem sobrescrever o mesmo dia | [Weekly](../../.github/workflows/run_screener.yml), [Pages](../../.github/workflows/publish_dashboard.yml). Testes, coleta planejada, manifesto, healthcheck e commit de dados, depois deploy de docs e verificação de hash nos dois endereços. A página recalculada tem CSV e dados embutidos próprios |
