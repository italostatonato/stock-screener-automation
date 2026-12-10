# Configuração (config.yaml)

Revisado em 10/12/2026 contra
[config.yaml](https://github.com/italostatonato/stock-screener-automation/blob/main/config.yaml).

## Seções

- `paths`: diretórios relativos de entrada, saída, histórico e logs;
  arquivo local de FIIs e destino opcional da entrega.
- `scraper`: fontes, URLs, timeouts, retries e parâmetros das alternativas.
  O padrão é `acoes_source: fundamentus`; `fundamentus_connect_timeout: 10`
  limita a conexão, e `fundamentus_timeout: 30` limita a resposta.
  `fundamentus_retries: 4` permite até cinco tentativas para falhas transitórias.
  `fundamentus_retry_delay: 30` define esperas de 30/60/120/120s.
  HTTP 403/404, TLS inválido e tabela ilegível não são repetidos.
- `filters`: pisos de FIIs e `top_n`; a subseção `acoes` controla ações.
- `columns`: colunas percentuais, monetárias, inteiras e numéricas simples
  usadas para normalizar os FIIs.

Não são todos os parâmetros do projeto: pesos do score, regras de ML,
perfis híbridos e cron ficam no código ou no workflow.

## Cadência

A coleta é agendada para segunda-feira às 10h07 de Brasília no workflow;
`config.yaml` não agenda a execução. Cotações da alternativa brapi são
consultadas a cada execução, enquanto seus fundamentos usam cache de 30 dias.
As contingências da coleta são às 10h17 e 11h17 de Brasília. A revisão documental é independente.

## Pisos atuais

FIIs: DY médio de 12 meses maior que 0,3%, liquidez maior que R$ 100 mil,
patrimônio maior que R$ 50 milhões e P/VP positivo; até 20 fundos.
Se a coluna inteira de DY médio não existir, o filtro admite o DY mensal.

Ações: DY maior que 2%, liquidez maior que R$ 500 mil, valor de mercado
maior que R$ 200 milhões, Preço/VPA e EV/EBITDA positivos; até 20 empresas.

Os limites são estritos (`>`), não inclusivos. Não há quartis automáticos
nem garantia de preencher 20 posições. A liquidez de ações vem de
`Liq.2meses` do Fundamentus, apesar do nome legado da coluna mencionar três meses.

## Variáveis e fontes alternativas

`SCREENER_EXCEL_OUTPUT_DIR` ativa a cópia local do Excel. Sem ela, a cópia
é pulada e o arquivo permanece em `data/output/`. Não grave caminhos pessoais
na configuração versionada.

`BRAPI_TOKEN` só é exigido pelo coletor opcional de fundamentos brapi,
escrito para acesso Pro. A execução padrão do Fundamentus não depende dele.
A listagem pública brapi ainda pode enriquecer nomes de ativos.

A existência do arquivo `paths.local_input_file` ativa a entrada local de
FIIs. Para voltar à coleta web, ajuste essa configuração para que não aponte
para um arquivo local existente.

Veja [Metodologia de Filtros](https://github.com/italostatonato/stock-screener-automation/wiki/Metodologia-de-Filtros)
para fatores, critérios e interpretação do score.

O arquivamento bruto na nuvem é ativado pelo workflow com as variáveis descritas no [guia de operação](https://github.com/italostatonato/stock-screener-automation/blob/main/RAW_ARCHIVE.md). Nenhuma chave privada é configurada no runner.
