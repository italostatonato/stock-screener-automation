# Dashboard e carteira híbrida

[Versão canônica no repositório](https://github.com/italostatonato/stock-screener-automation/blob/main/docs/DASHBOARD.md).

Revisado em 28/12/2026 contra a implementação de `main` em `b61a187`.

O [dashboard público](https://italostatonato.github.io/stock-screener-automation/)
é servido pelo GitHub Pages. Ele abre em **Sobre a Psyche** e carrega o snapshot
mais recente de `docs/data/index.json`. Os nomes dos arquivos usam a data da execução em
`America/Sao_Paulo`; o snapshot não é uma cotação em tempo real.

## Versão no Sites

O [site Radar Semanal](https://radar-semanal-italo.italo-st.chatgpt.site/) está público e espelha as sete abas principais
do dashboard. O servidor espelha o HTML, os dados e os recursos do GitHub Pages
a cada acesso. Enquanto visível, a aba verifica a versão a cada 60 segundos e
recarrega quando há mudança, aguardando a edição de campos. Em caso de falha,
tenta a cópia incluída na publicação e mostra um aviso com a data dos dados.
O rodapé tem contador de **visitantes únicos por navegador**, com início em
29/09/2026; retornos com o mesmo cookie não aumentam o total. Esse contador
abrange somente o site no Sites, sem somar os acessos ao GitHub Pages.
O HTML original acompanha o Pages pelo espelhamento; Worker, contador,
adaptações próprias e cópia de contingência exigem publicação no Sites.
Essa verificação não altera a frequência semanal da coleta.
Consulte [acesso, visitantes e manutenção](https://github.com/italostatonato/stock-screener-automation/blob/main/docs/SITE.md), incluindo os limites da
detecção de mudanças. Informações verificadas em **05/10/2026**.

## Frequência de atualização

A coleta é agendada para **toda segunda-feira, 10h07 de Brasília**. O novo
snapshot fica disponível após processamento e publicação. O Weekly acionado
manualmente respeita uma coleta válida da semana. Uma reexecução local
direta pode substituir o snapshot daquela data. As tendências nos
cards comparam a coleta selecionada com a anterior disponível, sem pressupor
um intervalo de um dia.

O Radar Semanal compara com o snapshot mais recente cuja data seja igual ou
anterior a sete dias antes do atual. Se houver lacunas, a comparação cobre mais
de uma semana. Sem essa base, o painel informa que não há comparação disponível.

Liquidez diária e CDI diário são métricas das fontes. O câmbio via Frankfurter compara com a cotação de referência anterior (com data), não com uma janela deslizante de 24h. A variação de cripto segue a métrica de 24h da fonte quando disponível. Quando faltam cotações de câmbio ou cripto, o navegador tenta
uma consulta pontual às APIs públicas; isso não recalcula o ranking semanal,
os scores, as carteiras ou os modelos ML.

## Navegação

- **Sobre a Psyche** (padrão ao abrir): método, materiais e jornada de organização, reserva pelo custo fixo, carteira e rebalanceamento trimestral.
- **Comece Aqui**: guia para iniciantes sobre ações, FIIs,
  cotas, ETFs, renda fixa, proventos, CDI, juros, inflação e índices da bolsa.
  Inclui exemplo fictício de preço versus rendimento, glossário expansível,
  fontes educacionais e atalhos para as outras abas. Reúne também score, pesos,
  elegibilidade, histograma, fontes de dados e informações do projeto. A explicação
  usa uma lista ordenada de 10 DYs para mostrar de onde saem os 80 pontos,
  compara a mesma taxa em outro grupo e explica os limites da escala. Depois,
  junta sete notas em um exemplo fictício com média 70,0.
  Os sete tópicos principais começam recolhidos, com seta e título acionáveis
  por mouse ou teclado. Atalhos e links diretos abrem o tópico de destino;
  abrir o score redimensiona o histograma. A seção de diversificação explica
  a escolha de até 20 ativos por classe com Tang (2004) e Rabelo et al. (2007),
  distingue risco diversificável de risco de mercado e identifica a aplicação
  aos FIIs como adaptação do projeto, sem prometer a mesma redução de risco.
  A curva teórica `100/n` permite comparar 1–100 ativos, destaca 20 e exporta CSV.
  Ela normaliza a parcela diversificável da variância e funciona sem snapshots.
  A explicação é estática e
  permanece legível mesmo sem carregar dados. Navegação reorganizada em 07/10/2026.
- **Radar Semanal:** entradas, saídas e mudanças de posição na comparação
  semanal descrita acima em resumos compactos, seleções de até 20 ativos por
  classe em cartões alinhados de uma linha com posição, ticker e score (sem
  preço), e desempenho em gráfico de linhas com escolha entre Ações, FIIs e
  Ações + FIIs (50/50), comparadas a CDI, IFIX e IBOV.
  A grade adapta as colunas à largura disponível e empilha as classes no celular. Em desktop, Ações BR são lidas por coluna: 1–5, 6–10, 11–15 e 16–20.
- **Carteira Híbrida:** alocação entre quatro blocos, perfis, simulação de aporte,
  curva comparativa, contribuições, pesos por ativo e simulador trimestral separado.
- **Modelos ML:** rankings sombra, performance, confiabilidade e evolução
  de janelas realizadas.
- **Top 20:** seletor entre Ações, FIIs e Recorrentes, com rankings, preços, scores, indicadores e frequência histórica.
- **Indicadores:** macroeconomia, câmbio, cripto e benchmarks. O atalho `score`
  abre Comece Aqui, expande o tópico e rola até a explicação da pontuação.

## Fichas e histórico recalculado

Os ativos selecionáveis abrem fichas com nome, setor e indicadores quando disponíveis. Os gráficos de preço, score e dividend yield usam as capturas publicadas do ativo, não todos os pregões. Os rótulos usam uma casa decimal e o gráfico de score mostra a linha de corte do Top 20 nas datas em que o corte está disponível.

Na aba Radar Semanal, o [histórico recalculado](https://italostatonato.github.io/stock-screener-automation/historico-recalculado.html) permite selecionar ações ou FIIs, origem, ano e data. Ali, **Coletas do Radar** reaplica a regra atual às bases arquivadas e acompanha a rotina semanal. **Simulação histórica** usa dados revistos, estimativas e cobertura parcial. O gráfico mostra a nota do 20º colocado em cada data disponível. A cobertura do DY considera os registros que passaram pelos demais pisos. O CSV contém todas as datas da classe e origem escolhidas. A seleção observada e as fichas preservam as capturas originais.

## Origens das curvas de desempenho

| Opção | Composição e datas |
|---|---|
| **Simulação retrospectiva** (padrão) | Rankings reconstruídos de ações desde 23/08/2021 e de FIIs desde 06/11/2017. Corte de preços anterior à segunda, compra teórica no fechamento do primeiro pregão em ou após a segunda, saída no fechamento de execução seguinte. Insumos revistos podem conter informação posterior ao sinal. |
| **Coletas do Radar** | Carteiras conciliadas desde 31/08/2026. A variação usa os preços de tela em coletas consecutivas comuns às classes. Podem ser intradiários ou defasados. |
| **Carteiras legadas** | Composições originais de 04/07 a 30/08/2026, com última saída em 31/08. Nas 39 datas comuns as carteiras diferem dos rankings recalculados. |

As três medem variação de preço em unidades comparáveis. Para cada posição,
calcula-se `preço final × fator de quantidade / preço inicial − 1`. A média
dos 20 ativos dá o retorno da classe. Não há registro de execução de ordens.

## Períodos dos gráficos

Os gráficos temporais iniciam em **3M**, com períodos **1M, 3M, 6M, 12M, 18M,
24M e Tudo**. Os meses são contados até a última data disponível no gráfico.
No modo de coletas, a exibição usa a última observação de cada semana de
segunda a domingo, compondo também os intervalos intermediários. Na simulação,
cada ponto segue a data de execução teórica. A janela termina na última
tentativa de avaliação da origem, até a coleta escolhida, mesmo se faltarem
preços na saída. Se faltar uma das 20 posições, o intervalo fica indisponível.

**Tudo** busca todos os trechos e abre o que tem mais pontos. Em empate abre
o mais recente. O seletor mostra datas e retorno de cada trecho. A seleção
fica guardada por painel, classe, origem, coleta e período na página aberta.
A curva, os cartões, o controle de consulta por data e o CSV usam apenas o
trecho escolhido. A pior queda é medida desde o pico anterior da carteira
nas observações desse trecho. A legenda permite retirar e recolocar séries.
O CSV contém datas ISO, origem, base, fim, método e retornos em porcentagem
das séries visíveis. Célula vazia indica ausência. Não calculamos excesso
do retorno de preço contra o retorno total dos índices. Sem dois pontos
consecutivos válidos, a exportação fica desativada. Consulte **Método,
fontes e lacunas** para identificar as falhas.

### Datas de coleta e datas das séries

Os comparativos exigem níveis na mesma base e na data comparada. A Híbrida
usa intervalos comuns de ações e FIIs, com dados de CDI e IVVB11 nas datas
exibidas quando esses blocos têm peso. O CDI compõe as taxas do SGS 12 do
início inclusive ao fim exclusive. Não se estende o último nível conhecido
para preencher uma data sem referência. O IVVB11 vem do COTAHIST na simulação
e das cotações do snapshot nas coletas.

As referências de IBOV, IFIX e CDI vêm de [indices.json](https://github.com/italostatonato/stock-screener-automation/blob/main/docs/data/historico/indices.json).
A série histórica de IMOB não foi validada. Campos antigos de snapshots
podem conter preços mantidos e o ETF XFIX11. A rotina semanal usa a resposta original do
[BCB, SGS 12](https://www3.bcb.gov.br/sgspub/detalhes?ids=12) para calcular o CDI
das coletas. A Taxa DI é da B3 (Cetip). O nível de cada data exclui a taxa desse dia.
A carteira permanece por preço e os índices de bolsa por retorno total.

Em 02/11/2026, Finados, faltam pregão e dia útil financeiro. A curva das carteiras
preserva os preços de tela daquela coleta. Os cartões de IFIX, IBOV e CDI ficam
sem valor na saída, sem recuar as referências para 30/10 ou avançar para 03/11.
Em 28/12, o acumulado do CDI desde 30/11 é de 0,9694%, exibido como +1,0%.
A conferência posterior usou as taxas já refletidas no snapshot original.
IBOV e IFIX permanecem em 21/12 até haver fonte comprovadamente reutilizável.
Veja a [auditoria das curvas](https://github.com/italostatonato/stock-screener-automation/blob/main/research/radar/RETORNOS.md).

No macro, o último valor registrado é alinhado às observações semanais em
degraus, com a referência original no tooltip e em colunas adicionais do CSV.
IPCA e IGP-M continuam mensais; não são criadas novas divulgações semanais.
No ML, o eixo mostra a data da previsão e o cartão, a primeira coleta da
classe entre 7 e 13 dias depois, quando o resultado está disponível. O gráfico didático de diversificação é estático em
relação às coletas; o histograma usa os scores do snapshot selecionado.

## Exportação CSV

O botão **Baixar CSV** está disponível nas tabelas, nos gráficos e na barra de
distribuição da carteira híbrida:

- **Tabelas:** exportam as linhas renderizadas, com os valores principais
  formatados. Nomes de ativos/componentes e resultados monetários usam o texto
  principal da célula; cabeçalhos de várias linhas são combinados.
- **Gráficos:** exportam os rótulos e valores do período e universo selecionados,
  sem arredondamento adicional; valores ausentes ficam vazios. Incluem todas as
  séries presentes no gráfico, mesmo quando ocultadas pela legenda, e a unidade
  do eixo quando ela está indicada.
- **Distribuição da carteira:** exporta as colunas `Perfil`, `Componente` e
  `Alocação (%)`, com os pesos atuais dos quatro blocos, inclusive após edição.

O download é gerado no navegador em UTF-8 com BOM, usa ponto e vírgula como
separador e coloca os campos entre aspas. O nome começa por `radar-` e inclui
o título normalizado e a data selecionada. Esses CSVs não acionam coleta,
treinamento nem entrega de Excel.

## Alocação híbrida

Os quatro blocos, na ordem da interface, são Top 20 Ações BR, Top 20 FIIs, CDI
e IVVB11. Os perfis usam os seguintes percentuais nessa ordem:

- Agressivo: **45/20/5/30**.
- Meio-Agressivo: **40/25/10/25**.
- Balanceado, padrão: **30/30/20/20**.
- Conservador: **15/20/55/10**.
- Muito conservador: **5/10/80/5**.

Os pesos são editáveis de 1% em 1%. Ao aumentar um bloco, cada ponto sai do
maior dos demais blocos; ao reduzir, a diferença vai para o maior dos demais.
Empates seguem a ordem dos blocos. O total permanece em 100%.
Distribuição, curvas, contribuições e pesos por ativo acompanham a seleção.

## Simulação do aporte

O valor inicial é **R$ 10.000,00** e o mínimo aceito é **R$ 1.000,00**.
A máscara IMask 7.6.1, distribuída localmente com licença MIT, formata o valor
brasileiro e preserva o cursor. Centavos são completados ao sair do campo;
apagar e redigitar é permitido antes da validação.

A simulação divide o aporte pelos pesos escolhidos e reparte igualmente os
blocos Top 20 entre seus ativos. Usa preços do snapshot e o último fechamento
disponível de IVVB11 até aquela data. Compras são arredondadas para unidades
inteiras; sobras e valores sem cotação/composição ficam no saldo, sem
redistribuição.

As listas aparecem abaixo de cada bloco, com quantidades, valores, pesos
efetivos e detalhes por foco do teclado ou passagem do mouse. O CDI é uma
parcela teórica de renda fixa; o site não escolhe um produto nem envia ordens.

## Rebalanceamento trimestral

Em [Rebalancear minha carteira](https://italostatonato.github.io/stock-screener-automation/#rebalanceamento),
informe os saldos dos quatro blocos, os pesos-alvo e o caixa do trimestre,
incluindo aportes reservados e proventos líquidos já recebidos. O cálculo
prioriza os menores quocientes entre saldo e peso-alvo positivo, aproximando
esses quocientes sem vendas. O arredondamento cumulativo preserva o total
em centavos. A tela indica quanto falta para chegar aos pesos ou quando
isso exige vender um bloco com saldo positivo e meta zero. Essa distribuição
não injeta caixa no gráfico histórico.

## Como interpretar as curvas

Os ativos do Top 20 têm pesos iguais a cada composição. A carteira 50/50
restaura as duas metades semanalmente. A Híbrida aplica os pesos no início
do trecho. Seu retorno é a soma dos retornos acumulados dos blocos vezes
os pesos iniciais. Os pesos variam com o mercado, sem novos aportes ou
vendas para restaurar a meta entre blocos. Cada bloco
Top 20 continua girando internamente. O simulador trimestral usa o caixa
informado. A curva assume um aporte inicial em frações ideais. A referência
de DY anual da seleção atual fica fora da rentabilidade. As curvas são de
preço, sem recebimentos em dinheiro, custos ou impostos. IFIX e IBOV são
índices de retorno total. O [motor de pesquisa](https://github.com/italostatonato/stock-screener-automation/blob/main/docs/BACKTEST_RETROATIVO.md)
usa outras premissas de execução e custos.

## ML e qualidade de dados

A avaliação exige os 20 primeiros de cada modelo no universo interno,
todos com retorno válido na mesma data. A ausência de um papel invalida a
janela. O ranking público mostra um recorte, insuficiente para refazer a
carteira de cada modelo. A confiança exige três janelas válidas e tem meta
de cinco. A projeção exige três do mesmo modelo, classe e horizonte, além
de valor finito de até 50% em módulo. A carteira campeã usa excesso mediano
sobre o Score Top em pelo menos três janelas comuns. O painel distingue a
carteira atual da última realizada.

O treino principal usa 7d. Previsões antigas de 30d não são convertidas em
7d. Sem previsão do horizonte e data do snapshot, aparece o baseline.
A [auditoria das unidades](https://github.com/italostatonato/stock-screener-automation/blob/main/research/radar/ML_AUDITORIA.md) reavalia as
previsões originais sem substituí-las e só se aplica à mesma data.
Veja [Pipeline ML](https://github.com/italostatonato/stock-screener-automation/blob/main/docs/ML_PIPELINE.md) e [Confiabilidade ML](https://github.com/italostatonato/stock-screener-automation/blob/main/docs/ML_CONFIDENCE.md).

Quando uma fonte obrigatória falha, o pipeline interrompe a geração do novo
snapshot. Um push ou uma republicação manual pode publicar dados já salvos. Passar no deploy não comprova uma nova coleta. Uma coleta malsucedida não atende à condição do workflow de publicação.
