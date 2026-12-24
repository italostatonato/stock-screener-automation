(() => {
  'use strict';
  const el = id => document.getElementById(id);
  const text = (id, value) => { el(id).textContent = value; };
  const fmt = new Intl.NumberFormat('pt-BR', { minimumFractionDigits: 1, maximumFractionDigits: 1 });
  const br = day => day.split('-').reverse().join('/');
  const params = new URLSearchParams(location.search);
  const classes = { acoes: 'Ações', fiis: 'FIIs' };
  const kinds = { coletas: 'RECALCULO_COLETA', simulacao: 'SIMULACAO_RETROSPECTIVA' };
  const sources = { fundamentus: 'Fundamentus', fundsexplorer: 'Funds Explorer', local: 'Planilha local',
    legado: 'Fonte anterior', investsite: 'InvestSite', brapi: 'brapi' };
  let cls = params.get('classe') === 'fiis' ? 'fiis' : 'acoes';
  let series = params.get('serie') === 'simulacao' ? 'simulacao' : 'coletas';
  let book, days, points, position, request = 0;
  const cache = new Map();
  const score = row => row.top[19][1];

  function selectYear(year) {
    el('year').value = year;
    const dates = days.filter(d => d.startsWith(year)).reverse();
    el('ranking-date').replaceChildren(...dates.map(d => new Option(br(d), d)));
  }

  function chart() {
    const values = days.map(d => score(book[d]));
    const high = Math.ceil(Math.max(...values));
    const low = Math.min(Math.floor(Math.min(...values)), high - 1);
    text('high', high);
    text('low', low);
    text('start', br(days[0]));
    text('end', br(days.at(-1)));
    points = values.map((v, i) => [500 * i / Math.max(1, days.length - 1), 12 + 100 * (high - v) / (high - low)]);
    const line = 'M' + points.map(([x,y]) => x.toFixed(2) + ' ' + y.toFixed(2)).join('L');
    el('curve').setAttribute('d', line);
    el('area').setAttribute('d', line + 'L500 124H0Z');
    el('seek').max = days.length - 1;
  }

  function saveDate() {
    history.replaceState(null, '', '?' + new URLSearchParams({serie:series, classe:cls, data:days[position]}));
  }

  function render(i, persist = true) {
    if (i < 0 || i >= days.length) return;
    position = i;
    const day = days[i], row = book[day], year = day.slice(0, 4);
    if (el('year').value !== year) selectYear(year);
    el('ranking-date').value = day;
    el('back').disabled = i === 0;
    el('forward').disabled = i === days.length - 1;
    el('seek').value = i;
    el('seek').setAttribute('aria-valuetext', br(day) + ', nota ' + fmt.format(score(row)));
    const [x, y] = points[i];
    el('cursor').setAttribute('d', 'M' + x + ' 0V124');
    el('dot').style.left = x / 5 + '%';
    el('dot').style.top = 100 * y / 124 + '%';
    text('cut', fmt.format(score(row)));
    text('mean', fmt.format(row.top.reduce((sum, pair) => sum + pair[1], 0) / row.top.length));
    text('eligible', row.elegiveis);
    const coverage = row.dy / row.pisos * 100;
    text('ratio', fmt.format(coverage) + '%');
    el('coverage').value = coverage;
    el('coverage').setAttribute('aria-label', 'Cobertura do DY em ' + br(day));
    text('coverage-text', 'Dos ' + row.universo + ' registros da base, ' + row.pisos +
      ' passaram pelos demais filtros. Desses, ' + row.dy + ' tinham DY calculável.');
    const trial = series === 'simulacao';
    el('sensitivity').hidden = !trial;
    if (trial) text('sensitivity', 'Com verificações adicionais de eventos e atualização dos dados, ' +
      (row.sensibilidade === 20 ? 'as 20 posições continuam preenchidas. Os nomes podem mudar.' :
        'o ranking teria apenas ' + row.sensibilidade + ' de 20 posições.'));
    text('title', 'Top 20 · ' + classes[cls]);
    text('caption', br(day) + ' · ' + (trial ? 'Simulação retrospectiva' : sources[row.fonte]) +
      (i ? ' · Variação desde ' + br(days[i - 1]) : ' · Primeira data'));
    const prev = new Map((i ? book[days[i - 1]].top : []).map(([t], j) => [t, j]));
    const rows = row.top.map(([ticker, value], j) => {
      const tr = document.createElement('tr');
      tr.insertCell().textContent = j + 1;
      const th = document.createElement('th');
      th.scope = 'row';
      th.textContent = ticker;
      tr.append(th);
      const diff = prev.get(ticker) - j;
      tr.insertCell().textContent = !i ? '—' : !prev.has(ticker) ? 'Entrou' :
        diff > 0 ? '↑ ' + diff : diff < 0 ? '↓ ' + -diff : '=';
      const bar = document.createElement('span');
      bar.className = 'bar';
      const fill = document.createElement('i');
      fill.style.width = value + '%';
      bar.append(fill);
      tr.insertCell().append(bar, fmt.format(value));
      return tr;
    });
    el('ranking-body').replaceChildren(...rows);
    if (persist) saveDate();
  }

  async function load(day) {
    const seq = ++request;
    const trial = series === 'simulacao';
    for (const id of [...Object.keys(classes), ...Object.keys(kinds)]) {
      el(id).setAttribute('aria-pressed', String(id === cls || id === series));
    }
    el('dashboard').hidden = true;
    el('status').hidden = false;
    text('status', 'Carregando rankings…');
    text('intro', trial ?
      'Simulação retrospectiva com dados revistos e cobertura parcial. As posições podem usar informações conhecidas depois da data de referência e diferir das escolhas feitas na época.' :
      'A regra atual do Radar reaplicada às bases arquivadas de cada coleta. A composição pode diferir da publicada na época.');
    try {
      if (!cache.has(series)) {
        const response = await fetch('data/historico/' + series + '.json', {cache: 'no-cache'});
        if (!response.ok) throw Error('history');
        const data = await response.json();
        if (seq !== request) return;
        if (data.tipo !== kinds[series] || data.schema !== 1) throw Error('version');
        cache.set(series, data);
      }
      book = cache.get(series)[cls];
      days = Object.keys(book).sort();
      const years = [...new Set(days.map(d => d.slice(0,4)))].reverse();
      el('year').replaceChildren(...years.map(y => new Option(y, y)));
      text('count', days.length + (trial ? ' semanas' : ' coletas'));
      text('period', br(days[0]) + ' a ' + br(days.at(-1)));
      const funds = cls === 'fiis';
      text('method', trial ?
        'A simulação combina arquivos locais de negociação da B3, informes da CVM, G20 Dados e avisos de proventos. ' +
          (funds ? 'O DY usa doze meses de rendimentos sobre o preço de cada data-com. As taxas de administração e performance ausentes recebem nota neutra.' :
          'O DY usa dividendos e JCP brutos com direito nos doze meses anteriores. Valor de mercado e alguns indicadores financeiros são estimados.') +
          ' Cada ponto é uma segunda-feira, inclusive em feriados. A verificação adicional retira séries defasadas e eventos ou vínculos incertos.' :
        'Cada ponto representa uma coleta disponível. A fonte aparece ao lado da data. A regra de dezembro de 2026 foi aplicada ao universo arquivado de cada classe. A atualização acompanha as novas coletas do Radar.');
      text('gaps', trial ?
        'A série começa na primeira sequência contínua de 20 posições e termina em 21/12/2026. Dado ausente de DY impede a seleção. A cobertura parcial pode afetar inclusive as notas de outros ativos.' :
        'Em 2026 faltam bases completas em 22 e 26/06, 30/06 e 01 a 03/07' +
          (funds ? '. Em 23/06 a planilha pertence a outra execução.' :
          ', 23/06 e 21, 24 e 25/08. Em 24/06 a planilha diverge do CSV original. Mantivemos essa data apenas no arquivo original, para conferência.'));
      el('archive').hidden = trial || funds;
      chart();
      selectYear((days.includes(day) ? day : days.at(-1)).slice(0, 4));
      render(days.includes(day) ? days.indexOf(day) : days.length - 1);
      el('status').hidden = true;
      el('dashboard').hidden = false;
    } catch {
      if (seq === request) text('status', 'Não foi possível abrir esta série. Recarregue a página ou escolha outra origem.');
    }
  }

  for (const key of Object.keys(classes)) el(key).onclick = () => {
    if (key === cls) return;
    cls = key;
    load(days?.[position]);
  };
  for (const key of Object.keys(kinds)) el(key).onclick = () => {
    if (key === series) return;
    series = key;
    load();
  };
  el('year').onchange = () => {
    selectYear(el('year').value);
    render(days.indexOf(el('ranking-date').value));
  };
  el('ranking-date').onchange = () => render(days.indexOf(el('ranking-date').value));
  el('back').onclick = () => render(position - 1);
  el('forward').onclick = () => render(position + 1);
  el('seek').oninput = () => render(Number(el('seek').value), false);
  el('seek').onchange = saveDate;
  el('download').onclick = () => {
    const lines = ['natureza,classe,data,posicao,ticker,score,fonte,universo,elegiveis,demais_pisos,dy_calculavel,top_sensibilidade,metodo'];
    for (const d of days) {
      const r = book[d];
      r.top.forEach(([ticker,value],j) => lines.push([kinds[series],cls,d,j+1,ticker,value.toFixed(1),
        r.fonte || 'base_reconstruida',r.universo,r.elegiveis,r.pisos,r.dy,r.sensibilidade ?? '',cache.get(series).metodo].join(',')));
    }
    const link = document.createElement('a');
    link.href = URL.createObjectURL(new Blob([lines.join('\r\n')+'\r\n'], {type: 'text/csv;charset=utf-8'}));
    link.download = 'psyche-' + series + '-' + cls + '.csv';
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 30000);
  };
  load(params.get('data'));
})();
