# Publicação do histórico do Radar Semanal

Revisão de 24/12/2026, com dados até 21/12/2026. A publicação aprovada pelo Ítalo amplia a [consulta de rankings](https://italostatonato.github.io/stock-screener-automation/historico-recalculado.html) e preserva as decisões registradas no site. A troca do fornecedor de coleta, o uso de séries revistas como se estivessem disponíveis na época e a inclusão dessas séries em rentabilidade e treino permanecem fora desta entrega.

## O que o site apresenta

| Origem | Ações | FIIs | Atualização |
|---|---:|---:|---|
| [Regra aplicada às coletas](../../docs/data/historico/coletas.json) | 65 datas, 1.300 posições | 69 datas, 1.380 posições | Junto com a coleta do Radar |
| [Simulação retrospectiva](../../docs/data/historico/simulacao.json) | 279 segundas desde 23/08/2021, 5.580 posições | 477 segundas desde 06/11/2017, 9.540 posições | Revisão própria, congelada em 21/12/2026 |

A tela permite escolher série, classe, ano e data. O gráfico apresenta a nota do último selecionado por observação disponível, sem interpolar datas no arquivo. A variação compara a posição do mesmo código com o corte anterior da série. O CSV gerado no navegador contém todas as datas da combinação escolhida, a natureza, a identificação do método, a origem, a posição, a nota e contagens de cobertura. O universo é o total de registros da base por classe. O denominador da cobertura do DY inclui só quem passa pelos demais pisos, antes da deduplicação por companhia. Um DY presente na base arquivada pode ser zero.

O arquivo da simulação contém exclusivamente o resultado próprio da classificação e agregados. Não há preços, valores de proventos, indicadores individuais de fornecedores, documentos, envelopes ou entradas do universo. A [FAQ de distribuição da B3](https://b3.com.br/pt_br/market-data-e-indices/servicos-de-dados/market-data/distribuidores/perguntas-frequentes/) se refere a canais específicos. Não foi confirmada uma licença geral de redistribuição das bases, nem autorização específica de cada provedor para produtos derivados. Não há coleta automática nova na B3 ou atualização do acervo de pesquisa em nuvem.

## Evidências da rodada

- Base do repositório em `ea33cfd`. Conferência dos 320 hashes do lake e recálculo dos 125 universos disponíveis. Do Excel anterior ao lake entraram quatro bases de ações e cinco de FIIs após conciliação. Desde 31/08/2026 as 22 datas por classe batem integralmente com os rankings e notas publicados. O histórico do site, a série de KPIs observados, o lake, o ML e o backtest permaneceram intactos.
- Das 76 datas originais, ações ficaram com 11 lacunas e fundos com sete. A planilha de FIIs de 23/06 corresponde a outra execução, com apenas 4 de 20 preços iguais ao JSON final. Em ações de 24/06 só uma das 20 posições tem o mesmo código e nota no [CSV anterior](../../docs/data/historico-recalculado-acoes.csv). Ambas as datas conflitantes foram isoladas na respectiva classe. As outras 63 datas do CSV conferem. O healthcheck registra somente a ressalva conhecida das coletas de 21, 24 e 25/08 sem ações.
- Recálculo completo dos painéis semanais, proventos e complementos com o acervo local em cerca de nove minutos. Não houve diferença nos resultados anteriores versionados. A repetição da projeção pública com e sem as planilhas privadas também coincidiu. Os arquivos do site somam cerca de 31 MB, com cerca de 361 kB dos dois JSONs de classificação.
- No intervalo contínuo efetivamente exibido da simulação, o DY é calculável em 19.670 de 25.721 observações de ações (76,47%) e 43.554 de 67.384 de fundos (64,64%) após os demais pisos. São intervalos diferentes dos usados na [comparação das lacunas](LACUNAS.md). Ao retirar eventos incertos e fontes defasadas, oito semanas de ações e nove de FIIs ficariam abaixo de vinte posições. Nas 9.540 posições de fundos faltam as duas taxas contratuais, com tratamento neutro pelo scorer vigente.
- Comparando os conjuntos de códigos das **duas séries recalculadas** nas mesmas datas, são 210 em comum de 480 posições de ações e 140 de 500 de FIIs. No último corte, 11 ações e seis FIIs são comuns. Isso reflete mudanças do universo e dos insumos. A [matriz](MATRIZ.md) e a [auditoria do DY](LACUNAS.md) descrevem as hipóteses, revisões e limitações. Para o MBA, estudar separadamente a sensibilidade em 04/10/2021 a 07/12/2026. A simulação retrospectiva não comprova o retorno que seria realizável.
- Testes locais com 272 casos em Python e 77 em JavaScript. Houve 11 avisos de depreciação. O ensaio pelo `main()` repetiu a execução de 21/12 e simulou a próxima segunda em pasta temporária, usando a mesma entrada congelada, sem rede, envio, treino ou backtest online. Conferiu Excel, lake, JSON, 40 posições, notas, 17 KPIs, preservação do passado e da simulação. A data simulada não sai da pasta temporária. No Chrome, as quatro exportações corresponderam às 17.800 posições do site e a navegação foi testada em telas grandes e pequenas.

## Reprodução

Na raiz do projeto, no ambiente descrito em [Operação](OPERACAO.md). Para validar o site sem os brutos, a primeira chamada relê os universos do lake, mantendo as entradas de junho já conciliadas quando faltam as planilhas. O teste em Chrome requer navegador e driver compatíveis. O relatório de qualidade é consultado em leitura.

```powershell
python -m research.radar.publicar
python -m pytest tests/ -q
node --test tests/*.test.cjs
python -m research.radar.dry_run
python scripts/healthcheck_data.py --read-only
python scripts/dashboard_release.py validate --minimum-date 2026-12-21
python scripts/check_ranking_browser.py
```

Para reconstruir a partir dos painéis privados, usar o acervo já autorizado da [pesquisa](OPERACAO.md), as revisões dos [proventos](PROVENTOS.md) e os documentos de [complemento](LACUNAS.md). Executar em branch isolada, com `$acervo` apontando para o diretório de dados original. A rodada empregou arquivos locais. Omitindo `--gravar`, o último comando compara sem gravar o site. O ensaio usa o calendário fixo da pesquisa e exige outra revisão para outras datas, versões de insumo ou metodologia.

```powershell
python -m research.radar.disponibilidade
python -m research.radar.proventos
python -m research.radar.lacunas_cvm_fii
python -m research.radar.lacunas
python -m research.radar.zeros_fiis
python -m research.radar.sensibilidade_lacunas
python -m research.radar.dry_run_dy --complementado
python -m research.radar.publicar --excel "$acervo/output" --simulacao --gravar
```

## Próxima execução e reversão

O [main](../../main.py) mantém a coleta habitual e o [arquivo protegido](../../RAW_ARCHIVE.md). Após os controles de qualidade, o [atualizador](../../src/ranking_history.py) grava as duas classes juntas em `coletas.json` por substituição atômica. A mesma data substitui a própria linha. A rotina rejeita alteração da assinatura do método, notas ou ordem divergentes do snapshot mais recente, códigos inválidos e Top 20 incompleto. Uma mudança de regra exige uma revisão explícita das séries. O novo recálculo não requer o cache de pesquisa na automação semanal.

A execução de [Weekly](../../.github/workflows/run_screener.yml) de segunda às 10h07 de Brasília inclui a pasta de históricos no commit de dados, com contingências às 10h17 e 11h17. O push de interface em main valida e republica o último corte salvo, sem forçar uma coleta fora da agenda. A [publicação](../../.github/workflows/publish_dashboard.yml) confere o marcador de revisão e hashes canônicos dos dois JSONs e do snapshot no Pages e na réplica Sites. Uma falha após o envio exige verificar o que está servido.

Para recuperar uma publicação íntegra sem nova coleta, usar a opção de republicação em [Operações](../../docs/OPERATIONS.md). Se o defeito for desta mudança, reverter o commit de integração em branch de manutenção e validar o PR antes da nova publicação. Preservar as coletas posteriores e os brutos protegidos. Para corrigir só uma revisão de simulação, recuperar a versão anterior compatível do arquivo e das evidências de pesquisa, testar e republicar. Não substituir o diretório de dados pela cópia histórica.
