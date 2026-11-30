/* Start-up: find the Windows bridge (or fall back to demo data), then draw. */
function bridgeReady(ms) {
  return new Promise(resolve => {
    if (window.pywebview && window.pywebview.api) return resolve(true);
    const done = ok => { window.removeEventListener('pywebviewready', onReady); resolve(ok); };
    const onReady = () => done(true);
    window.addEventListener('pywebviewready', onReady);
    setTimeout(() => done(!!(window.pywebview && window.pywebview.api)), ms);
  });
}

async function boot() {
  const params = new URLSearchParams(location.search);
  const live = await bridgeReady(params.has('demo') ? 0 : 1800);
  state.api = live ? window.pywebview.api : demoApi;
  state.demo = !live;
  state.app = await call('get_state');
  state.settings = state.app.settings;
  if (params.get('lang')) state.settings.language = params.get('lang');
  if (params.get('theme')) state.settings.theme = params.get('theme');
  if (state.app.initial_file) { state.options.source = 'file'; state.options.file = state.app.initial_file; }
  applyTheme(); applyLanguage();
  if (window.matchMedia) matchMedia('(prefers-color-scheme: dark)').addEventListener('change', applyTheme);
  const banner = document.getElementById('demo-banner');
  if (state.demo) { banner.hidden = false; banner.textContent = 'Demo mode: sample data, nothing is being scanned.'; }
  renderNav();
  go(params.get('screen') || 'home');
  if (!state.settings.first_run_done) showFirstRun(false);
  window.__ready = true;
}

boot().catch(e => {
  document.getElementById('view').textContent = 'Could not start the interface: ' + e;
});
