# Quem ficou sem DY no Radar Semanal?

**Atualização de 24/12/2026** · A [publicação e auditoria](PUBLICACAO.md) descreve a etapa posterior aprovada. O site distingue as classificações retrospectivas dos recálculos de coletas. A análise de viabilidade abaixo registra a decisão anterior e continua válida para a substituição de fornecedores e o uso em backtest.

**Recomendação ao Ítalo · usar os complementos para pesquisa e manter a coleta atual.** A auditoria recuperou 3.037 observações que passavam pelos demais pisos nos intervalos do [piloto anterior](PROVENTOS.md), mais 223 de fundos em semanas anteriores. A simulação abre 13 semanas adicionais nos fundos e três nas ações. A cobertura ainda influencia o corte. Não há nova data certificada para publicar histórico conhecido à época ou atribuir desempenho à estratégia.

Para investigar um papel, procure seu código histórico nas listas de [ações por intervalo](resultados/lacunas_ativos_acoes.csv) e [fundos por intervalo](resultados/lacunas_ativos_fiis.csv). Cada linha identifica o ISIN, a primeira razão da lacuna, a fonte do complemento, o diagnóstico e as segundas inicial e final inclusivas. Em fundos com `doze_zeros_cvm`, confira a [segunda verificação com documento por data](resultados/lacunas_zeros_fiis.csv). Filtre `demais_pisos=True` para reproduzir o recorte prioritário. Os inventários de [397 códigos de ações](resultados/lacunas_cobertura_acoes.csv) e [519 de fundos](resultados/lacunas_cobertura_fiis.csv) incluem quem já falhava em outros filtros.

## Ganho de cobertura

Uma observação corresponde a um instrumento em uma segunda-feira. Um aviso pode explicar muitas semanas. Classes ON e PN contam separadamente na cobertura. A seleção continua usando a regra de uma ação por empresa. Os totais abaixo comparam exatamente as mesmas datas e painéis, até 21/12/2026.

| Medida | [Ações desde 18/05/2020](resultados/lacunas_semanas_acoes.csv) | [Fundos desde 19/02/2018](resultados/lacunas_semanas_fiis.csv) |
|---|---:|---:|
| Semanas de comparação | 345 | 462 |
| Inicialmente sem DY em todo o painel | 33.512 de 87.057 | 48.461 de 99.857 |
| DY calculável antes → depois, painel inteiro | 53.545 → 54.483 | 51.396 → 53.941 |
| Lacunas de quem passa nos demais pisos | 7.964 em 140 códigos | 25.609 em 384 códigos |
| Recuperações nesse grupo | 810 em 12 códigos | 2.227 em 25 códigos |
| Cobertura após os demais pisos | 21.843 → 22.653 de 29.807 | 40.979 → 43.206 de 66.588 |
| Percentual coberto | 73,28% → **76,00%** | 61,54% → **64,89%** |
| Sem DY calculado após a revisão | 7.154 (24,00%) | 23.382 (35,11%) |
| Posições no Top 20 ocupadas pelos recuperados | 383 | 468 |
| Semanas completas | 284 → 293 | 462 → 462 |
| Início de 20 posições contínuas, incluindo semanas anteriores | 13/09/2021 → **23/08/2021** | 05/02/2018 → **06/11/2017** |
| Comprimento da série principal | 279 semanas | 477 semanas |
| Maior série com verificações adicionais | **04/10/2021 a 07/12/2026**, 271 semanas | **05/11/2018 a 21/12/2026**, 425 semanas |

A semana é a data de referência do Radar, inclusive em feriados. O preço vem da sessão anterior no calendário local de [COTAHIST](B3.md). O universo já depende de cadastro e demonstrações recuperáveis. Os percentuais não representam toda a bolsa. Mantive os [filtros](../../src/filters.py), [pesos](../../src/scorer.py), percentis antes da seleção e [tratamento de indicadores ausentes](INDICADORES.md). As razões de DY são as hipóteses econômicas do piloto. Sua equivalência à fórmula dos fornecedores continua em aberto.

## Ações · separar o direito, o pagamento e a falta de valor

O [diagnóstico](resultados/lacunas_resumo_acoes.csv) atribui uma categoria por janela. Depois de tentar a recuperação, um sinal positivo tem precedência sobre os indícios negativos. A falta de lançamento não gera zero.

| Resultado após os demais pisos | Semanas por instrumento | Interpretação |
|---|---:|---|
| Recuperado | 810 | Valores conciliados com a classe e as marcas de direito |
| Direito ex sem DY | 1.299 | Mudou o número de distribuição (DISMES) e houve marca ex de dividendo ou JCP em pregões consecutivos. Faltam valores, identidade ou ajustes seguros |
| Crédito no FRE sem DY | 273 | Pagamento positivo da mesma espécie. A data-com pode ser anterior à janela |
| Sem distribuição segundo o emissor | 176 | BRFS3, apenas janelas inteiramente cobertas |
| Caixa reportado como zero na DFC | 264 | Evidência anual complementar, sujeita a escala e diferença de data |
| Distribuição estável na série completa | 3.030 | Nenhuma mudança observada até o fechamento. A próxima sessão ainda pode revelar um direito |
| Inconclusivo | 2.112 | Histórico insuficiente para afirmar presença ou ausência |

**BRFS3.** A BRF declara no [20-F de 2023](https://www.sec.gov/Archives/edgar/data/1122491/000129281424001448/brfform20f_2023.htm) que não distribuiu dividendos nem pagou JCP nos sete exercícios de 2017 a 2023. São 177 janelas no painel completo, das quais 176 passam pelos outros pisos. Não extrapolei o período. A declaração posterior explica a ausência retrospectivamente.

**Evidência contábil mais limitada.** A [DFP da CVM](https://dados.cvm.gov.br/dataset/cia_aberta-doc-dfp) de 2019 a 2025 mostrou zero na linha conjunta de dividendos e JCP pagos em todos os exercícios tocados em 98 janelas de DASA3, 62 de PGMN3, 56 de HAPV3, 45 de LWSA3, duas de RDOR3 e uma de PRNR3. O [leitor](caixa_cvm.py) verifica DFC individual direta ou indireta, código 6.03.*, linha que menciona ambas as naturezas e ausência de desembolso nas demais linhas de pagamento reconhecidas. [Contas e versões verificadas](resultados/lacunas_dfc.csv). A escala monetária pode esconder quantias pequenas. Exercício, período listado, crédito e data-com podem divergir. Não usei esses zeros no score.

A conferência do [FRE de 2019 a 2023](https://dados.cvm.gov.br/dataset/cia_aberta-doc-fre) considera apenas pagamento positivo, ON ou PN sem subclasse diferenciada, com CNPJ e data. Nem o valor agregado da companhia nem a DFC fornecem o valor bruto por ação. Reprocessamentos contábeis posteriores só entram no diagnóstico. Ver primeiro PORT3, BRIT3 e CURY3 entre os direitos sem DY, MGLU3 e VAMO3 entre créditos, PRIO3 entre os inconclusivos, OPCT3 e LOGN3 entre os estáveis.

### O que foi possível recuperar

- **Documentos, 473 janelas.** JBSS3 (253), ENAT3 (56), GNDI3 (45), SMLS3 (26), LINX3 (25), LAME3 e LAME4 (23 cada), TIMP3 (22). A [lista de 23 documentos examinados](resultados/lacunas_avisos.csv) traz protocolos, entregas, versões, links e hashes do [IPE da CVM](https://dados.cvm.gov.br/dataset/cia_aberta-doc-ipe). Só parte deles fornece parcelas aceitas. As [transcrições](complementos.py) incluem referências adicionais e preservam a unidade original. A [ata da JBS](https://www.imprensaoficial.com.br/Certificacao/GatewayCertificaPDF.aspx?notarizacaoID=099a25ad-368e-4874-af58-3acae8684c6c) fundamenta a data-com de 28/04/2020. Mantive fora o valor de ENAT3 de 2023 sem aprovação confirmada e a divergência de GNDI3 de julho de 2021.
- **Troca de código, 204.** ODPV3 (165) e BKBR3 (39), com séries sob SAUD3 e ZAMP3. Conferi o [histórico de trocas](https://github.com/MarceloPCF/COIR/blob/1dbc267affb1e693a290d351fd3441872bbc60d3/data/trocas_ticker.csv), o emissor e a classe. Em PETZ3, outras 84 janelas usam o ISIN antigo do evento de incorporação e o cadastro do painel. O código CVM do arquivo diverge. Excluí PETZ3 do complemento conservador.
- **Parcelas distintas, 49.** Em [CRFB3](https://playinvest.com.br/dividendos/CRFB3), dois JCP de mesmo valor por data-com tiveram créditos separados em setembro e novembro de 2019 e novamente em 2020. Cada par só é admitido se quantidade, natureza e valor conferirem.

O cálculo usa DIV e JCP brutos por ação com data-com entre D menos um ano, inclusive, e D, exclusive, divididos pelo fechamento anterior. Aplica o ajuste de unidades do [piloto](PROVENTOS.md). No complemento, a lista de pares de data-com e natureza deve coincidir nos dois sentidos com as marcas ex até o último fechamento. Bloqueei entregas ENET no corte ou posteriores, ausência de aprovação e marcas de capital sem conciliação. Duas parcelas de mesma natureza podem gerar uma só marca. O cruzamento reduz erros sem provar exaustividade.

**Teste de 18/05/2020.** Dos 41 papéis restantes após os outros pisos, os DY calculáveis passaram de 26 para 33. Os sete com indício foram recuperados. TIMP3 (3,3708%), JBSS3 (2,3172%) e ODPV3 (2,3289%) superaram 2%. CRFB3 (1,6240%), LAME3 (0,8308%), LAME4 (0,6892%) e GNDI3 (0,3185%) ficaram abaixo. Restaram BEEF3, SQIA3, APER3, ANIM3, CPFE3, LIGT3, BRFS3 e LWSA3 sem razão calculada. A carteira passou de 13 para 16 empresas. O primeiro Top 20 isolado avançou de 11/01/2021 para 26/10/2020. Em 16/08/2021 passaram 19 e na semana seguinte exatamente 20. Os 124 cortes de ações anteriores a 18/05/2020 permanecem no [controle anterior](resultados/proventos_anteriores_acoes.csv), sem nova imputação.

## Fundos · como conferir os zeros

A [auditoria mensal](lacunas_cvm_fii.py) abre 12 competências para cada lacuna. O [informe da CVM](https://dados.cvm.gov.br/dataset/fii-doc-inf_mensal) só é visível após a entrega. No dia da retificação ainda vale a versão anterior recuperável. A nova versão encerra a antiga mesmo se omitir o ISIN. Exijo a combinação não ambígua de CNPJ, ISIN e regime. Uma entrega futura só aparece em colunas de auditoria. O DY patrimonial informado não substitui rendimento unitário dividido pela cotação de mercado.

| [Diagnóstico após os demais pisos](resultados/lacunas_resumo_fiis.csv) | Janelas | O que falta |
|---|---:|---|
| Recuperado | 2.227 | Doze meses e preços da cota histórica disponíveis |
| CVM positiva em mês sem REND vinculado | 13.503 | Origem, valor por cota e data-com. Priorizar RBRF11 (393), BPFF11 (392) e HTMX11 (392) |
| REND em parte dos meses, sem outro positivo na lacuna | 5.256 | Distinguir início de operação, periodicidade irregular, falta de informe e omissão de evento |
| REND nos 12 meses, DY bloqueado | 2.660 | 2.571 sem cotação exata na data-com e 89 com parcela incerta. Priorizar LASC11, HPDP11 e TRXB11 |
| Doze zeros explícitos na CVM | 546 | Conferência individual abaixo |
| Inconclusivo | 1.417 | Identidade ambígua, informe ausente ou inválido, início recente |

O diagnóstico é exclusivo e segue a ordem do [código](lacunas.py). REND significa que existe um lançamento do tipo, sujeito à revisão. Antes dos complementos, havia [294 combinações distintas de CNPJ, ISIN e competência](resultados/lacunas_cvm_fii_meses_pisos.csv) com REND e DY igual a zero em alguma versão observada. Consulte a [distribuição antes dos filtros](resultados/lacunas_cvm_fii_meses_todos.csv) e a [evolução semanal](resultados/lacunas_cvm_fii_semanas.csv).

### Evidência documental para as 1.934 janelas com doze zeros

O [segundo teste](zeros_fiis.py) combinou documentos individuais, [demonstrações financeiras da CVM](https://dados.cvm.gov.br/dataset/fii-doc-dfin) e mudança de distribuição com marca ex de rendimento (ER). Considerou a declaração negativa apenas se o período documentado cobria a janela por inteiro. A comprovação é posterior e não alimenta o cálculo histórico.

| [Resultado por data e documento](resultados/lacunas_zeros_fiis.csv) | Painel inteiro | Passam nos demais pisos |
|---|---:|---:|
| Sem distribuição documentada | 79 | 10 |
| Aviso positivo em OUFF11 | 53 | 53 |
| Outra mudança com ER | 396 | 271 |
| Série estável e completa | 377 | 84 |
| Inconclusivo | 1.029 | 128 |

- [CARE11, exercícios de 2023 e 2024, p. 24](https://fnet.bmfbovespa.com.br/fnet/publico/downloadDocumento?id=869521#page=24) explica 25 janelas sem distribuição, quatro após os demais filtros. [FIVN11 em 2021 e 2022, p. 22](https://fnet.bmfbovespa.com.br/fnet/publico/downloadDocumento?id=435219#page=22) e [em 2024 e 2025, p. 21](https://fnet.bmfbovespa.com.br/fnet/publico/downloadDocumento?id=1148467#page=21) explica 52, quatro após os filtros. [HOFC11 em 2025, p. 22](https://fnet.bmfbovespa.com.br/fnet/publico/downloadDocumento?id=1143510#page=22) explica duas, ambas após os filtros. Não estendi a conclusão aos demais períodos desses fundos.
- **OUFF11 teve rendimentos.** Os avisos de [12/03/2021](https://fnet.bmfbovespa.com.br/fnet/publico/exibirDocumento?id=154452) e [17/04/2023](https://fnet.bmfbovespa.com.br/fnet/publico/exibirDocumento?id=446047) informam R$ 0,6000001543 e R$ 0,7000001433 por cota. A [DFC de 2023, p. 9](https://fnet.bmfbovespa.com.br/fnet/publico/downloadDocumento?id=609383#page=9) também indica distribuição. Os dois avisos refutam o zero em 53 janelas sobrepostas, sem prover a série mensal inteira.
- Uma marca ER pode acompanhar devolução de capital. Entre os 271 casos, 103 são OULG11 e 67 OURE11. A [retenção aprovada em GSFI11](https://fnet.bmfbovespa.com.br/fnet/publico/downloadDocumento?id=870142) e a [demonstração seguinte](https://fnet.bmfbovespa.com.br/fnet/publico/downloadDocumento?id=1172351) não bastaram para concluir pagamento zero. Mantive sinais e provas em categorias distintas.

### Como os fundos avançaram até 2017

Para cada mês civil fechado, acumulei REND por cota dividido pelo preço do respectivo dia com direito. A média aritmética das 12 razões precisa superar 0,3% ao mês. Excluí amortização, preço de outro ISIN e meses imputados. Essa hipótese perde pagadores irregulares e continua sujeita à [divergência de composição e arredondamento](PROVENTOS.md).

- **1.750 recuperações por CNPJ histórico** com um único arquivo candidato, prefixo do ISIN histórico compatível e coincidência das datas-com com as transições ER nos dois sentidos. Exemplos incluem AGCX11 → RBVA11, SDIL11 → TRBL11 e MALL11 → PMLL11. O preço segue o ISIN e a negociação originais. O uso do cadastro revisado continua retrospectivo.
- **337 por ISIN**, inclusive 316 de XPML11 com divergência no CNPJ de origem, conferido no [Fundos.NET](https://fnet.bmfbovespa.com.br/fnet/publico/exibirDocumento?cvm=true&id=1139176). A classificação do arquivo pode mudar, como PLAG11 sob Fiagro. São necessárias as vigências históricas do regime. **140** resultam do sufixo 11B de FAMB11B, com mesmo CNPJ e cotação do ISIN antigo. O arquivo de eventos não informa o ISIN nesse caso.
- **Extensão anterior a 19/02/2018.** Revi as 67 segundas desde 07/11/2016, incluindo o primeiro corte sem painel. Foram 227 novos DY em 4.631 observações, dos quais 223 passam pelos outros pisos. Destes, 188 usam avisos e 35 usam o CNPJ histórico. Os [47 registros pontuais](complementos.py) incluem o [Fundos.NET](https://fnet.bmfbovespa.com.br/fnet/publico/exibirDocumento?cvm=true&id=6978), o [histórico do gestor de HGBS11](https://www.hedgeinvest.com.br/arquivos/HGBS/Informe_Rendimentos/Rendimentos_HGBS.pdf#page=2), [avisos de negociação ex publicados pelo InfoMoney](https://www.infomoney.com.br/mercados/atencao-acoes-de-itau-itausa-e-locamerica-sofrem-alteracao-nos-precos-apos-dividendos-confira/) e consultas pontuais como [MXRF11](https://brfiis.com.br/fundos/MXRF11/proventos?pagina=10). A unidade histórica importa. HGBS11 usava R$ 13,80, e os valores históricos de MXRF11 exigem conferir o fator dez. Bloqueei datas incompatíveis com as publicações de [RBVA11](https://fnet.bmfbovespa.com.br/fnet/publico/exibirDocumento?cvm=true&id=50476) e [HSLG11](https://fnet.bmfbovespa.com.br/fnet/publico/exibirDocumento?cvm=true&id=1002472).

Em **30/10/2017** nenhum dos 49 que atendiam aos outros pisos tinha a janela completa. Em **06/11/2017** havia 82 instrumentos e 51 nos demais pisos. Os 20 elegíveis vieram dos complementos. HGLG11 tem uma transição extra em setembro de 2017. Excluí-lo reduz o total a 19. Em 19/02/2018 o número de elegíveis passou de 22 para 25 e, na crise de 23/03/2020, de 48 para 53.

## Estabilidade da seleção e implicações para o MBA

O teste de sensibilidade parte da versão restrita do piloto e retira arquivos defasados ou com alertas de direitos e capital. Entre os novos dados, também desconsidera PETZ3 e datas sem confirmação completa das marcas quando falta o ISIN no arquivo de fundos. Sobram 20.779 DY de ações e 34.891 de fundos após os demais pisos nos intervalos de comparação. Saem 84 complementos de ações e 210 de fundos, além de 15 anteriores. A data de atualização do arquivo não comprova a data de publicidade de cada parcela.

Em ações, o teste deixa 16 elegíveis em 14/12 e cinco em 21/12/2026. No último corte, dos 81 valores após os outros pisos, 72 vêm de arquivos defasados e mais um tem alerta. Em fundos o primeiro corte completo mais conservador é 13/11/2017, mas há interrupções até 29/10/2018.

Nas [271 semanas de 04/10/2021 a 07/12/2026](resultados/lacunas_selecao.csv), comparei o novo cenário principal com outras duas seleções. A coluna de nota conta apenas ativos comuns com a mesma nota. Em nenhuma dessas semanas todos os ativos que passavam nos outros pisos tinham DY em qualquer das classes.

| Alternativa comparada ao complemento principal | Nomes comuns em média | Mesma posição em média | Mesma nota em média | Semanas com os 20 nomes iguais |
|---|---:|---:|---:|---:|
| Ações, piloto anterior | 19,18 | 12,65 | 12,74 | 97 |
| Ações, sensibilidade | 18,28 | 7,59 | 4,13 | 38 |
| Fundos, piloto anterior | 19,54 | 14,98 | 10,17 | 160 |
| Fundos, sensibilidade | 15,60 | 4,92 | 3,41 | 2 |

**Contra os snapshots observados.** Nas [25 datas de ações](resultados/lacunas_paridade_acoes.csv) os mesmos 4.298 pares tinham DY e a média de nomes preservados permaneceu em 19,56 trocando só o DY entre pares válidos, 17,84 incluindo lacunas e 12,32 trocando todos os fatores com os mesmos códigos. Nas [64 datas de fundos](resultados/lacunas_paridade_fiis.csv), os pares subiram de 11.504 para 11.540. Apenas 70 coincidiram após arredondamento a quatro casas na fração. As três médias passaram de 18,69 para 18,78, de 17,39 para 17,42 e de 7,67 para 7,66. As comparações repetem janelas sobrepostas. Persistem as estimativas de capitalização e rentabilidade e as taxas de fundos com pontuação neutra.

No teste de 21/12/2026 com 253 códigos de fundos em comum, os pares subiram de 187 para 192. Ao trocar somente o DY, contando as lacunas, mudaram nove classificações de filtro, 19 nomes ficaram no Top 20, cinco na mesma posição e o corte passou de 63,4 para 62,6. O [cartão mensal](resultados/lacunas_kpis.csv) usa outra coluna. Sua média no universo ficou em 4,39% e a média dos escolhidos passou de 1,29% para 1,30% pela mudança de composição.

**Uso recomendado.** A janela comum de 271 semanas permite estudar sensibilidade de posições e efeitos da cobertura. Continuam necessários preços de saída, eventos de encerramento, revisões datadas, custos e amostra futura separada para medir retorno. Não afirmar desempenho histórico realizável com esta série. As pendências de autorização para automação e divulgação de preços e dados de terceiros continuam na [matriz](MATRIZ.md) e no [piloto](PROVENTOS.md). Respeitei restrições de extração como os [termos do desconFIIa](https://www.desconfiia.com.br/termoscondicoes). Não há licença comprovada para redistribuir a combinação. A leitura de documentos individuais não fornece uma API de produção ou garantia de atualização.

## Reproduzir, revisar e reverter

Na raiz da proposta, preparar a [base offline](OPERACAO.md) e os [painéis do piloto](PROVENTOS.md). Manter os mesmos arquivos locais, a [revisão G20](https://github.com/iorb07-ica/g20-dados/tree/3cc81410b036e1f8ae5420eecf5521eedbd767a4) e o [manifesto](resultados/proventos_manifesto.json). O código verifica o conteúdo do ZIP por instrumento e os hashes dos arquivos mensais. As versões antigas retidas, quando disponíveis, devem ser as mesmas da coleta anterior. Sem esse acervo o diagnóstico temporal pode mudar. As transcrições e o índice de avisos são insumos de revisão manual. Os comandos não repetem a leitura humana dos PDFs.

```powershell
python -m research.radar.lacunas_cvm_fii
python -m research.radar.lacunas
python -m research.radar.zeros_fiis
python -m research.radar.sensibilidade_lacunas
python -m research.radar.dry_run_dy --complementado
python -m pytest tests/ -q
node --test tests/*.test.cjs
```

- O [complemento](lacunas.py) só escreve onde o piloto tem nulo e rejeita duplicidade de diagnóstico ou perda de semanas. As tabelas agregadas ficam nesta pasta. Os painéis, rankings e diagnósticos detalhados ficam em `.radar-cache/lacunas` local, cerca de 18,5 MiB em Parquet, fora do Git. Os relatórios de data e de código não expõem o histórico integral de preços nem os arquivos originais.
- A repetição de diagnóstico, recálculo, revisão dos zeros e execução pelo ponto de entrada levou cerca de 151 segundos no cache local. Os hashes dos 19 CSVs conferidos não mudaram. A [comparação entre seleções](sensibilidade_lacunas.py) é uma etapa separada. O controle e a substituição do DY pelo [main](dry_run_dy.py) conferiram 40 posições e scores, 17 KPIs, Excel, lake e JSON em pastas temporárias. A coleta externa, o envio, o treinamento e o backtest online ficam desativados. Foram aprovados 265 testes Python com 11 avisos de depreciação e 77 testes de JavaScript.
- Para o próximo lote, arquivar protocolo, versão, hash, publicação, CNPJ, ISIN, classe, natureza, data-com, pagamento, unidade e ajuste. Tratar retificações e cancelamentos sem apagar o anterior. Recalcular todos os percentis das semanas cujas janelas contenham o evento. Nesta proposta os comandos reprocessam a base inteira de modo idempotente. Não instalei atualização incremental em produção.
- **Critério para avançar.** Aplicar as [condições definidas antes desta rodada](PROVENTOS.md#reprodução-e-decisão-de-implantação). Exigir conciliação de todos os que passam pelos demais pisos, auditoria da base de percentis e dos encerramentos, ausência de antecipação, direitos de uso e 12 semanas futuras em paralelo. Avaliar prioritariamente conversões de ISIN, cotações exatas e avisos das lacunas positivas da CVM. Exigir decisão do Ítalo antes de promover qualquer versão.
- **Reversão.** Basta manter a proposta fora da produção. Nenhuma mudança na main, no histórico oficial, na coleta semanal ou no Pages é necessária. Se houver implantação futura, preservar o fluxo e os [brutos protegidos](../../RAW_ARCHIVE.md), identificar separadamente série observada, reconstrução com informação pública à época e simulação retrospectiva. Restaurar o leitor da série observada e regenerar seus derivados caso a validação falhe.
