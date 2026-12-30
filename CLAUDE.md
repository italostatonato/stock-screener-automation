# Radar Semanal — Contexto para assistentes de IA

Revisado em 29/12/2026 contra a implementação da `main` em `d55bac7`.
O [diagnóstico CVM](research/radar/PSYCHE_CVM_SEMANAL.md) roda em paralelo. Ele não aprova a classificação Top 15. Preserve a série Top 20 e seus brutos. Confira o [fluxo de evidências e cópia privada](research/radar/PSYCHE_SOMBRA.md) antes de alterar artefatos ou vínculos entre execuções. A verificação dos dois endereços inclui o gráfico e os avisos do ML na réplica, além dos dados.
Consulte [o procedimento de revisão](docs/DOCUMENTATION.md).

## Projeto e documentação

Screener semanal de FIIs e ações brasileiras com score, Top 20, Excel,
dashboard, lake incremental, backtests e ML em modo sombra.

Coleta agendada: segunda-feira, 10h07 de Brasília. A revisão documental é separada. Snapshots são por data de execução, inclusive manual.
Liquidez diária, CDI diário, variações em 24h e horizontes ML em dias não
significam que os rankings sejam atualizados diariamente. Revise também textos
da interface, docstrings e descrições exportadas ao conferir a cadência.

- [Site Radar Semanal](https://radar-semanal-italo.italo-st.chatgpt.site/)
- [Dashboard no GitHub Pages](https://italostatonato.github.io/stock-screener-automation/)
- [Repositório](https://github.com/italostatonato/stock-screener-automation)
- [Wiki](https://github.com/italostatonato/stock-screener-automation/wiki)

Projeto educacional e analítico, não uma recomendação de investimento.
O [README](README.md) orienta o setup. Consulte os guias de
[arquitetura](docs/ARCHITECTURE.md), [metodologia](docs/METHODOLOGY.md),
[dashboard](docs/DASHBOARD.md), [ML](docs/ML_PIPELINE.md),
[confiabilidade](docs/ML_CONFIDENCE.md), [backtests](docs/BACKTEST_RETROATIVO.md)
e [operação](docs/OPERATIONS.md). A wiki também tem cópia em `docs/wiki/`.

O [site no Sites](docs/SITE.md) é uma publicação
separada e pública cujo servidor espelha o HTML, os dados e os recursos do
GitHub Pages, com cópia incluída para contingência. A aba visível verifica a
versão a cada 60 segundos e pode recarregar, aguardando a edição de campos.
Isso não muda o cron da coleta. O rodapé conta navegadores únicos desde
29/09/2026, com cookie e persistência no servidor. Worker, contador, adaptações
próprias e cópia de contingência são mantidos e publicados no projeto do Sites;
um clone deste repositório não inclui esse código. O HTML original atualizado
no Pages chega pelo espelhamento sem nova publicação no Sites.

## Princípios

1. **Preservar histórico.** Faça backup antes de alterar/reprocessar `data/`.
   Preserve também `docs/data/` se for reescrever snapshots.
2. **Lake como fonte oficial observada.** Históricos consolidados são derivados;
   dados sintéticos point-in-time ficam separados.
3. **Dashboard leve.** Exporte JSONs prontos para apresentação; o navegador
   pode calcular alocações e simulações a partir deles.
4. **ML em modo sombra.** Modelos não substituem o ranking oficial.
5. **Operação padrão gratuita.** Não introduza APIs, serviços ou cloud pagos.
6. **Testar antes de publicar.** Rode `python -m pytest tests/ -v` e o
   healthcheck. Em inspeções, use `python scripts/healthcheck_data.py --read-only`
   para preservar manifesto, índice e relatório.

## Regras implementadas

- FIIs: Fundsexplorer via Selenium/Chrome, ou Excel local quando presente.
- Ações: tabela HTTP do Fundamentus; brapi/investsite são alternativas.
  Até cinco tentativas em falhas transitórias, com pausas de 30/60/120/120s,
  conexão limitada a 10s e resposta a 30s. HTTP 403/404 e TLS inválido não repetem.
- Score no universo completo, antes da seleção: sete fatores por classe,
  peso `1/7`, percentis invertidos para menor-é-melhor e nota neutra 50
  para dado ausente.
- Pisos de elegibilidade com limites estritos `>`, ordem por score e ticker,
  até 20 selecionados. Ações são deduplicadas por empresa.
- Não há filtro de quartis nem fallback automático para completar Top 20.
- `Volume Diário Médio (3 meses)` recebe a liquidez de dois meses do
  Fundamentus; `RPL` é ROE e `ROInvC` é ROIC.
- Nos comparativos de desempenho, IFIX e IBOV vêm dos índices de retorno total. XFIX11 é a aproximação dos campos legados e do motor de pesquisa.
- A data oficial dos snapshots e logs usa `America/Sao_Paulo`.

A carteira híbrida possui quatro blocos, cinco perfis, pesos editáveis com
total de 100% e simulação de compras em unidades inteiras. Aporte padrão
R$ 10.000 e mínimo R$ 1.000. Os gráficos temporais iniciam em 3M.
A curva da Híbrida usa frações ideais e pesos iniciais de cada trecho.
Os blocos oscilam sem novos aportes ou vendas entre blocos. Os Top 20
giram internamente. A carteira mista restaura 50/50 por semana. O simulador
trimestral distribui aportes e proventos líquidos já recebidos sem vendas.

A coleta BCB de indicadores e benchmarks tenta até três vezes em falhas
temporárias, com pausas de 1s e 2s. As referências das curvas de desempenho
são outro conjunto de dados, em `docs/data/historico/indices.json`.

O dashboard tem sete abas: Sobre a Psyche (a inicial), Comece Aqui, Radar
Semanal, Carteira Híbrida, Modelos ML, Top 20 e Indicadores. O Top 20 reúne
Ações, FIIs e Recorrentes. Comece Aqui tem conceitos, glossário, fontes, dados
do projeto e a explicação do score, com exemplo
numérico dos sete percentis e a média final, além de elegibilidade e histograma.
A tabela de DY mostra 10 valores ordenados: DY de 9% na 8ª posição vale 80;
em outro grupo, o mesmo DY na 5ª posição vale 50. Sem empates, o menor DY
recebe 100/N pontos e o maior recebe 100; os pesos e o algoritmo são preservados.
A explicação não depende dos snapshots; o histograma usa os dados carregados.
Os sete tópicos principais de Comece Aqui começam recolhidos em `details/summary`,
com seta, teclado e abertura automática por atalhos ou links diretos. Ao abrir,
o histograma é redimensionado. A escolha dos até 20 ativos é contextualizada por
Tang (2004) e Rabelo et al. (2007), sem um corte universal em 17 nem promessa de
redução do risco total. Aplicar o mesmo limite a FIIs é adaptação do projeto.
A curva didática `100/n` normaliza o risco diversificável em variância, sem
estimar risco dos ativos reais. Tem controle de 1–100 ativos, referência em 20 e CSV;
é inicializada sem depender dos snapshots e permanece dentro do tópico recolhível.
Ao explicar indicadores,
diferencie referências de produtos, preço de proventos e histórico de previsão.

Os períodos são 1M, 3M, 6M, 12M, 18M, 24M e Tudo.
[Curvas de desempenho](docs/assets/psyche/retornos.js) separam três origens.
A simulação retrospectiva, padrão, usa rankings revistos e negociação
teórica no fechamento do primeiro pregão da semana. Coletas do Radar usa
preços de tela a partir de 31/08/2026. Carteiras legadas preserva as composições anteriores, divergentes dos rankings recalculados. As três exigem as 20 posições
comparáveis de cada classe envolvida, com ajuste de quantidade quando
identificado. Os Top 20 excluem proventos em dinheiro, custos e impostos.
O painel usa um único trecho contínuo por vez para curva, cartões, consulta e CSV. O padrão é o maior por pontos e, em empate, o mais recente. Não calcule excesso do retorno de preço sobre um índice de retorno total.

O CDI da curva compõe o SGS 12 de início inclusive a fim exclusive.
Não extrapole a série nem copie a última taxa. A Híbrida exige intervalos
de ações e FIIs em comum e níveis do CDI e IVVB11 nas datas exibidas
quando têm peso. O macro pode alinhar em degraus mantendo a referência
mensal. No ML distinga data de previsão e data de resultado. Há CSV nas
tabelas, gráficos e na distribuição da carteira.

## Pipeline e dados

`main.py`: configuração → FIIs → ações → indicadores/benchmarks → carteira
histórica → lake → reconstrução de consolidados → datasets/ML → Excel/JSON
→ qualidade → atualização de `historico/coletas.json` se inicializado → entrega opcional.

Top vazio ou falha de ações interrompe antes das escritas de histórico.
Falhas de lake, reconstrução, exportação ou qualidade com `error` interrompem
a execução. Indicadores, ML e entrega opcional possuem tratamento por log.
O ranking Excel substitui a composição completa de cada data recebida.

```text
data/lake/snapshots/YYYY-MM-DD/       fonte oficial observada por data
data/ml/                            históricos, datasets, previsões e performance
data/backtest/                      carteira, preços e backtests observados
data/point_in_time/                  pesquisa sintética isolada
data/old/ e data/output/             Excel local, ignorado pelo Git
data/delivery/                      auditoria da entrega
docs/data/                          payloads e índice do dashboard
```

Chaves sem nulos/duplicatas:

- FIIs: `Data_Execucao` + `FUNDOS`.
- Ações: `Data_Execucao` + `Ação`.
- Carteiras: `Data_Carteira` + `Tipo` + `Ticker`.

O esquema da carteira inclui `Preco_Entrada`, `Score` e `Posicao`.
Preserve a grafia `Ação`; variantes são compatibilidade de leitura.
Novas execuções precisam dos tipos FII e ACAO. Exceções históricas conhecidas
são registradas em `data/lake/known_incomplete_snapshots.json`.

## ML: horizontes e limites

Datasets possuem targets de 7, 30, 60 e 90 dias corridos.
`run_ml_pipeline()`, `main.py` e o rebuild usam 7d. Targets de treino precisam
estar realizados até a data prevista. Previsões preservam seu `Horizonte`.
O exporter declara principal 7d, estratégico 30d e histórico realizado de 7d;
a performance agregada mantém seu próprio `Horizonte`.
Não apresente métricas de horizontes diferentes como equivalentes.

Modelos: Score Top, Ridge, Random Forest, Extra Trees, XGBoost, LightGBM,
CatBoost e Ensemble. O mínimo de treino é 20 linhas e uma data anterior.

Cada saída usa a primeira coleta da classe em D+h a D+h+6 dias corridos.
Fixe os 20 primeiros por score e ticker no universo completo de previsões.
Sem 20 retornos válidos na mesma data, descarte a janela sem reposição.
O Score Top de referência precede os pisos oficiais. Consulte
[unidades e métricas](research/radar/ML_AUDITORIA.md) antes de tratar
saltos de preço. Preserve as previsões originais. As revisões em
`docs/data/ml-audit/` valem só para o snapshot da mesma data.

A confiança exige **três janelas válidas**, com meta de cinco. A projeção
exige três do mesmo modelo, classe e horizonte e valor finito até ±50%.
O campeão por classe usa excesso mediano em pelo menos três janelas
comuns. Nem o campeão nem `modelo_lider` substituem o ranking oficial.

## Workflow e manutenção

Não publique a chave privada nem o bruto em claro. O workflow arquiva ações e FIIs antes dos filtros e do score em dois envelopes criptografados. O [arquivo bruto](RAW_ARCHIVE.md), o lake observado e o histórico recalculado não são substitutos entre si. Em `docs/data/historico/`, `coletas.json` reaplica a regra às bases arquivadas. `simulacao.json` contém rankings reconstruídos usados na curva retrospectiva de `retornos.json`. As duas séries ficam fora do treino e do lake observado.


`Weekly FII Screener` roda às segundas-feiras, às 10h07 de Brasília, com
tentativas às 10h17 e 11h17. O Weekly automático ou manual reaproveita um snapshot válido
da mesma semana e bloqueia índice inválido. A verificação independente
de segunda às 12h43 e 17h43 e terça às 09h37 confere coleta, envelopes e
paridade. O modo manual de verificação é somente leitura. Pushes relevantes na `main` e a opção manual de republicação
executam os testes e usam os dados salvos. A coleta commita os dados e retém
artefatos de saída por 90 dias e logs de falha por 30 dias.

`Publish Radar Dashboard` usa `workflow_run` para publicar o `GITHUB_SHA`
da execução de publicação. O job compara o identificador da revisão, o índice e
os hashes do snapshot, das classificações e dos arquivos de auditoria indicados no marcador de publicação em Pages e Sites. O workflow `tests.yml` valida pushes de
código e pull requests. Os testes usam Python 3.11 e Node 24.

O Radar Semanal mostra até 20 ativos por classe em cartões uniformes com posição,
ticker e score, sem preço. O gráfico de desempenho permite Ações, FIIs ou
Ações + FIIs (50/50), com CDI, IFIX e IBOV como referências.

A revisão documental não depende de executar a coleta. Procedimento em
[Manutenção da documentação](docs/DOCUMENTATION.md).

Ao alterar comportamento, atualize README, este contexto, guias e wiki.
Mudanças visuais normalmente envolvem `docs/index.html` e, quando preciso,
`src/exporter.py`; inclua testes ou assets somente quando a mudança exigir.
Não adicione caminhos pessoais a `config.yaml`, não commite backups e
preserve trabalhos locais de outras tarefas. Publicar `docs/wiki/` no projeto
não publica a wiki: ela tem repositório Git separado.
