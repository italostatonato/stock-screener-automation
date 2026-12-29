# Mercado e identidades no corte de 28/12/2026

**Decisão.** Não ligar uma coleta semanal de mercado com as fontes avaliadas. A CVM oferece verificações independentes de identidade e uma fila de anúncios para revisão. Nenhuma dessas bases comprovou fechamento, financeiro negociado, número de pregões com negócios e direitos por instrumento em 28/12. A comparação usa as listas do [snapshot](../../docs/data/2026-12-28.json) como amostra, sem tratar a data do processamento como pregão confirmado ou os selecionados como universo completo.

## Verificador offline

[Código de diagnóstico](psyche_identidades.py) e [testes sem rede](../../tests/test_psyche_identidades.py). Executar da raiz com os ZIPs previamente arquivados. A saída é JSON agregado no terminal, sem tabelas de ativos.

```sh
python -m pytest -q tests/test_psyche_identidades.py
python -m research.radar.psyche_identidades --corte 2026-12-28
python -m research.radar.psyche_identidades --corte 2026-12-28 --acoes .radar-cache/psyche15/pit
python -m research.radar.psyche_identidades --corte 2026-12-28 --acoes .radar-cache/psyche15/pit --competencia 2026-10
```

O corte é exclusivo, à meia-noite em São Paulo. A competência padrão é o mês anterior. O arquivo em `docs/data/AAAA-MM-DD.json`, ou em `--snapshot`, precisa ter a mesma data interna. O verificador lê o CDA da competência e o informe anual correspondente em `--pit` (padrão `.radar-cache/psyche15/pit`). Lê a FCA do ano do sinal em `--acoes` (padrão `.radar-cache/acoes`). Aceita `nome.zip` e `nome.meta` com os campos JSON `url`, `coleta` com fuso e `sha256`, ou `nome.json` e `<sha256>.zip` com `retrieved` no lugar de `coleta`. Não usa o horário local do arquivo. Sem o par, registra ausência. Divergência de hash ou URL interrompe a execução. Captura no dia ou após o corte produz somente `retrospectivo`, com `admissivel` nulo. Esse controle se aplica à cópia analisada, sem concluir que o conteúdo era desconhecido em todos os canais.

O teste confronta correspondências literais e relações filtradas. Para os documentos entregues antes do corte, prevalecem a última referência, versão e entrega. A FCA exige documento identificável, mercado Bolsa, entidade B3 e início da negociação comprovado. No CDA exige-se início de vigência. Em ambos o fim, quando informado, é exclusivo. Posições repetidas com o mesmo par contam uma vez. Um ticker com identidades divergentes é excluído. O ISIN brasileiro precisa respeitar formato e dígito verificador e não pode apontar para várias chaves no conjunto filtrado. No FCA, várias espécies podem compartilhar o CNPJ. Verifica-se o formato do CNPJ, sem certificar sua situação cadastral. A análise dos informes considera as classes marcadas para bolsa e não cria tickers. A cobertura de identidade não atesta pregão, preço nem elegibilidade.

| Cópia efetivamente testada | Resultado após filtros sobre a amostra de 28/12 | Disponibilidade antes do corte |
|---|---|---|
| CDA outubro e novembro, captura 29/12 | Em cada mês, 20/20 ações Top e 43/50 ML. No conjunto dos instrumentos, 3.318 e 3.592 códigos unívocos respectivamente | Ambas bloqueadas |
| FCA modificada em 27/12, captura 29/12 | 19/20 ações Top e 47/50 ML, 451 códigos unívocos no arquivo | Bloqueada |
| FCA modificada em 20/12, captura 23/12, SHA-256 `4fbe3bcc7d248df49162a1d30e9a9e08aead495bc59988b9fd8e1b2426d86e27` | 19/20 ações Top e 47/50 ML, 452 códigos unívocos no arquivo | Admissível apenas para cotejo de identidade |
| Informes de outubro e novembro, captura 28/12 às 08h23 de São Paulo | Em outubro 696/719 classes de bolsa unívocas, quatro com ISIN inválido ou ausente. Em novembro 693/714 unívocas, 21 ligadas aos dez ISINs compartilhados | Ambos bloqueados |

## Por que o canal importa

A [mudança da B3](https://www.b3.com.br/pt_br/noticias/dados-do-site-b3.htm) reuniu Dados Públicos e Boletim Diário e previu retirar a página antiga em 19/01/2026. A [descrição do BDI](https://clientes.b3.com.br/w/novo-boletim-de-mercados-b3-bd/bdi-automatizado) prevê PDF e CSV. Tanto o [Hub](https://b3.com.br/pt_br/dados/hub-de-dados-publicos/) como o [Boletim](https://www.b3.com.br/pt_br/market-data-e-indices/servicos-de-dados/market-data/consultas/boletim-diario/boletim-diario-do-mercado/) vedam coleta automatizada, inclusive sem fim comercial. Não executei download programático da B3 nem consultei rotas internas. Não confirmei licença aberta separada para os arquivos de cadastro de instrumentos ou de negociação. Exigir canal que autorize a ingestão e o uso público dos derivados antes de conectar. Custo, limites e disponibilidade de 28/12 por tal canal continuam indeterminados.

## Verificações reproduzíveis da CVM

GET direto, sem chave nem cobrança observada, HTTP 200 nos cinco ZIPs abaixo. CSV em Latin-1 separado por ponto e vírgula, campos de identidade como texto. Os objetos são mutáveis. Datas de modificação HTTP em UTC identificam a cópia consultada, sem certificar quando cada registro se tornou público.

| Objeto | Modificado em dezembro/2026 | SHA-256 do ZIP |
|---|---|---|
| [CDA outubro](https://dados.cvm.gov.br/dados/FI/DOC/CDA/DADOS/cda_fi_202610.zip) | 29, 04h10 | `c1be3579611320581b4f660f6511982d41c48c51faf9a35fc888267ec9f2e41a` |
| [CDA novembro](https://dados.cvm.gov.br/dados/FI/DOC/CDA/DADOS/cda_fi_202611.zip) | 29, 04h04 | `6fa7f5d79180adffbc5ed64a6eea4acb2d94e7a3258e3c7fc707f3d9a4d7797a` |
| [FCA 2026](https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/FCA/DADOS/fca_cia_aberta_2026.zip) | 27, 10h13 | `df4411fea5dcb55d945263f2c29a99adcccd7b774bd9822c190a590720fb6bd9` |
| [Informes FII 2026](https://dados.cvm.gov.br/dados/FII/DOC/INF_MENSAL/DADOS/inf_mensal_fii_2026.zip) | 26, 19h27 | `560adc15b4ac316057b70ec9200816fb4ffcc244004582e5ad9707fafd81c91d` |
| [IPE 2026](https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/IPE/DADOS/ipe_cia_aberta_2026.zip) | 27, 10h00 | `2a781c53c8e75c48474594c69a17626ea96c18800359794b70e5e2886b80aa9f` |

Para replicar, extrair separadamente os códigos de `acoes[].Ação`, `fiis[].FUNDOS` e `modelos_ml.ranking.{acoes,fiis}[].Ticker`. Agrupar as linhas de cada arquivo pelo código literal e contar identificadores distintos não nulos. Aceitar para a contagem abaixo somente códigos com exatamente um identificador. É um teste de correspondência textual, sem inferir validade temporal ou correção do cadastro.

| Arquivo e par de colunas | Ações Top | Ações ML | FIIs Top | FIIs ML |
|---|---:|---:|---:|---:|
| CDA BLC_4, CD_ATIVO → CD_ISIN, em cada mês | 20/20 | 43/50 | 0/20 | 0/50 |
| FCA valor_mobiliario, Codigo_Negociacao → CNPJ_Companhia | 19/20 | 49/50 | 0/20 | 0/50 |

- **[CDA](https://dados.cvm.gov.br/dataset/fi-doc-cda).** Outubro e novembro têm 156.834 e 149.736 posições no bloco 4, com 4.718 e 4.477 códigos distintos. CURY3 aponta para BRCURYACNOR3 nos dois. Em novembro, faltam AGXY3, BMIN4, DTCY3, GSHP3, MNDL3, TEKA3 e WHRL3 na amostra ML. A mesma identidade de VALE3 aparece com dois inícios de vigência. A posição mensal depende dos fundos declarantes e da confidencialidade. Dividir valor da posição por quantidade não produz o fechamento diário, e as compras e vendas do fundo não medem liquidez de mercado. O bloco 2 identifica cotas por CNPJ, sem ticker ou ISIN. Os dois ZIPs foram modificados **depois do corte** e só servem aqui para diagnóstico retrospectivo.
- **[FCA](https://dados.cvm.gov.br/dataset/cia_aberta-doc-fca).** 973 linhas e 509 códigos distintos. Faltam TGMA3 no Top e MBRF3 no ML. Para usar uma relação, cruzar documento, versão, recebimento e período de negociação. O FCA não fornece o ISIN nessa tabela.
- **[Informes mensais de FIIs](https://dados.cvm.gov.br/dataset/fii-doc-inf_mensal).** No CSV geral, referência 01/11/2026 e entrega anterior a 28/12, há 1.418 classes, 233 sem ISIN. Entre as 714 com Mercado_Negociacao_Bolsa igual a S, 714 códigos BR passam no dígito verificador ISIN, mas há apenas 703 distintos. Dez códigos apontam para múltiplos CNPJs. BR09XMCTF008 aparece em 41.219.028/0001-00 e 65.838.122/0001-05. BRBRCRCTF000 consta em 08.924.783/0001-01, versão 1 entregue em 15/12. A tabela não contém ticker. Não deduzir o ticker pelos caracteres do ISIN nem desempatar colisões pelo nome.
- **[IPE](https://dados.cvm.gov.br/dataset/cia_aberta-doc-ipe).** 45.512 registros, entrega máxima em 26/12. A busca sem distinguir caixa por `dividendo|juros sobre.*capital` em Assunto retorna 1.723 documentos. Há protocolo, versão, entrega e link. Faltam campos estruturados de direito, valor unitário e data ex. Conferir documento e retificações antes de registrar o evento. Ausência de anúncio não comprova rendimento zero.

Os quatro catálogos informaram ODbL pela API CKAN `/api/3/action/package_show?id=<identificador-do-conjunto>`. A [licença, seções 4.2 a 4.6](https://opendatacommons.org/licenses/odbl/1-0/) exige atribuição em uso público e impõe condições de compartilhamento e acesso a bases derivadas. Manter a origem CVM identificável e conferir direitos separados sobre documentos vinculados. Não foi aferida cota de requisições. Se o projeto incorporar essa conferência, arquivar cada versão com hash, instante de captura e data de divulgação, rejeitar colisões e manter pendente todo campo diário ausente. Nenhum dado foi incorporado ao ranking.
