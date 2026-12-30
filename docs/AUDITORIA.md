# Auditoria da documentação

## Revisão de 28/12/2026

A revisão parte de [b61a187](https://github.com/italostatonato/stock-screener-automation/commit/b61a187702c5f131e4d4eb390f59abf37dd8e00d). Os números da rodada de pesquisa têm corte em 21/12/2026. A proteção de semana já coletada no disparo manual e a verificação independente estão descritas em [Operação](OPERATIONS.md). Sua configuração não comprova êxito do agendamento na nuvem.

| Tema | Critério verificado no código |
|---|---|
| [Classificação](../research/radar/PUBLICACAO.md) | Coletas recalculadas de ações e FIIs e simulação com insumos revistos ficam separadas das decisões originais. |
| [Retornos](../research/radar/RETORNOS.md) | O painel abre na simulação retrospectiva e permite consultar coletas. O intervalo exige os 20 papéis por classe. Os trechos após falha têm nova base zero. IFIX e IBOV são índices de retorno total. CDI não é extrapolado. |
| [Híbrida](DASHBOARD.md) | Os pesos iniciais dos blocos determinam as contribuições no trecho. A carteira mista restaura 50/50 semanalmente. O simulador trimestral aloca o caixa informado sem vendas. |
| [ML](../research/radar/ML_AUDITORIA.md) | Três janelas válidas para confiança, cinco para cobertura plena. São obrigatórios os 20 retornos na mesma data de saída. As revisões preservam previsões e só são aplicadas ao snapshot da data correspondente. |
| [Wiki](DOCUMENTATION.md) | A comparação de origem com `master` da wiki em `921da07` identificou diferenças em Backtests, Como-Funciona, Dashboard e Home. A publicação é independente do Pages. |

A [execução manual de 28/12](https://github.com/italostatonato/stock-screener-automation/actions/runs/52354416384)
gravou os dois envelopes, a partição do lake e o snapshot do Top 20
na [revisão de dados 4b9a454](https://github.com/italostatonato/stock-screener-automation/commit/4b9a4544ce6ca6c55e79d8f9e83c78d60bcba8c7).
A consulta passou a 66 datas de ações e 70 de fundos. Há 61 intervalos
observados por classe, com 20 retornos válidos por classe no intervalo mais
recente. Simulação, IBOV e IFIX ainda têm corte em 21/12. O CDI foi conciliado em 29/12 para a saída de 28/12. A contagem de
datas da [maturidade do ML](ML_CONFIDENCE.md) também encerra em 21/12,
por usar o índice disponível antes da exportação. A execução manual não
comprova funcionamento dos disparos agendados.

Abaixo fica o registro anterior. Quantidades, diagnósticos e testes dessa
rodada se referem ao código daquela data.

## Revisão anterior de 10/12/2026

Escopo: README, contexto técnico, guias, arquivo bruto e cópia das 14 páginas da wiki. Referência de implementação: [f28c1fe](https://github.com/italostatonato/stock-screener-automation/commit/f28c1fe67e78d667f744462af85975683a7afaf7). Planos de apresentação, QA datados e resultados históricos são registros de época. A revisão não altera código do pipeline, configuração, rankings ou dados.

| Tema | Estado conferido e correção nos guias |
| --- | --- |
| Coleta em produção | Segunda-feira às 10h07 de Brasília, com contingências às 10h17 e 11h17. Um agendamento não repete coleta quando já existe snapshot válido da semana. |
| Testes e publicação | Push relevante pode testar e publicar dados salvos, sem coletar. Republicação manual também não coleta. O deploy separado exige sucesso do Weekly e verifica revisão, índice e hash do snapshot nos dois endereços. |
| Fontes e seleção | Fundsexplorer ou Excel local para FIIs e Fundamentus para ações na rotina padrão. Liquidez da fonte de ações é de dois meses, apesar do nome legado da coluna. Score de sete fatores no universo antes dos filtros. ML não substitui o ranking. |
| Site | A abertura é Sobre a Psyche, com sete abas no total. Radar mostra mudanças semanais e seleção atual. Fichas usam capturas publicadas, com preço, nota e dividend yield quando disponíveis. Os guias agora separam montagem da carteira, rebalanceamento trimestral e curva histórica semanal. |
| Indicadores | Câmbio Frankfurter varia frente à referência anterior com data, não em janela fixa de 24h. Métricas de mercado e horizontes ML não implicam coleta diária. |
| Histórico | Rankings observados não são a série recalculada. O recálculo de ações tem 64 de 74 datas, 26 semanas, seletor e CSV. Dez lacunas permanecem sem ranking. A série não produz uma curva de retorno nem comprova cobertura desde 01/2025. |
| Dados brutos | O fluxo já está configurado para arquivar ações e FIIs antes da pontuação, com manifesto e criptografia. Teste sintético de recuperação aprovado. Validação posterior (21/12): a [execução manual de 14/12](https://github.com/italostatonato/stock-screener-automation/actions/runs/49330211587) teve sucesso e registrou os dois envelopes criptografados na `main`. Isso não valida a execução pelo cron nem cobre períodos antigos. Consulte o [guia do arquivo bruto](../RAW_ARCHIVE.md). |
| Wiki | A comparação com a revisão remota [5c2eda0](https://github.com/italostatonato/stock-screener-automation/wiki/_history) encontrou cinco páginas com texto diferente, incluindo retentativas e deploy antigos. A cópia versionada foi reconciliada com o código. A wiki remota é publicada separadamente. |

### Evidência e limites de 10/12/2026

- Código e configuração: [fontes e filtros](../config.yaml), [execução semanal](../.github/workflows/run_screener.yml), [publicação](../.github/workflows/publish_dashboard.yml), [verificador](../scripts/dashboard_release.py), [interface](index.html).
- Superfícies: [Psyche no Pages](https://italostatonato.github.io/stock-screener-automation/), [série recalculada no Pages](https://italostatonato.github.io/stock-screener-automation/historico-recalculado.html) e [série na réplica](https://radar-semanal-italo.italo-st.chatgpt.site/historico-recalculado.html). A série pública foi verificada no deploy correspondente. A página da série na réplica respondeu HTTP 200 nesta auditoria. O contador e o endpoint de versão da réplica não foram revalidados.
- A pesquisa de ações usa a regra de dezembro e coletas disponíveis. O backtest observado, a pesquisa point-in-time de FIIs e o ML têm dados e premissas próprios. Não há validação de desempenho futuro nesta auditoria.
- A revisão é documental. Não houve coleta nova, republicação de dados, alteração de segredos, nem auditoria de segurança do código.

- Validação local: 213 testes aprovados. O healthcheck somente leitura retornou aviso apenas para os três snapshots incompletos já conhecidos (21, 24 e 25/08/2026), sem erro novo.
