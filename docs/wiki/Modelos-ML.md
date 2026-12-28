# Pipeline de Machine Learning

[Versão canônica no repositório](https://github.com/italostatonato/stock-screener-automation/blob/main/docs/ML_PIPELINE.md).

Revisado em 28/12/2026 sobre a implementação de `main` em `b61a187`.
O treino usa os universos observados. O recálculo de coletas e a simulação
retrospectiva de ações e FIIs ficam fora do treino e da referência do ML.

## Entradas e modo sombra

O ranking oficial continua sendo o Top N de `src/scorer.py` e `src/filters.py`.
Os modelos geram rankings experimentais, previsões e métricas sem promover
automaticamente um modelo ao lugar do score.

O treino acompanha cada nova coleta, agendada ou manual. Os históricos
acumulam snapshots por data de coleta. Os horizontes em dias abaixo indicam
prazos de retorno futuro, não a frequência de coleta ou treinamento.

```text
data/lake/snapshots/YYYY-MM-DD/
  → data/ml/historico_fiis.parquet
  → data/ml/historico_acoes.parquet
  → data/ml/dataset_fiis.parquet
  → data/ml/dataset_acoes.parquet
```

Os datasets contêm atributos numéricos e alvos para 7, 30, 60 e 90 dias
corridos. Para uma previsão em D e horizonte h, [o calendário da classe](https://github.com/italostatonato/stock-screener-automation/blob/main/src/ml_events.py)
fixa a primeira coleta entre D+h e D+h+6, inclusive. Em 7d, a saída pode
ocorrer de D+7 a D+13. Se faltar a coleta ou o papel naquela data, o alvo
fica nulo. Não se adia a saída de um ativo isoladamente.

O retorno de preço é `(preço final / preço inicial) × unidades novas / antigas − 1`.
Os preços brutos são preservados. A coluna `ML_Multiplicador_Nd` registra
a conversão por eventos conhecidos. Após a correção, saltos residuais de
quatro vezes ou mais em qualquer sentido aguardam análise, salvo eventos já
revisados. Alvos que cruzam a descontinuidade ficam indisponíveis. A triagem
não limita o retorno legítimo e pode deixar passar mudanças menores.

O cálculo exclui proventos em dinheiro, custos e impostos. Preços de tela
podem estar defasados. Tickers ausentes e preços não positivos ou não
finitos são descartados. O atributo `Aprovado_Filtro` inclui `Rank #N` e
aprovados fora do Top N. Preços e datas futuros, alvos e colunas de auditoria
não entram como atributos de treino. Históricos inválidos interrompem a
construção para impedir o reúso de datasets desatualizados.

## Horizontes realmente executados

`run_ml_pipeline()`, `main.py` e `scripts/rebuild_from_lake.py` usam **7d**.
O exporter declara 7d como principal e 30d como estratégico; targets de 30,
60 e 90 dias permanecem disponíveis para experimentos separados.

Cada previsão recebe `Horizonte`. A persistência deduplica por data, classe,
ticker e horizonte, permitindo guardar previsões 7d e 30d do mesmo ativo.
`src/ml_horizons.py` identifica previsões antigas apenas quando as colunas de
retorno permitem determinar um único horizonte; casos ambíguos ficam
`indefinido`. Scores supervisionados de outro horizonte não entram na
avaliação de 7d. O baseline Score Top independe de horizonte.

O ranking exibido usa previsões da mesma data e horizonte do snapshot.
Sem correspondência, usa o baseline atual. Previsões históricas de 30d e
JSONs publicados são preservados; a correção não fabrica previsões passadas
de 7d. Por isso, o painel pode voltar ao estado de aquecimento.

`scripts/refresh_ml_7d_primary_from_docs.py` é um alias de compatibilidade
para o rebuild canônico do lake. Não reconstrói o universo a partir do Top N
dos JSONs nem altera snapshots do dashboard. Os scripts `apply_ml_*` apenas
informam que as migrações já foram incorporadas, sem modificar arquivos.

Na reconstrução, rentabilidade do período e taxas de administração e
performance de FIIs são normalizadas: snapshots antigos usam texto com `%`,
os novos usam frações numéricas. A conversão ocorre nos derivados e preserva
as partições originais do lake.

## Treinamento e modelos

A data mais recente recebe as previsões. O treino usa linhas de datas
anteriores com target preenchido e `Data_Futura_*` até a data prevista.
Datas de realização ausentes suspendem o treino para evitar uso de informação futura. O mínimo operacional é de **20 linhas
treináveis e uma data anterior**, definido por `MIN_TRAIN_ROWS` e
`MIN_TRAIN_DATES`. Isso permite iniciar o experimento e não representa
maturidade estatística.

Modelos disponíveis quando suas bibliotecas carregam e o treino conclui:

- Score Top, referência pelo score no universo de previsões antes dos pisos oficiais.
- Ridge Regression;
- Random Forest;
- Extra Trees;
- XGBoost;
- LightGBM;
- CatBoost;
- Ensemble, média dos scores dos modelos supervisionados disponíveis.

Os retornos previstos são convertidos em percentis para ordenação. O retorno
esperado agregado é a média das previsões disponíveis, identificada por
`modelo_projecao: Ensemble`. As janelas do Ensemble liberam essa projeção.
`modelo_lider` indica
o modelo com maior score para aquele ativo; não é uma promoção baseada no
melhor desempenho fora da amostra. Falhas de bibliotecas ou treino ficam nos
logs e podem deixar apenas parte dos modelos ou o baseline disponível.

## Saídas e métricas

```text
data/ml/model_predictions_fiis.parquet
data/ml/model_predictions_acoes.parquet
data/ml/model_performance.parquet
```

O cálculo comum de [métricas](https://github.com/italostatonato/stock-screener-automation/blob/main/src/ml_metrics.py) elege os **20 primeiros
de cada modelo** entre scores finitos, por nota decrescente e ticker em
ordem alfabética. A seleção precede a consulta dos resultados. O universo
interno pode conter papéis com liquidez não positiva. A tela recebe até 50 previsões
por classe, ordenadas pelo Ensemble ou, quando este falta, pelo Score Top.
Esse recorte é insuficiente para reconstruir o Top 20 de cada modelo.

Uma janela válida exige as **20 posições originais com retornos finitos
na mesma data de saída**, até o corte da análise. Não se substitui um
ausente pelo 21º. Descartar janelas incompletas ainda pode enviesar a amostra.

| Métrica | Base de cálculo |
|---|---|
| `Retorno_Top20` | Média simples dos 20 retornos de preço daquela janela. |
| `Hit_Rate_Top20` | Fração das 20 posições com retorno estritamente positivo. |
| `Spearman_IC` | Correlação de postos entre score e retorno em todos os pares válidos da mesma saída, inclusive fora do Top 20. |
| `Alpha_vs_Score_Top` | Diferença de retorno contra o Score Top com a mesma previsão e realização. Fica ausente sem par comparável. |
| `Janelas_Validas`, `Janelas_Alpha` | Contagens por modelo, classe e horizonte de janelas completas e de janelas com referência, respectivamente. |

O agregado usa médias das métricas disponíveis por janela. O histórico
`performance_historica` registra previsão, resultado e cobertura.
Janelas podem se sobrepor e não devem ser compostas como retorno acumulado.

### Carteira campeã e revisões

Por classe, concorrem modelos com pelo menos três janelas pareadas com
Score Top. Exigem-se ao menos três janelas na interseção da referência e
de todos esses concorrentes. Vence o maior excesso mediano nessa interseção,
com desempate pelo nome. O painel separa a última carteira realizada da
composição prevista para o corte, quando disponível. Liderar essa comparação
não implica liderar o indicador de confiança ou a nota de um papel.

Os snapshots originais ficam preservados. Para datas listadas no
[índice de revisões](https://github.com/italostatonato/stock-screener-automation/blob/main/docs/data/ml-audit/index.json), o navegador aplica
`ml-audit/YYYY-MM-DD.json` somente se a data coincidir e a versão de
auditoria for aceita. Falha no índice ou na revisão exigida bloqueia o
painel ML desse snapshot. As novas coletas usam o cálculo comum no exporter. Por exemplo, o
[snapshot de 28/12/2026](https://github.com/italostatonato/stock-screener-automation/blob/main/docs/data/2026-12-28.json) contém a auditoria na
própria seção de ML, com mínimo de três e meta de cinco janelas.

Na janela de 02 a 09/11/2026, os grupamentos de SEQL3 e TCSA3 mudaram a
unidade. Na mesma carteira do Random Forest, +823,83% passou a +5,00%.
A [auditoria](https://github.com/italostatonato/stock-screener-automation/blob/main/research/radar/ML_AUDITORIA.md) documenta os eventos,
a decomposição, a reprodução e o treino experimental isolado. Novos treinos
não substituem previsões registradas anteriormente.

## Status e proteção de projeções

Sem dados suficientes, a interface pode mostrar `Sem dados`, `Baseline` ou
`Aquecendo`. A disponibilidade operacional `Ativo` não comprova robustez.
A exibição marca modelos supervisionados com menos de três janelas como
`Em validação`.

A confiabilidade exige três janelas válidas, com meta de cobertura de cinco.
A projeção de retorno só é exibida com três janelas do mesmo modelo, classe e
horizonte e valor finito dentro de ±50%. O ranking experimental pode permanecer
visível enquanto a projeção está oculta. Fórmula e limites estão em
[Confiabilidade ML](https://github.com/italostatonato/stock-screener-automation/blob/main/docs/ML_CONFIDENCE.md).

## Evoluções pendentes

Separar treino e previsão e avaliar estabilidade,
turnover e desempenho em mais ciclos são próximos passos. Ainda não existe
regra implementada de promoção automática do modelo mais confiável ao ranking
oficial.
