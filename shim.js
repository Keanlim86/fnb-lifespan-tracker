// Minimal stand-in for the Claude dashboard runtime, so the page runs as a static site.
(function () {
  const SOURCES = window.FB_SOURCES; // id -> csv path
  const raw = {}, status = {}, calcs = {}, calcCache = {}, draws = {};
  const css = (n) => `var(--series-${n})`;
  const dash = {
    colors: [0, 1, 2, 3, 4, 5].map(css),
    data(id) {
      if (calcs[id]) {
        if (!(id in calcCache)) {
          const ins = calcs[id].inputs.map((i) => dash.data(i));
          if (ins.some((d) => d.status === 'loading')) return { status: 'loading', data: null };
          if (ins.some((d) => d.status !== 'ok')) return { status: 'error', data: null };
          try { calcCache[id] = calcs[id].fn(...ins.map((d) => d.data)); } catch (e) { console.error(id, e); return { status: 'error', data: null }; }
        }
        return { status: 'ok', data: calcCache[id] };
      }
      if (!(id in status)) return { status: 'missing', data: [] };
      return { status: status[id], data: raw[id] || [] };
    },
    calc(id, spec) { calcs[id] = spec; },
    draw(name, fn) {
      if (fn) { draws[name] = fn; return; }
      run(name);
    },
    onData(fn) { fn(); },
  };
  function run(name) {
    const fn = draws[name]; if (!fn) return;
    document.querySelectorAll(`[data-draw="${name}"]`).forEach((el) => {
      try { fn(el); } catch (e) { console.error('draw', name, e); }
      el.classList.remove('dash-skeleton');
    });
  }
  function runAll() { Object.keys(draws).forEach(run); }
  window.dash = dash;
  Object.keys(SOURCES).forEach((id) => { status[id] = 'loading'; });
  Promise.all(Object.entries(SOURCES).map(([id, path]) =>
    fetch(path, { cache: 'no-cache' })
      .then((r) => (r.ok ? r.text() : ''))
      .then((t) => { raw[id] = t ? d3.csvParse(t) : []; status[id] = 'ok'; })
      .catch(() => { raw[id] = []; status[id] = 'ok'; })
  )).then(() => {
    runAll();
    let w = window.innerWidth;
    window.addEventListener('resize', () => { if (Math.abs(window.innerWidth - w) > 20) { w = window.innerWidth; runAll(); } });
  });
  document.addEventListener('DOMContentLoaded', runAll);
})();
