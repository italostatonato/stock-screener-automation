# Operação e troubleshooting

[Versão canônica no repositório](https://github.com/italostatonato/stock-screener-automation/blob/main/docs/OPERATIONS.md).

Revisado em 10/12/2026.

## Preparar e executar

Use Git, Python 3.11 ou superior e Chrome para a coleta de FIIs.
Instale as dependências de `requirements.txt` num ambiente virtual. Node.js
24 permite executar os testes JavaScript da carteira híbrida e de rendering.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python main.py
python scripts/healthcheck_data.py
python -m pytest tests/ -v
```

No Linux/macOS, ative o ambiente com `source .venv/bin/activate`.
Execute os comandos na raiz do projeto. Se houver erro ao importar `src`,
confira o diretório atual, o interpretador ativo e a presença de
`src/__init__.py`; não presuma que o arquivo esteja faltando.

O arquivo `paths.local_input_file`, quando presente, substitui a coleta de
FIIs. Logs ficam em `logs/YYYY-MM-DD.log`, o Excel em
`data/output/Top20_Ranking_YYYY-MM-DD.xlsx` e o JSON em
`docs/data/YYYY-MM-DD.json`. A data usa `America/Sao_Paulo`.
Reexecutar no mesmo dia substitui o ranking Excel daquela data, removendo
ativos que saíram do Top N. Números lidos do Excel preservam suas unidades:
percentuais numéricos já são frações; textos como `7,5%` são convertidos.

## Backup e escopo

Antes de reprocessar ou alterar dados, preserve uma cópia de `data/`.
Preserve também `docs/data/` quando a operação for reescrever snapshots do
dashboard. Use uma pasta externa ou temporária para não incluir o backup
num commit por acidente:

```powershell
$BackupDir = Join-Path $env:TEMP ("radar-backup-" + [guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Path $BackupDir | Out-Null
Copy-Item -LiteralPath "data" -Destination $BackupDir -Recurse
Copy-Item -LiteralPath "docs/data" -Destination (Join-Path $BackupDir "dashboard-data") -Recurse
```

Uma mudança apenas documental não precisa executar `main.py`. Esse comando
coleta dados, treina modelos e pode entregar Excel. Revise e adicione ao Git
somente os arquivos relacionados à mudança; preserve trabalhos locais de
outras tarefas.

## Recuperação do arquivo bruto

Cada coleta bem-sucedida na nuvem usa OpenSSL e grava dois arquivos criptografados. Veja [Arquivo bruto](https://github.com/italostatonato/stock-screener-automation/blob/main/RAW_ARCHIVE.md) para localizar os arquivos, conferir o manifesto e restaurar uma coleta sem consultar as fontes. Se houve falha após capturar uma classe, procure o artefato criptografado da tentativa no Actions (90 dias). Esse arquivo não sai no GitHub Pages nem nos Excels. A chave privada nunca fica no repositório.

## Healthcheck

```powershell
python scripts/healthcheck_data.py
```

O comando atualiza o manifesto do lake, reconstrói o índice do dashboard e
grava `data/lake/quality_report.json`. Portanto, não é somente leitura.
O retorno é código 1 para `error` e código 0 para `ok` ou `warn`.
Para inspecionar sem escrever, use `python scripts/healthcheck_data.py --read-only`.

A verificação cobre chaves nulas e duplicadas, esquema e preço de entrada
da carteira, cobertura de FII/ACAO nas datas recentes, legibilidade de
Parquets, estrutura/data dos JSONs e coerência entre o lake e o índice do
dashboard. O pipeline também exige o snapshot da data da execução.
Snapshots históricos listados em `known_incomplete_snapshots.json` podem gerar
avisos conhecidos; investigue avisos novos em vez de suprimi-los.

Use `--read-only` nas auditorias documentais. Se o pytest no Windows falhar
por permissão no diretório temporário, escolha uma pasta nova no projeto:

```powershell
$TestRunDir = ".test-tmp/pytest-" + [guid]::NewGuid().ToString("N")
python -m pytest tests/ -v --basetemp=$TestRunDir -o cache_dir=.test-tmp/pytest-cache
```

## Workflow e publicação

[Weekly FII Screener](https://github.com/italostatonato/stock-screener-automation/blob/main/.github/workflows/run_screener.yml) começa a coleta
na segunda às **10h07 de São Paulo**. Há tentativas às **10h17 e 11h17**. Se já
existe um snapshot válido da semana, a tentativa aproveita os dados salvos.
O GitHub pode atrasar o início dos agendamentos.

O job `test` valida Python e JavaScript. O job `screener` coleta os dados,
executa o healthcheck, verifica a data do snapshot, salva os artefatos e envia
o commit para a `main`. Os artefatos de saída ficam por 90 dias e os logs de
falha por 30. O job de coleta usa `contents: write` e mantém a notificação
opcional por Telegram quando os secrets estão configurados.

[Publish Radar Dashboard](https://github.com/italostatonato/stock-screener-automation/blob/main/.github/workflows/publish_dashboard.yml) começa
após o sucesso do screener e empacota `docs/` da revisão que acionou a
publicação. O job usa `pages: write` e `id-token: write`. Confere o
identificador da revisão, o índice e o conteúdo do snapshot no Pages e no Sites.
Uma revisão já confirmada nos dois endereços dispensa novo envio.

Pushes que atendem aos filtros do workflow na `main`
acionam os testes e a publicação dos dados salvos. Para recuperar uma
publicação manualmente, abra **Actions → Weekly FII Screener → Run workflow**
na `main` e marque **Republicar a última coleta salva**. Para uma nova coleta,
deixe a opção desmarcada. O workflow `tests.yml` verifica também os pushes de
código e pull requests.

A revisão documental é separada da coleta. Consulte o [guia de manutenção](https://github.com/italostatonato/stock-screener-automation/blob/main/docs/DOCUMENTATION.md).

## Site no Sites

O [site Radar Semanal](https://radar-semanal-italo.italo-st.chatgpt.site/) tem publicação própria no Sites.
O servidor espelha o HTML, os dados e os recursos publicados no GitHub Pages.
A aba visível verifica a versão a cada 60 segundos e recarrega quando necessário,
aguardando a edição de campos. O workflow deste repositório continua responsável
pela coleta semanal; o espelhamento não executa o pipeline.

O HTML original atualizado no Pages chega ao Sites sem nova publicação da
réplica. Alterações no Worker, no contador, nas adaptações próprias ou na cópia
de contingência continuam exigindo publicação no projeto do Sites. Alterações
isoladas em recursos externos ao HTML podem exigir recarga manual: a versão
monitorada compara o HTML, o índice e o snapshot mais recente.

Se aparecer o aviso de última cópia disponível, confira a data exibida e a
publicação dos dados no GitHub Pages. Se o contador mostrar **Indisponível**,
verifique a API e o banco do projeto no Sites; a falha não representa total zero.
O contador é exclusivo do endereço no Sites e persiste no banco D1.
Veja [Site no Sites e contador de visitantes](https://github.com/italostatonato/stock-screener-automation/blob/main/docs/SITE.md) para diagnóstico e
responsabilidades de publicação, verificados em **05/10/2026**.

## Fonte indisponível ou seleção vazia

Se a Carteira Híbrida informar falta de CDI, confira `benchmarks.CDI` no
snapshot publicado e os logs da coleta BCB. O SGS usa timeout de 15s e até
três tentativas para timeout, erro de conexão, HTTP 408/429 ou 5xx, com pausas
de 1s e 2s. Isso também vale para IPCA, Selic e IGP-M na aba Indicadores.
Outros erros HTTP encerram a consulta. Uma falha persistente
continua explícita; não se inventa rentabilidade. Se existe histórico de CDI,
mas falta a observação de segunda-feira, a híbrida mantém o último acumulado
disponível até a composição, sem projetar juros. A data original acompanha
os pontos do CDI no JSON e é exibida na nota, tooltip e CSV. Ações, FIIs e
IVVB11 continuam limitando o fim da curva. Para reparar um snapshot,
faça backup, recupere a série oficial e recalcule apenas o benchmark e seus
comparativos e a híbrida, preservando rankings, preços e modelos ML.

Consulte o log e repita a execução quando a fonte estiver disponível.
O Fundamentus limita a conexão a 10s (`fundamentus_connect_timeout`) e a
resposta a 30s (`fundamentus_timeout`). Falhas transitórias têm até cinco
tentativas: timeout, conexão, HTTP 408/429 ou 5xx. O intervalo
`fundamentus_retry_delay` começa em 30s e dobra até 120s (30/60/120/120s).
HTTP 403/404, certificado TLS inválido e tabela ilegível interrompem sem repetir.
Um timeout de conexão ocorre antes de receber a página; aumentar apenas o
limite de resposta não resolve uma rota indisponível. Compare o acesso a partir
do executor e de outra rede antes de concluir que o parser ou a fonte falhou.
Se o GitHub não alcançar a fonte, uma recuperação local pode usar a mesma
fonte pública, com backup, healthcheck e revisão dos dados antes da publicação.
O log distingue timeout de conexão, de resposta, erro HTTP e tabela ilegível.
Falhas na etapa de coleta preservam `logs/` no artefato `screener-failure-ID`
por 30 dias. A coleta de FIIs depende de Chrome e do HTML do Fundsexplorer.

Não existe fallback de quartis. Se a seleção ficar vazia, confira colunas,
unidades percentuais e pisos em `config.yaml`. O pipeline interrompe a
geração de um novo snapshot quando a coleta/seleção obrigatória falha.
Os dois rankings são validados antes da primeira escrita no lake observado. As entradas criptografadas são gravadas antes da pontuação e podem existir em uma tentativa que falhou.
As escritas posteriores ainda não formam uma transação única entre arquivos.

Falhas no lake, na reconstrução ou na exportação, e qualidade com `error`,
interrompem `main.py`. Falhas em indicadores, ML sombra ou entrega opcional
ficam nos logs. Uma falha ao construir datasets impede treinar dados antigos.

## Rebuild e scripts históricos

```powershell
python scripts/rebuild_from_lake.py
```

O rebuild não coleta fontes: reconstrói históricos, carteira, datasets e
previsões ML em 7d, atualiza manifesto/índice e roda qualidade.
Sem snapshots no lake, encerra antes de reconstruir.
Ele não recria os payloads completos do dashboard nem os Excels finais.

Os scripts de pesquisa são executados separadamente:

```powershell
python scripts/build_observed_history.py
python scripts/run_observed_backtest.py
python scripts/build_point_in_time_history.py --start 2021-01-01
python scripts/run_point_in_time_backtest.py
```

`--offline` está disponível em `build_point_in_time_history.py`,
`run_observed_backtest.py` e `run_point_in_time_backtest.py`; exige caches já
preenchidos. Leia [Backtests](https://github.com/italostatonato/stock-screener-automation/blob/main/docs/BACKTEST_RETROATIVO.md) antes de reprocessar.
Não copie snapshots sintéticos para o lake observado.

`scripts/refresh_ml_7d_primary_from_docs.py` encaminha ao rebuild do lake,
preservando os JSONs históricos. Não usa Top N como universo ML completo.
Os scripts `apply_ml_*` são comandos de compatibilidade sem escrita.

## Dashboard com data antiga

Confira se a coleta realmente concluiu e se o JSON esperado existe.
Reconstrua apenas o índice com a função oficial:

```powershell
python -c "from src.data_lake import rebuild_dashboard_index; print(rebuild_dashboard_index('docs/data'))"
```

Esse comando altera `docs/data/index.json`. Para um conflito de Git nesse
arquivo, confira os snapshots existentes antes de reconstruir e marcar a
resolução. Use `git status` para verificar o estado de um rebase; não apague
diretórios internos de `.git` como rotina de troubleshooting.

Para servir o dashboard localmente:

```powershell
python -m http.server 8000 --directory docs
```

Abra [localhost:8000](http://localhost:8000/).

## Entrega local do Excel

`src/delivery.py` copia o Excel para `paths.onedrive_output_dir`, resolvido
pela variável `SCREENER_EXCEL_OUTPUT_DIR`:

```powershell
$env:SCREENER_EXCEL_OUTPUT_DIR = "C:/Users/<voce>/OneDrive/Recomendacoes"
python main.py
```

Sem variável, a cópia é pulada e o Excel permanece em `data/output/`.
O destino recebe `Top20_Ranking_YYYY-MM-DD.xlsx` e
`Top20_Ranking_Atual.xlsx`. O log `data/delivery/delivery_log.jsonl` registra
status, SHA256, tamanho e nomes de arquivo.

O runner Linux não acessa uma pasta Windows local; no Actions, consulte os
artefatos. Para testar uma entrega já configurada:

```powershell
python scripts/test_delivery.py --file data/output/Top20_Ranking_YYYY-MM-DD.xlsx
```

Substitua a data por um arquivo existente. Esse comando efetua a cópia e
registra entrega. Microsoft Graph permanece uma etapa futura.
