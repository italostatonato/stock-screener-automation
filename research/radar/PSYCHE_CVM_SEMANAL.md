# Psyche 15 • atualização contábil semanal pela CVM

**Decisão recomendada** — manter o diagnóstico paralelo e a coleta original. Os ZIPs permitem atualizar qualidade e solidez para parte dos emissores e fundos. A composição de capital, o EBIT, o PL e o VPA ajudam no fator valor. Faltam cotação, unidade negociada, liquidez, ajustes de capital e uma fonte de proventos com cobertura demonstrada por instrumento. Nenhum registro ganhou os quatro fatores apenas com esses arquivos.

## Execução isolada

Na raiz, com o Python e as dependências do projeto, executar

```sh
python -m research.radar.psyche_cvm_semanal --dry-run --data 2026-12-28
python -m pytest -q tests/test_psyche_cvm_semanal.py
```

Para uma etapa separada de CI com OpenSSL no PATH e arquivo privado temporário

```sh
python -m research.radar.psyche_cvm_semanal --dry-run --data "$MINIMUM_DATE" --arquivo "$RUNNER_TEMP/cvm-brutos"
```

Sem `--data`, usa a data de São Paulo. Datas futuras são recusadas. Sem `--arquivo`, a coleta e a análise ocorrem em memória. O [diagnóstico](psyche_cvm_semanal.py) não usa o cache de pesquisa, credenciais, catálogo como substituto de conteúdo, consultas online ao Fundos.NET, cotações da B3 ou G20. Não grava painel, carteira ou site. O JSON em stdout contém métricas agregadas e metadados. Quando presente, `GITHUB_STEP_SUMMARY` recebe um resumo.

O [fluxo independente](../../.github/workflows/diagnostico_cvm.yml) roda após o Weekly quando há um par de envelopes da própria execução. Não se acopla à publicação. Um retry verde sem coleta pula o processamento. O teste do PR usa o último sinal salvo e não envia artefatos. O disparo manual do diagnóstico usa o mesmo sinal, sem disparar o Weekly. A rotina agendada ou manual conserva somente os envelopes CMS nos artefatos do Actions por 14 dias. Eles não substituem o backup privado permanente. O relatório agregado fica no resumo do job. Retorno zero indica execução completa da auditoria, inclusive com coberturas parciais. A saída mantém `publicavel=false` e `point_in_time=false`. Erros HTTP, ZIP inválido, ausência da competência necessária, falha do arquivo criptografado solicitado ou ausência de dados contábeis utilizáveis fazem a classe falhar. A outra classe ainda é testada e a saída do processo é 1. A validação do ZIP é distinta da validação dos CSVs e das rubricas. Não há substituição por semana anterior. Para reverter basta desativar a etapa paralela.

## Ensaio com corte em 28/12/2026

O teste foi executado **após** o corte, em 29/12 UTC. Os 12 downloads retornaram HTTP 200 e totalizaram 166.271.616 bytes. Foram validados nomes únicos no ZIP, tamanho, CRC, estrutura das tabelas e cruzamentos de conteúdo. A execução real levou cerca de 19 segundos sem arquivamento e 26 segundos com ele, neste ambiente. O relatório traz o SHA-256 e o instante de coleta de cada arquivo. URLs anuais e mensais da CVM são mutáveis. Uma nova execução pode produzir contagens diferentes.

| Contagem por CNPJ | Ações | FIIs |
|---|---:|---:|
| Universo de diagnóstico | 295 | 1.103 |
| Qualidade calculável | 259 | 352 |
| Solidez calculável | 234 | 1.084 |
| Ambas | 227 | 352 |
| Valor completo | 0 | 0 |
| DY de mercado completo | 0 | 0 |

Os zeros na tabela indicam **quantidade de registros com cobertura**. Nenhum provento ausente foi convertido em rendimento zero. Os universos incluem registros sem prova de negociação. Não são os ativos do lake, nem elegíveis após pisos, quartis ou score.

### Ações

Os arquivos de [FCA](https://dados.cvm.gov.br/dataset/cia_aberta-doc-fca) de 2025 e 2026 associaram 436 códigos a 328 emissores pelo último protocolo anterior ao corte. Consideraram-se ações ON e PN com setor informado, remanescentes após a exclusão financeira de [Psyche 15](PSYCHE_ACOES.md), uma observação por CNPJ. Dos 295 emissores, 267 apresentaram protocolo de 30/09, oito em versão superior à primeira. A data mais recente nesse conjunto foi 20/12. Havia quantidade integralizada positiva para os 267, sem comprovação de escala pelo CSV.

O [ITR](https://dados.cvm.gov.br/dataset/cia_aberta-doc-itr) de 2026 trazia 2.025 protocolos no ano e o [DFP](https://dados.cvm.gov.br/dataset/cia_aberta-doc-dfp) de 2025 trazia 767. Em 102 e 96, respectivamente, o leitor não encontrou conteúdo utilizável pelo conjunto de chaves CNPJ, competência e versão. O escopo consolidado tem preferência. A seleção exige o trimestre civil devido, descarta entrega no corte ou posterior e não troca um protocolo sem conteúdo pelo anterior.

O EBIT operacional foi identificável em 260 emissores. A [rotina contábil](acoes.py) converte reais e milhares, soma 3.03, 3.04.01 e 3.04.02 com sinal, combina DFP anterior com o acumulado da ITR menos o comparativo homólogo e requer escopos compatíveis. Qualidade divide EBIT por ativo menos fornecedores, caixa e aplicações. Solidez divide dívida líquida por PL atribuível ao controlador. Denominadores precisam ser positivos. Para obter EBIT/EV ainda faltam preço e capitalização reconciliada por instrumento. Cobertura de DY exige direitos por classe, valores brutos, datas-com e natureza das distribuições.

### FIIs

Foram lidos o [mensal](https://dados.cvm.gov.br/dataset/fii-doc-inf_mensal) de 2026, os [trimestrais](https://dados.cvm.gov.br/dataset/fii-doc-inf_trimestral) de 2025 e 2026 e os [protocolos de entrega](https://dados.cvm.gov.br/dataset/fi-doc-entrega) de cada competência da tabela. O mensal informa o início do mês. A comparação de prazos usa o fim do mês. As tabelas geral e detalhada são unidas por CNPJ, referência e versão, segregando ambiguidades.

| Competência | CNPJs | Versão acima de 1 | Dia conciliado com protocolo | Mediana de dias até entrega | Caixa reconciliado no trimestre |
|---|---:|---:|---:|---:|---:|
| Mensal 11/2026 | 1.418 | 18 | 1.412 | 14 | — |
| 4T25 | 1.228 | 119 | 1.221 | 44 | 546 |
| 1T26 | 1.246 | 107 | 1.224 | 45 | 574 |
| 2T26 | 1.321 | 75 | 1.308 | 44 | 606 |
| 3T26 | 1.376 | 44 | 1.365 | 43 | 640 |

Dos 1.418 registros de novembro, 270 não tinham ISIN aceito, 44 apresentavam ISIN repetido e um indicava FIAGRO pelo nome. Restaram 1.103 registros, dos quais 1.083 tinham VPA positivo. Solidez usa (ativo − PL) / ativo, com PL positivo e ativo pelo menos igual ao PL do mesmo informe. Qualidade usa o [caixa financeiro reconciliado](PSYCHE_FIIS.md) dos quatro trimestres consecutivos dividido pelo PL mensal. Requer o mesmo CNPJ e ISIN e encerramento civil confirmado. Um trimestre faltante ou incompatível impede a soma. O caixa é uma estimativa de recorrência sujeita às rubricas disponíveis.

Dos 352 com ambos os cálculos, **338** também apresentaram coincidência de datas com os cinco protocolos da CVM. A conferência exige mesmo CNPJ, tipo de documento e competência, sem conflito de tipo de fundo, subclasse ou múltiplos protocolos no último dia de entrega, e um único protocolo ativo coincidente com a última entrega anterior ao corte. O indicador de atividade é o da consulta atual. A versão vem do informe, nunca da ordem dos IDs. A coincidência de data não comprova identidade integral do anexo original. O DY patrimonial e o montante declarado no trimestre não fornecem o fluxo regular bruto por cota ajustada para o DY de mercado. O P/VP ainda exige cotação e ajuste do VPA à unidade vigente.

## Defasagem e preservação

**Atualização de 29/12.** O comando avulso deste ensaio mantém um pacote por classe. No [fluxo semanal em paralelo](PSYCHE_SOMBRA.md), os arquivos de FIIs são separados em lotes CMS independentes, os painéis privados são preservados e o FCA corrente com HTTP 404 resulta em cobertura parcial sinalizada. Os limites e tamanhos abaixo descrevem o ensaio original.

* O corte usa a competência devida até a véspera civil. Para exercícios sociais de ano civil, usa-se o horizonte de três meses para DFP nacional e de 45 dias para ITR, conforme a [Resolução CVM 80](https://conteudo.cvm.gov.br/legislacao/resolucoes/resol080.html). Para FIIs são 15 dias no mensal e 45 no trimestral, conforme o [Anexo III da Resolução CVM 175](https://conteudo.cvm.gov.br/legislacao/resolucoes/resol175.html). O diagnóstico mede cobertura dessa competência, inclusive quando já há entregas antecipadas da seguinte. Feriados, prorrogações, último pregão, calendário das obrigações, exceções de emissor e exercícios não civis exigem tratamento de produção. O piloto pode excluir provisoriamente informações legítimas.
* Nos sete dias anteriores ao corte, os arquivos lidos registravam sete entregas no FCA 2026, uma no ITR 2026 e seis no mensal de novembro. As mais recentes nesses três arquivos datavam de 23/12. As últimas datas dos trimestrais avaliados ficaram em 16 ou 17/12. O cabeçalho HTTP de modificação dos arquivos de companhias era de 27/12 e o dos informes de fundos, de 26/12. O arquivo de entregas de novembro já indicava 28/12. Essas datas representam eventos distintos. A ausência de registros posteriores não demonstra completude até a véspera. Reapresentações podem ter substituído originais. Ver o [índice de entregas](https://dados.cvm.gov.br/dataset/fi-doc-entrega).
* Com `--arquivo`, o destino deve ser externo ao checkout e separado da coleta V1. Cada classe conclui os downloads, verifica os hashes e os encaminha ao [RawArchive](../../src/raw_archive.py) antes de abrir os CSVs para seleção. O certificado público é [o mesmo do projeto](../../config-data/raw-archive-recipient.pem). Cada pacote contém os ZIPs integrais e `entrada-sem-score.json` com URL, nome original, nome interno, tamanho, hash e datas. Os nomes internos trocam sublinhados por hífens. O conteúdo original permanece byte a byte. Um erro posterior de layout pode deixar o pacote preservado para análise. Uma falha durante os downloads não salva um conjunto parcial daquela classe.
* A saída segue `<destino>/<data>/<run>-<tentativa>/{acoes,fiis}.zip.cms` em CI. Sem identificadores de CI, os diretórios usam identificadores aleatórios. No ensaio, os pacotes mediram cerca de 43,4 MB e 122,0 MB. Os arquivos de entrega incluem tabelas diárias sem uso no cálculo, preservadas para manter o original. Manter os pacotes em armazenamento privado fora do Git e do Pages. O script não faz upload. O diretório temporário do runner não assegura retenção entre execuções.
* Os testes sintéticos verificam o calendário, exclusão de informações futuras, falhas HTTP e de CRC, sequências trimestrais, divergências de ISIN e protocolos, isolamento de classes e proibição de sobrescrita. O teste de criptografia exige OpenSSL e usa chaves descartáveis para conferir o conteúdo de cada ZIP após decifrá-lo. O teste real usa somente o certificado público e não demanda acesso à chave privada da coleta.
