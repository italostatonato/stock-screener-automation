# O que os arquivos V1 permitem reaproveitar na Psyche 15

**Usar a cotação de ações da V1 para conferência em paralelo. Manter preço, liquidez e DY sem promoção automática à V2.** Entre os candidatos que pudemos cruzar, substituir somente o preço não mudou notas de ações. Nos FIIs, mudou a composição em 7 de 24 semanas. Usar o DY da V1 alterou a ordem das listas em 6 de 7 sinais de ações legadas, 15 de 16 do Fundamentus e 24 de 24 de fundos. É um teste de sensibilidade da [prévia privada](PSYCHE15.md). Não houve coleta, preenchimento de eventos, criação de carteira oficial ou alteração nos sites.

## Como conferir

Na raiz, com as dependências do projeto e os caches privados da reconstrução, executar

```sh
python -m research.radar.psyche_reuso
python -m research.radar.psyche_reuso --datas --casos
python -m pytest -q -p no:cacheprovider tests/test_psyche_reuso.py tests/test_psyche15_readiness.py
```

O [diagnóstico](psyche_reuso.py) só lê arquivos e emite JSON no terminal. `--datas` detalha campos e cenários por sinal. `--casos` expõe exemplos individuais para conferência privada. Não publicar essa saída. Os [oito testes](../../tests/test_psyche_reuso.py) e os seis de [prontidão](../../tests/test_psyche15_readiness.py) passaram, incluindo erro de hash, vazia prevista, ticker ambíguo, recalcular denominadores, lista curta, nulidade e reconciliação de preço.

O recorte fixo de 04/07 a 28/12/2026 confere 65 datas no [manifesto do lake](../../data/lake/manifest.json). [read_snapshot](../../scripts/psyche15_readiness.py) verifica a identificação e os hashes dos 130 universos de entrada. Há 65 tabelas de fundos e 62 de ações com dados. Só se admitem as três tabelas de ações vazias com formato 0 × 1 de 21, 24 e 25/08. As 18 linhas de fundos sem ticker em 04 e 06/07 integram o total bruto, sem pareamento. O teste recusa vínculos ambíguos.

O manifesto local `.radar-cache/psyche15/auditoria/hashes.json` precisa conferir os dois Parquets `pre_score_*.parquet`, `.radar-cache/b3/prices.parquet` e a simulação V2 congelada. Primeiro o teste reproduz em memória o resultado principal completo por data e classe, inclusive cortes, notas e ordem, e confere o funil estrito. O pareamento V1–V2 usa apenas **data e ticker únicos**, sem deslocar a semana nem deduzir CNPJ ou ISIN da V1. As chaves da V2 permitem verificar o painel contra o COTAHIST. O encontro de códigos não prova identidade jurídica.

## Último pregão antes da coleta

A reconstrução [de negociação](b3.py) restringe o preço a uma sessão estritamente anterior, com negócio. O arquivo diário termina em 22/12. A coleta de 28/12 conta nas linhas de origem, mas o arquivo não comprova qual foi o pregão anterior a ela. O teste não transporta o preço do dia 22. Aqui entram também coletas fora das segundas.

| Origem | Datas e linhas V1 | Datas com mercado | Pares com fechamento | Mesmo preço | Erro acima de R$ 0,01 | Troca de lado no piso de liquidez |
|---|---:|---:|---:|---:|---:|---:|
| Ações legadas até 20/08 | 36 · 10.867 | 36 | 8.860 | 8.173 | 631 | 106 |
| Fundamentus desde 26/08 | 26 · 24.873 | 25 | 8.240 | 7.634 | 557 | 1 |
| FIIs, fluxo Funds Explorer | 65 · 35.481 | 64 | 21.286 | 15.355 | 5.471 | 1.639 |

O legado não tem `Fonte Dados`. O [adaptador InvestSite](../../src/scraper.py) importa Excel, mas a falta do rótulo impede atribuir cada linha a esse fornecedor. Nos 8.123 pares em que `Data Preço` coincide com o pregão anterior, os 8.123 preços conferem. Nos demais 737, a data informada é mais antiga. Cinquenta desses preços ainda coincidem numericamente. Igualdade de preço por si só não prova a sessão.

No Fundamentus, `Liq.2meses` alimenta o campo legado de três meses. Comparamos a média diária em dois meses para ações e em 120 dias civis para fundos, sobre dias com negócio. Ao usar três meses no legado, os cruzamentos isolados do piso caem de 106 para 36, ainda sem equivalência. A V1 não traz o pregão da cotação no universo normalizado do Fundamentus ou no de fundos. A diferença de horário, a janela de cálculo e o universo podem explicar parte dos desvios. Não se atribui toda divergência a um erro do fornecedor.

## Mesmos sinais da simulação

| Grupo | Segundas | V1 com chave | Candidatos V2 | Pares | Mesmo preço | Liquidez com diferença acima de 1% | Cruza piso de liquidez |
|---|---:|---:|---:|---:|---:|---:|---:|
| Legado · 06/07 a 17/08 | 7 | 2.113 | 1.549 | 1.131 | 1.131 | 1.061 | 14 |
| Fundamentus · 31/08 a 21/12 | 16 | 15.311 | 4.239 | 4.206 | 4.205 | 566 | 1 |
| FIIs · 06/07 a 21/12 | 24 | 13.153 | 6.311 | 6.041 | 3.352 | 5.919 | 438 |

O único desvio do preço de ações nos sinais pareados foi de um centavo. Nos FIIs, 2.472 desvios passaram de um centavo. O número de preços iguais cresce quando condicionamos ao painel reconstruído, que já exige vínculo com informes e negociação. Os candidatos que ficaram de fora não são uma amostra aleatória.

Comparamos `Dividend Yield` de ações e **`DY (12M) ACUMULADO`** dos fundos, sem usar a média mensal. Valores estão em frações. Igualdade numérica usa tolerância absoluta de 10⁻⁸. O teste a quatro casas também arredonda a fração dos dois lados. Um ponto-base corresponde a 0,01 ponto percentual. Os limites de leitura não entram na decisão do classificador.

| Grupo e DY da V2 | Ambos presentes | Iguais | Iguais a 4 casas | Diferença acima de 1 ponto-base | V1 zero e V2 ausente | V1 positivo e V2 ausente | Cruza piso de DY |
|---|---:|---:|---:|---:|---:|---:|---:|
| Legado principal | 689 | 557 | 564 | 124 | 332 | 110 | 0 |
| Legado estrito | 453 | 365 | 372 | 80 | 332 | 346 | 0 |
| Fundamentus principal | 2.495 | 2 | 1.618 | 805 | 1.256 | 455 | 16 |
| Fundamentus estrito | 1.622 | 1 | 947 | 626 | 1.256 | 1.328 | 16 |
| FIIs principal | 4.580 | 0 | 18 | 4.547 | 296 | 1.148 | 29 |
| FIIs estrito | 4.092 | 0 | 16 | 4.062 | 296 | 1.636 | 29 |

Há 17 pares com DY V1 ausente em fundos. A diferença absoluta mediana para o principal foi 0,8034 p.p. nos fundos e 0,0037 p.p. no Fundamentus. Os cruzamentos de piso são isolados, antes dos demais vetos. O teste estrito exige duas datas-com para [ações](PSYCHE_ACOES.md) e vínculo e atualização do arquivo para [FIIs](PSYCHE_FIIS.md). Nem os 1.636 DY positivos da V1 sem confirmação estrita nos fundos nem os zeros resolvem a falta de dados por parcela.

## Até onde chegam os quatro indicadores

Os denominadores são pares por ticker e data dentro da reconstrução. O preço da V1 entra na fórmula de valor somente onde já havia insumos reconciliados na V2. Qualidade e solidez usam o painel reconstruído a partir da CVM. Em ações, são EBIT de doze meses sobre capital investido final antes de impostos e dívida líquida sobre PL. Em fundos, são a aproximação do caixa recorrente de quatro trimestres sobre PL e passivo sobre ativo. O quarto número é o DY agregado positivo da V1. Essa medição antecede pisos, deduplicação jurídica, vetos e quartis. Não cria uma nota nem desbloqueia o modo observado.

| Origem | Pares | EBIT/EV ou P/VP | Qualidade | Solidez | Três simultâneos | Também DY V1 positivo | Também preço igual | Também DY estrito V2 positivo | Também diferença de DY até 1 ponto-base |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Ações legadas | 1.131 | 1.004 | 1.072 | 990 | 938 | 745 | 745 | 445 | 366 |
| Ações Fundamentus | 4.206 | 3.474 | 3.713 | 3.393 | 3.148 | 2.418 | 2.418 | 1.349 | 876 |
| FIIs | 6.041 | 6.020 | 2.328 | 6.037 | 2.328 | 2.209 | 1.184 | 849 | 5 |
| Ações em 21/12 | 294 | 251 | 268 | 243 | 227 | 158 | 158 | 88 | 55 |
| FIIs em 21/12 | 253 | 252 | 108 | 253 | 108 | 101 | 56 | 6 | 0 |

As últimas duas linhas são subconjuntos das anteriores. A partir de “Três simultâneos”, as colunas são cumulativas. O limite de um ponto-base apenas dimensiona diferenças. Mesmo os casos próximos continuam sem prova, no lado V1, do instrumento vigente, do pregão quando não declarado e das parcelas do DY disponíveis no corte. Os arquivos locais necessários para reconstruir a V2 não constituem um canal semanal de fornecimento.

## Efeito de trocar os campos mantendo o método V2

Cada ensaio usa o [mesmo classificador](../../src/psyche15.py), o mesmo corte temporal e os mesmos vetos técnicos. As linhas sem par permanecem intactas no painel integral. Um DY indisponível na V2 continua indisponível. Se faltar o campo substituto em um par, o teste não o completa com a V2. As taxas substituídas são hipóteses privadas, sem atribuir à V1 as evidências de eventos da V2.

- **Preço** muda o fechamento, preserva o caixa implícito da V2 e recalcula DY por `DY V2 × preço V2 / preço V1`. Em ações recalcula também capitalização, EV e EBIT/EV, com a quantidade, escala, ajustes, dívida e EBIT da V2. Nos fundos recalcula P/VP, mantendo a unidade do VPA. Não altera a liquidez.
- **DY** usa a taxa agregada V1 diretamente no lugar da taxa V2 observável. **Ambos** usa essa taxa com o preço V1 e as demais contas da troca de preço. Não há soma de parcelas implícitas da V1.
- **Comuns** restringe antes dos pisos aos candidatos pareados por dia e ticker. Recalcula primeiro a V2 nesse conjunto e depois cada troca contra essa referência restrita. Esse cenário mede o efeito do campo, separando-o do efeito de remover os demais candidatos.

As tabelas contam pares de ativo e sinal. Mesmo lugar e mesma nota são comparados por ticker. A diferença média absoluta de nota, em pontos, usa somente nomes presentes nas duas listas do mesmo sinal. Uma lista que muda de composição também conta como mudança na ordem. Os cortes são os quatro limites de elegibilidade por semana, separados do corte da 15ª nota.

| Painel integral e cenário principal | Aprovados | Nomes preservados | Mesmo lugar | Mesma nota | Diferença média | Sinais com mudança de nomes / ordem | Cortes alterados | Nota de corte alterada |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Legado · preço | 189 | 105/105 | 105 | 105 | 0 | 0 / 0 | 0/28 | 0/7 |
| Legado · DY ou ambos | 187 | 101/105 | 75 | 5 | 0,708 | 4 / 6 | 7/28 | 7/7 |
| Fundamentus · preço | 504 | 240/240 | 240 | 240 | 0 | 0 / 0 | 0/64 | 0/16 |
| Fundamentus · DY ou ambos | 502 | 235/240 | 142 | 76 | 0,530 | 5 / 15 | 16/64 | 13/16 |
| FIIs · preço | 427 | 352/360 | 273 | 214 | 0,394 | 7 / 14 | 29/96 | 11/24 |
| FIIs · DY | 423 | 350/360 | 151 | 38 | 1,573 | 10 / 24 | 24/96 | 20/24 |
| FIIs · ambos | 424 | 347/360 | 150 | 38 | 1,609 | 11 / 24 | 39/96 | 19/24 |

Nos três grupos, as bases principais integrais somam 537, 1.420 e 1.210 pares antes dos quartis. Os controles V2 têm 189, 504 e 426 aprovados. Os totais das bases não mudaram nessas trocas, embora haja diferenças isoladas nos pisos. Nos fundos, a troca conjunta alterou 112 dos 288 valores de P25, P50 e P75 considerando todos os fatores e semanas.

| Efeito isolado, cenário principal | Legado | Fundamentus | FIIs |
|---|---:|---:|---:|
| Base restrita antes dos quartis | 499 | 1.413 | 1.208 |
| Nomes mantidos ao restringir a V2 sem trocar campos | 86/105 | 240/240 | 360/360 |
| Nomes mantidos ao trocar preço só entre comuns | 105/105 | 240/240 | 352/360 |
| Nomes mantidos ao trocar DY só entre comuns | 104/105 | 235/240 | 350/360 |
| Nomes mantidos ao trocar ambos só entre comuns | 104/105 | 235/240 | 347/360 |
| Mesmo lugar ao trocar ambos só entre comuns | 69 | 138 | 151 |

No legado, perder 19 posições apenas por restringir o universo é mais relevante do que a troca dos dois campos entre os que permaneceram. Na referência **estrita** integral há 105, 240 e 329 posições. Trocar ambos preserva 105, 238 e 320 delas, respectivamente. Esse resultado é condicional à disponibilidade estrita e não recupera os fundos ausentes em 21/12.

## Conferências em 21/12/2026

Os exemplos a seguir são resultados da simulação e da leitura dos arquivos locais. O pregão de comparação é 18/12. A data das coletas não identifica o momento exato de formação da cotação da V1.

- **PETR4.** O preço coincide. O DY do Fundamentus está 3,0370 p.p. acima do reconstruído, que exclui um extraordinário. Trocar apenas o DY altera a classificação de 9ª para 7ª e a nota de 75,5682 para 77,8409. A [página de proventos](https://www.fundamentus.com.br/proventos.php?papel=PETR4) define a data como último dia com direito, distingue tipo, pagamento e quantidade de ações. O registro de 07/12 aparece como dividendo sem indicar ali a [natureza extraordinária](https://agencia.petrobras.com.br/w/institucional/petrobras-aprova-pagamento-de-remunera%C3%A7%C3%A3o-extraordin%C3%A1ria-aos-acionistas-no-valor-de-r-15-6-bilh%C3%B5es). Isso não explica por si só toda a diferença. As três parcelas de 21/12 coincidem a quatro casas com o [relatório CVM 1600352](PSYCHE_IPE.md) e ficam fora do próprio sinal por data-com.
- **VGIR11.** Mesmo preço, mas o DY V1 fica 2,7344 p.p. abaixo do principal. A [conferência de 12 avisos](psyche_avisos.py) reproduz o principal retrospectivo. O estrito continua ausente. Trocar só o DY em todo o universo desloca o fundo de 5º para 6º mesmo com a nota 67,4107 mantida, pela alteração dos demais nomes. Com as duas trocas volta ao 5º lugar.
- **MXRF11 e HGLG11.** O preço V1 supera o do pregão anterior em R$ 0,01 e R$ 1,38 respectivamente. Para HGLG11 o DY principal está ausente e o caixa trimestral não se reconcilia. O DY positivo da V1 não remove esse impedimento. O mesmo cuidado vale para TIMS3 com escala não conciliada em ações.
- **Revisões e precisão.** A [tabela de ARML3](https://www.fundamentus.com.br/proventos.php?interface=mobile&papel=ARML3&tipo=2) consultada anteriormente mostrava o direito de 19/08/2025 sem data de pagamento e valor arredondado de 0,0824. A [versão 4 na CVM](https://www.rad.cvm.gov.br/ENET/frmDownloadDocumento.aspx?Tela=ext&descTipo=IPE&CodigoInstituicao=1&numProtocolo=1597415&numSequencia=1122121&numVersao=4) informa 29/12/2028 e valor que arredonda a 0,0823. Não escolher uma versão pela simples existência do ticker.

## Uso e limites

A [tabela do Fundamentus](https://www.fundamentus.com.br/resultado.php) entrega múltiplos já calculados. O [adaptador V1](../../src/scraper.py) estima capitalização por P/VP × PL, recebe dívida líquida/PL no campo legado de passivo e usa o próprio ticker como empresa. O [confronto dos demais indicadores](PSYCHE_PRONTIDAO.md) e a [análise de identidade](PSYCHE_MERCADO.md) mostram por que o preço coincidente não substitui CNPJ, ISIN, competência, entrega ou eventos. A CVM fornece as rubricas de parte dos instrumentos, com [limites documentados](PSYCHE_CVM_SEMANAL.md).

Os [termos do Funds Explorer](https://www.fundsexplorer.com.br/termos-de-uso), seção II, restringem download, armazenamento e criação de derivados salvo autorização. A presença de arquivos históricos não estabelece uma permissão adicional. Não ampliar a automação ou republicar os dados da fonte com base neste teste. A [CVM disponibiliza o índice de documentos IPE em ODbL](https://dados.cvm.gov.br/dataset/cia_aberta-doc-ipe). É um meio de localizar e confrontar informes e revisões, sem garantia de cobertura dos direitos por instrumento.

Os [termos do InvestSite](https://www.investsite.com.br/termos_uso.php) limitam o uso a fins particulares e não comerciais e exigem consentimento prévio expresso por escrito para reprodução e publicação. Os [termos do Fundamentus](https://www.fundamentus.com.br/termos-uso.php) alertam sobre a qualidade e recomendam fontes primárias. Não foi encontrada autorização expressa para ampliar automação ou redistribuir. A consulta anterior a `robots.txt` de ambos retornou HTTP 403. Isso não determina a licença. Não houve varredura de páginas ou consultas de rede nesta reprodução. Observar também as [condições de distribuição de mercado](PSYCHE_DISTRIBUICAO.md).

Para avançar em [modo sombra](PSYCHE_SOMBRA.md), exigir pregão e moeda identificados, vínculo vigente por instrumento, volume financeiro verificável, versões originais e consulta integral da janela de direitos. Um DY agregado não resolve a diferença entre zero e ausência. Preservar as saídas privadas e os dois métodos separados.
