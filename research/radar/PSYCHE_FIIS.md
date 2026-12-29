# FIIs antes dos quartis

**Simulação retrospectiva de 03/01/2022 a 21/12/2026.** O [gerador local](psyche_fiis.py) conserva os 69.076 candidatos das 260 segundas do painel de [lacunas](LACUNAS.md). São 509 códigos, 499 ISINs e 477 CNPJs. O painel começa no universo que foi possível cruzar entre negociação e informes. Não mede a cobertura de todos os fundos existentes.

## Resultado

13.149 pares de data e ativo têm os quatro indicadores e passam pelos controles de qualidade. Há 4.681 linhas de 28 códigos com FIAGRO ou Cadeias Produtivas no nome contemporâneo. O painel conserva essas linhas com motivo `fiagro` e as exclui da classe de FIIs. Uma classificação histórica mais completa requer cadastro válido em cada data. O nome e o setor vêm do informe mensal. As 564 ausências de setor permanecem nulas.

As contagens abaixo verificam a entrada do classificador com preço e DY positivos, liquidez acima de R$ 100 mil e PL acima de R$ 50 milhões. Não se aplicou ajuste para atingir 15 posições.

| Controle | DY principal | DY estrito |
|---|---:|---:|
| Pares válidos após os pisos | 9.082 | 8.383 |
| CNPJs distintos após os pisos | 130 | 119 |
| Mínimo e máximo por semana | 9 a 61 | 4 a 61 |
| Semanas com menos de 15 | 16 | 20 |
| Candidatos em 21/12/2026 após os pisos e antes dos cortes por quartil | 56 | 4 |

Após os pisos principais, nenhuma semana tem CNPJ repetido. A partir de **16/05/2022** todas as semanas têm ao menos 15 candidatos nesse cenário. Esse resultado só demonstra capacidade de preencher posições. A defasagem do arquivo de eventos torna o fim da série especialmente sensível. Dos 9.082 pares, 132 dependem de estabilidade aparente após a última atualização do arquivo.

## Como reproduzir

Execute na raiz, com as dependências do Radar e os insumos locais já arquivados.

```sh
python -m research.radar.psyche_fiis
python -m pytest -q tests/test_psyche_fiis.py
```

O processo não acessa a rede. Requer `.radar-cache/lacunas/fiis.parquet`, `.radar-cache/b3/prices.parquet`, os ZIPs mensais e trimestrais de 2020 a 2026 em `.radar-cache/fiis/` e `.radar-cache/proventos/g20.zip`. Verifica os [hashes CVM](resultados/fiis_arquivos.csv) e o [manifesto de proventos](resultados/proventos_manifesto.json). A única saída é `.radar-cache/psyche15/fiis.parquet`. O arquivo contém dados por ativo para pesquisa local. Não integrar ao Pages nem ao histórico observado.

Os 13 testes unitários passaram. Uma segunda execução integral, comparada ao Parquet em memória com `assert_frame_equal(check_exact=True)`, reproduziu todas as linhas e colunas. Também foram conferidos preços e entregas anteriores ao sinal e quatro trimestres válidos em cada linha sem impedimento.

## Corte e identificação

- `data` é a segunda-feira D em ISO. `pregao` é a última sessão anterior a D no calendário local. O processo falha se algum preço vier de outra sessão. `id` é o CNPJ de 14 dígitos do informe da época. `ticker` e `isin` são os códigos da negociação naquela data.
- `referencia`, `entrega` e `versao` identificam o [mensal CVM](https://dados.cvm.gov.br/dados/FII/DOC/INF_MENSAL/DADOS/). A competência mensal é representada pelo primeiro dia do mês. O painel de entrada já exige mês encerrado e entrega anterior a D. O gerador reconfere PL e VPA e recupera o ativo total do mesmo documento. Um complemento ambíguo não pode fornecer o saldo.
- Nos [trimestrais CVM](https://dados.cvm.gov.br/dados/FII/DOC/INF_TRIMESTRAL/DADOS/), cada versão tem efeito do dia seguinte à entrega até a data da apresentação seguinte, inclusive. A última entrega anterior a D prevalece, com desempate pela versão. A competência é o fim civil do trimestre. O encerramento declarado deve coincidir com esse dia ou o último pregão do trimestre. O vínculo usa CNPJ. Um ISIN declarado em conflito invalida a janela, salvo a continuidade NCHB/FYTO documentada abaixo. A ausência de ISIN não elimina uma demonstração inequívoca do mesmo CNPJ.
- `referencia_tri` é o trimestre mais recente, `entrega_tri` a data de entrega mais tardia dos documentos da janela. `entregas_tri` e `versoes_tri` seguem a ordem do trimestre mais recente ao mais antigo. Os quatro trimestres devem ser consecutivos. Se falta um ou se o caixa de um deles não fecha, não se busca outro mais antigo para preencher.
- Os limites nominais de 15 dias após o mês e 45 após o trimestre constam do [art. 39 da ICVM 472](https://conteudo.cvm.gov.br/export/sites/cvm/legislacao/instrucoes/anexos/400/inst472consolid.pdf#page=33) e do [art. 36 do Anexo III da RCVM 175](https://conteudo.cvm.gov.br/export/sites/cvm/legislacao/resolucoes/anexos/100/resol175consolid.pdf#page=185). A regra operacional considera a competência anterior vencida quando já houve pregão em ou após o prazo da seguinte, antes de D. Com vencimento no sábado 15/03/2025, o fechamento de sexta 14/03 não obriga usar o informe de fevereiro na segunda 17/03. A prorrogação em dias sem expediente consta do [art. 66 da Lei 9.784](https://www.planalto.gov.br/ccivil_03/leis/l9784.htm). O calendário de bolsa é aproximação do expediente da CVM e não contempla dispensas excepcionais. O prazo jamais autoriza antecipar a entrega efetiva.

As bases consolidadas podem guardar apenas uma versão posterior. Uma versão antiga já indisponível não é restaurada pelo prazo. O controle reduz o uso de informação futura, mas não comprova o conjunto exato de informações que os investidores conheciam na época.

## Indicadores em frações

| Coluna | Cálculo e limites |
|---|---|
| `preco`, `liquidez`, `tamanho` | Último fechamento em reais, média diária de volume financeiro em reais nos 120 dias civis da base de negociação, PL em reais no informe mensal. Ver [negociação e calendário](B3.md). |
| `valor` | Preço dividido pelo VPA do mensal, com VPA convertido à unidade vigente no pregão do preço. O fator usa como origem o último pregão da competência. |
| `solidez` | (Ativo total − PL) / ativo total, com ambos os saldos do mesmo informe. Menor indica menor participação de passivos. Não mede apenas dívida onerosa. Ativo não positivo ou inferior ao PL impede seleção. |
| `qualidade` | Soma dos quatro resultados financeiros recorrentes identificados, em reais, dividida pelo PL mensal positivo mais recente. Pode ser negativa. É uma estimativa de geração de caixa, sujeita à composição do patrimônio e das despesas. |
| `dy` | Soma dos rendimentos brutos classificados como regulares por cota, convertidos para a unidade atual e divididos pelo preço anterior a D. Não é média de taxas mensais. |
| `dy_estrito` | Mesmo cálculo, exigindo adicionalmente correspondência de ISIN e CNPJ no arquivo de eventos e atualização até o último pregão. Permanece retrospectivo. |

### Caixa trimestral

Usam-se somente as linhas com sufixo `_Financeiro` em `resultado_contabil_financeiro`, com o sinal informado. A estimativa soma aluguéis, manutenção de imóveis, juros de títulos e valores mobiliários, juros de aplicações e o subtotal geral de receitas e despesas do fundo. Esse último inclui taxas e custos e pode carregar movimentos ocasionais que o formulário não separa.

1. Conciliar o subtotal dos investimentos com estoques, imóveis de renda e TVM. Conciliar o resultado trimestral com investimentos, recursos líquidos, derivativos e despesas gerais. Na ausência de linha explícita de derivativos, a segunda igualdade precisa fechar pelos demais subtotais. A tolerância absoluta é R$ 0,01.
2. Para imóveis de renda, TVM e recursos líquidos, extrair o componente recorrente declarado. Se faltar um componente, admitir apenas o subtotal menos **todas** as exclusões explicitamente quantificadas. Quando ambos os lados são completos, exigir que a soma confira com o subtotal. Um branco em cada lado impede identificar o componente e não vira zero.
3. Excluir o resultado de estoques, vendas e respectivos custos, ajustes a valor justo, vendas de TVM e aplicações, demais receitas e despesas específicas desses grupos e derivativos. Não usar `Rendimentos_Declarados` como caixa gerado. A composição conservadora pode subestimar fundos que registram rendimentos de outros fundos em rubricas genéricas.

Entre os 13.149 pares sem impedimento, 12.897 têm quatro trimestres com componentes recorrentes diretamente preenchidos. Em 252 foi possível identificar pelo menos um subtotal por diferença. As colunas `trimestres`, `trimestres_validos`, `trimestres_diretos`, `caixa_4t` e `motivo_tri` permitem repetir esse diagnóstico. Em todo o universo há 31.281 janelas sem caixa identificável ou reconciliado e 8.960 com trimestre vencido. O diagnóstico por indicador pode se sobrepor a outra causa de exclusão.

### Rendimentos e direitos

O [G20 na revisão arquivada](https://github.com/iorb07-ica/g20-dados/tree/3cc81410b036e1f8ae5420eecf5521eedbd767a4), os [avisos locais](complementos.py) e as [evidências de capital](retornos.py) alimentam uma janela de data-com de D menos doze meses, inclusive, a D, exclusive. Não há frequência mínima mensal. Para cada parcela, divide-se o valor bruto pelo produto dos fatores com data-com igual ou posterior à da parcela e anterior ao fechamento utilizado. Assim, no próprio dia com, a cota ainda está na unidade antiga.

- A natureza `REND` é aproximação de recorrência. Na revisão lida, os registros de fundos discriminam `REND` e `AMORT`, sem classificar todos os rendimentos extraordinários. Excluem-se amortizações e especiais identificáveis. Parcela de natureza incerta, valor inválido, aprovação em D ou posterior, pagamento anterior ao direito ou duplicidade de rendimentos no dia bloqueiam o DY. A retificação de BTWR11 de junho de 2026 continua segregada até 13/07. O arquivo não comprova a data de divulgação de todos os avisos.
- A revisão de RDLI11 encontrou distribuição ligada à venda de imóvel no [relatório de dezembro de 2025](https://fnet.bmfbovespa.com.br/fnet/publico/exibirDocumento?id=1086698). Foram excluídas as parcelas com data-com em 12/12/2025 e 15/01/2026. As de fevereiro e março ficaram em quarentena diante da [monetização dos ativos](https://fnet.bmfbovespa.com.br/fnet/publico/exibirDocumento?id=1402410). Em CYLD11, a [suspensão de amortização](https://fnet.bmfbovespa.com.br/fnet/publico/exibirDocumento?id=1181495) impede tratar a distribuição de 18/05/2026 como recorrente sem outra prova. Estas revisões manuais são posteriores e não demonstram conhecimento à época.
- Para NCHB11, o [desdobramento de 1 para 9](https://fnet.bmfbovespa.com.br/fnet/publico/exibirDocumento?id=608390) vale a partir de 19/01/2024. A marca ERB do desdobramento conservou a letra R do pregão anterior. O [comunicado de alteração de código](https://fnet.bmfbovespa.com.br/fnet/publico/exibirDocumento?id=854757) confirma FYTO11 em 17/03/2025. A data de 22/01/2024 usa fator 9 para o VPA anterior, P/VP de 0,918811 e DY de 0,137507. O histórico de negociação continua no código e ISIN próprios de cada época.
- Sem correspondência exata de CNPJ e ISIN no G20, cada data-com de rendimento exige confirmação pelo sinal de direito no pregão seguinte do mesmo instrumento. Sinais sem evento, descontinuidades de capital sem fator confiável e histórico de negociação iniciado dentro da janela são segregados. Uma atualização anterior ao último pregão só passa no cenário ampliado se a série de sessões desde a atualização estiver completa, com ao menos duas observações e código de distribuição inalterado. Não há visibilidade do possível evento ex no pregão seguinte ao preço.
- Sem parcela válida, o DY fica nulo. Uma declaração de ausência de distribuição só poderia fundamentar zero com janela integralmente coberta, documento entregue antes de D e sem conflito. Há 154 correspondências posteriores com os [documentos auditados](zeros_fiis.py) e nenhum zero utilizável na data. `documento_zero` e `entrega_zero` são diagnósticos posteriores. Um DY patrimonial zerado isoladamente não comprova ausência de numerário.

## Uso e limites

Filtrar `motivo == ""` antes de aplicar os pisos. O primeiro motivo de impedimento prevalece. Consultar também `motivo_dy`, `motivo_tri`, `mensal_vencido` e `fiagro`. O cenário estrito exige ainda `dy_estrito` válido e positivo. Os campos `origem_dy`, `inicio_dy`, `atualizacao_g20`, `defasado_g20`, `estavel_pos_g20`, `vinculo_estrito` e as contagens de eventos permitem investigar diferenças entre cenários.

Para produção, priorizar arquivo de originais e reapresentações por protocolo, hora e versão, calendário de expediente efetivo, confirmação dos avisos por ISIN e CNPJ, tipo de distribuição e revisão de operações de capital. Manter os brutos protegidos e revisar direitos de uso antes de qualquer divulgação. A atualização deve falhar quando os insumos perderem validade. O experimento não altera coleta, filtros, histórico oficial ou site.
