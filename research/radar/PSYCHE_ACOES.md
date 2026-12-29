# Psyche 15 • painel histórico de ações

## Escopo e reprodução

**Simulação retrospectiva.** A tabela local preserva candidatos, insumos, fatores brutos, versões e motivos de exclusão. A seleção, os pisos, a deduplicação por emissor, os quartis e os pesos de 25% pertencem à etapa seguinte. O painel não substitui snapshots observados e não atesta acesso contemporâneo a todos os proventos.

Da raiz, com o ambiente Python do projeto e os caches locais de [ações](ACOES.md), [proventos](PROVENTOS.md) e [lacunas](LACUNAS.md) já preparados, execute

```sh
python -m research.radar.psyche_acoes
python -m pytest -q -p no:cacheprovider tests/test_psyche_acoes.py
python -m research.radar.psyche_acoes --verify-enet
```

O primeiro comando lê `.radar-cache/lacunas/acoes.parquet`, ZIPs CVM e o ZIP de proventos congelado, sem nova coleta. Sobrescreve apenas o derivado local `.radar-cache/psyche15/acoes.parquet`. O segundo executou cinco testes, inclusive a integração, que depende do cache. O terceiro é opcional e independente da geração. Conferiu em memória quatro documentos públicos ENET, inclusive SHA-256 do XML, quantidades, escalas e rubricas de Energisa. Não houve coleta de produção nem gravação de brutos no site.

Corte de 03/01/2022 a 21/12/2026, com 260 segundas, inclusive feriados. São 68.685 pares distintos de data e ticker, 487 códigos e 348 CNPJs. Os preços observados antecedem cada corte D em 1 a 4 dias. Nenhum preço ou protocolo financeiro, DFP, FCA ou FRE utilizado tem data igual ou posterior a D. Recebimento é uma data, sem garantia de hora exata de disponibilidade. Não se presume recuperabilidade integral do universo histórico a partir de um cadastro atual.

## Dados e fórmulas

* `id` é o CNPJ histórico com 14 dígitos. `nome` e `setor` vieram do [FCA](https://dados.cvm.gov.br/dataset/cia_aberta-doc-fca) por CNPJ, protocolo, referência e versão, com cobertura de 100% no painel. O ticker e o ISIN identificam o papel. Prefere-se a divulgação consolidada compatível com a anual. Preservam-se `referencia`, `entrega`, `versao`, `protocolo` e chaves das fontes auxiliares.
* `preco` é o último fechamento nominal observado antes de D, em reais por unidade. `liquidez` é o volume financeiro diário médio de dois meses (volume_2m, apesar do rótulo legado de três meses) em reais herdado do painel de negociação. `tamanho` é preço × ações integralizadas declaradas × escala × fator de eventos. Aplicar o preço da classe às ações totais aproxima a capitalização quando ON e PN têm preços diferentes. Não se aplica esse cálculo a units sem composição.
* EBIT operacional de 12 meses usa 3.03 + 3.04.01 + 3.04.02 com sinais publicados. Exclui outras rubricas que compõem 3.05. Para [ITR](https://dados.cvm.gov.br/dataset/cia_aberta-doc-itr), soma-se à [DFP](https://dados.cvm.gov.br/dataset/cia_aberta-doc-dfp) anterior o acumulado do ano e subtrai-se o comparativo homólogo da própria ITR. Escopos incompatíveis e versões sem conteúdo ficam bloqueados. Os saldos são da referência, em reais após conversão monetária.
* Dívida líquida (DL) = 2.01.04 + 2.02.01 − caixa 1.01.01 − aplicações 1.01.02. PL = 2.03 menos participação de não controladores 2.03.09 no consolidado. EV = tamanho + DL. Capital investido = ativo 1 − fornecedores 2.01.02 − caixa − aplicações.
* Os fatores em fração são `valor` = EBIT / EV, `qualidade` = EBIT / capital investido, `solidez` = DL / PL e `dy` = montante regular bruto por ação / preço. A qualidade aproxima o ROIC antes dos impostos com o saldo final. Não se estima alíquota, NOPAT ou capital médio. Menor DL / PL é preferível. EV, PL e capital investido devem ser positivos. Antes dos pisos há 843 casos de EBIT negativo e 7.927 de DL negativa entre registros sem bloqueio.
* `motivo` vazio significa que os quatro fatores estão disponíveis sob estas convenções. Os setores financeiros definidos em `FINANCE` não possuem equivalência operacional suficiente. O motivo é o primeiro bloqueio, mesmo quando vários coexistem.

### Quantidade de ações e escala

O CSV de composição de capital omite `EscalaQtdAcoes`. A escala monetária não determina a de quantidade. Em quatro protocolos a leitura do XML original prevalece, com código 1 para unidades e 2 para milhares. Nos demais casos a escala é **inferida**, com os seguintes controles aplicados ao painel inteiro.

1. A DRE do mesmo documento fornece ordem de grandeza pela divisão do lucro atribuível aos controladores (3.11.01 consolidado ou 3.11 individual, convertido a reais) pelo LPA básico ON (3.99.01.*). Compara-se a quantidade implícita à declarada. Aceitam-se razões de 0,8 a 1,25 para unidades ou 800 a 1.250 para milhares. A tolerância contempla diferenças entre ações médias, em tesouraria e no encerramento.
2. Usa-se também o último capital integralizado inequívoco do [FRE](https://dados.cvm.gov.br/dataset/cia_aberta-doc-fre) entregue antes de D, até 730 dias, com os mesmos intervalos e conversão de base quando aplicável. As duas evidências servem somente para escolher o multiplicador. Nenhuma substitui a quantidade declarada.
3. Uma evidência isolada tem menor força. Conflito ou ausência de confirmação bloqueiam o cálculo. Mudanças de pelo menos 50 vezes para cima ou para baixo frente à última quantidade aceita do emissor exigem XML ou confirmação dupla. Não se propaga multiplicador a partir do futuro.

Há 39.831 observações em unidades, 19.500 em milhares e 9.354 sem escala resolvida (9.162 indeterminadas, 126 conflitos e 66 transições). Por evidência, 34.943 têm concordância DRE/FRE, 17.129 FRE isolado, 7.180 DRE isolada e 79 XML direto. Entre as 31.098 sem bloqueio, são respectivamente 21.118, 6.591, 3.329 e 60. A cobertura documental direta é parcial.

**VALE3 em 25/04/2022.** Na [DFP 112054](https://www.rad.cvm.gov.br/ENETCONSULTA/frmDownloadDocumento.aspx?CodigoInstituicao=1&NumeroSequencialDocumento=112054) de 31/12/2021 entregue em 24/02/2022, 5.132.458 representa milhares. Multiplicar 5.132.458.000 por R$ 80,45 resulta em R$ 412.906.246.100. O valor sem a escala era mil vezes menor. A [ITR 114080](https://www.rad.cvm.gov.br/ENETCONSULTA/frmDownloadDocumento.aspx?CodigoInstituicao=1&NumeroSequencialDocumento=114080), versão 2 de 31/03/2022 recebida em 29/04/2022, também informa milhares, com 4.999.040 declarados.

### Verificação de reapresentação, Energisa 3T24

| Corte | Protocolo disponível | Entrega | EBIT 12m em R$ |
|---|---|---|---:|
| 04/11/2024 | 140526, 2T v2 | 07/08 | 7.025.665.000 |
| 11/11/2024 e teste de fronteira 14/11 | [142693, 3T v1](https://www.rad.cvm.gov.br/ENETCONSULTA/frmDownloadDocumento.aspx?CodigoInstituicao=1&NumeroSequencialDocumento=142693) | 07/11 | 6.856.918.000 |
| 18/11/2024 | [143317, 3T v2](https://www.rad.cvm.gov.br/ENETCONSULTA/frmDownloadDocumento.aspx?CodigoInstituicao=1&NumeroSequencialDocumento=143317) | 14/11 | 6.856.918.000 |

A versão 1 faltava no conteúdo do ZIP anual. Sua recuperação usa o documento original e chaves explícitas, incluindo [DFP 134790](https://www.rad.cvm.gov.br/ENETCONSULTA/frmDownloadDocumento.aspx?CodigoInstituicao=1&NumeroSequencialDocumento=134790) v3 recebida em 15/03/2024. A revisão altera textos e comentário de desempenho. SHA-256 diferentes, porém os três componentes do EBIT consolidado coincidem em ambas as ITRs. Em milhares de reais, 9M24 traz 6.440.659, 0 e −1.281.336, 9M23 traz 5.609.039, 0 e −1.072.013 e a anual traz 7.780.989, 0 e −1.546.368. PL de R$ 16.229.287.000 em ambas as entregas. A versão 2 não entra na própria data de recebimento. A comparação comprova o conteúdo dos arquivos recuperados, sem atestar assinatura digital (campo `IndicadorArquivoValido=false` em ambos). Outras versões faltantes continuam sem conteúdo.

## Proventos e mudanças de unidade

A [base G20 congelada](https://github.com/iorb07-ica/g20-dados/tree/3cc81410b036e1f8ae5420eecf5521eedbd767a4) e os complementos documentados em [lacunas](LACUNAS.md) são retrospectivos. A janela por data-com é [D menos um ano civil, D). Somam-se DIV + JCP brutos aprovados antes do corte, com direito até o fechamento usado. O pagamento pode ser posterior. Correções financeiras e devoluções de capital não entram. Parcela duplicada, unidade ambígua, identidade conflitante e marca ex sem conciliação impedem inferir o total. Cada parcela é dividida pelos multiplicadores de eventos da mesma unidade com data-com entre a data-com da parcela, inclusive, e o fechamento, exclusive. Para a quantidade de ações, multiplica-se pelos eventos desde a referência contábil até antes do fechamento.

A coluna `ocorrencia_isolada` identifica uma só data-com regular. O DY principal mantém pagamentos anuais. `dy_estrito` exige duas datas-com distintas apenas para medir sensibilidade. Sem registro não equivale a zero. A exceção identificada é BRFS3, 92 linhas com janela integral até 01/01/2024 e ausência de distribuição confirmada posteriormente pelo [20-F de 2023](https://www.sec.gov/Archives/edgar/data/1122491/000129281424001448/brfform20f_2023.htm). O valor zero tem `origem_dy=sec_20f_2023/zero_confirmado_ex_post`, sem DY estrito nem sinal positivo. Não conta como prova contemporânea.

A base não tem identificação exaustiva de especiais. Quando o [IPE](https://dados.cvm.gov.br/dataset/cia_aberta-doc-ipe) disponível antes do corte contém indicação explícita no assunto, com referência coincidente com aprovação ou data-com, segrega-se o caso incerto. A regra não detecta necessariamente avisos com outro texto ou data. Ajustes individuais seguem evidências específicas.

* **KEPL3, BRKEPLACNOR1.** O [aviso 977327](https://www.rad.cvm.gov.br/ENET/frmDownloadDocumento.aspx?Tela=ext&descTipo=IPE&CodigoInstituicao=1&numProtocolo=977327&numSequencia=502061&numVersao=1), o [comunicado reproduzido](https://br.advfn.com/noticias/PAPERBR/2022/artigo/88028985) e a mudança de distribuição 054 para 055 confirmam desdobramento 1 para 3 após 05/05/2022, negociação ex em 06/05. Ajustam-se também as 29.953.355 ações do FRE de 25/04 para comparar bases, inclusive o desdobramento posterior 1 para 2 em abril de 2023. De 02/05 para 09/05/2022 a capitalização passa de R$ 1.715.108.780 para R$ 1.710.915.360 e o DY de 5,6499% para 5,6638%. Em 01/08 já havia 89.860 milhares declarados, sem reaplicar o fator 3.
* **HBRE3.** As duas parcelas com data-com de 30/12/2025, R$ 0,8740714739 e R$ 0,291357158, envolvem reservas e datas sentinela. O [comunicado](https://investidor10.com.br/acoes/link_comunicado/hbre3/27968/) não sustenta classificá-las automaticamente como recorrentes. O aparente DY de 95,53% em 23/11/2026 ficou indisponível por natureza incerta.
* **PETR3 e PETR4.** Excluem-se R$ 1,609911 de 16/08/2021 e a parcela de R$ 0,812622 dos R$ 3,250487 agregados em 01/12/2021 conforme [6-K de agosto](https://www.sec.gov/Archives/edgar/data/1119639/000129281421003285/pbra20210804_6k.htm) e [6-K de outubro](https://www.sec.gov/Archives/edgar/data/1119639/000129281421004135/pbra20211028_6k.htm). Em 28/11/2022, PETR4 ainda apresenta 80,03% (R$ 19,0953342 / R$ 23,86), ante 83,44% bruto. Não há teto arbitrário para excluir um rendimento elevado. Conferir os documentos de [abril](https://www.sec.gov/Archives/edgar/data/1119639/000129281422001577/pbr20220413_6k.htm), [maio](https://www.sec.gov/Archives/edgar/data/1119639/000129281422002138/pbr20220505_6k.htm) e os [avisos da](https://agencia.petrobras.com.br/pt/w/petrobras-informa-sobre-remuneracao-aos-acionistas-3) [companhia](https://agencia.petrobras.com.br/pt/w/petrobras-informa-sobre-remuneracao-aos-acionistas-2). Excluem-se também duas parcelas de R$ 0,84962838 de [02/05/2024](https://agencia.petrobras.com.br/w/institucional/petrobras-sobre-pagamento-de-dividendos), preservando as regulares de 25/04, R$ 1,55174293 de [11/12/2024](https://agencia.petrobras.com.br/pt/w/negocio/petrobras-aprova-remuneracao-extraordinaria-aos-acionistas) e R$ 1,21035949 de [07/12/2026](https://agencia.petrobras.com.br/w/institucional/petrobras-aprova-pagamento-de-remunera%C3%A7%C3%A3o-extraordin%C3%A1ria-aos-acionistas-no-valor-de-r-15-6-bilh%C3%B5es).

## Cobertura e paridade

Antes dos pisos, 31.098 observações (45,28%), 266 códigos e 203 emissores passaram sem bloqueio técnico, entre 75 e 151 por segunda. Dessas, 20.436 têm também DY estrito e 815 apresentam atualização anterior à esperada. Os campos `atualizacao_anterior` e `cautela` explicitam essa limitação. Não há prova de completude pela data de atualização.

| Primeiro motivo de bloqueio | Linhas |
|---|---:|
| DY indisponível | 14.871 |
| Financeira sem equivalência | 6.751 |
| PL não positivo | 5.567 |
| Escala não conciliada | 3.146 |
| Escopo incompatível | 2.356 |
| Versão sem conteúdo | 1.835 |
| Unit sem cesta | 1.278 |
| Sem protocolo | 1.018 |
| EV não positivo | 648 |
| Ações emitidas ausentes | 88 |
| Evento de capital incerto | 19 |
| Rubrica ausente | 10 |

O DY principal cobre 40.911 linhas (59,56%) e o estrito, 26.852. No principal, há 39.579 casos G20 diretos, 777 por troca, 202 de documentos, 136 de troca de código complementar, 85 por ISIN histórico, 40 com correção KEPL3 e 92 zeros ex post. Entre os indisponíveis há 16.745 sem lançamento, 5.195 sem arquivo, 3.344 com marca ex divergente, 941 de identidade, 873 de parcela incerta, 306 de capital incerto e 370 de natureza incerta.

Em 21/12/2026 o histórico operacional local `data/ml/historico_acoes.parquet` continha 958 observações no corte, 294 códigos em comum e 130 sem bloqueio técnico na reconstrução. Entre essas 130, os acertos por arredondamento foram 130 no preço a centavos, 110 no ROIC a quatro casas decimais, 130 em DL/PL a duas casas, 94 em EV/EBIT a duas casas após inversão do fator, 85 no DY a quatro casas, 10 na liquidez e nenhum na capitalização ao real mais próximo. Esta comparação pontual não assegura equivalência de janelas, metodologia ou precisão. O painel deve permanecer distinguível da série observada, sem redistribuição de arquivos brutos.
