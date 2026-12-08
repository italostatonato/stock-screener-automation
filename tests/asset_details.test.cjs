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
  assert.deepEqual(calls,['data/2026-11-02.json','data/2026-11-09.json']);
  dialog.close();assert.equal(src.focused,true);
});
test('Radar, Híbrida, ML e Top 20 entregam acionadores da mesma ficha',()=>{
  const html=fs.readFileSync(path.join(__dirname,'../docs/index.html'),'utf8');
  for(const marker of [/ticker-chip.*data-asset-open/,/movement-pill.*data-asset-open/,/holding-pill.*data-asset-open/,/ml-champion-assets.*data-asset-open/,/rec-name.*data-asset-open/,/asset-card acao.*data-asset-card/,/asset-card fii.*data-asset-card/,/data-asset-metric=".*"\saria-label=/]){
    assert.match(html,marker);
  }
});
