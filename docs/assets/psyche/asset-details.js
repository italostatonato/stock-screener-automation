/* Fichas de ações e FIIs. Capturas e simulação têm fontes e janelas independentes. */
(function (root) {
  'use strict';
  const keys = {
    acao: { price: 'Preço', score: 'score', dy: 'Dividend Yield', multiple: 'Preço/VPA', extra: 'ROA' },
    fii: { price: 'PREÇO ATUAL (R$)', score: 'score', dy: 'DIVIDEND YIELD', multiple: 'P/VP', extra: 'LIQUIDEZ DIÁRIA (R$)' }
  };
  const labels = {price:'Preço', score:'Score do Radar', dy:'Dividend yield', multiple:'P/VP', extra:'Indicador'};
  const rowList = (snap, type) => snap?.[type === 'fii' ? 'fiis' : 'acoes'] || [];
  const normalize = v => String(v ?? '').trim().toUpperCase();
  const findRecord = (snap,type,ticker) => rowList(snap,type).find(row=>normalize(row[type==='fii'?'FUNDOS':'Ação'])===normalize(ticker));
  const number=x=>{
    if(typeof x==='string'&&/^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:e[+-]?\d+)?$/i.test(x.trim()))x=Number(x);
    return typeof x==='number'&&Number.isFinite(x)?x:null;
  };
  const rowScore=row=>number(row?.score ?? row?.Score);
  const simulationUrl='data/historico/simulacao.json';
  const simulationKind='SIMULACAO_RETROSPECTIVA';
  const simulationCache=new WeakMap();
  const week=7*86400000;
  function loadSimulation(fetcher=root.fetch){
    if(!simulationCache.has(fetcher)){
      const request=Promise.resolve().then(()=>fetcher.call(root,simulationUrl,{cache:'no-cache'}))
        .then(response=>{
          if(!response.ok)throw Error('HTTP '+response.status);
          return response.json();
        }).then(data=>{
          if(data?.schema!==1||data.tipo!==simulationKind||!data.acoes||!data.fiis)throw Error('Origem inválida');
          return data;
        }).catch(error=>{simulationCache.delete(fetcher);throw error;});
      simulationCache.set(fetcher,request);
    }
    return simulationCache.get(fetcher);
  }
  function validWeek(row){
    return Array.isArray(row?.top)&&row.top.length===20&&row.top.every((entry,i,all)=>
      Array.isArray(entry)&&typeof entry[0]==='string'&&/^[A-Z0-9]{4,12}$/.test(entry[0])&&
      Number.isFinite(entry[1])&&entry[1]>=0&&entry[1]<=100&&(!i||entry[1]<=all[i-1][1]))&&
      new Set(row.top.map(entry=>entry[0])).size===20&&
      [row.dy,row.pisos,row.universo,row.elegiveis,row.sensibilidade].every(Number.isInteger)&&
      row.universo>=row.pisos&&row.pisos>=row.dy&&row.dy>=row.elegiveis&&row.elegiveis>=20&&
      row.sensibilidade>=0&&row.sensibilidade<=20;
  }
  function simulationWindow(data,group,end){
    if(data?.schema!==1||data.tipo!==simulationKind||!['acoes','fiis'].includes(group))return [];
    const book=data[group]||{};
    const dates=Object.keys(book).filter(d=>/^\d{4}-\d{2}-\d{2}$/.test(d)&&(!end||d<=end)&&
      new Date(d).getUTCDay()===1&&new Date(d).toISOString().slice(0,10)===d).sort();
    const result=[];
    // Include missing Mondays so a failed or absent edition breaks both lines.
    for(let ms=Date.parse(dates[0]);ms<=Date.parse(dates.at(-1));ms+=week){
      const date=new Date(ms).toISOString().slice(0,10), row=book[date];
      result.push({date,row:validWeek(row)?row:null});
    }
    return result;
  }
  function simulationSummary(weeks){
    const valid=weeks.filter(p=>p.row), assets=new Map();
    for(const {date,row} of valid)row.top.forEach(([ticker,value],i)=>{
      const rec=assets.get(ticker)||{ticker,aparicoes:0,decimos:0,melhor_posicao:20,primeira_aparicao:date};
      rec.aparicoes++;rec.decimos+=Math.round(value*10);
      rec.melhor_posicao=Math.min(rec.melhor_posicao,i+1);
      rec.ultima_aparicao=date;rec.ultima_nota=value;rec.ultimo_corte=row.top[19][1];
      assets.set(ticker,rec);
    });
    const rows=Array.from(assets.values(),({decimos,...r})=>({...r,score_medio:decimos/(10*r.aparicoes)}))
      .sort((a,b)=>b.aparicoes-a.aparicoes||b.score_medio-a.score_medio||a.ticker.localeCompare(b.ticker,'pt-BR'));
    return {rows,first:valid[0]?.date,last:valid.at(-1)?.date,total:valid.length,gaps:weeks.length-valid.length,
      sensitive:valid.filter(p=>p.row.sensibilidade<20).length};
  }
  function simulationPoints(weeks,ticker){
    const symbol=normalize(ticker);
    return weeks.map(({date,row})=>{
      const idx=row?.top.findIndex(([name])=>name===symbol)??-1;
      const value=idx<0?null:row.top[idx][1], cutoff=row?.top[19][1]??null;
      return {date,value,cutoff,rank:idx<0?null:idx+1,margin:value===null?null:value-cutoff,
        dy:row?.dy,pisos:row?.pisos,eligible:row?.elegiveis,sensitivity:row?.sensibilidade};
    });
  }
  function summaryCsv(summaries){
    const rows=[['Origem','Classe','Início','Fim','Semanas válidas','Semanas sem ranking','Posição',
      'Código','Aparições','Score médio','Melhor posição','Primeira aparição','Última aparição','Último score','Corte na última aparição']];
    for(const [group,s] of Object.entries(summaries))s.rows.forEach((r,i)=>rows.push([
      simulationKind,group,s.first,s.last,s.total,s.gaps,i+1,r.ticker,r.aparicoes,
      r.score_medio.toFixed(1).replace('.',','),r.melhor_posicao,r.primeira_aparicao,r.ultima_aparicao,
      r.ultima_nota.toFixed(1).replace('.',','),r.ultimo_corte.toFixed(1).replace('.',',')]));
    return rows;
  }
  function seriesCsv(observations,type,ticker){
    const fmt=n=>n==null?'':n.toFixed(1).replace('.',',');
    return [['Origem','Classe','Código','Semana','Situação','Posição','Score','Corte','Diferença (pontos)',
      'Com DY','Demais filtros','Elegíveis','Posições com verificações adicionais'],
      ...observations.map(p=>[simulationKind,type==='fii'?'fiis':'acoes',ticker,p.date,
        p.cutoff==null?'Sem ranking':p.rank?'Top 20':'Fora do Top 20',p.rank??'',fmt(p.value),fmt(p.cutoff),
        fmt(p.margin),p.dy,p.pisos,p.eligible,p.sensitivity])];
  }
  function scoreCutoff(snap,type){
    const rows=rowList(snap,type);
    if(rows.length!==20)return null;
    const scores=rows.map(rowScore);
    // Earlier exports sometimes list the selection in a non-score order.
    return scores.every((value,i)=>value!==null&&(!i||value<=scores[i-1]))?scores[19]:null;
  }
  function points(snapshots,type,ticker,metric){
    const key=keys[type]?.[metric], symbol=normalize(ticker), group=type==='fii'?'fiis':'acoes';
    const previous=new Map();
    if(metric==='score')for(const {snap} of snapshots){
      const movement=snap?.movimentacao_ranking;
      const before=movement?.[group]?.[symbol]?.anterior;
      if(movement?.data_anterior&&before)previous.set(movement.data_anterior,before);
    }
    return snapshots.map(({date,snap})=>{
      const row=findRecord(snap,type,ticker);
      if(metric!=='score')return {date,value:number(row?.[key])};
      const movement=snap?.movimentacao_ranking?.[group]?.[symbol];
      const reported=movement?.atual||previous.get(date);
      const ranking=rowList(snap,type);
      const cutoff=scoreCutoff(snap,type);
      const beforeRank=/^Rank #\d+$/i.test(movement?.anterior?.status||'');
      const afterRank=/^Rank #\d+$/i.test(movement?.atual?.status||'');
      const value=rowScore(row)??number(reported?.score);
      return {date,value,cutoff,rank:row&&cutoff!==null?ranking.indexOf(row)+1:null,
        status:reported?.status??null,
        change:movement?.anterior?.status&&movement?.atual?.status&&beforeRank!==afterRank?(afterRank?'Entrou no Top 20':'Saiu do Top 20'):null,
        margin:value!==null&&cutoff!==null?value-cutoff:null};
    });
  }
  function tickValues(low,high){
    const span=high-low||Math.max(Math.abs(low)*.08,.0001);
    const rough=span/3, scale=10**Math.floor(Math.log10(rough));
    const step=([1,2,2.5,5,10].find(n=>n*scale>=rough)||10)*scale;
    let start=Math.floor(low/step+1e-9), end=Math.ceil(high/step-1e-9);
    if(start===end){start--;end++;}
    return Array.from({length:end-start+1},(_,i)=>Number(((start+i)*step).toPrecision(12)));
  }
  function latestRecord(snapshots,type,ticker){
    for(let i=snapshots.length-1;i>=0;i--){
      const {date,snap}=snapshots[i];
      const row=findRecord(snap,type,ticker);
      if(row) return {date,row};
    }
    return null;
  }
  function setup(state, options={}){
    const doc=options.document||document;
    const nf=new Intl.NumberFormat('pt-BR',{maximumFractionDigits:2});
    const brl=new Intl.NumberFormat('pt-BR',{style:'currency',currency:'BRL'});
    const pct=new Intl.NumberFormat('pt-BR',{style:'percent',maximumFractionDigits:2,minimumFractionDigits:2});
    const dateFmt=new Intl.DateTimeFormat('pt-BR',{timeZone:'UTC'});
    const fdate=d=>dateFmt.format(new Date(d+'T12:00:00Z'));
    const queryCache=new Map();
    const el=(tag,cls,caption)=>{const n=doc.createElement(tag);if(cls)n.className=cls;if(caption!=null)n.textContent=caption;return n;};
    const dialog=el('dialog','asset-detail-dialog');
    dialog.setAttribute('aria-labelledby','asset-detail-title');
    const close=el('button','asset-detail-close','Fechar ×');close.type='button';
    const panel=el('div','asset-detail-content');
    dialog.append(close,panel);
    doc.body.append(dialog);
    const preview=el('div','asset-series-preview');preview.hidden=true;preview.setAttribute('aria-hidden','true');doc.body.append(preview);
    let opening=0, hoverToken=0, hoverTimer, hoverTarget, trigger;
    const fetcher=options.fetch||root.fetch.bind(root);
    function keyName(type,metric){
      if(metric==='multiple')return type==='fii'?'P/VP':'P/VPA';
      if(metric==='extra')return type==='fii'?'Liquidez diária':'ROA';
      return labels[metric];
    }
    const format=(value,type,metric)=>metric==='price'||(metric==='extra'&&type==='fii')?brl.format(value):metric==='dy'||(metric==='extra'&&type==='acao')?pct.format(value):nf.format(value);
    function dates(count){
      const end=state.selectedDate||state.data?.data;
      return [...new Set([...(state.allDates||[]),end])].filter(d=>/^\d{4}-\d{2}-\d{2}$/.test(d||'')&&(!end||d<=end)).sort().slice(-count);
    }
    function cloneMinimum(payload){return {acoes:payload.acoes||[],fiis:payload.fiis||[],movimentacao_ranking:payload.movimentacao_ranking};}
    function snapshot(date){
      if(state.snapshotCache?.[date])return Promise.resolve(cloneMinimum(state.snapshotCache[date]));
      if(date===state.data?.data)return Promise.resolve(cloneMinimum(state.data));
      if(!queryCache.has(date))queryCache.set(date,fetcher('data/'+date+'.json').then(r=>{
        if(!r.ok)throw Error('HTTP '+r.status);
        return r.json();
      }).then(cloneMinimum).catch(()=>{queryCache.delete(date);return null;}));
      return queryCache.get(date);
    }
    async function series(count){
      const requested=dates(count), out=[];
      for(let i=0;i<requested.length;i+=4){
        const group=requested.slice(i,i+4);
        out.push(...await Promise.all(group.map(async date=>({date,snap:await snapshot(date)}))));
      }
      return out;
    }
    const svg=(tag,attrs)=>{const n=doc.createElementNS('http://www.w3.org/2000/svg',tag);for(const [k,v] of Object.entries(attrs))n.setAttribute(k,String(v));return n;};
    function chart(container,observations,type,metric,mini=false,trial=false){
      container.replaceChildren();
      const valid=observations.filter(p=>p.value!==null);
      const hasCut=metric==='score'&&observations.some(p=>p.cutoff!==null);
      const title=trial?'Score e corte simulados':keyName(type,metric);
      container.append(el(mini?'strong':'h4','asset-chart-title',title));
      if(!valid.length&&!hasCut){container.append(el('p','asset-history-note',trial?'Sem ranking válido neste período.':'Sem observações desse indicador nas capturas consultadas.'));return;}
      const values=valid.map(p=>p.value).concat(hasCut?observations.map(p=>p.cutoff).filter(v=>v!==null):[]);
      const ticks=tickValues(Math.min(...values),Math.max(...values));
      const low=ticks[0],high=ticks.at(-1);
      const unit=metric==='score'?'Score (pontos)':metric==='price'?'Preço (R$)':metric==='dy'?'Dividend yield (%)':
        metric==='multiple'?title+' (×)':title+(type==='fii'?' (R$)':' (%)');
      const percent=metric==='dy'||(metric==='extra'&&type==='acao');
      const cash=metric==='price'||(metric==='extra'&&type==='fii');
      const tickFmt=new Intl.NumberFormat('pt-BR',{maximumFractionDigits:cash?4:5,notation:metric==='extra'&&type==='fii'?'compact':'standard'});
      const narrow=!mini&&root.innerWidth<=540;
      const w=mini?300:narrow?334:590,h=mini?147:237;
      const left=mini?58:narrow?(metric==='score'?38:69):83,right=mini?23:narrow?31:40,top=mini?23:28,bottom=mini?103:174;
      const graph=svg('svg',{viewBox:'0 0 '+w+' '+h,role:'img','aria-label':title+' em '+valid.length+(trial?' aparições no Top 20':' capturas')});
      function label(x,y,value,anchor='start',cls='asset-axis-tick'){
        const n=svg('text',{x,y,'text-anchor':anchor,class:cls});n.textContent=value;graph.append(n);
      }
      label(left,mini?13:15,unit,'start','asset-axis-title');
      const first=Date.parse(observations[0].date),last=Date.parse(observations.at(-1).date);
      const px=date=>last===first?w/2:left+(Date.parse(date)-first)*(w-left-right)/(last-first);
      const py=value=>bottom-(value-low)*(bottom-top)/(high-low);
      for(const v of ticks){
        const y=py(v);graph.append(svg('line',{x1:left,x2:w-right,y1:y,y2:y,class:'asset-axis-grid'}));
        label(left-(mini?5:9),y+(mini?4:5),tickFmt.format(percent?v*100:v),'end');
      }
      graph.append(svg('path',{d:'M'+left+' '+top+' V'+bottom+' H'+(w-right),class:'asset-axis-rule',fill:'none'}));
      const maxLabels=mini?2:3, used=[];
      for(const p of [observations[0],observations.at(-1),...(maxLabels>2?[observations[Math.floor((observations.length-1)/2)]]:[])]){
        const x=px(p.date);if(used.some(other=>Math.abs(other-x)<(mini?52:88)))continue;
        used.push(x);
        graph.append(svg('line',{x1:x,x2:x,y1:bottom,y2:bottom+(mini?4:6),class:'asset-axis-rule'}));
        label(x,bottom+(mini?17:25),p.date.slice(8,10)+'/'+p.date.slice(5,7)+(observations[0].date.slice(0,4)!==observations.at(-1).date.slice(0,4)?'/'+p.date.slice(2,4):''),'middle');
      }
      label((left+w-right)/2,h-(mini?4:6),trial?'Semana simulada':'Data da captura','middle','asset-axis-title');
      function line(field,cls){
        let d='',move=true;
        for(const p of observations){
          if(p[field]==null){move=true;continue;}
          d+=(move?'M':'L')+px(p.date).toFixed(2)+' '+py(p[field]).toFixed(2)+' ';move=false;
        }
        graph.append(svg('path',{d,fill:'none',class:cls,'stroke-linejoin':'round'}));
      }
      if(hasCut){
        line('cutoff','asset-cut-line');
        for(const p of observations)if(p.cutoff!==null)graph.append(svg('circle',{cx:px(p.date),cy:py(p.cutoff),r:trial&&observations.length>80?1:mini?1.8:2.5,class:'asset-cut-dot'}));
      }
      line('value','asset-main-line');
      for(const p of valid){
        const marker=svg('circle',{cx:px(p.date),cy:py(p.value),r:p.change?5:trial&&observations.length>80?2:mini?2.1:3,class:p.change?'asset-transition-dot':'asset-main-dot'});
        const hint=svg('title',{});hint.textContent=fdate(p.date)+' · '+format(p.value,type,metric)+(p.change?' · '+p.change:'');
        marker.append(hint);graph.append(marker);
      }
      container.append(graph);
      if(metric==='score'){
        const legend=el('p','asset-chart-key');
        legend.append(el('span','asset-key-main','Score do ativo'));
        if(hasCut)legend.append(el('span','asset-key-cut','Corte do Top 20'));
        if(valid.some(p=>p.change))legend.append(el('span','asset-key-change','Entrada ou saída'));
        container.append(legend);
      }
      function describe(p){
        if(trial&&p.cutoff===null)return 'Semana sem ranking válido';
        const val=p.value===null?(trial?'Fora do Top 20 · Sem nota individual':'Sem valor publicado'):format(p.value,type,metric);
        if(metric!=='score')return val;
        const status=p.change||(p.rank?'Posição #'+p.rank:p.status);
        const margin=p.margin==null?'':p.margin===0?' · No corte':(' · '+(p.margin>0?'+':'−')+nf.format(Math.abs(p.margin))+' pts vs. corte');
        const coverage=trial?' · DY disponível para '+p.dy+' de '+p.pisos+' que passaram nos demais filtros · '+p.eligible+' elegíveis'+
          (p.sensitivity<20?' · Com verificações adicionais, '+p.sensitivity+' de 20 posições':''):'';
        return val+(p.cutoff==null?' · Corte não disponível':' · Corte '+nf.format(p.cutoff)+margin)+(status?' · '+status:'')+coverage;
      }
      const cursor=svg('line',{y1:top,y2:bottom,class:'asset-chart-cursor'});
      if(!mini)graph.append(cursor);
      // Label the observations directly on the SVG, independently of the axes.
      const valueLabels=svg('g',{class:'asset-value-labels','aria-hidden':'true'});
      graph.append(valueLabels);
      const oneDecimal={minimumFractionDigits:1,maximumFractionDigits:1};
      const labelFormat=new Intl.NumberFormat('pt-BR',{
        ...oneDecimal,
        ...(percent?{style:'percent'}:{}),
        ...(cash&&type==='fii'&&metric==='extra'?{notation:'compact'}:{})
      });
      const limit=narrow?4:9;
      const marked=mini?valid.slice(-1):valid.length<=limit+1?valid:
        valid.filter((_,i)=>i===valid.length-1||i%Math.ceil(valid.length/limit)===0);
      const occupied=[], font=mini?11:14;
      function addValueLabel(p,field='value',active=false,target=valueLabels,boxes=occupied){
        if(p?.[field]==null)return;
        const x=px(p.date),y=py(p[field]),caption=labelFormat.format(p[field]);
        const width=caption.length*font*.625+5, half=width/2;
        const clampX=v=>Math.min(w-right+12-half,Math.max(left+half-3,v));
        const offsets=[-16,18,-35,36,-55,56,-75,76,-95,96];
        const options=offsets.flatMap(dy=>[0,-24,24,-49,49,-73,73].map(dx=>{
          const tx=clampX(x+dx),ty=y+dy;
          return {tx,ty,left:tx-half,right:tx+half,top:ty-font*.59,bottom:ty+font*.59};
        })).filter(b=>b.top>=top-9&&b.bottom<=bottom+7);
        const overlap=(a,b)=>Math.max(0,Math.min(a.right,b.right)-Math.max(a.left,b.left)+3)*
          Math.max(0,Math.min(a.bottom,b.bottom)-Math.max(a.top,b.top)+2);
        const box=options.find(b=>!boxes.some(a=>overlap(a,b)))||
          options.sort((a,b)=>boxes.reduce((d,c)=>d+overlap(a,c)-overlap(b,c),0))[0];
        if(!box)return;
        boxes.push(box);
        const style=field==='cutoff'?' asset-value-cut':'';
        if(Math.abs(box.tx-x)>8||Math.abs(box.ty-y)>22){
          target.append(svg('line',{x1:x,y1:y,x2:box.tx,y2:box.ty,class:'asset-value-leader'+style}));
        }
        const labelNode=svg('text',{x:box.tx,y:box.ty,'text-anchor':'middle','dominant-baseline':'central',
          class:'asset-value-label'+style+(active?' is-active':'')});
        labelNode.textContent=caption;target.append(labelNode);
      }
      for(const p of marked)addValueLabel(p);
      const activeLabels=svg('g',{class:'asset-active-labels','aria-hidden':'true'});
      graph.append(activeLabels);
      if(mini&&hasCut)addValueLabel(observations.findLast(p=>p.cutoff!=null),'cutoff',true);
      const shown=trial?observations:observations.filter(p=>p.value!==null||p.cutoff!=null);
      if(mini){
        const p=shown.at(-1);container.append(el('p','asset-history-note',fdate(p.date)+' · '+describe(p)));return;
      }
      const panel=el('div','asset-chart-readout');
      const picker=el('select','asset-chart-date');
      const pickerLabel=el('label','asset-chart-date-label','Data: ');pickerLabel.append(picker);
      const readout=el('output','asset-chart-reading');readout.setAttribute('aria-live','off');
      shown.forEach(p=>{const option=el('option','',fdate(p.date));option.value=p.date;picker.append(option);});
      let activeDate;
      function show(p){
        if(activeDate===p.date)return;
        activeDate=p.date;
        picker.value=p.date;
        activeLabels.replaceChildren();
        const boxes=occupied.slice();
        if(!marked.includes(p))addValueLabel(p,'value',true,activeLabels,boxes);
        if(hasCut)addValueLabel(p,'cutoff',true,activeLabels,boxes);
        readout.textContent=describe(p);
        cursor.setAttribute('x1',String(px(p.date)));cursor.setAttribute('x2',String(px(p.date)));
      }
      function selectPoint(e){
        const rect=graph.getBoundingClientRect();
        if(!rect.width)return;
        const at=(e.clientX-rect.left)*w/rect.width;
        show(shown.reduce((best,p)=>Math.abs(px(p.date)-at)<Math.abs(px(best.date)-at)?p:best,shown[0]));
      }
      graph.addEventListener('pointermove',e=>{if(e.pointerType!=='touch')selectPoint(e);});
      graph.addEventListener('click',selectPoint);
      picker.addEventListener('change',()=>{const p=shown.find(p=>p.date===picker.value);if(p)show(p);});
      panel.append(pickerLabel,readout);container.append(panel);show(trial&&valid.length?valid.at(-1):shown.at(-1));
      if(metric==='score')container.append(el('p','asset-history-note',trial?
        'O corte é a nota do 20º colocado da classe. O gráfico abre na última aparição do ativo no período. As lacunas preservam semanas sem nota individual.':
        'O corte é a nota da 20ª posição de ações ou FIIs. Só aparece quando a edição publicou 20 ativos ordenados por score. Empates podem ter posições diferentes.'));
      const table=el('details','asset-chart-data');table.append(el('summary','','Ver valores por data'));
      const list=el('dl','asset-history-values');
      shown.slice().reverse().forEach(p=>list.append(el('dt','',fdate(p.date)),el('dd','',describe(p))));
      table.append(list);container.append(table);
    }
    const percentKeys=new Set(['dividend yield','dy (12m) acumulado','roa','rpl','roe','margem líquida']);
    function fieldValue(key,v){
      if(typeof v==='number'){
        if(percentKeys.has(key.toLowerCase()))return pct.format(v);
        if(/preço atual|^preço$|liquidez diária|patrimônio líquido|market cap/.test(key.toLowerCase()))return brl.format(v);
        return nf.format(v);
      }
      if(typeof v==='object')return Object.entries(v).map(([k,x])=>k+': '+String(x)).join(' · ');
      return String(v);
    }
    function facts(container,found,type,ticker,source,latest){
      container.replaceChildren();
      const row=found?.row||{};
      const rawName=(type==='fii'?row.NOME||row.Nome||row['NOME DO FUNDO']||row['RAZÃO SOCIAL']:row.Empresa)||source?.dataset.assetName;
      const name=rawName&&normalize(rawName)!==normalize(ticker)?rawName:null;
      const sector=row.SETOR||row.Setor||row.setor||row['Setor Econômico']||row.SEGMENTO;
      if(name)container.append(el('p','asset-detail-name',name));
      else container.append(el('p','asset-history-note','Nome completo não informado pela fonte.'));
      container.append(el('p','asset-detail-meta',(sector?'Setor: '+sector:'Setor não informado pela fonte')+(found?' · Dados de '+fdate(found.date)+(found.date===latest?'':' (última captura em que aparece)'):'')));
      if(source?.dataset.tooltip){
        const context=el('details','asset-detail-context');context.append(el('summary','','Contexto do ativo nesta aba'),el('p','',source.dataset.tooltip));container.append(context);
      }
      if(!found){container.append(el('p','asset-history-note','Os indicadores deste ativo não aparecem nas seleções consultadas.'));return;}
      const fields=el('dl','asset-detail-facts');
      for(const [key,value] of Object.entries(row)){
        if(['Ação','FUNDOS','Empresa','NOME','Nome','SETOR','Setor','setor'].includes(key)||value===null||value===undefined||value==='')continue;
        fields.append(el('div','asset-detail-field'));
        fields.lastChild.append(el('dt','',key.toLowerCase()==='score'?labels.score:key),el('dd','',fieldValue(key,value)));
      }
      container.append(fields);
    }
    function clearPreview(){
      clearTimeout(hoverTimer);hoverTarget=null;++hoverToken;preview.hidden=true;
    }
    function entry(node){const src=node.closest('[data-asset-ticker]');return src&&{src,ticker:src.dataset.assetTicker,type:src.dataset.assetType};}
    function position(anchor){
      const b=anchor.getBoundingClientRect(), max=Math.max(10,root.innerWidth-preview.offsetWidth-10);
      preview.style.left=Math.max(10,Math.min(b.left,max))+'px';
      preview.style.top=(b.bottom+preview.offsetHeight+15<root.innerHeight?b.bottom+8:Math.max(8,b.top-preview.offsetHeight-8))+'px';
    }
    function tip(anchor){
      const info=entry(anchor);
      if(!info||!keys[info.type]||!keys[info.type][anchor.dataset.assetMetric]||dialog.open)return;
      clearPreview();hoverTarget=anchor;
      const token=hoverToken,m=anchor.dataset.assetMetric;
      hoverTimer=setTimeout(async()=>{
        preview.replaceChildren(el('strong','','Carregando '+keyName(info.type,m)+'…'));preview.hidden=false;position(anchor);
        const rows=await series(8);
        if(token!==hoverToken||!anchor.isConnected||dialog.open)return;
        chart(preview,points(rows,info.type,info.ticker,m),info.type,m,true);position(anchor);
      },180);
    }
    function open(info,metric,opener){
      const {type,ticker,src}=info;
      if(!keys[type]||!ticker||ticker==='-')return;
      clearPreview();trigger=opener;const token=++opening;
      const title=el('h3','asset-detail-heading',ticker);title.id='asset-detail-title';
      const tagline=el('p','asset-detail-kicker',type==='fii'?'Fundo imobiliário':'Ação brasileira');
      const description=el('div','asset-detail-description');
      const tabs=el('div','asset-detail-tabs');
      const plot=el('div','asset-detail-chart');plot.setAttribute('aria-live','polite');
      const more=el('button','asset-detail-more','Carregar todo o histórico');more.type='button';
      const message=el('p','asset-history-note','Histórico das capturas do Radar, não de todos os pregões. Lacunas indicam que o dado não foi publicado naquela captura.');
      const fullCount=dates(Infinity).length;
      const available=state.data,latest=state.selectedDate||available?.data;
      let selected=keys[type][metric]?metric:'price', rows=[], loadedCount=0, loading=true;
      function draw(){
        for(const button of tabs.children)button.setAttribute('aria-pressed',String(button.dataset.assetSeries===selected));
        if(loading)plot.replaceChildren(el('p','asset-history-note','Carregando histórico…'));
        else chart(plot,points(rows,type,ticker,selected),type,selected);
      }
      for(const m of Object.keys(keys[type])){
        const btn=el('button','asset-detail-tab',keyName(type,m));btn.type='button';btn.dataset.assetSeries=m;
        btn.addEventListener('click',()=>{selected=m;draw();});tabs.append(btn);
      }
      async function load(count){
        loading=true;more.disabled=true;draw();
        rows=await series(count);
        if(token!==opening||!dialog.open)return;
        loadedCount=count;loading=false;
        facts(description,latestRecord(rows,type,ticker),type,ticker,src,latest);draw();
        more.hidden=loadedCount>=fullCount;more.disabled=false;
        message.textContent='Coletas do Radar · '+rows.filter(r=>r.snap).length+' de '+rows.length+' capturas carregadas'+
          (rows.length?' · '+fdate(rows[0].date)+' a '+fdate(rows.at(-1).date):'')+
          '. Lacunas indicam ausência de dados nesta série.'+(rows.some(r=>!r.snap)?' Algumas capturas não puderam ser carregadas.':'');
      }
      const origins=el('div','asset-origins');
      origins.setAttribute('role','group');origins.setAttribute('aria-label','Origem do histórico individual');
      const observedButton=el('button','asset-detail-tab','Coletas do Radar');
      const trialButton=el('button','asset-detail-tab','Simulação retrospectiva');
      observedButton.type=trialButton.type='button';
      observedButton.dataset.assetOrigin='coletas';trialButton.dataset.assetOrigin='simulacao';
      origins.append(observedButton,trialButton);
      const observed=el('div','asset-observed'), trial=el('div','asset-trial');
      observed.append(description,tabs,plot,message,more);
      panel.replaceChildren(tagline,title,origins,observed,trial);
      more.hidden=fullCount<=12;more.addEventListener('click',()=>load(fullCount));
      let observedStarted=false, trialReady=false, pending=false;
      function drawSimulation(payload){
        const group=type==='fii'?'fiis':'acoes';
        const weeks=simulationWindow(payload,group,latest);
        const stats=simulationSummary(weeks), history=simulationPoints(weeks,ticker);
        const rec=stats.rows.find(r=>r.ticker===normalize(ticker));
        trial.replaceChildren(el('p','asset-detail-meta','Top 20 simulado com dados revistos de B3, CVM, G20 Dados e avisos de proventos.'));
        if(!stats.total){
          trial.append(el('p','asset-history-note','Sem semanas válidas até a data selecionada.'));return;
        }
        trial.append(el('p','asset-history-note',fdate(stats.first)+' a '+fdate(stats.last)+' · '+stats.total+' semanas válidas'+
          (stats.gaps?' · '+stats.gaps+' sem ranking':'')+' · '+stats.sensitive+' com menos de 20 posições nas verificações adicionais.'));
        if(!rec){
          trial.append(el('p','asset-history-note','Este código não aparece no Top 20 simulado da classe. A série não informa seu score fora do ranking.'));return;
        }
        const fields=el('dl','asset-detail-facts');
        for(const [label,value] of [['Aparições',rec.aparicoes+' de '+stats.total],['Score médio',nf.format(rec.score_medio)],
          ['Melhor posição','#'+rec.melhor_posicao],['Última aparição',fdate(rec.ultima_aparicao)]]){
          const field=el('div','asset-detail-field');field.append(el('dt','',label),el('dd','',value));fields.append(field);
        }
        const controls=el('div','asset-detail-tabs');
        controls.setAttribute('role','group');controls.setAttribute('aria-label','Período da simulação');
        const chartBox=el('div','asset-detail-chart');
        let displayed;
        function renderWindow(n){
          displayed=history.slice(-n);
          for(const b of controls.children)b.setAttribute('aria-pressed',String(Number(b.dataset.weeks)===n));
          chart(chartBox,displayed,type,'score',false,true);
        }
        for(const [n,label] of [[history.length,'Todo o período'],[52,'52 semanas'],[13,'13 semanas']]){
          if(n!==history.length&&n>history.length||n===history.length&&controls.children.length)continue;
          const b=el('button','asset-detail-tab',label);b.type='button';b.dataset.weeks=String(n);
          b.addEventListener('click',()=>renderWindow(n));controls.append(b);
        }
        trial.append(fields,controls,chartBox);
        renderWindow(history.length);
        trial.append(el('p','asset-history-note','A média considera apenas as aparições no período completo. A simulação agrupa pelo código negociado e não inclui preços ou indicadores individuais.'));
        const link=el('a','asset-trial-link','Ver o Top 20 na última aparição');
        link.href='historico-recalculado.html?serie=simulacao&classe='+group+'&data='+rec.ultima_aparicao;
        trial.append(link);
        if(options.downloadCsv){
          const save=el('button','asset-detail-more','Baixar CSV do gráfico');save.type='button';
          save.addEventListener('click',()=>options.downloadCsv('Simulação semanal '+ticker,seriesCsv(displayed,type,ticker)));
          trial.append(save);
        }
      }
      async function chooseOrigin(simulated){
        observed.hidden=simulated;trial.hidden=!simulated;
        observedButton.setAttribute('aria-pressed',String(!simulated));
        trialButton.setAttribute('aria-pressed',String(simulated));
        if(!simulated){
          if(!observedStarted){
            observedStarted=true;
            facts(description,latestRecord([{date:latest,snap:available}],type,ticker),type,ticker,src,latest);
            load(Math.min(fullCount,12));
          }
          return;
        }
        if(trialReady||pending)return;
        pending=true;
        trial.replaceChildren(el('p','asset-history-note','Carregando simulação…'));
        try{
          const payload=await loadSimulation(options.fetch||root.fetch);
          if(token!==opening||!dialog.open)return;
          drawSimulation(payload);trialReady=true;
        }catch{
          if(token!==opening||!dialog.open)return;
          const retry=el('button','asset-detail-more','Tentar novamente');retry.type='button';
          retry.addEventListener('click',()=>chooseOrigin(true));
          trial.replaceChildren(el('p','asset-history-note','Não foi possível carregar a simulação.'),retry);
        }finally{pending=false;}
      }
      observedButton.addEventListener('click',()=>chooseOrigin(false));
      trialButton.addEventListener('click',()=>chooseOrigin(true));
      if(!dialog.open)dialog.showModal();
      dialog.scrollTop=0;close.focus();chooseOrigin(src?.dataset.assetOrigin==='simulacao');
    }
    close.addEventListener('click',()=>dialog.close());
    dialog.addEventListener('click',event=>{if(event.target===dialog&&event.offsetX!==undefined){
      const r=dialog.getBoundingClientRect();
      if(event.clientX<r.left||event.clientX>r.right||event.clientY<r.top||event.clientY>r.bottom)dialog.close();
    }});
    dialog.addEventListener('close',()=>{++opening;if(trigger?.isConnected)(trigger.matches('button')?trigger:trigger.querySelector('button')||trigger).focus();});
    doc.addEventListener('click',event=>{
      const target=event.target.closest('[data-asset-open],[data-asset-metric],[data-asset-card]');
      if(!target||dialog.open)return;
      const info=entry(target);if(info)open(info,target.dataset.assetMetric,target);
    });
    doc.addEventListener('pointerover',event=>{
      const b=event.target.closest('[data-asset-metric]');
      if(b&&event.pointerType==='mouse'&&!b.contains(event.relatedTarget))tip(b);
    });
    doc.addEventListener('pointerout',event=>{if(hoverTarget&&hoverTarget.contains(event.target)&&!hoverTarget.contains(event.relatedTarget))clearPreview();});
    doc.addEventListener('focusin',event=>{const b=event.target.closest('[data-asset-metric]');if(b)tip(b);});
    doc.addEventListener('focusout',event=>{if(hoverTarget?.contains(event.target))clearPreview();});
    root.addEventListener('scroll',clearPreview,true);root.addEventListener('resize',clearPreview);
    return {dialog,open};
  }
  const api={findRecord,latestRecord,points,scoreCutoff,tickValues,setup,
    loadSimulation,simulationWindow,simulationSummary,simulationPoints,summaryCsv,seriesCsv};
  if(typeof module!=='undefined'&&module.exports)module.exports=api;
  else root.PsycheAssetDetails=api;
})(typeof window!=='undefined'?window:globalThis);
