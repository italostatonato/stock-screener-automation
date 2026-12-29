# Top 15 em paralelo à coleta oficial

**Estado em 29/12/2026.** O Top 20 segue em produção. A execução paralela mede a disponibilidade de cada fator e preserva painéis privados por instrumento. Qualidade e solidez podem ser calculadas em parte dos informes. Valor e DY ficam ausentes até haver preço, calendário, eventos e vínculos válidos. A seleção fica nula, inclusive quando há zero observações completas. Zero aprovados só teria sentido após validar a fonte dos quatro fatores. Nenhum dado desta etapa alimenta a publicação, a carteira, o histórico de observações ou o treino.

## Execução e rastreabilidade

1. O [Weekly](../../.github/workflows/run_screener.yml) usa o bloqueio semanal existente, registra o início do screener e, havendo tentativa de coleta, executa a etapa `lake` do [diagnóstico](../../scripts/psyche15_shadow.py). O par de originais V1, a partição por data, o manifesto e os hashes são conferidos. O resultado integral de disponibilidade segue cifrado, mesmo quando uma fonte falha. A falha paralela gera aviso e preserva o fluxo oficial.
2. O [diagnóstico CVM](../../.github/workflows/diagnostico_cvm.yml) só liga a fase `sombra` a uma execução real do Weekly em main, com os dois arquivos do par data e run-tentativa. Verifica o commit de adição dos arquivos, compara seus bytes, o manifesto do lake e o snapshot. Push, republicação e tentativa posterior sem coleta não contam como validação. A execução separada ou em PR é `ensaio`. Não aciona o Weekly.
3. Ações e FIIs usam os mesmos downloads do [diagnóstico contábil](PSYCHE_CVM_SEMANAL.md). Conservam-se em memória os pré-scores por código ON e PN ou classe de fundo, inclusive ausências, antes da criptografia. O denominador de códigos difere do de emissores. A [triagem IPE](psyche_ipe.py) usa os ZIPs anuais do [portal da CVM](https://dados.cvm.gov.br/dataset/cia_aberta-doc-ipe), ODbL, para conferir relatórios, outros anúncios, atrasos e reapresentações. A janela de entregas não determina as datas-com. As últimas versões podem substituir as anteriores. Não converter ausência em zero.
4. O vínculo nominal entre o código de ação na FCA e o do lake serve para apontar divergências. Campos de preço, liquidez e porte da V1 têm prefixo próprio. Não se deduz ISIN ou preço por esse encontro. Fundos sem código contemporâneo demonstrável ficam identificados por CNPJ e ISIN. A qualidade de ações usa **EBIT de 12 meses dividido pelo capital investido final, antes de impostos**. É uma aproximação de ROIC operacional. O ROIC após impostos exigiria NOPAT e uma convenção explícita de capital investido. Não se presume alíquota ou equivalência.
5. A falha de uma classe não impede a preservação da outra. HTTP 404 do FCA do ano corrente permite inspecionar o anterior com alerta e resultado parcial. O IPE corrente ausente também deixa a triagem incompleta. Um erro na etapa de fontes sinaliza falha do diagnóstico, com publicação da V1 independente. Se faltar um documento no provedor, uma consulta posterior é nova evidência e não torna o documento conhecido na data original.

## Virada para 04/01/2027

Os agendamentos de segunda permanecem 10h07, 10h17 e 11h17 em Brasília. O [comunicado da B3](https://b3.com.br/pt_br/noticias/confira-o-funcionamento-da-b3-nos-feriados-de-natal-e-ano-novo.htm) confirma que não houve sessão em 31/12 e 01/01. Para uma coleta antes do [fechamento às 18h](https://b3.com.br/pt_br/noticias/b3-ajusta-horarios-de-negociacao-de-acoes-e-derivativos-acompanhando-fim-do-horario-de-verao-nos-eua.htm), o último fechamento esperado é 30/12/2026. A sessão do preço fornecido permanece desconhecida até comprovação. A V1 pode conter informação intradiária. São distintos o limite exclusivo de 04/01 à meia-noite para avisos, a janela de coleta e a hora de obtenção de cada arquivo. Uma nova execução que atravesse o fechamento ou ocorra depois dele é segregada. O caso de janeiro não é usado para inferir o calendário de outras datas.

## Entrega ao backup privado já agendado

A automação externa deve conferir data, workflow, run, tentativa, caminho inteiro e SHA-256. Os nomes abaixo usam o run e a tentativa **do produtor do artefato**. Os campos `run_origem` e `tentativa_origem` vinculam o diagnóstico ao Weekly.

| Origem | Artefato do Actions | Conteúdo |
|---|---|---|
| Weekly efetivo | `radar-bruto-criptografado-R-A` | Selecionar só `DATA/R-A/{acoes,fiis}.zip.cms` desta tentativa. A contingência pode conter outras datas. |
| Weekly, diagnóstico inicial | `top15-lake-cifrada-R-A` | Dois envelopes com o estado da partição V1, inclusive falha. |
| Diagnóstico vinculado | `top15-cifrada-R-A` | Dois envelopes com `diagnostico.json`, hashes dos originais, metadados e painéis privados disponíveis. Os ZIPs IPE obtidos ficam no envelope de ações. |
| Diagnóstico vinculado | `cvm-cifrada-R-A` e todos os `cvm-cifrada-R-A-fiis*` | Envelope de ações e lotes de fundos. Cada CMS de FIIs contém ZIPs integrais e é independente. Não concatenar. |

Os logs geram uma linha `PSYCHE15_CMS=` com índice JSON, vínculos, tamanhos e hashes dos envelopes. Não enviar ao Drive relatórios abertos, arquivos brutos sem cifra ou credenciais. Conferir todos os sufixos, identificar lacunas em relação ao índice e preservar o caminho por origem para evitar colisões de nomes. Mesmo hash e mesma chave dispensam nova cópia. Divergência exige versão separada. Um PR não envia os artefatos. Um ensaio sem origem não constitui uma coleta e não deve ser promovido.

O Actions retém os novos pacotes por 14 dias. A primeira transferência externa está prevista para 04/01, com retentativas de cópia na terça e quarta. O status local permanece pendente até recibo externo, mesmo com CI verde. Nunca rodar uma nova coleta para reparar uma cópia. A conferência do backup exige comparar o manifesto de destino com todos os envelopes de origem e confirmar acesso privado. Não há segundo agendador.

## Evidência reproduzível

- Replay de 28/12 com ZIPs locais de revisão anterior e a partição V1 preservada. Houve 341 códigos de ações em comum. No painel por papel, 339 tinham qualidade e 308 solidez. No painel de FIIs foram 352 e 1.084. O IPE de 12 meses por entrega trouxe 704 relatórios, dos quais 308 acima da primeira versão. A data da captura desses ZIPs antecede o fim da janela. São contagens de um ensaio, sujeitas a revisão.
- Replay controlado de 04/01 com 404 para FCA e IPE correntes, sem partição V1 da data. Preservou 371 códigos para análise e 1.103 fundos no painel. Detectou a partição ausente e os dois arquivos faltantes. Nenhum dado de dezembro foi atribuído a janeiro como observação. Os três CMS de FIIs mediram cerca de 53,37, 44,71 e 23,93 MB. São tamanhos de teste.
- Os [testes](../../tests/test_psyche15_shadow.py) exercitam a distinção entre execução e skip, calendário, bloqueio de proxies, recusa de sobrescrita e recuperação dos relatórios cifrados com chave descartável. O segundo comando abaixo lê a CVM de novo apenas para ensaio deliberado, usando diretório externo vazio.

```sh
python -m pytest -q tests/test_psyche15_shadow.py tests/test_psyche_cvm_semanal.py tests/test_psyche_ipe.py
python -m scripts.psyche15_shadow --fase ensaio --data 2026-12-28 --arquivo /caminho/privado/novo
```

**Pendências.** Ver [fontes de mercado, licenças e sucessores](PSYCHE_DISTRIBUICAO.md) e [brapi](PSYCHE_BRAPI.md). Sem prova de cobertura e autorização, manter os campos ausentes. Para suspender, desativar apenas o diagnóstico CVM e, se necessário, reverter os passos de prontidão privada do Weekly. Preservar o bloqueio semanal, arquivos, índice e histórico do Top 20.
