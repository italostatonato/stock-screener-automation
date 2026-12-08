const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const test = require('node:test');

const html = fs.readFileSync(path.join(__dirname, '../docs/index.html'), 'utf8');
function page(cambio, fetch) {
  const el = {innerHTML: ''};
  const context = vm.createContext({
    state:{data:{indicadores:{cambio,cripto:[{simbolo:'BTC',variacao_24h_pct:1.2}]}},marketFallbackAttempted:true},
    document:{getElementById:()=>el},
    escapeAttr:v=>String(v).replace(/&/g,'&amp;').replace(/"/g,'&quot;'),
    finite:v=>v!=null&&Number.isFinite(Number(v)),
    fmtNum:n=>Number(n).toFixed(2), signed:n=>Number(n).toFixed(2),
    fmtMoney:n=>'R$ '+n, fmtBig:n=>n, fmtCryptoPrice:n=>n, fetch,
  });
  const a=html.indexOf('    function changeMarkup(');
  const b=html.indexOf('    function expandIntroTarget(',a);
  assert.ok(a>=0&&b>a);
  vm.runInContext(html.slice(a,b),context);
  return {el,context};
}

test('Indicadores exibe a variação escrita no câmbio sem mudar o rótulo de cripto',()=>{
  const {el,context}=page({
    'USD/BRL':{valor:5,variacao_pct:0,fonte:'Frankfurter',atualizado_em:'2026-12-07',referencia_variacao_em:'2026-12-04'},
    'EUR/BRL':{valor:6,variacao_pct:-0.1,atualizado_em:'2026-12-07'},
  });
  vm.runInContext('renderFx()',context);
  assert.match(el.innerHTML,/Vs\. referência anterior \+0\.00%/);
  assert.match(el.innerHTML,/Referência de comparação: 2026-12-04/);
  assert.match(el.innerHTML,/Variação -0\.10%/);
  assert.match(el.innerHTML,/24h \+1\.20%/);
});

test('snapshot antigo obtém uma referência anterior sem alterar a cotação armazenada',async()=>{
  const urls=[];
  const {el,context}=page({
    'USD/BRL':{valor:5,fonte:'Frankfurter',atualizado_em:'2026-12-07',variacao_pct:null},
    'EUR/BRL':{valor:6.25,fonte:'Frankfurter',atualizado_em:'2026-12-07'},
  },async url=>{
    urls.push(url);
    return {ok:true,json:async()=>({rates:{
      '2026-12-04':{USD:0.22,EUR:0.15},
      '2026-12-07':{USD:0.24,EUR:0.18},
    }})};
  });
  vm.runInContext('renderFx()',context);
  assert.match(el.innerHTML,/Variação indisponível/);
  await new Promise(resolve=>setImmediate(resolve));
  assert.equal(urls.length,1);
  assert.match(urls[0],/2026-11-27\.\.2026-12-06/);
  assert.match(el.innerHTML,/Vs\. referência anterior \+10\.00%/);
  assert.match(el.innerHTML,/Vs\. referência anterior -6\.25%/);
  assert.equal(context.state.data.indicadores.cambio['USD/BRL'].variacao_pct,null);
});
