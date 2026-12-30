# Entregas e reapresentações de FIIs no teste de aceite 8

**A recuperação por documento funcionou em quatro sequências.** A consulta individual recuperou 13 XMLs de seis sequências escolhidas para examinar revisões. Quatro permitem comparar o conteúdo antes e depois da correção. Duas têm conflitos de versão e ficam fora do cálculo. A prova cobre os documentos indicados, sem extrapolação para todos os FIIs ou para a hora de divulgação pública.

[Programa](psyche_entregas.py) · [Evidência por fonte, mês, documento e corte](resultados/psyche_entregas.json) · [Testes sem rede](../../tests/test_psyche_entregas.py)

## O que a CVM preserva

Em 28/12/2026 foram verificados 28 ZIPs de [metadados de entrega da CVM](https://dados.cvm.gov.br/dataset/fi-doc-entrega), totalizando 1.389.776.635 bytes. Os [quatro anuais](https://dados.cvm.gov.br/dados/FI/DOC/ENTREGA/DADOS/HIST/) de 2021 a 2024 contêm os meses separados. O [diretório de dados](https://dados.cvm.gov.br/dados/FI/DOC/ENTREGA/DADOS/) tem os 24 ZIPs mensais de janeiro de 2025 a dezembro de 2026. Foram lidas as 72 tabelas de documentos, excluindo os arquivos de informes diários. Os IDs abaixo são únicos no recorte FNET mensal e trimestral de FIIs.

| Ano de competência | Mensal | Trimestral |
|---|---:|---:|
| 2021 | 8.510 | 2.873 |
| 2022 | 10.016 | 3.603 |
| 2023 | 11.265 | 3.912 |
| 2024 | 13.396 | 4.365 |
| 2025 | 14.883 | 4.916 |
| 2026 parcial | 15.650 | 4.199 |
| Total | 73.720 | 23.868 |

- **Continuidade em 2025.** Há informes mensais em 12/12 competências e trimestrais em 4/4. O índice de recursos recentes do catálogo, sozinho, omite parte de 2025. Há um ZIP de dezembro de 2026, ainda sem informes FII mensais ou trimestrais dessa competência na captura. As últimas entregas lidas foram 23/12 e 17/12/2026, respectivamente.
- A partição corresponde ao mês final da competência, inclusive para retificações entregues em anos seguintes. O cadastro de metadados foi criado em janeiro de 2026. Sua recuperação atual não comprova que a mesma API ou o mesmo ZIP existia no passado. A CVM informa atualização diária dos dois meses recentes e semanal dos dez anteriores. O diretório HIST fica fora dessa política. Congelar cada captura e verificar revisões em nova pasta evita destruir uma versão anterior.
- A chave estrita usa origem, tipo de fundo ou classe, CNPJ em 14 dígitos, subclasse, tipo de documento e limites da competência. São 67.070 chaves mensais de 1.727 CNPJs e 21.666 trimestrais de 1.672 CNPJs. Há 5.960 e 1.927 chaves com vários IDs, 6.527 e 2.145 reapresentações e 6.709 e 2.221 registros atualmente inativos. Em 61 e 19 chaves até o último ID está inativo. Essa informação não indica o instante do cancelamento.
- Ao agrupar só por CNPJ, tipo de informe e fim de competência, 70 das 88.666 chaves têm mais de uma classificação de fundo ou classe. Na chave estrita 46 sequências mensais e cinco trimestrais começam com o rótulo de reapresentação. Na chave reduzida são sete ao todo. Nem o rótulo nem o número de linhas demonstra por si só quantas versões houve.

## Prova documental por data

Os links da tabela são os anexos XML originais. A hora de entrega inclui milissegundos no JSON de evidências. O nome do anexo registra CNPJ, dia da entrega, número da versão e ID do documento. A validação confere esses campos contra o índice, depois CNPJ, ISIN, tipo e competência dentro do XML. O índice de entregas não fornece versão ordinal. Os hashes SHA-256 identificam os bytes da captura. Todos os retornos individuais foram HTTP 200. Nos quatro pares a V01 consta inativa e a V02 ativa na extração atual.

| Documento e identidade | Entrega V01 | Entrega V02 | Valor na V01 → V02 | Cortes antes, entre e depois |
|---|---|---|---|---|
| HGLG11, BRHGLGCTF004, CNPJ 11.728.688/0001-47, 2º tri/2021 | [202715](https://fnet.bmfbovespa.com.br/fnet/publico/downloadDocumento?id=202715) em 11/08/21 18h43 | [207111](https://fnet.bmfbovespa.com.br/fnet/publico/downloadDocumento?id=207111) em 17/08/21 18h26 | Rendimentos declarados acumulados R$ 73.379.129,20 → 116.521.631,80 | 10/08, 12/08 e 18/08/21 |
| BRCR11, BRBRCRCTF000, CNPJ 08.924.783/0001-01, 1º tri/2024 | [657590](https://fnet.bmfbovespa.com.br/fnet/publico/downloadDocumento?id=657590) em 10/05/24 20h20 | [706511](https://fnet.bmfbovespa.com.br/fnet/publico/downloadDocumento?id=706511) em 29/07/24 18h07 | Encerramento registrado no XML em 31/03 → 28/03. A competência continua no 1º trimestre | 09/05, 11/05 e 30/07/24 |
| BRCR11, mesmo ISIN e CNPJ, fev/2025 | [860804](https://fnet.bmfbovespa.com.br/fnet/publico/downloadDocumento?id=860804) em 17/03/25 21h09 | [863265](https://fnet.bmfbovespa.com.br/fnet/publico/downloadDocumento?id=863265) em 24/03/25 09h39 | VPA R$ 86,967786 → 86,794212 e DY do informe 0,7553% → 0,4469% | 16/03, 18/03 e 25/03/25 |
| BRCR11, mesmo ISIN e CNPJ, jul/2026 | [1294433](https://fnet.bmfbovespa.com.br/fnet/publico/downloadDocumento?id=1294433) em 14/08/26 20h14 | [1304875](https://fnet.bmfbovespa.com.br/fnet/publico/downloadDocumento?id=1304875) em 31/08/26 11h29 | VPA R$ 81,008213 → 80,710453 e DY do informe 0,4485% → 0,6316% | 13/08, 15/08 e 01/09/26 |

O teste usa o início do dia indicado e aceita entregas **estritamente anteriores** no relógio gravado pela CVM, sem assumir fuso. Em cada sequência, o primeiro corte fica sem conteúdo, o segundo usa exclusivamente a V01 e o último usa a V02. Um teste adicional no próprio instante da segunda entrega ainda usa V01. A hora de protocolo é um limite inferior para a divulgação. Não foi possível provar a hora de acesso público, o prazo de publicação ou o status contemporâneo do documento. Para um sinal que exija divulgação comprovada, manter essa condição pendente. Não há trade, mudança de score ou incorporação de XML ao site.

Confrontei seis ZIPs consolidados de [mensais](https://dados.cvm.gov.br/dataset/fii-doc-inf_mensal) e [trimestrais](https://dados.cvm.gov.br/dataset/fii-doc-inf_trimestral). Os quatro pares acima têm **apenas a V02** nesses ZIPs. O cotejo recuperou 20/20 campos da V02 com concordância, contando uma ausência em ambos os lados na taxa de desempenho de HGLG11. O VPA e os totais são em reais, cotistas e cotas em quantidades. As taxas mensais no JSON são frações. O DY do informe não substitui automaticamente o DY usado na seleção. Rendimentos acumulados não são pagamentos por cota. No mensal, a data de referência consolidada é o primeiro dia do mês. A chave da entrega preserva também o último.

## Quando a sequência é inconclusiva

- **TORD11, BRTORDCTF015, 4º tri/2023.** [603365](https://fnet.bmfbovespa.com.br/fnet/publico/downloadDocumento?id=603365) tem rótulo de reapresentação e anexo V01. [761615](https://fnet.bmfbovespa.com.br/fnet/publico/downloadDocumento?id=761615) e [761618](https://fnet.bmfbovespa.com.br/fnet/publico/downloadDocumento?id=761618), ambos V02, têm bytes idênticos e chegaram com 11,15 segundos de diferença em 21/10/2024. O consolidado diário admite os dois IDs.
- **DVFF11, BRDVFFCTF006, set/2024.** [758187](https://fnet.bmfbovespa.com.br/fnet/publico/downloadDocumento?id=758187) de 15/10 e [759554](https://fnet.bmfbovespa.com.br/fnet/publico/downloadDocumento?id=759554) de 16/10 são V01 com hashes distintos. O número de cotistas passa de 1 para 1.734. Os rótulos de reapresentação e apresentação vêm nessa ordem. Ambas as sequências ficam em `cronologia_nao_comprovada`.
- **Versão ausente.** Nos 13 IDs consultados não houve original inacessível. O teste negativo remove a V01 de BRCR11, mantendo seus metadados e a V02 acessível. O corte intermediário recebe `versao_historica_ausente` com ID e entrega, sem valor. Ao remover a V02, o corte final tampouco reutiliza a V01. Empates de horário ficam em `entrega_ambigua`. A ausência local não significa que um documento foi apagado na origem.

## Reprodução

A partir da raiz, com as dependências do projeto, a primeira linha usa apenas as projeções versionadas e uma miniatura XML de teste. As seguintes usam o cache local ignorado pelo Git em `.radar-cache/psyche15/pit/`.

```sh
python -m pytest -q tests/test_psyche_entregas.py
python -m research.radar.psyche_entregas --download
python -m research.radar.psyche_entregas
```

A opção `--download` busca exclusivamente os ZIPs da CVM que faltarem. Os 34 ZIPs totalizaram 1.400.005.143 bytes. A leitura confere hash e endereço, abre os membros de interesse sem extrair os arquivos diários e gera `entregas.parquet` e `psyche_entregas.json` no cache. Com os mesmos insumos, duas execuções produziram SHA-256 idêntico para o JSON. Para recapturar sem alterar os brutos, usar uma pasta nova com `--cache`. O teste offline não precisa baixar o acervo.

Os documentos do Fundos.NET foram obtidos por consultas individuais aos IDs da amostra, sem credenciais nem automação do gerenciador. Em outra máquina, salvar os anexos dos links da tabela e dos casos inconclusivos com os nomes originais. Para importar anexos locais o comando aceita um ou mais caminhos após `--importar`. Os nomes, IDs, horários, hashes e campos de referência estão no JSON. Exemplo para o primeiro par após obter os ZIPs da CVM.

```sh
python -m research.radar.psyche_entregas --importar 11728688000147-IFP11082021V01-000202715.xml 11728688000147-IFP17082021V02-000207111.xml
```

O horário de uma importação local marca a entrada no cache, separada da entrega. Sem os XMLs correspondentes faltam os conteúdos históricos mesmo com os ZIPs consolidados. Não foi verificado direito de coleta em massa, API pública estável ou licença de republicação dos anexos. Os dados abertos da CVM indicam [ODbL](https://opendatacommons.org/licenses/odbl/1-0/). A evidência contém metadados e campos financeiros selecionados para auditoria. Endereços, contatos e anexos brutos permanecem fora do repositório. Não há rotina de produção ou de publicação.
