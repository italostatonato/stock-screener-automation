# Auditoria de retorno dos modelos de 7 dias

**Conclusão em 24/12/2026, com dados até 21/12.** O pico do Random Forest cai de **+823,8287% para +4,9975%** ao comparar as mesmas quantidades de ações. Dois grupamentos mudaram a unidade de preço. O erro de 818,8311 pontos percentuais já estava em [09/11](../../docs/data/2026-11-09.json) e persistiu em [21/12](../../docs/data/2026-12-21.json). As previsões de ambas as datas foram preservadas. As reavaliações de [09/11](../../docs/data/ml-audit/2026-11-09.json) e [21/12](../../docs/data/ml-audit/2026-12-21.json) são arquivos adicionais.

## Evidência por posição

A base interna de 02/11 tinha 957 previsões de ações de 7 dias. Conferi a classificação completa por modelo em `data/ml/model_predictions_acoes.parquet`. As 50 linhas públicas são uma seleção do Ensemble. Os 20 primeiros de cada modelo foram fixados antes de verificar a saída. Havia 956 retornos observáveis, incluindo todos os 20 das quatro carteiras. O histórico de entrada identifica a tabela pública do [Fundamentus](https://www.fundamentus.com.br/resultado.php) como fonte nesta data.

O [COTAHIST de 2026 da B3](https://bvmf.bmfbovespa.com.br/InstDados/SerHist/COTAHIST_A2026.ZIP) confirma os preços em reais por ação, fator de cotação 1. O dia 02/11 foi feriado. As coletas de 02/11 e 09/11 correspondem a fechamentos de **30/10 e 06/11** para esses dois papéis. O pregão de 03/11 traz o marcador EG e outra distribuição para ambos. O ISIN permanece o mesmo. Usar o próprio fechamento de 09/11 introduziria informação posterior à coleta.

| Papel | ISIN e distribuição | Entrada e saída | Operação vigente em 03/11 | Retorno bruto entre telas | Retorno na mesma unidade | Contribuição antes → depois, p.p. |
|---|---|---|---|---:|---:|---:|
| SEQL3 | BRSEQLACNOR2, 109 → 110 | 0,04 → 6,25 | [150 antigas por 1 nova, Sequoia/CVM](https://www.rad.cvm.gov.br/ENETCONSULTA/frmDownloadDocumento.aspx?CodigoInstituicao=1&Tela=99&descTipo=IPE&numProtocolo=1573992&numSequencia=1098698&numVersao=1) | +15.525% | +4,1667% | +776,2500 → +0,2083 |
| TCSA3 | BRTCSAACNOR3, 112 → 113 | 0,57 → 5,42 | [10 antigas por 1 nova, Tecnisa](https://ri.tecnisa.com.br/Download/2026-11-03---Aviso-aos-Acionistas---Encerramento-do-periodo-de-recomposicao-PT?=KwgUoxkRH+WezK5XxGvceg%3D%3D) | +850,8772% | −4,9123% | +42,5439 → −0,2456 |

O retorno individual usa `preço final / preço inicial × unidades novas / unidades antigas − 1`. O valor de uma posição inteira de SEQL3 era R$ 6,00 e o de TCSA3 era R$ 5,70. Isoladamente, corrigir TCSA3 deixaria o Random Forest com +781,04%. O retorno é de preço entre coletas, sem dividendos, custos, impostos ou tratamento individual de frações. Não é o resultado de uma ordem executada.

| Modelo | SEQL3 / TCSA3 na carteira | Média anterior | Média corrigida | Outros 18, contribuição em p.p. |
|---|---:|---:|---:|---:|
| Random Forest | 2 / 9 | +823,8287% | +4,9975% | +5,0348 |
| LightGBM | 4 / 10 | +823,6350% | +4,8038% | +4,8411 |
| CatBoost | 9 / 5 | +822,4634% | +3,6322% | +3,6695 |
| XGBoost | 3 / 12 | +820,4870% | +1,6559% | +1,6932 |

Cada linha abaixo mostra a posição efetivamente usada e o retorno corrigido dividido por 20, em pontos percentuais. Traço indica ausência da carteira. A soma usa os valores antes do arredondamento.

| Papel | RF | LightGBM | CatBoost | XGBoost | Contribuição corrigida (p.p.) |
|---|---:|---:|---:|---:|---:|
| AGXY3 | 1 | 1 | 2 | 1 | +0,0000 |
| AMAR3 | — | 18 | — | — | +0,9524 |
| AMBP3 | — | 7 | 11 | 14 | +0,0000 |
| AZEV4 | 20 | — | — | — | +0,7246 |
| AZTE3 | — | 20 | — | — | -0,5063 |
| BHIA3 | 13 | — | 16 | — | +0,1449 |
| BRBI11 | 10 | — | — | 20 | +0,0151 |
| BRPR3 | — | — | — | 16 | +0,0000 |
| CSAN3 | 19 | — | — | — | +0,9442 |
| ENJU3 | — | 11 | 15 | 6 | +0,5831 |
| EVEN3 | — | 17 | — | — | +0,5714 |
| FASA3 | 6 | 2 | 6 | 9 | -0,3448 |
| GFSA3 | 7 | — | 7 | 11 | +0,0000 |
| JFEN3 | — | — | — | 17 | -0,5286 |
| LJQQ3 | 17 | — | 10 | — | +0,5263 |
| LPSB3 | — | 14 | — | — | +0,0505 |
| LUPA3 | 15 | — | — | 13 | +0,2016 |
| MEAL3 | — | 15 | — | — | -0,0658 |
| MNDL4 | — | — | 14 | — | +0,0000 |
| MOVI3 | — | — | 20 | 18 | +0,6684 |
| ONCO3 | — | 19 | — | — | +1,4474 |
| PDGR3 | 4 | 5 | 8 | 4 | +0,8333 |
| PMAM3 | 3 | 6 | 3 | 8 | +0,4167 |
| PTBL3 | 12 | — | — | 19 | -0,1923 |
| RAIZ4 | 5 | 9 | 13 | 10 | +0,0000 |
| RCSL3 | — | 13 | — | 7 | -0,2059 |
| RCSL4 | 8 | 8 | 4 | 5 | +0,5000 |
| RVEE3 | — | 12 | 17 | — | +0,0000 |
| SEQL3 | 2 | 4 | 9 | 3 | +0,2083 |
| TASA3 | 16 | — | — | — | +0,1562 |
| TASA4 | 18 | — | — | — | -0,1253 |
| TCSA3 | 9 | 10 | 5 | 12 | -0,2456 |
| TOKY3 | 14 | 3 | 1 | 2 | +0,6092 |
| TRPN3 | — | 16 | — | — | +0,0000 |
| USIM5 | — | — | 18 | — | -0,0300 |
| VIVR3 | — | — | 19 | 15 | -0,8626 |
| VVEO3 | 11 | — | 12 | — | +0,6250 |

## Alcance e limites da correção

* [Registro de eventos](../../src/ml_events.py) por primeira **coleta em nova unidade**, verificada nos preços de entrada e nos marcadores da B3. A data ex pode preceder a coleta. Comparação com o [arquivo G20 fixado](https://github.com/iorb07-ica/g20-dados/tree/3cc81410b036e1f8ae5420eecf5521eedbd767a4/dados/proventos/br), incluindo classe e multiplicador. É uma referência secundária. Datas de aprovação e razões arredondadas exigem conferência. A rotina semanal não consulta o G20 nem incorpora o painel de simulação.
* Os campos originais de preço, inclusive o preço futuro bruto, ficam preservados. A coluna `ML_Multiplicador_Nd` informa a conversão de quantidade para 7, 30, 60 ou 90 dias. Fatores sucessivos se multiplicam. O preço anterior, em unidade atual, e o retorno desde a coleta anterior também são corrigidos. Colunas de auditoria e todos os preços, datas e retornos futuros ficam fora dos atributos de treino.
* Saltos residuais de pelo menos quatro vezes em qualquer sentido entre coletas adjacentes entram em quarentena com alerta. O histórico continua visível e ficam indefinidos os retornos que atravessam a quebra pendente. O limite é triagem operacional, não um teto de retorno. Movimentos menores podem exigir revisão manual. As quedas legítimas de PDGR3 em 19/10 (−79,17%, distribuição 124 inalterada) e de RDLI11 em 10/07 (−80,85%, cotação ex-amortização) permanecem. São variações de preço e podem divergir do retorno total.
* O [informe de Gravataí Shopping](https://fnet.bmfbovespa.com.br/fnet/publico/exibirDocumento?cvm=true&id=1331249#page=26) informa troca de SHOP11 para GRAV11. Na série de SHOP11, a última negociação localizada no COTAHIST é 26/06 a R$ 36,50. A partir da coleta de 31/08 aparece R$ 2.802,97, sem preço de bolsa equivalente. Os alvos envolvendo esta série desde a ruptura ficaram indisponíveis. Não houve emenda automática com GRAV11. O antigo preço carregado entre junho e agosto também exige cautela.
* A série histórica representa a informação capturada pelo site. Em 02/11, 565 de 957 ações tinham volume médio informado como zero. Entre os quatro modelos, XGBoost, CatBoost e LightGBM tinham uma posição assim cada. Mantive essas posições, identifiquei as de liquidez explicitamente não positiva e preservei a composição prevista. Não há prova de negociação efetiva para cada linha. Em 135 janelas-modelo de ações há 624 posições com liquidez não positiva em 2.700. Os resultados não demonstram executabilidade.
* Para cada horizonte, a saída é a primeira coleta da classe em D+h até D+h+6. Se o ticker sumir, outra data posterior não completa o alvo. Em cada data, o Top exige 20 scores finitos, ordem decrescente com desempate alfabético, 20 retornos válidos e mesma data de realização. O 21º nunca substitui um ausente. Excluir janelas incompletas ainda pode introduzir viés amostral. O IC é de Spearman nos pares disponíveis na mesma saída. O alpha usa somente pares com a referência na mesma janela. O Score Top aqui é a ordenação por score do painel de previsões antes dos pisos oficiais.
* Os campeões usam a mediana do alpha nas janelas comuns com a referência e os concorrentes elegíveis. Confiança usa o indicador heurístico vigente (40% cobertura, 25% acertos, 25% IC, 10% alpha), com o mínimo alinhado às três janelas da projeção. Não é uma probabilidade de acerto. Janelas sobrepostas não são observações independentes. As datas posteriores ao corte não entram em métricas ou maturidade.

### Eventos adicionais

As datas abaixo indicam a última data com direito segundo o arquivo de eventos e a primeira coleta já na nova escala. Provas de alteração incluem o COTAHIST, o arquivo de eventos e os documentos dos emissores. Alguns links de protocolo foram localizados no [índice IPE da CVM](https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/IPE/DADOS/ipe_cia_aberta_2026.zip), sem leitura automatizada do PDF quando a consulta não o disponibilizou.

| Papel | Último com → nova coleta em 2026 | Antigas → novas | Referência |
|---|---|---|---|
| AZTE3 | 08/07 → 10/07 | 10 → 1 | [CVM 1543223](https://www.rad.cvm.gov.br/ENET/frmDownloadDocumento.aspx?Tela=ext&descTipo=IPE&CodigoInstituicao=1&numProtocolo=1543223&numSequencia=1067929&numVersao=1) |
| VVRI11 | 15/07 → 17/07 | 1 → 10 | [Fundos.NET 1244312](https://fnet.bmfbovespa.com.br/fnet/publico/exibirDocumento?id=1244312) |
| CTAX3 | 30/07 → 03/08 | 5.000 → 1 → 1.500 | [Edital da B3](https://www.b3.com.br/data/files/DB/10/D6/18/4C3F0A105BF9020AAC094EA8/Edital%20-%20Grupamento%20-%20CTAX%2002.10.2026%20_114_.pdf) |
| ORVR3 | 10/08 → 12/08 | 1 → 4 | [CVM 1556067](https://www.rad.cvm.gov.br/ENETCONSULTA/frmDownloadDocumento.aspx?CodigoInstituicao=1&Tela=99&descTipo=IPE&numProtocolo=1556067&numSequencia=1080773&numVersao=1) |
| LUPA3 | 13/08 → 17/08 | 10 → 1 | [Lupatech](https://ri.lupatech.com.br/upload/files/4201_20260610_FR_grupamento-de-acoes.pdf) e [CVM 1543794](https://www.rad.cvm.gov.br/ENET/frmDownloadDocumento.aspx?Tela=ext&descTipo=IPE&CodigoInstituicao=1&numProtocolo=1543794&numSequencia=1068500&numVersao=1) |
| TOKY3 | 27/08 → 30/08 | 20 → 1 | [CVM 1548516](https://www.rad.cvm.gov.br/ENETCONSULTA/frmDownloadDocumento.aspx?CodigoInstituicao=1&Tela=99&descTipo=IPE&numProtocolo=1548516&numSequencia=1073222&numVersao=1) |
| BTYU11 | 31/08 → 01/09 | 100 → 1 | [Fundos.NET 1318830](https://fnet.bmfbovespa.com.br/fnet/publico/exibirDocumento?id=1318830) |
| JFEN3 | 17/09 → 21/09 | 5 → 1 | [CVM 1559179](https://www.rad.cvm.gov.br/ENETCONSULTA/frmDownloadDocumento.aspx?CodigoInstituicao=1&Tela=99&descTipo=IPE&numProtocolo=1559179&numSequencia=1083885&numVersao=1) |
| ENJU3 | 08/10 → 12/10 | 10 → 1 | [Aviso da Enjoei](https://docs.publicnow.com/viewDoc?filename=183006%5CEXT%5C567A80024D2DFFF12CA20057F4FA178F08C4DE39_7573943E9CEF7041E50204CA2E255860997559BB.PDF) |
| RCSL3 e RCSL4 | 02/10 → 12/10 | 4 → 1 | [Proposta CVM 1559630](https://www.rad.cvm.gov.br/ENETCONSULTA/frmDownloadDocumento.aspx?CodigoInstituicao=1&Tela=99&descTipo=IPE&numProtocolo=1559630&numSequencia=1084336&numVersao=1), G20 e preços da B3 |
| FASA3 | 19/11 → 30/11 | 37 → 1 | [CVM 1578879](https://www.rad.cvm.gov.br/ENET/frmDownloadDocumento.aspx?Tela=ext&descTipo=IPE&CodigoInstituicao=1&numProtocolo=1578879&numSequencia=1103585&numVersao=1), G20 e preços da B3 |

## Consequências em 21/12

| Classe | Linhas | Alvos 7d antes → depois | Alvos ajustados 7 / 30 / 60 / 90 d | Janelas-modelo 7d antes → depois |
|---|---:|---:|---|---:|
| Ações | 34.782 | 33.737 → 33.727 | 31 / 144 / 247 / 322 | 144 → 135 |
| FIIs | 32.533 | 31.995 → 31.969 | 10 / 31 / 53 / 53 | 147 → 131 |

Entre os Top 20 de ações há 18 correções de unidade em 05/10 (5), 02/11 (8) e 23/11 (5). Os 15 retornos médios semanais por modelo de ações passaram a −1,48% no Random Forest, −2,01% no LightGBM, −0,15% no CatBoost e −1,82% no XGBoost. O campeão por alpha mediano mudou de CatBoost para Ridge em ações (15 janelas comuns) e de Ensemble para Extra Trees em FIIs (6). O maior indicador de confiança passou de LightGBM ações 53,92 para Ensemble FIIs 51,48.

**Treino isolado em 21/12.** Usei somente históricos observados, alvos já realizados até a data e as mesmas seis famílias de estimadores. Com 33.727 linhas treináveis de ações e 31.969 de FIIs, a ordenação simulada do Ensemble coincide com apenas 5/20 e 8/20 dos tickers previstos originalmente. A maior projeção simulada cai de 54,90% para 9,83% nas ações e de 250,98% para 6,32% nos FIIs. Essa comparação não é prova de melhor desempenho futuro. O modelo originalmente treinado podia conter alvos errados. A reavaliação mede suas previsões reais e os scores originais permanecem nos arquivos. A primeira medida de desempenho de um modelo treinado na base corrigida requer uma nova previsão e uma saída futura.

## Reproduzir e reverter

Na raiz do projeto, com `requirements.txt` instalado e a revisão com última coleta em 21/12/2026, execute os comandos abaixo. A simulação opcional roda os seis modelos e grava só em cache.

```sh
python -m scripts.rebuild_ml_audit
python -m scripts.rebuild_ml_audit --simulate
python -m scripts.rebuild_ml_audit --apply
python -m pytest -q tests/test_dataset_builder.py tests/test_ml_models.py tests/test_exporter_ml.py tests/test_ml_confidence.py tests/test_ml_7d_primary.py tests/test_exporter_output.py tests/test_ml_audit.py
```

* Sem opção, o script grava somente em `.radar-cache/ml-audit`. O arquivo local `carteiras.json` guarda a decomposição das 266 janelas válidas por ticker. O modo de aplicação atualiza apenas os dois datasets derivados, o agregado de performance e o subdiretório `docs/data/ml-audit`. Os arquivos anteriores alterados são preservados no cache por SHA-256. O índice de revisões é instalado por último. Permanecem intactos o histórico de entrada, o lake, os registros de previsão e os JSONs observados.
* São 33 datas com avaliação anterior e horizonte principal 7d. Os registros de 30d não entram como previsão supervisionada de 7d. O Score Top independe de horizonte. Em seis datas também muda a validação de exibição no ranking, sem alterar posição, score ou previsão bruta. A tela deve usar a revisão só para a mesma data. A rotina semanal gera métricas e carteiras diretamente pelo cálculo comum de `src/ml_metrics.py`.
* Validação local com 30 testes aprovados. A regeneração produziu os mesmos bytes nos 37 artefatos e a função de exportação de ML reproduziu as cinco chaves da revisão de 21/12. Para desfazer, reverta juntos o código e os três parquets derivados da revisão, bem como a integração da tela e o subdiretório adicional. Se houver novas coletas, reconstrua os derivados a partir dos históricos correntes para conservar essas observações. Nenhum treino retrospectivo é anexado à série de previsões.

### Conferência adicional de FASA3

No par de coletas de 23 a 30/11, a primeira ainda traz R$ 0,22 por ação antiga. O preço de R$ 5,77 equivale a 5,77 / (37 × 0,22) − 1 = −29,12%. Sua contribuição nos cinco Top 20 afetados passa de +126,14 p.p. para −1,46 p.p. Os resultados corrigidos das carteiras são CatBoost −4,787%, Ensemble −0,056%, LightGBM −3,477%, Random Forest −2,842% e XGBoost +1,151%. O teste de regressão confere o rótulo de sete dias e o conjunto dos modelos.
