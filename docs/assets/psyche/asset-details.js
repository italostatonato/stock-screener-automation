/* Fichas de ações e FIIs. As séries usam somente os snapshots publicados. */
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
  const number = x => typeof x==='number'&&Number.isFinite(x)?x:null;
  function points(snapshots,type,ticker,metric){
    const key=keys[type]?.[metric];
    return snapshots.map(({date,snap})=>{
      const row=findRecord(snap,type,ticker);
      return {date,value:number(row?.[key] ?? (metric==='score'?row?.Score:null))};
    });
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
    function cloneMinimum(payload){return {acoes:payload.acoes||[],fiis:payload.fiis||[]};}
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
    function chart(container,observations,type,metric,mini=false){
      container.replaceChildren();
      const valid=observations.filter(p=>p.value!==null);
      if(!valid.length){container.append(el('p','asset-history-note','Sem observações desse indicador nos snapshots consultados.'));return;}
      const values=valid.map(p=>p.value), low=Math.min(...values), high=Math.max(...values);
      const title=keyName(type,metric);
      if(title)container.append(el(mini?'strong':'h4','asset-chart-title',title));
      const w=mini?260:670,h=mini?64:166,pad=mini?9:15;
      const graph=svg('svg',{viewBox:'0 0 '+w+' '+h,role:'img','aria-label':title+' em '+valid.length+' capturas'});
      const first=Date.parse(observations[0].date), last=Date.parse(observations.at(-1).date);
      const xy=(p)=>[last===first?w/2:pad+(Date.parse(p.date)-first)*(w-2*pad)/(last-first),
        high===low?h/2:h-pad-(p.value-low)*(h-2*pad)/(high-low)];
      let path='',move=true;
      for(const p of observations){
        if(p.value===null){move=true;continue;}
        const [x,y]=xy(p);path+=(move?'M':'L')+x.toFixed(2)+' '+y.toFixed(2)+' ';move=false;
      }
      graph.append(svg('path',{d:path,fill:'none',stroke:'currentColor','stroke-width':2,'stroke-linejoin':'round'}));
      for(const p of valid){
        const [x,y]=xy(p),marker=svg('circle',{cx:x,cy:y,r:mini?2:3,fill:'currentColor'});
        const hint=svg('title',{});hint.textContent=fdate(p.date)+' · '+format(p.value,type,metric);marker.append(hint);graph.append(marker);
      }
      container.append(graph);
      const legend=valid.length===1 ? 'Uma observação · '+fdate(valid[0].date)+' · '+format(valid[0].value,type,metric)
        : fdate(valid[0].date)+' a '+fdate(valid.at(-1).date)+' · '+valid.length+' capturas · último '+format(valid.at(-1).value,type,metric);
      container.append(el('p','asset-history-note',legend));
      if(!mini){
        const table=el('details','asset-chart-data');table.append(el('summary','','Ver valores por data'));
        const list=el('dl','asset-history-values');
        valid.slice().reverse().forEach(p=>list.append(el('dt','',fdate(p.date)),el('dd','',format(p.value,type,metric))));
        table.append(list);container.append(table);
      }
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
      const message=el('p','asset-history-note','Histórico das capturas do Radar, não de todos os pregões. Lacunas indicam ausência do dado ou do ativo na seleção publicada.');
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
        message.textContent='Histórico das capturas do Radar, não de todos os pregões. Lacunas indicam ausência do dado ou do ativo na seleção publicada.'+(rows.some(r=>!r.snap)?' Algumas capturas não puderam ser carregadas.':'');
      }
      facts(description,latestRecord([{date:latest,snap:available}],type,ticker),type,ticker,src,latest);
      panel.replaceChildren(tagline,title,description,tabs,plot,message,more);
      more.hidden=fullCount<=12;more.addEventListener('click',()=>load(fullCount));
      if(!dialog.open)dialog.showModal();
      dialog.scrollTop=0;close.focus();load(Math.min(fullCount,12));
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
  const api={findRecord,latestRecord,points,setup};
  if(typeof module!=='undefined'&&module.exports)module.exports=api;
  else root.PsycheAssetDetails=api;
})(typeof window!=='undefined'?window:globalThis);
