/* SAFI Business Manager - Mobile App (English only) */
(() => {
  'use strict';

  const ICONS = {
    home: '<path d="M3 10.5 12 3l9 7.5V20a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1Z"/>',
    numbers: '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M7 9h2m4 0h2m4 0h.01M7 13h2m4 0h2m4 0h.01M7 16h6"/>',
    otp: '<path d="M4 5h16a1 1 0 0 1 1 1v10a1 1 0 0 1-1 1H8l-4 3V6a1 1 0 0 1 1-1Z"/><path d="M8 10h.01M12 10h.01M16 10h.01"/>',
    history: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    user: '<circle cx="12" cy="8" r="4"/><path d="M4 21c0-4 3.6-7 8-7s8 3 8 7"/>',
    users: '<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20c0-3.3 2.9-5.8 6.5-5.8s6.5 2.5 6.5 5.8"/><path d="M16 5.2a3.5 3.5 0 0 1 0 6.6M17.5 14.5c2.4.6 4 2.6 4 5.5"/>',
    box: '<path d="M3 7.5 12 3l9 4.5v9L12 21l-9-4.5Z"/><path d="M3 7.5 12 12l9-4.5M12 12v9"/>',
    settings: '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.6 1.6 0 0 0 .3 1.8l.1.1-2 2-.1-.1a1.6 1.6 0 0 0-1.8-.3 1.6 1.6 0 0 0-1 1.5V21h-2.8v-.1a1.6 1.6 0 0 0-1-1.5 1.6 1.6 0 0 0-1.8.3l-.1.1-2-2 .1-.1a1.6 1.6 0 0 0 .3-1.8 1.6 1.6 0 0 0-1.5-1H3v-2.8h.1a1.6 1.6 0 0 0 1.5-1 1.6 1.6 0 0 0-.3-1.8l-.1-.1 2-2 .1.1a1.6 1.6 0 0 0 1.8.3H9a1.6 1.6 0 0 0 1-1.5V3h2.8v.1a1.6 1.6 0 0 0 1 1.5 1.6 1.6 0 0 0 1.8-.3l.1-.1 2 2-.1.1a1.6 1.6 0 0 0-.3 1.8V9a1.6 1.6 0 0 0 1.5 1H21v2.8h-.1a1.6 1.6 0 0 0-1.5 1Z"/>',
    search: '<circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/>',
    copy: '<rect x="9" y="9" width="12" height="12" rx="2"/><path d="M5 15H4a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1h10a1 1 0 0 1 1 1v1"/>',
    check: '<path d="m5 13 4 4L19 7"/>',
    plus: '<path d="M12 5v14M5 12h14"/>',
    arrow: '<path d="M5 12h14m-6-6 6 6-6 6"/>',
    shield: '<path d="M12 3 4 6v6c0 5 3.4 8.4 8 10 4.6-1.6 8-5 8-10V6Z"/><path d="m9 12 2 2 4-4"/>',
    alert: '<path d="M12 3 2 20h20L12 3Z"/><path d="M12 9v5m0 3h.01"/>',
    download: '<path d="M12 3v12m-4-4 4 4 4-4M4 19h16"/>',
    upload: '<path d="M12 17V5m-4 4 4-4 4 4M4 19h16"/>',
    link: '<path d="M10 13a5 5 0 0 0 7.5.5l2-2a5 5 0 0 0-7-7l-1 1"/><path d="M14 11a5 5 0 0 0-7.5-.5l-2 2a5 5 0 0 0 7 7l1-1"/>',
    refresh: '<path d="M20 11a8 8 0 1 0-2 6.3M20 4v7h-7"/>',
    inbox: '<path d="M4 4h16v11h-5l-2 3-2-3H4Z"/>',
    close: '<path d="M6 6l12 12M18 6 6 18"/>',
    trash: '<path d="M4 7h16M9 7V4h6v3m-8 0 1 13h8l1-13"/>'
  };
  const ic = (name, size = 20) =>
    `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" width="${size}" height="${size}" aria-hidden="true">${ICONS[name] || ''}</svg>`;

  const CLIENT_TABS = [
    { id: 'home', label: 'Home', icon: 'home' },
    { id: 'numbers', label: 'Numbers', icon: 'numbers' },
    { id: 'otps', label: 'OTP Inbox', icon: 'otp' },
    { id: 'history', label: 'History', icon: 'history' },
    { id: 'account', label: 'Account', icon: 'user' }
  ];
  const ADMIN_TABS = [
    { id: 'dashboard', label: 'Dashboard', icon: 'home' },
    { id: 'clients', label: 'Clients', icon: 'users' },
    { id: 'inventory', label: 'Inventory', icon: 'box' },
    { id: 'otps', label: 'All OTPs', icon: 'otp' },
    { id: 'settings', label: 'Settings', icon: 'settings' }
  ];

  const state = {
    token: localStorage.getItem('safi_token') || '',
    user: null,
    tab: 'home',
    authMode: 'login',
    theme: localStorage.getItem('safi_theme') || 'dark',
    sse: null,
    sseConnected: false,
    otps: [],
    lastHtml: '',
    newOtpIds: new Set(),
    overview: null,
    dashboard: null,
    users: [],
    ranges: [],
    pool: [],
    inventory: null,
    history: [],
    apk: null,
    filters: { clientStatus: 'all', clientQ: '', poolQ: '', otpQ: '', adminOtpUser: '', rangeChip: '' }
  };

  const $ = (sel) => document.querySelector(sel);
  const esc = (v) => String(v ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const fmtBytes = (b) => b >= 1048576 ? `${(b / 1048576).toFixed(2)} MB` : `${Math.max(1, Math.round(b / 1024))} KB`;
  const fmtDate = (iso) => {
    if (!iso) return '—';
    const d = new Date(iso.endsWith('Z') ? iso : iso + 'Z');
    return isNaN(d) ? '—' : d.toLocaleString(undefined, { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' });
  };
  const relTime = (iso) => {
    if (!iso) return '—';
    const diff = Math.max(0, Date.now() - new Date(iso).getTime());
    const sec = Math.floor(diff / 1000);
    if (sec < 45) return 'just now';
    if (sec < 3600) return `${Math.floor(sec / 60)}m ago`;
    if (sec < 86400) return `${Math.floor(sec / 3600)}h ago`;
    return `${Math.floor(sec / 86400)}d ago`;
  };
  const isAdmin = () => state.user?.role === 'admin';

  function toast(message, type = 'info') {
    const stack = $('#toast-stack');
    const el = document.createElement('div');
    el.className = `toast ${type}`;
    el.innerHTML = `${ic(type === 'error' ? 'alert' : 'check', 17)}<span>${esc(message)}</span>`;
    stack.appendChild(el);
    setTimeout(() => el.remove(), 3600);
  }

  async function api(path, options = {}) {
    const headers = { ...(options.headers || {}) };
    if (state.token) headers.Authorization = `Bearer ${state.token}`;
    if (options.body && !(options.body instanceof FormData)) headers['Content-Type'] = 'application/json';
    let resp;
    try {
      resp = await fetch(path, { ...options, headers, body: options.body && !(options.body instanceof FormData) ? JSON.stringify(options.body) : options.body });
    } catch {
      throw new Error('Cannot reach the server. Check your connection.');
    }
    const data = await resp.json().catch(() => ({}));
    if (!resp.ok) {
      if (resp.status === 401 && state.token) {
        clearSession();
        showAuth();
      }
      throw new Error(data.detail || `Request failed (${resp.status})`);
    }
    return data;
  }

  function setTheme(theme) {
    state.theme = theme;
    document.documentElement.dataset.theme = theme;
    localStorage.setItem('safi_theme', theme);
    const meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.content = theme === 'dark' ? '#0b1020' : '#f2f5fb';
  }

  function clearSession() {
    state.token = '';
    state.user = null;
    state.otps = [];
    state.newOtpIds.clear();
    localStorage.removeItem('safi_token');
    disconnectSSE();
  }

  function showAuth() {
    $('#auth-view').hidden = false;
    $('#main-view').hidden = true;
    setAuthMode('login');
    $('#auth-password').value = '';
    $('#auth-error').hidden = true;
  }

  function showMain() {
    $('#auth-view').hidden = true;
    $('#main-view').hidden = false;
    $('#topbar-role').textContent = isAdmin() ? 'Admin Console' : 'Client Workspace';
    $('#avatar-initial').textContent = (state.user.username[0] || 'S').toUpperCase();
    const valid = (isAdmin() ? ADMIN_TABS : CLIENT_TABS).map(t => t.id);
    state.tab = valid.includes(state.tab) ? state.tab : (isAdmin() ? 'dashboard' : 'home');
    state.lastHtml = '';
    renderNav();
    render();
    connectSSE();
  }

  /* ---------- Authentication ---------- */
  function setAuthMode(mode) {
    state.authMode = mode;
    $('#tab-login').classList.toggle('active', mode === 'login');
    $('#tab-signup').classList.toggle('active', mode === 'signup');
    $('#tab-login').setAttribute('aria-selected', String(mode === 'login'));
    $('#tab-signup').setAttribute('aria-selected', String(mode === 'signup'));
    $('#auth-submit').textContent = mode === 'login' ? 'Sign In' : 'Create Account';
    $('#auth-password').autocomplete = mode === 'login' ? 'current-password' : 'new-password';
    $('#auth-note').textContent = mode === 'login'
      ? 'New accounts require admin approval before access.'
      : 'Your account starts as pending and becomes active after admin approval.';
    $('#auth-error').hidden = true;
  }

  async function submitAuth(e) {
    e.preventDefault();
    const err = $('#auth-error');
    err.hidden = true;
    const username = $('#auth-username').value.trim();
    const password = $('#auth-password').value;
    const btn = $('#auth-submit');
    btn.disabled = true;
    try {
      if (state.authMode === 'signup') {
        const res = await api('/api/auth/signup', { method: 'POST', body: { username, password } });
        toast(res.message, 'success');
        setAuthMode('login');
        $('#auth-username').value = username;
        $('#auth-password').value = '';
        return;
      }
      const res = await api('/api/auth/login', { method: 'POST', body: { username, password } });
      state.token = res.access_token;
      state.user = res.user;
      localStorage.setItem('safi_token', state.token);
      $('#auth-password').value = '';
      await loadInitial();
      showMain();
    } catch (error) {
      err.textContent = error.message;
      err.hidden = false;
    } finally {
      btn.disabled = false;
    }
  }

  async function loadInitial() {
    try {
      const me = await api('/api/auth/me');
      state.user = me.user;
      state.apk = me.apk;
      const first = isAdmin() ? loadOtps() : loadClientOverview();
      await first;
    } catch (e) {
      toast(e.message, 'error');
    }
  }

  /* ---------- SSE ---------- */
  function setLive(connected) {
    state.sseConnected = connected;
    const pill = $('#live-pill');
    pill.classList.toggle('offline', !connected);
    $('#live-label').textContent = connected ? 'Live' : 'Reconnecting';
  }

  function disconnectSSE() {
    if (state.sse) { state.sse.close(); state.sse = null; }
    setLive(false);
  }

  function connectSSE() {
    if (!state.token) return;
    disconnectSSE();
    const url = `/api/otps/stream?token=${encodeURIComponent(state.token)}`;
    const es = new EventSource(url);
    state.sse = es;
    es.addEventListener('connected', () => {
      setLive(true);
      refreshCurrent();
    });
    es.addEventListener('otp', (event) => {
      setLive(true);
      let otp;
      try { otp = JSON.parse(event.data); } catch { return; }
      if (!state.otps.some(o => o.id === otp.id)) {
        state.otps.unshift(otp);
        state.newOtpIds.add(otp.id);
      }
      updateNavBadge();
      if (state.tab === 'otps') {
        if (state.filters.otpQ || state.filters.adminOtpUser) renderOtpList();
        else prependOtp(otp);
      }
      if (state.tab === 'home' || state.tab === 'dashboard') refreshCurrent();
    });
    es.onerror = () => setLive(false);
  }

  function updateNavBadge() {
    const count = state.newOtpIds.size;
    const btn = document.querySelector('.nav-item[data-tab="otps"] .nav-badge');
    if (!btn) return;
    if (count > 0) { btn.textContent = count > 99 ? '99+' : count; btn.hidden = false; }
    else btn.hidden = true;
  }

  /* ---------- Data loaders ---------- */
  async function loadClientOverview() {
    state.overview = await api('/api/client/overview');
    state.apk = state.overview.apk;
    if (!state.otps.length) await loadOtps();
  }
  async function loadOtps(q = '') {
    const path = isAdmin()
      ? `/api/admin/otps?limit=150${q ? '&q=' + encodeURIComponent(q) : ''}${state.filters.adminOtpUser ? '&user_id=' + state.filters.adminOtpUser : ''}`
      : `/api/client/otps?limit=150${q ? '&q=' + encodeURIComponent(q) : ''}`;
    const res = await api(path);
    state.otps = res.otps;
  }
  async function loadDashboard() {
    state.dashboard = await api('/api/admin/dashboard');
    state.apk = state.dashboard.apk;
    if (!state.otps.length) await loadOtps();
  }
  async function loadUsers() {
    const q = state.filters.clientQ;
    const res = await api(`/api/admin/users?${state.filters.clientStatus !== 'all' ? 'status=' + state.filters.clientStatus : ''}${q ? '&q=' + encodeURIComponent(q) : ''}`);
    state.users = res.users;
    state.globalLimit = res.global_daily_limit;
  }
  async function loadInventoryData() {
    const [ranges, pool, inventory] = await Promise.all([
      api('/api/admin/ranges'),
      api(`/api/admin/numbers?limit=200${state.filters.poolQ ? '&q=' + encodeURIComponent(state.filters.poolQ) : ''}`),
      api('/api/admin/inventory')
    ]);
    state.ranges = ranges.ranges;
    state.pool = pool.numbers;
    state.inventory = inventory;
  }
  async function loadHistory() {
    state.history = (await api('/api/client/history?limit=150')).history;
  }

  async function refreshCurrent() {
    if (!state.user) return;
    try {
      switch (state.tab) {
        case 'home': await loadClientOverview(); break;
        case 'numbers': await loadClientOverview(); break;
        case 'otps':
          if (isAdmin()) await Promise.all([loadOtps(state.filters.otpQ), loadUsers()]);
          else await loadOtps(state.filters.otpQ);
          break;
        case 'history': await loadHistory(); break;
        case 'account': await api('/api/auth/me'); break;
        case 'dashboard': await loadDashboard(); break;
        case 'clients': await loadUsers(); break;
        case 'inventory': await loadInventoryData(); break;
        case 'settings': state.dashboard = await api('/api/admin/dashboard'); break;
      }
      render();
    } catch (e) {
      if (state.user) toast(e.message, 'error');
    }
  }

  /* ---------- Navigation & Render ---------- */
  function renderNav() {
    const tabs = isAdmin() ? ADMIN_TABS : CLIENT_TABS;
    $('#bottom-nav').innerHTML = `<div class="bottom-nav-inner">${tabs.map(t => `
      <button class="nav-item ${state.tab === t.id ? 'active' : ''}" data-tab="${t.id}" type="button" aria-current="${state.tab === t.id ? 'page' : 'false'}">
        ${ic(t.icon)}<span>${t.label}</span>
        ${t.id === 'otps' ? '<span class="nav-badge" hidden>0</span>' : ''}
      </button>`).join('')}</div>`;
    updateNavBadge();
    $('#bottom-nav').querySelectorAll('.nav-item').forEach(b => b.addEventListener('click', () => {
      state.tab = b.dataset.tab;
      state.lastHtml = '';
      state.newOtpIds.clear();
      updateNavBadge();
      renderNav();
      render();
    }));
  }

  function pageHead(title, sub, action = '') {
    return `<div class="page-head"><div><h1 class="page-title">${title}</h1><p class="page-sub">${sub}</p></div><div class="row">${action}</div></div>`;
  }
  function emptyState(text, icon = 'inbox') {
    return `<div class="empty">${ic(icon, 32)}<div>${esc(text)}</div></div>`;
  }
  const statusBadge = (s) => `<span class="badge ${s === 'approved' || s === 'unassigned' ? 'success' : s === 'pending' ? 'warn' : s === 'suspended' || s === 'rejected' ? 'danger' : 'accent'}">${esc(s)}</span>`;

  function render(force = false) {
    if (!state.user) return;
    const views = {
      home: renderHome, numbers: renderNumbers, otps: renderOtps, history: renderHistory, account: renderAccount,
      dashboard: renderDashboard, clients: renderClients, inventory: renderInventory, settings: renderSettings
    };
    const fn = views[state.tab] || renderHome;
    const html = fn();
    if (html === state.lastHtml && !force) return; // no DOM churn on periodic refresh
    state.lastHtml = html;
    const activeId = document.activeElement?.id;
    const scrollY = window.scrollY;
    $('#content').innerHTML = html;
    if (activeId) document.getElementById(activeId)?.focus({ preventScroll: true });
    if (Math.abs(window.scrollY - scrollY) > 1) window.scrollTo(0, scrollY);
    bindViewEvents();
  }

  /* ---------- Client: Home ---------- */
  function renderHome() {
    const o = state.overview;
    if (!o) return `<div class="stack">${skeletonCards()}</div>`;
    const u = state.user;
    const limits = o.ranges.map(r => {
      const pct = Math.min(100, Math.round((r.used_24h / Math.max(1, r.limit)) * 100));
      return `<div class="item"><div class="item-main">
        <div class="row-between"><div class="item-title">+${esc(r.prefix)}${r.sub_prefix ? ' / ' + esc(r.sub_prefix) : ''} <span class="small muted">${esc(r.name || '')}</span></div><span class="small mono">${r.used_24h}/${r.limit}</span></div>
        <div class="progress ${pct >= 100 ? 'danger' : pct >= 70 ? 'warn' : ''}" style="margin-top:8px"><span style="width:${pct}%"></span></div>
        <div class="small muted" style="margin-top:5px">${r.available} available &middot; ${Math.max(0, r.remaining_24h)} left in 24h</div>
      </div><button class="btn btn-primary btn-sm" data-action="assign-range" data-range="${r.id}">${ic('plus', 15)} Assign</button></div>`;
    }).join('');

    return pageHead(`Welcome, ${esc(u.username)}`, 'Your live allocation and verification overview',
      `<button class="btn btn-primary btn-sm" data-action="assign-modal">${ic('plus', 15)} Assign Number</button>`)
      + `
      <div class="callout ${u.panel_link_status === 'pending' ? 'warn' : ''}" style="margin-bottom:14px">
        ${ic(u.panel_link_status === 'pending' ? 'alert' : 'shield')}
        <div class="grow"><strong>${u.panel_link_status === 'pending' ? 'Panel link pending approval' : 'Account Active'}</strong>
        <div class="small">${u.panel_username
          ? `Linked Lamix panel: <strong>${esc(u.panel_username)}</strong>`
          : u.panel_link_status === 'pending'
            ? `Requested panel: <strong>${esc(u.requested_panel_username || '')}</strong> &middot; Waiting for admin decision`
            : 'Link your Lamix panel username in Account to receive OTPs.'}</div></div>
      </div>
      <div class="grid grid-4">
        ${kpi('Assigned', o.my_numbers.length, 'Your active numbers', 'numbers', 'green')}
        ${kpi('Pool Available', o.ranges.reduce((a, r) => a + r.available, 0), 'Across active ranges', 'box', '')}
        ${kpi('24h Usage', o.used_24h, `Limit ${o.daily_limit_quota} / range`, 'refresh', o.used_24h >= o.daily_limit_quota ? 'red' : 'amber')}
        ${kpi('My OTPs', o.otp_count, 'Private inbox', 'otp', 'cyan')}
      </div>
      <div class="section-head"><h2 class="section-title">Quick Actions</h2></div>
      <div class="grid grid-3">
        <button class="btn btn-secondary" data-action="assign-modal">${ic('plus', 16)} Assign</button>
        <button class="btn btn-secondary" data-tab-go="otps">${ic('otp', 16)} OTP Inbox</button>
        <button class="btn btn-secondary" data-tab-go="account">${ic('link', 16)} Panel Link</button>
      </div>
      <div class="section-head"><h2 class="section-title">Active Ranges &amp; 24h Limits</h2><span class="small muted">${o.ranges.length} ranges</span></div>
      <div class="list">${limits || emptyState('No active ranges yet.')}</div>`;
  }
  function kpi(label, value, foot, icon, tone = '') {
    return `<div class="card kpi"><div class="kpi-icon ${tone}">${ic(icon, 18)}</div><div class="kpi-label">${esc(label)}</div><div class="kpi-value">${esc(value)}</div><div class="kpi-foot">${esc(foot)}</div></div>`;
  }
  function skeletonCards() {
    return `<div class="grid grid-4">${[1,2,3,4].map(() => '<div class="card"><div class="skeleton" style="width:60%"></div><div class="skeleton" style="width:40%;height:28px;margin-top:12px"></div></div>').join('')}</div>`;
  }

  /* ---------- Client: Numbers ---------- */
  function renderNumbers() {
    const o = state.overview;
    if (!o) return `<div class="stack">${skeletonCards()}</div>`;
    const selected = state.filters.rangeChip;
    const ranges = [{ id: '', prefix: 'All', name: '', available: o.ranges.reduce((a, r) => a + r.available, 0) }, ...o.ranges];
    const chips = ranges.map(r => `<button class="chip ${String(selected) === String(r.id) ? 'active' : ''}" data-range-chip="${r.id}">${r.id === '' ? 'All' : '+' + esc(r.prefix) + (r.sub_prefix ? '/' + esc(r.sub_prefix) : '')}<small>${r.available}</small></button>`).join('');

    const mine = o.my_numbers.filter(n => !selected || String(n.range_id) === String(selected));
    const mineHtml = mine.length ? mine.map(n => `<div class="item">
      <div class="item-main"><div class="item-title mono">+${esc(n.number)}</div>
      <div class="item-sub">${esc(n.range_name || '+' + n.prefix)} &middot; Assigned ${relTime(n.assigned_at)}</div></div>
      <div class="item-actions"><button class="btn btn-danger btn-sm" data-action="return-number" data-number="${esc(n.number)}">Return</button></div>
    </div>`).join('') : emptyState('No numbers assigned in this range.');

    return pageHead('Numbers', 'Assign from active ranges or return your numbers',
      `<button class="btn btn-primary btn-sm" data-action="assign-modal">${ic('plus', 15)} New Assignment</button>`)
      + `<div class="chips">${chips}</div>
      <div class="section-head"><h2 class="section-title">My Assigned Numbers (${mine.length})</h2></div>
      <div class="list">${mineHtml}</div>
      <div class="callout" style="margin-top:16px">${ic('shield')}<div>Each range allows up to <strong>${o.daily_limit_quota} assignments per rolling 24 hours</strong>. Returning a number frees it immediately.</div></div>`;
  }

  /* ---------- OTP Inbox (Client & Admin) ---------- */
  function renderOtps() {
    const admin = isAdmin();
    const title = admin ? 'Live OTP Monitor' : 'My OTP Inbox';
    const sub = admin ? 'All client verification codes in real time' : 'Only your verification codes are visible here';
    const userOptions = admin
      ? `<select class="select" id="admin-otp-user" aria-label="Filter by client"><option value="">All clients</option>${state.users.length ? state.users.map(u => `<option value="${u.id}" ${String(state.filters.adminOtpUser) === String(u.id) ? 'selected' : ''}>${esc(u.username)}</option>`).join('') : ''}</select>`
      : '';
    return pageHead(title, sub,
      `<span class="live-pill ${state.sseConnected ? '' : 'offline'}"><span class="live-dot"></span>${state.sseConnected ? 'Streaming Live' : 'Connecting'}</span>`)
      + `<div class="toolbar"><label class="search">${ic('search')}<input id="otp-search" type="search" placeholder="Search messages, codes, numbers..." value="${esc(state.filters.otpQ)}" aria-label="Search OTPs" /></label>${userOptions}</div>
      <div id="otp-list">${renderOtpItems()}</div>`;
  }
  function renderOtpItem(o) {
    return `<div class="item otp-item ${state.newOtpIds.has(o.id) ? 'new' : ''}">
      <div class="item-main">
        <div class="row" style="gap:8px">
          ${o.code ? `<span class="otp-code">${esc(o.code)}</span>` : '<span class="badge">No code</span>'}
          ${o.username ? `<span class="badge accent">${esc(o.username)}</span>` : ''}
          ${o.service ? `<span class="badge">${esc(o.service)}</span>` : ''}
        </div>
        <div class="otp-msg">${esc(o.message)}</div>
        <div class="item-sub">${o.phone ? '+' + esc(o.phone) + ' &middot; ' : ''}${fmtDate(o.received_at)} (${relTime(o.received_at)})</div>
      </div>
      ${o.code ? `<div class="item-actions"><button class="btn btn-secondary btn-sm" data-action="copy-code" data-code="${esc(o.code)}" aria-label="Copy code">${ic('copy', 15)}</button></div>` : ''}
    </div>`;
  }
  function renderOtpItems() {
    if (!state.otps.length) return emptyState('No OTP messages yet. New codes appear here automatically.', 'otp');
    return `<div class="list">${state.otps.map(renderOtpItem).join('')}</div>`;
  }
  function renderOtpList() {
    const el = $('#otp-list');
    if (el) el.innerHTML = renderOtpItems();
  }
  function prependOtp(otp) {
    const list = $('#otp-list .list');
    if (!list) { renderOtpList(); return; }
    const wrap = document.createElement('div');
    wrap.innerHTML = renderOtpItem(otp);
    list.prepend(wrap.firstElementChild);
    while (list.children.length > 150) list.lastElementChild.remove();
  }

  /* ---------- Client: History ---------- */
  function renderHistory() {
    if (!state.history.length) return pageHead('Allocation History', 'Every assignment and return') + emptyState('No allocation activity yet.', 'history');
    const rows = state.history.map(a => `<div class="timeline-row">
      <span class="dot ${a.action === 'assign' ? '' : a.action === 'return' ? 'return' : 'revoke'}"></span>
      <div class="item-main"><div class="item-title mono">+${esc(a.number)}</div>
        <div class="item-sub">${esc(a.action.replace('_', ' '))} &middot; ${esc(a.range_name || a.prefix || '')} ${a.note ? '&middot; ' + esc(a.note) : ''}</div></div>
      <span class="small muted">${relTime(a.created_at)}</span>
    </div>`).join('');
    return pageHead('Allocation History', 'Complete record of assignments and returns')
      + `<div class="card"><div class="timeline">${rows}</div></div>`;
  }

  /* ---------- Client: Account ---------- */
  function renderAccount() {
    const u = state.user;
    const apk = state.apk || {};
    return pageHead('Account', 'Profile, panel link and app updates')
      + `<div class="card"><div class="row-between">
          <div><div class="item-title">${esc(u.username)}</div><div class="item-sub">Client account &middot; Member since ${fmtDate(u.created_at)}</div></div>
          ${statusBadge(u.status)}
        </div><div class="divider"></div>
        <div class="grid grid-2"><div><div class="kpi-label">Panel Username</div><div class="item-title" style="margin-top:4px">${u.panel_username ? esc(u.panel_username) : 'Not linked'}</div></div>
        <div><div class="kpi-label">Link Status</div><div style="margin-top:4px">${statusBadge(u.panel_link_status || 'none')}</div></div></div>
        ${u.panel_link_status === 'pending' ? `<div class="callout warn" style="margin-top:12px">${ic('alert')}<div>Requested <strong>${esc(u.requested_panel_username || '')}</strong> is linked to another account. Admin will approve or reject this conflict.</div></div>` : ''}
        <div class="row" style="margin-top:14px">
          <button class="btn btn-primary btn-sm" data-action="panel-link-modal">${ic('link', 15)} ${u.panel_username ? 'Change Panel Username' : 'Link Panel Username'}</button>
          ${u.panel_username ? '<button class="btn btn-danger btn-sm" data-action="panel-unlink">Unlink</button>' : ''}
        </div>
      </div>
      <div class="section-head"><h2 class="section-title">Android App</h2></div>
      <div class="card row-between">
        <div><div class="item-title">${apk.version ? 'Version ' + esc(apk.version) : 'No APK published yet'}</div>
          <div class="item-sub">${apk.size ? fmtBytes(apk.size) + ' &middot; ' : ''}${apk.uploaded_at ? 'Published ' + fmtDate(apk.uploaded_at) : 'Check back for updates'}</div>
          ${apk.notes ? `<div class="small text-2" style="margin-top:6px">${esc(apk.notes)}</div>` : ''}</div>
        ${apk.download_url ? `<a class="btn btn-primary btn-sm" href="${esc(apk.download_url)}" download>${ic('download', 15)} Install</a>` : ''}
      </div>
      <div class="callout" style="margin-top:14px">${ic('shield')}<div>OTP privacy is enforced on the server: only codes assigned to your numbers are stored in your inbox and streamed to this device.</div></div>
      <button class="btn btn-secondary btn-block" data-action="logout" style="margin-top:18px">Sign Out</button>`;
  }

  /* ---------- Admin: Dashboard ---------- */
  function renderDashboard() {
    const d = state.dashboard;
    if (!d) return `<div class="stack">${skeletonCards()}</div>`;
    const s = d.stats;
    const pending = d.pending_clients.map(u => `<div class="item">
      <div class="item-main"><div class="item-title">${esc(u.username)}</div><div class="item-sub">Requested ${fmtDate(u.created_at)}</div></div>
      <div class="item-actions"><button class="btn btn-success btn-sm" data-action="user-status" data-id="${u.id}" data-status="approved">Approve</button>
      <button class="btn btn-danger btn-sm" data-action="user-status" data-id="${u.id}" data-status="suspended">Reject</button></div>
    </div>`).join('') || emptyState('No pending approvals.', 'check');
    const conflicts = d.panel_conflicts.map(u => `<div class="item">
      <div class="item-main"><div class="item-title">${esc(u.username)} &rarr; ${esc(u.requested_panel_username || '')}</div><div class="item-sub">Panel username conflict</div></div>
      <div class="item-actions"><button class="btn btn-success btn-sm" data-action="conflict" data-id="${u.id}" data-decide="true">Approve</button>
      <button class="btn btn-danger btn-sm" data-action="conflict" data-id="${u.id}" data-decide="false">Reject</button></div>
    </div>`).join('') || emptyState('No panel link conflicts.', 'shield');

    return pageHead('Admin Dashboard', 'Overview of clients, numbers and live activity',
      `<button class="btn btn-secondary btn-sm" data-action="sync-now">${ic('refresh', 15)} Sync Now</button>`)
      + `<div class="grid grid-4">
        ${kpi('Pending Clients', s.pending_clients, 'Awaiting approval', 'users', s.pending_clients ? 'amber' : '')}
        ${kpi('Approved Clients', s.approved_clients, 'Active accounts', 'check', 'green')}
        ${kpi('Assigned Numbers', s.assigned_numbers, `${s.unassigned_numbers} available`, 'numbers', '')}
        ${kpi('OTP Today', s.today_otps, `${s.total_otps} total`, 'otp', 'cyan')}
      </div>
      <div class="section-head"><h2 class="section-title">Pending Approvals</h2><span class="badge warn">${s.pending_clients}</span></div>
      <div class="list">${pending}</div>
      <div class="section-head"><h2 class="section-title">Panel Link Conflicts</h2><span class="badge accent">${s.panel_conflicts}</span></div>
      <div class="list">${conflicts}</div>
      <div class="section-head"><h2 class="section-title">Live OTP Feed</h2><span class="small muted">All clients</span></div>
      <div class="list">${d.recent_otps.map(o => `<div class="item"><div class="item-main">
        <div class="row" style="gap:7px">${o.code ? `<span class="otp-code">${esc(o.code)}</span>` : ''}<span class="badge accent">${esc(o.username || 'Unassigned')}</span></div>
        <div class="otp-msg">${esc(o.message)}</div><div class="item-sub">${fmtDate(o.received_at)} (${relTime(o.received_at)})</div>
      </div></div>`).join('') || emptyState('No OTPs received yet.')}</div>
      <div class="section-head"><h2 class="section-title">System Status</h2></div>
      <div class="card grid grid-2">
        <div><div class="kpi-label">Lamix Mode</div><div class="item-title">${esc(d.lamix.mode.toUpperCase())}</div><div class="item-sub">${esc(d.lamix.base_url)}</div></div>
        <div><div class="kpi-label">Polling</div><div class="item-title">${d.lamix.otp_poll_interval}s OTP &middot; ${d.lamix.sync_interval}s Sync</div><div class="item-sub">${s.active_ranges} active ranges &middot; ${s.inventory_numbers} inventory numbers</div></div>
      </div>`;
  }

  /* ---------- Admin: Clients ---------- */
  function renderClients() {
    const chips = ['all', 'pending', 'approved', 'suspended'].map(st =>
      `<button class="chip ${state.filters.clientStatus === st ? 'active' : ''}" data-client-status="${st}">${st.charAt(0).toUpperCase() + st.slice(1)}</button>`).join('');
    const rows = state.users.map(u => `<div class="card">
      <div class="row-between"><div><div class="item-title">${esc(u.username)}</div>
        <div class="item-sub">Panel: ${u.panel_username ? esc(u.panel_username) : 'Not linked'}${u.requested_panel_username ? ' &middot; Requested: ' + esc(u.requested_panel_username) : ''}</div></div>
        ${statusBadge(u.status)}</div>
      <div class="row small muted" style="margin-top:10px;gap:14px"><span>${u.assigned_count || 0} assigned</span><span>${u.used_24h || 0} in 24h</span><span>Limit: ${u.daily_limit == null ? 'Global (' + (state.globalLimit ?? '—') + ')' : u.daily_limit}</span></div>
      <div class="divider"></div>
      <div class="row">
        ${u.status !== 'approved' ? `<button class="btn btn-success btn-sm" data-action="user-status" data-id="${u.id}" data-status="approved">Approve</button>` : ''}
        ${u.status !== 'suspended' ? `<button class="btn btn-danger btn-sm" data-action="user-status" data-id="${u.id}" data-status="suspended">Suspend</button>` : '<button class="btn btn-secondary btn-sm" data-action="user-status" data-id="' + u.id + '" data-status="approved">Reactivate</button>'}
        <button class="btn btn-secondary btn-sm" data-action="set-limit" data-id="${u.id}" data-current="${u.daily_limit == null ? '' : u.daily_limit}">Set Daily Limit</button>
        ${u.panel_link_status === 'pending' ? `<button class="btn btn-warn btn-sm" data-action="conflict" data-id="${u.id}" data-decide="true">Resolve Conflict</button>` : ''}
      </div>
    </div>`).join('') || emptyState('No clients match this filter.', 'users');

    return pageHead('Clients', 'Approvals, suspensions and daily limits')
      + `<div class="toolbar"><label class="search">${ic('search')}<input id="client-search" type="search" placeholder="Search username or panel..." value="${esc(state.filters.clientQ)}" aria-label="Search clients" /></label></div>
      <div class="chips" style="margin-bottom:14px">${chips}</div>
      <div class="list">${rows}</div>`;
  }

  /* ---------- Admin: Inventory ---------- */
  function renderInventory() {
    const inv = state.inventory;
    const ranges = state.ranges || [];
    const available = ranges.reduce((a, r) => a + r.available, 0);
    const assigned = ranges.reduce((a, r) => a + r.assigned, 0);
    const poolRows = state.pool.map(n => `<div class="item">
      <div class="item-main"><div class="item-title mono">+${esc(n.number)}</div>
        <div class="item-sub">+${esc(n.prefix)}${n.sub_prefix ? '/' + esc(n.sub_prefix) : ''} &middot; ${esc(n.source)} &middot; ${statusBadge(n.status)} ${n.assigned_username ? '&middot; ' + esc(n.assigned_username) : ''}</div></div>
    </div>`).join('') || emptyState('No numbers found.', 'numbers');

    return pageHead('Inventory', 'Ranges, number pool and bulk returns',
      `<div class="row"><button class="btn btn-primary btn-sm" data-action="add-inventory">${ic('plus', 15)} Add Numbers</button><button class="btn btn-warn btn-sm" data-action="bulk-return">Bulk Return</button></div>`)
      + `<div class="grid grid-4">
        ${kpi('Ranges', ranges.length, 'Active prefixes', 'box', '')}
        ${kpi('Unassigned', available, 'Ready to allocate', 'check', 'green')}
        ${kpi('Assigned', assigned, 'With clients', 'numbers', 'cyan')}
        ${kpi('Inventory Added', inv ? inv.total : 0, 'Manual stock', 'plus', 'amber')}
      </div>
      <div class="section-head"><h2 class="section-title">Ranges</h2></div>
      <div class="list">${ranges.map(r => `<div class="item">
        <div class="item-main"><div class="item-title">+${esc(r.prefix)}${r.sub_prefix ? ' / ' + esc(r.sub_prefix) : ''} <span class="small muted">${esc(r.name || '')}</span></div>
        <div class="item-sub">${r.available} available &middot; ${r.assigned} assigned</div></div>
        <div class="item-actions"><button class="btn btn-secondary btn-sm" data-action="bulk-return-range" data-range="${r.id}">Return All</button></div>
      </div>`).join('') || emptyState('No ranges synced yet.')}</div>
      <div class="section-head"><h2 class="section-title">Number Pool</h2></div>
      <div class="toolbar"><label class="search">${ic('search')}<input id="pool-search" type="search" placeholder="Search number or client..." value="${esc(state.filters.poolQ)}" aria-label="Search number pool" /></label></div>
      <div class="list">${poolRows}</div>`;
  }

  /* ---------- Admin: Settings ---------- */
  function renderSettings() {
    const d = state.dashboard || {};
    const apk = state.apk || d.apk || {};
    return pageHead('Settings', 'Limits, APK publishing and Lamix sync')
      + `<div class="card"><div class="section-head" style="margin-top:0"><h2 class="section-title">Global Daily Limit</h2></div>
        <p class="small muted">Default 24-hour assignment limit per range for clients without a custom limit.</p>
        <form id="limit-form" class="row"><input class="select grow" id="global-limit" type="number" min="1" max="10000" value="${d.global_daily_limit || 5}" aria-label="Global daily limit" required />
        <button class="btn btn-primary btn-sm" type="submit">Save Limit</button></form>
      </div>
      <div class="card"><div class="section-head" style="margin-top:0"><h2 class="section-title">Android APK Update</h2></div>
        <div class="callout" style="margin-bottom:12px">${ic('download')}<div><strong>Current version:</strong> ${apk.version ? esc(apk.version) : 'None published'}
          ${apk.size ? '<br>' + fmtBytes(apk.size) + ' &middot; ' + fmtDate(apk.uploaded_at) : ''}
          ${apk.notes ? '<br>' + esc(apk.notes) : ''}</div></div>
        <div class="row" style="margin-bottom:14px">
          ${apk.download_url ? `<a class="btn btn-secondary btn-sm" href="${esc(apk.download_url)}" download>${ic('download', 15)} Download Latest</a>` : ''}
          <a class="btn btn-ghost btn-sm" href="/downloads/" target="_blank" rel="noopener">Open Downloads Page</a>
        </div>
        <form id="apk-form" class="form-stack">
          <label class="field"><span>APK File (.apk)</span><input type="file" name="file" accept=".apk" required /></label>
          <label class="field"><span>Version Label</span><input type="text" name="version" placeholder="e.g. 1.2.0" /></label>
          <label class="field"><span>Release Notes (optional)</span><textarea name="notes" placeholder="What is new in this release?"></textarea></label>
          <button class="btn btn-primary" type="submit">${ic('upload', 16)} Upload &amp; Publish APK</button>
        </form>
      </div>
      <div class="card"><div class="section-head" style="margin-top:0"><h2 class="section-title">Lamix Integration</h2></div>
        <div class="grid grid-2"><div><div class="kpi-label">Mode</div><div class="item-title">${esc((d.lamix?.mode || 'demo').toUpperCase())}</div><div class="item-sub">${esc(d.lamix?.base_url || '')}</div></div>
        <div><div class="kpi-label">Loops</div><div class="item-title">${d.lamix?.otp_poll_interval || 1.5}s OTP</div><div class="item-sub">${d.lamix?.sync_interval || 60}s ranges &amp; pool sync</div></div></div>
        <button class="btn btn-secondary btn-sm" data-action="sync-now" style="margin-top:14px">${ic('refresh', 15)} Trigger Sync Now</button>
      </div>
      <button class="btn btn-secondary btn-block" data-action="logout" style="margin-top:18px">Sign Out</button>`;
  }

  /* ---------- Modals ---------- */
  function openModal(title, bodyHtml) {
    $('#modal-root').innerHTML = `<div class="scrim" id="scrim"><div class="modal" role="dialog" aria-modal="true" aria-label="${esc(title)}">
      <div class="modal-head"><h2 class="modal-title">${esc(title)}</h2><button class="icon-btn" id="modal-close" type="button" aria-label="Close dialog">${ic('close', 17)}</button></div>
      ${bodyHtml}
    </div></div>`;
    $('#modal-close').addEventListener('click', closeModal);
    $('#scrim').addEventListener('click', (e) => { if (e.target.id === 'scrim') closeModal(); });
    const firstInput = $('.modal input, .modal select, .modal textarea');
    if (firstInput) setTimeout(() => firstInput.focus(), 30);
  }
  function closeModal() { $('#modal-root').innerHTML = ''; }
  document.addEventListener('keydown', (e) => { if (e.key === 'Escape') closeModal(); });

  function modalAssign() {
    const o = state.overview || {};
    openModal('Assign a Number', `<form id="assign-form" class="form-stack">
      <label class="field"><span>Select Range (optional)</span><select name="range_id"><option value="">Auto / Any available</option>${(o.ranges || []).map(r => `<option value="${r.id}">+${esc(r.prefix)}${r.sub_prefix ? '/' + esc(r.sub_prefix) : ''} (${r.available} available, ${r.remaining_24h} left today)</option>`).join('')}</select></label>
      <label class="field"><span>Exact Number (optional)</span><input name="number" type="text" inputmode="numeric" placeholder="Leave blank to auto-assign" /></label>
      <div id="modal-error" class="form-error" hidden></div>
      <div class="modal-foot"><button class="btn btn-secondary" type="button" id="cancel-modal">Cancel</button><button class="btn btn-primary" type="submit">Assign Number</button></div>
    </form>`);
    bindCancel();
    $('#assign-form').addEventListener('submit', async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      const body = {};
      if (fd.get('range_id')) body.range_id = Number(fd.get('range_id'));
      if (String(fd.get('number') || '').trim()) body.number = String(fd.get('number')).trim();
      try {
        const res = await api('/api/client/numbers/assign', { method: 'POST', body });
        toast(`Number +${res.number} assigned`, 'success');
        closeModal(); await refreshCurrent();
      } catch (err) { showModalError(err.message); }
    });
  }

  function modalPanelLink() {
    openModal('Link Lamix Panel Username', `<form id="panel-form" class="form-stack">
      <p class="small text-2">Enter your Lamix panel username. If it is already linked to another client, the conflict is sent to admin for approval.</p>
      <label class="field"><span>Panel Username</span><input name="panel_username" value="${esc(state.user.panel_username || '')}" required minlength="2" placeholder="e.g. safi_demo" /></label>
      <div id="modal-error" class="form-error" hidden></div>
      <div class="modal-foot"><button class="btn btn-secondary" type="button" id="cancel-modal">Cancel</button><button class="btn btn-primary" type="submit">Save Link</button></div>
    </form>`);
    bindCancel();
    $('#panel-form').addEventListener('submit', async (e) => {
      e.preventDefault();
      try {
        const res = await api('/api/client/panel-link', { method: 'POST', body: { panel_username: new FormData(e.target).get('panel_username') } });
        toast(res.message, 'success');
        state.user = (await api('/api/auth/me')).user;
        closeModal(); await refreshCurrent();
      } catch (err) { showModalError(err.message); }
    });
  }

  function modalSetLimit(userId, current) {
    openModal('Set Client Daily Limit', `<form id="limit-user-form" class="form-stack">
      <p class="small text-2">Set a custom 24-hour per-range assignment limit. Leave empty to use the global limit.</p>
      <label class="field"><span>Daily Limit (per range)</span><input name="daily_limit" type="number" min="1" max="10000" value="${esc(current ?? '')}" placeholder="Use global limit" /></label>
      <div id="modal-error" class="form-error" hidden></div>
      <div class="modal-foot"><button class="btn btn-secondary" type="button" id="cancel-modal">Cancel</button><button class="btn btn-primary" type="submit">Save</button></div>
    </form>`);
    bindCancel();
    $('#limit-user-form').addEventListener('submit', async (e) => {
      e.preventDefault();
      const raw = String(new FormData(e.target).get('daily_limit') || '').trim();
      try {
        await api(`/api/admin/users/${userId}/limit`, { method: 'POST', body: { daily_limit: raw ? Number(raw) : null } });
        toast('Daily limit updated', 'success'); closeModal(); await refreshCurrent();
      } catch (err) { showModalError(err.message); }
    });
  }

  function modalAddInventory() {
    openModal('Add Numbers to Inventory', `<form id="inventory-form" class="form-stack">
      <label class="field"><span>Mode</span><select name="mode"><option value="list">Enter numbers (comma or newline separated)</option><option value="range">Generate from prefix + count</option></select></label>
      <div id="mode-list"><label class="field"><span>Numbers</span><textarea name="numbers" placeholder="03001234567, 03001234568"></textarea></label></div>
      <div id="mode-range" hidden>
        <label class="field"><span>Prefix</span><input name="prefix" inputmode="numeric" placeholder="e.g. 0300" /></label>
        <label class="field"><span>Sub-prefix (optional)</span><input name="sub_prefix" inputmode="numeric" placeholder="e.g. 11" /></label>
        <div class="grid grid-2">
          <label class="field"><span>Start Sequence</span><input name="start" type="number" value="0" /></label>
          <label class="field"><span>Count</span><input name="count" type="number" min="1" max="5000" value="100" /></label>
        </div>
      </div>
      <label class="field"><span>Note (optional)</span><input name="note" placeholder="Batch label" /></label>
      <div id="modal-error" class="form-error" hidden></div>
      <div class="modal-foot"><button class="btn btn-secondary" type="button" id="cancel-modal">Cancel</button><button class="btn btn-primary" type="submit">Add to Pool</button></div>
    </form>`);
    bindCancel();
    const mode = $('#inventory-form [name="mode"]');
    mode.addEventListener('change', () => {
      $('#mode-list').hidden = mode.value !== 'list';
      $('#mode-range').hidden = mode.value !== 'range';
    });
    $('#inventory-form').addEventListener('submit', async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      const body = { note: fd.get('note') || undefined };
      if (fd.get('mode') === 'list') body.numbers = String(fd.get('numbers') || '').split(/[\s,;]+/).filter(Boolean);
      else {
        body.prefix = fd.get('prefix'); body.sub_prefix = fd.get('sub_prefix') || '';
        body.start = Number(fd.get('start') || 0); body.count = Number(fd.get('count') || 0);
      }
      try {
        const res = await api('/api/admin/inventory', { method: 'POST', body });
        toast(`${res.added} numbers added${res.skipped ? `, ${res.skipped} skipped` : ''}`, 'success');
        closeModal(); await refreshCurrent();
      } catch (err) { showModalError(err.message); }
    });
  }

  function modalBulkReturn(rangeId = null) {
    const userOpts = state.users.filter(u => u.status === 'approved' || u.assigned_count > 0)
      .map(u => `<option value="${u.id}">${esc(u.username)}</option>`).join('');
    openModal('Bulk Return Numbers', `<form id="bulk-form" class="form-stack">
      <p class="small text-2">Release assigned numbers back to the unassigned pool. Choose a scope below.</p>
      <label class="field"><span>Return By</span><select name="scope"><option value="user">All numbers of a client</option>${rangeId ? '<option value="range" selected>All numbers in selected range</option>' : '<option value="range">All numbers in a range</option>'}<option value="numbers">Specific numbers</option></select></label>
      <div class="scope-user"><label class="field"><span>Client</span><select name="user_id">${userOpts}</select></label></div>
      <div class="scope-range" hidden><label class="field"><span>Range</span><select name="range_id">${(state.ranges || []).map(r => `<option value="${r.id}" ${String(rangeId) === String(r.id) ? 'selected' : ''}>+${esc(r.prefix)}${r.sub_prefix ? '/' + esc(r.sub_prefix) : ''}</option>`).join('')}</select></label></div>
      <div class="scope-numbers" hidden><label class="field"><span>Numbers (comma or newline separated)</span><textarea name="numbers" placeholder="03001234567, 03001234568"></textarea></label></div>
      <label class="field"><span>Note (optional)</span><input name="note" placeholder="Reason for return" /></label>
      <div id="modal-error" class="form-error" hidden></div>
      <div class="modal-foot"><button class="btn btn-secondary" type="button" id="cancel-modal">Cancel</button><button class="btn btn-warn" type="submit">Return Numbers</button></div>
    </form>`);
    bindCancel();
    const scope = $('#bulk-form [name="scope"]');
    const sync = () => {
      $('.scope-user').hidden = scope.value !== 'user';
      $('.scope-range').hidden = scope.value !== 'range';
      $('.scope-numbers').hidden = scope.value !== 'numbers';
    };
    scope.addEventListener('change', sync); sync();
    $('#bulk-form').addEventListener('submit', async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      const body = { note: fd.get('note') || undefined };
      if (scope.value === 'user') body.user_id = Number(fd.get('user_id'));
      if (scope.value === 'range') body.range_id = Number(fd.get('range_id'));
      if (scope.value === 'numbers') body.numbers = String(fd.get('numbers') || '').split(/[\s,;]+/).filter(Boolean);
      try {
        const res = await api('/api/admin/numbers/bulk-return', { method: 'POST', body });
        toast(`${res.returned} numbers returned`, 'success');
        closeModal(); await refreshCurrent();
      } catch (err) { showModalError(err.message); }
    });
  }

  function showModalError(msg) {
    const el = $('#modal-error');
    if (el) { el.textContent = msg; el.hidden = false; }
    else toast(msg, 'error');
  }
  function bindCancel() { $('#cancel-modal')?.addEventListener('click', closeModal); }

  /* ---------- Event Binding ---------- */
  function bindViewEvents() {
    const q = (sel) => $('#content').querySelector(sel);
    q('#otp-search')?.addEventListener('input', (e) => {
      state.filters.otpQ = e.target.value;
      clearTimeout(window.__otpTimer);
      window.__otpTimer = setTimeout(async () => { try { await loadOtps(state.filters.otpQ); renderOtpList(); } catch {} }, 220);
    });
    q('#admin-otp-user')?.addEventListener('change', async (e) => {
      state.filters.adminOtpUser = e.target.value;
      if (state.users.length) { await loadOtps(state.filters.otpQ); render(); }
    });
    q('#client-search')?.addEventListener('input', (e) => {
      state.filters.clientQ = e.target.value;
      clearTimeout(window.__clientTimer);
      window.__clientTimer = setTimeout(async () => { await loadUsers(); render(); }, 220);
    });
    q('#pool-search')?.addEventListener('input', (e) => {
      state.filters.poolQ = e.target.value;
      clearTimeout(window.__poolTimer);
      window.__poolTimer = setTimeout(async () => { await loadInventoryData(); render(); }, 220);
    });
    q('#limit-form')?.addEventListener('submit', async (e) => {
      e.preventDefault();
      try {
        await api('/api/admin/settings', { method: 'POST', body: { global_daily_limit: Number(q('#global-limit').value) } });
        toast('Global daily limit saved', 'success'); await refreshCurrent();
      } catch (err) { toast(err.message, 'error'); }
    });
    q('#apk-form')?.addEventListener('submit', async (e) => {
      e.preventDefault();
      const btn = e.target.querySelector('button[type="submit"]');
      btn.disabled = true;
      try {
        const res = await api('/api/admin/upload-apk', { method: 'POST', body: new FormData(e.target) });
        state.apk = res.apk;
        toast('APK published successfully', 'success'); await refreshCurrent();
      } catch (err) { toast(err.message, 'error'); }
      finally { btn.disabled = false; }
    });
  }

  document.addEventListener('click', async (e) => {
    const el = e.target.closest('[data-action], [data-tab-go], [data-range-chip], [data-client-status]');
    if (!el) return;
    if (el.dataset.tabGo) { state.tab = el.dataset.tabGo; state.lastHtml = ''; state.newOtpIds.clear(); renderNav(); render(); return; }
    if (el.dataset.rangeChip !== undefined) { state.filters.rangeChip = el.dataset.rangeChip; render(); return; }
    if (el.dataset.clientStatus) { state.filters.clientStatus = el.dataset.clientStatus; await loadUsers(); render(); return; }

    const action = el.dataset.action;
    try {
      switch (action) {
        case 'assign-modal': modalAssign(); break;
        case 'panel-link-modal': modalPanelLink(); break;
        case 'add-inventory': modalAddInventory(); break;
        case 'bulk-return': modalBulkReturn(); break;
        case 'bulk-return-range': modalBulkReturn(Number(el.dataset.range)); break;
        case 'set-limit': modalSetLimit(Number(el.dataset.id), el.dataset.current); break;
        case 'assign-range':
          await api('/api/client/numbers/assign', { method: 'POST', body: { range_id: Number(el.dataset.range) } });
          toast('Number assigned', 'success'); await refreshCurrent(); break;
        case 'return-number':
          await api(`/api/client/numbers/${encodeURIComponent(el.dataset.number)}/return`, { method: 'POST' });
          toast('Number returned', 'success'); await refreshCurrent(); break;
        case 'panel-unlink':
          await api('/api/client/panel-link', { method: 'DELETE' });
          state.user = (await api('/api/auth/me')).user;
          toast('Panel username unlinked', 'success'); await refreshCurrent(); break;
        case 'user-status':
          await api(`/api/admin/users/${el.dataset.id}/status`, { method: 'POST', body: { status: el.dataset.status } });
          toast(`Client ${el.dataset.status}`, 'success'); await refreshCurrent(); break;
        case 'conflict':
          await api(`/api/admin/panel-conflicts/${el.dataset.id}/decide`, { method: 'POST', body: { approve: el.dataset.decide === 'true' } });
          toast(el.dataset.decide === 'true' ? 'Conflict approved' : 'Conflict rejected', 'success'); await refreshCurrent(); break;
        case 'sync-now':
          el.disabled = true;
          await api('/api/admin/sync', { method: 'POST' });
          toast('Lamix sync completed', 'success'); await refreshCurrent(); el.disabled = false; break;
        case 'copy-code':
          await copyText(el.dataset.code);
          toast('Code copied', 'success'); break;
        case 'logout':
          clearSession(); showAuth(); toast('Signed out'); break;
      }
    } catch (err) {
      toast(err.message, 'error');
      if (el.dataset.action === 'sync-now') el.disabled = false;
    }
  });

  async function copyText(text) {
    try { await navigator.clipboard.writeText(text); }
    catch {
      const ta = document.createElement('textarea');
      ta.value = text; document.body.appendChild(ta); ta.select();
      document.execCommand('copy'); ta.remove();
    }
  }

  /* ---------- Bootstrap ---------- */
  async function init() {
    setTheme(state.theme);
    setAuthMode('login');
    $('#tab-login').addEventListener('click', () => setAuthMode('login'));
    $('#tab-signup').addEventListener('click', () => setAuthMode('signup'));
    $('#auth-form').addEventListener('submit', submitAuth);
    $('#theme-toggle').addEventListener('click', () => setTheme(state.theme === 'dark' ? 'light' : 'dark'));
    $('#logout-btn').addEventListener('click', () => { clearSession(); showAuth(); toast('Signed out'); });

    // PWA service worker
    if ('serviceWorker' in navigator) {
      navigator.serviceWorker.register('/sw.js').catch(() => {});
    }

    try {
      const h = await fetch('/api/health').then(r => r.json());
      if (h.lamix_mode === 'demo') $('#demo-hint').hidden = false;
    } catch {}

    if (state.token) {
      try {
        const me = await api('/api/auth/me');
        state.user = me.user;
        state.apk = me.apk;
        await loadInitial();
        showMain();
      } catch { clearSession(); showAuth(); }
    } else showAuth();

    // Periodic light refresh for counters
    setInterval(() => { if (state.user && !document.hidden) refreshCurrent(); }, 25000);
  }

  init();
})();
