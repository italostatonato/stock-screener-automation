const test = require("node:test");
const assert = require("node:assert/strict");
const {profiles,purchases,returns,sumsTo100}=require("../docs/assets/psyche/psyche15.js");

const days=["2022-01-03","2022-01-10","2022-01-17","2022-01-24","2022-01-31"];
const row = (i,r,n) => ({sinal:days[i], inicio:days[i]+"D1", fim:days[i+1]+"D1", retorno:r,posicoes:n});
const curves = {
  acoes: [.1,-.1,0,.1].map((r,i)=>row(i,r,15)),
  fiis: [0,.1,null,.2].map((r,i)=>row(i,r,i===2?0:12)),
  referencias: days.slice(1).map(()=>({BOVA11:.01,XFIX11:0,CDI:.002,IVVB11:0})),
  fimSinal: days[4]
};
const near=(a,b)=>assert.ok(Math.abs(a-b)<1e-8,[a,b].join(" versus "));

test("misto volta a 50/50, híbrida mantém a quantidade inicial de cada bloco",()=>{
  const h=returns(curves,days,"hibrida",[50,50,0,0]);
  const m=returns(curves,days,"misto");
  near(m[2].values[0],5);
  near(h[2].values[0],4.5);
  near(h[2].values[1],100*(1.002**2-1));
  for (const r of [m,h]) {
    assert.equal(r[2].n,"15/12");
    assert.equal(r[3].base,null);
    assert.deepEqual(r[3].values,[null,null]);
    assert.deepEqual(r[4].values,[0,0]);
    near(r[5].values[0],15);
  }
});

test("classe sem peso não cria lacuna e a última seleção não gera um retorno futuro",()=>{
  const arr=returns(curves,days,"hibrida",[100,0,0,0]);
  assert.equal(arr.length,days.length);
  near(arr.at(-1).values[0],8.9);
  assert.deepEqual(returns(curves,days.slice(-1),"acoes"),[]);
  assert.equal(returns(curves,days.slice(0,2),"fiis").length,2);
});

test("cinco perfis, caixa trimestral e proventos aplicados sem venda ou perda de centavos",()=>{
  assert.equal(Object.keys(profiles).length,5);
  assert.equal(purchases([1,2,3,4],[25,25,25,24],50),null);
  assert.deepEqual(purchases([900,0,0,0],[0,50,50,0],120),[0,60,60,0]);
  for(const weights of Object.values(profiles)){
    assert.ok(sumsTo100(weights));
    for(const amount of [0,1,99,10000,100001,500000]){
      const result=purchases([1800000,1400000,1000000,800000],weights,amount);
      assert.equal(result.reduce((a,b)=>a+b,0),amount);
      assert.ok(result.every(v=>Number.isInteger(v)&&v>=0));
    }
  }
});
