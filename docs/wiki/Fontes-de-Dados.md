# Fontes de Dados

Revisado em 28/12/2026.

## Frequência e indicadores

O screener coleta semanalmente, com início agendado para segunda-feira às
10h07 de Brasília, e permite acionamento manual. As datas dos snapshots registram
as execuções. Liquidez diária, CDI diário e variações em 24h mantêm a frequência
da métrica de origem; não indicam atualização diária dos rankings.

## Fontes e adaptações

**FIIs:** Fundsexplorer, com Selenium/Chrome, ou o Excel em
`paths.local_input_file` quando esse arquivo existe.

**Ações:** tabela pública do Fundamentus, via HTTP, sem token na execução
padrão. A conexão tem limite de 10s e a resposta de 30s, com até cinco
tentativas para falhas temporárias e pausas de 30/60/120/120s.
Uma execução bem-sucedida pode usar uma requisição; falhas podem causar retries.

O adaptador preserva nomes legados de colunas:

- `Volume Diário Médio (3 meses)` recebe `Liq.2meses`: são **dois meses**
  na fonte padrão, apesar do nome da coluna.
- `RPL` recebe ROE; `ROInvC`, ROIC.
- ROA é aproximado por `P/Ativo ÷ P/L`.
- Market Cap é calculado por `P/VP × Patrimônio Líquido`.
- `Passivo/Patrimônio Líquido` recebe dívida líquida/patrimônio e não participa
  do score atual.

O código mantém alternativas `brapi` e `investsite`; não são a fonte padrão.
O coletor de fundamentos brapi exige `BRAPI_TOKEN` e foi escrito para acesso
Pro. A listagem pública brapi e a busca do Yahoo podem ser consultadas
separadamente para enriquecer nomes de ativos.

**Indicadores:** SGS/BCB para IPCA, Selic e IGP-M; câmbio de AwesomeAPI com
fallback Frankfurter, que compara à cotação anterior e exibe a data de referência; cinco maiores criptomoedas por valor de mercado via
CoinGecko, em BRL.

**Referências de desempenho.** Nas curvas de ações, FIIs, mista e Híbrida,
[indices.json](https://github.com/italostatonato/stock-screener-automation/blob/main/docs/data/historico/indices.json) contém IBOV e IFIX de retorno
total da B3 via G20 e CDI acumulado do SGS 12, com início incluído e fim
excluído. Compara-se somente quando há níveis nas datas necessárias.
IVVB11 usa preço em reais do COTAHIST na simulação e cotações do snapshot
nas coletas. IMOB não tem série diária histórica validada. O IPCA permanece
mensal nos indicadores. Os Top 20 medem preço sem proventos em dinheiro,
por isso a tela mostra os níveis finais de cada série separadamente, sem calcular excesso contra os índices de retorno total.
Consulte a [auditoria das curvas](https://github.com/italostatonato/stock-screener-automation/blob/main/research/radar/RETORNOS.md).

**Campos de benchmark do snapshot.** `src/benchmark.py` usa Yahoo/yfinance
para IBOV (`^BVSP`), IMOB (`IMOB.SA`) e IVVB11 (`IVVB11.SA`). Nessa saída
legada, XFIX11.SA aproxima IFIX. CDI, IPCA e IGP-M seguem os acumulados
calculados para os campos do snapshot. A publicação desses campos não
prolonga as referências de desempenho.

**Pesquisa retroativa:** informes mensais de FIIs da CVM, com data de entrega,
e COTAHIST da B3 para negociação. O motor de retorno ajustado usa Yahoo e
registra cobertura. Veja [Backtests](https://github.com/italostatonato/stock-screener-automation/wiki/Backtests).

## Configuração e limites

`config.yaml` concentra caminhos, fontes/timeouts, pisos e mapeamento de
colunas. Os pesos/direções do score, limites de ML, perfis híbridos e cron
ficam no código ou no YAML do workflow.

O score é relativo ao universo coletado naquela data. Uma nota alta não é
uma probabilidade de ganho nem garante retorno ou segurança. A disponibilidade
das fontes e os dados ausentes afetam o resultado.

O [arquivo bruto criptografado](https://github.com/italostatonato/stock-screener-automation/blob/main/RAW_ARCHIVE.md) guarda as entradas de coletas novas antes dos filtros e do score. Ele é distinto do lake normalizado e da série de recálculo.
