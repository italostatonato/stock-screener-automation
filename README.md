# Radar Semanal

[![Radar Semanal](https://img.shields.io/badge/Radar%20Semanal-online-E3BE72)](https://italostatonato.github.io/stock-screener-automation/)
[![Python](https://img.shields.io/badge/python-3.11+-3776AB)](https://www.python.org/)
[![GitHub Actions](https://img.shields.io/badge/automation-GitHub%20Actions-24292F)](https://github.com/italostatonato/stock-screener-automation/actions)

Boletim quantitativo semanal de **FIIs** e **ações brasileiras**, com coleta de dados públicos, score multifatorial, histórico, backtest e dashboard web no Sites e no GitHub Pages.

**[Psyche e Radar Semanal](https://italostatonato.github.io/stock-screener-automation/)** · **[Histórico recalculado](https://italostatonato.github.io/stock-screener-automation/historico-recalculado.html)** · **[Guias](docs/DOCUMENTATION.md)**

O site no Sites está público e inclui contador de visitantes únicos por navegador.
Veja [acesso, atualização dos dados e funcionamento do contador](docs/SITE.md)
(informações do site verificadas em **29/12/2026**).

Revisão de **29/12/2026** sobre a implementação em `d55bac7` e a coleta `4b9a454`. O ranking público continua Top 20. A [verificação privada do Top 15](research/radar/PSYCHE_SOMBRA.md) preserva contagens, lacunas e versões em paralelo à coleta semanal. O [diagnóstico semanal da CVM](research/radar/PSYCHE_CVM_SEMANAL.md) mede a cobertura contábil para a revisão de quatro fatores em um fluxo independente. Veja o [registro da auditoria](docs/AUDITORIA.md) e o [procedimento de revisão](docs/DOCUMENTATION.md).

> Projeto educacional e analítico. Não constitui recomendação de investimento.

---

## Visão geral

A coleta é agendada **uma vez por semana, toda segunda-feira às 10h07 de Brasília** (`America/Sao_Paulo`, cron `7 13 * * 1`). Há tentativas de contingência às **10h17 e 11h17**, que não duplicam uma coleta válida da semana. O ranking fica disponível após o processamento e a publicação. O pipeline também aceita execução manual.

Os históricos são registrados por **data de execução**; arquivos `YYYY-MM-DD` não implicam coleta diária. Liquidez diária, CDI diário e variações em 24h são métricas das fontes. Os horizontes de ML de 7, 30, 60 e 90 dias são prazos de retorno futuro, não agendamentos.

A revisão de documentação e wiki é uma tarefa separada da coleta.

O fluxo atual combina:

- coleta semanal de FIIs no Fundsexplorer;
- coleta semanal de ações na tabela pública do Fundamentus;
- limpeza de números, percentuais e moedas no formato brasileiro;
- score de 0 a 100 calculado no universo completo;
- pisos de elegibilidade, seguidos de ordenação pelo score de sete fatores com pesos iguais;
- Top 20 FIIs e Top 20 ações;
- Excel semanal formatado;
- dashboard web com rankings, recorrência, indicadores, backtests, carteira híbrida e modelos ML;
- histórico consolidado em Parquet;
- arquivo bruto criptografado por coleta para recalcular regras no futuro;
- camada incremental em `data/lake/snapshots/YYYY-MM-DD/`;
- datasets derivados para Machine Learning;
- modelos ML em modo sombra para comparação contra o score atual;
- healthcheck de dados e reconstrução a partir do lake.

---

## Arquitetura

```text
main.py                         Orquestra o pipeline completo
config.yaml                     Caminhos, fontes, filtros e colunas
requirements.txt                Dependências Python

src/
  config.py                     Carrega config.yaml com caminhos portáveis
  scraper.py                    Coleta FIIs via Selenium e ações por tabela pública
  cleaner.py                    Limpeza e normalização de dados financeiros
  filters.py                    Elegibilidade e seleção pelo score já calculado
  scorer.py                     Score multifatorial 0-100
  storage.py                    Histórico Excel e snapshots
  formatter.py                  Formatação do Excel final
  market_data.py                IPCA, Selic, IGP-M, câmbio e cripto
  benchmark.py                  IBOV, IFIX, IMOB, CDI e séries de mercado
  backtest.py                   Backtest e carteira histórica Top 20
  backtest_engine.py            Backtest auditável com calendário, custos e cobertura
  observed_history.py           Recupera carteiras realmente publicadas
  point_in_time.py              Backfill mensal sem look-ahead com CVM + B3
  ml_storage.py                 Append dos históricos consolidados em Parquet
  dataset_builder.py            Feature engineering e targets futuros
  ml_models.py                  Modelos ML em modo sombra
  ml_events.py                  Unidades de preço e saídas por calendário da classe
  ml_metrics.py                 Janelas completas, métricas e carteiras campeãs
  portfolio_intervals.py        Retornos das carteiras entre coletas comuns
  ranking_history.py            Regra atual aplicada às coletas arquivadas
  ml_confidence.py              Maturidade, confiabilidade e janelas válidas
  ml_horizons.py                Identificação e isolamento de horizontes das previsões
  data_lake.py                  Camada incremental, manifesto e qualidade
  delivery.py                   Entrega opcional do Excel e log de auditoria
  exporter.py                   JSON do dashboard

docs/
  index.html                    Dashboard web estático
  data/index.json               Índice de snapshots do dashboard
  data/YYYY-MM-DD.json          Payload por data de execução (America/Sao_Paulo)
  ARCHITECTURE.md               Arquitetura técnica
  ML_PIPELINE.md                Pipeline de Machine Learning
  ML_CONFIDENCE.md              Fórmula de confiabilidade e limites de exibição
  METHODOLOGY.md                Score, elegibilidade e fontes de dados
  DASHBOARD.md                  Telas, carteira híbrida e simulador
  SITE.md                       Site no Sites, dados, visitantes e publicação
  BACKTEST_RETROATIVO.md        Histórico observado e simulações point-in-time
  OPERATIONS.md                 Operação, validação e troubleshooting
  DOCUMENTATION.md              Revisão e publicação da documentação e da wiki
  wiki/                         Cópia versionada das páginas da wiki

data/
  old/                          Históricos Excel Top 20
  output/                       Excel final por execução
  delivery/                     Log das entregas locais
  ml/                           Históricos, datasets e previsões ML
  backtest/                     Carteiras históricas
  point_in_time/                Rankings retroativos sintéticos, isolados do observado
  lake/                         Fonte incremental oficial
    manifest.json               Manifesto global do lake
    quality_report.json         Último relatório de qualidade
    snapshots/YYYY-MM-DD/       Snapshot por data de execução

scripts/
  healthcheck_data.py           Validação de dados, duplicatas e dashboard
  rebuild_from_lake.py          Reconstrução de derivados a partir do lake
  build_observed_history.py     Consolida o histórico realmente observado
  build_point_in_time_history.py Backfill mensal de FIIs desde 2021
  run_observed_backtest.py      Backtest das carteiras publicadas
  run_point_in_time_backtest.py Backtest do histórico sintético point-in-time

tests/                          Testes automatizados
.github/workflows/
  run_screener.yml              Automação semanal via GitHub Actions
  tests.yml                     Testes em pushes e pull requests
```

---

## Pipeline semanal

1. Carrega `config.yaml` e configura logs.
2. Coleta FIIs. Na nuvem, guarda a entrada bruta antes da limpeza e do score. Calcula o Top N.
3. Coleta ações. Na nuvem, guarda a resposta original e a entrada do ranking antes do score. Calcula o Top N.
4. Após validar os dois rankings, atualiza históricos Excel e universos ML.
5. Coleta indicadores e benchmarks e calcula o backtest legado de FIIs.
6. Atualiza a carteira histórica e salva o snapshot incremental no lake.
7. Reconstrói históricos consolidados e carteira a partir do lake.
8. Gera targets de 7, 30, 60 e 90 dias e executa os modelos sombra em **7d**.
9. Gera o Excel formatado e exporta o JSON, o índice e o histórico compacto de KPIs.
10. Verifica a qualidade e a presença do snapshot da execução.
11. Atualiza as duas classes em `docs/data/historico/coletas.json` se a série já estiver inicializada.
12. Copia o Excel para o destino local quando configurado.

Falhas no lake, na reconstrução, na exportação ou checagens com `error`
interrompem a execução. Indicadores, ML sombra e entrega opcional podem falhar
com registro em log. Um erro ao construir datasets impede treinar dados antigos.
Reexecutar no mesmo dia substitui o ranking Excel daquela data.

A coleta do BCB tenta até três vezes em falhas temporárias, com pausas de 1s
e 2s. A rotina semanal atualiza os intervalos entre coletas no snapshot.
A simulação histórica e as referências de comparação têm cortes próprios.
Veja [operação e diagnóstico](docs/OPERATIONS.md).

O score é calculado no universo completo **antes** dos filtros. Cada classe usa
sete indicadores com peso `1/7`; dados ausentes recebem percentil neutro 50.
A seleção aplica os pisos de `config.yaml`, ordena por score decrescente e
desempata pelo ticker. Ações também são deduplicadas por empresa. Os limites
de DY, liquidez e patrimônio/valor de mercado são estritos (`>`); pode haver
menos de 20 aprovados. Veja a [metodologia completa](docs/METHODOLOGY.md).

---

## Site no Sites

O [Radar Semanal no Sites](https://radar-semanal-italo.italo-st.chatgpt.site/) replica a interface do dashboard,
com guia para iniciantes, rankings de ações e FIIs, indicadores, carteira híbrida,
simulador e modelos ML em modo sombra. O servidor espelha o HTML, os dados e os
recursos públicos do GitHub Pages a cada acesso. Enquanto a aba está visível,
verifica mudanças a cada 60 segundos e recarrega ao detectar uma nova versão,
aguardando o término da edição de campos e tentando preservar a navegação e a
simulação. Se a fonte falhar, tenta a cópia incluída na publicação e informa essa
condição. A coleta continua semanal; essa verificação não coleta nem recalcula
rankings. O Worker, o contador, as adaptações próprias e a cópia de contingência
continuam exigindo publicação no Sites. Os detalhes e limites do espelhamento
estão no [guia do site](docs/SITE.md).

O rodapé mostra **Visitantes únicos**, contados por navegador desde **29/09/2026**.
Recarregar ou retornar com o mesmo cookie não aumenta o total. A contagem é
persistida no servidor e abrange somente o endereço no Sites. Limpar cookies,
usar navegação privada ou outro navegador pode gerar um novo visitante.
Detalhes e manutenção em [Site no Sites e contador de visitantes](docs/SITE.md).

## Dashboard

O [site da Psyche](https://italostatonato.github.io/stock-screener-automation/) abre em **Sobre a Psyche** e tem sete abas:

- **Sobre a Psyche:** método, materiais e jornada de organização, reserva pelo custo fixo, investimento e rebalanceamento.
- **Comece Aqui:** conceitos, score, diversificação e fontes.
- **Radar Semanal:** entradas, saídas, mudanças de posição, seleção atual e desempenho.
- **Carteira Híbrida:** quatro blocos (Ações BR, FIIs, CDI e IVVB11), cinco perfis e dois simuladores separados: aporte inicial e rebalanceamento trimestral sem vendas.
- **Modelos ML:** rankings e métricas em modo sombra. Não escolhem o Top 20 oficial.
- **Top 20:** ações, FIIs e recorrentes, com fichas por ativo quando há dados publicados.
- **Indicadores:** macroeconomia, câmbio, cripto e benchmarks. A Frankfurter compara o câmbio com a referência anterior, com data, não com uma janela deslizante de 24h.

O ranking e as fichas usam as capturas do Radar. Os gráficos de desempenho abrem em **Simulação retrospectiva**, com rankings reconstruídos, dados revistos e execução teórica no fechamento do primeiro pregão da semana. **Coletas do Radar** usa preços de tela das carteiras conciliadas desde 31/08/2026. **Carteiras legadas** preserva separadamente os sinais anteriores cujas composições diferem dos rankings recalculados. Cada intervalo exige as 20 posições por classe.

**Tudo** pesquisa todo o período e lista os trechos contínuos com suas datas e variações. O painel abre o trecho com mais pontos, preferindo o mais recente em caso de empate. Ao escolher outro, mudam juntos curva, referências, resumo, consulta por data e CSV. O retorno de preço do Top 20 e o retorno total de IBOV e IFIX aparecem separadamente.

Os Top 20 medem variação de preço com ajustes de quantidade conhecidos, sem proventos em dinheiro, custos ou impostos. A carteira 50/50 recompõe as metades por semana. A **Híbrida** aplica os pesos no início de cada trecho e deixa os blocos variarem, sem aportes posteriores ou vendas entre eles. A revisão trimestral usa o caixa informado em um simulador separado.

As comparações usam IBOV e IFIX de retorno total e CDI acumulado do início inclusive ao fim exclusive. Não se prolonga o CDI ausente. XFIX11 é uma aproximação usada em campos antigos e no motor de pesquisa. Consulte [premissas e CSV](docs/DASHBOARD.md) e [auditoria das curvas](research/radar/RETORNOS.md).

O [histórico recalculado de ações e FIIs](https://italostatonato.github.io/stock-screener-automation/historico-recalculado.html) separa a regra aplicada às coletas do Radar da simulação retrospectiva com dados revistos. As coletas avançam com a rotina semanal. Em 28/12/2026 eram 66 datas de ações e 70 de fundos. A simulação cobre 279 semanas de ações desde 23/08/2021 e 477 de FIIs desde 06/11/2017, até 21/12/2026. IBOV e IFIX nas curvas têm corte em 21/12. O CDI das coletas chegou a 28/12 por conciliação posterior da série 12 do Banco Central e passa a ter atualização semanal condicionada à integridade das taxas. Há filtros de data, gráfico de corte, cobertura do DY e CSV por classe e origem. Veja a [auditoria e reprodução](research/radar/PUBLICACAO.md).

## Camada de dados

O projeto organiza os dados nas seguintes camadas:

### 1. Lake incremental

Fonte oficial para crescimento de longo prazo:

```text
data/lake/snapshots/YYYY-MM-DD/
  fii_universe.parquet
  acoes_universe.parquet
  top_fiis.parquet
  top_acoes.parquet
  carteira.parquet
  manifest.json
```

Também existem:

```text
data/lake/manifest.json
data/lake/quality_report.json
```

### 2. Parquets consolidados

Compatibilidade e consumo rápido:

```text
data/ml/historico_fiis.parquet
data/ml/historico_acoes.parquet
data/ml/dataset_fiis.parquet
data/ml/dataset_acoes.parquet
data/backtest/carteiras_historicas.parquet
```

### 3. JSONs do dashboard

Camada leve para frontend:

```text
docs/data/index.json
docs/data/YYYY-MM-DD.json
```

Os JSONs são uma saída de apresentação. O lake conserva o universo normalizado observado, não todas as respostas brutas dos provedores. O [arquivo bruto criptografado](RAW_ARCHIVE.md) guarda as entradas das novas coletas, fora do site.

### 4. Histórico retroativo e backtests auditáveis

O motor de backtest distingue duas naturezas sem misturá-las. A página de recálculo de ações e FIIs e as curvas do dashboard têm critérios próprios.

- `OBSERVADO`: carteira que foi efetivamente publicada na data registrada;
- `SIMULADO_POINT_IN_TIME`: ranking reconstruído depois, usando apenas informação que já estava pública na data do sinal.

Para reconstruir e testar:

```powershell
python scripts/build_observed_history.py
python scripts/run_observed_backtest.py
python scripts/build_point_in_time_history.py --start 2021-01-01
python scripts/run_point_in_time_backtest.py
```

O motor entra no pregão seguinte ao sinal, usa preços ajustados, equal weight,
10 bps de custo por turnover por padrão e audita ativos sem preço. Veja
[Histórico retroativo e backtest](docs/BACKTEST_RETROATIVO.md) para premissas,
saídas e limitações. Esses scripts são executados separadamente; o workflow
semanal não reconstrói automaticamente o histórico point-in-time.

---

## Machine Learning em modo sombra

Os modelos rodam sem substituir o ranking oficial. Eles são usados para aprender, comparar e medir performance contra o score atual.

Modelos atuais:

- Score Top, referência por nota no universo de previsões antes dos pisos do ranking oficial.
- Ridge Regression;
- Random Forest;
- Extra Trees;
- XGBoost;
- LightGBM;
- CatBoost;
- Ensemble médio.

Arquivos gerados:

```text
data/ml/model_predictions_fiis.parquet
data/ml/model_predictions_acoes.parquet
data/ml/model_performance.parquet
```

Métricas monitoradas:

- retorno médio dos Top 20 escolhidos pelo modelo;
- hit rate;
- Spearman IC;
- diferença de retorno contra o Score Top em janelas comparáveis.
- número de janelas válidas;
- status de maturidade.

O pipeline principal e o rebuild treinam em **7d**, alinhados ao dashboard.
Os datasets também guardam targets de 30, 60 e 90 dias. Cada previsão conserva
seu `Horizonte`: previsões históricas de 30d não são reaproveitadas como 7d.
O ranking ML usa a data do snapshot; sem previsão correspondente, mostra o
baseline atual. O treino só usa targets realizados até a data da previsão.

A avaliação fixa os 20 primeiros de cada modelo no universo completo de previsões.
A saída é a primeira coleta da classe entre D+7 e D+13 dias corridos.
Exigem-se **20 retornos válidos na mesma data**, sem substituir ausentes.
Comparam-se quantidades equivalentes após grupamentos e desdobramentos conhecidos.
O recorte de até 50 linhas públicas não basta para refazer as carteiras de cada modelo.

A confiança exige **3 janelas válidas** e tem meta de **5** para cobertura.
Exibir uma projeção requer ao menos três janelas do mesmo modelo, classe e
horizonte e valor finito de até **50%** em módulo. Os campeões usam o excesso
mediano em pelo menos três janelas comuns. A [reavaliação de ML](research/radar/ML_AUDITORIA.md)
preserva previsões originais e só é aplicada ao snapshot da mesma data.
Detalhes em [Pipeline ML](docs/ML_PIPELINE.md) e
[Confiabilidade ML](docs/ML_CONFIDENCE.md).

---

## Automação

O [Weekly FII Screener](.github/workflows/run_screener.yml) testa e coleta
às segundas-feiras a partir das **10h07 de Brasília**, com tentativas às
**10h17 e 11h17**. Se já existe um snapshot válido da semana, usa os dados
salvos. Quando coleta, valida o snapshot e commita `docs/data/`,
`data/lake/`, `data/ml/`, `data/backtest/` e `data/delivery/`.

O [Publish Radar Dashboard](.github/workflows/publish_dashboard.yml) exige que o workflow Weekly conclua com sucesso. Publica a revisão correspondente
no GitHub Pages e verifica o índice e o conteúdo do snapshot no Pages e no Sites.
Pushes relevantes na `main` também acionam esse caminho após os testes.

O disparo manual do Weekly preserva a coleta válida da semana e oferece
a opção **Republicar a última coleta salva**. A verificação independente
de segunda às 12h43 e 17h43 e terça às 09h37 acompanha snapshot, arquivo
criptografado e paridade da publicação. Em modo manual, só consulta o estado.
Consulte os procedimentos e a retenção de artefatos em
[Operação do Radar](docs/OPERATIONS.md).

A revisão documental não altera horários ou agenda. Veja [Manutenção da documentação](docs/DOCUMENTATION.md).

---

## Setup local

Use Python 3.11 ou superior, Git e Google Chrome instalado para a coleta de
FIIs. Node.js 24 é a versão definida no workflow de testes.
Ele permite executar os testes JavaScript do simulador e da renderização;
o dashboard é estático e não exige Node para servir os arquivos.

```bash
git clone https://github.com/italostatonato/stock-screener-automation.git
cd stock-screener-automation
python -m venv .venv
```

### Windows

```powershell
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python main.py
```

### Linux/macOS

```bash
source .venv/bin/activate
python -m pip install -r requirements.txt
python main.py
```

### Destino local opcional do Excel

O `config.yaml` é versionado e não contém caminho de máquina de ninguém. Para
copiar o Excel final para uma pasta sincronizada (OneDrive, Dropbox, rede),
defina a variável de ambiente antes de rodar:

```powershell
$env:SCREENER_EXCEL_OUTPUT_DIR = "C:/Users/<voce>/OneDrive/Tabelas Acoes/Recomendacoes"
```

```bash
export SCREENER_EXCEL_OUTPUT_DIR="$HOME/OneDrive/Tabelas Acoes/Recomendacoes"
```

Sem a variável, a cópia local é pulada e o Excel continua em `data/output/`.

### Fonte de ações sem custo

Por padrão, as ações são coletadas da tabela pública do
[Fundamentus](https://www.fundamentus.com.br/resultado.php), em **uma requisição
por tentativa**, sem conta ou token. A configuração permite até cinco
tentativas para falhas temporárias de conexão, resposta ou HTTP 408/429/5xx,
com intervalos de 30s, 60s, 120s e 120s. O limite de conexão é 10s e o de
resposta é 30s; erros definitivos, como HTTP 403/404 e certificado inválido,
interrompem a coleta. Ela fornece cotação,
múltiplos, margens, ROIC/ROE, liquidez de dois meses, patrimônio, dívida
líquida e crescimento de receita.

O projeto calcula o ROA por `P/Ativo ÷ P/L` e o valor de mercado por
`P/VP × Patrimônio Líquido`. A coluna legada
`Passivo/Patrimônio Líquido` passa a receber `Dívida Líquida/Patrimônio`, que
é o indicador efetivamente disponibilizado pela fonte; ela não participa do
score atual. Não é necessário configurar `BRAPI_TOKEN` nem mantê-lo nos
Secrets do GitHub para a execução padrão.

A coluna legada `Volume Diário Médio (3 meses)` recebe `Liq.2meses` do
Fundamentus; a janela da fonte padrão é de **dois meses**. `RPL` corresponde
a ROE e `ROInvC` a ROIC. A coleta complementar de nomes ainda pode consultar
a listagem pública da brapi e a busca do Yahoo, sem trocar a fonte dos fundamentos.

A brapi continua disponível apenas como alternativa opcional: defina
`acoes_source: "brapi"` no `config.yaml` e forneça `BRAPI_TOKEN` com acesso
aos fundamentos exigidos pelo coletor. O código dessa alternativa foi escrito
para o plano Pro; ela não integra a execução padrão sem credenciais.

---

## Validação local

Rodar testes:

```bash
python -m pytest tests/ -v
```

Rodar healthcheck:

```bash
python scripts/healthcheck_data.py --read-only
```

Sem `--read-only`, o healthcheck atualiza o manifesto do lake, o índice do dashboard e o relatório
de qualidade. Com `--read-only`, compara o índice aos arquivos e valida os
JSONs sem escrever. `error` encerra com código 1; `ok` e `warn`, com 0. Consulte
[Operação](docs/OPERATIONS.md) antes de rodar comandos que reconstroem derivados.

Reconstruir derivados a partir do lake:

```bash
python scripts/rebuild_from_lake.py
```

Testar dashboard localmente:

```bash
python -m http.server 8000
```

Acesse:

```text
http://localhost:8000/docs/
```

---

## Cuidados importantes

- Não sobrescrever a pasta `data/` em pacotes visuais.
- Antes de mudanças estruturais, fazer backup de `data/`.
- `data/lake/` é a fonte incremental oficial.
- Preserve as previsões registradas em `data/ml/`. Reconstruir os datasets do lake ou simular outro treino não recupera as previsões emitidas na época.
- `docs/data/` deve conter apenas payloads leves para o dashboard.
- Parquets e Excel são binários; não revisar por diff textual.
- Sempre rodar `pytest tests/ -v` e `python scripts/healthcheck_data.py` antes de subir mudanças estruturais.
- Não commitar `backups/`.
- Evitar mudar nomes de colunas sem atualizar todo o pipeline.

---

## Limitações e próximos passos

- Separar treino e previsão e avaliar estabilidade após a transição operacional para 7d.
- Validar modelos em mais janelas e definir um critério de promoção. O campo
  `modelo_lider` atual não substitui automaticamente o ranking oficial.
- Completar a base histórica auditável de ações; o backfill point-in-time
  disponível hoje cobre FIIs e tem limitações de cobertura e de indicadores.
- Melhorar cobertura de preços de ativos renomeados/extintos e manter explícita
  a diferença entre retorno de preço, retorno ajustado e simulação de aporte.
- Avaliar particionamento ou armazenamento externo se os binários versionados
  crescerem demais.
- A entrega remota por Microsoft Graph permanece futura; hoje a cópia do Excel
  depende de uma pasta local sincronizada.

---

## Uso e licenciamento

Projeto pessoal para estudo, portfólio e análise quantitativa. O repositório
não contém um arquivo de licença geral. A licença MIT da dependência IMask
está em `docs/assets/vendor/imask-LICENSE.txt` e se aplica a essa dependência.
Uso por terceiros deve considerar as limitações das fontes e as premissas
metodológicas documentadas.
