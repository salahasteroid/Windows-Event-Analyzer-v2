/* History, Computers, Settings and the first-run guide. */

/* ---------- History ---------- */
function viewHistory() {
  const runs = state.app.history || [];
  const wrap = h('div', null);
  wrap.appendChild(pageHead(t('history_title'), t('history_sub'),
    state.compare.length === 2 ? [h('button', { type: 'button', class: 'btn primary', onclick: showCompare },
      icon('compare', 16), t('compare'))] : null));
  if (!runs.length) {
    wrap.appendChild(h('div', { class: 'card empty' }, h('b', { text: t('history_empty') }), t('history_empty_hint')));
    return wrap;
  }
  const local = runs.filter(r => r.computer === 'local').map(r => r.health_score).reverse();
  if (local.length > 1) wrap.appendChild(h('div', { class: 'card row spread', style: 'margin-bottom:16px' },
    h('div', null, h('h3', { text: t('score_over_time') }), h('p', { class: 'sub', text: t('this_pc') })),
    sparkline(local, 320, 64)));
  wrap.appendChild(h('div', { class: 'card' }, h('table', { class: 'list' },
    h('tr', null, ['', 'col_when', 'col_pc', 'col_score', 'col_problems', 'col_events', ''].map(k => h('th', { text: k ? t(k) : '' }))),
    runs.map(r => h('tr', { class: 'clickable' },
      h('td', null, h('input', { type: 'checkbox', 'aria-label': t('compare'), checked: state.compare.includes(r.id),
        onclick: e => e.stopPropagation(), onchange: e => {
          state.compare = e.target.checked ? state.compare.concat(r.id).slice(-2) : state.compare.filter(x => x !== r.id);
          go('history');
        } })),
      h('td', { text: fmtDate(r.time), onclick: () => openRun(r.id) }),
      h('td', { onclick: () => openRun(r.id) }, r.computer === 'local' ? t('this_pc') : ltr(r.computer)),
      h('td', { onclick: () => openRun(r.id) }, h('span', { class: 'row', style: 'gap:8px' },
        h('span', { class: 'pill ' + scoreBand(r.health_score), text: String(r.health_score) }), bandPill(r.health_score))),
      h('td', { text: fmtNum(r.problems), onclick: () => openRun(r.id) }),
      h('td', { text: fmtNum(r.event_count), onclick: () => openRun(r.id) }),
      h('td', null, h('button', { type: 'button', class: 'btn small', onclick: () => openRun(r.id) }, t('open'))))))));
  if (state.compare.length < 2) wrap.appendChild(h('p', { class: 'muted', text: t('compare_hint') }));
  return wrap;
}

async function showCompare() {
  const rows = (state.app.history || []).filter(r => state.compare.includes(r.id)).sort((a, b) => a.time.localeCompare(b.time));
  if (rows.length < 2) return;
  const d = await call('compare_runs', rows[0].id, rows[1].id).catch(() => null);
  if (!d) { toast(t('run_missing')); return; }
  const list = (items, key) => items.length ? h('div', null, h('h3', { text: t(key) + ' (' + items.length + ')' }),
    h('ul', { class: 'diff-list' }, items.map(i => h('li', null, h('b', { text: i.name || t('event_n', { id: i.event_id }) }), ' ',
      h('span', { class: 'muted' }, ltr(i.source), ' ×' + i.count))))) : null;
  openModal([
    h('h2', { text: t('compare_title') }),
    h('p', null, t('score_change') + ': ', h('b', { class: d.score_change >= 0 ? '' : '', style: 'color:var(--' + (d.score_change >= 0 ? 'good' : 'bad') + ')',
      text: (d.score_change > 0 ? '+' : '') + d.score_change })),
    list(d.new, 'cmp_new'), list(d.worse, 'cmp_worse'), list(d.better, 'cmp_better'), list(d.resolved, 'cmp_resolved'),
    h('div', { class: 'row' }, h('button', { type: 'button', class: 'btn primary', onclick: closeModal, text: t('close') }))
  ]);
}

/* ---------- Computers ---------- */
function computerTile(c) {
  const last = c.last;
  const band = last ? scoreBand(last.health_score) : 'none';
  return h('div', { class: 'card tile' },
    h('div', { class: 'row spread', style: 'flex-wrap:nowrap' },
      h('div', { class: 'row' }, h('span', { class: 'score-dot band-' + band, text: last ? String(last.health_score) : '–' }),
        h('div', null, h('div', { class: 'addr' }, ltr(c.address)),
          h('div', { class: 'muted', style: 'font-size:13px', text: last ? t('scanned', { when: fmtDate(last.time) }) : t('never_scanned') }))),
      h('button', { type: 'button', class: 'btn ghost small', 'aria-label': t('remove'), onclick: async () => {
        await saveSettings({ computers: (state.settings.computers || []).filter(x => x !== c.address) });
        state.app.computers = state.app.computers.filter(x => x.address !== c.address); go('computers');
      } }, icon('trash', 16))),
    last ? h('div', { class: 'row' }, bandPill(last.health_score),
      h('span', { class: 'muted', text: t('crit_high', { n: last.critical + last.high }) })) : null);
}

function viewComputers() {
  const wrap = h('div', null);
  const list = state.settings.computers || [];
  const s = state.session;
  wrap.appendChild(pageHead(t('computers_title'), t('computers_sub'),
    [h('button', { type: 'button', class: 'btn primary', disabled: !list.length, onclick: () => {
      state.options.source = 'remote'; startAnalysis(); } }, icon('play', 16), t('scan_all'))]));
  const results = state.results && state.options.source === 'remote' ? state.results.runs : null;
  wrap.appendChild(list.length ? h('div', { class: 'grid cols-3' }, (state.app.computers || []).map(computerTile))
    : h('div', { class: 'card empty' }, h('b', { text: t('computers_empty') }), t('computers_empty_hint')));

  if (results && results.length) wrap.appendChild(h('div', { class: 'card', style: 'margin-top:16px' },
    h('h3', { text: t('last_scan') }), h('table', { class: 'list' },
      results.slice().sort((a, b) => (a.summary ? a.summary.health_score : -1) - (b.summary ? b.summary.health_score : -1)).map(r =>
        h('tr', { class: r.summary ? 'clickable' : '', onclick: r.summary ? () => { state.current = state.results.runs.indexOf(r); go('results'); } : null },
          h('td', null, ltr(r.computer)),
          h('td', null, r.summary ? bandPill(r.summary.health_score) : h('span', { class: 'pill bad' }, icon('error', 14), t('failed'))),
          h('td', { text: r.summary ? String(r.summary.health_score) : (r.error || '') }))))));

  const addInput = h('input', { type: 'text', placeholder: '192.168.1.20', 'aria-label': t('address'), dir: 'ltr' });
  const addNow = async () => {
    const v = addInput.value.trim(); if (!v) return;
    const next = Array.from(new Set(list.concat(v.split(/[\s,;]+/).filter(Boolean))));
    await saveSettings({ computers: next });
    state.app.computers = next.map(a => (state.app.computers || []).find(x => x.address === a) || { address: a, last: null });
    go('computers');
  };
  addInput.addEventListener('keydown', e => { if (e.key === 'Enter') addNow(); });
  wrap.appendChild(h('div', { class: 'section-title' }, h('h2', { text: t('add_computer') })));
  wrap.appendChild(h('div', { class: 'card row' }, h('div', { style: 'flex:1;min-width:220px' }, addInput),
    h('button', { type: 'button', class: 'btn', onclick: addNow }, icon('plus', 16), t('add'))));

  wrap.appendChild(h('div', { class: 'section-title' }, h('h2', { text: t('credentials') })));
  const status = h('span', { id: 'conn-status', class: 'pill', style: 'display:none' });
  wrap.appendChild(h('div', { class: 'card stack' }, h('p', { class: 'sub', text: t('credentials_hint') }),
    h('div', { class: 'form-grid' },
      h('label', { class: 'field' }, t('username'), h('input', { type: 'text', value: s.username || state.settings.username, autocomplete: 'off',
        oninput: e => { s.username = e.target.value; } })),
      h('label', { class: 'field' }, t('domain'), h('input', { type: 'text', value: s.domain || state.settings.domain,
        oninput: e => { s.domain = e.target.value; } })),
      h('label', { class: 'field' }, t('password'), h('input', { type: 'password', value: s.password, autocomplete: 'off',
        oninput: e => { s.password = e.target.value; } }))),
    h('div', { class: 'row' },
      h('button', { type: 'button', class: 'btn', disabled: !list.length, onclick: async () => {
        status.style.display = 'inline-flex'; status.className = 'pill info'; status.textContent = t('testing');
        await saveSettings({ username: s.username || state.settings.username, domain: s.domain || state.settings.domain });
        const r = await call('test_connection', { computer: list[0], username: s.username || state.settings.username,
          domain: s.domain || state.settings.domain, password: s.password }).catch(e => ({ ok: false, message: String(e) }));
        status.className = 'pill ' + (r.ok ? 'good' : 'bad');
        status.replaceChildren(icon(r.ok ? 'check' : 'x', 14), r.ok ? t('conn_ok') : r.message);
      } }, icon('bolt', 16), t('test_connection')), status)));
  return wrap;
}

/* ---------- Settings ---------- */
function settingRow(title, control, hint) {
  return h('div', { class: 'row spread', style: 'padding:10px 0' },
    h('div', null, h('b', { text: title }), hint ? h('div', { class: 'muted', style: 'font-size:13px', text: hint }) : null), control);
}

function viewSettings() {
  const st = state.settings, wrap = h('div', { class: 'stack' });
  wrap.appendChild(pageHead(t('settings_title')));

  wrap.appendChild(h('div', { class: 'card' }, h('h2', { text: t('appearance') }),
    settingRow(t('language'), h('div', { class: 'chips' },
      [['en', 'English'], ['ar', 'العربية']].map(([v, label]) => h('button', { type: 'button', class: 'chip',
        'aria-pressed': String(st.language === v), onclick: async () => { await saveSettings({ language: v }); renderNav(); go('settings'); } }, label)))),
    settingRow(t('theme'), h('div', { class: 'chips' },
      [['system', 'theme_system', 'globe'], ['light', 'theme_light', 'sun'], ['dark', 'theme_dark', 'moon']].map(([v, key, ic]) =>
        h('button', { type: 'button', class: 'chip', 'aria-pressed': String(st.theme === v),
          onclick: async () => { await saveSettings({ theme: v }); go('settings'); } }, icon(ic, 16), t(key)))))));

  /* own explanations */
  const f = { event_id: '', source: '', name: '', cause: '', severity: '60', solutions: '' };
  const msg = h('p', { class: 'muted', id: 'expl-msg' });
  const input = (key, label, type, ph) => h('label', { class: 'field' }, label,
    h('input', { type: type || 'text', placeholder: ph || '', value: f[key], oninput: e => { f[key] = e.target.value; } }));
  wrap.appendChild(h('div', { class: 'card stack' }, h('h2', { text: t('own_expl') }), h('p', { class: 'sub', text: t('own_expl_hint') }),
    h('div', { class: 'form-grid' }, input('event_id', t('event_id'), 'text', '7034'), input('source', t('provider_opt'), 'text', 'Service Control Manager'),
      input('name', t('short_name')), input('severity', t('severity_0_100'), 'number')),
    h('label', { class: 'field' }, t('what_happened'), h('textarea', { oninput: e => { f.cause = e.target.value; } })),
    h('label', { class: 'field' }, t('steps_one_per_line'), h('textarea', { oninput: e => { f.solutions = e.target.value; } })),
    h('div', { class: 'row' }, h('button', { type: 'button', class: 'btn primary', onclick: async () => {
      const r = await call('add_explanation', f).catch(e => ({ ok: false, error: String(e) }));
      msg.textContent = r.ok ? t('saved') : r.error; msg.style.color = r.ok ? 'var(--good)' : 'var(--bad)';
    } }, icon('check', 16), t('save')), msg)));

  /* alerts */
  const em = Object.assign({ smtp: '', from: '', to: '', user: '' }, st.email), wh = { v: st.webhook || '' };
  const emField = (key, label, ph) => h('label', { class: 'field' }, label,
    h('input', { type: 'text', value: em[key], placeholder: ph || '', oninput: e => { em[key] = e.target.value; } }));
  wrap.appendChild(h('div', { class: 'card stack' }, h('h2', { text: t('alerts') }), h('p', { class: 'sub', text: t('alerts_hint') }),
    h('div', { class: 'form-grid' }, emField('smtp', t('smtp'), 'smtp.example.com:587'), emField('from', t('email_from')),
      emField('to', t('email_to')), emField('user', t('smtp_user')),
      h('label', { class: 'field' }, t('smtp_password'), h('input', { type: 'password', autocomplete: 'off',
        oninput: e => call('set_secret', 'smtp_password', e.target.value) }), h('small', { text: t('not_saved') })),
      h('label', { class: 'field' }, t('webhook'), h('input', { type: 'text', value: wh.v, placeholder: 'https://…',
        oninput: e => { wh.v = e.target.value; } }))),
    h('div', { class: 'row' }, h('button', { type: 'button', class: 'btn primary', onclick: async () => {
      await saveSettings({ email: em, webhook: wh.v }); toast(t('saved')); } }, icon('bell', 16), t('save')))));

  /* schedule */
  const sc = { frequency: 'DAILY', time: '07:00' };
  const scMsg = h('p', { class: 'muted' }), scCmd = h('div', { class: 'logbox', style: 'display:none' });
  wrap.appendChild(h('div', { class: 'card stack' }, h('h2', { text: t('schedule_title' ) }), h('p', { class: 'sub', text: t('schedule_hint') }),
    h('div', { class: 'form-grid' },
      h('label', { class: 'field' }, t('frequency'), h('select', { onchange: e => { sc.frequency = e.target.value; } },
        h('option', { value: 'DAILY', text: t('daily') }), h('option', { value: 'WEEKLY', text: t('weekly') }))),
      h('label', { class: 'field' }, t('at_time'), h('input', { type: 'time', value: sc.time, oninput: e => { sc.time = e.target.value; } }))),
    h('div', { class: 'row' }, h('button', { type: 'button', class: 'btn primary', onclick: async () => {
      const r = await call('schedule_scan', Object.assign({ hours: st.hours || 24, logs: st.logs }, sc)).catch(e => ({ ok: false, message: String(e) }));
      scMsg.textContent = r.message; scMsg.style.color = r.ok ? 'var(--good)' : 'var(--bad)';
      if (!r.ok && r.command) { scCmd.textContent = r.command; scCmd.style.display = 'block'; }
    } }, icon('calendar', 16), t('schedule_btn')), scMsg), scCmd));

  /* about */
  const upd = h('span', { class: 'muted' });
  wrap.appendChild(h('div', { class: 'card stack' }, h('h2', { text: t('about') }),
    h('p', null, t('app_name_full') + ' v' + (state.app.version || '')),
    h('div', { class: 'row' }, h('button', { type: 'button', class: 'btn', onclick: async () => {
      upd.textContent = t('checking');
      const r = await call('check_update').catch(e => ({ error: String(e) }));
      upd.textContent = r.error ? t('update_failed') : (r.newer ? t('update_new', { v: r.latest }) : t('update_none'));
      if (r.newer && r.url) openLink(r.url);
    } }, icon('refresh', 16), t('check_update')), upd),
    h('div', { class: 'row' }, h('button', { type: 'button', class: 'btn', onclick: () => call('open_report', '', 'folder') },
      icon('folder', 16), t('open_folder')),
      h('button', { type: 'button', class: 'btn', onclick: () => showFirstRun(true) }, icon('book', 16), t('show_guide')))));
  return wrap;
}

/* ---------- First run ---------- */
function showFirstRun(again) {
  const done = async () => { await saveSettings({ first_run_done: true }); closeModal(); go('home'); };
  const admin = state.app.is_admin;
  openModal([
    h('h2', { text: t('welcome_title') }), h('p', { class: 'sub', text: t('welcome_text') }),
    h('div', { class: 'callout ' + (admin ? 'good' : 'warn') }, h('div', { class: 'row' }, icon(admin ? 'shield' : 'lock', 20),
      h('b', { text: t(admin ? 'admin_ok_title' : 'admin_missing_title') })), h('p', { style: 'margin:6px 0 0', text: t(admin ? 'admin_ok_text' : 'admin_missing_text') })),
    h('div', { class: 'row' },
      [['en', 'English'], ['ar', 'العربية']].map(([v, label]) => h('button', { type: 'button', class: 'chip',
        'aria-pressed': String(state.settings.language === v), onclick: async () => { await saveSettings({ language: v }); renderNav(); showFirstRun(again); } }, label))),
    h('div', { class: 'row' },
      h('button', { type: 'button', class: 'btn primary', onclick: done, text: t('get_started') }),
      !admin && state.app.platform === 'win32' ? h('button', { type: 'button', class: 'btn', onclick: async () => {
        const r = await call('relaunch_as_admin').catch(e => ({ ok: false, error: String(e) })); if (!r.ok) toast(r.error); } },
        icon('shield', 16), t('restart_admin')) : null)
  ]);
}
