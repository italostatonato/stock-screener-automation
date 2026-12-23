# Reproduzir a auditoria e avaliar a implantação

A proposta é de pesquisa. Não instala serviço, altera a seleção, faz push automático, cria cron ou publica o substituto. Use uma cópia de trabalho independente com histórico Git completo, baseada em `ea33cfd840294cbc4ba5fa20223d286eff169e4f` mais esta proposta. Os adaptadores geram índices e estatísticas em `research/radar/resultados`. Preserve o commit original para poder comparar revisões. Os demais arquivos ficam em `.radar-cache/`, ignorado pelo Git. Nunca hospedar a raiz do repositório.

## Controle sem rede

Na raiz, com Python 3.11 e dependências de [requirements](../../requirements.txt), Node 24 e OpenSSL 3 no PATH. O ensaio usou pandas 2.3.3 e NumPy 2.5.2. Os arquivos originais do site e o lake são somente leitura para todos os comandos desta seção.

```powershell
python -m pytest tests/ -q
node --test tests/*.test.cjs
python scripts/healthcheck_data.py --read-only
python scripts/dashboard_release.py validate --minimum-date 2026-12-21
python -m research.radar.auditoria
python -m research.radar.replay
python -m research.radar.replay --inicio 2026-12-14 --fim 2026-12-21
python -m research.radar.dry_run
python -m research.radar.legado
```

- Sem Excel, o controle usa 61 bases de ações e 64 de fundos. Não converte JSON com vinte registros em universo. O intervalo é inclusivo. O comando incremental de duas datas exercitou quatro bases. Cada faixa tem diretório próprio. Para comparar somente a parte portátil, filtrar `origem=.parquet` nas estatísticas.
- O dry run chama `main.main()` em pasta temporária, sem chave ou entrega, com universos reais congelados de 21/12 e indicadores e benchmarks da captura. Testa limpeza, score, seleção, histórico, geração de datasets, reconstrução pelo lake, Excel, JSON e qualidade. Confere 40 posições e scores e 17 KPIs. São substituídas as chamadas de rede, data, treinamento ML, entrega e backtest online. Não equivale a uma coleta web nova.
- O comparador de versões importa os módulos históricos de seleção e score das revisões fixas do próprio projeto em pasta temporária. Precisa de clone confiável sem limite de profundidade. Não consulta a rede nem modifica o checkout.
- O teste de recuperação usa chaves efêmeras. A verificação estrutural dos quatro CMS de produção usou `openssl cms -cmsout -noout -binary -inform DER -in arquivo.zip.cms`. Não atesta conteúdo, integridade autenticada ou posse de chave. Para conferência futura em ambiente privado autorizado, seguir [arquivo bruto](../../RAW_ARCHIVE.md), verificar hashes internos, commit, config, horário e número de linhas, reprocessar entrada sem score e cotejar a versão certa do lake. Não subir plaintext ou chaves.

## Fontes e repetição completa

Os comandos abaixo supõem que a variável `$acervo` aponte para a pasta **data** do acervo anterior, com subpastas `output`, `raw` e `point_in_time/foundation`. É opcional para a parte portátil. A rotina da B3 só lê ZIPs **locais já autorizados**, como COTAHIST_A2025.ZIP. Coloque os arquivos no diretório informado em `--local` ou em `.radar-cache/b3`, que tem precedência. No teste foram usados os originais de 2021–25 e a captura mais longa de 2026. Os arquivos abaixo de 2016 servem ao inventário. A execução completa do painel usa a faixa padrão de 1986–2026. Uma faixa parcial em `b3` tem diretório próprio e não alimenta a comparação padrão.

```powershell
python -m research.radar.acoes --download-only
python -m research.radar.acoes --offline
python -m research.radar.b3 --offline --local "$acervo/raw/point_in_time/b3" --foundation "$acervo/point_in_time/foundation/b3_cotahist.parquet"
python -m research.radar.fiis --download --vintage "$acervo/raw/point_in_time/cvm_fii"
python -m research.radar.auditoria --raw "$acervo/raw"
python -m research.radar.sgs --download
python -m research.radar.eventos --demo
python -m research.radar.replay --publicas --excel "$acervo/output"
python -m research.radar.curvas
python -m research.radar.replay --publicas --inicio 2026-12-21 --fim 2026-12-21
```

Apenas CVM, SGS e a demonstração documentada da brapi exigem rede. Não fornecer tokens. Omitir `--foundation`, `--vintage`, `--raw` e `--excel` se o acervo correspondente não existir. Nessa situação, fornecer os ZIPs B3 autorizados por `--local` se quiser gerar o painel. Sem eles, executar apenas o controle, a etapa de ações CVM, os testes e as sondagens independentes. Para uma repetição offline omitir `--download`, a demonstração e o primeiro comando de download. Os 404 sem dados do SGS ficam como ausência de cache se repetidos offline.

**Idempotência e revisão.** O coletor de ações valida o ZIP, identifica-o pelo SHA-256 e reutiliza um índice por ano. `--refresh` baixa a amostra inteira novamente e troca os ponteiros, conservando os ZIPs antigos. O leitor de mercado mantém partições por ano e hash. FIIs e SGS reutilizam arquivos por nome. Para obter nova versão destes últimos usar outro diretório de trabalho preservando o original. Registrar hora da captura, hash e URL antes da comparação. Não se promete que uma nova consulta pública reproduza uma versão retirada. As amostras são fixadas até 2026. Os geradores partem da raiz e recomputam agregados a partir dos caches, sem anexar linhas a uma série oficial.

A execução completa de confronto usou cerca de 48 s com painéis prontos. A repetição reproduziu byte a byte os sete arquivos coletas, campos, filtros, cenarios, anteriores, sensibilidade e manifesto. O último corte isolado gerou dois controles e dez confrontos. O cache do ensaio, com cópias para os testes, ocupou cerca de 2,08 GB nesta máquina. Não é previsão de tempo do Actions.

### O que inspecionar

| Local | Conteúdo |
|---|---|
| `.radar-cache/controle/0000_9999` | Recálculo portátil. Sem fontes candidatas não interpretar colunas de pareamento como teste de ausência |
| `.radar-cache/confronto/0000_9999` | Recálculo, cobertura por ativo e flags dos sete fatores conforme ordem do manifesto, status e notas dos dois lados, períodos e curvas de sensibilidade |
| `.radar-cache/acoes/candidatos.parquet` | Protocolos, CNPJ, datas, valores, escopo contábil e campos experimentais |
| `.radar-cache/fiis/painel*.parquet` | Base mensal, combinação FIAGRO e restauração opcional de versões retiradas. Identidade, competência, entrega, versão e pregão separados |
| `.radar-cache/b3` | Preços, painel e verificações por papel. Somente local |
| [resultados](resultados) | Cópia de indicadores agregados desta rodada. Os arquivos com prefixo acoes, b3 e fiis são gerados pelos próprios adaptadores. As demais estatísticas foram copiadas seletivamente da raiz do cache, de sgs e de confronto. Não adicionar o diretório de cache ao Git |

Na matriz diária, `universo` é a contagem de origem, `comuns` o pareamento por código, `sem_candidato` inclui falta de linha ou de campo, `pares` exige ambos não nulos, e `nulos_so_candidato` se refere ao campo nos pareados. Para o identificador, essa última métrica mede códigos de origem sem par. `obs_*` compara com o Top salvo, `csv_*` com a pesquisa publicada. Em cenários, `ref_*` identifica a base de comparação. Erro de score só usa pares. O total de mudanças de elegibilidade é a diferença simétrica dos conjuntos após deduplicação. Em interseção ele inclui a retirada de códigos.

## Rotinas históricas e site

As quatro rotinas abaixo escrevem nas pastas do projeto em que estão instaladas. Para não tocar nas oficiais, a execução foi feita com uma cópia física separada dos scripts, src, config, docs e data em `.radar-cache/cli`, incluindo os **12 ZIPs originais** do manifesto anterior, não os revisados. O comando em PowerShell cria uma cópia nova por execução. A preparação de Pages também fica na cópia.

```powershell
$teste = New-Item -ItemType Directory -Path (Join-Path .radar-cache ([guid]::NewGuid().ToString()))
foreach ($item in 'src','scripts','config.yaml','main.py','data','docs') {
    Copy-Item -LiteralPath $item -Destination $teste.FullName -Recurse
}
$raw = New-Item -ItemType Directory -Force -Path (Join-Path $teste.FullName 'data/raw')
Copy-Item -LiteralPath "$acervo/raw/point_in_time" -Destination $raw.FullName -Recurse
Push-Location -LiteralPath $teste.FullName
try {
    python scripts/build_observed_history.py
    python scripts/run_observed_backtest.py --offline --end-date 2026-08-27
    python scripts/build_point_in_time_history.py --offline --start 2021-01-01 --end 2026-08-27
    python scripts/run_point_in_time_backtest.py --offline --end-date 2026-08-27
    python scripts/dashboard_release.py prepare --commit ea33cfd840294cbc4ba5fa20223d286eff169e4f
    python scripts/dashboard_release.py verify --timeout 0
} finally {
    Pop-Location
}
```

O último comando consulta os dois domínios publicados em modo de leitura e poderá falhar legitimamente depois da próxima versão. No ensaio conferiu os dois índices e o SHA-256 canônico `33a5481f0cc21ec7e1fe650e101e566403f49921c80b9485e341504b774fcaae` de 21/12. O consolidado portátil encontrou 76 dias, 73 completos. No backtest observado portátil, 48 períodos de fundos com cobertura média de 95,10% e 45 de ações com 100%. É um universo de datas diferente de [curvas.py](curvas.py), que exige o lake nos dois braços.

## Limites e implantação condicional

Os 41 ZIPs de mercado e 145 da CVM somaram 1,68 GB comprimidos. O diretório docs mede 30,65 MB e data versionado 35,07 MB. Os quatro envelopes atuais dão cerca de 208 kB por coleta dupla. A esse ritmo, cerca de 10,8 MB/ano sem repetições nem crescimento. O [Pages](https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits) limita o site publicado a 1 GB e indica 100 GB/mês de banda flexível. Os [limites do Actions](https://docs.github.com/en/actions/reference/limits) incluem seis horas por job hospedado, cache padrão de 10 GB e franquias de artefatos dependentes do plano. O repositório já limita testes, coleta e deploy a 25, 60 e 18 minutos. Não medi saldo, cobrança ou tempo de backfill no runner.

1. **Agora** manter a fonte padrão, sem ativar fallback pago. Não agendar esta pesquisa. Selar a versão de código e o manifesto por execução, registrar também revisões manuais da mesma data. Usar o último snapshot oficial como referência. Nenhum proxy vai para ML, site ou tabela de retorno.
2. **Se houver canal autorizado**, criar job paralelo de leitura após captura válida, sem permissão de deploy. Atualizar somente partições abertas e reprocessar históricos quando mudar o hash, preservando a versão anterior. Armazenar brutos em objetos imutáveis criptografados com o padrão CMS AES-256-GCM e certificado público de [RawArchive](../../src/raw_archive.py). Manter a chave de recuperação fora do CI, criar manifestos por objeto, sem usar o buffer inteiro para lotes grandes. Não guardar a base nos artefatos públicos. Isto é desenho proposto, não infraestrutura provisionada.
3. Registrar código, execução, classe, fonte, licença, referência, publicidade, captura UTC, versão, chave CNPJ/ISIN/ticker com vigência, escala, ajustes, hash e motivo de rejeição. Separar namespaces de observado, recálculo de coleta, reconstrução com disponibilidade comprovada e simulação. Ausência de paridade, versão ou permissão interrompe promoção.
4. Após os [critérios](CRITERIOS.md) e decisão do responsável, gerar no namespace novo os JSONs e CSVs, gráfico, fichas, indicadores e histórico de KPIs, movimentos, recorrentes, híbrida, backtests e derivados ML. Confrontar com cópia estática, validar preço e evento no dia anterior e posterior, índices e hash. Publicar apenas agregados autorizados por manifesto e versão. Preservar a visão observada.
5. **Reversão** desta proposta requer apenas fechar o PR ou reverter seu commit de pesquisa. Os dados de produção não precisam ser restaurados. Numa implantação futura, desabilitar o job paralelo, apontar o manifesto à versão oficial anterior, revalidar a publicação e usar a opção publish_only para republicar a coleta salva. Conservar os insumos e a trilha de divergência.
