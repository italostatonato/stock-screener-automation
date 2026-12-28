# O que falta para automatizar a Psyche 15

**Manter a coleta atual e bloquear sua conversão automática em coleta V2.** Os universos do lake permitem verificar cobertura e comparar preços e alguns indicadores. Não fornecem o vínculo entre emissor e instrumento, as versões dos informes ou os eventos necessários para validar o DY. Nos FIIs, faltam também os saldos que permitem calcular qualidade e solidez.

## Execução semanal

O [diagnóstico](../../scripts/psyche15_readiness.py) lê somente os universos da partição mais recente com `--weekly`. Não faz requisições de rede, não abre o arquivo bruto criptografado, não exige cache de pesquisa e não altera o lake, a seleção V1 ou os arquivos do site. Executar na raiz depois do healthcheck, com a mesma data mínima usada no fluxo de coleta.

```sh
python scripts/psyche15_readiness.py --weekly --minimum-date "$MINIMUM_DATE" --json "$RUNNER_TEMP/psyche15-readiness.json"
```

Usar um passo separado com `continue-on-error: true`. O relatório agregado pode ficar no diretório temporário. O resumo também é acrescentado a `GITHUB_STEP_SUMMARY` quando essa variável existe. Um retorno 0 significa que a auditoria rodou. O relatório sempre mantém `pronto=false` e `publicavel=false`. O diagnóstico não libera produção, nem mesmo se um fornecedor acrescentar colunas com nomes iguais.

Partição ausente ou anterior à data mínima, falha de integridade, universo vazio ou incompleto e erro de leitura do comparativo solicitado resultam em diagnóstico incompleto e retorno 1. O script não tenta outra semana quando a mais recente falha. Uma classe íntegra continua no relatório se a outra falhar. A saída JSON opcional deve ficar fora de `data/` e `docs/`. Sem `--json` só há resumo.

Para reproduzir a auditoria de todas as coletas e o confronto local opcional, use os comandos abaixo. No Windows, substitua o destino temporário por um caminho de trabalho fora do repositório, ou use a pasta ignorada conforme o exemplo.

```sh
python scripts/psyche15_readiness.py
python scripts/psyche15_readiness.py --compare .radar-cache/psyche15 --json .radar-cache/psyche15/prontidao.json
python -m pytest -q tests/test_psyche15_readiness.py
```

O modo comparativo prioriza `auditoria/pre_score_{classe}.parquet`, admite o diretório `auditoria` diretamente ou os painéis `acoes.parquet` e `fiis.parquet`. Registra o SHA-256 da entrada e exige correspondência quando há `hashes.json` ao lado do arquivo. O modo semanal sem essa opção funciona em um checkout limpo.

## Acervo real

Foram conferidos os hashes, as dimensões e as datas nos manifestos das **23 partições de 31/08 a 28/12/2026**, duas tabelas por partição. Os arquivos [de 28/12](../../data/lake/snapshots/2026-12-28/manifest.json) têm 958 linhas de ações e 557 de fundos. Os resultados abaixo contam pares de ativo e coleta.

O script lê `acoes_universe.parquet` e `fii_universe.parquet`. Inclui eliminados, sem filtrar por `Status`, `Score` ou carteira. Esse universo já passou pela normalização, pela filtragem de códigos e preços da fonte de ações e pela possível deduplicação de ticker da [seleção](../../src/filters.py). O arquivo não permite medir omissões da página bruta.

| Medida nas 23 coletas | Ações | FIIs |
|---|---:|---:|
| Linhas antes dos filtros do diagnóstico | 22.005 | 12.675 |
| Códigos distintos | 960 | 565 |
| Linhas sem código válido ou com chave ambígua | 0 | 0 |
| Preço positivo e pisos nominais de liquidez e porte | 4.774 | 5.051 |
| Acima dos mesmos pisos e DY nominal positivo | 3.851 | 4.398 |
| Acima dos pisos nominais apenas em 28/12 | 209 | 213 |

Os pisos de [Psyche 15](../../src/psyche15.py) são estritos. Liquidez acima de R$ 500 mil e porte acima de R$ 200 milhões nas ações, R$ 100 mil e R$ 50 milhões nos FIIs. Aqui usam-se as colunas de mesmo tema na V1 para dimensionar o trabalho. **Essas contagens não são elegíveis V2.** O DY nominal de fundos é o acumulado de doze meses do fornecedor. A média mensal da V1 usa outra unidade e é auditada à parte.

### Campos disponíveis e limites

`Data_Execucao` e o código de negociação podem ser renomeados para a chave da data e ticker. Em todas as linhas de ações a coluna `Empresa` repete o ticker. Para ambas as classes faltam sete correspondentes no contrato V2, a saber, `id`, `isin`, `referencia`, `entrega`, `versao`, `origem_dy` e `motivo`. A data da coleta não identifica a competência ou a publicação de uma demonstração. O motivo de exclusão da regra antiga não vale para a nova.

| Campo V2 | Dado da V1 | Nulos ou inválidos | Zeros | Diferença que precisa ser resolvida |
|---|---|---:|---:|---|
| Ações • preço | Preço | 0 | 0 | Fixar o último pregão anterior ao sinal e a unidade negociada. |
| Ações • liquidez | Volume Diário Médio (3 meses) | 0 | 13.020 | O [adaptador Fundamentus](../../src/scraper.py) usa `Liq.2meses`. O [painel de pesquisa](disponibilidade.py) também usa `volume_2m`. Confirmar sessões e tratamento de dias sem negócio. |
| Ações • porte | Market Cap Empresa | 0 | 1.467 | V1 multiplica P/VP por PL. V2 usa quantidade integralizada, escala e eventos de capital. |
| Ações • valor | EV/EBIT | 0 | 2.363 | Inverter somente denominador não nulo deixa 19.642 valores. Ainda faltam EBIT operacional e EV reconciliados com as rubricas V2. |
| Ações • qualidade | ROInvC | 0 | 2.684 | O ROIC do fornecedor não demonstra a composição do EBIT e do capital investido usado pela V2. |
| Ações • solidez | Passivo/Patrimônio Líquido | 138 (0,63%) | 2.385 | O adaptador grava dívida líquida/PL. Conferir escopo, caixa, aplicações e participação de não controladores. |
| Ações • DY | Dividend Yield | 0 | 15.299 | Faltam direitos por classe, datas-com, identificação de especiais e ajuste por unidade. |
| FIIs • preço | PREÇO ATUAL (R$) | 851 (6,71%) | 0 | Conciliar horário de observação e pregão anterior. |
| FIIs • liquidez | LIQUIDEZ DIÁRIA (R$) | 1.179 (9,30%) | 0 | Não há prova de que a janela seja de 120 dias civis como na V2. |
| FIIs • porte | PATRIMÔNIO LÍQUIDO | 1.160 (9,15%) | 0 | Identificar o mensal e sua versão. |
| FIIs • valor | P/VP | 1.896 (14,96%) | 38 | Reconciliar preço e VPA na mesma unidade. O VPA falta em 6.565 (51,79%). |
| FIIs • qualidade | Ausente | 12.675 | — | Exige caixa financeiro recorrente de quatro trimestres consecutivos sobre o PL. |
| FIIs • solidez | Ausente | 12.675 | — | Exige ativo total e PL da mesma versão mensal. Quantidade de imóveis e PL não dão o ativo total. |
| FIIs • DY | DY (12M) ACUMULADO | 69 (0,54%) | 3.570 | Não há parcelas, datas-com, amortizações, versão e reconciliação de capital. A média de 12 meses tem 69 ausências e 3.580 zeros. |

Os 22.005 registros de ações indicam Fundamentus. Não aplicar esse mapeamento automaticamente a um novo fornecedor. Como conferência independente do rótulo de liquidez, a recomposição de [negociação](b3.py) em 03/01/2022, 17/11/2025 e 21/12/2026 coincidiu com a média de dois meses em 815/815 linhas do painel local de ações, contra 7/815 com três meses, tolerância de R$ 0,001.

## Pareamento com os painéis retrospectivos

Há 16 datas comuns. Não se deslocaram 01, 02, 06, 09, 15 ou 23/09 para segundas vizinhas. A coleta V1 de 28/12 tem 147 ações e 183 fundos com os pisos nominais e DY positivo. Ela ficou fora do pareamento porque a simulação termina em 21/12. Não se transportaram os valores de sete dias antes. O par exige data e ticker únicos em cada lado. A falta de ISIN no lake impede confirmar identidade jurídica apenas por essa junção.

| Pares de ativo e data | V1 | V2 antes dos filtros | Comuns | Só V1 | Só V2 |
|---|---:|---:|---:|---:|---:|
| Ações | 15.311 | 4.239 | 4.206 | 11.105 | 33 |
| FIIs | 8.821 | 4.194 | 4.027 | 4.794 | 167 |

A divergência numérica usa diferença absoluta acima de 10⁻⁸. A coluna de escala separa diferenças maiores que R$ 0,01 no preço, 1% do valor absoluto V2 em liquidez e porte ou 0,0001 nas demais razões. São escalas de leitura para distinguir arredondamento, sem efeito no método. Mudança no piso conta cruzamentos isolados quando ambos os valores estão presentes.

| Indicador | Com valor em ambos | Divergentes | Acima da escala | Mudança no piso |
|---|---:|---:|---:|---:|
| Ações • preço | 4.206 | 1 | 0 | 0 |
| Ações • liquidez | 4.206 | 4.178 | 566 | 1 |
| Ações • porte | 3.814 | 3.814 | 712 | 8 |
| Ações • inverso de EV/EBIT | 3.472 | 3.459 | 1.551 | — |
| Ações • qualidade | 3.713 | 3.713 | 687 | — |
| Ações • solidez | 3.393 | 3.393 | 3.323 | — |
| Ações • DY | 2.495 | 2.493 | 805 | 16 |
| FIIs • preço | 4.027 | 2.388 | 2.208 | 0 |
| FIIs • liquidez | 4.027 | 4.027 | 3.933 | 267 |
| FIIs • PL | 4.026 | 2.571 | 1.092 | 13 |
| FIIs • P/VP | 4.016 | 4.016 | 3.972 | — |
| FIIs • DY | 3.077 | 3.077 | 3.053 | 21 |
| FIIs • DY estrito | 2.591 | 2.591 | 2.570 | 21 |

Nas ações, 1.256 pares têm DY zero na V1 e ausente na V2. Nos FIIs, 206. Não transformar ausências em zeros. A diferença absoluta mediana no DY dos fundos é 0,835 ponto percentual. A de liquidez é R$ 56.050,17. A ausência de caixa e ativo total impede medir qualidade e solidez dos FIIs no mesmo pareamento.

### Efeito do DY estrito

O script reaplica o motor sobre **todo o universo V2 de cada data comum**. A interseção serve somente para comparar campos. Em FIIs o cenário estrito exige CNPJ e ISIN coincidentes e arquivo de eventos atualizado até o último pregão. Na hipótese principal, um arquivo defasado pode passar com observação estável de direitos em todos os pregões posteriores, sem comprovar a inexistência de evento no último dia. Ações usam uma sensibilidade diferente, com duas datas-com.

| Cenário nas 16 datas | DY disponível | Base antes dos quartis | Aprovados | Posições preenchidas |
|---|---:|---:|---:|---:|
| Ações • principal | 2.514 | 1.420 | 504 | 240 |
| Ações • estrito | 1.641 | 909 | 327 | 240 |
| FIIs • principal | 3.079 | 821 | 291 | 240 |
| FIIs • estrito | 2.593 | 689 | 244 | 209 |

Dos 486 DY de fundos que deixam de atender à exigência, 477 falham só por atualização, seis apenas por vínculo e três pelos dois motivos. Em 07, 14 e 21/12 o cenário estrito seleciona 9, 5 e 0 fundos. Em 21/12 havia 269 candidatos, 177 com DY principal e nove com DY estrito. Das 168 perdas nessa data, 166 decorrem só de defasagem, uma só de vínculo e uma de ambos. A base pré-quartis passa de 56 para quatro, os aprovados de 18 para zero. **Não há evidência para publicar 15 FIIs confiáveis em 21/12 sob o controle estrito.**

## Próximas integrações

1. Preservar os universos V1. Acrescentar um fluxo independente com identificação histórica, classe, negócio, unidade da cota ou ação e calendário autorizado. Arquivar originais protegidos, protocolo, revisão, hora de disponibilidade e hashes em cada execução.
2. Para [ações](PSYCHE_ACOES.md), conciliar FCA, FRE, DFP e ITR, escopo e escala da quantidade integralizada. Para [FIIs](PSYCHE_FIIS.md), conciliar mensal e quatro trimestres e segregar FIAGRO na classificação vigente. As [entregas](PSYCHE_ENTREGAS.md) ajudam a localizar versões ausentes.
3. Priorizar nos fundos a atualização dos avisos por CNPJ e ISIN até o pregão do preço. Conferir retificações, pagamento versus data-com, natureza do evento, amortizações e alterações de capital. A frequência das distribuições não comprova que a fonte foi atualizada.
4. Antes de habilitar coletas V2, verificar autorização de automação e uso, executar em paralelo, investigar os cruzamentos de piso e conferir o funil completo. Se faltar evidência, manter a semana sem coleta V2. A remoção do passo de diagnóstico não exige migração ou reversão de dados.
