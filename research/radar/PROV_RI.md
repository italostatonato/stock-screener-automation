# Ações · conferir proventos na CVM e nos emissores

**A CVM e os emissores permitem validar parcelas individuais e recuperar parte das revisões.** Para testar a carteira de 18/05/2020 precisamos retroceder a maio de 2019. A categoria específica do índice IPE só apareceu em outubro de 2022 no acervo examinado. A pesquisa de fatos relevantes e avisos de cada companhia continua necessária para os anos anteriores e para os casos ausentes. [Efeito no DY e no ranking](PROVENTOS.md).

## Relatório Proventos no IPE

Li os ZIPs anuais de 2019 a 2026 de [informações periódicas e eventuais da CVM](https://dados.cvm.gov.br/dataset/cia_aberta-doc-ipe). Entre 364.424 registros com entrega desde 01/05/2019, o filtro exato de categoria retornou 3.594 registros. O primeiro é de 07/10/2022. Há 242, 854, 903, 907 e 688 nos anos de 2022 a 2026 respectivamente, com no máximo 250 CNPJs por ano. A última entrega observada nessa categoria foi em 18/12/2026. O ano final está incompleto. Outras categorias podem conter anúncios relevantes.

O campo `Assunto` veio vazio nos 3.594. O valor por espécie está no anexo. Há 1.391 versões superiores a 1, 2.660 entregas posteriores à referência, cinco referências futuras e uma fora do intervalo do leitor de datas, `2925-11-06`. O índice local preserva o texto original. As contagens podem se sobrepor. Prender uma revisão à data de referência antecipa informações. É preciso recuperar a versão anterior, a data de conhecimento público de cada uma e o motivo da alteração. [Contagem por ano e SHA-256 dos ZIPs](resultados/prov_ri_ipe.csv).

Em três PDFs originais identifiquei o ISIN e conferi data-com, pagamento e valor bruto com onze casas decimais. A chave mantém a multiplicidade de parcelas. O teste de PDF não exige igualdade de rótulo fiscal.

| Documento original | Referência, envio, entrega | Linhas iguais no G20 |
|---|---|---:|
| [Petrobras, protocolo 1034359, v3](https://www.rad.cvm.gov.br/ENET/frmDownloadDocumento.aspx?Tela=ext&descTipo=IPE&CodigoInstituicao=1&numProtocolo=1034359&numSequencia=559089&numVersao=3) | 03, 18 e 21/11/2022 | PETR3 4/4 e PETR4 4/4 |
| [Vale, protocolo 1338441, v1](https://www.rad.cvm.gov.br/ENET/frmDownloadDocumento.aspx?Tela=ext&descTipo=IPE&CodigoInstituicao=1&numProtocolo=1338441&numSequencia=863167&numVersao=1) | 19, 19 e 24/02/2025 | VALE3 1/1 |
| [Petrobras, protocolo 1593020, v1](https://www.rad.cvm.gov.br/ENET/frmDownloadDocumento.aspx?Tela=ext&descTipo=IPE&CodigoInstituicao=1&numProtocolo=1593020&numSequencia=1117726&numVersao=1) | 23, 23 e 24/11/2026 | PETR3 1/1 e PETR4 1/1 |

As 11 coincidências confirmam esses documentos. São dois emissores escolhidos intencionalmente. O leitor restringe-se aos dois leiautes e três ISINs da amostra, exige pagamento à vista, data explícita e versão coerente. [URLs, hashes e contagens por ticker](resultados/prov_ri_enet.csv).

## Conferência independente no RI

A planilha do [RI da Petrobras](https://www.investidorpetrobras.com.br/acoes-dividendos-e-dividas/dividendos-e-jcp/) contém 95 linhas ON e 92 PN, com datas-base de 26/12/2008 a 21/12/2026. Foram lidas 67 parcelas de cada classe desde 01/05/2019. O G20 coincide em **56/67 ON e 55/67 PN** por classe, datas de direito e pagamento, bruto e tipo. Retirar o tipo da chave não recuperou pares adicionais. Uma diferença pode envolver arredondamento, pagamento ausente ou revisão. A chave não atribui automaticamente o erro a uma fonte. Desde 07/10/2022, 16 das 20 datas distintas de anúncio aparecem como referência da categoria no IPE. [Auditoria da planilha](resultados/prov_ri_cotejo.csv).

Usei os preços dos próprios snapshots para separar a escolha da janela do preço. Para cada um dos 25 cortes do Fundamentus por papel, somei o bruto ou líquido da planilha, com anúncio anterior ao corte e data escolhida nos 12 meses anteriores. Dividi pelo preço observado e arredondei a razão a quatro casas. Nenhuma combinação reproduziu o DY exatamente em algum desses cortes. A menor divergência média foi a da data-base com bruto.

| Janela | PETR3 bruto / líquido, p.p. de erro absoluto médio | PETR4 bruto / líquido, p.p. |
|---|---:|---:|
| Anúncio | 0,4244 / 0,9768 | 0,4808 / 1,0920 |
| Data-base | **0,0508** / 0,8916 | **0,0564** / 0,9944 |
| Pagamento | 1,3884 / 2,0548 | 1,5520 / 2,2968 |

[Resultados em fração](resultados/prov_ri_petro.csv). A planilha representa o estado atual do RI. O horário e o valor conhecido em cada semana não são provados pelo anúncio. No caso da TIMP3, o [aviso inicial de 2019](https://www.sec.gov/Archives/edgar/data/1066116/000129618219000039/tsunotice.htm) e o [aviso de pagamento](https://www.sec.gov/Archives/edgar/data/1066116/000129281419003329/tim20191004_6k.htm) documentam uma redução de R$ 0,000012243 por ação por mudança nas ações em tesouraria. A quantia final foi R$ 0,152419292. Conservar os dois valores e as respectivas datas.

## Reprodução local

O [script](prov_ri.py) depende dos ZIPs IPE de [acoes.py](acoes.py), do ZIP G20 e dos snapshots do projeto. Para o teste dos PDFs, obter os três documentos acima em `.radar-cache/prov-ri/<protocolo>.pdf`. A consulta pontual da planilha é opcional, em memória. Respeitar os [termos do RI](https://www.investidorpetrobras.com.br/politicas-e-termos-de-uso/). Não redistribuir a planilha. Nenhuma etapa requer chave. A disponibilidade dos links e dos leiautes pode mudar.

```powershell
python -m research.radar.prov_ri
python -m pip install --target .radar-cache/proventos/pdf-lib pypdf==7.4.2
$env:PYTHONPATH = '.radar-cache/proventos/pdf-lib'
python -m research.radar.prov_ri --pdf --petro
```

A primeira chamada só indexa os arquivos locais. A segunda execução do módulo aceita qualquer uma das opções isoladamente. Conferir os hashes antes de comparar resultados com os deste relatório. Não há coletor de PDFs em massa, autorização comprovada de publicação dos anexos ou garantia de limite de requisições. Os resultados versionados contêm as estatísticas e as referências documentais.
