'use strict';
// node --test tests/returns.test.cjs
const test = require('node:test');
const assert = require('node:assert/strict');
const engine = require('../docs/assets/psyche/retornos.js');
const history = require('../docs/data/historico/retornos.json');
const indices = require('../docs/data/historico/indices.json');
const snapshot = require('../docs/data/2026-12-28.json');
const observed = snapshot.carteira_vs.intervalos_observados;
const data = {history, indices, observed};
const names = ['IBOV', 'IFIX', 'CDI', 'IVVB11', 'IMOB', 'IPCA'];
const weights = {acoes_top20: .30, fiis_top20: .30, cdi: .20, ivvb11: .20};
const view = (changes = {}) => engine.view({
  title: 'Top 20', kind: 'misto', period: '3M', origin: 'simulacao',
  cutoff: snapshot.data, etf: snapshot.benchmarks.IVVB11, data, names, weights, ...changes
});
const near = (value, expected) => assert.ok(Number.isFinite(value) && Math.abs(value - expected) < 1e-8,
  `Esperado ${expected}, obtido ${value}`);
const row = (inicio, fim, retorno, cobertura = 20) => ({inicio, fim, retorno, cobertura});
const synthetic = (acoes, fiis = acoes, series = {}) =>
  ({history: {...history, acoes, fiis, ivvb11: []}, indices: {versao: 1, series}, observed: {acoes, fiis}});
const a = '2026-11-09', b = '2026-11-16', c = '2026-11-23', d = '2026-11-30', e = '2026-12-07';
const levels = (...dates) => dates.map((data, i) => ({data, valor: 100 + i}));

test('real • retornos percentuais, pior queda e séries de comparação na mesma base', () => {
  // Controles independentes a partir dos preços e das janelas do corte de 28/12.
  for (const [kind, total, drawdown, count] of [
    ['acoes', -4.3769686133, -24.8028704285, 14],
    ['fiis', -11.5857908338, -15.9116258924, 7],
    ['misto', -11.2505252732, -20.2722450148, 7],
    ['hibrida', -5.6940367364, -11.6145896695, 7]
  ]) {
    const v = view({kind});
    assert.equal(v.error, undefined);
    assert.equal(v.active.points.length, count);
    assert.equal(v.active.start, '2026-09-21');
    assert.equal(v.active.end, kind === 'acoes' ? '2026-12-21' : '2026-11-03');
    near(v.total, total);
    near(v.drawdown, drawdown);
    near(v.options.find(o => o.label === 'CDI').values.at(-1), kind === 'acoes' ? 3.1981320392 : 1.4833724761);
    for (const point of v.active.points) assert.equal(point.base, v.active.start);
  }
});

test('real • Tudo escolhe o maior trecho, permite trocar e não atravessa lacunas', () => {
  const all = view({period: 'ALL'});
  assert.deepEqual(all.spans.map(s => s.points.length), [198, 19, 54, 5]);
  assert.equal(all.longest, '2021-08-23/2025-06-02');
  assert.equal(all.gaps.length, 6);
  assert.deepEqual(all.gaps.map(g => g.errors[0].split(' · ')[1]),
    ['JBSS3', 'JBSS3', 'IRDM11', 'VCJR11', 'OUJP11', 'OUJP11']);
  near(all.total, -10.3870985586);
  assert.equal(view({kind: 'fiis', period: 'ALL'}).gaps.length, 5);
  const selected = view({period: 'ALL', segment: a + '/' + e});
  near(selected.total, -.8875705806);
  near(selected.drawdown, -4.9319027215);
  assert.equal(selected.active.points[0].values[0], 0);
  assert.equal(selected.longest, all.longest);
  assert.equal(engine.key(view({segment: all.longest}).active), '2026-09-21/2026-11-03');
});

test('real • FIIs em Tudo e 1M reproduzem os controles de cada trecho até 28/12', () => {
  const simulation = {kind:'fiis', period:'ALL'};
  const blocks = [
    ['2017-11-06/2018-07-16', -5.6538],
    ['2018-07-23/2025-10-20', -25.3751],
    ['2025-10-27/2026-11-03', -21.8777],
    ['2026-11-09/2026-12-07', -3.4574]
  ];
  const all = view(simulation);
  assert.deepEqual(all.spans.map(engine.key), blocks.map(([segment]) => segment));
  assert.equal(engine.key(all.active), blocks[1][0]);
  const check = (v, key, expected) => {
    assert.equal(engine.key(v.active), key);
    assert.equal(Number(v.total.toFixed(4)), expected);
  };
  for (const [segment, expected] of blocks) check(view({...simulation, segment}), segment, expected);
  check(view({...simulation, period:'1M'}), '2026-11-23/2026-12-07', 3.3247);
  const live = {...simulation, origin:'coletas'};
  const last = '2026-11-09/2026-12-28';
  assert.equal(engine.key(view(live).spans.at(-1)), last);
  check(view({...live, segment:last}), last, -4.7173);
  check(view({...live, period:'1M'}), '2026-11-30/2026-12-28', -3.2227);
});

test('real • origem legada e coletas não se misturam, inclusive no limite de 31/08', () => {
  const old = view({origin: 'legado', period: 'ALL'});
  const live = view({origin: 'coletas', period: 'ALL'});
  assert.equal(old.window.end, '2026-08-31');
  assert.equal(live.window.start, old.window.end);
  assert.notEqual(old.origin, live.origin);
  assert.ok(old.spans.every(s => s.end <= old.window.end));
  assert.ok(live.spans.every(s => s.start >= live.window.start));
  near(old.total, -4.3950263656);
  const recent = view({origin: 'coletas'});
  assert.equal(recent.active.end, '2026-12-28');
  assert.equal(recent.active.start, a);
  assert.match(recent.gaps[0].errors.join(' '), /RBRR11/);
  near(recent.total, -3.9239167591);
  near(recent.drawdown, -8.3807398894);
  assert.ok(view({origin: 'coletas', cutoff: '2026-08-31'}).error);
});

test('todas as janelas e classes respeitam o corte, sem alterar a carteira ao ocultar referências', () => {
  for (const origin of ['simulacao', 'coletas', 'legado']) {
    for (const kind of ['acoes', 'fiis', 'misto', 'hibrida']) {
      for (const period of ['1M', '3M', '6M', '12M', '18M', '24M', 'ALL']) {
        const options = {kind, origin, period};
        const full = view(options);
        const hidden = view({...options, hidden: names});
        assert.equal(full.error, undefined, JSON.stringify(options));
        assert.ok(full.active.end <= full.window.end && full.window.end <= full.cutoff);
        assert.ok(full.active.start >= full.window.start);
        assert.equal(hidden.series.length, 1);
        assert.deepEqual(hidden.series[0], full.series[0]);
        assert.equal(hidden.total, full.total);
        assert.equal(hidden.drawdown, full.drawdown);
        assert.equal(engine.key(hidden.active), engine.key(full.active));
        assert.ok(full.spans.every(s => s.points.length >= 2 && s.points[0].values[0] === 0));
      }
    }
  }
});

test('dado ausente, duplicado conflitante e ausência de base não criam comparações nem extrapolação', () => {
  const series = {IBOV: [...levels(a,b,c), {data:b, valor:85}, {data:b, valor:101}],
    CDI: levels(a,b), IFIX: levels(b,c), IMOB: [{data:a, valor:0}, {data:b, valor:1}, {data:c, valor:NaN}]};
  const v = view({data: synthetic([row(a,b,.1), row(b,c,.2)], undefined, series)});
  assert.deepEqual(v.series.map(s => s.label), ['Top 20', 'IBOV', 'CDI']);
  assert.deepEqual(v.options[0].absent, [b]);
  assert.equal(v.options[1].available, false);
  assert.equal(v.options[2].values.at(-1), null);
  assert.equal(v.options[3].available, false);
  near(v.total, 32);
  const csv = engine.csv(v);
  assert.equal(csv.length, 4);
  assert.deepEqual(csv[1].slice(0, 5), [a, v.origin, a, c, 'Top 20']);
  assert.deepEqual(csv[1].slice(5), [0, 0, 0]);
  assert.equal(csv[2][6], '');
  assert.equal(csv[3][7], '');
  assert.equal(csv[3][5], 32);
  assert.equal(engine.csv(view({data: synthetic([], [])})).length, 0);
});

test('lacuna unilateral, ausência comum e empate entre trechos', () => {
  const list = [row(a,b,.5), row(b,c,.4), row(c,d,-.2)];
  const v = view({data: synthetic(list, [list[0],list[2]])});
  assert.equal(v.gaps.length, 1);
  assert.match(v.gaps[0].errors[0], /fiis.*ausente/);
  assert.equal(v.active.start, c);
  near(v.total, -20);
  assert.equal(view({data: synthetic([list[0],list[2]])}).gaps.length, 1);
  assert.equal(view({kind: 'acoes', data: synthetic(list, [])}).spans.length, 1);
  assert.ok(view({data: synthetic(list, [])}).error);
});

test('composição 50/50 por semana difere da híbrida sem rebalanceamento', () => {
  const rows = [row(a,b,0), row(b,'2026-11-18',.10), row('2026-11-18',c,.10), row(c,d,-.10)];
  const fixture = synthetic(rows, rows.map(r => ({...r, retorno:0})));
  const v = view({origin:'coletas', data:fixture});
  assert.deepEqual(v.active.points.map(p => p.date), [a,'2026-11-18',c,d]);
  near(v.total, (1.05 * 1.05 * .95 - 1) * 100);
  const collected = synthetic([row(a,b,0), row(b,c,.10), row(c,'2026-11-25',.10), row('2026-11-25',d,-.1)],
    [row(a,b,0), row(b,c,0), row(c,'2026-11-25',0), row('2026-11-25',d,0)]);
  near(view({origin:'coletas', data:collected}).total, (1.105 * .95 - 1)*100);
  const initial = {acoes_top20:.5, fiis_top20:.5, ivvb11:0, cdi:0};
  const hybrid = view({origin:'coletas', kind:'hibrida', data:collected, weights:initial});
  near(hybrid.total, (1.21 * .9 - 1)*50);
  assert.equal(hybrid.active.points.at(-1).componentReturns.contributions.cdi, 0);
});

test('híbrida • componente com peso positivo interrompe a série, sem preencher datas', () => {
  const rows = [row(a,b,.1), row(b,c,.1), row(c,d,.1), row(d,e,.1)];
  const fixture = synthetic(rows, undefined, {CDI: levels(a,b,d,e)});
  const opts = {kind:'hibrida', data:fixture, weights:{acoes_top20:.5, fiis_top20:0, cdi:.5, ivvb11:0}};
  const v = view(opts);
  assert.deepEqual(v.spans.map(engine.key), [a+'/'+b,d+'/'+e]);
  assert.deepEqual(v.missing, [c+' · CDI']);
  near(v.total, 5+50*(103/102-1));
  for (const invalid of [undefined, {...weights, cdi:-1}, {...weights, ivvb11:NaN}, {...weights, cdi:0}]) {
    assert.match(view({...opts, weights:invalid}).error, /pesos/);
  }
});

test('extremos • perda total, alta posterior, zero, fim de mês e ano bissexto', () => {
  const v = view({kind:'acoes', data:synthetic([row(a,b,.25),row(b,c,-1),row(c,d,10)])});
  assert.equal(v.total, -100);
  assert.equal(v.drawdown, -100);
  const leap = view({kind:'acoes', period:'1M', data:synthetic([
    row('2024-02-28','2024-02-29',.5),row('2024-02-29','2024-03-31',0)])});
  assert.equal(leap.active.start, '2024-02-29');
  assert.equal(leap.total, 0);
});

test('datas inconsistentes, coberturas inválidas e arquivos incompatíveis falham sem misturar fontes', () => {
  const valid = row(a,b,.1);
  for (const fixture of [[valid,valid], [row(b,a,.1)], [row('2026-02-30',c,0)],
    [valid, row(b,undefined,.1)], [valid, row(b,'2026-13-01',.1)], [null,valid],
    [{...valid,sinal:c}], [{...valid,falhas:['X']}], [row(a,b,0,19)], [row(a,b,null)],
    [row(a,b,-1.01)], [row(a,b,Infinity)], [row(a,b,'0')]]) {
    const v = view({data: synthetic(fixture)});
    assert.ok(v.error);
    assert.deepEqual(v.series, []);
  }
  for (const override of [{cutoff:'2026-02-30'}, {period:'5M'}, {origin:'teste'}, {kind:'outro'},
    {data:{}}, {data:{history:{...history,metodo:'outro'}, observed}}]) {
    assert.ok(view(override).error);
  }
  const future = view({cutoff:b, data:synthetic([valid, row(b,c,2)])});
  near(future.total, 10);
  assert.equal(future.active.end, b);
});

test('CSV da híbrida mantém a origem, os componentes visíveis e a natureza de cada retorno', () => {
  const options = {kind: 'hibrida', title: 'Carteira Híbrida · exemplo',
    names: ['Top 20 Ações','Top 20 FIIs','CDI','IFIX','IVVB11'], hidden: ['Top 20 FIIs']};
  const v = view(options);
  const [header, ...rows] = engine.csv(v);
  assert.deepEqual(header.slice(5), [
    'Carteira Híbrida · exemplo · retorno teórico (%)', 'Top 20 Ações · retorno de preço (%)',
    'CDI · taxa acumulada (%) · BCB SGS 12 / Psyche', 'IFIX · retorno total (%)', 'IVVB11 · retorno de preço (%)'
  ]);
  assert.equal(rows.length, v.active.points.length);
  assert.equal(rows.at(-1)[1], 'Simulação retrospectiva');
  near(rows.at(-1)[5], v.total);
  near(rows.at(-1)[6], v.active.points.at(-1).componentReturns.acoes_top20);
  const full = view({...options, hidden: []});
  near(full.total, v.total);
  near(full.options[1].values.at(-1), v.active.points.at(-1).componentReturns.fiis_top20);
});

test('falha no arquivo retrospectivo preserva a coleta e respeita a extensão do arquivo observado', async t => {
  const fallback = require('../docs/data/historico/observados.json');
  const files = new Map([['data/historico/observados.json', fallback], ['data/historico/indices.json', indices]]);
  t.mock.method(globalThis, 'fetch', async path => ({
    ok: files.has(path), json: async () => files.get(path)
  }));
  const loaded = await engine.load({data: snapshot.data, carteira_vs: snapshot.carteira_vs});
  assert.ok(view({data: loaded}).error);
  assert.equal(view({origin:'coletas', data: loaded}).active.end, snapshot.data);
  const older = await engine.load({data: snapshot.data});
  assert.equal(view({origin:'coletas', data: older}).active.end, '2026-12-21');
  const early = view({origin:'coletas', data: older, cutoff: '2026-11-30'});
  assert.ok(early.active.end <= '2026-11-30');
});


test('FIIs • feriado não é pregão. CDI de 28/12 usa taxas reais até 24/12', () => {
  const options={kind:'fiis',origin:'coletas',names:['IFIX','CDI']};
  const holiday=view({...options,period:'ALL'});
  assert.equal(holiday.active.end, '2026-11-02');
  assert.deepEqual(holiday.options.map(s=>s.values.at(-1)),[null,null]);
  assert.deepEqual(engine.csv(holiday).at(-1).slice(-2),['','']);
  const live=view({...options,period:'1M'});
  assert.equal(live.active.start,'2026-11-30');
  assert.equal(live.active.end,'2026-12-28');
  assert.equal(live.total.toFixed(4),"-3.2227");
  const rate=1+0.050788/100;
  near(live.options[1].values.at(-1),100*(rate**19-1));
  assert.equal(live.options[0].values.at(-1),null);
  const csv=engine.csv(live);
  assert.equal(csv.at(-1)[6],'');
  near(csv.at(-1)[7],100*(rate**19-1));
  near(view({...options,period:'3M'}).options[1].values.at(-1),100*(rate**33-1));
  assert.equal(view({...options,period:'1M',cutoff:'2026-12-21'}).active.end,'2026-12-21');
});
