# Metodologia de seleção e fontes

Revisado em 28/12/2026 contra `config.yaml`, `src/scorer.py`,
`src/filters.py`, `src/scraper.py`, `src/market_data.py` e `src/benchmark.py`.

## Explicação no painel

A aba Comece Aqui reúne a explicação do score e as informações do projeto.
A tabela didática ordena os DYs 2%, 3%, 4%, 5%, 6%, 7%, 8%, 9%, 10% e 12%.
O Ativo H tem DY de 9%, fica na 8ª posição entre 10 valores conhecidos e recebe
8 / 10 × 100 = 80 pontos. A nota de cada linha confere com o scorer.
Com o grupo 2%, 3%, 4%, 5%, 9%, 10%, 11%, 12%, 13% e 14%, o mesmo DY de 9%
fica na 5ª posição e recebe 50 pontos. Sem empates, o menor DY recebe 100/N,
não zero; a inversão dos indicadores menor-é-melhor pode produzir zero.
No P/VPA, a 3ª posição entre 10 valores gera 100 − 30 = 70 pontos. As sete notas fictícias
80, 70, 60, 50, 90, 40 e 100 somam 490; a média é 70,0.
Empates usam posições médias; ausência recebe 50 com peso 1/7 preservado.
O score é calculado antes da elegibilidade; os filtros não acrescentam pontos.
Uma nota de 70 não representa retorno, chance de lucro ou percentil final 70.

## Frequência e indicadores

O screener coleta semanalmente, com início agendado para segunda-feira às
10h07 de Brasília, e permite acionamento manual. As datas dos snapshots registram
as execuções. Liquidez diária, CDI diário e variações em 24h mantêm a frequência
da métrica de origem; não indicam atualização diária dos rankings.

O método de reserva e rebalanceamento da Psyche não altera o score.
O [histórico recalculado](https://italostatonato.github.io/stock-screener-automation/historico-recalculado.html)
separa a regra reaplicada às coletas de ações e FIIs da simulação
retrospectiva, que usa dados revistos, estimativas e cobertura parcial de
DY. Nenhuma das séries substitui as seleções registradas na época.

## Ordem de processamento

O score é calculado no universo completo da execução, antes dos pisos de
elegibilidade. Cada indicador vira um ranking percentílico. Para indicadores
em que menor é melhor, o percentil é invertido por `100 - percentil`.
O score é a média de **sete fatores com peso 1/7**, limitado a 0–100 e
arredondado a uma casa decimal. Valores ou colunas ausentes recebem nota 50.

A seleção aplica os critérios mínimos, ordena por score decrescente,
desempata pelo ticker em ordem alfabética e limita o resultado a `top_n`.
As ações são deduplicadas por empresa após a ordenação: fica a classe com
melhor posição. A chave usa o nome normalizado ou o radical do ticker quando
o nome não está disponível.

O código atual não aplica cortes Q25/Q75 nem tem fallback de quartis.
Pode haver menos de 20 ativos. Se o Top FII ou Top Ações ficar vazio,
`main.py` interrompe a execução.

## FIIs

Sete fatores do score:

- `DY (12M) MÉDIA`: maior é melhor;
- `P/VP`: menor é melhor;
- `LIQUIDEZ DIÁRIA (R$)`: maior é melhor;
- `PATRIMÔNIO LÍQUIDO`: maior é melhor;
- `RENTAB. PERÍODO`: maior é melhor;
- `TAX. ADMINISTRAÇÃO`: menor é melhor;
- `TAX. PERFORMANCE`: menor é melhor.

Pisos atuais de `config.yaml`:

- P/VP presente e maior que zero;
- DY médio de 12 meses presente e **maior que 0,3%** (`0.003`);
- liquidez diária presente e **maior que R$ 100.000**;
- patrimônio líquido presente e **maior que R$ 50.000.000**;
- até 20 FIIs.

Na elegibilidade, se a coluna inteira `DY (12M) MÉDIA` não existir, o filtro
usa `DIVIDEND YIELD` para compatibilidade histórica. Um valor nulo numa coluna
existente não aciona esse fallback. O score continua usando seus sete fatores:
o DY médio ausente recebe nota neutra.

## Ações

Sete fatores do score:

- `Dividend Yield`: maior é melhor;
- `Preço/VPA`: menor é melhor;
- `EV/EBITDA`: menor é melhor;
- `Margem Líquida`: maior é melhor;
- `ROInvC` (ROIC): maior é melhor;
- `RPL` (ROE): maior é melhor;
- `Volume Diário Médio (3 meses)`: maior é melhor.

Pisos atuais:

- ticker e preço presentes; tickers repetidos são removidos;
- Preço/VPA e EV/EBITDA presentes e maiores que zero;
- Dividend Yield presente e **maior que 2%** (`0.02`);
- liquidez presente e **maior que R$ 500.000**;
- valor de mercado presente e **maior que R$ 200.000.000**;
- até 20 empresas.

Margem Líquida e ROA positivos não são filtros fixos atuais. ROA, P/L e
EV/EBIT não integram os sete fatores do score de ações.

## Como ler Status

- `Rank #N`: posição no Top N.
- `Aprovado (fora do Top N)`: passou nos pisos e ficou fora do limite.
- `Eliminado no filtro fixo: ...`: primeira condição que falhou.
- `Eliminado por duplicidade da empresa`: outra classe da mesma empresa foi
  priorizada na seleção de ações.

Snapshots antigos podem guardar metodologia e rótulos anteriores. Atualizar
a documentação não recalcula o histórico já observado.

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
alternativa Frankfurter, que compara com a cotação de referência anterior, e cinco maiores criptomoedas por valor de mercado via
CoinGecko, em BRL.

**Referências de desempenho.** Nas curvas de ações, FIIs, mista e Híbrida,
[indices.json](data/historico/indices.json) contém IBOV e IFIX de retorno
total da B3 via G20 e CDI acumulado do SGS 12, com início incluído e fim
excluído. Compara-se somente quando há níveis nas datas necessárias.
IVVB11 usa preço em reais do COTAHIST na simulação e cotações do snapshot
nas coletas. IMOB não tem série diária histórica validada. O IPCA permanece
mensal nos indicadores. Os Top 20 medem preço sem proventos em dinheiro,
por isso a tela mostra os níveis finais de cada série separadamente, sem calcular excesso contra os índices de retorno total.
Consulte a [auditoria das curvas](../research/radar/RETORNOS.md).

**Campos de benchmark do snapshot.** `src/benchmark.py` usa Yahoo/yfinance
para IBOV (`^BVSP`), IMOB (`IMOB.SA`) e IVVB11 (`IVVB11.SA`). Nessa saída
legada, XFIX11.SA aproxima IFIX. CDI, IPCA e IGP-M seguem os acumulados
calculados para os campos do snapshot. A publicação desses campos não
prolonga as referências de desempenho.

**Pesquisa retroativa:** informes mensais de FIIs da CVM, com data de entrega,
e COTAHIST da B3 para negociação. O motor de retorno ajustado usa Yahoo e
registra cobertura. Veja [Backtests](BACKTEST_RETROATIVO.md).

## Configuração e limites

`config.yaml` concentra caminhos, fontes/timeouts, pisos e mapeamento de
colunas. Os pesos/direções do score, limites de ML, perfis híbridos e cron
ficam no código ou no YAML do workflow.

O score é relativo ao universo coletado naquela data. Uma nota alta não é
uma probabilidade de ganho nem garante retorno ou segurança. A disponibilidade
das fontes e os dados ausentes afetam o resultado.
