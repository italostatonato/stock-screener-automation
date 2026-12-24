/* Price returns. No interpolation, portfolio substitutions or joining across breaks. */
const RadarReturns = (()=>{
  const components=['acoes_top20','fiis_top20','cdi','ivvb11'];
  const positive=x=>Number.isFinite(x)&&x>0;
  const valid=w=>w?.cobertura===20 && Number.isFinite(w.retorno) && w.retorno>=-1;
  const key=w=>w.inicio+'/'+w.fim;
  function intervals(source,kind,cutoff){
    const actions=new Map((source?.acoes||[]).map(w=>[key(w),w]));
    const funds=new Map((source?.fiis||[]).map(w=>[key(w),w]));
    const pairs=kind==='fiis'?funds:actions;
    const rows=[];
    for(const [id,row] of pairs){
      if(row.fim>cutoff) continue;
      const a=actions.get(id),f=funds.get(id);
      const required=kind==='acoes'?[a]:kind==='fiis'?[f]:[a,f];
      if(required.some(w=>!w)) continue; // no shared interval
      const ok=required.every(valid);
      rows.push({start:row.inicio,end:row.fim,a:a?.retorno,f:f?.retorno,ok,
        errors:required.flatMap(w=>w.falhas||[]),adjustments:required.flatMap(w=>w.ajustes||[])});
    }
    return rows;
  }
  function blocks(rows){
    const result=[];
    let block;
    for(const row of rows){
      if(!row.ok){ block=null;continue; }
      if(!block||block.at(-1).end!==row.start){
        block=[];
        result.push(block);
      }
      block.push(row);
    }
    return result;
  }
  function indexMaps(indices,etf){
    return Object.fromEntries(Object.entries({...indices,IVVB11:etf}).map(([key,points])=>[
      key,new Map((points||[]).filter(r=>positive(r.valor)).map(r=>[r.data,r.valor]))
    ]));
  }
  function calculate(rows,kind,refs,weights,names,weekly){
    const spans=[];
    for(const block of blocks(rows)){
      const dates=[block[0].start,...block.map(r=>r.end)];
      const isHybrid=kind==='hibrida';
      // Proventos em dinheiro e fluxos futuros não entram nesses níveis.
      const eligible=d=>!isHybrid||((!weights.cdi||refs.CDI?.has(d))&&(!weights.ivvb11||refs.IVVB11?.has(d)));
      const selection=weekly(dates.filter(eligible));
      // An opening weekend has no index level. Keep original prices in the archive.
      if(refs.IBOV&&refs.IFIX&&refs.CDI){
        const common=selection.findIndex(d=>refs.IBOV.has(d)&&refs.IFIX.has(d)&&refs.CDI.has(d));
        if(common>0&&common<selection.length-1) selection.splice(0,common);
      }
      if(selection.length<2) continue;
      const start=selection[0],end=selection.at(-1);
      const levels={acoes_top20:1,fiis_top20:1};
      const relative=(name,d)=>{
        const m=refs[name];
        return m?.has(start)&&m.has(d)?m.get(d)/m.get(start):null;
      };
      let mixed=1,cursor=dates.indexOf(start);
      const points=selection.map((d,i)=>{
        let ra=1,rf=1;
        while(cursor<block.length&&block[cursor].end<=d){
          const r=block[cursor++];
          if(kind!=='fiis') ra*=1+r.a;
          if(kind!=='acoes') rf*=1+r.f;
        }
        mixed*=.5*(ra+rf);
        levels.acoes_top20*=ra;
        levels.fiis_top20*=rf;
        levels.cdi=relative('CDI',d);
        levels.ivvb11=relative('IVVB11',d);
        const componentReturns={contributions:{}};
        for(const k of components){
          componentReturns[k]=levels[k]==null?null:100*(levels[k]-1);
          if(isHybrid) componentReturns.contributions[k]=weights[k]===0?0:weights[k]*componentReturns[k];
        }
        const value=isHybrid?Object.values(componentReturns.contributions).reduce((a,b)=>a+b,0)
          :kind==='misto'?(mixed-1)*100:componentReturns[kind+'_top20'];
        const comparisons=names.map(name=>{
          if(name==='Top 20 Ações') return componentReturns.acoes_top20;
          if(name==='Top 20 FIIs') return componentReturns.fiis_top20;
          const ratio=relative(name,d);
          return ratio===null?null:(ratio-1)*100;
        });
        return {date:d,base:start,values:[value,...comparisons],componentReturns};
      });
      spans.push({start,end,points});
    }
    return spans;
  }
  const get=async path=>{
    const res=await fetch('data/'+path+'.json',{cache:'no-store'});
    if(!res.ok) throw Error('Falha carregando '+path);
    return res.json();
  };
  let cache;
  async function load(snapshot){
    cache??=Promise.all(['historico/retornos','historico/indices','historico/observados','ml-audit/index']
      .map(path=>get(path).catch(()=>null)));
    const [history,indices,observed,dates]=await cache;
    const result={history,indices,observed:snapshot.carteira_vs?.intervalos_observados||observed};
    if(snapshot.modelos_ml){
      try{
        if(!Array.isArray(dates)) throw Error('índice de auditoria');
        if(dates.includes(snapshot.data)){
          const patch=await get('ml-audit/'+snapshot.data);
          if(patch.data!==snapshot.data||patch.modelos_ml?.auditoria?.versao!==1) throw Error('revisão de ML');
          Object.assign(snapshot.modelos_ml,patch.modelos_ml);
        }
      }catch{
        snapshot.modelos_ml={};
        snapshot.erroAuditoria=true;
      }
    }
    return result;
  }

  function controls(id,labels){
    ensureChartPeriodControls(id,labels);
    const bar=document.querySelector('.chart-periodbar[data-chart="'+id+'"]');
    if(!bar) return;
    let wrap=bar.parentNode.querySelector('.returns-source[data-for="'+id+'"]');
    if(!wrap){
      wrap=document.createElement('div');
      wrap.dataset.for=id;
      wrap.className='returns-source';
      wrap.setAttribute('role','group');
      wrap.setAttribute('aria-label','Origem dos retornos');
      bar.before(wrap);
      for(const [key,title] of [['simulacao','Simulação retrospectiva'],['coletas','Coletas do Radar']]){
        const btn=document.createElement('button');
        btn.type='button';btn.dataset.origin=key;btn.textContent=title;
        btn.onclick=()=>{
          state.returnOrigin=key;
          renderOverviewPerformance();renderHybridPortfolio();renderProxyCharts();
        };
        wrap.append(btn);
      }
    }
    wrap.querySelectorAll('button').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.origin===state.returnOrigin)));
  }

  function render(id,noteId,comparison,title,names,summaryId,hybrid){
    const kind=comparison.replace('comparativo_','');
    const isHybrid=kind==='hibrida';
    const {history,indices,observed}=state.returns;
    state.returnOrigin??='simulacao';
    const trial=state.returnOrigin==='simulacao';
    const origin=trial?'Simulação retrospectiva':'Coletas do Radar';
    const all=intervals(trial?history:observed,kind,state.selectedDate);
    const dates=[...new Set(all.flatMap(r=>[r.start,r.end]))];
    controls(id,dates);
    const win=labelsForPeriod(dates,id);
    const rows=all.filter(r=>r.start>=win[0]&&r.end<=win.at(-1));
    const refs=indexMaps(indices?.series,trial?history?.ivvb11:state.data.benchmarks?.IVVB11);
    const weights=isHybrid?hybridSettings.weights:null;
    const spans=calculate(rows,kind,refs,weights,names,trial?d=>d:weeklyLabels);
    const note=document.getElementById(noteId);
    const summary=summaryId&&document.getElementById(summaryId);
    const gaps=rows.filter(r=>!r.ok);
    const messages=gaps.map(r=>fmtDateShort(r.start)+' → '+fmtDateShort(r.end)+' · '+r.errors.join(', '));
    const last=spans.at(-1);
    document.querySelectorAll('.chart-ai[data-chart="'+id+'"]').forEach(item=>item.remove());
    if(!last){
      if(summary) summary.replaceChildren();
      if(isHybrid) renderHybridTable(hybrid,{});
      emptyPortfolioChart(id,noteId,origin+' · Sem dois pontos comparáveis nesta janela. '+messages.join(' / '));
      return;
    }
    const points=spans.flatMap((s,i)=>i?[null,...s.points]:s.points);
    const labels=points.map(p=>p?.date||'Lacuna');
    const datasets=[title.replace(/^Carteira (?!Híbrida)/,''),...names].map((label,i)=>({
      label,origin,bases:points.map(p=>p?.base||''),data:points.map(p=>p?.values[i]??null),
      spanGaps:false,tension:0,borderWidth:i?2:3,pointRadius:points.length>60?0:i?1.3:2,
      pointHitRadius:6,...(isHybrid&&!i?{color:hybridProfileColor()}:{})
    })).filter(ds=>ds.data.filter(Number.isFinite).length>=2);
    const lastSeries=datasets.map(ds=>({...ds,data:ds.data.slice(-last.points.length)}))
      .filter(ds=>Number.isFinite(ds.data.at(-1))&&Number.isFinite(ds.data[0]));
    const range=s=>fmtDateShort(s.start)+' a '+fmtDateShort(s.end);
    const unavailable=names.filter(n=>!lastSeries.some(ds=>ds.label===n));
    const truncated=last.end!==win.at(-1)||spans[0].start!==win[0];
    const method=trial?
      'Sinal com corte anterior à segunda. Compra no fechamento do primeiro pregão da semana. Dados revisados e aproximações podem incorporar informações conhecidas só depois do sinal.':
      'Variação observada entre coletas completas. Usa preços de tela, que podem estar defasados. Não representa operações executadas.';
    const headline=origin+' · '+range({start:spans[0].start,end:last.end})+'. '+
      (spans.length>1?spans.length+' trechos independentes. Cada trecho reinicia em 0%. ':'')+
      ((truncated||spans.length>1)?'Resultado do último trecho de '+range(last)+'. ':'')+
      (isHybrid?'Pesos iniciais, sem aportes posteriores ou vendas entre blocos. ':'')+
      (gaps.length?gaps.length+(gaps.length===1?' intervalo sem as 20 posições. ':' intervalos sem as 20 posições. '):'');
    note.replaceChildren();
    const intro=document.createElement('strong');intro.textContent=headline;note.append(intro);
    note.append(method+' Top 20 por preço, sem proventos em dinheiro, custos ou impostos. Índices podem incorporar proventos.');
    if(names.includes('IMOB')&&!refs.IMOB?.size&&trial) note.append(' IMOB indisponível. Só 9 das 477 datas coincidem, quatro com leituras conflitantes.');
    if(unavailable.length) note.append(' Sem base e fim comparáveis para '+unavailable.join(', ')+'.');
    const detail=document.createElement('details');
    const caption=document.createElement('summary');caption.textContent='Trechos, lacunas e fontes';detail.append(caption);
    const line=t=>{const p=document.createElement('p');p.textContent=t;detail.append(p);};
    for(const s of spans) line(range(s)+' · '+signedPctPoint(s.points.at(-1).values[0],1)+' · '+s.points.length+' pontos.');
    messages.forEach(text=>line('Interrupção em '+text+'.'));
    if(truncated) line('Janela solicitada de '+range({start:win[0],end:win.at(-1)})+'. Sem extrapolar os pontos disponíveis.');
    if(trial) line('COTAHIST B3 por ISIN. Ajustes de quantidade por eventos documentados. Sinais reconstruídos até '+fmtDateShort(history[kind==='fiis'?'fiis':'acoes'].at(-1)?.fim)+'.');
    if(isHybrid) line('IVVB11 · '+(trial?'COTAHIST B3':'cotações das coletas')+'. Só há pontos com referências disponíveis para os componentes com peso.');
    for(const name of names.filter(n=>!n.startsWith('Top 20'))){
      const meta=indices?.metadados?.[name];
      const missing=points.filter(p=>p&&!refs[name]?.has(p.date));
      line(name+' · '+(meta?.fonte||'sem série diária compatível')+'. '+(meta?.nota||'')+
        (missing.length?' Ausente em '+missing.length+' de '+points.filter(Boolean).length+' datas, de '+fmtDateShort(missing[0].date)+' a '+fmtDateShort(missing.at(-1).date)+'.':''));
    }
    note.append(detail);
    if(summary){
      overviewPerformanceSummary(summaryId,comparison,lastSeries);
      const p=document.createElement('strong');p.textContent=origin+' · '+range(last);
      summary.prepend(p);
    }
    if(isHybrid) renderHybridTable(hybrid,last.points.at(-1).componentReturns);
    makeChart(id,{type:'line',data:{labels,datasets},options:baseOptions({
      interaction:{mode:'index',intersect:false},
      plugins:{valueLabelPlugin:{enabled:true,datasetIndex:0,suffix:'%',maxLabels:window.innerWidth<=440?3:6,hideZero:true,color:'#1f3552'},
        tooltip:{callbacks:{title:items=>fmtDateShort(items[0]?.label),
          label:c=>c.dataset.label+' · '+signedPctPoint(c.parsed.y,1),
          footer:items=>'Base de '+fmtDateShort(items[0].dataset.bases[items[0].dataIndex])}}},
      scales:{x:{title:axisTitle('Data'),ticks:{autoSkip:true,maxTicksLimit:window.innerWidth<=440?4:chartMaxTicks(id),maxRotation:0,minRotation:0,
        callback:function(i){const d=labels[i];return d==='Lacuna'?'':points.length>50?d.slice(5,7)+'/'+d.slice(2,4):fmtDateShort(d).slice(0,5);}}},
        y:{grace:'18%',title:axisTitle('Retorno (%)'),ticks:{callback:v=>fmtNum(v,1)+'%'}}}
    })});
  }
  return {load,render,intervals,blocks,indexMaps,calculate};
})();
if(typeof module!=='undefined') module.exports=RadarReturns;
