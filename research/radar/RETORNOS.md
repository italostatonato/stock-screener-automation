# Auditoria de retorno do Radar · 29/12/2026

O painel tem duas leituras. A primeira aplica os rankings simulados já publicados à evolução do preço. A segunda mede variações entre preços de tela das carteiras registradas em cada coleta. Nenhuma das duas constitui uma conta investida. O backtest de pesquisa com custos permanece separado.

| Série | Início | Última saída válida | Intervalos completos | Interrupções por sinal |
|---|---|---|---|---|
| Ações | 23/08/2021 | 21/12/2026 | 276 de 278 | JBSS3 em 02 e 09/06/25 |
| FIIs | 06/11/2017 | 07/12/2026 | 471 de 476 | MFII11 em 16/07/18, IRDM11 em 20/10/25, VCJR11 em 02/11/26 e OUJP11 em 07 e 14/12/26 |
| Mista e Híbrida balanceada | 23/08/2021 | 07/12/2026 | 272 de 278 | União das falhas no período comum |
| Coletas em comum | 04/07/2026 | 28/12/2026 | Ações 61 de 61 e FIIs 60 de 61 | RBRR11 sem cotação de saída em 09/11 |

**Tudo** pesquisa a história disponível e abre o trecho com mais pontos semanais. Em empate prevalece o mais recente. O seletor apresenta todos os trechos, cada um com datas e retorno próprios. Curva, cartões, pior queda desde um pico semanal, consulta, valores teóricos da Híbrida e CSV são da mesma seleção. A exportação identifica origem, base, fim, método e séries visíveis. IBOV e IFIX incluem proventos. Não calculamos excesso sobre esses índices. Nunca multiplicar trechos separados por lacunas. Os intervalos abrangem a seleção completa. Saídas sem preço, códigos ambíguos e reorganizações sem par comparável invalidam a semana. O último ranking não tem retorno futuro. Não avançar o último preço, ignorar o ativo ou trocá-lo por sobrevivente. A incompletude pode introduzir viés.

## Conferência da revisão de 29/12

A auditoria de 28/12 conciliou 2.540 preços das carteiras e as composições em 23 datas comuns desde 31/08. Nos 39 sinais comuns anteriores, as carteiras do arquivo de backtest divergem do recálculo dos rankings em ambas as classes. Em 06/07 coincidiram só 2 ações e 5 FIIs. Mantivemos esses sinais em **Carteiras legadas**, com saída até 31/08, sem encadear com **Coletas do Radar**. Entre 21 e 25/08 houve três sinais exclusivos de FIIs. A leitura semanal usa a última observação da semana, acumulando as variações intermediárias. Em aberturas sem índice, a base começa na primeira observação semanal comum que ainda permita medir um retorno. Na Híbrida, uma referência obrigatória ausente divide os trechos.

| Controle de FIIs | Início | Fim | Variação de preço |
|---|---|---|---:|
| Simulação · Tudo · 1 | 06/11/2017 | 16/07/2018 | −5,6538% |
| Simulação · Tudo · 2, padrão | 23/07/2018 | 20/10/2025 | −25,3751% |
| Simulação · Tudo · 3 | 27/10/2025 | 03/11/2026 | −21,8777% |
| Simulação · Tudo · 4 | 09/11/2026 | 07/12/2026 | −3,4574% |
| Simulação · 1M | 23/11/2026 | 07/12/2026 | +3,3247% |
| Coletas · último trecho | 09/11/2026 | 28/12/2026 | −4,7173% |
| Coletas · 1M | 30/11/2026 | 28/12/2026 | −3,2227% |

A simulação tenta avaliar até 21/12. As duas últimas saídas de FIIs esbarram em OUJP11. Nas coletas as referências IBOV, IFIX e CDI chegam até 21/12. Em 28/12 os cartões mostram ausência e o CSV deixa a célula vazia. A carteira mista simulada em Tudo tem quatro resultados independentes de −10,3871%, −0,4549%, −17,2980% e −0,8876%. Nenhum representa o retorno acumulado entre 2021 e 2026.

## Cálculo e fontes

[Simulação](../../docs/data/historico/simulacao.json) conferida por classe, ticker, posição e score em 15.120 posições. As bases revisadas e os limites de disponibilidade estão em [Lacunas](LACUNAS.md). Não são sinais observados na época. Na segunda D o corte de preços é o pregão anterior. Execução teórica no fechamento da primeira sessão em ou após D e saída no fechamento de execução seguinte. Feriados seguem o calendário efetivo do [COTAHIST](B3.md). Procura por ISIN, quantidade negociada positiva e preço unitário. Retorno individual = preço final × produto dos fatores de quantidade / preço inicial − 1. Inclui eventos com entrada ≤ data-com < saída. A classe é a média dos 20 retornos. Composição semanal, frações ideais, sem custo, tributo, caixa de dividendos, JCP, rendimentos, direitos ou amortizações. Uma amortização pode reduzir o preço sem que o caixa apareça na curva.

Eventos do [G20 arquivado](https://github.com/iorb07-ica/g20-dados/tree/3cc81410b036e1f8ae5420eecf5521eedbd767a4) com identidade e fator confirmados. Complementos por data-com em [retornos.py](retornos.py) e campo ajustes do [resultado](../../docs/data/historico/retornos.json).

* [Unipar](https://ri.unipar.com/informacoes-aos-investidores/proventos-e-bonificacoes/) 20/04/22 ×1,10, [Gerdau](https://api.mziq.com/mzfilemanager/v2/d/21e1d193-5cab-456d-8bb8-f00a49a43c1c/1b52b77f-7ca4-2f20-7813-31da2d035a6a) 21/03/23 ×1,05, [SLCE3](https://statusinvest.com.br/acoes/slce3) 08/05/23 ×1,10 e [POMO3](https://statusinvest.com.br/acoes/pomo3) 07/03/24 ×1,20.
* [HGBS11](https://hedgeinvest.com.br/arquivos/HGBS/Demonstracoes_Financeiras/2019_12_HGBS_Parecer_Auditoria.pdf#page=28) 26/04/18 ×10 e [BCFF11](https://fnet.bmfbovespa.com.br/fnet/publico/exibirDocumento?id=563338) 28/11/23 ×8. [ARCT11 → RZAT11](https://fnet.bmfbovespa.com.br/fnet/publico/exibirDocumento?id=403727) troca de código em 26/01/23, mesmas cotas. A permanência de B após ex-rendimento não duplica o desdobramento. [BRCR11](https://www.b3.com.br/data/files/DD/31/4A/06/704DE810C54843E8DC0D8AA8/OC%20053-2024%20PRE%20BRCR%20Amortiza%C3%A7%C3%A3o%20Parcial%20%28PT%29.pdf) em abril de 2024 teve amortização parcial, sem multiplicador. A detecção por distribuição, espécie, eventos e saltos não garante que todos os eventos históricos tenham sido publicados.
* IBOV e IFIX de retorno total via G20. CDI do [BCB SGS 12](https://api.bcb.gov.br/dados/serie/bcdata.sgs.12/dados?formato=json&dataInicial=01/12/2026&dataFinal=21/12/2026), produtório do início inclusive ao fim exclusive conforme [B3](https://www.b3.com.br/pt_br/market-data-e-indices/indices/indices-de-segmentos-e-setoriais/di/metodologia-de-calcudo-acumulado-de-di/). Níveis normalizados só nas datas do painel. IVVB11 por preço em reais. Não interpretar diferenças contra índices de retorno total como alfa líquido. [IMOB](IMOB.md) sem série confiável. IPCA mensal fica no macro.

Coletas originais usam cada composição comum e cotação da própria coleta, que pode ser intradiária, defasada ou sem liquidez. A tela resume por semana. Só calcula comparações com nível de referência na data-base. A mista reaplica metade em cada classe semanalmente. A híbrida calcula a soma dos retornos acumulados de cada bloco vezes o peso inicial. Sem caixa novo, a revisão trimestral não requer transações entre blocos. O simulador separado direciona aportes e proventos líquidos informados aos déficits, sem vendas. No exemplo de R$ 50 mil + R$ 5 mil, ações recebem zero e FIIs recebem R$ 1.857,14.

## Reprodução, atualização e reversão

Usar os caches locais descritos em B3, PROVENTOS e LACUNAS. Não automatizar downloads do site B3. As séries retrospectivas ficam congeladas até nova revisão dos insumos. A coleta semanal atualiza os intervalos observados no snapshot, os recorrentes e as métricas de [ML](ML_AUDITORIA.md). O arquivo observados.json preserva o corte de 21/12, gerado por src.portfolio_intervals.observed_intervals("data", "2026-12-21"). Referências históricas não são prolongadas artificialmente. Para avançar, conferir previamente o novo lote de preços, G20, eventos e SGS, atualizar o corte do adaptador e a verificação das novas lacunas. Não misturar séries de provedores. Os dados de simulação não participam do treino.

```sh
python -m research.radar.retornos
python -m research.radar.referencias
python scripts/rebuild_ml_audit.py
python -m pytest tests/ -q
node --test tests/*.test.cjs
python scripts/dashboard_release.py validate --minimum-date 2026-12-21
python scripts/audit_return_inputs.py --json
python scripts/check_returns_browser.py --shots .radar-cache/curvas
python scripts/check_radar_browser.py
python scripts/check_ranking_browser.py
```

Os testes de navegador aceitam --origin com cada URL pública. Usam Chrome e Selenium. O teste do painel percorre sete abas e três larguras, alterna períodos, origens, ativos, modelos e perfis, testa alteração de peso, exemplo trimestral, modal e CSV. O teste de rankings compara os quatro CSVs com os JSONs. A publicação confere revisão e hashes nas duas origens. Para desfazer, reverter o merge em branch de manutenção, preservando as coletas posteriores e regenerando os derivados se preciso. Publicar após a suíte. Não restaurar históricos de entrada a partir de uma revisão antiga.
