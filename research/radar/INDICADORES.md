# Quais indicadores permitem ampliar a série?

**Atualização.** Este documento mede o painel antes do cruzamento de eventos por instrumento. O [piloto de proventos](PROVENTOS.md) testa o DY nos dois intervalos propostos e nas semanas anteriores, com as lacunas, a paridade e a recomendação atualizadas.

**Pergunta da revisão.** O Top 20 pode mudar. Medimos a presença de cada insumo na semana, mesmo que o ticker, o valor ou a posição difiram do histórico do site. Os [critérios de paridade](CRITERIOS.md) continuam úteis para afirmar que uma série é idêntica à anterior. A viabilidade de uma série recalculada depende de conceitos documentados, disponibilidade na época, cobertura e direitos de uso. A igualdade de posições ficou fora deste teste.

| Classe | Evidência de escala para a revisão | Limite |
|---|---|---|
| Ações | **345 segundas de 18/05/2020 a 21/12/2026** com 37 a 115 emissores por semana, mediana de 81, tendo os seis fatores calculáveis, preço e capitalização e passando todos os pisos verificáveis | Falta DY de 12 meses por papel em escala. O filtro exige mais de 2%. O total é anterior ao teste de DY e à deduplicação do seletor |
| FIIs com estimativa de rendimento sobre preço | **462 segundas de 19/02/2018 a 21/12/2026** com 37 a 152 elegíveis, mediana de 102. O Top 20 tinha os cinco fatores em todas elas | Estimativas de DY e retorno, sem histórico contratual suficiente de taxas |
| FIIs com rendimento patrimonial | **467 segundas de 15/01/2018 a 21/12/2026** com 33 a 162 elegíveis, mediana de 107, vinte posições com cinco fatores em todas elas | Outra definição de rendimento. Mesmo limite das taxas |

As datas são os primeiros cortes de segunda-feira da amostra com ao menos vinte emissores ou fundos nessas condições, com continuidade até o fim. São limites experimentais dos arquivos examinados. Os cortes incluem feriados, sempre com o último pregão observado estritamente anterior. Nenhum desses resultados avalia retorno futuro ou garante o universo completo.

## Ações

Em [469 segundas desde 01/01/2018](resultados/semanas_acoes.csv), a junção de cadastro e pregão anterior produziu **106.536 pares de ticker e semana**. Os números a seguir medem preenchimento nessa interseção. Um ativo pode aparecer em várias semanas. Empresas sem código vinculável ou sem negócio na sessão não integram o denominador.

| Indicador da nota | Pares com número | Cobertura | O que há no acervo |
|---|---:|---:|---|
| Volume financeiro médio | 106.536 | 100% | Negócios, média de dois meses como na fonte atual, apesar da coluna histórica mencionar três |
| Margem líquida | 88.601 | 83,17% | Lucro e receita de 12 meses para as demonstrações padronizadas reconhecidas |
| ROE / RPL | 90.097 | 84,57% | Resultado atribuível e patrimônio de fechamento |
| ROIC / ROInvC | 90.090 | 84,56% | Estimativa de EBIT e capital empregado. As rubricas e a definição do capital importam |
| P/VPA | 75.041 | 70,44% | Preço, PL e quantidade declarada, com restrições de escala, classes e units |
| EV/EBITDA | 71.246 | 66,88% | Estimativa de valor da firma, EBIT e depreciação. Há exceções setoriais |
| Dividend yield de 12 meses | 0 no painel amplo | — | A [amostra de quatro papéis](ACOES.md) é independente. Faltam dividendos e JCP por papel, datas e ajustes de capital para o conjunto |

O **valor de mercado** é filtro adicional, com 75.041 valores estimados. A ação precisa também de preço, ticker e identificação do emissor. Os seis fatores e a capitalização coexistem em 69.997 pares. Em 11/05/2020, 21 papéis tinham esses dados e passavam pelos demais pisos, mas representavam só 18 CNPJs. Em 18/05 eram 41 papéis de 37 CNPJs. O CNPJ serve para medir capacidade, enquanto a deduplicação do [seletor](../../src/filters.py) usa a chave de empresa da fonte. Em 21/12/2026, dos 295 papéis pareados, 257 tinham os seis fatores e 113 de 105 emissores passavam nos outros pisos. Não há como concluir que vinte passariam pelo DY.

## FIIs

Em [529 segundas desde 07/11/2016](resultados/semanas_fiis.csv), foram **104.488 pares de fundo e semana** com vínculo entre o informe e a sessão pelo ISIN. O teste usa o regime de informes de FIIs, sem concatenar janelas de FIAGRO ou usar a composição atual.

| Indicador da nota | Pares com número | O que há no acervo |
|---|---:|---|
| Patrimônio líquido | 104.488 | Informe mensal |
| P/VP | 104.484 | Preço do pregão anterior dividido pelo VPA do último informe disponível |
| Liquidez diária | 104.488 | Média nos dias negociados em 120 dias corridos. Janela adotada para o teste |
| DY médio mensal de 12 meses | 80.118 patrimoniais ou 66.779 estimados sobre preço | Doze meses seguidos por CNPJ e ISIN. A variante de preço requer também o VPA anterior e os fechamentos mensais |
| Rentabilidade do período | 104.488 mensais da CVM ou 92.690 estimadas sobre preço | Retorno efetivo do informe ou variação dos fechamentos com o rendimento estimado |
| Taxa de administração | 44.978 candidatos em texto, 43,05% | Extração de percentual simples sem comprovar base, faixas e vigência. Nenhum foi promovido a taxa contratual |
| Taxa de performance | Sem série contratual validada | Precisamos de regulamento da época, referência e gatilhos. A despesa contábil não informa a alíquota |

O DY patrimonial divide rendimento por valor patrimonial. Na estimativa sobre preço, multiplica-se o DY patrimonial pelo VPA anterior e divide-se pelo fechamento mensal. O [caso de SPTW11](FIIS.md) evidencia o risco de incluir amortização. A rentabilidade de mercado estimada é a razão dos fechamentos vezes um mais o DY estimado, menos um. O percentual mensal médio deve superar 0,3%. Em 23/03/2020, dos 155 fundos pareados, 70 passaram no cenário patrimonial e 67 no de preço. Em 21/12/2026 foram 114 e 112 de 269.

O [score](../../src/scorer.py) mantém sete pesos de 1/7. Ambas as taxas recebem o tratamento padrão de ausente, com 50 pontos em cada fator para todos. Elas deixam de diferenciar os fundos e comprimem a dispersão das notas. Ausência de informação não representa taxa de 0%. As colunas com nomes originais do CSV de fundos descrevem o cenário patrimonial. O sufixo `preco_estimado` distingue o cenário de mercado. Os campos `top_cinco` contam quantos integrantes do Top 20 têm os cinco fatores disponíveis naquele cenário.

## Consequência para a revisão

1. Priorizar o histórico de proventos e eventos por instrumento. Ele atende o DY das ações e ajuda a substituir as estimativas de DY e rentabilidade dos FIIs. Preservar datas de anúncio, ex e pagamento, JCP, amortizações e fatores de ajuste.
2. Para os fundos, recuperar taxas vigentes ou decidir explicitamente na revisão como tratar sua ausência em toda a série. Para ações, auditar quantidade de ações, unidades, capitalização e contas por setor, especialmente antes de 2020. As fórmulas precisam valer também nas coletas futuras.
3. Testar primeiro o intervalo comum a partir de **18/05/2020** quando o DY estiver disponível. Para FIIs vale explorar separadamente a janela de 2018 em diante. Caso mudem conceitos, versionar e recalcular todas as semanas com a versão aprovada. Preservar as capturas originais. A medição de retorno para o MBA exige ainda preços ajustados, baixas, custos e uma amostra de avaliação independente.

### Reprodução

Após preparar os [arquivos locais](OPERACAO.md), executar `python -m research.radar.disponibilidade` na raiz. O [programa](disponibilidade.py) só lê arquivos locais, mantém as bases detalhadas em `.radar-cache/disponibilidade` e grava os dois CSVs agregados. Usa [DFP](https://dados.cvm.gov.br/dataset/cia_aberta-doc-dfp), [ITR](https://dados.cvm.gov.br/dataset/cia_aberta-doc-itr), [FCA](https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/FCA/DADOS/), [informes de FIIs](https://dados.cvm.gov.br/dataset/fii-doc-inf_mensal) e [mercado offline](B3.md). Exige entrega anterior ao corte, respeita as versões encontradas e as competências encerradas. Reapresentações ausentes dos arquivos de origem e falhas de identificação ainda limitam a reconstrução. Nenhum serviço semanal, gráfico ou publicação foi alterado.
