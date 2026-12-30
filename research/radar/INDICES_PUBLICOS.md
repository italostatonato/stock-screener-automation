# IBOV e IFIX no Radar semanal

Parecer técnico de 30/12/2026 sobre a [revisão pública af07cc6](https://github.com/italostatonato/stock-screener-automation/commit/af07cc6b798441ad11c4fcf18dfe2ac1bced4583).

**Decisão.** Manter os dois índices de retorno total até 21/12, com ausência explícita em 28/12. O CDI continua no fluxo semanal pelo SGS 12. O OBM é o primeiro candidato a esclarecer por escrito. A disponibilidade pública dos fechamentos não demonstra, por si só, autorização para automatizar, manter o arquivo e distribuir a série normalizada e o CSV. O ensaio não habilita fonte, segredo, rotina agendada, gravação no site ou seleção de ativos.

## O que havia antes

O [primeiro coletor encontrado no Git, de 23/06](https://github.com/italostatonato/stock-screener-automation/blob/02de73785552f0bb2b4c0a93be0ca9141b9703d7/src/benchmark.py) e a [rotina atual](../../src/benchmark.py) consultam ^BVSP e XFIX11.SA pelo Yahoo. O [backtest legado](../../src/backtest.py) ainda usa esse par. [XFIX11 acompanha o IFIX L, de alta liquidez](https://borainvestir.b3.com.br/cotacoes/etfs/XFIX11/). É uma cota negociada, sujeita a preço de mercado, despesas e diferenças de composição em relação ao IFIX. A [biblioteca yfinance](https://ranaroussi.github.io/yfinance/) também alerta para finalidade pessoal.

Na [revisão 8c8719d](https://github.com/italostatonato/stock-screener-automation/commit/8c8719d) o comparativo passou a usar [fechamentos B3 via arquivo G20](referencias.py), normalizados desde 06/11/2017. Essa rotina lê um ZIP local, com dados até 22/12 e última data selecionada em 21/12. Não existe renovação semanal desse ZIP pelo coletor. A atualização do [PR 11](https://github.com/italostatonato/stock-screener-automation/pull/11) acrescentou somente o CDI de 28/12. Os arquivos originais permaneceram separados.

### Conferência das 77 capturas até 28/12/2026

| Campo legado | Ausente | Último ponto anterior ao dia | Com ponto no dia | Revisto em captura posterior | Mudou na primeira revisão disponível |
|---|---:|---:|---:|---:|---:|
| IBOV | 3 | 43 | 31 | 30 | 30 |
| IFIX, na realidade XFIX11 | 2 | 46 | 29 | 28 | 18 |

A revisão aqui compara o valor do dia de cada coleta ao da primeira captura seguinte que também contém a data. Não identifica o motivo da mudança. A captura de 28/12 já estava [versionada às 15h10 de Brasília](https://github.com/italostatonato/stock-screener-automation/commit/4b9a4544ce6ca6c55e79d8f9e83c78d60bcba8c7), antes do fechamento. O horário do commit é limite superior, não prova de horário de cada cotação.

| Série comparada com o painel | Datas comuns | Intervalos | Erro até 0,001 p.p. | Erro acima de 0,01 p.p. | Erro absoluto máximo |
|---|---:|---:|---:|---:|---:|
| ^BVSP da captura de 28/12 | 91 | 90 | 88 | 2 | 0,258171 p.p. |
| XFIX11 da mesma captura | 91 | 90 | 0 | 87 | 1,217880 p.p. |
| Ipeadata, história do IBOV | 511 | 510 | 447 | 58 | 0,859303 p.p. |
| Ipeadata, IBOV de 16/11 a 21/12/2026 | 6 | 5 | 5 | 0 | 0,000381 p.p. |

Para cada par consecutivo de datas comuns, o desvio é 100 vezes o módulo da diferença entre as razões fim/base. O teste não interpola pontos nem encadeia carteiras. Os 90 intervalos de cada campo legado vão de 24/11/2025 a 21/12/2026 e incluem intervalos de duração variável. As tolerâncias da tabela são diagnósticas, sem ajuste na série.

* Na captura de 28/12, Yahoo e Ipea coincidem em 270 de 271 datas diárias. A exceção é 28/12. Em 22 das 31 capturas com ponto de IBOV na própria data, o desvio em relação ao Ipea posterior ultrapassou um ponto.
* No cruzamento diário comum às três fontes, Yahoo e Ipea coincidem em 269 de 269 datas. Quatro diferem do G20 em mais de um ponto, em 27/11/2025, 25/05, 19/06 e 03/07/2026. As quatro coincidem com feriados dos EUA nos calendários da NYSE de [2025](https://www.nyse.com/publicdocs/ICE_NYSE_2025_Yearly_Trading_Calendar.pdf) e [2026](https://www.nyse.com/trade/hours-calendars). A coincidência não prova causalidade ou independência entre fontes. A divergência de 25/05 afeta os dois intervalos adjacentes do painel. Não usar calendário dos EUA para completar a B3.
* Foram reproduzidos os 511 níveis de cada índice com o [arquivo já preservado](https://github.com/iorb07-ica/g20-dados/tree/3cc81410b036e1f8ae5420eecf5521eedbd767a4). No teste de retirada de uma data de cada vez entre 16/11 e 21/12, seis âncoras anteriores explicaram 12/12 pontos. A nona casa decimal era unívoca em apenas 4/6 do IBOV e 6/6 do IFIX. Com o divisor original os 12 foram exatos. É um teste de cálculo com a mesma origem, não uma validação independente do fornecedor ou prova de disponibilidade na data.

## Fontes e condições que faltam

| Caminho | Constatação e decisão |
|---|---|
| B3 direta | Existem páginas de [IBOV](https://sistemaswebb3-listados.b3.com.br/indexStatisticsPage/daily-evolution/IBOV?language=pt-br) e [IFIX](https://sistemaswebb3-listados.b3.com.br/indexStatisticsPage/daily-evolution/IFIX?language=pt-br). O [Hub](https://b3.com.br/pt_br/dados/hub-de-dados-publicos/) veda coleta automatizada. Os [termos do site](https://www.b3.com.br/pt_br/termos-de-uso-e-protecao-de-dados/termos-de-uso/) e o [catálogo para desenvolvedores](https://developers.b3.com.br/apis) não demonstram uma interface gratuita com o conjunto de direitos necessário. Nenhum robô para páginas ou chamadas internas. |
| [OBM](https://obm.com.br/api/indices) | Histórico diário de ambos. O [status](https://obm.com.br/api/status) prevê atualização em dia útil após 20h. O [plano Free](https://obm.com.br/api/planos) indica 10 chamadas por minuto, 200 por dia, 3.000 por mês e uso próprio. Duas consultas semanais cabem na cota. Os [termos de 23/11, itens 1 a 6](https://obm.com.br/api/termos#uso) admitem painéis com crédito, ressalvam restrições das fontes, vedam distribuição em massa e exigem fonte e data. A [origem declarada](https://obm.com.br/fontes) é consulta pública na B3. Esclarecer a cadeia de autorização, uso no plano gratuito, exportação e retenção. A [documentação](https://api.obm.com.br/docs) prevê 403 no histórico com chave sandbox. Não houve aceite, uso do sandbox ou chamada autenticada ao OBM. |
| [G20 Dados](https://github.com/iorb07-ica/g20-dados/blob/d1c378bee78d8d2222cd68fb6baa80c6abe08eb6/scripts/bcb_indices.py#L307-L352) | O diretório bcb contém índices da B3. O campo de licença na [API do GitHub](https://api.github.com/repos/iorb07-ica/g20-dados) foi nulo e não havia arquivo de licença no ZIP histórico. Nem o acesso ao código nem uma possível licença sobre ele comprovariam cessão de direitos de terceiros. Preservar o histórico e incluir o seu uso passado na consulta à B3. |
| [Dados B3](https://dadosb3.com/termos) | A avaliação técnica privada não autoriza publicação. Grátis e Pro restringem uso a fins próprios e excluem distribuição e produtos. Sem adaptador, pontos ou retornos desse provedor no repositório. |
| [Ipeadata OData](https://www.ipea.gov.br/portal/categorias/2-uncategorised/1825-api) | [GM366_IBVSP366](https://www.ipeadata.gov.br/api/odata4/Metadados('GM366_IBVSP366')) é fechamento diário em pontos da BM&FBovespa. A [resposta](https://www.ipeadata.gov.br/api/odata4/ValoresSerie(SERCODIGO='GM366_IBVSP366')) sem token continha 10.900 linhas até 29/12, 8.369 válidas e 2.530 nulas até o corte de 28/12, mais uma válida posterior excluída. A observação sobre decimais não justifica arredondar toda a história. Não encontramos IFIX entre 4.157 [metadados](https://www.ipeadata.gov.br/api/odata4/Metadados). A licença do portal não resolve a licença da série de terceiro. |
| [BCB SGS](https://www3.bcb.gov.br/sgspub/rest/swagger-ui/index.html) | A [série 7](https://www3.bcb.gov.br/sgspub/consultarvalores/consultarValoresSeries.do?hdOidSeriesSelecionadas=7&method=consultarGraficoPorId) parou em 30/09/2019. A 8 mede volume. A busca nas duas páginas de 703 séries diárias não encontrou sucessor diário ativo de IBOV ou IFIX. As séries 7832 e 7845 são mensais e desativadas. O CDI continua independente. |
| Outros provedores | [brapi](https://brapi.dev/faq/outros-indices) alerta que IFIX.SA pode não ter histórico. [HG Brasil](https://hgbrasil.com/docs/finance/history/) exige chave e plano compatível. [Partnr](https://www.partnr.ai/) oferece teste temporário. [Dados de Mercado](https://api.dadosdemercado.com.br/planos) tem restrições no plano gratuito. A [Fintz](https://docs.fintz.com.br/endpoints/indices/) lista ambos, mas duas consultas iniciais com a [chave pública de demonstração](https://docs.fintz.com.br/autenticacao/) retornaram 404. Esse resultado não demonstra indisponibilidade universal. Nenhum desses caminhos demonstrou gratuidade permanente e permissão suficiente. |
| Outras bases | [Informe diário CVM](https://dados.cvm.gov.br/dataset/fi-doc-inf_diario) contém cotas e PL. Não fornece os fechamentos dos dois índices. Os [termos ANBIMA Data](https://www.anbima.com.br/pt_br/termos-de-uso-do-anbima-data.htm) não estendem a permissão de citação acadêmica à operação do Radar. |

A [FAQ D−1](https://www.b3.com.br/pt_br/market-data-e-indices/servicos-de-dados/market-data/distribuidores/perguntas-frequentes/) refere-se aos distribuidores e redistribuidores das plataformas de Market Data. A [Política de Consumo 1.2.1](https://www.b3.com.br/data/files/4F/25/23/55/5D881A10F75B881AAC094EA8/Politica%20de%20Consumo%20de%20Market%20Data%20B3%20V1.2.1.pdf#page=15), itens 3.3.2, 4.2, 6.3.1 e 13, distingue exibição informacional, dados subjacentes, downloads, armazenamento, desenvolvimento de produto e derivados. A [transição comercial de janeiro e março de 2027](https://www.b3.com.br/pt_br/market-data-e-indices/servicos-de-dados/market-data/distribuidores/politica-comercial-e-contratos/) não demonstrou extensão automática desse direito ao Radar. Mesmo sem pontos absolutos, as razões entre níveis públicos permitem reconstituir retornos. Remover só o botão de CSV deixaria os dados acessíveis no JSON do site estático.

## Como reproduzir

Na raiz do repositório, com Python 3.11 e dependências do projeto, executar em ambiente privado. A saída contém estatísticas, datas, URLs planejadas sem credenciais e hashes, sem níveis da fonte.

```sh
python -m pytest tests/test_indices_obm.py -q
python -m research.radar.auditar_indices --data 2026-11-02
python -m research.radar.auditar_indices --data 2026-12-28
python -m research.radar.auditar_indices --data 2026-12-28 --g20 .radar-cache/proventos/g20.zip --ipea
```

A opção `--ipea` faz uma única leitura OData em memória. A fonte pode revisar o passado. Para reprodução exata, se houver cópia de uso autorizado, substituir por `--ipea-arquivo CAMINHO`. Não foi arquivada uma nova base Ipea. SHA-256 da resposta testada `a0b59414de3cd8f1a589b0e113630a1d93fa3126c0b4bbf0e9e90a9339910ef7`. A opção `--g20` verifica o SHA-256 do ZIP já preservado, `127ee07acbc077a1781b9ad71b3f64f9ede86401e4ed0c33befa9a190e2ed628`. Omitir essa opção se não houver o arquivo. O código não baixa o ZIP.

### Ensaio OBM sem rede

O [adaptador](indices_obm.py) planeja duas consultas de página única, com no máximo 200 linhas por índice. Para 28/12 o plano cobre 28 pregões desde 16/11. Em 02/11 não há solicitação. Em 21/12 os pontos já registrados dispensam nova consulta. Não há requisições de rede, mesmo se houver uma chave no ambiente. Os [testes](../../tests/test_indices_obm.py) usam contadores artificiais identificados no código, isolados das séries reais.

Se houver autorização para captura privada, a opção `--obm PASTA` lê IBOV.json e IFIX.json originais e seus respectivos IBOV.meta.json e IFIX.meta.json em área privada temporária. Cada arquivo de metadados exige os campos `url` (URL efetiva sem segredo), `status` (HTTP numérico), `received` (instante com fuso) e `sha256` (hash do corpo). A resposta de preços documentada não repete o instrumento. Vincular URL, corpo, hora e hash no mesmo ato, sem redirecionar, sem registrar cabeçalho de autenticação e sem aceitar arquivos avulsos como prova independente. Um hash não autentica o provedor.

Verificar origem B3, referência igual à sessão, página completa, ausência de projeções, duplicatas, pregões faltantes e conteúdo repetido entre índices. Confirmar em chamada autorizada a semântica real de reference_date e paginação antes de tratar o contrato documentado como validado. Exigir que as seis últimas datas publicadas admitam uma mesma escala por índice dentro de meia unidade da nona casa. Recuperar o divisor da base de 06/11/2017 e verificar os 511 pontos. O fator é 100 dividido pelo fechamento original. Multiplicar uma única vez e arredondar ao final. Revisão incompatível bloqueia o lote até decisão. Todo resultado do ensaio tem publicação desativada.

### Condições para ativação futura

1. Obter confirmação escrita da [B3](https://www.b3.com.br/pt_br/market-data-e-indices/servicos-de-dados/market-data/distribuidores/politica-comercial-e-contratos/) e do [OBM](https://obm.com.br/api/termos#contato) sobre canal, direitos, prazo, custo zero, atribuição e retenção. O painel público serve JS, JSON, CSV e cópia de contingência. Sem validação para um desses usos, reavaliar o desenho. Só após autorização do titular da conta caberá obter chave e aceitar termos.
2. Configurar uma rotina separada de conferência em D+1, sem repetir o screener. Usar segredo de servidor, respeitar Retry-After, não promover falhas 401, 403, 429 ou 5xx a pontos válidos. Respeitar os calendários de [2026](https://b3.com.br/pt_br/noticias/calendario-de-negociacao-da-b3-confira-o-funcionamento-da-bolsa-em-2026.htm) e [2027](https://www.b3.com.br/data/files/30/44/54/98/ECAE1A108E6A2C1AAC094EA8/OC%20057-2026-VNC%20CALENDARIO%20DE%20FERIADOS%20EM%202027%20E%20FUNCIONAMENTO%20DA%20B3%20EM%2010022027%20QUARTAFEIRA%20DE%20CINZAS_PT.pdf). Rever suspensões extraordinárias. Não avançar para o pregão seguinte nem carregar o anterior em feriado.
3. Marcar separadamente a data do sinal, a sessão das cotações da carteira, o fechamento oficial e a hora de recebimento. O fechamento da segunda só pode ser referência posterior. Não pode alimentar o sinal da manhã. Sem prova de preços de fechamento da carteira nos dois extremos, não calcular excesso nem declarar equivalência temporal. Uma curva posterior exige rótulo explícito no painel e no CSV. Em 04/01 antes do fechamento, a última sessão concluída é 30/12. Usá-la como se fosse 04/01 seria incorreto.
4. Preservar originais cifrados se autorizado, com versão, atribuição, horários, execução, tentativa e hashes. Integrar o manifesto à verificação de publicação e ao backup existente. Revalidar a base contra um canal independente, as revisões e o histórico anterior. Só depois habilitar extensão idempotente dos dois índices, sem alterar o CDI, snapshots, carteira ou ML. Testar repetição, feriados, falhas, CSV e paridade dos dois sites antes de publicar.
5. Hoje basta descartar a branch para desfazer o ensaio. Uma futura integração deve permitir suspender a tarefa e reverter só os pontos afetados com sua proveniência, sem apagar envelopes nem restaurar uma coleta antiga.
