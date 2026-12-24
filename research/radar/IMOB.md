# IMOB na comparação de retornos de FIIs

**Decisão em 21/12/2026, data de corte dos dados.** Manter o IMOB indisponível na comparação histórica. Das 477 datas que delimitam as 476 semanas de FIIs de 06/11/2017 a 21/12/2026, só nove aparecem no acervo do IMOB. Quatro dessas nove têm valores conflitantes. Somente duas semanas têm leitura única nas duas pontas e nem nessas se comprovou o fechamento. O denominador usa as datas efetivas de [retornos.json](../../docs/data/historico/retornos.json), sem deslocar feriados.

O [IMOB da B3](https://www.b3.com.br/pt_br/market-data-e-indices/indices/indices-de-segmentos-e-setoriais/indice-imobiliario-imob-b3.htm) é um índice de retorno total de empresas de exploração de imóveis e construção civil. O [IFIX](https://b3.com.br/pt_br/market-data-e-indices/indices/indices-de-segmentos-e-setoriais/indice-de-fundos-de-investimentos-imobiliarios-ifix-b3.htm) representa cotas de fundos imobiliários. Os dois medem universos diferentes. O ETF XFIX11 empregado na série observada também não substitui o IMOB.

## Origem e extensão da lacuna

O [coletor de junho](https://github.com/italostatonato/stock-screener-automation/blob/e96daa386ff072d1991c5c73a23aab2b5454b3e9/src/benchmark.py) consulta `IMOB.SA` via Yahoo Finance e yfinance, com `auto_adjust=True`, lê `Close` e arredonda a quatro casas na serialização. Na mesma revisão, [main.py](https://github.com/italostatonato/stock-screener-automation/blob/e96daa386ff072d1991c5c73a23aab2b5454b3e9/main.py) solicita 13 meses e o [exportador](https://github.com/italostatonato/stock-screener-automation/blob/e96daa386ff072d1991c5c73a23aab2b5454b3e9/src/exporter.py) grava `benchmarks.IMOB`. A [atualização de agosto](https://github.com/italostatonato/stock-screener-automation/blob/0272f05be53d7bbc415a9814d195df94023a9f8c/src/benchmark.py) preservou essa origem. Isso documenta o caminho de coleta. Os JSONs não contêm o corpo original da resposta, o instante de cotação nem garantia de que o ponto era o fechamento.

| Verificação no acervo | Resultado |
|---|---|
| Snapshots com IMOB | 48, de 28/06 a 30/08/2026, todos com exatamente um ponto |
| Datas distintas do ponto | 40, de 26/06 a 28/08/2026, entre 46 pregões da janela |
| Pregões ausentes em 2026 | 30/06, 08/07, 10/07, 31/07, 14/08 e 25/08 |
| Leituras divergentes para o mesmo pregão | 29/06, 01/07, 07/07, 09/07, 13/07, 27/07, 03/08 e 18/08 |
| Demais datas | 32 têm uma só leitura. Não há comprovação independente do fechamento |

As oito divergências sempre confrontam uma coleta do próprio dia e outra posterior. Por exemplo, para 13/07 os snapshots de [13/07](../../docs/data/2026-07-13.json) e [14/07](../../docs/data/2026-07-14.json) registram 1.364,45 e 1.332,91 pontos. A diferença é compatível com leituras intradiárias, mas os arquivos não permitem determinar a causa. Também não autorizam escolher automaticamente a leitura mais recente. As 46 datas foram conferidas contra os pregões observados no [cache local de negociação](B3.md) e as datas de IBOV no acervo.

A [mudança de 31/08/2026](https://github.com/italostatonato/stock-screener-automation/commit/62a447ae521f54d4c2a236b597923dee42a33d98) passou a omitir respostas com menos de dois pontos. Uma série vazia depois disso não distingue falha de rede, resposta unitária e ausência de dados na origem. O [lote G20 examinado](https://github.com/iorb07-ica/g20-dados/tree/3cc81410b036e1f8ae5420eecf5521eedbd767a4/dados/bcb) contém IBOV, IDIV, IFIX e SMLL entre os arquivos `b3-indice-*.json`. Não há IMOB nesse lote.

## Como reavaliar

O [Hub da B3](https://b3.com.br/pt_br/dados/hub-de-dados-publicos/) veda coleta automática. A [documentação do yfinance](https://github.com/ranaroussi/yfinance/blob/main/README.md) remete ao uso pessoal e aos direitos sobre os dados do Yahoo. O [UP2DATA](https://www.b3.com.br/pt_br/market-data-e-indices/servicos-de-dados/up2data/dados-disponiveis/) inclui IMOB no pacote de índices. Confirmar com o fornecedor o início efetivo da série, custo, autorização de automação e de publicação dos retornos derivados. Não foi contratada nova fonte nem realizada extração automática dessas páginas.

Para liberar um intervalo, exigir fechamento definitivo, unidade e identificação do índice confirmados, com origem, versão, data de captura e direitos de uso registrados. Validar datas únicas, níveis positivos e finitos e cobertura de todos os extremos da carteira no intervalo anunciado. Só então comparar por `100 × (nível final / nível inicial − 1)`. Preservar lacunas fora da janela coberta. Não acumular observações isoladas em coletas futuras nem interpolar, usar zero, trocar de índice ou repetir o último ponto para cobrir uma ausência.

Reproduzir na raiz do repositório sem rede e sem regravar snapshots.

```sh
python -m pytest -q tests/test_indices_retorno.py tests/test_benchmark_quality.py
```
