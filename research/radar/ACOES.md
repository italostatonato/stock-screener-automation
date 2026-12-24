# Ações brasileiras · documentos, capital e proventos

[Inventário por ZIP com URL, data de coleta e SHA-256](resultados/acoes_arquivos.csv) · [painel por data](resultados/acoes_cadastro.csv) · [controle com preço observado](resultados/acoes_preco_fixo.csv) · [script](acoes.py)

## Onde a série começa e onde quebra

Os 91 ZIPs da CVM responderam sem chave ou cobrança. São 787.929.521 bytes. A existência de links no portal não determina a extensão dos CSVs. O inventário separa índice, versão e presença do conteúdo. A janela financeira do piloto aceita exercícios de janeiro a dezembro e DFP/ITR de indústria com rubricas reconhecidas.

| Família | Arquivos testados | Evidência e limite |
|---|---|---|
| [IPE](https://dados.cvm.gov.br/dataset/cia_aberta-doc-ipe) | 2003–2026 | 755.723 registros de documentos não estruturados. 46.373 assuntos com palavras relacionadas a eventos. Assunto pode incluir deliberação, convocação, correção ou cancelamento. Não é uma tabela de eventos liquidados |
| [FCA](https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/FCA/DADOS/) | 2010–2026 | 25.902 protocolos. Nenhum código preenchido nas classes de bolsa filtradas até 2017. Em 2018 há 417 de 456 com código, 384 no padrão do Radar. Em 22/01/18 zero elegíveis no cadastro, em 23/01 uma associação e em 31/01 nove códigos de sete CNPJs |
| [DFP](https://dados.cvm.gov.br/dataset/cia_aberta-doc-dfp) | 2010–2026 | 14.020 protocolos. 10.821 com alguma conta reconhecida e 10.206 com PL no modelo. Só 4.309 com quantidade positiva capturada |
| [ITR](https://dados.cvm.gov.br/dataset/cia_aberta-doc-itr) | 2011–2026 | 36.418 protocolos. 31.922 com escopo reconhecido, 30.072 com PL, 14.676 com quantidade. Tabela de composição de capital só em 2020+ em ambas as famílias |
| [FRE](https://dados.cvm.gov.br/dataset/cia_aberta-doc-fre) | 2010–2026 | 73.942 protocolos. Tabela de distribuição por classe com 41.926 registros históricos, 36.155 pagamentos datados, 31.991 mais de 365 dias antes da entrega do documento. Restam 67 registros em 2023, membro ausente em 2024–26. Mudança de layout não significa ausência de dividendos |

## Transformação testada

1. Manter CNPJ, referência, versão, protocolo, recebimento e URL. Escolher o protocolo mais recente com DT_RECEB < data civil e DT_REFER ≤ data antes de juntar as contas. Acolher apenas dados localizados daquele documento. Rubricas repetidas e chaves com protocolos indistinguíveis nos CSVs ficam vazias. Não se pode usar a reapresentação posterior para completar o original. Recebimento é limite operacional, sem comprovação independente da hora de difusão.
2. FCA do ano corrente ou anterior, início e fim de negociação e listagem, ON, PN e units em bolsa. Ignorar códigos ambíguos. Restringir o experimento ao pregão anterior com negócio e ISIN válido. Não selecionar por cadastro atual. Permanecem riscos de código reutilizado, data efetiva revista, instrumentos sem preço e interrupção do vínculo. Ticker idêntico numa data é necessário para medir erro, insuficiente para provar continuidade.
3. Preferir consolidado, usar individual quando não há escopo consolidado reconhecido. Escala MIL × 1.000 ou UNIDADE × 1 em reais. Saldos só do encerramento. Para fluxos usar anual anterior + acumulado corrente − comparativo acumulado do mesmo ITR, mesmo escopo e início em janeiro. Antes da nova DFP, em janeiro–março, admitir o terceiro trimestre anterior quando disponível. O algoritmo não cobre exercícios deslocados. Contas bancárias não são forçadas a uma estrutura industrial.
4. PL atribuível é 2.03 menos 2.03.09 no consolidado. Caixa e aplicações são 1.01.01 + 1.01.02. Dívida líquida = 2.01.04 + 2.02.01 − caixa e aplicações. EBIT experimental = bruto 3.03 + despesas de vendas e administração 3.04.01 e 3.04.02 com sinais contábeis. EBITDA = EBIT menos a despesa não positiva da DVA 7.04.01. Margem = 3.11 / 3.01. RPL usa 3.11.01 / PL no consolidado e resultado / PL no individual. ROIC experimental = EBIT / (ativo total − fornecedores − caixa e aplicações). Arredondar frações a quatro casas, múltiplos a duas. Usar quantidade declarada × preço da classe apenas para ON/PN, sem inventar cesta de unit. [Fórmulas por campo](MATRIZ.md).
5. Não imputar DY. A hipótese com o DY original responde quanto erro restaria se fosse resolvido só esse problema. Ela não é uma metodologia anterior à coleta. O seletor padrão exige também Preço e Empresa. A segunda recebe o ticker como no adaptador do Fundamentus.

## Casos que discriminam as hipóteses

- Em 23/03/2020 o FCA identifica 309 códigos, 300 com protocolo, 261 com EBITDA e zero com quantidade utilizável nesse corte. Em 29/05 aparecem 180 quantidades entre 300 códigos. Em 30/11 são 335 em 360. Em 31/01/2025 foram 436 códigos, 413 protocolos e 367 EBITDA. O [cotejo com negociação](resultados/anteriores.csv) reduz esses universos para 204, 208, 245 e 296, respectivamente. Nenhum dos quatro gera ações elegíveis sem DY.
- Em 21/12/2026, 437 códigos FCA, 393 comuns ao lake antes de exigir fechamento. Com a cotação do próprio lake mantida fixa, 205 de 339 P/VPA e 147 de 327 EV/EBITDA conferem. A hipótese de ROIC acima acerta 263 de 335 contra 2 de 335 usando o resultado 3.05. Acertar a fórmula em parte do universo não fecha o denominador do score.
- PETR4, WEGE3, MGLU3 e VALE3 coincidem em margem, RPL e ROIC nesse corte, inclusive nos negativos de MGLU3. A competência era setembro, com entregas em 10/11, 21/10, 09/11 e 29/10. ITUB4 não passa pela padronização das três rubricas. O provedor traz inclusive zeros. Para VALE3, a tabela de capital do ITR registra 4.255.762, enquanto a linha de capital integralizado do FRE 163113 registra 4.439.159.764. É um alerta de escala ou base, sem autorização para aplicar ×1.000 ou trocar os saldos. O FRE foi usado para auditoria ex post.
- [Piloto anterior](resultados/protocolos.csv) versus nova captura dos três índices DFP 2023/24 e ITR 2024. Todos os 893, 873 e 2.448 IDs anteriores foram reencontrados, mas há 6, 5 e 14 mudanças de denominação. Não associar séries pelo nome atual.

## Eventos e alternativas

O [teste de demonstração](eventos.py) usa [quatro ativos permitidos sem token](https://brapi.dev/docs/acoes), uma chamada por ticker. Para as 25 coletas Fundamentus, compara soma bruta dos valores no ano móvel anterior a D, aprovação anterior a D, dividida pelo preço da própria coleta, arredondada a quatro casas. Sem informação de evento não se assume zero. Não há validação de revisões, ajuste de capital, impostos ou instante de anúncio.

[Erros por hipótese](resultados/eventos.csv) mostram 38/100 iguais por data ex e também 38/100 por último dia com direito. Por pagamento são 31/100. Pela data ex, PETR4 acerta 0/25 mesmo com 180 eventos em dinheiro retornados, MGLU3 25/25, ITUB4 2/25 e VALE3 11/25. A primeira data ex de PETR4 é de 1996, com 55 pagamentos sem data e três aprovações sem data no conjunto. Demonstração limitada não cobre o universo nem prova disponibilidade passada. Avaliar custos e direitos no [relatório](README.md).
