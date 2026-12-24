# Avisos de proventos de FIIs, correções e liquidações

**Usar para conferência documental.** Há prova de rendimento por cota já na competência de janeiro de 2017. Não foi demonstrada uma série contínua por ISIN com todas as versões e os respectivos instantes de divulgação. O uso para DY histórico ou retorno total ainda depende dessa série. O teste de documentos individuais dispensa cotações.

## O que pode ser automatizado

A [CVM tornou o Fundos.NET obrigatório em junho de 2016](https://www.gov.br/cvm/pt-br/assuntos/noticias/2016/envio-de-informacoes-periodicas-e-eventuais-de-fii-45091980ac294f80b24466bb9816e6a1/). A [padronização do informe mensal](https://conteudo.cvm.gov.br/export/sites/cvm/legislacao/oficios-circulares/sin/anexos/oc-sin-0716.pdf) não garante que todos os avisos individuais estejam em XML. O [manual do Fundos.NET](https://www.b3.com.br/data/files/D9/83/8B/05/0F068710240ED387AC094EA8/Manual%20do%20Sistema%20FundosNet%20-%20inclusao%20FIDC%20e%20Protocolo%20Eletronico.pdf) distingue a CVM, proprietária, e a B3, administradora. O [envio em lote](https://www.b3.com.br/data/files/6F/36/A1/74/60B8C910F37907C9AC094EA8/Envio%20em%20Lote.pdf) atende ao emissor.

O [gerenciador público](https://fnet.bmfbovespa.com.br/fnet/publico/abrirGerenciadorDocumentosCVM) mostra filtros e um desafio de imagem. Consultei documentos individuais públicos sem credenciais nem custo. Não automatizei o gerenciador, não resolvi o desafio, não enumerei IDs e não acionei interfaces internas. Não encontrei documentação de uma API aberta com garantia de cobertura, cota de requisições, estabilidade e autorização de redistribuição dos avisos. A existência de um coletor externo não transfere esses direitos.

Testei os downloads sem login de duas bases da CVM. Contêm informações da [base de entregas](https://dados.cvm.gov.br/dataset/fi-doc-entrega) e dos [eventuais](https://dados.cvm.gov.br/dataset/fi-doc-eventual), disponíveis sob [ODbL](https://opendatacommons.org/licenses/odbl/1-0/). Atribuir autoria e avaliar compartilhamento e acesso às transformações antes de disponibilizar derivados. A licença dos índices não comprova licença para republicar anexos, contatos ou bases de terceiros.

| Insumo | Verificação e limite |
|---|---|
| [Entregas históricas](https://dados.cvm.gov.br/dados/FI/DOC/ENTREGA/DADOS/HIST/), 2021 | 12 arquivos mensais de documentos, excluídas tabelas diárias. Entre 12.846 registros FII de origem FNET há 8.510 mensais, 2.873 trimestrais, 719 anuais e 744 DFs. Houve 1.307 reapresentações. Nenhuma categoria própria de proventos. |
| [Entregas](https://dados.cvm.gov.br/dados/FI/DOC/ENTREGA/DADOS/), jul/26 | 1.460 informes mensais de 1.344 CNPJs. 103 CNPJs repetidos, 114 reapresentações e 116 registros já inativos. 469 entregas a partir de 18h no relógio registrado. Não atribuir fuso sem comprovação. A CVM atualiza os dois meses recentes diariamente e outros dez semanalmente. |
| [Eventuais](https://dados.cvm.gov.br/dados/FI/DOC/EVENTUAL/DADOS/), 2017 e 2026 | 2017 tem 50.784 registros e zero classificados como FII. Em 2026 há 14.371 registros de fundos e classes FII entre 147.099, inclusive 2.064 avisos ao mercado. Não encontrei os IDs 1272107 de HGLG11 e 1245864 da retificação BTWR11. Não usar a categoria genérica como denominador de completude. |

O índice de entregas melhora a trilha de versões. Em BRCR11, competência jul/26, CNPJ 08.924.783/0001-01, os IDs 1294433 e 1304875 trazem entrega em 14/08 às 20h14 e reapresentação em 31/08 às 11h29. A primeira consta inativa hoje. Filtrar só ativos apagaria o passado. Esses horários são de entrega, sem prova de publicidade instantânea. O índice não contém os valores de cada informe. O [piloto anterior](FIIS.md) mostra como preservar versões com as capturas locais.

## Comparação com documentos originais

Amostra intencional de sete instrumentos em seis avisos. Confrontei o rendimento com o DY mensal do informe multiplicado pelo VPA da competência anterior, exigindo mesmo ISIN e CNPJ entre os dois informes. Comparação retrospectiva em reais. Apenas três dos cinco pares únicos coincidem com o rendimento ao centavo. Dois recibos ficaram sem par.

| Aviso | Evidência no documento | Resultado da inversão |
|---|---|---|
| [MFII11 e MFII17](https://fnet.bmfbovespa.com.br/fnet/publico/exibirDocumento?cvm=true&id=8636) | Data-com 31/01/17, pagamento 14/02. Um único PDF inclui sete instrumentos. A cota recebe R$ 1,17 e MFII17 recebe R$ 0,96. | R$ 1,170032 na cota. Sem par no recibo. |
| [PLRI11](https://fnet.bmfbovespa.com.br/fnet/publico/exibirDocumento?cvm=true&id=20809) | Data-com 28/12/17, rendimento R$ 0,61 e amortização R$ 1,39. | R$ 0,610043. O informe v2 disponível foi entregue só em 29/05/18. |
| [BCFF13](https://fnet.bmfbovespa.com.br/fnet/publico/exibirDocumento?id=40936) | Referência jan/19, data-com 07/02, pagamento 14/02. | Sem par. Não atribuir ao BCFF11. |
| [SPTW11](https://fnet.bmfbovespa.com.br/fnet/publico/exibirDocumento?id=79055) | Em 31/01/20, rendimento R$ 0,74 e amortização R$ 0,56. | R$ 1,300039. Coincide com a soma, inflaria o DY. |
| [MXRF11](https://fnet.bmfbovespa.com.br/fnet/publico/exibirDocumento?cvm=true&id=98426) | Data-com 29/05/20, R$ 0,07 em 15/06. | R$ 0,062128. A diferença supera meio centavo. |
| [HGLG11](https://fnet.bmfbovespa.com.br/fnet/publico/exibirDocumento?cod=0&cod_neg=HGLG11&id=1272107&tipo_comunicado=rendimentos_e_amortizacoes_aviso_aos_cotistas_-_estruturado) | Data-com 31/07/26, R$ 1,17 em 14/08. | R$ 1,170054. Informe entregue no dia do pagamento. |

## Três riscos comprovados no ZIP G20

1. **Lacunas.** Dos cinco casos de cotas acima, o arquivo reproduziu seis parcelas de quatro avisos por ISIN do arquivo, ticker, tipo, data-com, pagamento e valor. Falta MFII11 de jan/17, apesar da presença do ticker. Os dois recibos também não foram localizados por ticker. O arquivo atual por ticker não certifica a identidade histórica.
2. **Valor corrigido antes da data da correção.** Para [VRTA11](https://fnet.bmfbovespa.com.br/fnet/publico/downloadDocumento?id=52924), o administrador informa R$ 0,97 em 28/06/19 e R$ 1,02 após correção em 04/07. O ZIP traz apenas R$ 1,02 associado a 28/06. Em [BTWR11](https://fnet.bmfbovespa.com.br/fnet/publico/exibirDocumento?cod=0&cod_neg=BTWR11&id=1245864&tipo_comunicado=aviso_aos_cotistas), o valor de R$ 0,9659 foi retificado em 13/07/26. O ZIP traz 30/06 para data-com e aprovação. Usar esses campos como publicação anteciparia a revisão. O comunicado não permite recuperar sozinho o valor anterior.
3. **Baixa incompleta.** Em [BCFF11](https://fnet.bmfbovespa.com.br/fnet/publico/exibirDocumento?cvm=true&id=798886), a amortização de caixa coincide, R$ 0,561018396 em 19/12/24. Mas a lista de eventos do BCFF11 está vazia. O [fato relevante retificador de 16/12](https://fnet.bmfbovespa.com.br/fnet/publico/exibirDocumento?id=802825) indica 0,800048735669734 cota do BTHF11 por BCFF11, cerca de R$ 8,20 patrimoniais. Último negócio em 18/10, entrega das novas cotas em dezembro. Um motor só de caixa perderia essa posição. Não somar também o valor patrimonial como se fosse dinheiro recebido.

Para uma série utilizável, conservar no mínimo o identificador do aviso e da revisão, vínculo à versão anterior, datas de divulgação e captura, referência, data-com, pagamento, ISIN, classe, natureza e valor unitário. Separar recibos, rendimentos, amortização de capital e conversão em outro instrumento. Bloquear revisões sem cronologia e controlar frações e leilões. Sem cobertura comprovada, ausência de aviso permanece desconhecida.

## Reprodução

O [código](fnet.py) usa transcrição manual dos fatos acima, sem coleta automática do website. Precisa dos ZIPs de informes mensais no cache de [fiis.py](fiis.py). O parâmetro de download busca apenas os cinco arquivos públicos da CVM ausentes no cache próprio. Removê-lo para rodar offline. O teste opcional G20 depende de `.radar-cache/proventos/g20.zip`. Não executa código do ZIP.

```powershell
python -m research.radar.fnet --download
python -m research.radar.fnet --g20
python -m pytest -q tests/test_radar_fnet.py
```

[Inventário, hashes e cotejo](resultados/prov_fnet.json) · [Conferência G20](resultados/prov_fnet_g20.json). Os arquivos atualizáveis podem mudar de hash. Os resultados são diagnósticos, sem uso no histórico oficial, no backtest ou no Pages.
