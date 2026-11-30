/* Home (choose what to scan) and Progress (animated, plain-language). */

const LOG_CHOICES = [['System', 'windows', 'log_system'], ['Application', 'app', 'log_application'],
                     ['Security', 'shield', 'log_security']];
const TIME_CHOICES = [[1, 'time_1h'], [24, 'time_24h'], [168, 'time_7d'], [720, 'time_30d']];
const LEVEL_CHOICES = [[1, 'lvl_critical'], [2, 'lvl_error'], [3, 'lvl_warning'], [4, 'lvl_info']];

function sourceCard(id, ic, title, hint) {
  const on = state.options.source === id;
  return h('button', { type: 'button', class: 'choice', role: 'radio', 'aria-checked': String(on),
    onclick: () => { state.options.source = id; go('home'); } },
    h('span', { class: 'ico' }, icon(ic, 24)), h('b', { text: title }), h('small', { text: hint }),
    h('span', { class: 'tick' }, icon('check', 20)));
}

function toggleBtn(on, ic, label, onclick) {
  return h('button', { type: 'button', class: 'toggle', 'aria-pressed': String(on), onclick },
    icon(ic, 18), label);
}

function viewHome() {
  const o = state.options;
  const last = state.app.local_last;
  const wrap = h('div', null);

  wrap.appendChild(h('div', { class: 'hero', style: 'margin-bottom:22px' },
    h('h1', { text: t('home_title') }), h('p', { class: 'sub', text: t('home_sub') })));

  wrap.appendChild(h('h2', { text: t('step_source') }));
  wrap.appendChild(h('div', { class: 'grid cols-3', role: 'radiogroup', 'aria-label': t('step_source') },
    sourceCard('local', 'pc', t('src_local'), t('src_local_hint')),
    sourceCard('file', 'file', t('src_file'), t('src_file_hint')),
    sourceCard('remote', 'network', t('src_remote'), t('src_remote_hint'))));

  if (o.source === 'file') {
    wrap.appendChild(h('div', { class: 'card row', style: 'margin-top:14px' },
      h('button', { type: 'button', class: 'btn', onclick: async () => {
        const f = await call('pick_file').catch(() => null);
        if (f) { o.file = f; go('home'); }
      } }, icon('folder', 18), t('choose_file')),
      h('span', { class: o.file ? '' : 'muted' }, o.file ? ltr(o.file) : t('no_file'))));
  }
  if (o.source === 'remote') {
    const n = (state.settings.computers || []).length;
    wrap.appendChild(h('div', { class: 'card row spread', style: 'margin-top:14px' },
      h('span', { text: n ? t('remote_count', { n }) : t('remote_none') }),
      h('button', { type: 'button', class: 'btn', onclick: () => go('computers') },
        icon('computers', 18), t('manage_computers'))));
  }

  wrap.appendChild(h('h2', { style: 'margin-top:26px', text: t('step_time') }));
  const chips = TIME_CHOICES.map(([hours, key]) => h('button', { type: 'button', class: 'chip',
    'aria-pressed': String(!o.custom && o.hours === hours),
    onclick: () => { o.custom = false; o.hours = hours; go('home'); } }, t(key)));
  chips.push(h('button', { type: 'button', class: 'chip', 'aria-pressed': String(o.custom),
    onclick: () => { o.custom = true; go('home'); } }, icon('calendar', 16), t('time_custom')));
  wrap.appendChild(h('div', { class: 'chips' }, chips));
  if (o.custom) {
    wrap.appendChild(h('div', { class: 'card form-grid', style: 'margin-top:14px' },
      h('label', { class: 'field' }, t('from'), h('input', { type: 'datetime-local', value: o.start,
        oninput: e => { o.start = e.target.value; } })),
      h('label', { class: 'field' }, t('to'), h('input', { type: 'datetime-local', value: o.end,
        oninput: e => { o.end = e.target.value; } }))));
  }

  wrap.appendChild(h('h2', { style: 'margin-top:26px', text: t('step_logs') }));
  wrap.appendChild(h('div', { class: 'chips' }, LOG_CHOICES.map(([name, ic, key]) =>
    toggleBtn(o.logs.includes(name), ic, t(key), () => {
      o.logs = o.logs.includes(name) ? o.logs.filter(x => x !== name) : o.logs.concat(name);
      go('home');
    }))));
  if (o.logs.includes('Security') && !state.app.is_admin) {
    wrap.appendChild(h('p', { class: 'callout warn', style: 'margin-top:12px' },
      icon('lock', 16), ' ', t('security_needs_admin')));
  }

  wrap.appendChild(h('details', { style: 'margin-top:18px' },
    h('summary', { class: 'muted', style: 'cursor:pointer', text: t('advanced') }),
    h('div', { class: 'chips', style: 'margin-top:10px' }, LEVEL_CHOICES.map(([lvl, key]) =>
      toggleBtn(o.levels.includes(lvl), 'info', t(key), () => {
        o.levels = o.levels.includes(lvl) ? o.levels.filter(x => x !== lvl) : o.levels.concat(lvl);
        go('home');
      })))));

  wrap.appendChild(h('div', { class: 'row', style: 'margin-top:30px' },
    h('button', { type: 'button', class: 'btn primary big', id: 'analyze', onclick: startAnalysis },
      icon('play', 22), t('analyze')),
    last ? h('button', { type: 'button', class: 'btn', onclick: () => openRun(last.id) },
      icon('results', 18), t('open_last'), ' ', h('span', { class: 'pill ' + scoreBand(last.health_score),
        text: String(last.health_score) })) : null));

  return wrap;
}

function buildRequest() {
  const o = state.options;
  const req = { source: o.source, logs: o.logs, levels: o.levels, hours: o.hours };
  if (o.custom) { req.start = o.start; req.end = o.end; delete req.hours; }
  if (o.source === 'file') req.file = o.file;
  if (o.source === 'remote') {
    req.computers = state.settings.computers || [];
    req.username = state.session.username || state.settings.username;
    req.domain = state.session.domain || state.settings.domain;
    req.password = state.session.password;
  }
  return req;
}

async function startAnalysis() {
  const o = state.options;
  if (o.source === 'file' && !o.file) { toast(t('err_file')); return; }
  if (o.source === 'remote' && (!(state.settings.computers || []).length ||
      !state.session.password)) { toast(t('err_remote_setup')); go('computers'); return; }
  if (o.custom && (!o.start || !o.end)) { toast(t('err_custom_time')); return; }
  let res;
  try { res = await call('start_analysis', buildRequest()); }
  catch (e) { toast(String(e.message || e)); return; }
  if (!res.ok) { toast(res.error); return; }
  go('progress');
  startPolling();
}

/* ---- progress ---- */
const STAGE_ORDER = ['collecting', 'searching', 'analyzing', 'reporting'];
const STAGE_TEXT = { collecting: 'stage_collecting', searching: 'stage_searching',
                     analyzing: 'stage_analyzing', reporting: 'stage_reporting' };

function viewProgress() {
  const ring = h('div', { id: 'ring' }, progressRing(0));
  const stages = h('div', { class: 'stages', id: 'stages' }, STAGE_ORDER.map(s =>
    h('div', { class: 'stage', 'data-stage': s },
      h('span', { class: 'mark' }), h('span', { text: t(STAGE_TEXT[s]) }))));
  return h('div', { class: 'progress-screen' }, h('div', { class: 'card progress-card' },
    h('h1', { text: t('progress_title') }), ring,
    h('p', { class: 'sub', id: 'progress-msg', text: t('progress_wait') }),
    h('p', { class: 'muted', id: 'progress-count', text: '' }),
    stages,
    h('details', { style: 'width:100%;text-align:start' },
      h('summary', { class: 'muted', style: 'cursor:pointer', text: t('show_log') }),
      h('div', { class: 'logbox', id: 'logbox' })),
    h('button', { type: 'button', class: 'btn danger', onclick: () => call('cancel') },
      icon('x', 18), t('cancel'))));
}

function updateProgress(p) {
  const ring = document.getElementById('ring');
  if (!ring) return;
  ring.replaceChildren(progressRing(p.percent || 0));
  const idx = STAGE_ORDER.indexOf(p.stage);
  document.querySelectorAll('.stage').forEach((el, i) => {
    el.classList.toggle('done', idx > i);
    el.classList.toggle('active', idx === i || (idx < 0 && i === 0));
    el.querySelector('.mark').replaceChildren(...(idx > i ? [icon('check', 14)] : []));
  });
  const count = document.getElementById('progress-count');
  if (count) count.textContent = p.events_seen ? t('events_seen', { n: fmtNum(p.events_seen) }) : '';
  const box = document.getElementById('logbox');
  if (box) { box.textContent = (p.log || []).join('\n'); box.scrollTop = box.scrollHeight; }
}

function startPolling() {
  stopPolling();
  const tick = async () => {
    let p;
    try { p = await call('get_progress'); } catch (e) { return; }
    updateProgress(p);
    if (p.state === 'done') { stopPolling(); finishRun(p.result); }
    else if (p.state === 'error') { stopPolling(); showError(p.result); }
    else if (p.state === 'cancelled') { stopPolling(); toast(t('cancelled')); go('home'); }
  };
  state.poll = setInterval(tick, 600);
  tick();
}

function stopPolling() { if (state.poll) { clearInterval(state.poll); state.poll = null; } }

function finishRun(result) {
  state.results = result;
  state.current = Math.max(0, result.runs.findIndex(r => r.summary));
  const failed = result.runs.filter(r => !r.summary);
  call('get_state').then(s => { state.app = s; renderNav(); }).catch(() => {});
  if (state.options.source === 'remote') {
    go('computers');
    if (failed.length) toast(t('some_failed', { n: failed.length }));
  } else go('results');
  (result.alerts || []).filter(a => !a.ok).forEach(a => toast(t('alert_failed') + ' ' + a.error));
}

function showError(result) {
  go('home');
  openModal([
    h('h2', { text: t('analysis_failed') }),
    h('p', { class: 'callout warn', text: (result && result.error) || '' }),
    h('p', { class: 'muted', text: t('analysis_failed_help') }),
    result && result.support_file ? h('p', null, ltr(result.support_file)) : null,
    h('div', { class: 'row' },
      h('button', { type: 'button', class: 'btn primary', onclick: closeModal, text: t('close') }))
  ]);
}

async function openRun(runId) {
  let summary = null;
  try { summary = await call('get_run', runId); } catch (e) { /* handled below */ }
  if (!summary) { toast(t('run_missing')); return; }
  state.results = { state: 'success', runs: [{ computer: summary.computer, summary, error: null }],
                    fromHistory: true };
  state.current = 0;
  go('results');
}
