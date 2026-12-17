(function () {
  const site = location.origin + location.pathname.replace(/\/(index\.html)?$/, '');
  document.querySelectorAll('[data-site]').forEach(el => { el.textContent = site; });
  const project = 'https://github.com/' + location.hostname.split('.')[0] + '/' + location.pathname.split('/')[1];
  document.getElementById('project').href = project;
  const el = (tag, attrs, ...children) => {
    const node = document.createElement(tag);
    Object.entries(attrs || {}).forEach(([k, v]) => { if (k === 'class') node.className = v; else node.setAttribute(k, v); });
    children.flat().forEach(child => node.append(child && child.nodeType ? child : document.createTextNode(child ?? '')));
    return node;
  };
  const ago = iso => {
    if (!iso) return 'never';
    const hours = (Date.now() - Date.parse(iso)) / 36e5;
    return hours < 1 ? Math.max(1, Math.round(hours * 60)) + ' min ago' : hours < 48 ? Math.round(hours) + ' h ago' : Math.round(hours / 24) + ' days ago';
  };
  const state = (cls, text, href) => el('span', { class: cls }, el('span', { class: 'dot' }), href ? el('a', { href }, text) : text);
  fetch('status.json', { cache: 'no-store' }).then(r => r.json()).then(s => {
    const names = { enhanced: ['Enhanced', 'Default. Upstream plus tested DCT enhancements.'],
      original: ['Original', 'Unmodified upstream packages, signature-verified and mirrored.'],
      experimental: ['Experimental', 'Opt-in builds that have not finished production testing.'] };
    const cards = document.getElementById('channels');
    Object.entries(names).forEach(([key, [title, text]]) => {
      const pkg = (s.channels[key] || {})['proxmox-betterdockers'];
      cards.append(el('div', { class: 'card' }, el('h3', {}, title), el('div', { class: 'version' }, pkg || '—'), el('p', {}, text)));
    });
    const sync = s.last_sync, test = s.last_integration_test, attempt = s.last_integration_test_attempt;
    const syncAge = sync ? (Date.now() - Date.parse(sync.time)) / 36e5 : Infinity;
    const rows = [
      ['Latest upstream release', state('ok', (s.upstream_latest || '—') + (s.upstream_latest_prerelease ? ' (prerelease upstream)' : ''))],
      ['Integrated into Enhanced', state(s.integrated_upstream === s.upstream_latest ? 'ok' : 'warn', s.integrated_upstream || '—')],
      ['Last upstream sync', state(syncAge < 6 ? 'ok' : 'bad', sync ? ago(sync.time) : 'never', sync && sync.url)],
      ['Last passing integration test', state(test ? 'ok' : 'warn', test ? ago(test.time) : 'none yet', test && test.url)],
      ['Latest integration test', state(!attempt ? 'warn' : attempt.conclusion === 'success' ? 'ok' : 'bad', attempt ? attempt.conclusion + ', ' + ago(attempt.time) : '—', attempt && attempt.url)],
      ['Supported Proxmox VE', (s.supported_pve || []).join(', ') || '—'],
      ['Repository', state('ok', 'signed and served (this page is generated with it)')],
      ['Awaiting compatibility fixes', (s.awaiting_fixes || []).length ? el('span', {}, s.awaiting_fixes.map(i => el('a', { href: i.url }, i.title + ' '))) : state('ok', 'none')],
    ];
    const dl = document.getElementById('automation');
    rows.forEach(([k, v]) => dl.append(el('dt', {}, k), el('dd', {}, v)));
    document.getElementById('generated').textContent = 'Generated ' + ago(s.generated) + ' from CI results (' + s.generated + ').';
    const list = document.getElementById('releases');
    (s.releases || []).slice(0, 10).forEach(r => list.append(el('li', {}, el('a', { class: 'tag', href: project + '/releases/tag/' + encodeURIComponent(r.tag) }, r.tag),
      el('span', { class: 'badge' }, r.channel + (r.published ? ' · ' + r.published.slice(0, 10) : '')))));
  }).catch(error => { document.getElementById('automation').textContent = 'Status unavailable: ' + error; });
})();
