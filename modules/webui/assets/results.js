/* Results: gauge, charts, "Fix these first", problem list, drawer. */

function hiddenSet() { return new Set(state.settings.hidden || []); }

function cardTitle(c) { return c.name && c.name !== 'Unknown Event' ? c.name : t('event_n', { id: c.event_id }); }

function problemButton(c, hidden) {
  const sev = SEV[c.severity_text] || SEV.LOW;
  return h('button', { type: 'button', class: 'problem ' + sev.cls + (hidden ? ' hidden-item' : ''),
    style: '--sevcolor:var(--' + (c.severity_text || 'low').toLowerCase() + ')', onclick: () => openProblem(c) },
    sevPill(c.severity_text),
    h('div', null,
      h('div', { class: 'title' }, cardTitle(c)),
      h('div', { class: 'meta' }, ltr(c.source), ' · ', t('event_n', { id: c.event_id }), ' · ',
        t('last_seen', { when: fmtDate(c.last_time) }))),
    h('div', { class: 'row' }, h('span', { class: 'count' }, ltr('×' + fmtNum(c.count))),
      icon('chevron', 18)));
}

function statCard(value, label) { return h('div', { class: 'stat' }, h('b', { text: fmtNum(value) }), h('span', { text: label })); }

function viewResults() {
  const summary = currentSummary();
  if (!summary) {
    return h('div', null, pageHead(t('nav_results')),
      h('div', { class: 'card empty' }, h('b', { text: t('no_results') }), t('no_results_hint'),
        h('div', { style: 'margin-top:16px' },
          h('button', { type: 'button', class: 'btn primary', onclick: () => go('home') }, icon('play', 18), t('analyze')))));
  }
  const ui = summary.ui, hidden = hiddenSet();
  const wrap = h('div', null);
  const run = state.results.runs[state.current];

  const tabs = state.results.runs.length > 1 ? h('div', { class: 'tabs' }, state.results.runs.map((r, i) =>
    h('button', { type: 'button', class: 'chip', 'aria-pressed': String(i === state.current), disabled: !r.summary,
      onclick: () => { state.current = i; go('results'); } }, ltr(r.computer)))) : null;

  wrap.appendChild(pageHead(t('results_title'),
    t('results_sub', { pc: summary.computer === 'local' ? t('this_pc') : summary.computer,
      from: fmtDate(summary.start_time), to: fmtDate(summary.end_time) }),
    [h('button', { type: 'button', class: 'btn', onclick: () => call('open_report', summary.report_dir, 'dashboard') },
        icon('external', 16), t('open_dashboard')),
     h('button', { type: 'button', class: 'btn', onclick: () => call('open_report', summary.report_dir, 'report') },
        icon('book', 16), t('open_report')),
     h('button', { type: 'button', class: 'btn', onclick: () => call('open_report', summary.report_dir, 'folder') },
        icon('folder', 16), t('open_folder'))]));
  if (tabs) wrap.appendChild(tabs);

  /* overview */
  const sevParts = [
    { label: t('sev_critical'), value: ui.severities.critical, color: 'var(--critical)' },
    { label: t('sev_high'), value: ui.severities.high, color: 'var(--high)' },
    { label: t('sev_medium'), value: ui.severities.medium, color: 'var(--medium)' },
    { label: t('sev_low'), value: ui.severities.low, color: 'var(--low)' }];
  wrap.appendChild(h('div', { class: 'grid', style: 'grid-template-columns:minmax(220px,1fr) minmax(260px,1.2fr) minmax(320px,2fr)' },
    h('div', { class: 'card chart-wrap' }, h('h3', { text: t('health') }), gaugeChart(summary.health_score),
      h('div', { class: 'gauge-label' }, bandPill(summary.health_score)),
      ui.trends ? h('p', { class: 'muted', style: 'text-align:center;margin:8px 0 0', text: ui.trends.message }) : null),
    h('div', { class: 'card' }, h('h3', { text: t('by_severity') }),
      h('div', { class: 'row' }, donutChart(sevParts, 130, summary.event_count),
        h('div', { class: 'legend' }, sevParts.map(p => h('div', null,
          h('span', { class: 'dot', style: 'background:' + p.color }), p.label + ': ', h('b', { text: fmtNum(p.value) })))))),
    h('div', { class: 'card' }, h('h3', { text: t('over_time') }),
      ui.timeline.buckets.length ? timelineChart(ui.timeline.buckets,
        [fmtShort(ui.timeline.start), fmtShort(ui.timeline.end)]) : h('p', { class: 'muted', text: t('no_data') }),
      h('div', { class: 'row muted', style: 'font-size:13px' },
        [['critical', 'lvl_critical', 'var(--critical)'], ['error', 'lvl_error', 'var(--sev-error)'],
         ['warning', 'lvl_warning', 'var(--sev-warning)']].map(([k, key, col]) =>
          h('span', { class: 'row', style: 'gap:6px' }, h('span', { class: 'dot', style: 'background:' + col }),
            t(key) + ' ' + fmtNum(ui.levels[k])))))));

  /* fix first */
  const urgent = ui.cards.filter(c => !hidden.has(c.key) && (c.severity_text === 'CRITICAL' || c.severity_text === 'HIGH')).slice(0, 3);
  wrap.appendChild(h('div', { class: 'section-title' }, h('h2', { text: t('fix_first') })));
  wrap.appendChild(urgent.length ? h('div', { class: 'fix-first' }, urgent.map(c => problemButton(c, false)))
    : h('div', { class: 'card empty' }, h('div', { class: 'big-ico' }, icon('check', 32)),
        h('b', { text: t('all_clear') }), t('all_clear_hint')));

  /* restarts */
  if (ui.reboots.length) {
    wrap.appendChild(h('div', { class: 'section-title' }, h('h2', { text: t('restart_title') })));
    if (ui.reboots[0].pattern) wrap.appendChild(h('p', { class: 'callout warn', text: ui.reboots[0].pattern }));
    wrap.appendChild(h('div', { class: 'stack' }, ui.reboots.slice(0, 5).map(r =>
      h('div', { class: 'card reboot' },
        h('div', { class: 'row spread' }, h('b', { text: r.conclusion }),
          h('span', { class: 'pill ' + (r.confidence === 'high' ? 'good' : 'warn'),
            text: t(r.confidence === 'high' ? 'conf_high' : 'conf_medium') })),
        h('p', { class: 'muted', style: 'margin:4px 0 8px', text: fmtDate(r.time) }),
        h('ul', { style: 'margin:0 0 8px;padding-inline-start:20px' }, r.evidence.map(x => h('li', { text: x }))),
        h('div', { class: 'callout info' }, h('b', { text: t('what_to_do') + ': ' }), r.advice)))));
  }

  /* security */
  if (ui.security) {
    const s = ui.security;
    const tile = (n, key, warn) => h('div', { class: 'card stat' }, h('b', { text: fmtNum(n), style: warn && n ? 'color:var(--bad)' : '' }), h('span', { text: t(key) }));
    wrap.appendChild(h('div', { class: 'section-title' }, h('h2', { text: t('security_title') })));
    wrap.appendChild(h('div', { class: 'grid', style: 'grid-template-columns:repeat(auto-fit,minmax(150px,1fr))' },
      tile(s.failed_logons, 'sec_failed', true), tile(s.lockouts, 'sec_lockouts', true),
      tile(s.account_changes, 'sec_accounts'), tile(s.group_changes, 'sec_groups'),
      tile(s.log_cleared, 'sec_cleared', true)));
    const lists = [['top_failed_accounts', 'sec_top_accounts'], ['top_failed_sources', 'sec_top_sources']]
      .filter(([k]) => s[k].length);
    if (lists.length) wrap.appendChild(h('div', { class: 'grid cols-2', style: 'margin-top:16px' }, lists.map(([k, key]) =>
      h('div', { class: 'card' }, h('h3', { text: t(key) }),
        h('table', { class: 'list' }, s[k].map(([name, n]) => h('tr', null, h('td', null, ltr(name)), h('td', { text: '×' + fmtNum(n) }))))))));
  }

  /* noticed */
  const notes = ui.findings.concat(ui.recommendations);
  if (notes.length) {
    wrap.appendChild(h('div', { class: 'section-title' }, h('h2', { text: t('noticed') })));
    wrap.appendChild(h('div', { class: 'card' }, h('ul', { style: 'margin:0;padding-inline-start:20px;display:grid;gap:6px' },
      notes.slice(0, 12).map(x => h('li', { text: x })))));
  }

  /* all problems */
  wrap.appendChild(h('div', { class: 'section-title' }, h('h2', { text: t('all_problems', { n: ui.problem_count }) })));
  const list = h('div', { class: 'stack', id: 'problem-list' });
  const f = state.filters;
  wrap.appendChild(h('div', { class: 'row', style: 'margin-bottom:12px' },
    h('div', { style: 'flex:1;min-width:220px' }, h('input', { type: 'search', placeholder: t('search_ph'),
      'aria-label': t('search_ph'), value: f.q, oninput: e => { f.q = e.target.value; fillProblems(ui, list); } })),
    h('div', { class: 'chips' }, [['all', 'f_all'], ['CRITICAL', 'sev_critical'], ['HIGH', 'sev_high'],
      ['MEDIUM', 'sev_medium'], ['LOW', 'sev_low']].map(([v, key]) =>
      h('button', { type: 'button', class: 'chip', 'aria-pressed': String(f.sev === v),
        onclick: () => { f.sev = v; go('results'); } }, t(key)))),
    h('label', { class: 'row', style: 'gap:6px' }, h('input', { type: 'checkbox', checked: f.showHidden,
      onchange: e => { f.showHidden = e.target.checked; fillProblems(ui, list); } }), t('show_hidden'))));
  wrap.appendChild(list);
  fillProblems(ui, list);
  if (ui.problem_count > ui.cards.length) wrap.appendChild(h('p', { class: 'muted', text: t('more_in_report', { n: ui.problem_count - ui.cards.length }) }));
  return wrap;
}

function fillProblems(ui, list) {
  const f = state.filters, hidden = hiddenSet(), q = f.q.trim().toLowerCase();
  const rows = ui.cards.filter(c => {
    const isHidden = hidden.has(c.key);
    if (isHidden && !f.showHidden) return false;
    if (f.sev !== 'all' && c.severity_text !== f.sev) return false;
    if (!q) return true;
    return [c.name, c.source, String(c.event_id), c.cause].join(' ').toLowerCase().includes(q);
  });
  list.replaceChildren(...(rows.length ? rows.map(c => problemButton(c, hidden.has(c.key)))
    : [h('div', { class: 'card empty', text: t('no_match') })]));
}

function problemCopyText(c) {
  return [cardTitle(c) + ' (' + c.source + ', Event ' + c.event_id + ')', c.cause, '']
    .concat(c.solutions.map((s, i) => (i + 1) + '. ' + s)).join('\n');
}

function openProblem(c) {
  const hidden = hiddenSet().has(c.key);
  const online = c.online || {};
  const body = [
    h('div', { class: 'row spread' }, sevPill(c.severity_text),
      h('button', { type: 'button', class: 'btn ghost small', 'data-close': '1', onclick: closeDrawer, 'aria-label': t('close') }, icon('x', 18))),
    h('h2', { style: 'margin-top:10px', text: cardTitle(c) }),
    h('p', { class: 'muted' }, ltr(c.source), ' · ', c.channel ? [ltr(c.channel), ' · '] : null, t('event_n', { id: c.event_id }),
      ' · ', ltr('×' + fmtNum(c.count))),
    h('h3', { text: t('what_happened') }), h('p', { text: c.cause }),
    h('h3', { text: t('what_to_do') }),
    h('ol', { class: 'steps' }, c.solutions.map(s => h('li', { text: s })))
  ];
  if (c.insights.length) body.push(h('h3', { style: 'margin-top:18px', text: t('details_found') }),
    h('ul', { class: 'steps', style: 'padding-inline-start:20px' }, c.insights.map(s => h('li', { text: s }))));
  if (c.error_codes.length) body.push(h('h3', { style: 'margin-top:18px', text: t('error_codes') }),
    ...c.error_codes.map(e => h('div', { class: 'callout', style: 'margin-bottom:8px' }, h('b', null, ltr(e.code)), ' — ', e.description,
      e.recommendation ? h('div', { class: 'muted', text: e.recommendation }) : null)));
  body.push(h('h3', { style: 'margin-top:18px', text: t('microsoft_says') }));
  if (online.status === 'found') {
    body.push(h('div', { class: 'callout info' },
      h('div', { class: 'row spread' }, h('b', { text: online.title }),
        h('span', { class: 'pill ' + (online.confidence === 'high' ? 'good' : 'warn'),
          text: t('conf_' + (online.confidence || 'medium')) })),
      online.summary ? h('p', { style: 'margin:6px 0', text: online.summary }) : null,
      h('button', { type: 'button', class: 'btn small', onclick: () => openLink(online.url) }, icon('external', 14), t('open_article'))));
  } else {
    body.push(h('p', { class: 'muted', text: t(online.status === 'no_match' ? 'ms_none' : 'ms_offline') }),
      online.url ? h('button', { type: 'button', class: 'btn small', onclick: () => openLink(online.url) }, icon('search', 14), t('search_ms')) : null);
  }
  if (c.verified) body.push(h('p', { class: 'muted', style: 'font-size:13px', text: t('verified_on', { d: c.verified }) }));
  if (c.message) body.push(h('details', { style: 'margin-top:12px' }, h('summary', { class: 'muted', style: 'cursor:pointer', text: t('raw_message') }),
    h('div', { class: 'logbox', text: c.message })));
  body.push(h('div', { class: 'row', style: 'margin-top:22px' },
    h('button', { type: 'button', class: 'btn primary', onclick: () => copyText(problemCopyText(c)) }, icon('copy', 16), t('copy_steps')),
    h('button', { type: 'button', class: 'btn', onclick: async () => {
      const set = hiddenSet();
      if (set.has(c.key)) set.delete(c.key); else set.add(c.key);
      await saveSettings({ hidden: [...set] });
      toast(t(set.has(c.key) ? 'hidden_done' : 'unhidden_done'));
      closeDrawer(); go('results');
    } }, icon(hidden ? 'eye' : 'eyeoff', 16), t(hidden ? 'unhide' : 'hide_normal'))));
  openDrawer(body);
}
