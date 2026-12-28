# Manutenção da documentação e da wiki

[Versão canônica no repositório](https://github.com/italostatonato/stock-screener-automation/blob/main/docs/DOCUMENTATION.md).

Revisão editorial de **28/12/2026**. Estado do código e evidências: [Auditoria](https://github.com/italostatonato/stock-screener-automation/blob/main/docs/AUDITORIA.md).

## Agendamento e publicação atuais

O Radar coleta às segundas às 10h07 de Brasília, com contingências às 10h17 e 11h17. A manutenção dos guias é independente do cron. Consulte os filtros no workflow Weekly e as condições de deploy em [Operação](https://github.com/italostatonato/stock-screener-automation/blob/main/docs/OPERATIONS.md). Alterar somente Markdown não refaz a coleta nem o histórico.

Os guias em docs são a referência junto ao código. A wiki do GitHub mantém um repositório separado. A réplica Sites acompanha o Pages pela origem, mas não compartilha o código do seu contador.

## Escopo e fontes de verdade

A revisão compara o código com o README, os guias de `docs/`, `CLAUDE.md` e
todas as páginas da wiki. Afirmações sobre comportamento atual devem ter
evidência em código, configuração ou teste verificável.

- `main.py`: ordem do pipeline, data/fuso, falhas obrigatórias e chamadas ML.
- `config.yaml`: caminhos, fontes, retries, pisos e Top N.
- `src/scorer.py` e `src/filters.py`: fatores, pesos, dados ausentes,
  limites estritos e deduplicação por empresa.
- `src/scraper.py`, `src/market_data.py` e `src/benchmark.py`: fontes,
  aliases, proxies e alternativas.
- Confira em `src/dataset_builder.py`, `src/ml_events.py`, `src/ml_models.py`,
  `src/ml_metrics.py`, `src/ml_confidence.py` e `src/exporter.py` as datas,
  os ajustes de quantidade, os 20 retornos na mesma saída, as três janelas
  mínimas e os limites de exibição.
- Compare `src/portfolio_intervals.py`, `src/ranking_history.py`,
  `research/radar/retornos.py`, `research/radar/referencias.py` e
  `docs/assets/psyche/retornos.js` para separar rankings, origens de retorno,
  cortes das referências, rupturas e revisões de ML por data.
- `docs/index.html`: telas, perfis híbridos, limites do aporte, premissas e
  textos sobre frequência de atualização.
- Docstrings, comentários de configuração, aba Premissas do Excel e
  descrições exportadas: também podem reapresentar explicações antigas.
- `src/data_lake.py`, `src/delivery.py`, `src/backtest_engine.py`,
  `src/observed_history.py`, `src/point_in_time.py` e `scripts/`: dados,
  entrega, reconstrução, backtests e comandos.
- Cruze `run_screener.yml`, `check_weekly.yml`, `publish_dashboard.yml`
  e `scripts/dashboard_release.py` com o guia de operação para distinguir
  coleta, verificação, recuperação, republicação e permissões.

Apresentações, planos e relatórios de QA com data são registros de entregas.
Não devem ser reescritos como documentação operacional nem incluídos por
acidente numa atualização documental.

## Como revisar referências à frequência

Pesquisar `diário`, `diária`, `diariamente`, `daily`, `todos os dias` e
expressões semelhantes em Markdown, HTML, Python, YAML e strings de JSON.
Interpretar cada ocorrência antes de alterar:

- coleta e ranking: semanais, segunda-feira às 10h07 de Brasília, ou manuais;
- históricos: por data de execução, sem pressupor um registro por dia;
- tendências dos cards entre coletas disponíveis. O Radar Semanal busca
  uma referência de pelo menos sete dias antes;
- indicadores de mercado: a frequência da métrica permanece a da fonte;
- horizontes ML: dias corridos de retorno futuro, não agenda de execução;
- revisão documental: atividade separada da coleta, não agendada pelo Git deste projeto.

Neste check recorrente, preservar os dados e as evidências históricas.
Rótulos antigos nos JSONs devem ser identificados como metadados de época,
não como descrição da rotina atual; eventual correção desses arquivos exige
trabalho separado. Conferir o gerador para que a descrição correta seja usada
nas próximas exportações.

## Como auditar

1. Compare primeiro a branch remota, o commit servido e o estado da wiki. Preserve alterações locais que não façam parte da revisão.
2. Confira registro de execução, fontes, modos de acionamento e proteção de dados. Diferencie recursos configurados dos confirmados em uma coleta real.
3. Cruze parâmetros, nomes de abas, resultados, comandos e formatos com o código e a publicação. Anote lacunas e funções experimentais.
4. Atualize links e exemplos sem reescrever snapshots, relatórios históricos ou QA de entregas antigas.
5. Rode a suíte de testes e, se necessário, o healthcheck em modo de leitura. Não execute o screener só para validar documentação.
6. Revise o diff e confira a wiki remota depois da sincronização. Se a cópia não foi publicada, registre a diferença.

Uma cadência documental de segunda às 12h de Brasília foi registrada em revisões antigas. Este repositório não controla nem confirma o estado do agendador externo. Para revisões em nuvem, use um clone remoto, independente do computador pessoal.

## Cópia versionada da wiki

As páginas publicadas ficam no repositório Git separado:

```text
https://github.com/italostatonato/stock-screener-automation.wiki.git
```

`docs/wiki/` mantém a cópia revisável junto com o código. Alterar essa pasta
ou publicar GitHub Pages **não atualiza a wiki automaticamente**.

Antes de publicar, obtenha a versão atual da wiki, compare-a com a cópia
versionada e incorpore eventuais edições feitas diretamente no GitHub. Revise
o diff e valide os links. Publique no projeto e na wiki com commits normais,
sem force-push e sem apagar páginas de terceiros.

Exemplo de preparação em PowerShell, usando uma pasta temporária nova:

```powershell
$WikiDir = Join-Path $env:TEMP ("radar-wiki-" + [guid]::NewGuid().ToString("N"))
git clone https://github.com/italostatonato/stock-screener-automation.wiki.git $WikiDir
git -C $WikiDir status --short
# Comparar com docs/wiki e incorporar mudanças remotas antes de copiar.
Copy-Item -Path "docs/wiki/*.md" -Destination $WikiDir
git -C $WikiDir diff --check
git -C $WikiDir diff --stat
# Depois da revisão do diff e da autorização para publicar:
git -C $WikiDir add -- "*.md"
git -C $WikiDir commit -m "docs: sincroniza wiki com o projeto"
git -C $WikiDir push
```

Use o remote da clonagem; não presuma que a branch da wiki tenha o mesmo nome
da branch do projeto. Preserve os nomes das páginas para não quebrar URLs e
atualize `Home.md` e `_Sidebar.md` ao criar páginas.
