const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const path=require('node:path');
const assetPath=path.join(__dirname,'../docs/assets/psyche/asset-details.js');
const api=require(assetPath);
const snap=(price,dy,score)=>({acoes:[{'Ação':'TEST3','Empresa':'Companhia de Teste',Setor:'Energia','Preço':price,'Dividend Yield':dy,score}]});
const data=[
  {date:'2026-11-02',snap:snap(10,0,21)},
  {date:'2026-11-09',snap:{acoes:[]}},
  {date:'2026-11-16',snap:snap(12,.042,27)},
];
test('histórico usa classe, código e data corretos, sem preencher lacunas',()=>{
  assert.deepEqual(api.points(data,'acao','test3','price').map(p=>p.value),[10,null,12]);
  assert.deepEqual(api.points(data,'acao','TEST3','dy').map(p=>p.value),[0,null,.042]);
  assert.deepEqual(api.points(data,'acao','TEST3','score').map(p=>p.value),[21,null,27]);
  assert.equal(api.latestRecord(data.slice(0,2),'acao','TEST3').date,'2026-11-02');
  assert.deepEqual(api.points(data,'fii','TEST3','dy').map(p=>p.value),[null,null,null]);
});
class E {
  constructor(){this.children=[];this.handlers={};this.dataset={};this.style={};this.attrs={};this.isConnected=true;}
  addEventListener(k,f){this.handlers[k]=f;}
  setAttribute(k,v){this.attrs[k]=v;}
  append(...nodes){this.children.push(...nodes);}
  get lastChild(){return this.children.at(-1);}
  replaceChildren(...nodes){this.children=nodes;}
  focus(){this.focused=true;}
  showModal(){this.open=true;}
  close(){this.open=false;this.handlers.close();}
  matches(s){return s==='button';}
  allText(){return [this.textContent,...this.children.flatMap(n=>n.allText())].filter(Boolean);}
}
test('ficha mostra setor, históricos, valores e restaura o foco ao fechar',async()=>{
  const document=new E();document.body=new E();document.createElement=()=>new E();document.createElementNS=()=>new E();
  const window={addEventListener(){}};
  vm.runInNewContext(fs.readFileSync(assetPath,'utf8'),{window,document,setTimeout,clearTimeout,Intl});
  const calls=[];
  const state={selectedDate:'2026-11-16',data:{...data[2].snap,data:'2026-11-16'},allDates:['2026-11-02','2026-11-09','2026-11-16','2026-11-23']};
  const {dialog,open}=window.PsycheAssetDetails.setup(state,{fetch:async url=>{
    calls.push(url);return {ok:true,json:async()=>url.includes('11-02')?data[0].snap:data[1].snap};
  }});
  const src=new E();src.dataset.tooltip='Contexto anterior';
  open({type:'acao',ticker:'TEST3',src},'dy',src);
  await new Promise(resolve=>setImmediate(resolve));
  const text=dialog.allText().join(' ');
  assert.match(text,/Companhia de Teste/);
  assert.match(text,/Setor: Energia/);
  assert.match(text,/Dividend yield/);
  assert.match(text,/4,20%/);
  assert.match(text,/0,00%/);
  const values=dialog.allText();
  assert.ok(values.includes('4,2%'));
  assert.ok(values.includes('0,0%'));
  assert.deepEqual(calls,['data/2026-11-02.json','data/2026-11-09.json']);
  dialog.close();assert.equal(src.focused,true);
});
test('Radar, Híbrida, ML e Top 20 entregam acionadores da mesma ficha',()=>{
  const html=fs.readFileSync(path.join(__dirname,'../docs/index.html'),'utf8');
  for(const marker of [/ticker-chip.*data-asset-open/,/movement-pill.*data-asset-open/,/holding-pill.*data-asset-open/,/ml-champion-assets.*data-asset-open/,/rec-name.*data-asset-open/,/asset-card acao.*data-asset-card/,/asset-card fii.*data-asset-card/,/data-asset-metric=".*"\saria-label=/]){
    assert.match(html,marker);
  }
});


const {points,scoreCutoff,tickValues}=api;
const list = (type,cut) => Array.from({length:20},(_,i)=>({[type==='fii'?'FUNDOS':'Ação']:'T'+i,score:cut+19-i}));
test('uses the last fully ranked score per asset class, never the other cut',()=>{
  const snapshot={acoes:list('acao',70),fiis:list('fii',65)};
  assert.equal(scoreCutoff(snapshot,'acao'),70);
  assert.equal(scoreCutoff(snapshot,'fii'),65);
  assert.equal(scoreCutoff({fiis:[...snapshot.fiis].reverse()},'fii'),null);
  assert.equal(scoreCutoff({fiis:snapshot.fiis.slice(1)},'fii'),null);
  snapshot.acoes[15].score=null;
  assert.equal(scoreCutoff(snapshot,'acao'),null);
});
test('shows verified entry with weekly score margin and keeps a reported out-of-Top-20 score',()=>{
  const dec7={acoes:list('acao',71.6),movimentacao_ranking:{data_anterior:'2026-11-30',acoes:{VULC3:{
    anterior:{status:'Aprovado (fora do Top N)',score:70.3},atual:{status:'Rank #19',score:71.8}
  }}}};
  dec7.acoes[18]={'Ação':'VULC3',score:71.8};
  dec7.acoes[17].score=71.8;
  // Use a monotonic published order with a tie immediately above the cutoff.
  dec7.acoes=dec7.acoes.map((r,i)=>i<17?r:i<19?{...r,score:71.8}:r);
  const series=points([{date:'2026-11-30',snap:{acoes:list('acao',71.2)}},{date:'2026-12-07',snap:dec7}],'acao','VULC3','score');
  assert.equal(series[0].value,70.3);
  assert.equal(series[0].rank,null);
  assert.equal(series[1].change,'Entrou no Top 20');
  assert.equal(series[1].rank,19);
  assert.ok(Math.abs(series[1].margin-.2)<1e-9);
});
test('older quotes saved as strings are plotted, but missing values never become zero',()=>{
  const dates=['0','61.23','',null,'--'];
  const series=points(dates.map((v,i)=>({date:'2026-11-0'+i,snap:{fiis:[{FUNDOS:'F11','PREÇO ATUAL (R$)':v}]}})),'fii','F11','price');
  assert.deepEqual(series.map(p=>p.value),[0,61.23,null,null,null]);
});
test('tick scale spans constant, negative and fractional observations',()=>{
  for(const [min,max] of [[0,0],[-2,3],[.025,.028],[71.6,71.8]]){
    const ticks=tickValues(min,max);assert.ok(ticks.length>=2&&ticks.length<=6);
    assert.ok(ticks[0]<=min&&ticks.at(-1)>=max);
  }
});
test('ficha do Radar renderiza eixos, corte e margem com seletor de data',async()=>{
  const document=new E();document.body=new E();
  document.createElement=document.createElementNS=(...args)=>Object.assign(new E(),{tag:args.at(-1)});
  const window={addEventListener(){}};
  vm.runInNewContext(fs.readFileSync(assetPath,'utf8'),{window,document,setTimeout,clearTimeout,Intl});
  const past={data:'2026-11-30',acoes:list('acao',71.2)};
  const current={data:'2026-12-07',acoes:list('acao',71.6),movimentacao_ranking:{data_anterior:past.data,acoes:{T18:{
    anterior:{status:'Aprovado (fora do Top N)',score:70.3},atual:{status:'Rank #19',score:72.6}
  }}}};
  past.acoes[18]['Ação']='OUT';
  const {dialog,open}=window.PsycheAssetDetails.setup({data:current,selectedDate:current.data,allDates:[past.data,current.data]},{fetch:async()=>({ok:true,json:async()=>past})});
  open({type:'acao',ticker:'T18',src:new E()},'score',new E());
  await new Promise(resolve=>setImmediate(resolve));
  function find(node,pred){return pred(node)?node:node.children.map(child=>find(child,pred)).find(Boolean);}
  assert.match(dialog.allText().join(' '),/Score \(pontos\).*30\/11.*07\/12.*Data da captura/);
  assert.ok(find(dialog,n=>n.attrs.class==='asset-cut-line'));
  const onChart=find(dialog,n=>n.attrs.class==='asset-value-labels');
  assert.ok(onChart.children.some(n=>n.attrs.class==='asset-value-label'&&n.textContent==='72,6'));
  assert.ok(onChart.children.some(n=>n.attrs.class==='asset-value-label'&&n.textContent==='70,3'));
  const selectedLabels=find(dialog,n=>n.attrs.class==='asset-active-labels');
  assert.ok(selectedLabels.children.some(n=>n.tag==='text'&&n.textContent==='71,6'));

  const reading=find(dialog,n=>n.tag==='output'), picker=find(dialog,n=>n.tag==='select');
  assert.match(reading.textContent,/72,6 · Corte 71,6 · \+1 pts vs. corte · Entrou no Top 20/);
  picker.value=past.data;picker.handlers.change();
  assert.ok(selectedLabels.children.some(n=>n.tag==='text'&&n.textContent==='71,2'));
  assert.match(reading.textContent,/70,3 · Corte 71,2 · −0,9 pts vs. corte/);
});
