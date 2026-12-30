# Radar Semanal

Boletim quantitativo semanal de ações e FIIs brasileiros, com dados públicos,
score multifatorial, Excel, dashboard, histórico, backtests e ML em modo sombra.

**Revisado em 28/12/2026.** Os guias acompanham as correções do pipeline,
dos dados, do ML e do dashboard. Consulte o
[estado da revisão](https://github.com/italostatonato/stock-screener-automation/wiki/Manutencao-da-Documentacao).
Snapshots históricos podem refletir regras anteriores. Projeto educacional e analítico,
não uma recomendação de investimento.

## Acessar o site

- [Radar Semanal no Sites](https://radar-semanal-italo.italo-st.chatgpt.site/): réplica do dashboard com contador
  de visitantes únicos por navegador desde 29/09/2026.
- [Dashboard no GitHub Pages](https://italostatonato.github.io/stock-screener-automation/): publicação original e origem
  dos snapshots consultados pelo site.

O site no Sites está público, conforme verificação de **05/10/2026**.
O servidor espelha o HTML e os dados do Pages, com cópia de contingência se a
origem falhar. A aba visível verifica a versão a cada 60 segundos e pode
recarregar automaticamente; isso não altera a coleta semanal. Consulte [Site e visitantes](https://github.com/italostatonato/stock-screener-automation/wiki/Site)
para saber como o contador funciona e como o site é atualizado.

- [Histórico recalculado de ações e FIIs](https://italostatonato.github.io/stock-screener-automation/historico-recalculado.html).

## Funcionamento atual

- FIIs via Fundsexplorer/Selenium ou Excel local; ações via Fundamentus/HTTP.
- Score no universo completo, com sete fatores de peso 1/7 por classe.
- Pisos de elegibilidade, ordenação por score/ticker e até 20 ativos.
  Ações são deduplicadas por empresa. Não há seleção por quartis.
- A Híbrida mantém os pesos iniciais como base de cálculo, com os blocos variando livremente. Aporte inicial e rebalanceamento trimestral sem vendas têm simuladores separados.
- As curvas abrem em simulação retrospectiva. A opção de coletas usa os preços de tela das carteiras originais. Cada intervalo exige as 20 posições por classe. Lacunas separam trechos com base zero. IFIX e IBOV são índices de retorno total e o CDI não é extrapolado.
- Arquivo bruto criptografado, lake observado e saídas Parquet, Excel e JSON por data.
- Em 28/12/2026, o histórico recalculado tinha 66 datas de ações e 70 de FIIs. A simulação, o IBOV e o IFIX permanecem em 21/12/2026. O CDI foi conciliado posteriormente até 28/12 e tem atualização semanal condicionada à integridade das taxas.
- Pesquisa point-in-time de FIIs em uma camada separada.
- O ML em modo sombra exige 20 retornos válidos na mesma data para cada janela. A confiança começa com três janelas válidas e tem meta de cinco. Projeções exigem três janelas do mesmo modelo, classe e horizonte e valor finito até ±50%.

A coleta é agendada semanalmente, segunda-feira às **10h07 de São Paulo**,
com contingências às 10h17 e 11h17. O Weekly manual também preserva a coleta válida da semana. A [verificação independente](https://github.com/italostatonato/stock-screener-automation/wiki/Troubleshooting) acompanha os dados e a publicação. O novo ranking é publicado após o processamento.
Datas dos snapshots e indicadores diários não implicam coleta diária do screener.
A revisão documental não altera a coleta. Consulte o [registro de auditoria](https://github.com/italostatonato/stock-screener-automation/blob/main/docs/AUDITORIA.md).

Resultados no [dashboard](https://italostatonato.github.io/stock-screener-automation/)
e nos artefatos do [workflow](https://github.com/italostatonato/stock-screener-automation/actions/workflows/run_screener.yml).
A entrega local de Excel depende de `SCREENER_EXCEL_OUTPUT_DIR`.

## Guias

- [Como funciona](https://github.com/italostatonato/stock-screener-automation/wiki/Como-Funciona)
- [Dashboard](https://github.com/italostatonato/stock-screener-automation/wiki/Dashboard)
- [Site e visitantes](https://github.com/italostatonato/stock-screener-automation/wiki/Site)
- [Metodologia de filtros e score](https://github.com/italostatonato/stock-screener-automation/wiki/Metodologia-de-Filtros)
- [Modelos ML](https://github.com/italostatonato/stock-screener-automation/wiki/Modelos-ML)
- [Confiabilidade ML](https://github.com/italostatonato/stock-screener-automation/wiki/Confiabilidade-ML)
- [Backtests](https://github.com/italostatonato/stock-screener-automation/wiki/Backtests)
- [Configuração (config.yaml)](https://github.com/italostatonato/stock-screener-automation/wiki/Configura%C3%A7%C3%A3o-%28config.yaml%29)
- [Fontes de dados](https://github.com/italostatonato/stock-screener-automation/wiki/Fontes-de-Dados)
- [Como rodar localmente](https://github.com/italostatonato/stock-screener-automation/wiki/Como-Rodar-Localmente)
- [Troubleshooting](https://github.com/italostatonato/stock-screener-automation/wiki/Troubleshooting)
- [Manutenção da documentação](https://github.com/italostatonato/stock-screener-automation/wiki/Manutencao-da-Documentacao)

A cópia versionada destas páginas fica em
[docs/wiki](https://github.com/italostatonato/stock-screener-automation/tree/main/docs/wiki).
A revisão e a publicação nos dois repositórios são descritas no guia de manutenção.
