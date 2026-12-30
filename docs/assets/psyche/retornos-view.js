/* Each chart owns its filters. Chart, figures, readout and export consume
   the very same RadarReturns.view, including its single active interval. */
const ReturnPanel=(()=>{
  const panels=new Map();
  const origins={simulacao:'Simulação retrospectiva',coletas:'Coletas do Radar',legado:'Carteiras legadas'};
  const colors={CDI:'#19705a',IFIX:'#874889',IBOV:'#327ab1',IVVB11:'#b24e33',
    'Top 20 Ações':'#3779ae','Top 20 FIIs':'#ac7116'};
  const day=d=>d.split('-').reverse().join('/');
  const range=s=>day(s.start)+' a '+day(s.end);
  const percent=n=>n==null?'—':signedPctPoint(Math.abs(n)<.05?0:n,1);
  const el=(tag,text,cls)=>{
    const e=document.createElement(tag);
    if(text!=null) e.textContent=text;
    if(cls) e.className=cls;
    return e;
  };
  function button(text,action,active){
    const b=el('button',text);
    b.type='button';
    if(active!=null) b.setAttribute('aria-pressed',String(active));
    b.onclick=action;
    return b;
  }
  function mount(id,noteId,summaryId){
    const canvas=document.getElementById(id),box=canvas.closest('.chart-box');
    const root=el('section',null,'rr');
    root.dataset.for=id;
    root.setAttribute('aria-label','Retornos do Top 20');
    box.before(root);
    root.innerHTML=
      '<div class="rr-toolbar"><div role="group" class="rr-origin" aria-label="Origem dos retornos"></div>'+
      '<div role="group" class="chart-periodbar" aria-label="Período de busca"></div></div>'+
      '<div class="rr-scope"><div><b class="rr-count"></b><div class="rr-caption"></div></div>'+
      '<label><span class="sr-only">Trecho contínuo</span><select data-segments></select></label></div>'+
      '<div class="rr-summary" aria-live="polite"><div class="rr-heading"><div><small></small>'+
      '<strong data-range></strong></div><button type="button" class="csv-download">Baixar CSV</button></div>'+
      '<div class="rr-metrics"></div><div data-empty hidden></div></div>'+
      '<div class="rr-refs" role="group" aria-label="Séries no gráfico e no CSV"></div>';
    const get=selector=>root.querySelector(selector);
    const controls=get('.chart-periodbar'),select=get('[data-segments]');
    controls.dataset.chart=id;
    if(summaryId) get('.rr-summary').id=summaryId;
    const note=document.getElementById(noteId);
    const seek=el('div',null,'rr-seek'),slider=el('input'),readout=el('div',null,'rr-readout');
    slider.type='range';slider.min='0';slider.step='1';
    slider.setAttribute('aria-label','Consultar valores por data');
    seek.append(slider,readout);
    root.append(box,seek,note);
    const p={root,get,canvas,box,note,select,seek,slider,readout,origin:'simulacao',
      selection:new Map(),hidden:new Map()};
    for(const [key,label] of Object.entries(origins)){
      const b=button(label,()=>{p.origin=key;update(p);});
      b.dataset.origin=key;get('.rr-origin').append(b);
    }
    for(const [key,n] of Object.entries(RadarReturns.periods)){
      const b=button(n?key:'Tudo',()=>{state.chartWindows[id]=key;update(p);});
      b.dataset.period=key;
      b.setAttribute('aria-label',n?n+(n===1?' mês':' meses'):'Todo o período disponível');
      controls.append(b);
    }
    select.onchange=()=>{p.selection.set(p.scope,select.value);update(p);};
    get('.csv-download').onclick=()=>{
      const v=p.view;
      if(!v.active||v.error||v.cutoff!==state.selectedDate) return;
      downloadCsv([v.method,v.kind,v.origin,v.active.start,v.active.end].join(' '),RadarReturns.csv(v));
    };
    slider.oninput=()=>{
      const i=Number(slider.value),chart=state.charts[id];
      if(!chart) return;
      showPoint(p,i);
      const items=chart.data.datasets.flatMap((s,j)=>s.data[i]==null?[]:[{datasetIndex:j,index:i}]);
      chart.setActiveElements(items);
      const point=chart.getDatasetMeta(0).data[i];
      chart.tooltip.setActiveElements(items,{x:point.x,y:point.y});
      chart.update('none');
    };
    return p;
  }

  function showPoint(p,i){
    const v=p.view,point=v.active?.points[i];
    if(!point) return;
    const date=day(point.date);
    p.slider.value=i;
    p.readout.replaceChildren(el('b',date));
    const texts=v.series.map((s,j)=>{
      const item=el('span',s.label+' '+percent(s.values[i]));
      item.style.setProperty('--rr-line',p.palette[j]);p.readout.append(item);
      return item.textContent;
    });
    p.slider.setAttribute('aria-valuetext',[date,...texts].join(', '));
  }

  // Explanations do not create price observations or change a segment.
  const holidays={'2026-09-07':'Independência','2026-10-12':'Nossa Senhora Aparecida','2026-11-02':'Finados'};
  function unavailable(label,end){
    if(holidays[end]) return label==='CDI'?'Dia não útil':'Sem pregão';
    const rows=state.returns.indices?.series?.[label];
    const last=Array.isArray(rows)&&rows.at(-1)?.data;
    return last&&last<end?'Série até '+day(last):'Sem valor na data';
  }

  function stats(p){
    const {view:v,get,select}=p,s=v.active,spans=v.spans;
    const count=spans.length;
    get('.rr-count').textContent=count===1?'1 trecho contínuo':
      count?'Trecho '+(spans.indexOf(s)+1)+' de '+count+' · bases independentes':'Sem trecho contínuo';
    get('.rr-caption').textContent=(v.window?'Busca de '+range(v.window)+'. ':'')+
      (count>1?'O maior trecho abre por padrão. Escolha outro na lista.':
       v.gaps.length||v.missing.length?'Há lacunas no período.':'');
    select.replaceChildren();
    select.parentElement.hidden=count<2;
    for(const [i,span] of spans.entries()){
      const text=(i+1)+' · '+range(span)+' · '+percent(span.points.at(-1).values[0]);
      select.add(new Option(text,RadarReturns.key(span),false,s===span));
    }
    get('.rr-heading small').textContent=v.method+'  /  '+v.origin;
    const dates=get('[data-range]');
    dates.textContent=s?range(s):'Retorno indisponível';
    dates.dataset.start=s?.start||'';dates.dataset.end=s?.end||'';
    const empty=get('[data-empty]');
    empty.hidden=!v.error;empty.textContent=v.error||'';
    get('.csv-download').disabled=!!v.error;
    get('.csv-download').setAttribute('aria-label','Baixar CSV de '+v.title+(s?' de '+range(s):''));
    const metrics=get('.rr-metrics');
    metrics.replaceChildren();
    metrics.hidden=!!v.error;
    if(v.error) return;
    function metric(name,label,n){
      const card=el('div'),amount=el('b',percent(n));
      card.dataset.kpi=name;card.dataset.value=n??'';
      card.append(el('span',label),amount);
      if(n==null) card.append(el('small',unavailable(name,s.end)));
      metrics.append(card);
    }
    metric('return',v.kind==='hibrida'?'Retorno teórico':'Retorno de preço',v.total);
    metric('drawdown','Pior queda',v.drawdown);
    v.series.slice(1).forEach(s=>metric(s.label,s.label+' · '+RadarReturns.basis(s.label),s.values.at(-1)));
  }

  function references(p){
    const {get,view:v}=p;
    const bar=get('.rr-refs');
    const active=bar.contains(document.activeElement)?document.activeElement?.dataset.ref:null;
    bar.replaceChildren();
    bar.hidden=!!v.error;
    if(v.error) return;
    p.palette=v.series.map((s,i)=>i?colors[s.label]||'#6c4f23':'#1f3552');
    const main=el('b',v.title+(v.kind==='hibrida'?'':' · preço'));
    main.style.setProperty('--rr-line',p.palette[0]);bar.append(main);

    for(const r of v.options){
      const b=button(r.label+(r.available?(['IBOV','IFIX'].includes(r.label)?' · total':''):' · indisponível'),()=>{
        const hidden=p.hidden.get(v.kind);
        if(r.on) hidden.add(r.label);else hidden.delete(r.label);
        update(p);
      },r.on);
      b.dataset.ref=r.label;b.disabled=!r.available;
      b.style.setProperty('--rr-line',colors[r.label]||'#6c4f23');
      bar.append(b);
      if(active===r.label) b.focus({preventScroll:true});
    }
  }

  function notes(p){
    const {view:v,note}=p;
    note.replaceChildren();
    const line=(s,b=false)=>note.append(el(b?'strong':'div',s));
    if(p.origin==='legado') line('De 04/07 a 30/08/2026, as carteiras do arquivo de retornos diferem dos rankings publicados. A última posição é avaliada em 31/08.',true);
    if(v.active&&v.spans.length===1&&v.active.start>v.window.start){
      line('A base semanal comparável começa em '+day(v.active.start)+'.');
    }
    if(v.active && (v.active.end<v.window.end||v.window.end<v.cutoff)){
      line('O trecho termina em '+day(v.active.end)+'. A coleta selecionada é de '+day(v.cutoff)+'.',true);
    }
    if(v.active){
      const end=v.active.end,holiday=holidays[end];
      const references=(v.options||[]).filter(o=>o.on||!o.available);
      const missing=references.filter(o=>o.values.at(-1)==null&&['CDI','IFIX','IBOV'].includes(o.label));
      if(holiday&&missing.length){
        line(day(end)+' foi feriado de '+holiday+'. Não houve pregão nem dia útil de CDI. A carteira usa preços da coleta e as referências ficam em branco.',true);
      }else{
        const indexes=missing.filter(o=>o.label!=='CDI').map(o=>o.label);
        if(indexes.length) line(indexes.join(' e ')+' sem comparação em '+day(end)+'. Só usamos o índice real nas datas do trecho.',true);
        if(missing.some(o=>o.label==='CDI')) line('CDI sem base ou fim confirmado. Nenhuma taxa foi repetida.',true);
      }
      const cdi=references.find(o=>o.label==='CDI'&&o.on);
      if(cdi||v.kind==='hibrida'&&hybridSettings.weights.cdi>0){
        const updates=state.returns.indices?.metadados?.CDI?.atualizacoes||[];
        const stamp=updates.find(r=>r.fim===end);
        line('CDI calculado pela Psyche com a Taxa DI da B3 via BCB (SGS 12). A taxa da data final não entra no cálculo.'+
          (stamp?' Última taxa de '+day(stamp.ultima_taxa)+(stamp.modo==='reconciliacao_posterior'?', conferida após a coleta.':'.'):''));
      }
    }
    const trial=p.origin==='simulacao';
    line((trial?'Simulação com dados revisados. Algumas informações podem ter sido divulgadas após o sinal. ':
      'Preços de tela das coletas, sujeitos a defasagens. ')+
      'Top 20 por preço, sem proventos em dinheiro, custos ou impostos. IBOV e IFIX incluem proventos no retorno total.');
    const more=el('details');
    more.append(el('summary','Método, fontes e lacunas'));
    const detail=t=>more.append(el('p',t));
    detail(trial?'COTAHIST B3 por ISIN, com ajustes de quantidade documentados. Sinal anterior à segunda-feira e execução no fechamento do primeiro pregão da semana.':
      'Cada composição usa as 20 posições do arquivo de carteiras e os preços das coletas. Os retornos são compostos até a última observação da semana. A curva não representa ordens executadas.');
    if(v.kind==='hibrida') detail('Pesos iniciais sobre o trecho escolhido, sem aportes, vendas ou reposição de pesos entre blocos. CDI e IVVB11 com peso positivo exigem valores nas datas de avaliação.');
    if(v.kind==='misto') detail('A cada observação semanal, 50% em cada classe. As duas precisam cobrir exatamente o mesmo intervalo.');
    detail('Pior queda mede a maior perda desde um pico anterior nas observações do trecho. Cada trecho tem uma base própria.');
    for(const g of v.gaps) detail('Interrupção de '+range(g)+' · '+g.errors.join(' / ')+'.');
    for(const m of v.missing) detail('Componente sem cotação em '+m+'.');
    for(const r of v.options||[]){
      const meta=state.returns.indices?.metadados?.[r.label];
      const source=meta?.fonte||(r.label==='IVVB11'?(trial?'COTAHIST B3':'coletas do Radar'):r.label.startsWith('Top 20')?'mesmo arquivo de carteiras':'arquivo de índices ausente');
      detail(r.label+(r.available?'':' indisponível')+' · '+source+'. '+(meta?.nota||'')+
        (r.absent.length&&r.available?' Sem observação em '+r.absent.map(day).join(', ')+'.':''));
    }
    note.append(more);
  }

  function chart(p){
    const {id,view:v,box,canvas,seek}=p;
    box.hidden=seek.hidden=!!v.error;
    if(v.error){destroy(id);p.readout.replaceChildren();return;}
    const labels=v.active.points.map(w=>w.date);
    const long=labels.length>52;
    const dateTicks=scale=>{
      // Include both ends and use the actual canvas width, also on rotation.
      const n=labels.length, slots=Math.min(n,8,Math.max(2,Math.floor(scale.width/72)));
      scale.ticks=Array.from({length:slots},(_,j)=>({value:Math.round(j*(n-1)/(slots-1))}));
    };
    canvas.setAttribute('aria-label',v.title+' · '+v.origin+' · '+range(v.active)+' · '+percent(v.total));
    const datasets=v.series.map((s,j)=>({
      label:s.label,data:s.values.slice(),color:p.palette[j],order:j,
      borderWidth:j?2:3,tension:0,spanGaps:false,pointRadius:labels.length>60?0:j?1.4:2.4,
      pointHoverRadius:4,pointHitRadius:10
    }));
    p.slider.max=labels.length-1;showPoint(p,labels.length-1);
    makeChart(id,{type:'line',data:{labels,datasets},options:baseOptions({
      animation:false,interaction:{mode:'index',axis:'x',intersect:false},
      onHover:(_,items)=>{if(items.length) showPoint(p,items[0].index);},
      plugins:{legend:{display:false},valueLabelPlugin:{enabled:false},
        tooltip:{enabled:true,displayColors:true,callbacks:{
          title:items=>day(items[0].label),
          label:c=>(c.datasetIndex?c.dataset.label+(['IBOV','IFIX'].includes(c.dataset.label)?' total':''):v.kind==='hibrida'?'Teórica':'Preço')+' · '+percent(c.parsed.y),
          footer:()=> 'Base '+day(v.active.start)}}},
      scales:{
        x:{title:axisTitle('Data'),grid:{display:false},afterBuildTicks:dateTicks,ticks:{autoSkip:false,
          maxRotation:0,minRotation:0,
          callback:i=>long?labels[i].slice(5,7)+'/'+labels[i].slice(2,4):day(labels[i]).slice(0,5)}},
        y:{grace:'8%',title:axisTitle('Retorno (%)'),ticks:{maxTicksLimit:7,callback:n=>fmtNum(n,1)+'%'}}
      }
    })});
  }

  function update(p){
    const {id,origin,title,kind,names,get}=p;
    const period=state.chartWindows[id]||'3M';
    p.scope=[kind,origin,period,state.selectedDate].join('/');
    if(!p.hidden.has(kind)) p.hidden.set(kind,new Set());
    p.root.querySelectorAll('[data-origin]').forEach(e=>e.setAttribute('aria-pressed',e.dataset.origin===origin));
    get('.chart-periodbar').querySelectorAll('button').forEach(e=>e.setAttribute('aria-pressed',e.dataset.period===period));
    p.view=RadarReturns.view({data:state.returns,cutoff:state.selectedDate,etf:state.data.benchmarks?.IVVB11,
      kind,origin,title,names,weights:kind==='hibrida'?hybridSettings.weights:null,
      hidden:[...p.hidden.get(kind)],segment:p.selection.get(p.scope),period});
    stats(p);references(p);notes(p);chart(p);
    if(kind==='hibrida') renderHybridTable(p.hybrid,p.view.active?.points.at(-1).componentReturns||{});
  }

  function render(id,noteId,comparison,title,names,summaryId,hybrid){
    if(!panels.has(id)) panels.set(id,mount(id,noteId,summaryId));
    const p=panels.get(id);
    Object.assign(p,{id,kind:comparison.replace('comparativo_',''),title:title.replace(/^Carteira (?!Híbrida)/,''),names,hybrid});
    update(p);
  }
  return {render};
})();
