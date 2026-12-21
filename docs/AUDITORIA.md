# Auditoria da documentação · 10/12/2026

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

## Evidência e limites

- Código e configuração: [fontes e filtros](../config.yaml), [execução semanal](../.github/workflows/run_screener.yml), [publicação](../.github/workflows/publish_dashboard.yml), [verificador](../scripts/dashboard_release.py), [interface](index.html).
- Superfícies: [Psyche no Pages](https://italostatonato.github.io/stock-screener-automation/), [série recalculada no Pages](https://italostatonato.github.io/stock-screener-automation/historico-recalculado.html) e [série na réplica](https://radar-semanal-italo.italo-st.chatgpt.site/historico-recalculado.html). A série pública foi verificada no deploy correspondente. A página da série na réplica respondeu HTTP 200 nesta auditoria. O contador e o endpoint de versão da réplica não foram revalidados.
- A pesquisa de ações usa a regra de dezembro e coletas disponíveis. O backtest observado, a pesquisa point-in-time de FIIs e o ML têm dados e premissas próprios. Não há validação de desempenho futuro nesta auditoria.
- A revisão é documental. Não houve coleta nova, republicação de dados, alteração de segredos, nem auditoria de segurança do código.

- Validação local: 213 testes aprovados. O healthcheck somente leitura retornou aviso apenas para os três snapshots incompletos já conhecidos (21, 24 e 25/08/2026), sem erro novo.
