const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const test = require('node:test');

const html = fs.readFileSync(path.join(__dirname, '../docs/index.html'), 'utf8');
const lines = html.split(/\r?\n/);
function source(name) {
  const start = lines.findIndex(line => new RegExp(`^    (?:async )?function ${name}\\(`).test(line));
  assert.ok(start >= 0, `Função ausente: ${name}`);
  if (lines[start].trimEnd().endsWith('}')) return lines[start];
  const end = lines.findIndex((line, i) => i > start && line === '    }');
  assert.ok(end > start);
  return lines.slice(start, end + 1).join('\n');
}

function renderingContext(data = {}) {
  const elements = {};
  const context = vm.createContext({
    state: {data, marketFallbackAttempted: true},
    document: {getElementById(id) { return elements[id] ||= {innerHTML:'', textContent:'', value:'', scrollLeft:0,scrollWidth:0,clientWidth:0}; }},
    scoreOf:()=>0, fmtNum:value=>Number(value).toFixed(2), fmtMoney:()=> 'R$ 10,00',
    fmtPct:()=> '1,00%', fmtBig:()=> '10',
    finite:value=>value!=null&&Number.isFinite(Number(value)),
    mlScore:()=> '0',mlReturn:()=> '0%',BR:'pt-BR',
    mlExpectedReturn:()=> '0',mlRankMovement:()=>'',mlStatusClass:()=>'',renderMlPerformanceChart:()=>{},
    trendIcon:()=>'',scoreBar:()=>'',relativeTone:()=>'',metric:()=>'',sectorColor:()=> '#2563EB',
    hybridSettings:{weights:{acoes_top20:.3,fiis_top20:.3}},
    fullAssetName:()=>'',signed:()=> '0',fmtCryptoPrice:()=> 'R$ 10,00',changeMarkup:()=>'',
  });
  vm.runInContext(lines.find(line=>line.startsWith('    const escapeAttr =')), context);
  for (const name of ['recurringCard','recurringCsvRows','syncRecurringScroll','renderRecorrentes','fmtDateShort','mlAssetCell','renderMlChampionPortfolios',
                      'renderMlModelsTables','renderFiiSectorLegend','cardFii','cardAcao',
                      'renderCards','hybridTickers','renderHybridHoldings','renderFx','loadLiveMarketFallback']) {
    vm.runInContext(source(name), context);
  }
  return {context, elements};
}

const cases = [
  ['ticker recorrente', m=>({recorrentes:{acoes:[{ticker:m}]}}), 'renderRecorrentes()', 'recorrentes-acoes-grid'],
  ['alias ticker recorrente', m=>({recorrentes:{fiis:[{Ticker:m}]}}), 'renderRecorrentes()', 'recorrentes-fiis-grid'],
  ['empresa recorrente', m=>({recorrentes:{acoes:[{ticker:'TEST3',empresa:m}]}}), 'renderRecorrentes()', 'recorrentes-acoes-grid'],
  ['setor recorrente', m=>({recorrentes:{fiis:[{ticker:'TEST11',setor:m}]}}), 'renderRecorrentes()', 'recorrentes-fiis-grid'],
  ['ticker ML', m=>({modelos_ml:{ranking:{acoes:[{Tipo:'ACAO',Ticker:m}]}}}), 'renderMlModelsTables()', 'mlRankingBody'],
  ['nome ML', m=>({modelos_ml:{ranking:{acoes:[{Tipo:'ACAO',Ticker:'TEST3',Nome:m}]}}}), 'renderMlModelsTables()', 'mlRankingBody'],
  ['legenda FII', m=>({fiis:[{SETOR:m}]}), 'renderFiiSectorLegend(state.data.fiis)', 'fiiSectorLegend'],
  ['ticker ação', m=>({acoes:[{'Ação':m}]}), 'renderCards("acoes")', 'acoesGrid'],
  ['nome ação', m=>({acoes:[{'Ação':'TEST3',Empresa:m}]}), 'renderCards("acoes")', 'acoesGrid'],
  ['ticker FII', m=>({fiis:[{FUNDOS:m}]}), 'renderCards("fiis")', 'fiisGrid'],
  ['setor FII', m=>({fiis:[{FUNDOS:'TEST11',SETOR:m}]}), 'renderCards("fiis")', 'fiisGrid'],
  ['ticker híbrida exportado', m=>({carteira_vs:{carteira_hibrida:{ativos:{acoes_top20:{tickers:[m]}}}}}), 'renderHybridHoldings({})', 'hybridHoldings'],
  ['ticker híbrida fallback', m=>({fiis:[{FUNDOS:m}]}), 'renderHybridHoldings({})', 'hybridHoldings'],
  ['par de câmbio', m=>({indicadores:{cambio:{['USD/'+m]:{valor:10}}}}), 'renderFx()', 'fxGrid'],
  ['nome cripto', m=>({indicadores:{cripto:[{nome:m,preco_brl:10}]}}), 'renderFx()', 'fxGrid'],
  ['símbolo cripto', m=>({indicadores:{cripto:[{simbolo:m,preco_brl:10}]}}), 'renderFx()', 'fxGrid'],
  ['ranking cripto', m=>({indicadores:{cripto:[{ranking_market_cap:m,preco_brl:10}]}}), 'renderFx()', 'fxGrid'],
];

for (const [label, makeData, code, id] of cases) {
  test(`${label}: metadados são texto, inclusive entidades em atributos`, () => {
    for (const marker of ['<img src=x onerror="&#97;&#108;&#101;&#114;&#116;(1)">', '<svg onload="1">']) {
      const {context, elements} = renderingContext(makeData(marker));
      vm.runInContext(code, context);
      assert.doesNotMatch(elements[id].innerHTML, /<(?:img|svg)\b/i);
      assert.match(elements[id].innerHTML, /&lt;(?:img|svg)/i);
    }
  });
}

test('cards recorrentes mantêm a posição quando filtrados e exportam a lista completa', () => {
  const acoes=Array.from({length:6},(_,i)=>({ticker:`ACAO${i}`,empresa:'Companhia',score_medio:80,ultima_aparicao:'2026-11-23'}));
  const fiis=[{Ticker:'TEST11',ultima_aparicao:'<img src=x>'}];
  const {context,elements}=renderingContext({recorrentes:{acoes,fiis}});
  vm.runInContext('renderRecorrentes()',context);
  assert.doesNotMatch(elements['recorrentes-fiis-grid'].innerHTML, /<img|Invalid Date/);
  assert.match(elements['recorrentes-acoes-grid'].innerHTML, /23\/11\/2026/);
  const grid=elements['recorrentes-acoes-grid'];
  assert.match(grid.innerHTML, /ACAO5/);
  grid.clientWidth=400;
  grid.scrollWidth=1600;
  grid.scrollLeft=600;
  vm.runInContext('syncRecurringScroll(document.getElementById("recorrentes-acoes-grid"), document.getElementById("recorrentes-acoes-scroll"))',context);
  const slider=elements['recorrentes-acoes-scroll'];
  assert.equal(slider.value,'50');
  assert.equal(slider.hidden,false);
  const search=elements['recorrentes-acoes-search'];
  search.value='acao5';
  grid.scrollWidth=400;
  search.oninput();
  assert.match(grid.innerHTML, /Posição 6/);
  assert.doesNotMatch(grid.innerHTML, /ACAO0/);
  assert.equal(grid.scrollLeft,0);
  assert.equal(slider.value,'0');
  assert.equal(slider.hidden,true);
  const csv=vm.runInContext('recurringCsvRows(state.data.recorrentes.acoes,state.data.recorrentes.fiis)',context);
  assert.equal(csv.length,7);
  assert.equal(csv[1][7],'TEST11');
});

test('timestamp de câmbio é escapado mesmo depois de truncado', () => {
  const {context, elements} = renderingContext({indicadores:{cambio:{'USD/BRL':{valor:10,atualizado_em:'<b>X</b>'}}}});
  vm.runInContext('renderFx()', context);
  assert.doesNotMatch(elements.fxGrid.innerHTML, /<b>X<\/b>/);
  assert.match(elements.fxGrid.innerHTML, /&lt;b&gt;X&lt;\/b&gt;/);
});

test('texto legítimo e preço conservam o conteúdo', () => {
  const {context, elements} = renderingContext({acoes:[{'Ação':'TEST3',Empresa:'A&B "Holding" <Classe> D\'Agua'}]});
  vm.runInContext('renderCards("acoes")', context);
  assert.match(elements.acoesGrid.innerHTML, /TEST3/);
  assert.match(elements.acoesGrid.innerHTML, /A&amp;B &quot;Holding&quot; &lt;Classe&gt; D'Agua/);
  const cell = vm.runInContext('mlAssetCell({Ticker:"TEST3",Nome:"Empresa",preco_atual:10})', context);
  assert.match(cell, /R\$ 10,00/);
});

test('fallback ao vivo usa os mesmos destinos protegidos e normaliza ranking', async () => {
  const marker = '<img src=x onerror="1">';
  const {context, elements} = renderingContext({});
  context.state.marketFallbackAttempted = false;
  context.fetch = async url => ({ok:true,json:async()=>url.includes('coingecko')
    ? [{name:marker,symbol:marker,market_cap_rank:marker,current_price:10}]
    : {USD:{code:'USD',codein:marker,bid:'10',create_date:'<b>X</b>'}}});
  await vm.runInContext('loadLiveMarketFallback()', context);
  assert.doesNotMatch(elements.fxGrid.innerHTML, /<(?:img|b)\b/i);
  assert.equal(context.state.data.indicadores.cripto[0].ranking_market_cap, 1);
});


test('modelo de diversificação preserva os marcos e o benefício marginal decrescente', () => {
  const context = vm.createContext({});
  vm.runInContext(source('diversificationRisk'), context);
  const risk = context.diversificationRisk;
  for (const [n, remaining, removed] of [[1,100,0],[5,20,80],[10,10,90],[20,5,95],[100,1,99]]) {
    assert.equal(risk(n).remaining, remaining);
    assert.equal(risk(n).removed, removed);
  }
  assert.ok(Math.abs(risk(17).remaining - 5.882352941176471) < 1e-12);
  for (let n = 1; n < 99; n++) {
    assert.ok(risk(n).remaining > risk(n+1).remaining);
    assert.ok(risk(n).remaining - risk(n+1).remaining > risk(n+1).remaining - risk(n+2).remaining);
    assert.ok(Math.abs(risk(n).remaining + risk(n).removed - 100) < 1e-12);
  }
  for (const invalid of [0,-1,1.5,NaN,Infinity]) assert.equal(risk(invalid), null);
});

test('CSV do modelo identifica número de ativos e mantém todos os 100 pontos', () => {
  const context = vm.createContext({});
  vm.runInContext(source('diversificationRisk'), context);
  vm.runInContext(source('chartCsvRows'), context);
  const points = Array.from({length:100}, (_,index)=>context.diversificationRisk(index+1));
  const chart = {
    config:{type:'line'},
    data:{labels:points.map(point=>point.assets),datasets:[{label:'Modelo teórico 100/n',data:points.map(point=>point.remaining)}]},
    options:{scales:{x:{type:'linear',title:{text:'Número de ativos (n)'}},y:{title:{text:'Risco diversificável (%)'}}}},
  };
  const rows = context.chartCsvRows(chart);
  assert.equal(rows.length, 101);
  assert.equal(rows[0][0], 'Número de ativos (n)');
  assert.match(rows[0][1], /Modelo teórico.*Risco diversificável/);
  assert.equal(rows[1][0], 1); assert.equal(rows[1][1], 100);
  assert.equal(rows[20][0], 20); assert.equal(rows[20][1], 5);
  assert.equal(rows[100][0], 100); assert.equal(rows[100][1], 1);
});


test('macro semanal conserva valores mensais e suas referências sem antecipar dados', () => {
  const context=vm.createContext({finite:value=>value!=null&&Number.isFinite(Number(value))});
  for(const name of ['seriesMap','alignSeriesToLabels','seriesReferenceDates','macroDataset']) vm.runInContext(source(name),context);
  const monthly=[{data:'2026-08-01',valor:4.5},{data:'2026-09-01',valor:4.8},{data:'2026-11-01',valor:9}];
  const original=JSON.stringify(monthly);
  const labels=['2026-07-26','2026-08-02','2026-08-30','2026-09-06','2026-10-26'];
  const dataset=context.macroDataset('IPCA 12M',monthly,labels);
  assert.deepEqual(Array.from(dataset.data),[null,4.5,4.5,4.8,4.8]);
  assert.deepEqual(Array.from(dataset.referenceDates),[null,'2026-08-01','2026-08-01','2026-09-01','2026-09-01']);
  assert.equal(dataset.stepped,'after');
  assert.equal(JSON.stringify(monthly),original);
});

test('CSV macro exporta a data mensal original ao lado da observação semanal', () => {
  const context=vm.createContext({});
  vm.runInContext(source('chartCsvRows'),context);
  const rows=context.chartCsvRows({config:{type:'line'},data:{labels:['2026-10-26'],datasets:[{label:'IPCA 12M',data:[4.8],referenceDates:['2026-09-01']}]},options:{scales:{y:{title:{text:'Taxa (%)'}}}}});
  assert.deepEqual(Array.from(rows[0]),['Data','IPCA 12M · Taxa (%)','Referência original · IPCA 12M']);
  assert.deepEqual(Array.from(rows[1]),['2026-10-26',4.8,'2026-09-01']);
});

test('nota das fontes da híbrida distingue CDI coletado e CDI mantido', () => {
  const context=vm.createContext({finite:value=>value!=null&&Number.isFinite(Number(value)),fmtDateShort:value=>value});
  vm.runInContext(source('seriesEndDate'),context);
  vm.runInContext(source('hybridCoverageNote'),context);
  const payload={data:'2026-10-26',carteira_vs:{carteira_hibrida:{fim:'2026-10-19'}},benchmarks:{CDI:[{data:'2026-10-23',valor:115}]}};
  const note=context.hybridCoverageNote(payload);
  assert.match(note,/CDI até 2026-10-23/);
  payload.carteira_vs.carteira_hibrida.fim='2026-10-26';
  const fallback=context.hybridCoverageNote(payload);
  assert.match(fallback,/CDI: último acumulado disponível de 2026-10-23, mantido até 2026-10-26/);
  assert.match(fallback,/sem estimativa de juros/);
  payload.benchmarks.CDI.push({data:'2026-10-27',valor:999});
  assert.equal(context.hybridCoverageNote(payload),fallback);
  payload.benchmarks.CDI.push({data:'2026-10-26',valor:116});
  assert.equal(context.hybridCoverageNote(payload),'');
});


test('a comparação do ML aguarda o snapshot semanal e atualiza a tabela já visível', async () => {
  const prev = {Tipo:'ACAO',Ticker:'TEST3',rank_modelo:9};
  const rec = {...prev,rank_modelo:3};
  const day='2026-12-28', prior='2026-12-21';
  let renders=0;
  const context=vm.createContext({
    state:{data:{data:day},selectedDate:day,allDates:[prior,'2026-12-24',day],
      snapshotCache:{'2026-12-24':{data:'2026-12-24'}}},
    fetch:async url=>{assert.equal(url,'data/'+prior+'.json');
      return {ok:true,json:async()=>({data:prior,modelos_ml:{ranking:{acoes:[prev]}}})};},
    renderOverviewChanges(){},renderMlModelsTables(){renders++;},
  });
  for(const name of ['dateMinus','closestDateOnOrBefore','previousSnapshot','mlRankMovement','preloadOverviewComparison']){
    vm.runInContext(source(name),context);
  }
  assert.match(context.mlRankMovement(rec),/>s\/d</);
  await context.preloadOverviewComparison();
  assert.equal(renders,1);
  assert.match(context.mlRankMovement(rec),/>↑6</);
  assert.match(context.mlRankMovement({...rec,rank_modelo:10}),/>↓1</);
  assert.match(context.mlRankMovement(prev),/>=</);
  assert.match(context.mlRankMovement({...rec,Ticker:'TEST4'}),/>fora</);
  assert.match(context.mlRankMovement({...rec,Tipo:'FII'}),/>s\/d</);
});
