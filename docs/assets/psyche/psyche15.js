'use strict';
const rankingTools=(()=>{
  const names=['Ações','FIIs','CDI','IVVB11'];
  const profiles={
    'Muito conservador':[5,10,80,5],'Conservador':[15,20,55,10],'Balanceado':[30,30,20,20],
    'Meio-agressivo':[40,25,10,25],'Agressivo':[45,20,5,30]
  };
  function sumsTo100(w){return w.length===4&&w.every(v=>Number.isInteger(v)&&v>=0)&&w.reduce((a,b)=>a+b,0)===100;}
  function purchases(values,weights,cash){
    if(!sumsTo100(weights)||values.length!==4||![...values,cash].every(v=>Number.isSafeInteger(v)&&v>=0&&v<=1e12)) return null;
    let n=Infinity,m=1;
    for(let mask=1;mask<16;mask++){
      let cost=cash,points=0;
      for(let i=0;i<4;i++)if(mask&(1<<i)){cost+=values[i];points+=weights[i];}
      if(points&&cost*m<n*points){n=cost;m=points;}
    }
    let cumulative=0,prev=0;
    return values.map((v,i)=>{
      cumulative+=Math.max(0,weights[i]*n-v*m);
      const newBalance=Math.round(cumulative/m),buy=newBalance-prev;
      prev=newBalance;return buy;
    });
  }
  function returns(curves,days,type,weights){
    if(!curves||!days.length) return [];
    const result=[],selected=new Set(days);
    let base=null,levels;
    curves.acoes.forEach((a,i)=>{
      if(!selected.has(a.sinal)||!selected.has(curves.acoes[i+1]?.sinal??curves.fimSinal)) return;
      const f=curves.fiis[i],ref=curves.referencias[i];
      const values=[a.retorno,f.retorno,ref.CDI,ref.IVVB11];
      const active=type==='acoes'?[0]:type==='fiis'?[1]:type==='misto'?[0,1]:[0,1,2,3].filter(j=>weights[j]);
      const failures=active.filter(j=>!Number.isFinite(values[j]));
      if(failures.length){
        result.push({day:a.fim,base:null,signal:a.sinal,reason:failures.map(j=>names[j]+' · '+(j<2?([a,f][j].falhas||['seleção vazia']).join(', '):'sem referência')).join(' / '),values:[null,null]});
        base=null;return;
      }
      if(!base){
        base=a.inicio;levels=[1,1,1,1,1,1];
        result.push({day:base,base,values:[0,0]});
      }
      const bench=type==='acoes'?ref.BOVA11:type==='fiis'?ref.XFIX11:type==='misto'?
        (Number.isFinite(ref.BOVA11)&&Number.isFinite(ref.XFIX11)?(ref.BOVA11+ref.XFIX11)/2:null):ref.CDI;
      const rates=[...values,(values[0]+values[1])/2,bench];
      levels=levels.map((x,k)=>Number.isFinite(rates[k])&&x!==null?x*(1+rates[k]):null);
      const equity=type==='hibrida'?active.reduce((s,k)=>s+levels[k]*weights[k]/100,0):levels[type==='misto'?4:active[0]];
      result.push({day:a.fim,base,signal:a.sinal,n:active.filter(j=>j<2).map(j=>[a,f][j].posicoes).join('/'),
        values:[100*(equity-1),levels[5]===null?null:100*(levels[5]-1)]});
    });
    return result;
  }
  return {profiles,names,purchases,returns,sumsTo100};
})();
if(typeof module!=='undefined')module.exports=rankingTools;
if(typeof document!=='undefined')(()=>{
  const $=s=>document.querySelector(s), $$=s=>[...document.querySelectorAll(s)];
  const keys=['valor','qualidade','solidez','dy'];
  const titles={acoes:['EBIT / EV','ROIC antes de impostos','Dívida líquida / PL','DY recorrente 12m'],fiis:['P/VP','Caixa recorrente 12m / PL','Passivo / ativo total','DY recorrente 12m']};
  const palette=['#254b75','#98691f','#147263','#8e4660','#604e92'];
  const esc=s=>String(s??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
  const fmt=(x,n=1)=>Number.isFinite(x)?x.toLocaleString('pt-BR',{minimumFractionDigits:n,maximumFractionDigits:n}):'—';
  const val=(n,u)=>Number.isFinite(n)?fmt(n)+(u==='%'?'%':u==='x'?'×':''):'—';
  const money=cents=>Number.isFinite(cents)?(cents/100).toLocaleString('pt-BR',{style:'currency',currency:'BRL'}):'—';
  const date=s=>s?s.slice(0,10).split('-').reverse().join('/'):'—';
  const state={source:'simulacao',kind:'acoes',index:0,period:0,factor:0,freq:false,search:'',mode:'classe',
    weights:[30,30,20,20],balances:[0,0,0,0],cash:[0,0,0,0],initial:1000000,metadata:{}};
  const {names,profiles,sumsTo100,purchases}=rankingTools;
  const tab=()=>location.hash.slice(1)||'overview';
  const dates=()=>state.days.slice(state.period?Math.max(0,state.index-state.period+1):0,state.index+1);
  const row=(d,cls=state.kind)=>state.data.datas[d]?.[cls];
  const current=()=>state.days[state.index];
  const label=()=>state.kind==='fiis'?'FIIs':'Ações';
  const unit=i=>state.kind==='fiis'&&i===0?'x':'%';
  const factorValue=(i,v)=>Number.isFinite(v)?(unit(i)==='x'?v:v*100):null;
  const stat=(name,v,caption)=>`<div class="stat"><small>${name}</small><strong>${v}</strong><small>${caption}</small></div>`;
  const panel=(title,html,tools='')=>`<section class="panel"><div class="row"><h2>${title}</h2>${tools}</div>${html}</section>`;
  const table=(head,rows)=>`<div class="scroll" tabindex="0"><table><thead><tr>${head.map(t=>`<th>${t}</th>`).join('')}</tr></thead><tbody>${rows.map(r=>`<tr>${r.map(t=>`<td>${t}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
  const button=(action,name)=>`<button data-csv="${action}">${name||'Baixar CSV'}</button>`;
  const chart=id=>`<div class="chart" id="${id}"></div>`;
  const csv={};
  function download(key){
    const lines=csv[key];
    if(!lines?.length)return;
    const cell=v=>{
      let t=typeof v==='number'?String(v).replace('.',','):String(v??'');
      if(typeof v==='string'&&/^\s*[=+\-@]/.test(t))t="'"+t;
      return '"'+t.replaceAll('"','""')+'"';
    };
    const kind=key==='retorno'?state.chartReturns.type:key==='plano'?'hibrida':state.kind;
    const content=lines.map(r=>[state.data.versao,state.data.metodo,state.data.origem,kind,...r]);
    content[0].splice(0,4,'metodo','sha256_metodo','origem','classe');
    const url=URL.createObjectURL(new Blob(['\ufeff'+content.map(r=>r.map(cell).join(';')).join('\r\n')+'\r\n'],{type:'text/csv;charset=utf-8'}));
    const a=document.createElement('a');a.href=url;a.download=`psyche15-${state.source}-${kind}-${key}-${current()}.csv`;
    document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);
  }
  // A linha só une observações consecutivas dentro do mesmo trecho e da mesma origem.
  function plot(id,points,series,yTitle,u){
    const mount=$('#'+id);
    if(!mount)return;
    const values=points.flatMap(p=>p.values).filter(Number.isFinite);
    if(!values.length){mount.textContent='Sem observações válidas no período.';return;}
    const low=Math.min(...values),high=Math.max(...values),pad=(high-low)*.08||Math.max(.01,Math.abs(high)*.1);
    const min=low-pad,max=high+pad;
    const W=Math.max(235,Math.floor(mount.getBoundingClientRect().width)),H=W<440?208:248;
    const L=Math.max(46,...[min,max].map(n=>fmt(n).length*7+12)),R=W-14,T=16,B=H-37;
    const x=i=>points.length===1?(L+R)/2:L+i*(R-L)/(points.length-1),y=v=>B-(v-min)/(max-min)*(B-T);
    let svg='';
    for(let i=0;i<=4;i++){
      const v=min+(max-min)*i/4;
      svg+=`<path d="M${L} ${y(v)}H${R}" stroke="#d9dfe5"/><text x="${L-7}" y="${y(v)+4}" text-anchor="end">${fmt(v)}</text>`;
    }
    const ticks=Math.min(points.length,Math.max(2,Math.floor((R-L)/85)));
    for(let k=0;k<ticks;k++){
      const i=ticks===1?0:Math.round(k*(points.length-1)/(ticks-1));
      svg+=`<text x="${x(i)}" y="${B+24}" text-anchor="${ticks===1?'middle':!k?'start':k===ticks-1?'end':'middle'}">${date(points[i].day).slice(0,6)+points[i].day.slice(2,4)}</text>`;
    }
    series.forEach((name,k)=>{
      let line='',dots='',last=null;
      points.forEach((p,i)=>{
        const v=p.values[k];
        if(!Number.isFinite(v)){last=null;return;}
        const start=!last||p.base!==last.base;
        line+=(start?'M':'L')+x(i).toFixed(2)+' '+y(v).toFixed(2)+' ';
        if(start||i===points.length-1||points.length<=14||!Number.isFinite(points[i+1]?.values[k]))dots+=`<circle cx="${x(i)}" cy="${y(v)}" r="2.6" fill="${palette[k]}"/>`;
        last=p;
      });
      svg+=`<path d="${line}" fill="none" stroke="${palette[k]}" stroke-width="2.2" stroke-linejoin="round" ${k===1?'stroke-dasharray="5 3"':''}/>${dots}`;
    });
    mount.innerHTML=`<div class="legend">${series.map((t,i)=>`<span style="--swatch:${palette[i]}">${esc(t)}</span>`).join('')}</div><p class="muted">${esc(yTitle)} · ${points.length} datas</p>
      <svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(yTitle)} por data">${svg}<g class="cursor"></g></svg>
      <input type="range" aria-label="Consultar data · ${esc(yTitle)}" min="0" max="${points.length-1}" value="${points.length-1}">
      <output aria-live="polite" class="readout"></output>`;
    const selector=mount.querySelector('input'),graph=mount.querySelector('svg');
    function show(i){
      const p=points[i],info=p.values.map((v,k)=>`<span>${esc(series[k])} <b>${val(v,u)}</b></span>`).join('');
      selector.value=i;
      graph.querySelector('.cursor').innerHTML=`<path stroke="#7a858f" stroke-dasharray="3 3" d="M${x(i)} ${T}V${B}"/>`+
        p.values.map((v,j)=>Number.isFinite(v)?`<circle fill="${palette[j]}" stroke="white" r="4" cx="${x(i)}" cy="${y(v)}"/>`:'').join('');
      mount.querySelector('output').innerHTML=`<b>${date(p.day)}</b> ${info} ${esc(p.reason||p.detail)}`;
      selector.setAttribute('aria-valuetext',mount.querySelector('output').textContent);
    }
    selector.oninput=()=>show(+selector.value);
    graph.onpointerdown=graph.onpointermove=e=>{
      const box=graph.getBoundingClientRect(),v=((e.clientX-box.left)*W/box.width-L)/(R-L);
      show(Math.round(Math.max(0,Math.min(1,v))*(points.length-1)));
    };
    show(points.length-1);
  }
  function explanation(){
    return panel('Como a seleção funciona',`<p>O Radar compara os ativos de cada classe na mesma data. Os quatro fatores valem 25% cada. Um preço baixo em relação aos pares não assegura recuperação.</p>
       <div class="grid"><div><h3>Ações não financeiras</h3><p>Volume médio acima de R$ 500 mil e capitalização acima de R$ 200 milhões. Uma classe por emissor histórico. Bancos e seguradoras ficam fora até haver dados de capital e solvência comparáveis.</p></div>
       <div><h3>Fundos imobiliários</h3><p>Liquidez acima de R$ 100 mil e patrimônio líquido acima de R$ 50 milhões. Uma cota por identidade de fundo ou classe. O passivo inclui obrigações além da dívida financeira.</p></div></div>
       ${table(['Peso','Ações','Regra','FIIs','Regra'],keys.map((_,i)=>['25%',titles.acoes[i],i===2?'≤ P75':'≥ P25',titles.fiis[i],i===0||i===2?'≤ P75':'≥ P25']))}
       <p>Exigimos identificação, preço negociado, denominadores válidos, quatro medidas e DY positivo. Entre classes válidas do mesmo emissor fica a mais líquida, com desempate por código. Na mesma base calculamos os quatro cortes de uma vez. Empates passam na fronteira. Só entram no ranking os que passam nos quatro.</p>
       <p>Ordenamos cada fator do pior ao melhor e dividimos a posição média em caso de empate pelo tamanho da base. A nota é a média desses quatro percentis, de 0 a 100. Desempate pelo código em ordem crescente. Selecionamos até 15. Uma lista menor não é completada com reprovados.</p>`)+
     panel('Origem e limites',`<p>O DY divide os proventos brutos por unidade dos últimos 12 meses, ajustados por mudanças de quantidade e apurados por data-com, pelo último preço anterior ao sinal. Inclui juros sobre capital próprio. Exclui amortizações e eventos especiais identificados. A ausência de uma parcela no arquivo não confirma que ela foi zero. Pode haver eventos sem classificação suficiente.</p>
       <p>Nas ações, a qualidade aproxima o ROIC antes de impostos. Dividimos o EBIT operacional dos últimos 12 meses pelo capital investido no fim do período. O ROIC após impostos usa o lucro operacional líquido de impostos (NOPAT). Não presumimos uma alíquota para converter os dois. Nos fundos, o caixa é uma estimativa de quatro resultados financeiros trimestrais consecutivos, com exclusões de estoques, vendas de ativos, ajustes de valor justo e derivativos. Receitas extraordinárias não identificáveis podem permanecer. O passivo vem do ativo menos o PL no mesmo informe mensal.</p>
       <p>O histórico começa no sinal de 03/01/2022. Usa documentos com entrega anterior ao sinal e arquivos que podem ter sido revistos. A recuperação das versões originais é parcial. Há risco de informação futura, viés de sobrevivência e cobertura incompleta. Os percentuais medem a disponibilidade entre candidatos reconstruídos.</p>
       <p>Fontes de pesquisa · <a href="https://dados.cvm.gov.br/">CVM</a> · <a href="https://www.b3.com.br/pt_br/market-data-e-indices/servicos-de-dados/market-data/historico/mercado-a-vista/cotacoes-historicas/">COTAHIST</a> · <a href="https://github.com/iorb07-ica/g20-dados">G20 Dados</a> · <a href="https://www.bcb.gov.br/">Banco Central</a>.</p>`);
  }
  function movement(){
    const previous=row(state.days[state.index-1]);
    if(!previous)return '<p>Primeira observação desta série.</p>';
    const now=row(current()).top.map(t=>t.ticker),old=previous.top.map(t=>t.ticker);
    return `<p>Em relação a ${date(state.days[state.index-1])} · por código de negociação</p><p><b>Entraram</b> · ${now.filter(t=>!old.includes(t)).join(', ')||'ninguém'}</p><p><b>Saíram</b> · ${old.filter(t=>!now.includes(t)).join(', ')||'ninguém'}</p>`;
  }
  function overview(){
    const r=row(current()),f=r.funil,c=r.completude;
    const stress=state.data.datas[current()].auditoria.sensibilidade?.[state.kind];
    const rule=state.kind==='fiis'?'exigindo correspondência de CNPJ e ISIN e data de alteração do arquivo igual ou posterior ao último pregão':'exigindo pelo menos duas datas-com em 12 meses';
    const sensitivity=stress?`<p><b>Sensibilidade do DY</b> · ${rule}, a base teria ${stress.base} ativos, com ${stress.aprovados} aprovados e ${stress.selecionados} selecionados. Este teste não altera os cortes acima.${state.kind==='fiis'?' A data de alteração não prova quando cada ativo foi consultado.':''}</p>`:'';

    const k=state.factor;
    return `<div class="stats">${stat('Selecionados',f.selecionados+' / 15',label())}${stat('Base elegível',f.base,f.candidatos+' candidatos') }${stat('Passaram nos 4 cortes',f.aprovados,'antes do limite de 15')}${stat('Nota da 15ª posição',fmt(r.corte15),r.corte15===null?'Menos de 15 aprovados':'pontos de 0 a 100')}</div>`+
      panel('Cortes dos quatro fatores',`<p class="muted">Cada limite usa a mesma base de ${f.base} ativos. As reprovações se sobrepõem.</p><div class="cut-table">${table(['Indicador','Critério','Corte','Reprovados','Empates'],keys.map((name,i)=>{
        const factor=r.fatores[name];
        return [`<button data-factor="${i}" aria-pressed="${i===k}">${titles[state.kind][i]}</button>`,(factor.percentil===25?'≥ P25':'≤ P75'),val(factorValue(i,factor.corte),unit(i)),factor.removidos,factor.empates];
      }))}</div><label>Histórico por indicador<select id="factor">${titles[state.kind].map((v,i)=>`<option value="${i}" ${i===k?'selected':''}>${v}</option>`).join('')}</select></label>${chart('threshold')}`,button('cortes','CSV dos cortes'))+
      `<div class="grid">${panel('Funil de seleção',funnel(r),button('funil'))}${panel('Mudanças na seleção',movement()+chart('scoreCut'))}</div>`+
      panel('Cobertura dos indicadores',`<p>${c.simultanea} de ${f.candidatos} candidatos têm os quatro números no painel. Cobertura inclui zeros documentados e precede os filtros de validade.</p>${chart('coverage')}<p>DY positivo em ${c.dy_positivo} · zero confirmado em ${c.dy_zero} · ausente em ${f.candidatos-c.dy}.</p>${sensitivity}`,button('cobertura'))+
      comparison();
  }
  function funnel(r){
    const f=r.funil;
    const stages={candidatos:'Candidatos',identificados:'Identificados',negociados:'Preço válido',liquidez:'Liquidez',porte:'Porte',validos:'Validade e fatores',dy_positivo:'DY positivo',base:'Após deduplicação',aprovados:'Quatro cortes',selecionados:'Seleção'};
    let before=f.candidatos;
    return table(['Etapa','Restam','Saíram'],Object.entries(stages).map(([k,title])=>{const lost=before-f[k];before=f[k];return [title,before,lost];}))+
      '<details><summary>Motivos antes dos cortes</summary>'+table(['Motivo','Registros'],Object.entries(r.exclusoes).map(([k,n])=>[esc(k.replaceAll('_',' ')),n]))+'</details>';
  }

  function analysisCharts(){
    const ds=dates(),idx=state.factor,key=keys[idx],f=row(current()).fatores[key];
    const thresholds=ds.map(day=>{const o=row(day).fatores[key];return {day,values:[factorValue(idx,o.corte)],detail:'Base '+row(day).funil.base+' · '+o.removidos+' fora do critério'};});
    plot('threshold',thresholds,[titles[state.kind][idx]+' · P'+f.percentil],unit(idx)==='x'?'Múltiplo (×)':'Valor do corte (%)',unit(idx));
    plot('scoreCut',ds.map(day=>({day,values:[row(day).corte15],detail:row(day).funil.selecionados+' selecionados'})),['15ª posição'],'Nota (pontos)','');
    const columns=[...keys,'simultanea'];
    plot('coverage',ds.map(day=>({day,values:columns.map(k=>100*row(day).completude[k]/row(day).funil.candidatos),
      detail:row(day).completude.simultanea+' de '+row(day).funil.candidatos+' com quatro números'})),[...titles[state.kind],'Simultânea'],'Completude (% dos candidatos)','%');
    csv.cortes=[['sinal','indicador','unidade','base','regra','corte','p25','mediana','p75','excluidos','empates','nota_15'],
      ...ds.flatMap(day=>keys.map((k,i)=>{const r=row(day),q=r.fatores[k];return [day,titles[state.kind][i],unit(i),r.funil.base,'P'+q.percentil,...[q.corte,...q.quartis].map(v=>factorValue(i,v)),q.removidos,q.empates,r.corte15];}))];
    const stages=Object.keys(row(current()).funil);
    csv.funil=[['sinal',...stages,'causas_pre_quartis','base_dy_estrito','aprovados_dy_estrito','selecao_dy_estrito'],...ds.map(day=>{
      const stress=state.data.datas[day].auditoria.sensibilidade?.[state.kind];
      return [day,...stages.map(k=>row(day).funil[k]),JSON.stringify(row(day).exclusoes),stress?.base,stress?.aprovados,stress?.selecionados];
    })];
    csv.cobertura=[['sinal','candidatos',...columns,'dy_zero','dy_positivo',...columns.map(k=>k+'_pct')],
      ...ds.map(day=>{const f=row(day).funil.candidatos,c=row(day).completude;return [day,f,...columns.map(k=>c[k]),c.dy_zero,c.dy_positivo,...columns.map(k=>c[k]*100/f)];})];
  }
  function comparison(portfolio=false){
    const type=portfolio?'hibrida':state.mode==='misto'?'misto':state.kind;
    const data=rankingTools.returns(state.curves,dates(),type,state.weights);
    const benchmark={acoes:'BOVA11',fiis:'XFIX11',misto:'50% BOVA11 + 50% XFIX11',hibrida:'CDI'}[type];
    const main={acoes:'Até 15 ações',fiis:'Até 15 FIIs',misto:'50% ações + 50% FIIs',hibrida:'Carteira Híbrida'}[type];
    const has=data.filter(d=>Number.isFinite(d.values[0])),breaks=data.filter(d=>d.reason);
    const last=has.at(-1);
    const options=portfolio?'':`<div class="toggle"><button data-curve="classe" aria-pressed="${type!=='misto'}">${label()}</button><button data-curve="misto" aria-pressed="${type==='misto'}">50/50</button></div>`;
    const coverage=last?`<p><b>Último trecho de ${date(last.base)} a ${date(last.day)} · ${val(last.values[0],'%')}</b>. ${new Set(has.map(p=>p.base)).size} trecho(s) independente(s). Cada trecho volta a 0% após uma interrupção.</p>`:
      '<p>Não há dois fechamentos válidos para a composição nesta janela. O último sinal não tem retorno futuro.</p>';
    csv.retorno=[['execucao','sinal','inicio_trecho','posicoes','carteira','variacao_pct','referencia','referencia_pct','lacuna','pesos_iniciais_pct'],
      ...data.map(d=>[d.day,d.signal,d.base,d.n,main,d.values[0],benchmark,d.values[1],d.reason,portfolio?state.weights.join('/'):null])];
    state.chartReturns={data,type,labels:[main,benchmark]};
    return panel('Variação por preço',options+coverage+chart('performance')+
     `<p class="muted">Sinal na segunda-feira. Execução no fechamento do pregão seguinte. Pesos iguais dentro de cada classe entre os nomes aprovados, mesmo quando há menos de 15. Sem custos, impostos ou recebimento de proventos em dinheiro. Quantidade ajustada por eventos identificados. ${type==='misto'?'As duas metades voltam a 50% semanalmente. ':''}${portfolio?'CDI é referência de juros. A carteira é teórica, sem aportes posteriores.':'Os ETFs são referências de preço em reais e podem diferir dos índices.'}</p>`+
      (breaks.length?`<details><summary>${breaks.length} intervalos sem retorno</summary>${breaks.map(p=>`<p>Até ${date(p.day)} · ${esc(p.reason)}</p>`).join('')}</details>`:''),
      last?button('retorno'):'');
  }
  function performance(){
    const p=state.chartReturns;
    if(p)plot('performance',p.data.map(d=>({...d,detail:d.n?'Ativos em carteira · '+d.n:''})),p.labels,'Variação acumulada no trecho (%)','%');
  }
  function top(){
    return panel('Até 15 por classe · '+label(),`<div class="row"><div class="toggle"><button data-freq="0" aria-pressed="${!state.freq}">Seleção em ${date(current())}</button><button data-freq="1" aria-pressed="${state.freq}">Recorrentes</button></div>
      <label>Buscar ativo<input type="search" id="search" placeholder="Código, nome ou setor" value="${esc(state.search)}"></label></div><p id="count"></p><div id="cards" class="cards"></div>`,button('ranking'))+panel('Entradas e saídas',movement());
  }
  function cards(){
    const ds=dates(),obs=new Map(),cs=[['sinal','posicao','ticker','nota','nota_15',...keys.map(k=>'percentil_'+k)]];
    for(const d of ds){
      row(d).top.forEach((t,i)=>{
        const last=obs.get(t.ticker);
        obs.set(t.ticker,{...t,day:d,n:(last?.n||0)+1,pos:i+1});
        cs.push([d,i+1,t.ticker,t.score,row(d).corte15,...t.percentis]);
      });
      if(!row(d).top.length)cs.push([d,null,null,null,null,null,null,null,null]);
    }
    const source=state.freq?[...obs.values()].sort((a,b)=>b.n-a.n||a.ticker.localeCompare(b.ticker)):
      row(current()).top.map(t=>obs.get(t.ticker));
    csv.ranking=cs;
    const filtered=source.filter(r=>{
      const m=state.metadata[state.kind]?.[r.day]?.[r.ticker];
      return [r.ticker,m?.nome,m?.setor].join(' ').toLowerCase().includes(state.search.trim().toLowerCase());
    });
    $('#count').textContent=state.freq?`${filtered.length} códigos em ${ds.length} sinais. Contagem apenas de aparições na seleção.`:
      (!source.length?'Nenhum ativo passou pelos quatro cortes. Não existe nota da 15ª posição.':`${filtered.length} de ${source.length} selecionados. ${source.length<15?'A lista ficou abaixo de 15.':''}`);
    $('#cards').innerHTML=filtered.map(t=>{
      const m=state.metadata[state.kind]?.[t.day]?.[t.ticker];
      return `<button data-asset="${esc(t.ticker)}" class="card"><div class="row"><b>${esc(t.ticker)}</b>${state.freq?t.n+' / '+ds.length:'#'+t.pos}</div>
       <small>${esc(m?.nome||m?.setor||label())}</small><small>Nota ${fmt(t.score)} · ${date(t.day)}</small></button>`;
    }).join('');
  }
  function openAsset(ticker){
    const ds=dates(),history=ds.map(day=>{
      const r=row(day),i=r.top.findIndex(t=>t.ticker===ticker);
      return {day,pos:i<0?null:i+1,t:r.top[i],values:[r.top[i]?.score??null,r.corte15],detail:i<0?'Fora da seleção desta origem':'Posição '+(i+1)};
    });
    const selected=history.filter(x=>x.t),last=selected.at(-1);
    if(!last)return;
    const details=state.metadata[state.kind]?.[last.day]?.[ticker];
    const historyTable=history.slice().reverse().map(p=>[date(p.day),p.pos??'—',fmt(p.values[0]),fmt(p.values[1])]);
    $('#assetContent').innerHTML=`<h2>${esc(ticker)}</h2><p>${esc(details?.nome||'Nome indisponível na origem')} · ${esc(details?.setor||'Setor indisponível')}</p>
      <p>${state.source==='simulacao'?'Simulação retrospectiva':'Coletas Top 15'} · ${selected.length} aparições em ${ds.length} sinais.</p>
      <p><b>Última seleção em ${date(last.day)}</b> · #${last.pos} · Nota ${fmt(last.t.score)}</p>
      <p>Preço anterior ao sinal ${details?money(details.preco*100):'indisponível no arquivo agregado'}.</p>
      ${table(['Fator','Medida','Percentil'],keys.map((k,i)=>[titles[state.kind][i],val(factorValue(i,details?.[k]),unit(i)),fmt(last.t.percentis[i])]))}
      ${details?`<p class="muted">Referência ${date(details.referencia)} · Entrega ${date(details.entrega)} · Versão ${esc(details.versao)}</p>`:''}
      <p>Uma ausência no Top 15 não informa a nota do ativo. O corte fica em branco quando a lista não chega a 15.</p>${chart('trajectory')}
      <details><summary>Valores por sinal</summary>${table(['Data','Posição','Nota','Corte'],historyTable)}</details>${button('ativo')}`;
    csv.ativo=[['data','ticker','posicao','nota','corte15',...keys.map(k=>'percentil_'+k)],...history.map(h=>[h.day,ticker,h.pos,...h.values,...(h.t?.percentis||[null,null,null,null])])];
    if(!$('#asset').open)$('#asset').showModal();
    $('#asset').scrollTop=0;
    plot('trajectory',history,['Nota de '+ticker,'Corte da 15ª posição'],'Nota (pontos)','');
  }
  function allocation(){
    const field=(group,i,name,v)=>`<label>${name}<input data-group="${group}" data-i="${i}" type="number" min="0" max="${group==='weights'?100:10000000000}" step="${group==='weights'?1:.01}" value="${group==='weights'?v:v/100}"></label>`;
    return panel('Alocação inicial',`<p>Os perfis definem o peso inicial de cada bloco. Cada seleção recebe seu peso dividido apenas entre os nomes presentes. Se faltar uma classe inteira, seu orçamento fica sem alocação.</p>
      <div class="toggle">${Object.keys(profiles).map((name,i)=>`<button data-profile="${i}" aria-pressed="${profiles[name].join()===state.weights.join()}">${name}</button>`).join('')}</div>
      <p>Pesos em %</p><div class="form-grid">${names.map((name,i)=>field('weights',i,name,state.weights[i])).join('')}</div>
      <p>${field('initial',0,'Aporte inicial em R$',state.initial)}</p><div id="initial"></div>`)+
      panel('Revisão trimestral sem vendas',`<p>Informe os saldos atuais e o caixa do trimestre. O aporte reforça primeiro os blocos mais distantes da meta. Os valores ficam neste navegador e não alteram o gráfico.</p>
      <div class="form-grid">${names.map((n,i)=>field('balances',i,n+' · R$',state.balances[i])).join('')}</div><p>Caixa disponível em R$</p>
      <div class="form-grid">${['Mês 1','Mês 2','Mês 3','Proventos líquidos'].map((n,i)=>field('cash',i,n,state.cash[i])).join('')}</div>
      <p><button id="example">Carregar exemplo</button> <button id="resetPlan">Limpar valores</button></p><div id="quarter"></div>`)+
      '<div id="portfolio"></div>';
  }
  function updatePlan(){
    const {weights,balances,cash,initial}=state;
    $$('[data-profile]').forEach((el,i)=>el.setAttribute('aria-pressed',String(Object.values(profiles)[i].join()===weights.join())));
    if(!sumsTo100(weights)){
      $('#initial').textContent='A soma dos pesos precisa ser 100%, com números inteiros de 0 a 100.';
      $('#quarter').replaceChildren();$('#portfolio').replaceChildren();return;
    }
    const getCount=i=>i<2?row(current(),i===0?'acoes':'fiis').top.length:1;
    const amounts=Number.isSafeInteger(initial)&&initial>=100000?purchases([0,0,0,0],weights,initial):null;
    $('#initial').innerHTML=amounts?table(['Bloco','Peso','Orçamento','Por ativo¹'],names.map((n,i)=>{
      const count=getCount(i);
      return [n+(i<2?' ('+count+')':''),weights[i]+'%',money(amounts[i]),count?money(amounts[i]/count):'Sem seleção'];
    }))+'<small>¹ Frações teóricas, arredondadas para exibição. O orçamento não considera custos, impostos ou lotes de negociação.</small>':'Informe um aporte válido de pelo menos R$ 1.000,00.';
    const total=cash.reduce((a,b)=>a+b,0);
    const buy=cash.every(x=>Number.isFinite(x)&&x>=0)?purchases(balances,weights,total):null;
    $('#quarter').innerHTML=buy?`<p>Caixa do trimestre · <b>${money(total)}</b></p>${table(['Bloco','Aporte','Saldo final'],names.map((n,i)=>[n,money(buy[i]),money(balances[i]+buy[i])]))}${button('plano')}`:'Confira os saldos e os aportes. Valores negativos são inválidos.';
    if(buy)csv.plano=[['bloco','peso_pct','saldo_reais','aporte_reais','final_reais'],...names.map((n,i)=>[n,weights[i],balances[i]/100,buy[i]/100,(balances[i]+buy[i])/100])];
    $('#portfolio').innerHTML=panel('Desempenho teórico','<p>Um aporte no início de cada trecho, sem recompor os pesos dos blocos durante a simulação. Somente o conteúdo dos dois blocos Top 15 muda semanalmente. O plano trimestral depende de caixa informado pelo usuário.</p>')+comparison(true);
    performance();
  }


  function indicators(){
    const ds=dates();
    csv.indicadores=[['sinal','candidatos','base','aprovados','selecionados','nota_15','entradas','saidas'],...ds.map(d=>{
      const r=row(d),f=r.funil,old=row(state.days[state.days.indexOf(d)-1])?.top.map(v=>v.ticker),now=r.top.map(v=>v.ticker);
      return [d,f.candidatos,f.base,f.aprovados,f.selecionados,r.corte15,old?now.filter(n=>!old.includes(n)).join(' '):null,old?old.filter(n=>!now.includes(n)).join(' '):null];
    })];
    const short=ds.filter(d=>row(d).top.length<15);
    return panel('Quantos passaram em cada semana?',`<p>Em ${short.length} de ${ds.length} sinais houve menos de 15 selecionados. ${ds.filter(d=>row(d).top.length===0).length} com seleção vazia.</p>${chart('eligibility')}
      <details><summary>Consultar todas as datas</summary>${table(['Sinal','Candidatos','Base','Passaram','Seleção','Corte'],csv.indicadores.slice(1).reverse().map(r=>[date(r[0]),...r.slice(1,5),fmt(r[5])]))}</details>`,button('indicadores'))+comparison();
  }
  function render(){
    const nav=$$('nav a'),target=nav.find(a=>a.hash==='#'+tab())||nav[2];
    for(const a of nav){if(a===target)a.setAttribute('aria-current','page');else a.removeAttribute('aria-current');}
    $('#title').textContent=target.textContent;
    const section=target.hash.slice(1);
    const trial=state.source==='simulacao';
    $('#mode').textContent=trial?'Top 15 · Simulação retrospectiva':'Top 15 · Coletas efetivas';
    for(const b of $$('[data-source]'))b.setAttribute('aria-pressed',String(b.dataset.source===state.source));
    for(const b of $$('[data-kind]'))b.setAttribute('aria-pressed',String(b.dataset.kind===state.kind));
    const empty=!state.days?.length;
    const staticTab=['psyche','introducao','modelos'].includes(section);
    $('.controls').hidden=empty||staticTab;
    $('#notice').textContent=state.error||(empty?'Ainda não há coletas efetivas com os quatro fatores da versão 2. O acervo Top 20 permanece separado.':
      trial?'Prévia em validação. Dados históricos revisados e cobertura parcial dos proventos. Algumas versões só ficaram disponíveis depois do sinal. A simulação não representa uma seleção publicada na época nem uma carteira executada.':
        'Coletas registradas com a regra Top 15. O histórico começa na primeira coleta validada.')+(state.returnError?' Arquivo de retornos ausente ou incompatível.':'');
    const mount=$('#content');
    if(section==='psyche'){
      mount.innerHTML=panel('Do orçamento à carteira','<p>Organize os gastos, defina a reserva de emergência e separe o dinheiro de objetivos de curto prazo. A escolha dos ativos vem depois.</p><p>Acompanhe a seleção semanal para conhecer as empresas e os fundos. No fim de cada trimestre, junte o que reservou e os proventos líquidos recebidos. Reforce os blocos abaixo da meta, sem vender para ajustar percentuais.</p><p><a href="#introducao">Entenda os quatro fatores</a> · <a href="#hibrida">Planeje os aportes</a></p>');return;
    }
    if(section==='introducao'){mount.innerHTML=explanation();return;}
    if(section==='modelos'){
      mount.innerHTML=panel('ML em modo sombra','<p>Os modelos não alteram a seleção fundamentalista nem os pesos. A nova referência requer previsões registradas antes da realização e preços de saída em unidades comparáveis.</p><p>Sem previsões efetivas do Top 15 neste histórico. O recálculo retrospectivo não alimenta o treinamento. A comparação começa quando houver observações com resultado conhecido.</p><p><a href="index.html#modelos">Consultar o ML da regra Top 20</a></p>');return;
    }
    if(empty){mount.innerHTML=panel('Histórico indisponível','<p>Use o seletor de origem para consultar outra série. Uma falha de arquivo não representa zero aprovados.</p>');return;}
    $('#date').value=current();
    $('#prev').disabled=state.index===0;$('#next').disabled=state.index===state.days.length-1;
    $('#period').value=state.period;
    if(section==='top15'){mount.innerHTML=top();cards();}
    if(section==='hibrida'){mount.innerHTML=allocation();updatePlan();}
    if(section==='overview'){mount.innerHTML=overview();analysisCharts();performance();}
    if(section==='indicadores'){
      mount.innerHTML=indicators();
      plot('eligibility',dates().map(day=>{const f=row(day).funil;return {day,values:[f.base,f.aprovados,f.selecionados]};}),
        ['Base elegível','Aprovados','Selecionados'],'Quantidade de ativos','');performance();
    }
  }
  let serial=0;
  async function get(path){
    const response=await fetch(path,{cache:'no-store'});
    if(!response.ok)throw Error(path);
    return response.json();
  }
  async function load(source){
    const serialNow=++serial;
    state.days=[];state.source=source;state.curves=null;state.error='';state.returnError=false;state.metadata={};
    $('#notice').textContent='Carregando…';$('#content').replaceChildren();$('.controls').hidden=true;
    try{
      const data=await get('data/psyche15/'+source+'.json');
      if(serialNow!==serial)return;
      const trial=source==='simulacao';
      if(data.schema!==2||data.versao!=='PSYCHE_15_V2'||data.origem!==(trial?'SIMULACAO_RETROSPECTIVA':'COLETA_V2'))throw Error('origem');
      const days=Object.keys(data.datas).sort();
      if(days.some(d=>d<'2022-01-03'||!data.datas[d].acoes?.funil||!data.datas[d].fiis?.funil))throw Error('dados');
      if(days.length>1){
        try{
          const curves=await get('data/psyche15/'+(trial?'retornos':'observados')+'.json');
          if(serialNow!==serial)return;
          if(curves.metodo!==data.metodo||curves.origem!==data.origem||curves.acoes.length!==days.length-1||
            curves.fiis.length!==days.length-1||curves.referencias.length!==days.length-1||
            curves.acoes.some((r,i)=>r.sinal!==days[i]||curves.fiis[i].sinal!==days[i]))throw Error('vínculo');
          state.curves=curves;
        }catch{if(serialNow!==serial)return;state.returnError=true;}
      }
      if(trial&&['localhost','127.0.0.1'].includes(location.hostname)&&new URLSearchParams(location.search).has('fichas')){
        const metadata=await Promise.all(['acoes','fiis'].map(k=>get('fichas_'+k+'.json').catch(()=>null)));
        if(serialNow!==serial)return;
        state.metadata={acoes:metadata[0],fiis:metadata[1]};
      }
      state.data=data;state.days=days;state.index=days.length-1;
      $('#date').innerHTML=days.map(d=>`<option value="${esc(d)}">${date(d)}</option>`).reverse().join('');
    }catch{
      if(serialNow!==serial)return;
      state.error='Arquivo de seleção ausente ou incompatível. Não foi possível verificar as datas desta origem.';
    }
    render();
  }
  document.addEventListener('click',event=>{
    const button=event.target.closest('button');
    if(!button)return;
    const d=button.dataset;
    if(d.csv){download(d.csv);return;}
    if(d.source){load(d.source);return;}
    if(d.asset){openAsset(d.asset);return;}
    if(d.kind){state.kind=d.kind;state.search='';}
    else if(d.freq!=null){state.freq=d.freq==='1';state.search='';}
    else if(d.factor!=null)state.factor=+d.factor;
    else if(d.curve)state.mode=d.curve;
    else if(d.profile!=null)state.weights=[...Object.values(profiles)[+d.profile]];
    else if(button.id==='prev')state.index=Math.max(0,state.index-1);
    else if(button.id==='next')state.index=Math.min(state.days.length-1,state.index+1);
    else if(button.id==='example'){state.weights=[...profiles.Balanceado];state.balances=[1800000,1400000,1000000,800000];state.cash=[150000,150000,150000,50000];}
    else if(button.id==='resetPlan'){state.balances=[0,0,0,0];state.cash=[0,0,0,0];}
    else return;
    render();
  });
  document.addEventListener('change',e=>{
    const el=e.target;
    if(el.id==='date')state.index=state.days.indexOf(el.value);
    else if(el.id==='period')state.period=+el.value;
    else if(el.id==='factor')state.factor=+el.value;
    else return;
    render();
  });
  document.addEventListener('input',e=>{
    const el=e.target;
    if(el.id==='search'){state.search=el.value;cards();return;}
    if(!el.dataset.group)return;
    const key=el.dataset.group,value=el.validity.valid&&el.value!==''?el.valueAsNumber:NaN;
    if(key==='initial')state.initial=Math.round(value*100);
    else state[key][+el.dataset.i]=key==='weights'?value:Math.round(value*100);
    updatePlan();
  });
  window.addEventListener('hashchange',()=>{if($('#asset').open)$('#asset').close();render();scrollTo(0,0);});
  let timer,prevWidth=innerWidth;
  window.addEventListener('resize',()=>{
    if(innerWidth===prevWidth)return;
    prevWidth=innerWidth;clearTimeout(timer);timer=setTimeout(render,150);
  });
  load('simulacao');
})();
