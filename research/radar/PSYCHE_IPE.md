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
- Os três testes passaram, cobrindo a fronteira do sinal, versão alta sob rótulo de apresentação, menção sem relatório, entrega ausente e período vazio. A função `audit(inicio, sinal)` recebe datas civis e devolve agregados. Mesmo sem documentos mantém `completo_por_isin=false`, `dy_verificado=null` e `publicavel=false`.

## Três PDFs originais com HTTP 200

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
