// Exercises the JavaScript shipped in the dashboard, without network or a browser.
const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const path=require('node:path');
const html=fs.readFileSync(path.join(__dirname,'../docs/index.html'),'utf8');
const between=(start,end)=>html.slice(html.indexOf(start),html.indexOf(end,html.indexOf(start)));

function loadDashboard(data=fixture()){
  class Element{
    constructor(dataset={}){this.dataset=dataset;this.value='';this.innerHTML='';this.textContent='';this.hidden=false;this.children=[];this.attributes={};this.listeners={};}
    setAttribute(name,value){this.attributes[name]=value;}
    addEventListener(name,fn){(this.listeners[name]??=[]).push(fn);}
    removeEventListener(name,fn){this.listeners[name]=(this.listeners[name]||[]).filter(listener=>listener!==fn);}
    getRootNode(){return context.document;}
    setSelectionRange(start,end){this.selectionStart=start;this.selectionEnd=end;}
    edit(text,start=0,end=this.value.length){
      context.document.activeElement=this;
      this.setSelectionRange(start,end);
      this.dispatch('keydown',{key:'Unidentified'});
      let prevented=false;
      this.dispatch('beforeinput',{cancelable:true,inputType:'insertText',data:text,preventDefault:()=>{prevented=true;}});
      if(prevented) return;
      this.value=this.value.slice(0,start)+text+this.value.slice(end);
      this.setSelectionRange(start+text.length,start+text.length);
      this.dispatch('input');
    }
    querySelectorAll(selector){return selector==='[data-hybrid-preset]'?presets:[];}
    dispatch(name,event={}){this.listeners[name]?.forEach(listener=>listener(event));}
  }
  const keys=['acoes_top20','fiis_top20','cdi','ivvb11'];
  const presets=['agressivo','meio_agressivo','balanceado','conservador','muito_conservador'].map(key=>new Element({hybridPreset:key}));
  const inputs=keys.map(key=>new Element({hybridWeight:key}));
  const feet=keys.map(key=>new Element({hybridFoot:key}));
  const elements=Object.fromEntries(['hybridControls','hybridAmount','hybridWeightStatus','hybridProfileName','hybridResults','hybridAmountStatus','hybridSimulationNote','hybridSimulationSummary','hybridHoldings','hybridCompositionBody','hybridPortfolioNote','hybridUnavailable','hybridDistributionBar','hybridDistributionLegend',...keys.map(key=>`hybridSimulation-${key}`)].map(id=>[id,new Element()]));
  inputs.forEach((input,index)=>elements[`hybridWeight-${keys[index]}`]=input);
  const context=vm.createContext({
    state:{data,charts:{},chartWindows:{}},BR:'pt-BR',
    document:{getElementById:id=>elements[id],addEventListener:()=>{},removeEventListener:()=>{},querySelectorAll:selector=>({'[data-hybrid-preset]':presets,'[data-hybrid-weight]':inputs,'[data-hybrid-foot]':feet}[selector]||[])},
    getComputedStyle:()=>({getPropertyValue:()=>''}),
    setTimeout:()=>1,clearTimeout:()=>{},
    ensureChartPeriodControls:()=>{},
    makeChart:(id,config)=>context.chart=config,baseOptions:options=>options,
    axisTitle:()=>({}),chartMaxTicks:()=>6,diffPhrase:()=>'',
    emptyPortfolioChart:()=>{context.chart=null;}
  });
  vm.runInContext(fs.readFileSync(path.join(__dirname,'../docs/assets/vendor/imask-7.6.1.min.js'),'utf8'),context);
  vm.runInContext([
    between('    const fmtNum =','    function mergeDeep'),
    between('    function normalizeSeries','    function emptyLineChart'),
    between('    function portfolioComparisonData','    function legacyFiisBacktestComparison'),
    between('    function fmtDateShort','    function todayIsoLocal'),
    between('    function seriesEndDate','    function renderMacroChart'),
    between('    function lastNumeric','    function diffPhrase'),
    between('    function portfolioSummaryText','const CHART_PERIODS'),
    between('const CHART_PERIODS','    function ensureChartPeriodControls'),
    between('    function alignedReturnForWindow','    function fmtCryptoPrice')
  ].join('\n'),context);
  return {context,elements,presets,inputs,feet,run:code=>vm.runInContext(code,context)};
}
function fixture(){
  return {data:'2026-01-16',acoes:[{'Ação':'AAAA3','Preço':10},{'Ação':'BBBB4','Preço':25}],fiis:[{FUNDOS:'CCCC11','PREÇO ATUAL (R$)':20}],benchmarks:{IVVB11:[{data:'2026-01-16',valor:50}]}};
}
function history(){
  const dates=['2026-01-02','2026-01-09','2026-01-16'];
  const components=['acoes_top20','fiis_top20','cdi','ivvb11'].map(key=>({chave:key,nome:key,serie:dates.map((date,index)=>({data:date,valor:key==='acoes_top20'?[100,110,99][index]:100}))}));
  return {disponivel:true,componentes:components,serie:dates.map(data=>({data,valor:100})),comparativos:{},ativos:{}};
}
const close=(actual,expected,epsilon=1e-8)=>assert.ok(Math.abs(actual-expected)<epsilon,`${actual} != ${expected}`);

test('allocation tooltips use the same holdings, budget and cash as the purchase simulation',()=>{
  const {run,elements}=loadDashboard();
  run('renderHybridPortfolio()');
  const bar=elements.hybridDistributionBar.innerHTML;
  assert.match(bar,/AAAA3, BBBB4/);
  assert.match(bar,/Valor-alvo: R\$\s3\.000,00/);
  assert.match(bar,/Aplicado na simulação: R\$\s3\.000,00/);
  assert.match(elements.hybridDistributionLegend.innerHTML,/data-tooltip-trigger/);
  elements.hybridAmount.edit('500,00');
  assert.match(elements.hybridDistributionBar.innerHTML,/Informe um aporte válido/);
  assert.doesNotMatch(elements.hybridDistributionBar.innerHTML,/Valor-alvo:/);
});

test('all inline scripts compile',()=>{
  const scripts=[...html.matchAll(/<script\b[^>]*>([\s\S]*?)<\/script>/g)];
  scripts.forEach((match,index)=>new vm.Script(match[1],{filename:`dashboard-script-${index}`}));
});

test('missing hybrid history never plots a fictitious 100% return',()=>{
  const {run,context,elements}=loadDashboard();
  run(between('    function emptyPortfolioChart','    function addAiInsight'));
  run('emptyPortfolioChart("hybridPortfolioChart","hybridPortfolioNote","Sem histórico suficiente para: CDI")');
  assert.equal(elements.hybridPortfolioNote.textContent,'Sem histórico suficiente para: CDI');
  assert.equal(context.chart.data.labels.length,0);
  assert.equal(context.chart.data.datasets.length,0);
});

test('five presets total 100%, preserve balanced and increase CDI progressively',()=>{
  const {run}=loadDashboard();
  assert.equal(run('Object.keys(HYBRID_PRESETS).length'),5);
  assert.equal(run('Object.values(HYBRID_PRESETS).every(p=>validHybridWeights(p.weights))'),true);
  assert.equal(run('JSON.stringify(HYBRID_PRESETS.balanceado.weights)'),JSON.stringify({acoes_top20:.3,fiis_top20:.3,cdi:.2,ivvb11:.2}));
  assert.equal(run('Object.values(HYBRID_PRESETS).map(p=>p.weights.cdi).join(",")'),'0.05,0.1,0.2,0.55,0.8');
});

test('BRL mask separates the numeric value from Brazilian formatting',()=>{
  const {context,run}=loadDashboard();
  run('const mask=createHybridAmountMask(document.getElementById("hybridAmount"))');
  for(const [text,value,formatted] of [['10.000,00',10000,'10.000,00'],['R$ 1.234,56',1234.56,'1.234,56'],['10000',10000,'10.000,00'],['1.000',1000,'1.000,00']]){
    context.input=text;
    run('mask.value=input');
    assert.equal(run('mask.typedValue'),value);
    assert.equal(run('mask.value'),formatted);
  }
});

test('currency edits regroup thousands, preserve the caret and update simulation values',()=>{
  for(const [text,start,end,expected,value,caret] of [
    ['5',0,0,'510.000,00',510000,1],
    ['5',4,4,'100.500,00',100500,5],
    ['5',6,6,'100.005,00',100005,7],
    ['9',7,8,'10.000,90',10000.9,8],
    ['9',7,7,'10.000,90',10000.9,8],
    ['9',8,8,'10.000,09',10000.09,9],
    ['',1,2,'1.000,00',1000,1],
    ['250',0,2,'250.000,00',250000,3]
  ]){
    const {run,elements}=loadDashboard(); run('renderHybridPortfolio()');
    elements.hybridAmount.edit(text,start,end);
    assert.equal(elements.hybridAmount.value,expected);
    assert.equal(elements.hybridAmount.selectionStart,caret);
    assert.equal(run('hybridSettings.amount'),value);
    assert.equal(elements.hybridAmount.attributes['aria-invalid'],'false');
  }
});

test('currency input accepts paste and intermediate edits, then pads cents on blur',()=>{
  const {run,elements}=loadDashboard(); run('renderHybridPortfolio()');
  const input=elements.hybridAmount;
  for(const [text,value] of [['R$ 25.678,90',25678.9],['25678.90',25678.9],['25.678',25678],['1000000000001',null],['',null]]){
    input.edit(text);
    assert.equal(run('hybridSettings.amount'),value,text);
  }
  for(const digit of '1234') input.edit(digit,input.value.length,input.value.length);
  assert.equal(input.value,'1.234');
  assert.equal(run('hybridSettings.amount'),1234);
  input.dispatch('blur');
  assert.equal(input.value,'1.234,00');
});

test('purchase quantities use snapshot prices, whole units and direct CDI allocation',()=>{
  const {run}=loadDashboard();
  const result=run('buildHybridSimulation(state.data,HYBRID_TARGET_WEIGHTS,1000)');
  assert.equal(result.totalCents,100000);
  assert.equal(result.cdiCents,20000);
  assert.equal(result.securitiesCents,80000);
  assert.equal(result.remainingCents,0);
  assert.equal(result.groups[0].rows[0].quantity,15);
  assert.equal(result.groups[0].rows[1].quantity,6);
  assert.equal(result.groups[1].rows[0].quantity,15);
  assert.equal(result.groups[3].rows[0].quantity,4);
});

test('all presets conserve cents, never exceed an asset target, and keep residual cash',()=>{
  const {context,run}=loadDashboard();
  for(const amount of [1000,1000.01,1000.02,1000.03,1234.56,10000.01,1000000000000]){
    context.amount=amount;
    const results=run('Object.values(HYBRID_PRESETS).map(p=>buildHybridSimulation(state.data,p.weights,amount))');
    for(const result of results){
      assert.equal(result.totalCents,Math.round(amount*100));
      assert.equal(result.investedCents+result.remainingCents,result.totalCents);
      assert.equal(result.groups.reduce((sum,group)=>sum+group.budgetCents,0),result.totalCents);
      for(const row of result.groups.flatMap(group=>group.rows)){
        assert.equal(row.investedCents+row.remainingCents,row.targetCents);
        assert.ok(row.remainingCents>=0);
        if(row.quantity!==null) assert.ok(Number.isInteger(row.quantity));
      }
    }
  }
});

test('missing prices and compositions stay in cash; IVVB11 never uses a future quote or base 100',()=>{
  const data=fixture();
  data.acoes[0]['Preço']=null;
  data.fiis=[];
  data.benchmarks.IVVB11=[{data:'2026-01-17',valor:1}];
  data.carteira_vs={carteira_hibrida:history()};
  const {run}=loadDashboard(data);
  const result=run('buildHybridSimulation(state.data,HYBRID_TARGET_WEIGHTS,1000)');
  assert.equal(result.remainingCents,65000);
  assert.equal(result.groups[0].rows[0].quantity,null);
  assert.equal(result.groups[1].rows[0].ticker,null);
  assert.equal(result.groups[3].rows[0].priceCents,null);
  assert.equal(result.groups[3].rows[0].investedCents,0);
});

test('latest IVVB11 quote on or before snapshot is used regardless of series order',()=>{
  const data=fixture();
  data.benchmarks.IVVB11=[{data:'2026-01-15',valor:40},{data:'2026-01-17',valor:1},{data:'2026-01-14',valor:20}];
  const {run}=loadDashboard(data);
  const row=run('buildHybridSimulation(state.data,HYBRID_TARGET_WEIGHTS,1000).groups[3].rows[0]');
  assert.equal(row.quantity,5);
  assert.equal(row.quoteDate,'2026-01-15');
  assert.equal(row.priceCents,4000);
});

test('invalid and zero-sum allocations do not produce a simulation',()=>{
  const {run}=loadDashboard();
  for(const weights of ['{acoes_top20:0,fiis_top20:0,cdi:0,ivvb11:0}','{acoes_top20:-.1,fiis_top20:.3,cdi:.6,ivvb11:.2}','{acoes_top20:NaN,fiis_top20:.3,cdi:.2,ivvb11:.2}']){
    assert.equal(run(`buildHybridSimulation(state.data,${weights},1000)`),null);
  }
  assert.equal(run('buildHybridSimulation(state.data,HYBRID_TARGET_WEIGHTS,null)'),null);
  assert.equal(run('buildHybridSimulation(state.data,HYBRID_TARGET_WEIGHTS,0)'),null);
  assert.equal(run('buildHybridSimulation(state.data,HYBRID_TARGET_WEIGHTS,999.99)'),null);
});

test('100% CDI works and zero-weight blocks never buy units',()=>{
  const {run}=loadDashboard();
  const result=run('buildHybridSimulation(state.data,{acoes_top20:0,fiis_top20:0,cdi:1,ivvb11:0},1123.45)');
  assert.equal(result.cdiCents,112345);
  assert.equal(result.securitiesCents,0);
  assert.equal(result.remainingCents,0);
});

test('custom percentages use whole points and require an exact 100% total',()=>{
  const {run}=loadDashboard();
  assert.equal(run('validHybridWeights({acoes_top20:.33,fiis_top20:.33,cdi:.17,ivvb11:.17})'),true);
  assert.equal(run('validHybridWeights({acoes_top20:.3333,fiis_top20:.3333,cdi:.1667,ivvb11:.1667})'),false);
  assert.equal(run('validHybridWeights({acoes_top20:.33333,fiis_top20:.33333,cdi:.16667,ivvb11:.16667})'),false);
  assert.equal(run('validHybridWeights({acoes_top20:.3,fiis_top20:.3,cdi:.2,ivvb11:.200000001})'),false);
  const result=run('buildHybridSimulation(state.data,{acoes_top20:.33,fiis_top20:.33,cdi:.17,ivvb11:.17},9999.99)');
  assert.equal(result.investedCents+result.remainingCents,999999);
});

test('increasing a weight takes one point from the largest other block; decreasing returns it',()=>{
  const {run}=loadDashboard();
  const up=run('rebalanceHybridWeights(HYBRID_TARGET_WEIGHTS,"acoes_top20",31)');
  close(up.acoes_top20,.31); close(up.fiis_top20,.29); close(up.cdi,.2); close(up.ivvb11,.2);
  const down=run('rebalanceHybridWeights(HYBRID_TARGET_WEIGHTS,"cdi",19)');
  close(down.acoes_top20,.31); close(down.fiis_top20,.3); close(down.cdi,.19); close(down.ivvb11,.2);
  // The changed block stays selected even when it is already the largest.
  const largest=run('rebalanceHybridWeights(HYBRID_PRESETS.agressivo.weights,"acoes_top20",46)');
  close(largest.acoes_top20,.46); close(largest.ivvb11,.29);
});

test('typed jumps reevaluate the largest donor and can reach 0% or 100% without negative weights',()=>{
  const {context,run}=loadDashboard();
  const jump=run('rebalanceHybridWeights(HYBRID_TARGET_WEIGHTS,"cdi",23)');
  close(jump.acoes_top20,.28); close(jump.fiis_top20,.29); close(jump.cdi,.23);
  for(const key of ['acoes_top20','fiis_top20','cdi','ivvb11']){
    context.key=key;
    for(let target=0;target<=100;target++){
      context.target=target;
      assert.equal(run('validHybridWeights(rebalanceHybridWeights(HYBRID_TARGET_WEIGHTS,key,target))'),true);
      close(run('rebalanceHybridWeights(HYBRID_TARGET_WEIGHTS,key,target)[key]'),target/100);
    }
  }
  run('hybridSettings.weights=rebalanceHybridWeights(HYBRID_TARGET_WEIGHTS,"cdi",100)');
  const fromZero=run('rebalanceHybridWeights(hybridSettings.weights,"acoes_top20",1)');
  close(fromZero.acoes_top20,.01); close(fromZero.cdi,.99);
  for(const target of [-1,101,20.5,NaN]){
    context.target=target;
    assert.equal(run('rebalanceHybridWeights(HYBRID_TARGET_WEIGHTS,"cdi",target)'),null);
  }
});

test('historical returns drift without new deposits and contributions reconcile',()=>{
  const {context,run}=loadDashboard();
  context.hybrid=history();
  const result=run('calculateHybridHistory(hybrid.componentes,hybrid.serie.map(row=>row.data),HYBRID_TARGET_WEIGHTS)');
  close(result.weightedReturn[1],3);
  close(result.weightedReturn[2],-.3);
  close(Object.values(result.componentReturns.contributions).reduce((a,b)=>a+b,0),-.3);
  const aggressive=run('calculateHybridHistory(hybrid.componentes,hybrid.serie.map(row=>row.data),HYBRID_PRESETS.agressivo.weights)');
  close(aggressive.weightedReturn[2],-.45);
  const window=run('calculateHybridHistory(hybrid.componentes,hybrid.serie.slice(1).map(row=>row.data),HYBRID_TARGET_WEIGHTS)');
  close(window.weightedReturn[0],0);
  close(window.weightedReturn[1],-3);
});

test('missing active history does not display a partial total; zero-weight history is optional',()=>{
  const {context,run}=loadDashboard();
  context.hybrid=history();
  run('hybrid.componentes[3].serie=[]');
  const missing=run('calculateHybridHistory(hybrid.componentes,hybrid.serie.map(row=>row.data),HYBRID_TARGET_WEIGHTS)');
  assert.ok(missing.weightedReturn.every(value=>value===null));
  assert.equal(missing.componentReturns.contributions.acoes_top20,null);
  const cdi=run('calculateHybridHistory(hybrid.componentes,hybrid.serie.map(row=>row.data),{acoes_top20:0,fiis_top20:0,cdi:1,ivvb11:0})');
  assert.ok(cdi.weightedReturn.every(value=>value===0));
});

test('balanced history uses only source components even on legacy weekly reset snapshots',()=>{
  const dates=JSON.parse(fs.readFileSync(path.join(__dirname,'../docs/data/index.json'),'utf8'));
  const data=JSON.parse(fs.readFileSync(path.join(__dirname,`../docs/data/${dates[0]}.json`),'utf8'));
  const {run}=loadDashboard(data);
  const result=run('calculateHybridHistory(state.data.carteira_vs.carteira_hibrida.componentes,state.data.carteira_vs.carteira_hibrida.serie.map(row=>row.data),HYBRID_TARGET_WEIGHTS)');
  const hybrid=data.carteira_vs.carteira_hibrida;
  result.weightedReturn.forEach((value,index)=>close(value,hybrid.componentes.reduce((sum,c)=>sum+c.peso_pct*(c.serie[index].valor/c.serie[0].valor-1),0),.001));
});

test('preset and input events update weights, holdings, purchases, table and chart together',()=>{
  const data=fixture(); data.carteira_vs={carteira_hibrida:history()};
  const {context,run,elements,presets,inputs,feet}=loadDashboard(data);
  run('renderHybridPortfolio()');
  presets[0].dispatch('click');
  assert.equal(inputs[0].value,'45');
  assert.equal(presets[0].attributes['aria-pressed'],'true');
  assert.equal(presets[2].attributes['aria-pressed'],'false');
  assert.match(elements.hybridHoldings.innerHTML,/22,50% por ativo/);
  assert.match(elements.hybridCompositionBody.innerHTML,/45,00%/);
  assert.match(elements['hybridSimulation-acoes_top20'].innerHTML,/225 ações/);
  assert.match(feet[0].innerHTML,/22,50% por ativo/);
  assert.match(context.chart.data.datasets[0].label,/Agressivo/);
  assert.equal(elements.hybridDistributionBar.attributes['aria-label'],'Ações BR: 45%; FIIs: 20%; CDI: 5%; IVVB11: 30%');
  assert.match(elements.hybridDistributionBar.innerHTML,/width:45%/);
  close(context.chart.data.datasets[0].data[2],-.45);
  inputs[0].value='40'; inputs[0].dispatch('input');
  assert.equal(elements.hybridResults.hidden,false);
  assert.equal(inputs[3].value,'35');
  assert.equal(elements.hybridDistributionBar.attributes['aria-label'],'Ações BR: 40%; FIIs: 20%; CDI: 5%; IVVB11: 35%');
  assert.match(elements.hybridWeightStatus.textContent,/Total: 100%/);
  inputs[2].value='10'; inputs[2].dispatch('input');
  assert.equal(elements.hybridResults.hidden,false);
  assert.equal(inputs[0].value,'35');
  assert.match(elements.hybridProfileName.textContent,/Personalizado/);
  elements.hybridAmount.edit('1.000,00');
  assert.match(elements['hybridSimulation-acoes_top20'].innerHTML,/17 ações/);
  elements.hybridAmount.edit('-1');
  assert.equal(elements.hybridAmount.attributes['aria-invalid'],'true');
  assert.match(elements['hybridSimulation-acoes_top20'].innerHTML,/Informe um aporte válido/);
  assert.equal(elements.hybridResults.hidden,false);
});

test('snapshot changes refresh purchase prices while retaining chosen allocation and amount',()=>{
  const {run,elements}=loadDashboard();
  run('renderHybridPortfolio(); hybridSettings.amount=1000; state.data.acoes[0]["Preço"]=20; renderHybridPortfolio()');
  assert.match(elements['hybridSimulation-acoes_top20'].innerHTML,/7 ações/);
  assert.match(elements.hybridSimulationSummary.innerHTML,/10,00/);
  assert.equal(run('hybridSettings.weights.acoes_top20'),.3);
});

test('fresh load defaults to R$ 10,000 and renders all four purchase lists without expanders',()=>{
  const {run,elements}=loadDashboard();
  run('renderHybridPortfolio()');
  assert.equal(elements.hybridAmount.value,'10.000,00');
  assert.equal(run('hybridSettings.amount'),10000);
  assert.match(elements['hybridSimulation-acoes_top20'].innerHTML,/<b>AAAA3F<\/b>/);
  assert.match(elements['hybridSimulation-acoes_top20'].innerHTML,/<b>BBBB4F<\/b>/);
  assert.match(elements['hybridSimulation-fiis_top20'].innerHTML,/<b>CCCC11<\/b>/);
  assert.match(elements['hybridSimulation-ivvb11'].innerHTML,/<b>IVVB11<\/b>/);
  for(const key of ['acoes_top20','fiis_top20','cdi','ivvb11']){
    const list=elements[`hybridSimulation-${key}`].innerHTML;
    assert.match(list,/<ul><li\b/);
    assert.doesNotMatch(list,/<details|<summary/);
  }
  run('state.data.acoes[0]["Preço"]=15;renderHybridPortfolio()');
  assert.match(elements['hybridSimulation-acoes_top20'].innerHTML,/<b>AAAA3<\/b>/);
  run('hybridSettings.weights={acoes_top20:0,fiis_top20:0,cdi:1,ivvb11:0};renderHybridPortfolio()');
  assert.doesNotMatch(elements['hybridSimulation-acoes_top20'].innerHTML,/<b>AAAA3F<\/b>/);
});

test('unfinished or invalid edits keep the valid 100% allocation and restore the input on blur',()=>{
  const {run,elements,inputs}=loadDashboard();
  run('renderHybridPortfolio()');
  inputs[0].value=''; inputs[0].dispatch('input');
  assert.equal(run('validHybridWeights(hybridSettings.weights)'),true);
  assert.equal(elements.hybridResults.hidden,false);
  assert.equal(inputs[0].attributes['aria-invalid'],'true');
  inputs[0].dispatch('blur');
  assert.equal(inputs[0].value,'30');
  assert.equal(inputs[0].attributes['aria-invalid'],'false');
  inputs[0].value='30.5'; inputs[0].dispatch('input');
  close(run('hybridSettings.weights.acoes_top20'),.3);
  assert.equal(inputs[0].value,'30');
  for(const invalid of ['-1','101','1e1','Infinity']){
    inputs[0].value=invalid; inputs[0].dispatch('input');
    assert.equal(inputs[0].value,'30');
    assert.equal(run('validHybridWeights(hybridSettings.weights)'),true);
  }
  inputs[0].value='31'; inputs[0].dispatch('input');
  close(run('hybridSettings.weights.acoes_top20'),.31);
  assert.equal(inputs[1].value,'29');
});

test('amounts below R$ 1,000 clear purchases and monetary estimates immediately',()=>{
  const data=fixture(); data.carteira_vs={carteira_hibrida:history()};
  const {run,elements}=loadDashboard(data);
  run('renderHybridPortfolio()');
  elements.hybridAmount.edit('999,99');
  assert.equal(elements.hybridAmount.attributes['aria-invalid'],'true');
  assert.match(elements.hybridAmountStatus.textContent,/pelo menos R\$ 1\.000,00/);
  assert.match(elements.hybridCompositionBody.innerHTML,/aporte mínimo/);
  assert.equal(elements.hybridSimulationSummary.innerHTML,'');
  elements.hybridAmount.edit('1.000,00');
  assert.equal(elements.hybridAmount.attributes['aria-invalid'],'false');
  assert.match(elements.hybridCompositionBody.innerHTML,/Saldo teórico/);
});

test('monetary results use historical contributions and update when the investment changes',()=>{
  const data=fixture(); data.carteira_vs={carteira_hibrida:history()};
  const {run,elements}=loadDashboard(data);
  run('renderHybridPortfolio()');
  assert.equal(run('hybridEstimatedCents(-.09,10000)'),-900);
  assert.equal(run('hybridEstimatedCents(3,10000)'),30000);
  assert.equal(run('hybridEstimatedCents(null,10000)'),null);
  assert.match(elements.hybridCompositionBody.innerHTML,/-R\$\s30,00/);
  assert.match(elements.hybridCompositionBody.innerHTML,/Saldo teórico: R\$\s9\.970,00/);
  elements.hybridAmount.edit('20.000,00');
  assert.match(elements.hybridCompositionBody.innerHTML,/-R\$\s60,00/);
  assert.match(elements.hybridCompositionBody.innerHTML,/Saldo teórico: R\$\s19\.940,00/);
  assert.equal((elements.hybridCompositionBody.innerHTML.match(/<td(?:\s|>)/g)||[]).length,30);
});

test('estimated distributions use equal weights and the selected duration, with no invented missing yields',()=>{
  const data=fixture();
  data.acoes[0]['Dividend Yield']=.02;
  data.acoes[1]['Dividend Yield']=.08;
  data.fiis[0]['DY (12M) ACUMULADO']=.12;
  const {run}=loadDashboard(data);
  assert.equal(run('estimateHybridProventos(state.data,"acoes_top20",10000,.3,365)'),15000);
  assert.equal(run('estimateHybridProventos(state.data,"fiis_top20",10000,.3,90)'),8877);
  assert.equal(run('estimateHybridProventos(state.data,"cdi",10000,.2,365)'),null);
  assert.equal(run('estimateHybridProventos(state.data,"fiis_top20",10000,.3,0)'),null);
  run('delete state.data.fiis[0]["DY (12M) ACUMULADO"]');
  assert.equal(run('estimateHybridProventos(state.data,"fiis_top20",10000,.3,365)'),null);
  assert.equal(run('estimateHybridProventos(state.data,"fiis_top20",10000,0,365)'),0);
});

test('every time-series chart starts at 3M and preserves a later explicit period selection',()=>{
  const {context,run}=loadDashboard();
  context.dates=['2025-01-01','2026-01-01','2026-06-01','2026-08-01','2026-09-01'];
  for(const chartId of ['hybridPortfolioChart','proxyFiisChart','proxyAcoesChart','overviewFiisBacktestChart','overviewAcoesBacktestChart','marketChart','macroChart','mlPerformanceChart']){
    context.chartId=chartId;
    assert.equal(run('filteredLabelsForPeriod(dates,chartId).join(",")'),'2026-06-01,2026-08-01,2026-09-01');
    assert.equal(run('state.chartWindows[chartId]'),'3M');
  }
  assert.equal(run('defaultChartPeriod([])'),'3M');
  run('state.chartWindows.hybridPortfolioChart="ALL"');
  assert.equal(run('filteredLabelsForPeriod(dates,"hybridPortfolioChart").length'),5);
});

test('market, macro and ML renderers apply the selected time window and retain matching metadata',()=>{
  const {context,run}=loadDashboard();
  context.series=[{data:'2026-01-01',valor:100},{data:'2026-08-01',valor:120},{data:'2026-09-01',valor:132}];
  context.benchmarkBase100=()=>context.series;
  context.state.selectedDate='2026-09-01';
  context.state.returns={indices:{series:{IBOV:context.series,IFIX:context.series}}};
  context.state.data.indicadores={selic:context.series};
  vm.runInContext(between('    function base100ToReturn','    function renderProxyCharts'),context);
  run('renderMarketChart()');
  assert.equal(context.chart.data.labels.join(','),'2026-08-01,2026-09-01');
  close(context.chart.data.datasets[0].data[0],0);
  close(context.chart.data.datasets[0].data[1],10);
  run('renderMacroChart()');
  assert.equal(context.chart.data.labels.join(','),'2026-08-01,2026-09-01');
  assert.equal(context.chart.data.datasets[0].data.join(','),'120,132');
  context.RADAR_FONT_FAMILY='Arial';
  context.fmtDateShort=date=>date;
  context.mlEvolutionData=()=>({
    labels:context.series.map(row=>row.data),
    datasets:[{label:'Ridge',data:[1,2,3],metaRows:context.series.map(row=>({Data_Resultado:row.data}))}],
    metric:{format:value=>String(value),axis:'Retorno'},realized:true
  });
  vm.runInContext(between('    function mlEvolutionStat','    function previousSnapshot'),context);
  run('renderMlPerformanceChart()');
  assert.equal(context.chart.data.labels.join(','),'2026-08-01,2026-09-01');
  assert.equal(context.chart.data.datasets[0].data.join(','),'2,3');
  assert.equal(context.chart.data.datasets[0].metaRows[0].Data_Resultado,'2026-08-01');
  run('state.chartWindows.marketChart="ALL";renderMarketChart()');
  assert.equal(context.chart.data.labels.length,3);
});

test('weekly labels retain the last real observation per Monday-to-Sunday week',()=>{
  const {run}=loadDashboard();
  assert.equal(run('weeklyLabels(["2026-01-04","2025-12-29","2026-01-02","2026-01-05","2026-01-07","2026-01-07","2026-01-19"]).join(",")'),'2026-01-04,2026-01-07,2026-01-19');
  assert.equal(run('weeklyLabels([]).length'),0);
});

test('month windows clamp month-end dates and include the requested 24-month boundary',()=>{
  const {run}=loadDashboard();
  assert.equal(run('dateMinusMonths("2024-03-31",1)'),'2024-02-29');
  assert.equal(run('dateMinusMonths("2026-03-31",1)'),'2026-02-28');
  assert.equal(run('dateMinusMonths("2026-10-07",24)'),'2024-10-07');
  assert.equal(run('Object.keys(CHART_PERIODS).join(",")'),'1M,3M,6M,12M,18M,24M,ALL');
});

test('weekly alignment uses preceding observations, retains zero, and never reads future prices',()=>{
  const {run}=loadDashboard();
  assert.equal(run('JSON.stringify(alignSeriesToLabels([{data:"2026-01-02",valor:100},{data:"2026-01-06",valor:105},{data:"2026-01-12",valor:120}],["2026-01-01","2026-01-05","2026-01-09"],{fillForward:true}))'),'[null,100,105]');
  assert.equal(run('JSON.stringify(alignSeriesToLabels([{data:"2026-01-02",valor:0}],["2026-01-05"],{fillForward:true}))'),'[0]');
});

test('weekly hybrid display preserves changes inside each sleeve',()=>{
  const data=fixture();
  const dates=['2026-01-02','2026-01-05','2026-01-06','2026-01-09','2026-01-16'];
  const levels=[100,110,99,100,120];
  const components=['acoes_top20','fiis_top20','cdi','ivvb11'].map(chave=>({chave,serie:dates.map((data,index)=>({data,valor:chave==='acoes_top20'?levels[index]:100}))}));
  data.carteira_vs={carteira_hibrida:{disponivel:true,serie:dates.map(data=>({data,valor:100})),componentes:components,comparativos:{}}};
  const {context,run}=loadDashboard(data);
  context.dates=dates; context.components=components;
  run('renderHybridPortfolio()');
  const expected=run('calculateHybridHistory(components,dates,hybridSettings.weights).weightedReturn');
  assert.equal(context.chart.data.labels.join(','),'2026-01-02,2026-01-09,2026-01-16');
  [0,3,4].forEach((index,weeklyIndex)=>close(context.chart.data.datasets[0].data[weeklyIndex],expected[index]));
});

test('50/50 portfolio compounds equal class weights and stops at the common history end',()=>{
  const {context,run}=loadDashboard();
  context.state.data.carteira_vs={
    comparativo_acoes:{carteira:[{data:'2026-01-02',valor:100},{data:'2026-01-09',valor:110},{data:'2026-01-16',valor:99},{data:'2026-01-23',valor:120}]},
    comparativo_fiis:{carteira:[{data:'2026-01-02',valor:100},{data:'2026-01-09',valor:100},{data:'2026-01-16',valor:100}]}
  };
  const comparison=run('portfolioComparisonData("comparativo_misto")');
  assert.equal(comparison.carteira.map(point=>point.data).join(','),'2026-01-02,2026-01-09,2026-01-16');
  close(comparison.carteira[1].valor,105);
  close(comparison.carteira[2].valor,99.75);
  context.state.data.carteira_vs.comparativo_fiis.carteira=[];
  assert.equal(run('portfolioComparisonData("comparativo_misto").unavailable'),true);
});

test('CSV retains exact chart values, dates, gaps, separators, quotes, and accents',()=>{
  const {context,run}=loadDashboard();
  vm.runInContext(between('    function csvCell','    function downloadCsv')+'\n'+between('    function chartCsvRows','    function ensureCsvControls'),context);
  context.exportChart={data:{labels:['2026-01-02','2026-01-09'],datasets:[{label:'Ações; "BR"',data:[0,1.23456789]},{label:'FIIs',data:[null,-.1]}]},options:{scales:{y:{title:{text:'Retorno (%)'}}}}};
  const text=run('csvText(chartCsvRows(exportChart))');
  assert.ok(text.startsWith('\uFEFF'));
  assert.match(text, /"Ações; ""BR"" · Retorno \(%\)"/);
  assert.match(text, /"2026-01-02";"0";""/);
  assert.match(text, /"1\.23456789";"-0\.1"/);
  assert.equal(run('csvCell("=SUM(A1)")'),'"\'=SUM(A1)"');
});


test('CDI fallback chart and CSV preserve the actual reference date',()=>{
  const data=fixture();
  const hybrid=history();
  const cdi=hybrid.componentes.find(component=>component.chave==='cdi');
  const references=['2026-01-01','2026-01-08','2026-01-15'];
  cdi.serie.forEach((point,index)=>point.data_referencia=references[index]);
  hybrid.comparativos.CDI=cdi.serie;
  data.carteira_vs={carteira_hibrida:hybrid};
  const {run,context,elements}=loadDashboard(data);
  run('renderHybridPortfolio()');
  const dataset=context.chart.data.datasets.find(dataset=>dataset.label==='CDI');
  assert.deepEqual(Array.from(dataset.referenceDates),references);
  assert.deepEqual(Array.from(dataset.data),[0,0,0]);
  assert.match(elements.hybridPortfolioNote.textContent,/CDI: último acumulado disponível de 15\/01\/2026, mantido até 16\/01\/2026/);
  const tooltip=context.chart.options.plugins.tooltip.callbacks.afterBody;
  assert.deepEqual(Array.from(tooltip([{dataset,dataIndex:2,label:'2026-01-16'}])),['CDI · referência 15/01/2026']);
  const start=html.indexOf('    function chartCsvRows(');
  const end=html.indexOf('\n    function ',start+1);
  run(html.slice(start,end));
  const rows=run('chartCsvRows(chart)');
  const referenceColumn=rows[0].indexOf('Referência original · CDI');
  assert.ok(referenceColumn>0);
  assert.equal(rows.at(-1)[referenceColumn],'2026-01-15');
});


test('all hybrid comparisons use the selected window even when the portfolio calculation ends earlier',()=>{
  const data=fixture();
  data.data='2026-11-02';
  const dates=['2026-07-31','2026-08-07','2026-10-26','2026-11-02'];
  const series=levels=>dates.map((data,index)=>({data,valor:levels[index]}));
  const stocks=series([100,120,144,108]);
  const funds=series([100,100,100,112]);
  const coveredStocks=stocks.slice(0,-1);
  const flat=series([100,100,100]).slice(0,-1);
  const coveredCdi=series([100,100,102]).slice(0,-1);
  data.carteira_vs={
    comparativo_acoes:{carteira:stocks},
    comparativo_fiis:{carteira:funds},
    carteira_hibrida:{
      disponivel:true,fim:'2026-10-26',serie:flat,
      componentes:[
        {chave:'acoes_top20',serie:coveredStocks},
        {chave:'fiis_top20',serie:flat},
        {chave:'cdi',serie:coveredCdi},
        {chave:'ivvb11',serie:flat}
      ],
      comparativos:{
        'Top 20 Ações BR':coveredStocks,
        'Top 20 FIIs':flat,
        CDI:coveredCdi,
        IFIX:flat,
        IPCA:flat
      }
    }
  };
  data.benchmarks={
    IVVB11:[{data:'2026-10-30',valor:100}],
    CDI:[
      {data:'2026-08-07',valor:100},
      {data:'2026-10-26',valor:102},
      {data:'2026-10-30',valor:105},
      {data:'2026-11-03',valor:999}
    ],
    IFIX:[
      {data:'2026-08-07',valor:100},
      {data:'2026-10-26',valor:110},
      {data:'2026-10-30',valor:108},
      {data:'2026-11-02',valor:115}
    ],
    IPCA:[
      {data:'2026-08-01',valor:100},
      {data:'2026-09-01',valor:100.5}
    ]
  };

  data.carteira_vs.comparativo_fiis.benchmarks={IFIX:data.benchmarks.IFIX.slice(0,-1)};

  const {context,run,elements}=loadDashboard(data);
  run('state.chartWindows={overviewPerformanceChart:"3M",hybridPortfolioChart:"3M"}');
  run('renderPortfolioComparison("overviewPerformanceChart","overviewPerformanceNote","comparativo_acoes","Top 20 Ações BR",["CDI","IPCA"])');
  const overviewStocks=context.chart.data;
  run('renderPortfolioComparison("overviewPerformanceChart","overviewPerformanceNote","comparativo_fiis","Top 20 FIIs",["IFIX"])');
  const overviewFunds=context.chart.data;

  let summary='';
  context.addAiInsight=(_chart,text)=>{summary=text;};
  context.diffPhrase=delta=>delta.toFixed(2)+' p.p. acima do';
  context.setTimeout=callback=>{callback();return 1;};
  run('renderHybridPortfolio()');
  const hybrid=context.chart.data;
  const datasetFor=name=>hybrid.datasets.find(dataset=>dataset.label===name);
  assert.deepEqual(Array.from(hybrid.labels),dates.slice(1));
  for(const overview of [overviewStocks,overviewFunds]){
    assert.deepEqual(Array.from(hybrid.labels),Array.from(overview.labels));
    for(const dataset of overview.datasets){
      assert.deepEqual(Array.from(datasetFor(dataset.label).data),Array.from(dataset.data));
    }
  }
  for(const [name,lastValue,reference] of [
    ['CDI',5,'2026-10-30'],
    ['IFIX',8,'2026-10-30'],
    ['IPCA',0.5,'2026-09-01']
  ]){
    const dataset=datasetFor(name);
    close(dataset.data.at(-1),lastValue);
    assert.equal(dataset.referenceDates.at(-1),reference);
  }
  close(hybrid.datasets[0].data[1],6.4);
  assert.equal(hybrid.datasets[0].data.at(-1),null);
  assert.match(summary,/a 26\/10\/2026 e ficou 4\.40 p\.p\. acima do CDI/);
  assert.ok(elements.hybridPortfolioNote.textContent.includes('gráfico de 07/08/2026 a 02/11/2026'));
  assert.ok(elements.hybridPortfolioNote.textContent.includes('curva e a tabela da Carteira Híbrida cobrem de 07/08/2026 a 26/10/2026'));
});

test('weekly comparisons keep real dates when hybrid and stocks were recorded on different days',()=>{
  const data=fixture();
  data.data='2026-08-30';
  const stocks=[
    {data:'2026-08-07',valor:100},
    {data:'2026-08-20',valor:110},
    {data:'2026-08-30',valor:120}
  ];
  const covered=[
    {data:'2026-08-07',valor:100},
    {data:'2026-08-21',valor:110},
    {data:'2026-08-27',valor:110}
  ];
  const flat=covered.map(({data})=>({data,valor:100}));
  data.carteira_vs={
    comparativo_acoes:{carteira:stocks},
    carteira_hibrida:{
      disponivel:true,serie:flat,
      componentes:[
        {chave:'acoes_top20',serie:covered},
        {chave:'fiis_top20',serie:flat},
        {chave:'cdi',serie:flat},
        {chave:'ivvb11',serie:flat}
      ]
    }
  };

  const {context,run,elements}=loadDashboard(data);
  run('renderHybridPortfolio()');
  assert.deepEqual(Array.from(context.chart.data.labels),['2026-08-07','2026-08-21','2026-08-30']);
  const [portfolio,comparison]=context.chart.data.datasets;
  assert.deepEqual(Array.from(portfolio.referenceDates),covered.map(point=>point.data));
  assert.deepEqual(Array.from(comparison.referenceDates),stocks.map(point=>point.data));
  close(portfolio.data.at(-1),3);
  close(comparison.data.at(-1),20);
  assert.match(elements.hybridPortfolioNote.textContent,/a 27\/08\/2026/);
});

function quarterPlan(current, weights, cash) {
  const context=vm.createContext({});
  vm.runInContext(between('    function calculateQuarterPlan','    function setupQuarterPlanner'),context);
  return JSON.parse(JSON.stringify(context.calculateQuarterPlan(current,weights,cash)));
}

test('quarterly plan reproduces the spreadsheet example without selling',()=>{
  const plan=quarterPlan([1800000,1400000,1000000,800000],[30,30,20,20],500000);
  assert.deepEqual(plan.purchases,[0,185714,57143,257143]);
  assert.equal(plan.minimum,1000000);
  assert.equal(plan.after.reduce((a,b)=>a+b,0),5500000);
});

test('quarterly plan reaches exact target when cash is sufficient',()=>{
  const plan=quarterPlan([350000,250000,200000,200000],[30,30,20,20],200000);
  assert.deepEqual(plan.purchases,[10000,110000,40000,40000]);
  assert.deepEqual(plan.after,[360000,360000,240000,240000]);
});

test('quarterly plan preserves cents, skips zero weights and reports unreachable zero targets',()=>{
  const plan=quarterPlan([10000,0,0,0],[0,34,33,33],1);
  assert.equal(plan.minimum,null);
  assert.equal(plan.purchases[0],0);
  assert.equal(plan.purchases.reduce((a,b)=>a+b,0),1);
  assert.deepEqual(quarterPlan([0,1,1,3],[50,10,20,20],0).purchases,[0,0,0,0]);
});

test('quarterly funding always distributes the cash and never requires sales',()=>{
  const context=vm.createContext({});
  vm.runInContext(between('    function calculateQuarterPlan','    function setupQuarterPlanner'),context);
  for(let i=1;i<=240;i++){
    const a=i%31,b=i%19,c=i%47;
    const starts=[i*5631,i*17+9,i%13,i%17];
    const cash=i*331+2;
    const plan=context.calculateQuarterPlan(starts,[a,b,c,100-a-b-c],cash);
    assert.equal(plan.purchases.reduce((sum,x)=>sum+x,0),cash);
    assert.ok(plan.purchases.every(x=>Number.isInteger(x)&&x>=0));
  }
});
