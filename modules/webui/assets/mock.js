/* Sample data so the interface can be previewed in an ordinary browser.
   It is used only when the Windows bridge (pywebview) is not present. */
const demoApi = (function () {
  let settings = { language: 'en', theme: 'system', first_run_done: true, hidden: [], computers: ['192.168.1.20', '192.168.1.31'],
    username: '', domain: '', email: { smtp: '', from: '', to: '', user: '' }, webhook: '', hours: 24, logs: ['System', 'Application'], levels: [1, 2, 3] };
  const now = Date.now(), hour = 3600e3;
  const card = (id, source, name, sev, n, cause, steps, extra) => Object.assign({
    key: source.toLowerCase() + '|' + id, event_id: id, source, channel: 'System', level: 'Error', count: n,
    first_time: new Date(now - 20 * hour).toISOString(), last_time: new Date(now - 2 * hour).toISOString(), name, cause,
    known: true, severity: sev === 'CRITICAL' ? 95 : sev === 'HIGH' ? 75 : sev === 'MEDIUM' ? 50 : 20, severity_text: sev,
    solutions: steps, insights: [], error_codes: [], reference: '', verified: '', message: '', online: { status: 'skipped', url: 'https://learn.microsoft.com/search/?terms=Event+' + id } }, extra || {});
  const cards = [
    card(41, 'Microsoft-Windows-Kernel-Power', 'The system restarted without a clean shutdown', 'CRITICAL', 3,
      'Windows lost power or crashed and restarted before it could shut down normally.',
      ['Check the power supply, UPS and cables.', 'Look for a crash dump in C:\\Windows\\Minidump.', 'Run Windows Memory Diagnostic.'],
      { verified: '2026-11-28', online: { status: 'found', title: 'Event ID 41 - Kernel-Power', url: 'https://learn.microsoft.com/windows-hardware/drivers/debugger/event-41', confidence: 'high', summary: 'Explains the unexpected restart event and how to read the BugcheckCode.' } }),
    card(7034, 'Service Control Manager', 'A service crashed unexpectedly', 'HIGH', 12,
      'A Windows service stopped without being asked to.', ['Open Services and find the service named in the event.', 'Set recovery to restart the service.', 'Update the program that owns the service.'],
      { insights: ['Service: Print Spooler', 'It crashed 12 times in this period.'] }),
    card(55, 'Ntfs', 'The file system found damage on a disk', 'HIGH', 2,
      'NTFS found corruption in the file system structure of a volume.', ['Back up important files now.', 'Run chkdsk /f on the drive.', 'Check the disk with its SMART status.'],
      { error_codes: [{ code: '0xC0000102', description: 'File corruption', recommendation: 'Run chkdsk.' }] }),
    card(10016, 'Microsoft-Windows-DistributedCOM', 'A program was refused permission to start a component', 'LOW', 48,
      'A COM permission setting does not allow a service account to activate a component. This is very common and usually harmless.',
      ['Leave it unless a program actually fails.', 'Do not change DCOM permissions on a guess.'], { level: 'Warning', verified: '2026-11-28' }),
    card(1000, 'Application Error', 'An application crashed', 'MEDIUM', 5, 'A program stopped working and was closed by Windows.',
      ['Update the program.', 'Repair or reinstall it.'], { channel: 'Application' }),
    card(4625, 'Microsoft-Windows-Security-Auditing', 'Someone failed to sign in', 'MEDIUM', 27, 'Repeated failed sign-ins can mean a wrong saved password or a password-guessing attempt.',
      ['Check the source address.', 'Lock the account if the source is unknown.'], { channel: 'Security' })
  ];
  const buckets = Array.from({ length: 24 }, (_, i) => ({ critical: i === 9 ? 2 : 0, error: [1, 0, 2, 0, 0, 3, 1, 4, 2, 6, 3, 1, 0, 2, 5, 1, 0, 0, 2, 3, 1, 0, 1, 2][i], warning: [3, 4, 2, 5, 3, 6, 4, 8, 6, 9, 7, 5, 4, 3, 6, 5, 3, 2, 4, 5, 3, 2, 3, 4][i] }));
  const ui = { cards, problem_count: cards.length, levels: { critical: 3, error: 49, warning: 96 }, severities: { critical: 3, high: 14, medium: 32, low: 99 },
    timeline: { start: new Date(now - 24 * hour).toISOString(), end: new Date(now).toISOString(), buckets },
    top_sources: [], deductions: [{ label: 'Kernel-Power (Event 41) x3', penalty: 18 }],
    recommendations: ['Check the power supply and UPS first: three unexpected restarts happened.', 'Back up the disk that reported NTFS damage.'],
    findings: ['The Print Spooler crashed repeatedly; this often follows a faulty printer driver.'],
    trends: { message: 'Worse than the previous run: 2 new problems.', new: 2, increased: 1, decreased: 0, resolved: 0 },
    security: { events: 31, failed_logons: 27, top_failed_accounts: [['administrator', 19], ['guest', 8]], top_failed_sources: [['203.0.113.44', 22], ['(unknown)', 5]],
      lockouts: 1, locked_accounts: [['salah', 1]], account_changes: 2, group_changes: 0, log_cleared: 0, audit_policy_changes: 0, persistence: 0 },
    reboots: [{ time: new Date(now - 11 * hour).toISOString(), conclusion: 'Power loss or hard hang (no software cause recorded)', confidence: 'medium',
      evidence: ['No stop code, no crash report and no power-button press.'], advice: 'Check the power supply, UPS/mains and cables first, then temperatures and RAM.', events: [41, 6008], pattern: '3 unexpected restarts in this period, 3 with no software cause. Repeated restarts deserve hardware checks.' }] };
  const summary = (computer, score) => ({ computer, restarts: 1, logs: ['System', 'Application'], health_score: score, event_count: 148, critical: 3, high: 14,
    medium: 32, low: 99, findings: [], report_dir: 'C:\\Reports', start_time: new Date(now - 24 * hour).toISOString(), end_time: new Date(now).toISOString(), ui });
  const history = [['local', 54], ['local', 61], ['local', 47], ['local', 66], ['192.168.1.20', 82], ['192.168.1.31', 58]].map((r, i) => ({
    id: '20261120-08000' + i + '-000000', time: new Date(now - (6 - i) * 24 * hour).toISOString(), computer: r[0], health_score: r[1], event_count: 100 + i * 9,
    critical: i % 3, high: 4 + i, problems: 8 + i, logs: ['System'], report_dir: 'C:\\Reports' })).reverse();
  let started = 0, cancelled = false;
  const api = {
    get_state: () => ({ version: '2.5.0', settings, is_admin: false, platform: 'win32', history,
      computers: settings.computers.map(a => ({ address: a, last: history.find(r => r.computer === a) || null })), local_last: history.find(r => r.computer === 'local'), running: false }),
    save_settings: p => { settings = Object.assign({}, settings, p); return settings; },
    check_update: () => ({ current: '2.5.0', latest: '2.5.0', newer: false, url: '' }),
    start_analysis: raw => { started = Date.now(); cancelled = false; api._raw = raw; return { ok: true }; },
    get_progress: () => {
      const s = (Date.now() - started) / 1000;
      if (cancelled) return { state: 'cancelled', percent: 0, stage: '', events_seen: 0, log: [], result: null };
      const stage = s < 1.2 ? 'collecting' : s < 2.4 ? 'searching' : s < 3.4 ? 'analyzing' : 'reporting';
      if (s > 4.2) {
        const remote = api._raw && api._raw.source === 'remote';
        const runs = remote ? settings.computers.map((c, i) => ({ computer: c, summary: summary(c, [82, 58][i % 2]), error: null })) : [{ computer: 'local', summary: summary('local', 54), error: null }];
        return { state: 'done', percent: 100, stage: 'reporting', events_seen: 148, log: [], result: { state: 'success', runs, alerts: [] } };
      }
      return { state: 'running', stage, percent: Math.min(94, s * 22), events_seen: Math.floor(s * 36), log: ['Time range (UTC): …', 'Logs: System, Application', 'Searching Microsoft Learn for event explanations...'] };
    },
    cancel: () => { cancelled = true; return { ok: true }; },
    pick_file: () => 'C:\\Logs\\server-system.evtx', set_secret: () => ({ ok: true }),
    get_run: () => summary('local', 54), compare_runs: () => ({ score_change: 8, events_change: -12,
      new: [{ key: 'a', event_id: 7034, source: 'Service Control Manager', name: 'A service crashed unexpectedly', count: 12 }], resolved: [{ key: 'b', event_id: 1000, source: 'Application Error', name: 'An application crashed', count: 5 }],
      worse: [], better: [{ key: 'c', event_id: 10016, source: 'DCOM', name: 'COM permission refused', count: 20 }] }),
    test_connection: raw => ({ ok: !!raw.password, message: raw.password ? 'Connected to ' + raw.computer + '.' : 'Enter the computer IP, username and password.' }),
    add_explanation: raw => ({ ok: /^\d+$/.test(raw.event_id) && !!raw.name && !!raw.cause && !!raw.solutions, error: 'Fill in the name, the cause and at least one step.' }),
    schedule_scan: () => ({ ok: false, message: 'Task Scheduler is only available on Windows.', command: 'schtasks /Create /TN "Windows Event Analyzer scan" …' }),
    open_report: () => ({ ok: true }), open_link: url => { window.open(url, '_blank', 'noopener'); return { ok: true }; },
    relaunch_as_admin: () => ({ ok: false, error: 'Only available on Windows.' }), support_info: () => ({})
  };
  return api;
})();
