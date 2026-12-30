# Ações • avisos e proventos no IPE de dezembro

**Usar o índice para localizar documentos e bloquear lacunas.** O [catálogo oficial da CVM](https://dados.cvm.gov.br/dataset/cia_aberta-doc-ipe) indica atualização semanal e [licença ODbL](https://opendatacommons.org/licenses/odbl/1-0/). Atribuir a origem e rever condições de distribuição da base derivada. A indicação do catálogo não estabelece autorização geral para republicar PDFs dos emissores ou automatizar consultas em massa ao ENET. Os links oficiais abaixo foram lidos individualmente em memória, sem autenticação e sem consulta à B3.

## Ensaio por data de entrega

O [leitor offline](psyche_ipe.py) confere o SHA-256 do [ZIP anual de 2026](https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/IPE/DADOS/ipe_cia_aberta_2026.zip) no cache de [ações](ACOES.md). A captura de 23/12 às 13h51 UTC é posterior ao sinal, ainda que a modificação HTTP indique 20/12. Revisão usada, SHA-256 `c122a099988521e8780624c972613ac13ea03a37ed5cc6d4fc9b103775195295`. Para reproduzir a contagem e os [testes](../../tests/test_psyche_ipe.py), na raiz do projeto, sem rede ou gravação de carteira, executar

```sh
python -m research.radar.psyche_ipe --inicio 2026-12-01 --sinal 2026-12-21
python -m pytest -q -p no:cacheprovider tests/test_psyche_ipe.py
```

- De 01/12 inclusive até 21/12 exclusive, 2.686 registros. Última entrega presente em 18/12. Há 92 documentos da categoria Relatório Proventos de 69 CNPJs. Os 92 têm rótulo de apresentação, porém 40 têm versão superior a um. Em 87 a entrega é posterior à referência e 27 têm referência anterior a dezembro. Os campos de assunto e protocolo de entrega estão vazios nos 92. O identificador de download aparece no endereço.
- Em outras categorias, a busca por dividendo, juros sobre capital, JCP, JSCP e remuneração aos acionistas encontrou 205 assuntos em 103 CNPJs. Foram 86 reuniões da administração, 71 avisos aos acionistas, 26 assembleias, 17 fatos relevantes e cinco comunicados ao mercado. **37 CNPJs** aparecem nessa triagem sem relatório de proventos no intervalo. As menções podem incluir propostas, repetições e referências a eventos anteriores. A busca textual também pode ignorar anúncios. Não somar as duas contagens como pagamentos.
- A função `audit(inicio, sinal)` recebe datas civis e devolve agregados. Mesmo sem documentos mantém `completo_por_isin=false`, `dy_verificado=null` e `publicavel=false`.

## Doze meses de entregas e a seleção de 21/12/2026

O cruzamento usa o CNPJ histórico de cada papel conservado após os pisos e a deduplicação. O [painel de ações](PSYCHE_ACOES.md) fornece as datas-com distintas de pagamentos regulares no DY principal. O IPE agrupa documentos por **data de entrega**. Contar os dois lados testa se seria razoável supor uma correspondência simples. Não verifica a coincidência de ISIN, parcela, valor ou natureza. O mesmo documento pode conter várias parcelas e o mesmo direito pode aparecer em sucessivas entregas.

```sh
python -m research.radar.psyche_ipe --inicio 2025-12-21 --sinal 2026-12-21 --cruzar --revisao
```

O [ZIP de 2025](https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/IPE/DADOS/ipe_cia_aberta_2025.zip) tem SHA-256 `b004b6b0cfcba63ebe5e3b5860fa3ec8b5702ce3edc29c90fd52940beaf6dca6`. No cache privado, os dois ZIPs são `.radar-cache/acoes/{sha256}.zip` com metadados em `ipe_cia_aberta_{ano}.json`. A opção `--cruzar` requer `.radar-cache/psyche15/auditoria/pre_score_acoes.parquet` e `.radar-cache/psyche15/preview/data/psyche15/simulacao.json`. Confere os hashes no manifesto privado, o funil e a ordem dos selecionados. Não altera as notas.

De 21/12/2025 inclusive a 21/12/2026 exclusive, os dois arquivos da primeira captura contêm **45.936 documentos**. Os 748 relatórios de proventos representam 203 emissores. Há 323 versões superiores a um, 601 entregas posteriores à referência, 80 referências anteriores ao início e uma referência posterior à entrega. Outras categorias contêm 2.029 menções em 358 CNPJs, dos quais 161 sem relatório específico no intervalo. Os 748 assuntos dos relatórios específicos vieram vazios.

| Medida | Base elegível | Aprovados | Selecionados |
|---|---:|---:|---:|
| CNPJs com documento de qualquer espécie / grupo | 88/88 | 35/35 | 15/15 |
| CNPJs com relatório de proventos | 86 (97,73%) | 35 (100%) | 15 (100%) |
| CNPJs com menção em outra categoria | 87 | 35 | 15 |
| CNPJs só com versões acima de um entre seus relatórios | 5 | 2 | 1 |
| Relatórios de proventos | 337 | 134 | 55 |
| Desses, versão acima de um | 138 | 50 | 21 |
| Desses relatórios, referência anterior à janela | 38 | 14 | 8 |
| Menções em outras categorias | 710 | 278 | 100 |
| Soma de datas-com distintas por papel no painel | 255 | 96 | 44 |
| CNPJs com menos / igual / mais relatórios do que datas-com | 9 / 28 / 51 | 3 / 13 / 19 | 3 / 3 / 9 |

Nem os três selecionados com contagens iguais têm cobertura financeira certificada pelo índice. Os 15 usam a fonte retrospectiva na construção do DY e os informes contam por emissor. Algumas divergências têm explicações verificáveis no próprio índice.

- **MDIA3** tem 12 datas-com, nenhum relatório na janela e nenhum assunto encontrado pelo vocabulário de triagem. O [cronograma para 2026](https://www.rad.cvm.gov.br/ENET/frmDownloadDocumento.aspx?Tela=ext&descTipo=IPE&CodigoInstituicao=1&numProtocolo=1456822&numSequencia=981534&numVersao=1) foi entregue em 12/12/2025, antes da janela. Houve relatórios em 15 e 18/12/2025. Para investigar os direitos do período é preciso buscar cronogramas anteriores, sem assumir que se cumpriram.
- **TTEN3** tem uma data-com e nenhum relatório, apesar de quatro menções, entre elas a [assembleia de 30/12/2025](https://www.rad.cvm.gov.br/ENET/frmDownloadDocumento.aspx?Tela=ext&descTipo=IPE&CodigoInstituicao=1&numProtocolo=1462649&numSequencia=987355&numVersao=1). O assunto ajuda a localizar o ato. Não fornece valor por ação.
- **JHSF3**, selecionada, tem 12 datas-com e seis relatórios, todos com referência em 19/12/2025 e versões de [2](https://www.rad.cvm.gov.br/ENET/frmDownloadDocumento.aspx?Tela=ext&descTipo=IPE&CodigoInstituicao=1&numProtocolo=1460338&numSequencia=985044&numVersao=2) a [7](https://www.rad.cvm.gov.br/ENET/frmDownloadDocumento.aspx?Tela=ext&descTipo=IPE&CodigoInstituicao=1&numProtocolo=1533547&numSequencia=1058253&numVersao=7) entregues de 22/12/2025 a 11/06/2026. A primeira versão não consta entre as entregas do período. TEND3 e VULC3 têm duas datas-com e um relatório cada. PETR4 tem 11 relatórios para quatro datas-com regulares, inclusive um documento sobre direito do próprio dia 21/12, fora do DY do sinal.
- **PNVL3** tem um [relatório entregue em 25/03/2026](https://www.rad.cvm.gov.br/ENET/frmDownloadDocumento.aspx?Tela=ext&descTipo=IPE&CodigoInstituicao=1&numProtocolo=1494925&numSequencia=1019631&numVersao=1) com referência em 23/10/2026. Não substituir automaticamente a data-com pela referência.

### Diferença entre duas capturas

A opção `--revisao` lê à parte `.radar-cache/psyche15/pit/ipe_cia_aberta_2026.zip` e seu `.meta`, modificação em 27/12, captura em 29/12 UTC, SHA-256 `2a781c53c8e75c48474594c69a17626ea96c18800359794b70e5e2886b80aa9f`. A captura posterior acrescenta 38 links com entrega anterior a 21/12, nenhum de relatório de proventos. Outras 151 linhas antigas divergem apenas no nome da companhia. Desconsiderando o nome, as linhas anteriores coincidem integralmente, inclusive a multiplicidade. Isso reforça a necessidade de preservar a identificação histórica.

A segunda captura traz ainda 16 relatórios entregues a partir de 21/12, oito com referência anterior ao sinal. Entre eles, o [relatório de M. Dias Branco](https://www.rad.cvm.gov.br/ENET/frmDownloadDocumento.aspx?Tela=ext&descTipo=IPE&CodigoInstituicao=1&numProtocolo=1603314&numSequencia=1128020&numVersao=1) tem referência de 18/12 e entrega em 21/12. Usá-lo pela referência alteraria artificialmente a cobertura do corte. Nenhum documento da segunda captura alimenta a primeira.

Os seis testes passaram, incluindo entrega na fronteira, revisão sem rótulo, assunto sem relatório, vazio, erro de data, conflito de CNPJ e posição, janela incorreta e comparação de capturas. São testes de triagem e consistência. O conteúdo dos 748 PDFs não foi verificado.

## Três PDFs originais com HTTP 200

Uma captura posterior preservou os três documentos em `.radar-cache/psyche15/pit/{ID}.pdf`, com metadados ao lado em `{ID}.meta`. Os três hashes locais coincidem com os registros e com a leitura inicial em memória.

Datas em dia/mês/ano. A entrega é a da linha do relatório no CSV. O envio e o protocolo interno constam no PDF. A amostra não fornece hora verificável de divulgação inicial nem prova de vigência da versão. Valores brutos em reais por unidade na data do direito.

| Relatório | Envio e protocolo de provento | Entrega no IPE | Último dia com direito | Instrumento, valor e pagamento declarado |
|---|---|---|---|---|
| [Petrobras 1600352, v1](https://www.rad.cvm.gov.br/ENET/frmDownloadDocumento.aspx?Tela=ext&descTipo=IPE&CodigoInstituicao=1&numProtocolo=1600352&numSequencia=1125058&numVersao=1) | 10/12/26, 1599541 | 14/12/26 | 21/12/26 | BRPETRACNOR9 e BRPETRACNPR6, em cada ISIN 0,59366387000 em 22/02/27 e 0,23172427000 mais 0,36193960000 em 22/03/27. Total por ação 1,18732774000. |
| [TIM 1600706, v1](https://www.rad.cvm.gov.br/ENET/frmDownloadDocumento.aspx?Tela=ext&descTipo=IPE&CodigoInstituicao=1&numProtocolo=1600706&numSequencia=1125412&numVersao=1) | 14/12/26, 1600660 | 14/12/26 | 21/12/26 | BRTIMSACNOR5, 0,18301926150 em 22/01/27. |
| [ARMAC 1597415, v4](https://www.rad.cvm.gov.br/ENET/frmDownloadDocumento.aspx?Tela=ext&descTipo=IPE&CodigoInstituicao=1&numProtocolo=1597415&numSequencia=1122121&numVersao=4) | 04/12/26, 1417672 | 07/12/26 | 19/08/25 | BRARMLACNOR1, 0,08232883430 em 29/12/28. A referência do relatório é 27/08/25. |

Os SHA-256 dos PDFs, na mesma ordem, foram `30024948c57f75760964b67e7c5fdd86c6d52984e9f0fff5e5e8ceb1a5a193e6`, `7eca623dab2e34ede800a63e7601bf0d8e0deb07ae09cab774a22755fd6727aa` e `aa53d9fbaf8447ea66bde55450c3145b40dc8d0397db399e4b5e97814e5e687a`. A conferência dos PDFs foi pontual, separada do leitor do índice.

Nenhum desses direitos entra no DY do sinal de 21/12/26. Petrobras e TIM têm data-com no próprio sinal e o da ARMAC antecede a janela de doze meses. O [comunicado da Petrobras](https://www.rad.cvm.gov.br/ENET/frmDownloadDocumento.aspx?Tela=ext&descTipo=IPE&CodigoInstituicao=1&numProtocolo=1599541&numSequencia=1124247&numVersao=1) já constava em 10/12. Somar o comunicado ao relatório duplicaria o evento. As três versões anteriores de ARMAC não foram validadas. Não aplicar a quarta retroativamente.

## Integração

Cruzar todas as categorias com o cadastro de emissores da época e reter protocolo original, versão, vínculo de revisão, anexos e instante de observação. Conciliar cada ISIN e natureza do pagamento, distinguir especiais, incorporar mudanças de quantidade e testar a janela por data-com. Vários valores podem ter o mesmo ISIN e as mesmas datas. Preservar multiplicidade e separar envio, entrega, divulgação, direito e pagamento.

A [amostra histórica](PROV_RI.md) começa na categoria específica apenas em outubro de 2022. O índice semanal isolado não permite assegurar uma janela integral até o último pregão, nem identificar todos os cancelamentos e revisões. Sem prova independente de completude e autorização dos insumos, manter a [V2](PSYCHE15.md) sem alimentação de DY por esse canal. A falha de fonte não equivale a zero proventos.
