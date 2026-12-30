# Arquitetura técnica

[Versão canônica no repositório](https://github.com/italostatonato/stock-screener-automation/blob/main/docs/ARCHITECTURE.md).

Revisado em 28/12/2026. O Radar Semanal executa uma coleta semanal de FIIs e
ações, gera rankings e derivados e publica um dashboard estático. A coleta
tem início agendado para segunda-feira às 10h07 de Brasília e também pode ser
acionada manualmente. A revisão documental não executa coletas.

## Ingestão e seleção

`main.py` carrega `config.yaml` por `src/config.py` e usa a data civil de
`America/Sao_Paulo` para nomear logs e snapshots. Um arquivo em
`paths.local_input_file` substitui a coleta de FIIs quando existe; do contrário,
`src/scraper.py` usa Selenium/Chrome no Fundsexplorer. A fonte padrão de ações
é a tabela HTTP do Fundamentus.

`src/cleaner.py` normaliza os FIIs. O adaptador de ações já entrega as colunas
numéricas compatíveis. `src/scorer.py` calcula sete percentis com pesos iguais
no universo completo. `src/filters.py` aplica pisos de elegibilidade, ordena
pelo score, desempata pelo ticker e limita o Top N. A seleção de ações também
remove classes duplicadas de uma mesma empresa. Veja [Metodologia](https://github.com/italostatonato/stock-screener-automation/blob/main/docs/METHODOLOGY.md).

Um Top FII vazio interrompe a execução antes das escritas de histórico.
Coleta, score e Top Ações não vazio também são obrigatórios. Uma falha de
ações ocorre antes de escrever os históricos de qualquer classe. As escritas
posteriores ainda não são uma transação única entre todos os arquivos.

## Persistência

Há três camadas: [arquivo bruto criptografado](https://github.com/italostatonato/stock-screener-automation/blob/main/RAW_ARCHIVE.md), lake observado e histórico recalculado para consulta. Na rotina semanal, o bruto é gravado antes do score de cada classe, em partições por data, ID e tentativa. O lake usa apenas a data. Uma falha antes do commit do lake pode deixar a cópia criptografada no artefato de contingência, sem criar um novo ranking.

- `src/storage.py`: Excels históricos em `data/old/` e Excel final em
  `data/output/`, ignorados pelo Git.
- `src/ml_storage.py`: históricos dos universos com `Data_Execucao`.
- `src/backtest.py`: carteira histórica com preço de entrada e backtest legado.
- `src/data_lake.py`: snapshots por data, manifestos, reconstrução e qualidade.
- `src/delivery.py`: cópia opcional do Excel e log em `data/delivery/`.

```text
data/lake/snapshots/YYYY-MM-DD/
  fii_universe.parquet
  acoes_universe.parquet
  top_fiis.parquet
  top_acoes.parquet
  carteira.parquet
  manifest.json

data/lake/manifest.json
data/lake/quality_report.json
data/lake/known_incomplete_snapshots.json
```

O lake é a fonte oficial do histórico observado. Os caminhos são particionados
por data, não por ID da execução: rodar novamente no mesmo dia atualiza a
partição daquela data. Snapshots históricos reconhecidos como incompletos
são preservados e identificados no arquivo de exceções.

Depois de salvar o lake, `main.py` chama `rebuild_legacy_tables_from_lake()`
para reconstruir os históricos de `data/ml/` e a carteira de `data/backtest/`.

## Derivados analíticos

`src/dataset_builder.py` cria features e targets de 7, 30, 60 e 90 dias.
`src/ml_models.py` treina e calcula previsões em modo sombra.
`src/ml_events.py` trata unidades e fixa a primeira coleta da classe em
D+h a D+h+6. `src/ml_metrics.py` exige os 20 ativos originais de cada modelo
com retorno válido na mesma data. `src/ml_confidence.py` mede confiança a
partir de três janelas válidas, com meta de cinco. Treino e previsão ainda
acontecem juntos, em 7d no pipeline e no rebuild. O treino usa apenas alvos
realizados até o corte. Leia [Pipeline ML](https://github.com/italostatonato/stock-screener-automation/blob/main/docs/ML_PIPELINE.md).

### Séries de classificação e desempenho

Os arquivos em `docs/data/historico/` têm ciclos distintos.

| Arquivo | Finalidade e atualização |
|---|---|
| `coletas.json` | Regra reaplicada aos universos arquivados das duas classes. Após o controle de qualidade, `src/ranking_history.py` atualiza a série já inicializada e confere a seleção com o snapshot. |
| `simulacao.json` | Rankings retrospectivos com dados revistos e cobertura parcial. Atualização separada em pesquisa. |
| `retornos.json` | Intervalos teóricos da simulação processados por `research/radar/retornos.py`, com preços e eventos de quantidade. |
| `observados.json` | Corte preservado de intervalos entre coletas. Quando existe no snapshot, `carteira_vs.intervalos_observados` gerado por `src/portfolio_intervals.py` tem precedência. |
| `indices.json` | Referências de IBOV, IFIX e CDI normalizadas nas datas de comparação. Atualização própria por `research/radar/referencias.py`. |

A rotina semanal não estende automaticamente simulações ou referências.
Os recálculos ficam fora do lake observado e do treinamento. A [auditoria
das curvas](https://github.com/italostatonato/stock-screener-automation/blob/main/research/radar/RETORNOS.md) explica os cortes, quebras e custos
excluídos. As [revisões de ML](https://github.com/italostatonato/stock-screener-automation/blob/main/research/radar/ML_AUDITORIA.md) ficam
em `docs/data/ml-audit/` e só podem complementar o snapshot da mesma data.

Outros caminhos de pesquisa:

- `src/observed_history.py`: consolida carteiras realmente publicadas.
- `src/point_in_time.py`: reconstrói sinais mensais de FIIs com dados CVM/B3.
- `src/backtest_engine.py`: aplica calendário, preços ajustados, custos,
  turnover e auditoria de cobertura.
- `data/point_in_time/`: snapshots sintéticos e resultados isolados do lake.

Esses scripts não são chamados pelo workflow semanal. Suas premissas diferem
das curvas de preço do dashboard. Veja [Backtests](https://github.com/italostatonato/stock-screener-automation/blob/main/docs/BACKTEST_RETROATIVO.md).

## Exportação e interface

`src/market_data.py` coleta indicadores e nomes de ativos.
`src/benchmark.py` prepara séries de mercado e macroeconomia.
`src/formatter.py` formata o Excel.
`src/exporter.py` gera `docs/data/YYYY-MM-DD.json` por substituição atômica e
reconstrói o índice de datas. Valores numéricos não finitos não são aceitos no
JSON. Os derivados respeitam `paths.data_dir`; o histórico de maturidade usa
o diretório de saída do dashboard. O Excel conserva células numéricas.
Metadados externos são escapados ao inserir texto em HTML e tooltips usam
`textContent`. Os testes de rendering cobrem markup, aspas e entidades.

`docs/index.html` carrega o módulo [retornos.js](https://github.com/italostatonato/stock-screener-automation/blob/main/docs/assets/psyche/retornos.js) para as curvas e as revisões de ML. A camada de interface em `retornos-view.js` usa um único trecho da origem escolhida para todos os componentes e para o CSV. O navegador
consome os snapshots e calcula a alocação, as quantidades inteiras e as curvas
da carteira híbrida com os pesos selecionados. A máscara IMask é distribuída
localmente em `docs/assets/vendor/`. Não há backend de ordens ou autenticação
própria no dashboard. O link de apresentação abre um recurso externo de leitura.

```text
Coleta → Normalização → Score → Elegibilidade/Top N
       → Históricos e lake → Reconstrução → Datasets/ML
       → Excel e JSON → Qualidade → Coletas recalculadas → Entrega local opcional

Lake/JSON/Excel observados → Histórico observado → Motor de backtest
CVM/B3 → Histórico point-in-time isolado → Motor de backtest
JSON → Dashboard → Simulação de alocação no navegador
```

O JSON é uma saída de apresentação. A recuperação histórica pode usá-lo como
fonte secundária quando o lake não cobre uma data; esse é um caminho explícito
de recuperação, não a fonte primária da coleta.

## Orquestração e limites

[Weekly FII Screener](https://github.com/italostatonato/stock-screener-automation/blob/main/.github/workflows/run_screener.yml) roda às segundas às 10h07, com contingências às 10h17 e 11h17 (Brasília). Os agendamentos e o disparo manual do Weekly preservam a coleta válida da semana. A [verificação independente](https://github.com/italostatonato/stock-screener-automation/blob/main/docs/OPERATIONS.md) acompanha coleta, arquivo protegido e paridade nas publicações. No disparo manual, **Republicar a última coleta salva** testa e republica os dados existentes sem consultar as fontes. Pushes que atendem aos filtros do workflow testam, mas não coletam.

[Publish Radar Dashboard](https://github.com/italostatonato/stock-screener-automation/blob/main/.github/workflows/publish_dashboard.yml) é separado e exige conclusão bem-sucedida do workflow Weekly. Verifica a revisão testada e publica só o diretório docs. Confere revisão, data e hash no Pages e na réplica Sites. O workflow Tests testa pushes relevantes e pull requests, sem publicar.

O healthcheck bloqueia o commit em caso de erro. A coleta na nuvem exige os dois rankings não vazios e os dois arquivos brutos criptografados para efetivar o commit. Indicadores, ML e entrega opcional podem falhar com registro no log.

Os principais limites são dependência de fontes públicas, crescimento de
binários no Git, cobertura de preços históricos e maturidade estatística.
Particionamento adicional, separação de treino/previsão e entrega remota via
Microsoft Graph permanecem evoluções futuras.
