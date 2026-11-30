/* Core helpers: state, DOM builder, translation, navigation, drawer, toasts. */
const state = {
  api: null, app: {}, settings: {}, route: 'home', demo: false,
  options: { source: 'local', hours: 24, custom: false, start: '', end: '',
             logs: ['System', 'Application'], levels: [1, 2, 3], file: null },
  results: null, current: 0,
  filters: { q: '', sev: 'all', showHidden: false },
  session: { username: '', domain: '', password: '' },
  poll: null, compare: []
};

function t(key, vars) {
  const lang = state.settings.language === 'ar' ? 'ar' : 'en';
  let s = (STRINGS[lang] && STRINGS[lang][key]) || STRINGS.en[key] || key;
  for (const k in (vars || {})) s = s.split('{' + k + '}').join(vars[k]);
  return s;
}

function h(tag, props, ...kids) {
  const el = document.createElement(tag);
  for (const k in (props || {})) {
    const v = props[k];
    if (v == null || v === false) continue;
    if (k === 'class') el.className = v;
    else if (k === 'text') el.textContent = v;
    else if (k.startsWith('on')) el.addEventListener(k.slice(2), v);
    else if (k === 'value') el.value = v;
    else if (k === 'checked') el.checked = !!v;
    else el.setAttribute(k, v === true ? '' : v);
  }
  for (const kid of kids.flat()) {
    if (kid == null || kid === false) continue;
    el.appendChild(typeof kid === 'object' ? kid : document.createTextNode(String(kid)));
  }
  return el;
}

function ltr(text) { return h('bdi', { dir: 'ltr' }, text); }

function call(name, ...args) {
  const api = state.api;
  if (!api || typeof api[name] !== 'function') return Promise.reject(new Error('api:' + name));
  return Promise.resolve(api[name](...args));
}

function locale() { return state.settings.language === 'ar' ? 'ar-EG' : 'en-GB'; }

function fmtDate(iso) {
  if (!iso) return '';
  const d = new Date(iso);
  if (isNaN(d)) return String(iso);
  return d.toLocaleString(locale(), { dateStyle: 'medium', timeStyle: 'short' });
}

function fmtShort(iso) {
  const d = new Date(iso);
  if (isNaN(d)) return '';
  return d.toLocaleString(locale(), { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });
}

function fmtNum(n) { return Number(n || 0).toLocaleString(locale()); }

function toast(message) {
  const el = h('div', { class: 'toast', text: message });
  document.getElementById('toasts').appendChild(el);
  setTimeout(() => el.remove(), 3200);
}

/* ---- theme / language ---- */
function applyTheme() {
  const pref = state.settings.theme || 'system';
  const dark = pref === 'dark' ||
    (pref === 'system' && window.matchMedia && matchMedia('(prefers-color-scheme: dark)').matches);
  document.documentElement.dataset.resolved = dark ? 'dark' : 'light';
  document.documentElement.dataset.theme = pref;
}

function applyLanguage() {
  const ar = state.settings.language === 'ar';
  document.documentElement.lang = ar ? 'ar' : 'en';
  document.documentElement.dir = ar ? 'rtl' : 'ltr';
  document.title = t('app_name_full');
  document.querySelectorAll('[data-i18n]').forEach(el => { el.textContent = t(el.dataset.i18n); });
}

async function saveSettings(patch) {
  try { state.settings = await call('save_settings', patch); }
  catch (e) { state.settings = Object.assign({}, state.settings, patch); }
  applyTheme(); applyLanguage();
}

/* ---- severity helpers ---- */
const SEV = {
  CRITICAL: { cls: 'sev-critical', icon: 'error', key: 'sev_critical' },
  HIGH: { cls: 'sev-high', icon: 'warn', key: 'sev_high' },
  MEDIUM: { cls: 'sev-medium', icon: 'info', key: 'sev_medium' },
  LOW: { cls: 'sev-low', icon: 'check', key: 'sev_low' }
};

function sevPill(text) {
  const s = SEV[text] || SEV.LOW;
  return h('span', { class: 'sev ' + s.cls }, icon(s.icon, 14), t(s.key));
}

function bandPill(score) {
  const band = scoreBand(score);
  const map = { good: ['check', 'band_good'], warn: ['warn', 'band_fair'], bad: ['error', 'band_poor'] };
  return h('span', { class: 'pill ' + band }, icon(map[band][0], 14), t(map[band][1]));
}

/* ---- navigation ---- */
const NAV = [
  ['home', 'home', 'nav_home'], ['results', 'results', 'nav_results'],
  ['history', 'history', 'nav_history'], ['computers', 'computers', 'nav_computers'],
  ['settings', 'settings', 'nav_settings']
];

function renderNav() {
  const nav = document.getElementById('nav');
  nav.replaceChildren(...NAV.map(([route, ic, key]) => {
    const problems = route === 'results' && state.results ? currentSummary() : null;
    const count = problems ? (problems.critical + problems.high) : 0;
    const btn = h('button', {
      type: 'button', 'aria-current': state.route === route ? 'page' : null,
      onclick: () => go(route)
    }, icon(ic, 20), h('span', { class: 'label', text: t(key) }),
      count ? h('span', { class: 'badge', text: String(count) }) : null);
    return h('li', null, btn);
  }));
  const pill = document.getElementById('admin-pill');
  pill.className = 'pill ' + (state.app.is_admin ? 'good' : 'warn');
  pill.replaceChildren(icon(state.app.is_admin ? 'shield' : 'lock', 14),
    t(state.app.is_admin ? 'admin_yes' : 'admin_no'));
  document.getElementById('version').textContent = 'v' + (state.app.version || '');
}

function currentSummary() {
  const run = state.results && state.results.runs[state.current];
  return run && run.summary ? run.summary : null;
}

function go(route) {
  closeDrawer();
  state.route = route;
  renderNav();
  const view = document.getElementById('view');
  const builders = { home: viewHome, progress: viewProgress, results: viewResults,
    history: viewHistory, computers: viewComputers, settings: viewSettings };
  view.replaceChildren(builders[route]());
  document.getElementById('main').scrollTop = 0;
}

/* ---- drawer & modal ---- */
function openDrawer(content) {
  const d = document.getElementById('drawer');
  d.replaceChildren(...content);
  d.classList.add('open');
  d.setAttribute('aria-hidden', 'false');
  const closeBtn = d.querySelector('[data-close]');
  if (closeBtn) closeBtn.focus();
}

function closeDrawer() {
  const d = document.getElementById('drawer');
  d.classList.remove('open');
  d.setAttribute('aria-hidden', 'true');
}

function openModal(content) {
  const m = document.getElementById('modal');
  m.replaceChildren(h('div', { class: 'box', role: 'dialog', 'aria-modal': 'true' }, content));
  m.hidden = false;
  const first = m.querySelector('button, input');
  if (first) first.focus();
}

function closeModal() { document.getElementById('modal').hidden = true; }

document.addEventListener('keydown', e => {
  if (e.key === 'Escape') {
    if (!document.getElementById('modal').hidden) closeModal(); else closeDrawer();
  }
});

async function copyText(text) {
  try { await navigator.clipboard.writeText(text); }
  catch (e) {
    const ta = h('textarea', { value: text, style: 'position:fixed;opacity:0' });
    document.body.appendChild(ta); ta.select();
    try { document.execCommand('copy'); } catch (err) { /* ignore */ }
    ta.remove();
  }
  toast(t('copied'));
}

function openLink(url) {
  if (!/^https:\/\//i.test(url || '')) return;
  call('open_link', url).catch(() => window.open(url, '_blank', 'noopener'));
}

function pageHead(title, sub, actions) {
  return h('div', { class: 'page-head' },
    h('div', null, h('h1', { text: title }), sub ? h('p', { class: 'sub', text: sub }) : null),
    actions ? h('div', { class: 'row' }, actions) : null);
}
