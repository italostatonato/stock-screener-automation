/* Top 20. Contract: interval returns are fractions, presentation levels are
   percentage points. A view has at most one base. No DOM or Chart.js state. */
const RadarReturns = (() => {
  const method='Top 20';
  const components=['acoes_top20','fiis_top20','cdi','ivvb11'];
  const periods={'1M':1,'3M':3,'6M':6,'12M':12,'18M':18,'24M':24,ALL:0};
  const key=r=>r.start+'/'+r.end;
  const iso=d=>typeof d==='string' && /^\d{4}-\d\d-\d\d$/.test(d) &&
    Number.isFinite(Date.parse(d)) && new Date(d).toISOString().slice(0,10)===d;
  const valid=w=>w?.cobertura===20 && Number.isFinite(w.retorno) && w.retorno>=-1 &&
    (!w.falhas || (Array.isArray(w.falhas)&&!w.falhas.length));
  const error=message=>{throw new Error(message);};
  const pct=x=>x==null?null:100*(x-1);

  function intervals(source,kind,cutoff){
    if(!iso(cutoff)||!['acoes','fiis','misto','hibrida'].includes(kind)) error('Seleção inválida.');
    const classes=['acoes','fiis'].includes(kind)?[kind]:['acoes','fiis'];
    const books=classes.map(cls=>{
      if(!Array.isArray(source?.[cls])) error('Arquivo de retornos indisponível.');
      const entries=source[cls].filter(w=>{
        if(!iso(w?.fim)) error('Intervalo sem data de fim válida.');
        return w.fim<=cutoff;
      });
      const book=new Map();
      let prev='';
      for(const w of entries){
        if(!iso(w.inicio)||!iso(w.fim)||w.inicio>=w.fim||prev>w.inicio ||
          (w.sinal!=null && (!iso(w.sinal)||w.sinal>w.inicio))) error('Datas de retorno inconsistentes.');
        book.set(w.inicio+'/'+w.fim,w);
        prev=w.fim;
      }
      return {book,start:entries[0]?.inicio,end:entries.at(-1)?.fim};
    });
    if(books.some(b=>!b.book.size)) return [];
    const start=books.map(b=>b.start).sort().at(-1),end=books.map(b=>b.end).sort()[0];
    const result=[];
    const ids=new Set(books.flatMap(b=>[...b.book.keys()]));
    for(const id of [...ids].sort()){
      const [a,b]=id.split('/');
      if(a<start||b>end) continue;
      const pair=books.map(t=>t.book.get(id));
      const errors=pair.flatMap((w,i)=>valid(w)?[]:
        [classes[i]+' · '+(Array.isArray(w?.falhas)&&w.falhas.length?w.falhas.join(', '):
          w?'cobertura inválida':'intervalo ausente')]);
      const last=result.at(-1);
      if(last&&last.end<a) result.push({start:last.end,end:a,ok:false,errors:['intervalo ausente']});
      result.push({start:a,end:b,a:pair[classes.indexOf('acoes')]?.retorno,
        f:pair[classes.indexOf('fiis')]?.retorno,ok:!errors.length,errors});
    }
    return result;
  }

  function blocks(rows){
    const result=[];
    let block;
    for(const row of rows){
      if(!row.ok){block=null;continue;}
      if(!block||block.at(-1).end!==row.start){block=[];result.push(block);}
      block.push(row);
    }
    return result;
  }

  function indexMaps(indices,etf){
    const refs={};
    for(const [name,points] of Object.entries({...indices,IVVB11:etf})){
      const levels=new Map();
      if(Array.isArray(points)) for(const p of points){
        if(!iso(p?.data)) continue;
        const v=p.valor;
        // A conflicting duplicate is not a licence to choose the last print.
        levels.set(p.data,Number.isFinite(v)&&v>0&&(!levels.has(p.data)||levels.get(p.data)===v)?v:null);
      }
      refs[name]=new Map([...levels].filter(([,v])=>v!==null));
    }
    return refs;
  }

  function lastInWeek(dates){
    const weeks=new Map();
    for(const d of dates){
      const t=new Date(d);
      weeks.set(t.setUTCDate(t.getUTCDate()-(t.getUTCDay()+6)%7),d);
    }
    return [...weeks.values()];
  }

  // Compound within the week before applying the 50/50 weights. Hybrid
  // weights apply once to the initial capital, never to subsequent weeks.
  function accumulate(block,dates,kind,refs,weights,names){
    const start=dates[0],end=dates.at(-1);
    let cursor=block.findIndex(r=>r.start===start),a=1,f=1,mix=1;
    const points=dates.map(date=>{
      let ra=1,rf=1;
      while(cursor<block.length && block[cursor].end<=date){
        const row=block[cursor++];
        if(kind!=='fiis') ra*=1+row.a;
        if(kind!=='acoes') rf*=1+row.f;
      }
      a*=ra; f*=rf; mix*=(ra+rf)/2;
      const relative=name=>{
        const m=refs[name];
        return m?.has(start)&&m.has(date)?pct(m.get(date)/m.get(start)):null;
      };
      const c={acoes_top20:kind==='fiis'?null:pct(a),fiis_top20:kind==='acoes'?null:pct(f),
        cdi:relative('CDI'),ivvb11:relative('IVVB11'),contributions:{}};
      let value=kind==='misto'?pct(mix):c[kind+'_top20'];
      if(kind==='hibrida'){
        for(const k of components) c.contributions[k]=weights[k]===0?0:weights[k]*c[k];
        value=Object.values(c.contributions).reduce((x,y)=>x+y);
      }
      const comparisons=names.map(n=>n==='Top 20 Ações'?c.acoes_top20:n==='Top 20 FIIs'?c.fiis_top20:relative(n));
      if(!Number.isFinite(value)) error('Níveis inválidos.');
      return {date,base:start,values:[value,...comparisons],componentReturns:c};
    });
    return {start,end,points};
  }

  function calculate(rows,kind,refs,weights,names,weekly,missing=[]){
    const spans=[],hybrid=kind==='hibrida';
    if(hybrid && (!components.every(k=>Number.isFinite(weights?.[k])&&weights[k]>=0) ||
       Math.abs(components.reduce((t,k)=>t+weights[k],0)-1)>1e-8)) error('Confira os pesos da carteira.');
    for(const block of blocks(rows)){
      const dates=weekly([block[0].start,...block.map(r=>r.end)]);
      // Preserve the collected series' convention for a weekend opening.
      if(weekly===lastInWeek && !hybrid){
        const common=dates.findIndex(d=>['IBOV','IFIX','CDI'].every(n=>refs[n]?.has(d)));
        if(common>0&&common<dates.length-1) dates.splice(0,common);
      }
      let run=[];
      const close=()=>{
        if(run.length>=2) spans.push(accumulate(block,run,kind,refs,weights,names));
        run=[];
      };
      for(const date of dates){
        const absent=hybrid?['CDI','IVVB11'].filter(n=>weights[n.toLowerCase()]>0&&!refs[n]?.has(date)):[];
        if(absent.length){close();missing.push(date+' · '+absent.join(', '));}
        else run.push(date);
      }
      close();
    }
    return spans;
  }

  function minus(date,n){
    const d=new Date(date), day=d.getUTCDate();
    d.setUTCDate(1);d.setUTCMonth(d.getUTCMonth()-n);
    d.setUTCDate(Math.min(day,new Date(Date.UTC(d.getUTCFullYear(),d.getUTCMonth()+1,0)).getUTCDate()));
    return d.toISOString().slice(0,10);
  }

  function view({data,etf,cutoff,kind,title,period,origin,names,hidden=[],weights,segment}){
    const trial=origin==='simulacao',legacy=origin==='legado';
    const source=trial?data?.history:data?.observed;
    const result={method,origin:trial?'Simulação retrospectiva':legacy?'Carteiras legadas':'Coletas do Radar',
      period,title,spans:[],series:[],gaps:[],missing:[],cutoff,kind};
    try{
      if(!trial && !legacy && origin!=='coletas') error('Origem inválida.');
      if(!Object.hasOwn(periods,period)) error('Período inválido.');
      if(trial && (source?.versao!==1 || source.tipo!=='SIMULACAO_RETROSPECTIVA' ||
        source.metodo!=='984c9846af3da262b44ca2aea243e24f81818cc627343766db0b0fa759948042'))
        error('Arquivo de simulação do Top 20 ausente ou incompatível.');
      // Shared endpoint, different holdings. Never compound across the transition.
      const all=intervals(source,kind,cutoff).filter(r=>trial ||
        (legacy?r.end<='2026-08-31':r.start>='2026-08-31'));
      if(!all.length) error('Sem intervalos completos até esta coleta.');
      const end=all.at(-1).end;
      const start=periods[period]?minus(end,periods[period]):all[0].start;
      const rows=all.filter(r=>r.start>=start);
      result.window={start:rows[0]?.start||start,end};
      result.gaps=rows.filter(r=>!r.ok);
      const refs=indexMaps(data.indices?.versao===1?data.indices.series:{},trial?source.ivvb11:etf);
      const spans=calculate(rows,kind,refs,weights,names,trial?ds=>ds:lastInWeek,result.missing);
      result.spans=spans;
      if(!spans.length) error('Sem dois pontos consecutivos válidos neste período.');
      const longest=spans.reduce((a,b)=>a.points.length>b.points.length?a:b);
      const active=spans.find(s=>key(s)===segment)||longest;
      result.active=active;
      result.longest=key(longest);
      const points=active.points;
      result.options=names.map((label,i)=>{
        const values=points.map(p=>p.values[i+1]),absent=points.filter((p,j)=>values[j]===null).map(p=>p.date);
        const available=values.length-absent.length>=2;
        return {label,values,absent,available,on:available&&!hidden.includes(label)};
      });
      result.series=[{label:title,values:points.map(p=>p.values[0])},...result.options.filter(s=>s.on)];
      let peak=1,drawdown=0;
      for(const v of result.series[0].values){
        const level=1+v/100;
        peak=Math.max(peak,level);drawdown=Math.min(drawdown,pct(level/peak));
      }
      result.total=points.at(-1).values[0];
      result.drawdown=drawdown;
    }catch(e){result.error=e.message;result.active=null;result.series=[];}
    return result;
  }

  function basis(name){
    if(['IBOV','IFIX','IMOB'].includes(name)) return 'retorno total';
    if(name==='CDI') return 'taxa acumulada';
    return name.startsWith('Carteira Híbrida')?'retorno teórico':'retorno de preço';
  }

  function csv(v){
    if(!v.active||v.error) return [];
    return [['Data','Origem','Base do trecho','Fim do trecho','Método',...v.series.map(s=>s.label+' · '+basis(s.label)+' (%)'+(s.label==='CDI'?' · BCB SGS 12 / Psyche':''))],
      ...v.active.points.map((p,i)=>[p.date,v.origin,v.active.start,v.active.end,v.method,
        ...v.series.map(s=>s.values[i]==null?'':Number(s.values[i].toFixed(12)))])];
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
  return {load,intervals,blocks,indexMaps,calculate,periods,view,key,csv,basis};
})();
if(typeof module!=='undefined') module.exports=RadarReturns;
