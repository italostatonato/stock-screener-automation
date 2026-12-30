# Operação e troubleshooting

[Versão canônica no repositório](https://github.com/italostatonato/stock-screener-automation/blob/main/docs/OPERATIONS.md).

Revisado em 29/12/2026. Os horários abaixo são de Brasília. Um horário programado não comprova execução ou publicação.

## Verificação contábil semanal

O [diagnóstico CVM](https://github.com/italostatonato/stock-screener-automation/actions/workflows/diagnostico_cvm.yml) é separado do ranking Top 20. Após o Weekly, exige a pasta da data mais recente com os dois envelopes do mesmo run e tentativa. Uma republicação ou repetição sem coleta não inicia a leitura contábil. O diagnóstico também pode ser acionado isoladamente para o último sinal salvo. Não dispara o screener.

- Confira o resumo por classe e a data de referência. Um job verde mede a execução. Preços, eventos, versões originais e a autorização de uso continuam sendo requisitos para os quatro fatores.
- O [ensaio de 28/12](https://github.com/italostatonato/stock-screener-automation/actions/runs/52447647962) foi executado depois do sinal. Ações tiveram 227 de 295 emissores com qualidade e solidez, e os FIIs tiveram 352 de 1.103. Em 338 desses fundos as cinco datas de entrega também coincidiram. Esses universos contábeis diferem dos candidatos reconstruídos e da seleção final.
- O [Top 15 em paralelo](https://github.com/italostatonato/stock-screener-automation/blob/main/research/radar/PSYCHE_SOMBRA.md) registra em envelopes privados a conferência do lake e, no diagnóstico vinculado, os pré-scores disponíveis, documentos CVM, triagem IPE, erros e versões. A seleção continua indisponível até comprovar os quatro fatores. Para 04/01/2027 antes do fechamento, a sessão esperada é 30/12/2026. Nunca assumir que os preços da V1 pertencem a essa sessão.
- Na virada, ausência HTTP 404 do FCA ou do IPE corrente gera diagnóstico parcial com alerta. A versão anterior não comprova o ano novo. Uma tentativa sem novos envelopes não valida a semana. As falhas do diagnóstico são independentes da publicação oficial.
- Os novos artefatos cifrados ficam 14 dias no Actions. O PR não os envia. Verificar no log o índice `PSYCHE15_CMS=` por run e tentativa, incluindo todos os sufixos de `cvm-cifrada-`. Cada CMS de FIIs pode ser aberto separadamente. A cópia externa permanece pendente até conferir os hashes no Drive privado. Retentar a transferência sem rodar o screener. Não publicar brutos nem expor chaves.

## Conferência dos sites

Em 29/12 o Pages e o Sites exibiram os mesmos dados de 28/12. A versão 18 da réplica preserva o gráfico do Pages e a cópia de contingência com essa coleta. Além de conferir os hashes, rode `python scripts/check_radar_browser.py --origin URL` em ambos os domínios. Confirme o eixo de previsão com saída de D+7 a D+13 e a nota dos grupamentos de SEQL3 e TCSA3 na janela de 02/11. Uma revisão exclusivamente visual pode avançar o commit servido sem criar um novo snapshot.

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
A proteção também vale para `workflow_dispatch` do Weekly. Se o índice ou
o snapshot estiver corrompido, corrija a inconsistência antes de solicitar
nova coleta. Não apague a data para contornar a proteção. A execução direta
de `python main.py` não passa pelo planejamento do Actions.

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
Confere ainda os hashes das duas classificações e dos arquivos de auditoria
incluídos no marcador de publicação. Na revisão das curvas, estes são
`historico/retornos.json`, `historico/indices.json`, `historico/observados.json`,
`ml-audit/index.json` e `ml-audit/2026-12-21.json` sob `docs/data/`.
Também verifica se o HTML referencia as mesmas versões de `retornos.js`,
`retornos-view.js` e `retornos.css` e compara os bytes desses arquivos com
os hashes do marcador. Uma revisão já confirmada nos dois endereços dispensa novo envio.

A coleta reaproveita a resposta do SGS 12 recebida por `get_benchmarks`.
O original fica cifrado em `data/reference-archive/DATA/RUN-TENTATIVA/sgs12.zip.cms`,
fora do par de envelopes de ações e FIIs. O marcador inclui o hash de `indices.json`.
A validação exige a correspondência de cada extensão do CDI com o hash do envelope.

Se o job emitir aviso de CDI, confira a data de referência anterior, o calendário
financeiro, a resposta do SGS 12 e os níveis diários do snapshot. Falta de taxa,
fonte, conciliação ou criptografia mantém o último nível válido, sem copiá-lo
para a nova data. Não repita a coleta de carteiras por causa do comparativo.
A semana seguinte pode avançar se houver todas as taxas entre as bases, mantendo
o ponto ausente. Revisar feriados da ANBIMA antes de 2030 ou após mudança oficial.

Antes de publicar alterações nas curvas, rode `python scripts/audit_return_inputs.py`
e `python scripts/check_returns_browser.py`. Depois repita o teste de navegador
com `--origin URL` em ambos os sites e confira os arquivos de `--shots PASTA`.

O [procedimento de recálculo](https://github.com/italostatonato/stock-screener-automation/blob/main/research/radar/PUBLICACAO.md) explica a atualização de coletas, a rodada retrospectiva separada, os testes e a reversão. O histórico de classificação atualizado entra no commit de `docs/data/`. A rotina semanal não precisa do acervo de pesquisa.

Pushes que atendem aos filtros do workflow na `main`
acionam os testes e a publicação dos dados salvos. Para recuperar uma
publicação manualmente, abra **Actions → Weekly FII Screener → Run workflow**
na `main` e marque **Republicar a última coleta salva**. Deixar desmarcada
a opção apenas autoriza coletar se a semana estiver em aberto. O workflow
`tests.yml` verifica também os pushes de código e pull requests.

### Verificação independente e recuperação

O fluxo **Conferir coleta semanal** (`check_weekly.yml`) roda na `main`
às **12h43 e 17h43 de segunda** e às **09h37 de terça**. O disparo manual
**desta verificação** é somente leitura. Apenas o agendamento chama
`scripts/check_weekly.py --recover`. A semana começa à meia-noite da
segunda-feira em Brasília.

Quando já há uma coleta na semana, a verificação exige uma única tentativa
com o par de arquivos não vazios `acoes.zip.cms` e `fiis.zip.cms`.
Ela não descriptografa os brutos. Compara a data no índice, os marcadores
de publicação e o hash do snapshot local com os arquivos no Pages e no
Sites. O controle de hashes dos demais derivados cabe ao deploy.

| Situação | Conduta |
|---|---|
| Semana sem coleta | O agendamento pode solicitar uma tentativa do Weekly na `main` somente se a consulta da fila estiver íntegra, sem execução pendente, sem nenhum `workflow_dispatch` do Weekly na semana e sem vestígios de gravação parcial. Até um disparo de republicação conta para esse bloqueio. |
| Coleta ou publicação pendente | Acompanhe os jobs em Actions. Evite disparos sobrepostos. |
| Índice inválido, snapshot inconsistente, arquivo protegido ausente ou gravação parcial | Preserve os originais e os logs. Confira o histórico de commits, o lake e os artefatos criptografados antes de reparar. Uma pasta de brutos ou JSON da semana sem atualização do índice impede a recuperação automática. |
| Dados salvos íntegros e publicação divergente | Confira as duas origens. Para reenviar os dados existentes, use a opção de republicação do Weekly. |
| Recuperação solicitada | A verificação ainda termina com erro por falta de coleta confirmada. Depois do processamento e da publicação, use uma nova verificação para confirmar os arquivos e as duas origens. |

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

Se faltar CDI nas curvas, confira a origem escolhida e as datas de
`docs/data/historico/indices.json`. Os níveis do SGS 12 acumulam do início
inclusive ao fim exclusive. Falta de nível comparável deixa a referência
indisponível. A Híbrida usa intervalos comuns de ações e FIIs e requer
níveis de CDI e IVVB11 nas datas exibidas quando têm peso. Não extrapole
o último nível ou recalcule uma seleção para preencher um gráfico.
IBOV e IFIX vêm de índices de retorno total. XFIX11 é uma aproximação
usada nos campos legados e no motor de pesquisa.

Os intervalos observados entram nas novas coletas. Simulação e referências
têm atualização separada, descrita na [auditoria das curvas](https://github.com/italostatonato/stock-screener-automation/blob/main/research/radar/RETORNOS.md).
Se a curva parou antes do snapshot, examine **Trechos, lacunas e fontes**,
as 20 saídas da classe e o corte dos comparativos. Para falhas de métricas
de ML, confira a versão e a data de `docs/data/ml-audit/` e a
[auditoria de unidades](https://github.com/italostatonato/stock-screener-automation/blob/main/research/radar/ML_AUDITORIA.md). Preserve as previsões emitidas.

Para os indicadores e benchmarks do próprio snapshot, confira os logs
da coleta BCB. O SGS usa timeout de 15s e até três tentativas para timeout,
erro de conexão, HTTP 408/429 ou 5xx, com pausas de 1s e 2s. Isso também
vale para IPCA, Selic e IGP-M. Outros erros HTTP encerram a consulta.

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
