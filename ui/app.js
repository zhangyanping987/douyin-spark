/* Spark 控制台前端 —— 原生 JS，无构建步骤，无外部依赖 */
(() => {
  'use strict';

  /* ================= 基础工具 ================= */
  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));
  const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const clone = (o) => JSON.parse(JSON.stringify(o));
  const enc = (s) => encodeURIComponent(s);

  const ICONS = {
    plus: '<path d="M12 5v14M5 12h14"/>',
    refresh: '<path d="M20 11a8 8 0 1 0-2.3 6.3"/><path d="M20 4.5V11h-6.5"/>',
    play: '<path d="M7 4.8v14.4L19.5 12 7 4.8Z" fill="currentColor" stroke="none"/>',
    stop: '<rect x="6" y="6" width="12" height="12" rx="2.2" fill="currentColor" stroke="none"/>',
    trash: '<path d="M4 7h16M9.5 7V4.8h5V7M6.5 7l.9 12.2h9.2L17.5 7M10 11v5M14 11v5"/>',
    chevR: '<path d="m9 5.5 6.5 6.5L9 18.5"/>',
    chevL: '<path d="M15 5.5 8.5 12 15 18.5"/>',
    check: '<path d="m5 12.5 4.5 4.5L19 7.5"/>',
    xmark: '<path d="M6.5 6.5l11 11M17.5 6.5l-11 11"/>',
    warn: '<path d="M12 4 2.8 19.5h18.4L12 4Z"/><path d="M12 10v4.5M12 17.2v.2"/>',
    info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v5.5M12 7.6v.2"/>',
    clock: '<circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3 2"/>',
    qr: '<rect x="4" y="4" width="6.5" height="6.5" rx="1.5"/><rect x="13.5" y="4" width="6.5" height="6.5" rx="1.5"/><rect x="4" y="13.5" width="6.5" height="6.5" rx="1.5"/><path d="M13.5 13.5h2.8v2.8h-2.8zM20 20h-2.8v-2.8M20 14v2M14 20h2"/>',
    eye: '<path d="M2.5 12S6 5.8 12 5.8 21.5 12 21.5 12 18 18.2 12 18.2 2.5 12 2.5 12Z"/><circle cx="12" cy="12" r="2.8"/>',
    send: '<path d="M21 3.5 10.5 14M21 3.5l-6.5 17-4-8.5L2 8l19-4.5Z"/>',
    key: '<circle cx="8" cy="15.5" r="3.5"/><path d="m10.6 13 8-8M16 7.5l2.2 2.2M18.5 5l2 2"/>',
    link: '<path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1.3 1.3"/><path d="M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1.3-1.3"/>',
    shield: '<path d="M12 3 4.8 6v5.4c0 4.5 3 8 7.2 9.6 4.2-1.6 7.2-5.1 7.2-9.6V6L12 3Z"/>',
    terminal: '<path d="m5 7 5 5-5 5M12.5 17H19"/>',
    image: '<rect x="3.5" y="4.5" width="17" height="15" rx="2.5"/><circle cx="8.6" cy="9.3" r="1.5"/><path d="m4.5 17 4.6-4.4 3.2 2.8 3-2.4 4.2 4"/>',
    doc: '<path d="M7 3.2h7l4.4 4.4v13.2H7Z"/><path d="M14 3.2v4.4h4.4"/><path d="M10 12.2h5M10 16h5"/>',
    bell: '<path d="M6 10a6 6 0 1 1 12 0c0 4 1.6 5.4 2 6.2H4c.4-.8 2-2.2 2-6.2Z"/><path d="M10 19.2a2 2 0 0 0 4 0"/>',
    spark: '<path d="M12 3c.9 3.4 5.4 5 5.4 9.8a5.4 5.4 0 1 1-10.8 0c0-2.7 1.6-4.2 2.6-6.2.7 1.2 1.3 2 2 2.4.1-2.6.3-4.3.8-6Z"/>',
    bolt: '<path d="M13 2.5 4.8 13.6h5.5L9.8 21.5 18.7 10h-5.6L13 2.5Z"/>',
    user: '<circle cx="12" cy="8.2" r="3.7"/><path d="M4.6 20c.9-3.6 3.8-5.6 7.4-5.6s6.5 2 7.4 5.6"/>',
    grid: '<rect x="3.5" y="3.5" width="7" height="7" rx="1.8"/><rect x="13.5" y="3.5" width="7" height="7" rx="1.8"/><rect x="3.5" y="13.5" width="7" height="7" rx="1.8"/><rect x="13.5" y="13.5" width="7" height="7" rx="1.8"/>',
    folder: '<path d="M3.5 7.2A1.7 1.7 0 0 1 5.2 5.5h3.9l2 2.2h7.7a1.7 1.7 0 0 1 1.7 1.7v7.9a1.7 1.7 0 0 1-1.7 1.7H5.2a1.7 1.7 0 0 1-1.7-1.7V7.2Z"/>',
  };
  const icon = (name, size = 16, cls = '') =>
    `<svg class="icon ${cls}" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICONS[name] || ''}</svg>`;

  const fmtTime = (iso) => { if (!iso) return '—'; const d = new Date(iso); if (isNaN(d)) return String(iso); const p = (n) => String(n).padStart(2, '0'); return `${p(d.getMonth() + 1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}`; };
  const fmtFull = (iso) => { if (!iso) return '—'; const d = new Date(iso); if (isNaN(d)) return String(iso); const p = (n) => String(n).padStart(2, '0'); return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}:${p(d.getSeconds())}`; };
  const relTime = (iso) => { if (!iso) return '—'; const d = new Date(iso); if (isNaN(d)) return String(iso); const s = (Date.now() - d.getTime()) / 1000; if (s < 60) return '刚刚'; if (s < 3600) return `${Math.floor(s / 60)} 分钟前`; if (s < 86400) return `${Math.floor(s / 3600)} 小时前`; return fmtTime(iso); };
  const fmtDur = (sec) => { if (sec === null || sec === undefined) return '—'; if (sec < 60) return `${Math.round(sec * 10) / 10}s`; const m = Math.floor(sec / 60); return `${m}m ${Math.round(sec - m * 60)}s`; };
  const fmtBytes = (n) => { if (n === null || n === undefined) return ''; if (n < 1024) return `${n} B`; if (n < 1048576) return `${(n / 1024).toFixed(n < 10240 ? 1 : 0)} KB`; return `${(n / 1048576).toFixed(1)} MB`; };
  const initialOf = (a) => { const s = String(a || '?').trim(); return (s.charAt(0) || '?').toUpperCase(); };
  const numOr = (v, d) => { const n = Number(v); return Number.isFinite(n) ? n : d; };

  /* ================= 状态 ================= */
  const S = {
    token: localStorage.getItem('spark.token') || '',
    route: { view: 'overview', name: null },
    overview: null, system: null,
    detail: null, draft: null, draftDirty: false,
    activeJobId: null, activeJobAccount: null, job: null, accountJobs: [],
    jobs: [], jobId: null, jobDetail: null,
    logAccount: null, logs: [], logSel: null, logContent: null, logImage: false,
    modalResolve: null,
  };
  let renderSeq = 0;
  let acctPollTimer = null;

  /* ================= API ================= */
  class ApiError extends Error {
    constructor(message, status) { super(message); this.status = status; }
  }
  async function api(path, opts = {}) {
    const { method = 'GET', body } = opts;
    const headers = {};
    if (S.token) headers.Authorization = 'Bearer ' + S.token;
    if (body !== undefined) headers['Content-Type'] = 'application/json';
    let res;
    try {
      res = await fetch(path, { method, headers, cache: 'no-store', body: body !== undefined ? JSON.stringify(body) : undefined });
    } catch (e) { throw new ApiError('无法连接控制台服务', 0); }
    const ct = res.headers.get('content-type') || '';
    let data = null;
    if (ct.includes('application/json')) { try { data = await res.json(); } catch (e) { data = null; } }
    else { try { data = await res.text(); } catch (e) { data = null; } }
    if (!res.ok) {
      const msg = (data && data.error) || `请求失败（HTTP ${res.status}）`;
      throw new ApiError(msg, res.status);
    }
    return data;
  }
  const tokenQs = () => (S.token ? '&token=' + enc(S.token) : '');
  const fileUrl = (name, rel) => `/api/accounts/${enc(name)}/file?path=${enc(rel)}${tokenQs()}`;
  const qrUrl = (name) => `/api/accounts/${enc(name)}/qr?ts=${Date.now()}${tokenQs()}`;

  /* ================= Toast / Modal ================= */
  function toast(msg, kind = 'info', ms = 2600) {
    const root = $('#toasts'); if (!root) return;
    const el = document.createElement('div');
    el.className = 'toast ' + kind;
    el.innerHTML = icon(kind === 'ok' ? 'check' : kind === 'err' ? 'warn' : 'info', 14) + '<span>' + esc(msg) + '</span>';
    root.appendChild(el);
    setTimeout(() => { el.classList.add('out'); setTimeout(() => el.remove(), 260); }, ms);
  }
  function openModal({ title = '', desc = '', body = '', actions = [], wide = false }) {
    S.modalResolve = null;
    const root = $('#modal-root');
    root.innerHTML = `<div class="backdrop" data-act="modal-backdrop">
      <div class="sheet ${wide ? 'wide' : ''}" role="dialog" aria-modal="true">
        <div class="sheet-head"><h3>${esc(title)}</h3>${desc ? `<div class="sheet-desc">${esc(desc)}</div>` : ''}</div>
        ${body ? `<div class="sheet-body">${body}</div>` : ''}
        ${actions.length ? `<div class="sheet-actions">${actions.map((a) => `<button type="button" class="btn ${a.kind || 'plain'}" ${a.attrs || ''}>${esc(a.label)}</button>`).join('')}</div>` : ''}
      </div></div>`;
    const first = root.querySelector('input, textarea, select');
    if (first) setTimeout(() => first.focus(), 70);
  }
  function closeModal() { S.modalResolve = null; const r = $('#modal-root'); if (r) r.innerHTML = ''; }
  function confirmSheet({ title, desc, confirmLabel = '确认', danger = false }) {
    return new Promise((resolve) => {
      openModal({
        title, desc,
        actions: [
          { label: '取消', kind: 'plain', attrs: 'data-act="modal-close" data-reason="0"' },
          { label: confirmLabel, kind: danger ? 'danger solid' : 'primary', attrs: 'data-act="modal-close" data-reason="1"' },
        ],
      });
      S.modalResolve = (v) => { S.modalResolve = null; closeModal(); resolve(!!v); };
    });
  }
  function openLogModal(account, path) {
    (async () => {
      try {
        const res = await fetch(fileUrl(account, path), { cache: 'no-store' });
        if (!res.ok) throw new Error('读取失败');
        const ct = res.headers.get('content-type') || '';
        let body;
        if (ct.includes('image')) body = `<div class="img-wrap"><img alt="${esc(path)}" src="${esc(fileUrl(account, path))}"></div>`;
        else body = `<pre class="term" style="max-height:60vh">${esc(await res.text())}</pre>`;
        openModal({ title: path, desc: account, body, wide: true, actions: [{ label: '关闭', kind: 'plain', attrs: 'data-act="modal-close"' }] });
      } catch (e) { toast(e.message || '读取失败', 'err'); }
    })();
  }

  /* ================= 外观 & 侧栏 ================= */
  function applyAppearance() {
    const mode = localStorage.getItem('spark.theme') || 'auto';
    if (mode === 'auto') document.documentElement.removeAttribute('data-theme');
    else document.documentElement.setAttribute('data-theme', mode);
  }
  function setAppearance(mode) {
    if (mode === 'auto') localStorage.removeItem('spark.theme'); else localStorage.setItem('spark.theme', mode);
    applyAppearance();
    $$('.seg[data-seg="appearance"] button').forEach((b) => b.setAttribute('aria-selected', b.dataset.value === mode ? 'true' : 'false'));
  }
  function updateSideConnection(ok, text) {
    const dot = $('#side-dot'), t = $('#side-status-text');
    if (dot) dot.className = 'dot ' + (ok ? 'ok' : 'off');
    if (t) t.textContent = text;
  }
  function updateSideMeta(ov) {
    const v = $('#side-version'); if (v && ov) v.textContent = 'v' + ov.version;
    updateSideConnection(true, '已连接');
  }
  function updateNavBadge(n) {
    const b = $('#nav-badge'); if (!b) return;
    if (n > 0) { b.hidden = false; b.textContent = String(n); } else { b.hidden = true; }
  }
  function setActiveNav(view) {
    const key = view === 'account' ? 'accounts' : view;
    $$('#nav .nav-item').forEach((a) => a.classList.toggle('active', a.dataset.nav === key));
  }
  function setPage(title, sub, actionsHtml) {
    const t = $('#page-title'), s = $('#page-sub'), a = $('#page-actions');
    if (t) t.textContent = title || '';
    if (s) s.textContent = sub || '';
    if (a) a.innerHTML = actionsHtml || '';
  }
  const iconBtn = (ic, title, act) => `<button type="button" class="btn plain icon" data-act="${act}" title="${esc(title)}" aria-label="${esc(title)}">${icon(ic, 15)}</button>`;

  /* ================= 展示片段 ================= */
  const STATE_LABEL = { running: '运行中', done: '已完成', failed: '失败', cancelled: '已取消' };
  const stateTone = (s) => (s === 'running' ? 'blue' : s === 'done' ? 'green' : s === 'failed' ? 'red' : 'gray');
  const stateChip = (s) => `<span class="chip ${stateTone(s)}">${s === 'running' ? '<span class="pulse"></span>' : icon(s === 'done' ? 'check' : 'xmark', 11)}${STATE_LABEL[s] || s}</span>`;
  const ACTION_ICON = { plan: 'eye', 'dry-run': 'play', send: 'send', verify: 'check', check: 'shield', targets: 'user', login: 'qr' };
  const ACTION_TONE = { plan: 'purple', 'dry-run': 'teal', send: 'red', verify: 'green', check: 'blue', targets: 'orange', login: 'blue' };
  const modeChip = (m) => `<span class="chip ${m === 'text' ? 'teal' : 'orange'}">${m === 'text' ? '文字话术' : '续火花贴纸'}</span>`;
  const policyChip = (p) => (p === 'all' ? '<span class="chip purple">名单全发</span>' : '<span class="chip gray">仅风险</span>');
  function notifyChip(a) {
    if (!a.notify) return '<span class="chip gray">通知关</span>';
    const label = { auto: '自动通知', feishu: '飞书通知', webhook: 'Webhook 通知', none: '通知关' }[a.notify_backend] || '通知';
    return `<span class="chip blue">${label}</span>`;
  }
  function statCard(ic, tone, label, valueHtml, sub) {
    return `<div class="stat-card"><div class="stat-top"><span class="stat-label">${esc(label)}</span><span class="icon-tile ${tone}">${icon(ic, 15)}</span></div><div class="stat-value">${valueHtml}</div><div class="stat-sub">${esc(sub)}</div></div>`;
  }
  function accountCard(a) {
    const pct = a.targets_count ? Math.min(100, Math.round((a.sent_today / a.targets_count) * 100)) : 0;
    const chips = [modeChip(a.mode), policyChip(a.policy), a.locked ? '<span class="chip orange"><span class="pulse"></span>运行中</span>' : '', a.error ? '<span class="chip red">配置有误</span>' : ''].filter(Boolean).join('');
    const foot = a.error ? `${icon('warn', 12)} ${a.error}` : (a.last_run ? `${icon('clock', 12)} 上次 ${esc(relTime(a.last_run.time))} · ${a.last_run.dry_run ? '演练' : `发出 ${a.last_run.ok}${a.last_run.failed ? ` · 失败 ${a.last_run.failed}` : ''}`}` : '还没有运行记录');
    return `<a class="acc-card" href="#/accounts/${enc(a.name)}">
      <div class="acc-head"><div class="avatar">${esc(initialOf(a.label || a.name))}</div>
        <div class="acc-id"><div class="acc-name">${esc(a.label || a.name)}</div><div class="acc-sub">accounts/${esc(a.name)}</div></div>
        <span class="chev">${icon('chevR', 16)}</span></div>
      <div class="chip-row">${chips}</div>
      <div class="acc-progress"><div class="bar"><span style="width:${pct}%"></span></div>
        <div class="acc-progress-text"><strong>${a.sent_today}</strong> / ${a.targets_count} 今日已发</div></div>
      <div class="acc-foot">${foot}</div></a>`;
  }
  function emptyNoAccounts() {
    return `<div class="card empty" style="margin-top:8px">
      <div class="empty-icon">${icon('spark', 24)}</div>
      <div class="empty-title">还没有账号</div>
      <div class="empty-desc">给每个抖音号建一个独立目录：登录态、名单、账本、日志分开保存。建好后可以扫码登录、只读计划、演练或发送。</div>
      <button type="button" class="btn primary" data-act="new-account">${icon('plus', 14)}新建账号</button></div>`;
  }
  function legacyCallout() {
    return `<div class="callout">${icon('warn', 16)}<div>检测到根目录 <code>config.json</code>（旧版单账号布局）。控制台按 <code>accounts/&lt;名字&gt;/config.json</code> 管理账号，可把它移到 <code>accounts/me/config.json</code>，或新建一个同名账号再复制配置。</div></div>`;
  }

  /* ================= 路由 ================= */
  function parseHash() {
    const raw = location.hash.replace(/^#\/?/, '');
    const parts = raw.split('/').filter(Boolean).map(decodeURIComponent);
    if (!parts.length) return { view: 'overview', name: null };
    const v = parts[0];
    if (v === 'accounts') return parts[1] ? { view: 'account', name: parts[1] } : { view: 'accounts', name: null };
    if (['overview', 'jobs', 'logs', 'settings'].includes(v)) return { view: v, name: parts[1] || null };
    return { view: 'overview', name: null };
  }
  function go(hash) { if (location.hash === hash) render(); else location.hash = hash; }
  function stopAcctPoll() { if (acctPollTimer) { clearInterval(acctPollTimer); acctPollTimer = null; } }

  /* ================= 渲染入口 ================= */
  async function bootData() {
    const [ov, sys] = await Promise.all([api('/api/overview'), api('/api/system')]);
    S.overview = ov; S.system = sys;
    updateSideMeta(ov);
  }
  function renderTokenGate() {
    setPage('需要访问令牌', '服务端启用了 --token，请填写后继续', '');
    setActiveNav('');
    $('#content').innerHTML = `<div class="card token-card">
      <div class="empty-icon">${icon('key', 24)}</div>
      <h2>输入访问令牌</h2>
      <p class="muted small">令牌在启动 <code>run.py web --token ...</code> 或环境变量 <code>DSPARK_WEB_TOKEN</code> 里设置；只保存在当前浏览器。</p>
      <input class="input" id="gate-token" type="password" placeholder="访问令牌" autocomplete="off">
      <button type="button" class="btn primary" data-act="gate-submit">${icon('check', 14)}继续</button>
    </div>`;
    setTimeout(() => { const g = $('#gate-token'); if (g) g.focus(); }, 60);
  }
  async function render() {
    const seq = ++renderSeq;
    stopAcctPoll();
    const r = parseHash();
    S.route = r;
    setActiveNav(r.view);
    try {
      if (!S.overview || !S.system) await bootData();
      if (r.view === 'overview') await viewOverview(seq);
      else if (r.view === 'accounts') await viewAccounts(seq);
      else if (r.view === 'account') await viewAccount(seq, r.name);
      else if (r.view === 'jobs') await viewJobs(seq, r.name);
      else if (r.view === 'logs') await viewLogs(seq, r.name);
      else if (r.view === 'settings') await viewSettings(seq);
      updateSideConnection(true, '已连接');
    } catch (e) {
      if (seq !== renderSeq) return;
      if (e instanceof ApiError && e.status === 401) { renderTokenGate(); updateSideConnection(false, '需要令牌'); return; }
      if (e instanceof ApiError && e.status === 0) updateSideConnection(false, '服务未连接');
      $('#content').innerHTML = `<div class="card empty" style="margin-top:8px"><div class="empty-icon">${icon('warn', 24)}</div><div class="empty-title">加载失败</div><div class="empty-desc">${esc(e.message || String(e))}</div><button type="button" class="btn tinted" data-act="refresh">${icon('refresh', 14)}重试</button></div>`;
    }
  }

  /* ================= 概览 ================= */
  async function viewOverview(seq) {
    const [ov, jobsRes] = await Promise.all([api('/api/overview'), api('/api/jobs')]);
    if (seq !== renderSeq) return;
    S.overview = ov; S.jobs = jobsRes.jobs;
    updateSideMeta(ov); updateNavBadge(jobsRes.jobs.filter((j) => j.state === 'running').length);
    setPage('概览', `${ov.today} · 所有数据都在本机，不经过任何服务器`, iconBtn('refresh', '刷新', 'refresh'));
    paintOverview();
  }
  function paintOverview() {
    const ov = S.overview; if (!ov) return;
    const accs = ov.accounts, running = ov.jobs_running;
    const totalTargets = accs.reduce((n, a) => n + a.targets_count, 0);
    const sentToday = accs.reduce((n, a) => n + a.sent_today, 0);
    const notify = (S.system && S.system.notify) || {};
    const content = $('#content');
    if (!accs.length) {
      content.innerHTML = emptyNoAccounts() + (ov.legacy_config ? legacyCallout() : '');
      return;
    }
    const lastRun = accs.map((a) => (a.last_run ? a.last_run.time : '')).filter(Boolean).sort().pop();
    const pct = totalTargets ? Math.round((sentToday / totalTargets) * 100) : 0;
    const feishuTxt = notify.feishu_configured ? `飞书 · ${notify.feishu_source === 'env' ? '环境变量' : '配置文件'}` : '未配置通知';
    let html = ov.legacy_config ? legacyCallout() : '';
    html += `<div class="stat-grid" style="margin-top:8px">
      ${statCard('user', 'blue', '账号', String(accs.length), `名单共 ${totalTargets} 人`)}
      ${statCard('spark', 'orange', '今日已发', `${sentToday}<i>/${totalTargets}</i>`, `完成度 ${pct}%`)}
      ${statCard('bolt', running ? 'blue' : 'gray', '运行中任务', String(running), running ? '点击「任务」看输出' : (lastRun ? `上次 ${relTime(lastRun)}` : '暂无运行记录'))}
      ${statCard('bell', notify.feishu_configured ? 'green' : 'gray', '通知', notify.feishu_configured ? '已配置' : '未配置', feishuTxt)}
    </div>`;
    html += `<section class="section"><div class="section-head"><h2>账号</h2><button type="button" class="link" data-act="new-account">${icon('plus', 12)}新建账号</button></div>
      <div class="acc-grid">${accs.map(accountCard).join('')}</div></section>`;
    const jobs = (S.jobs || []).slice(0, 4);
    html += `<section class="section"><div class="section-head"><h2>最近任务</h2><a class="link" href="#/jobs">全部任务 ${icon('chevR', 12)}</a></div>
      <div class="card">${jobs.length ? `<div class="list">${jobs.map(jobRowLink).join('')}</div>` : `<div class="empty sm"><div class="empty-desc">还没有任务。进入某个账号，点快捷操作开始。</div></div>`}</div></section>`;
    content.innerHTML = html;
  }
  function jobRowLink(j) {
    return `<a class="row clickable" href="#/jobs/${esc(j.id)}">
      <span class="icon-tile ${ACTION_TONE[j.action] || 'blue'}" style="width:28px;height:28px;border-radius:8px">${icon(ACTION_ICON[j.action] || 'bolt', 15)}</span>
      <span style="flex:1;min-width:0"><span style="display:block;font-weight:550">${esc(j.label)} <span class="muted small">· ${esc(j.account)}</span></span>
        <span class="muted small">${esc(fmtTime(j.started))} · 用时 ${fmtDur(j.duration)}</span></span>
      ${stateChip(j.state)}</a>`;
  }

  /* ================= 账号列表 ================= */
  async function viewAccounts(seq) {
    const ov = await api('/api/overview'); if (seq !== renderSeq) return;
    S.overview = ov; updateSideMeta(ov);
    setPage('账号', `${ov.accounts.length} 个账号 · 每个账号独立登录态与名单`,
      `${iconBtn('refresh', '刷新', 'refresh')}<button type="button" class="btn primary sm" data-act="new-account">${icon('plus', 13)}新建账号</button>`);
    $('#content').innerHTML = ov.accounts.length
      ? `<div class="acc-grid" style="margin-top:4px">${ov.accounts.map(accountCard).join('')}</div>`
      : emptyNoAccounts();
  }

  /* ================= 账号详情 ================= */
  async function viewAccount(seq, name) {
    if (!name) { location.hash = '#/accounts'; return; }
    const encName = enc(name);
    const [detail, jobsRes] = await Promise.all([
      api('/api/accounts/' + encName),
      api('/api/jobs?account=' + encName),
    ]);
    if (seq !== renderSeq) return;
    S.detail = detail; S.draft = clone(detail.config); S.draftDirty = false;
    S.accountJobs = jobsRes.jobs;
    if (S.activeJobAccount !== name) { S.activeJobAccount = name; S.activeJobId = null; S.job = null; }
    const running = jobsRes.jobs.find((j) => j.state === 'running');
    if (running) { S.activeJobId = running.id; S.job = running; }
    else if (S.activeJobId) {
      const found = jobsRes.jobs.find((j) => j.id === S.activeJobId);
      if (found) S.job = found; else { S.activeJobId = null; S.job = null; }
    }
    const a = detail.account;
    setPage(a.label || name, `accounts/${name}`,
      `${iconBtn('refresh', '刷新', 'refresh')}<a class="btn plain sm" href="#/accounts">${icon('chevL', 13)}账号列表</a>`);
    paintAccountAll();
    if (S.job && S.job.state === 'running') startAcctPoll();
  }

  function heroHtml() {
    const d = S.detail; if (!d) return '';
    const a = d.account; const last = a.last_run;
    const chips = [modeChip(a.mode), policyChip(a.policy), notifyChip(a),
      a.locked ? '<span class="chip orange"><span class="pulse"></span>运行中</span>' : '',
      a.has_profile ? '<span class="chip green">已登录</span>' : '<span class="chip gray">未登录</span>'].filter(Boolean).join('');
    return `<div class="card hero" id="hero-card">
      <div class="hero-main">
        <div class="avatar lg orange">${esc(initialOf(a.label || a.name))}</div>
        <div class="hero-text"><div class="hero-title">${esc(a.label || a.name)}<span class="muted">@${esc(a.name)}</span></div><div class="chip-row">${chips}</div></div>
      </div>
      <div class="hero-stats">
        <div class="hstat"><span class="hstat-v">${a.sent_today}<i>/${a.targets_count}</i></span><span class="hstat-l">今日已发</span></div>
        <div class="hstat"><span class="hstat-v">${last ? esc(relTime(last.time)) : '—'}</span><span class="hstat-l">上次运行</span></div>
        <div class="hstat"><span class="hstat-v">${last ? `${last.ok}${last.failed ? ` / ${last.failed}` : ''}` : '—'}</span><span class="hstat-l">${last && last.failed ? '成功 / 失败' : '成功'}</span></div>
      </div></div>`;
  }
  function quickActionsHtml() {
    const acts = (S.detail && S.detail.actions) || [];
    const name = S.detail ? S.detail.account.name : '';
    return `<section class="section"><div class="section-head"><h2>快捷操作</h2><span class="hint">串行执行 · 与定时任务通过账号锁互斥</span></div>
      <div class="action-grid">${acts.map((act) => `<button type="button" class="action-tile ${act.danger ? 'danger' : ''}" data-act="run-action" data-account="${esc(name)}" data-action="${esc(act.id)}">
        <span class="icon-tile ${ACTION_TONE[act.id] || 'blue'}">${icon(ACTION_ICON[act.id] || 'bolt', 17)}</span>
        <span class="tile-name">${esc(act.label)}</span><span class="tile-sub">${esc(act.desc)}</span>
        ${act.danger ? `<span class="tile-warn">${icon('shield', 11)}需确认</span>` : ''}
      </button>`).join('')}</div></section>`;
  }
  function targetsCardHtml() {
    const d = S.detail; const ids = (d && d.state && d.state.identities) || {};
    const list = (S.draft && S.draft.targets) || [];
    const rows = list.length ? list.map((t, i) => {
      const id = ids[t]; const bound = id && id.bound; const renamed = id && id.title && id.title !== t;
      return `<div class="row target-row">
        <span class="target-idx">${String(i + 1).padStart(2, '0')}</span>
        <span class="target-name" title="${esc(t)}">${esc(t)}</span>
        ${bound ? `<span class="chip teal" title="已记录稳定身份 sec_uid，对方改名会自动跟随${renamed ? '；当前昵称：' + esc(id.title) : ''}">${icon('link', 11)}${renamed ? esc(id.title) : '已绑定'}</span>` : ''}
        <button type="button" class="icon-btn danger" data-act="remove-target" data-name="${esc(t)}" title="从名单移除" aria-label="移除 ${esc(t)}">${icon('trash', 15)}</button>
      </div>`;
    }).join('') : '<div class="row muted">名单为空，先在下方加好友。</div>';
    return `<section class="section" id="targets-section"><div class="section-head"><h2>名单</h2><span class="hint">只发名单里的好友 · 增删后自动保存</span></div>
      <div class="card" id="targets-card"><div class="list">${rows}</div>
        <div class="row add-row"><input class="input" id="new-target" placeholder="好友昵称或备注（页面显示什么就写什么）" maxlength="64" autocomplete="off" enterkeyhint="done">
          <button type="button" class="btn tinted" data-act="add-target">${icon('plus', 13)}添加</button></div></div></section>`;
  }
  function swHtml(key, label) {
    const o = S.draft.options;
    return `<button type="button" class="switch" role="switch" aria-checked="${o[key] ? 'true' : 'false'}" data-act="toggle-opt" data-key="${key}" aria-label="${esc(label || key)}"></button>`;
  }
  function formHtml() {
    const o = S.draft.options, d = S.draft;
    const seg = (key, opts) => `<div class="seg" data-seg="${key}">${opts.map(([v, label]) => `<button type="button" data-act="set-opt" data-key="${key}" data-value="${v}" aria-selected="${o[key] === v ? 'true' : 'false'}">${label}</button>`).join('')}</div>`;
    return `<div class="card form" id="cfg-form">
      <div class="form-row"><label for="f-label">账号标签</label><div class="form-ctl"><input class="input" id="f-label" maxlength="40" value="${esc(d.label)}" placeholder="通知里显示的名字"></div></div>
      <div class="form-row"><label>发送内容</label><div class="form-ctl">${seg('mode', [['sticker', '续火花贴纸'], ['text', '文字话术']])}</div></div>
      <div class="form-row ${o.mode === 'text' ? '' : 'hide'}" id="row-messages"><label for="f-messages">文字话术</label><div class="form-ctl stack"><textarea class="input" id="f-messages" rows="4" placeholder="每行一条，随机发送">${esc((d.messages || []).join('\n'))}</textarea><span class="hint">每行一条；支持 {greet} {date} {time} {weekday}</span></div></div>
      <div class="form-row"><label>发送策略</label><div class="form-ctl">${seg('policy', [['at_risk', '仅风险'], ['all', '名单全发']])}</div></div>
      <div class="form-row"><label for="f-max_targets">单次上限</label><div class="form-ctl"><input class="input num" id="f-max_targets" type="number" min="1" max="100" step="1" value="${o.max_targets}"><span class="hint">名单超过上限的靠后不发</span></div></div>
      <div class="form-row"><label>好友间隔（秒）</label><div class="form-ctl"><input class="input num" id="f-delay-min" type="number" min="0" max="600" step="1" value="${o.delay_sec[0]}"><span class="delay-sep">至</span><input class="input num" id="f-delay-max" type="number" min="0" max="600" step="1" value="${o.delay_sec[1]}"><span class="hint">随机等待，越大越像真人</span></div></div>
      <div class="form-row"><label>运行通知</label><div class="form-ctl">${swHtml('notify', '运行通知')}<span class="hint">跑完推一条小结</span></div></div>
      <div class="form-row"><label>通知方式</label><div class="form-ctl">${seg('notify_backend', [['auto', '自动'], ['feishu', '飞书'], ['webhook', 'Webhook'], ['none', '关闭']])}</div></div>
      <div class="form-row ${(o.notify_backend === 'webhook' || o.notify_backend === 'auto') ? '' : 'hide'}" id="row-webhook"><label for="f-webhook_url">Webhook 地址</label><div class="form-ctl"><input class="input" id="f-webhook_url" value="${esc(o.webhook_url)}" placeholder="https://…（收到 POST {&quot;text&quot;: &quot;…&quot;}）" maxlength="300"></div></div>
      <div class="form-row"><label>空跑也通知</label><div class="form-ctl">${swHtml('notify_always', '空跑也通知')}<span class="hint">名单为空或全部跳过时也推送</span></div></div>
      <div class="form-row"><label>无头模式</label><div class="form-ctl">${swHtml('headless', '无头模式')}<span class="hint">关闭后调试时会弹出浏览器窗口</span></div></div>
      <div class="form-row"><label for="f-login_timeout">扫码等待（秒）</label><div class="form-ctl"><input class="input num" id="f-login_timeout" type="number" min="15" max="1800" step="15" value="${o.login_timeout}"></div></div>
      <div class="form-row"><label>自动恢复登录</label><div class="form-ctl">${swHtml('auto_relogin', '自动恢复登录')}<span class="hint">失效时先搬 Firefox cookie，再推送二维码</span></div></div>
      <div class="form-foot">
        <button type="button" class="btn ghost" data-act="reset-config">${icon('refresh', 13)}还原</button>
        <button type="button" class="btn primary" data-act="save-config">${icon('check', 14)}保存设置</button>
      </div></div>`;
  }
  function logsCardHtml() {
    const d = S.detail; if (!d) return '';
    const files = d.logs || [];
    return `<section class="section" id="logs-section"><div class="section-head"><h2>最近日志与截图</h2><a class="link" href="#/logs/${enc(d.account.name)}">全部日志 ${icon('chevR', 12)}</a></div>
      <div class="card" id="logs-card">${files.length ? `<div class="list">${files.slice(0, 6).map((f) => logRowHtml(f, d.account.name)).join('')}</div>`
        : '<div class="empty sm"><div class="empty-desc">还没有日志文件，跑一次只读计划后这里会出现记录。</div></div>'}</div></section>`;
  }
  function logRowHtml(f, account) {
    return `<div class="row clickable" data-act="view-log" data-account="${esc(account)}" data-path="${esc(f.path)}">
      <span class="icon-tile ${f.kind === 'image' ? 'teal' : 'gray'}" style="width:26px;height:26px;border-radius:8px">${icon(f.kind === 'image' ? 'image' : 'doc', 14)}</span>
      <span style="flex:1;min-width:0"><span style="display:block;font-family:var(--mono);font-size:12px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${esc(f.path)}</span>
        <span class="muted small">${esc(fmtTime(f.mtime))} · ${fmtBytes(f.size)}</span></span>
      <span class="chev">${icon('eye', 15)}</span></div>`;
  }
  function lastRunCardHtml() {
    const d = S.detail; if (!d) return '';
    const st = d.state || {}; const last = st.last_run; const sent = st.sent_today || [];
    let inner = '';
    if (sent.length) {
      inner += `<div class="row" style="flex-wrap:wrap;gap:6px"><span class="muted small" style="flex:none">今日已发</span>${sent.map((n) => `<span class="chip green">${esc(n)}</span>`).join('')}</div>`;
    }
    if (last) {
      const items = (last.items || []).map((it) => `<div class="row"><span class="dot ${it.ok ? 'ok' : 'off'}"></span><span style="flex:1;min-width:0">${esc(it.target)}</span><span class="muted small">${esc(it.text || (it.ok ? '已发' : '失败'))}</span></div>`).join('');
      const skipped = (last.skipped_items || []).map((it) => `<div class="row"><span class="chip gray">跳过</span><span style="flex:1;min-width:0">${esc(it.target)}</span><span class="muted small">${esc(it.why)}</span></div>`).join('');
      inner += `<div class="list">
        <div class="kv"><span class="k">上次运行</span><span class="v">${esc(fmtFull(last.time))}${last.dry_run ? ' <span class="chip orange">演练</span>' : ''}</span></div>
        <div class="kv"><span class="k">结果</span><span class="v"><span class="chip green">成功 ${last.ok}</span>${last.failed ? `<span class="chip red">失败 ${last.failed}</span>` : ''}${last.skipped ? `<span class="chip gray">跳过 ${last.skipped}</span>` : ''}</span></div>
        ${items}${skipped}</div>`;
    }
    if (!inner) inner = '<div class="empty sm"><div class="empty-desc">今天还没有发送记录。先跑「只读计划」看今天会发给谁。</div></div>';
    return `<section class="section" id="last-run-section"><div class="section-head"><h2>今日状态与上次运行</h2><span class="hint">账本与最近一次结果</span></div><div class="card">${inner}</div></section>`;
  }
  function jobSectionHtml() {
    const j = S.job;
    const host = j ? jobCardInner(j) : `<div class="card"><div class="empty sm"><div class="empty-desc">还没有通过控制台启动任务。点上面的快捷操作开始；输出会实时显示在这里。</div></div></div>`;
    return `<section class="section" id="job-section"><div class="section-head"><h2>任务输出</h2>${j ? '<button type="button" class="link" data-act="dismiss-job">收起</button>' : '<a class="link" href="#/jobs">全部任务 ' + icon('chevR', 12) + '</a>'}</div>
      <div id="job-card-host">${host}</div></section>`;
  }
  function jobCardInner(j) {
    const tone = stateTone(j.state);
    return `<div class="card job-card">
      <div class="job-head">
        <div class="job-title"><span class="icon-tile ${ACTION_TONE[j.action] || 'blue'}">${icon(ACTION_ICON[j.action] || 'bolt', 16)}</span>
          <div><div class="job-name">${esc(j.label || j.action)} <span class="muted">· ${esc(j.account)}</span></div>
            <div class="job-meta">${esc(fmtFull(j.started))} · 用时 ${fmtDur(j.duration)}${j.returncode !== null && j.returncode !== undefined ? ` · 退出码 ${j.returncode}` : ''}${j.error ? ` · ${esc(j.error)}` : ''}</div></div>
        </div>
        <div class="job-head-right">${stateChip(j.state)}${j.state === 'running' ? `<button type="button" class="btn danger sm" data-act="cancel-job" data-id="${esc(j.id)}">${icon('stop', 12)}停止</button>` : ''}</div>
      </div>
      ${j.action === 'login' && j.state === 'running' ? `<div class="qr-wrap"><img class="qr-img" id="qr-img" alt="登录二维码"><div class="qr-meta"><strong>用抖音 App 扫码登录</strong><span>打开「扫一扫」，或保存图片后从相册选择；二维码过期会自动刷新。</span><span>任务会等到超时（默认 300 秒），也可以点「停止」。</span></div></div>` : ''}
      <pre class="term" id="job-term">${esc(j.output || '（等待输出…）')}</pre>
    </div>`;
  }
  function wireQrImg(img, account) {
    if (!img) return;
    img.addEventListener('error', () => img.classList.add('hide'));
    img.addEventListener('load', () => img.classList.remove('hide'));
    img.dataset.ts = String(Date.now());
    img.src = qrUrl(account);
  }
  function wireJobSection() {
    const t = $('#job-term'); if (t) t.scrollTop = t.scrollHeight;
    const img = $('#qr-img');
    if (img) wireQrImg(img, (S.route && S.route.name) || (S.detail && S.detail.account.name) || '');
  }
  function paintAccountAll() {
    const d = S.detail; if (!d) return;
    $('#content').innerHTML = `${heroHtml()}
      ${quickActionsHtml()}
      ${jobSectionHtml()}
      ${targetsCardHtml()}
      <section class="section"><div class="section-head"><h2>设置</h2><span class="hint">保存后立即生效 · 改完建议先跑一次只读计划</span></div>${formHtml()}</section>
      ${lastRunCardHtml()}
      ${logsCardHtml()}`;
    wireJobSection();
    updateFormVisibility();
  }
  const paintHero = () => { const el = $('#hero-card'); if (el) el.outerHTML = heroHtml(); };
  const paintTargets = () => { const el = $('#targets-section'); if (el) el.outerHTML = targetsCardHtml(); };
  const paintLogs = () => { const el = $('#logs-section'); if (el) el.outerHTML = logsCardHtml(); };
  const paintLastRun = () => { const el = $('#last-run-section'); if (el) el.outerHTML = lastRunCardHtml(); };
  function paintJobSection() {
    const el = $('#job-section');
    if (el) el.outerHTML = jobSectionHtml();
    wireJobSection();
  }
  function updateFormVisibility() {
    if (!S.draft) return;
    const o = S.draft.options;
    const r1 = $('#row-messages'); if (r1) r1.classList.toggle('hide', o.mode !== 'text');
    const r2 = $('#row-webhook'); if (r2) r2.classList.toggle('hide', !(o.notify_backend === 'webhook' || o.notify_backend === 'auto'));
  }
  function updateSegmentAndSwitchUI() {
    if (!S.draft) return;
    $$('.seg[data-seg]').forEach((seg) => {
      const key = seg.dataset.seg; if (key === 'appearance') return;
      seg.querySelectorAll('button').forEach((b) => b.setAttribute('aria-selected', S.draft.options[key] === b.dataset.value ? 'true' : 'false'));
    });
    $$('.switch[data-key]').forEach((sw) => sw.setAttribute('aria-checked', S.draft.options[sw.dataset.key] ? 'true' : 'false'));
  }
  function setOption(key, value) {
    if (!S.draft) return;
    S.draft.options[key] = value; S.draftDirty = true;
    updateSegmentAndSwitchUI(); updateFormVisibility();
  }
  function toggleOption(key) {
    if (!S.draft) return;
    S.draft.options[key] = !S.draft.options[key]; S.draftDirty = true;
    updateSegmentAndSwitchUI(); updateFormVisibility();
  }

  async function runAction(name, actionId) {
    const act = ((S.detail && S.detail.actions) || []).find((a) => a.id === actionId);
    if (act && act.danger) {
      const ok = await confirmSheet({
        title: '确认发送？',
        desc: `将按「${(S.detail && S.detail.account.label) || name}」的配置真实发送今天的续火花；页面出现风控词会立刻停手，不会重发。`,
        confirmLabel: '立即发送', danger: true,
      });
      if (!ok) return;
    }
    if (S.job && S.job.state === 'running') { toast('当前任务还在运行，先等它结束或点「停止」', 'err'); return; }
    const body = { action: actionId };
    if (act && act.danger) body.confirm = true;
    try {
      const job = await api(`/api/accounts/${enc(name)}/run`, { method: 'POST', body });
      S.activeJobId = job.id; S.job = job;
      S.accountJobs = [job, ...(S.accountJobs || [])];
      paintJobSection();
      toast(`已启动：${job.label}`, 'ok', 1600);
      startAcctPoll();
      const sec = $('#job-section'); if (sec && sec.scrollIntoView) sec.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    } catch (e) { toast(e.message, 'err', 3400); }
  }
  async function cancelJob(id) {
    try {
      const j = await api(`/api/jobs/${enc(id)}/cancel`, { method: 'POST' });
      S.job = j;
      const host = $('#job-card-host');
      if (host) host.innerHTML = jobCardInner(j);
      const t = $('#job-term'); if (t) t.scrollTop = t.scrollHeight;
      toast('已请求停止', 'info');
    } catch (e) { toast(e.message, 'err'); }
  }
  function updateJobDom(jd) {
    const host = $('#job-card-host'); if (!host) return;
    const oldTerm = host.querySelector('.term');
    const stick = !oldTerm || (oldTerm.scrollHeight - oldTerm.scrollTop - oldTerm.clientHeight < 80);
    host.innerHTML = jobCardInner(jd);
    const t = host.querySelector('.term'); if (t && stick) t.scrollTop = t.scrollHeight;
    const img = host.querySelector('#qr-img');
    if (img) wireQrImg(img, jd.account);
  }
  function startAcctPoll() {
    stopAcctPoll();
    acctPollTimer = setInterval(pollAccountJob, 1200);
  }
  async function pollAccountJob() {
    if (!S.activeJobId || !S.route || S.route.view !== 'account') return;
    try {
      const jd = await api('/api/jobs/' + enc(S.activeJobId));
      const prevState = S.job ? S.job.state : 'running';
      S.job = jd;
      updateJobDom(jd);
      if (prevState === 'running' && jd.state !== 'running') {
        stopAcctPoll();
        toast(jd.state === 'done' ? `任务完成：${jd.label}` : jd.state === 'cancelled' ? '任务已取消' : `任务结束（退出码 ${jd.returncode}）`, jd.state === 'done' ? 'ok' : 'info', 2600);
        await reloadAccountKeepDraft();
      }
    } catch (e) {
      if (e instanceof ApiError && (e.status === 404 || e.status === 400)) { stopAcctPoll(); S.activeJobId = null; }
    }
  }
  async function reloadAccountKeepDraft() {
    const name = S.detail && S.detail.account.name; if (!name) return;
    try {
      const [detail, jobsRes] = await Promise.all([
        api('/api/accounts/' + enc(name)),
        api('/api/jobs?account=' + enc(name)),
      ]);
      if (!S.detail || S.detail.account.name !== name) return;
      S.detail = detail; S.accountJobs = jobsRes.jobs;
      if (!S.draftDirty) { S.draft = clone(detail.config); }
      paintHero(); paintTargets(); paintLogs(); paintLastRun();
      const host = $('#job-card-host');
      if (host && S.job) { host.innerHTML = jobCardInner(S.job); const t = $('#job-term'); if (t) t.scrollTop = t.scrollHeight; }
    } catch (e) { /* 忽略瞬时错误，下次轮询再试 */ }
  }
  async function saveConfig(btn) {
    if (!S.detail || !S.draft) return;
    const d = S.draft;
    const payload = {
      label: d.label,
      targets: d.targets,
      messages: (d.messages || []).map((s) => String(s).trim()).filter(Boolean),
      options: { ...d.options, delay_sec: [Number(d.options.delay_sec[0]), Number(d.options.delay_sec[1])] },
    };
    if (btn) btn.disabled = true;
    try {
      const res = await api('/api/accounts/' + enc(S.detail.account.name) + '/config', { method: 'PUT', body: payload });
      S.detail = res; S.draft = clone(res.config); S.draftDirty = false;
      paintAccountAll();
      toast('设置已保存', 'ok');
    } catch (e) { toast(e.message, 'err', 3600); }
    finally { if (btn) btn.disabled = false; }
  }
  async function persistTargets(newTargets) {
    const name = S.detail ? S.detail.account.name : ''; if (!name) return;
    const before = S.draft.targets.slice();
    S.draft.targets = newTargets;
    try {
      const res = await api('/api/accounts/' + enc(name) + '/config', { method: 'PUT', body: { targets: newTargets } });
      S.detail.account = res.account;
      if (S.detail.config) S.detail.config.targets = res.config.targets;
      if (S.detail.state) S.detail.state.identities = res.state.identities;
      S.draft.targets = res.config.targets.slice();
      paintTargets(); paintHero();
      toast('名单已保存', 'ok', 1500);
    } catch (e) {
      S.draft.targets = before; paintTargets(); toast(e.message, 'err', 3400);
    }
  }
  async function addTarget() {
    const inp = $('#new-target'); if (!inp || !S.draft) return;
    const v = inp.value.trim(); if (!v) return;
    if (S.draft.targets.includes(v)) { toast('名单里已经有这个名字', 'err'); return; }
    if (S.draft.targets.length >= 200) { toast('名单已到上限 200 人', 'err'); return; }
    await persistTargets([...S.draft.targets, v]);
    const n2 = $('#new-target'); if (n2) n2.focus();
  }
  async function removeTarget(name) {
    if (!S.draft) return;
    const ok = await confirmSheet({ title: `移除「${name}」？`, desc: '只是从名单里去掉，不会退出会话也不会删除聊天记录；之后不再给它续火花。', confirmLabel: '移除', danger: true });
    if (!ok) return;
    await persistTargets(S.draft.targets.filter((t) => t !== name));
  }

  /* ================= 任务页 ================= */
  async function viewJobs(seq, wantedId) {
    const res = await api('/api/jobs'); if (seq !== renderSeq) return;
    S.jobs = res.jobs;
    if (wantedId && S.jobs.some((j) => j.id === wantedId)) S.jobId = wantedId;
    else if (!S.jobId || !S.jobs.some((j) => j.id === S.jobId)) S.jobId = S.jobs.length ? S.jobs[0].id : null;
    S.jobDetail = null;
    if (S.jobId) { try { S.jobDetail = await api('/api/jobs/' + enc(S.jobId)); } catch (e) { S.jobDetail = null; } }
    if (seq !== renderSeq) return;
    setPage('任务', '通过控制台启动的任务（保留最近 40 个）· 与定时任务互斥，不会并发', iconBtn('refresh', '刷新', 'refresh'));
    paintJobsView();
  }
  function jobsListInner() {
    if (!S.jobs.length) return `<div class="empty sm"><div class="empty-icon">${icon('bolt', 22)}</div><div class="empty-desc">还没有任务。去「账号」页点一个快捷操作试试。</div></div>`;
    return S.jobs.map((j) => `<a class="job-row ${j.id === S.jobId ? 'active' : ''}" href="#/jobs/${esc(j.id)}">
      <span class="icon-tile ${ACTION_TONE[j.action] || 'blue'}" style="width:28px;height:28px;border-radius:8px">${icon(ACTION_ICON[j.action] || 'bolt', 15)}</span>
      <span class="job-row-main"><span class="job-row-title" style="display:block">${esc(j.label)} · ${esc(j.account)}</span>
        <span class="job-row-sub" style="display:block">${esc(fmtTime(j.started))} · ${fmtDur(j.duration)}</span></span>
      ${stateChip(j.state)}</a>`).join('');
  }
  function paintJobsView() {
    if (!S.route || S.route.view !== 'jobs') return;
    const content = $('#content'); if (!content) return;
    content.innerHTML = `<div class="jobs-layout">
      <div class="card jobs-list" id="jobs-list">${jobsListInner()}</div>
      <div id="job-detail">${S.jobDetail ? jobCardInner(S.jobDetail) : '<div class="card card-pad empty sm"><div class="empty-desc">选择一个任务查看输出</div></div>'}</div>
    </div>`;
    const t = $('#job-detail .term'); if (t) t.scrollTop = t.scrollHeight;
    const img = $('#job-detail #qr-img');
    if (img && S.jobDetail) wireQrImg(img, S.jobDetail.account);
  }

  /* ================= 日志页 ================= */
  async function viewLogs(seq, wanted) {
    const ov = await api('/api/overview'); if (seq !== renderSeq) return;
    S.overview = ov; updateSideMeta(ov);
    setPage('日志', '每个账号的日志与截图（只读，最多列出最近 200 个文件）', iconBtn('refresh', '刷新', 'refresh'));
    const accs = ov.accounts;
    if (!accs.length) { $('#content').innerHTML = emptyNoAccounts(); return; }
    let acc = wanted || S.logAccount;
    if (!acc || !accs.some((a) => a.name === acc)) acc = accs[0].name;
    if (acc !== S.logAccount) { S.logAccount = acc; S.logSel = null; S.logContent = null; S.logImage = false; }
    const res = await api(`/api/accounts/${enc(acc)}/logs`); if (seq !== renderSeq) return;
    S.logs = res.files || [];
    if (S.logSel && !S.logs.some((f) => f.path === S.logSel)) { S.logSel = null; S.logContent = null; }
    if (!S.logSel && S.logs.length) S.logSel = S.logs[0].path;
    $('#content').innerHTML = logsPageHtml(accs, acc);
    paintLogPreview();
    if (S.logSel && S.logContent === null) await openLogFile(S.logSel);
  }
  function logsPageHtml(accs, acc) {
    const seg = accs.length <= 5
      ? `<div class="seg">${accs.map((a) => `<button type="button" data-act="log-account" data-name="${esc(a.name)}" aria-selected="${a.name === acc ? 'true' : 'false'}">${esc(a.label || a.name)}</button>`).join('')}</div>`
      : `<select class="input" id="log-account-select" aria-label="账号">${accs.map((a) => `<option value="${esc(a.name)}" ${a.name === acc ? 'selected' : ''}>${esc(a.label || a.name)}</option>`).join('')}</select>`;
    const files = S.logs || [];
    const rows = files.length ? files.map((f) => `<button type="button" class="log-file ${f.path === S.logSel ? 'active' : ''}" data-act="log-file" data-path="${esc(f.path)}">
        <span class="icon-tile ${f.kind === 'image' ? 'teal' : 'gray'}" style="width:26px;height:26px;border-radius:8px">${icon(f.kind === 'image' ? 'image' : 'doc', 14)}</span>
        <span class="log-file-main"><span class="log-file-name">${esc(f.path)}</span><span class="log-file-meta" style="display:block">${esc(fmtTime(f.mtime))} · ${fmtBytes(f.size)}</span></span></button>`).join('')
      : '<div class="empty sm"><div class="empty-desc">这个账号还没有日志文件。</div></div>';
    return `<div class="logs-accounts">${seg}</div>
      <div class="logs-layout">
        <div class="card log-files" id="log-files">${rows}</div>
        <div class="card log-preview" id="log-preview"></div>
      </div>`;
  }
  function paintLogPreview() {
    const el = $('#log-preview'); if (!el) return;
    if (!S.logSel) {
      el.innerHTML = `<div class="empty sm" style="min-height:200px"><div class="empty-icon">${icon('doc', 22)}</div><div class="empty-desc">从左侧选一个日志或截图查看</div></div>`;
      return;
    }
    const head = `<div class="log-preview-head"><span class="log-preview-name">${esc(S.logSel)}</span><button type="button" class="btn sm plain" data-act="close-log">${icon('xmark', 12)}关闭</button></div>`;
    if (S.logImage) el.innerHTML = head + `<div class="img-wrap"><img alt="${esc(S.logSel)}" src="${esc(S.logContent)}"></div>`;
    else el.innerHTML = head + `<pre class="term" style="max-height:60vh">${esc(S.logContent || '')}</pre>`;
  }
  async function openLogFile(path) {
    const name = S.logAccount; if (!name) return;
    S.logSel = path;
    $$('#log-files .log-file').forEach((b) => b.classList.toggle('active', b.dataset.path === path));
    const meta = (S.logs || []).find((f) => f.path === path);
    if (meta && meta.kind === 'image') {
      S.logImage = true; S.logContent = fileUrl(name, path); paintLogPreview(); return;
    }
    S.logImage = false; S.logContent = null;
    paintLogPreview();
    try {
      const res = await fetch(fileUrl(name, path), { cache: 'no-store' });
      if (!res.ok) throw new Error('读取失败（HTTP ' + res.status + '）');
      S.logContent = await res.text();
    } catch (e) { S.logContent = '（' + (e.message || '读取失败') + '）'; }
    if (S.logSel === path) paintLogPreview();
  }

  /* ================= 设置页 ================= */
  async function viewSettings(seq) {
    const sys = await api('/api/system'); if (seq !== renderSeq) return;
    S.system = sys;
    setPage('设置', '本机运行状态、通知与外观', iconBtn('refresh', '刷新', 'refresh'));
    const n = sys.notify || {};
    const feishu = n.feishu_configured
      ? `<span class="chip green">${icon('check', 11)}已配置</span><span class="muted small">来源：${n.feishu_source === 'env' ? '环境变量' : '配置文件'}</span>`
      : `<span class="chip gray">未配置</span><span class="muted small" style="display:block;max-width:420px">设 FEISHU_APP_ID / FEISHU_APP_SECRET / FEISHU_CHAT_ID，或写入 ~/.config/douyin-spark/notify.json</span>`;
    const pw = sys.playwright ? `<span class="chip green">${icon('check', 11)}已安装</span>` : '<span class="chip red">未安装</span>';
    const br = sys.browser_installed ? `<span class="chip green">${icon('check', 11)}已下载</span>` : '<span class="chip orange">未下载 · 运行 bash bootstrap.sh</span>';
    const theme = localStorage.getItem('spark.theme') || 'auto';
    const appearance = `<div class="seg" data-seg="appearance">
      <button type="button" data-act="set-appearance" data-value="auto" aria-selected="${theme === 'auto' ? 'true' : 'false'}">自动</button>
      <button type="button" data-act="set-appearance" data-value="light" aria-selected="${theme === 'light' ? 'true' : 'false'}">浅色</button>
      <button type="button" data-act="set-appearance" data-value="dark" aria-selected="${theme === 'dark' ? 'true' : 'false'}">深色</button></div>`;
    $('#content').innerHTML = `
      <section class="section" style="margin-top:4px"><div class="section-head"><h2>关于</h2></div>
        <div class="card">
          <div class="kv"><span class="k">版本</span><span class="v">douyin-spark v${esc(sys.version)}</span></div>
          <div class="kv"><span class="k">Python</span><span class="v">${esc(sys.python)} · ${esc(sys.platform)}</span></div>
          <div class="kv"><span class="k">Playwright 包</span><span class="v">${pw}</span></div>
          <div class="kv"><span class="k">Chromium 浏览器</span><span class="v">${br}</span></div>
          <div class="kv"><span class="k">界面资源</span><span class="v">${sys.ui_available ? 'ui/ 已就绪' : '缺失'}</span></div>
        </div></section>
      <section class="section"><div class="section-head"><h2>通知</h2><span class="hint">凭据只从环境变量或用户配置目录读取</span></div>
        <div class="card">
          <div class="kv"><span class="k">飞书凭据</span><span class="v" style="flex-wrap:wrap;justify-content:flex-end">${feishu}</span></div>
          <div class="kv"><span class="k">通知配置文件</span><span class="v">${n.notify_config_file ? '~/.config/douyin-spark/notify.json 存在' : '不存在'}</span></div>
          <div class="kv"><span class="k">可用后端</span><span class="v">feishu · webhook · none</span></div>
        </div></section>
      <section class="section"><div class="section-head"><h2>访问令牌</h2><span class="hint">${sys.token_required ? '服务端已启用' : '服务端未启用'}</span></div>
        <div class="card">
          <div class="kv"><span class="k">说明</span><span class="v muted" style="font-weight:400;max-width:520px;display:block;text-align:right">启动时加 <code>--token</code> 或环境变量 <code>DSPARK_WEB_TOKEN</code> 后，/api/* 都需要令牌；令牌只保存在本浏览器 localStorage。</span></div>
          <div class="kv"><span class="k">本机令牌</span><span class="v"><input class="input sm" id="set-token" type="password" style="width:190px" placeholder="${S.token ? '已设置（留空不改）' : '未设置'}" autocomplete="off"><button type="button" class="btn sm tinted" data-act="token-save">保存</button><button type="button" class="btn sm ghost" data-act="token-clear">清除</button></span></div>
        </div></section>
      <section class="section"><div class="section-head"><h2>外观</h2></div>
        <div class="card"><div class="kv"><span class="k">主题</span><span class="v">${appearance}</span></div></div></section>
      <section class="section"><div class="section-head"><h2>风险提示</h2></div>
        <div class="card pad">
          <div style="display:flex;gap:10px;align-items:flex-start">
            <span class="icon" style="color:var(--orange);margin-top:2px">${icon('warn', 18)}</span>
            <ul class="risk-list">
              <li><b>平台协议风险</b>：抖音用户协议不允许程序模拟操作，账号有被限流/风控的可能；本项目不保证零风险。</li>
              <li><b>只发熟人</b>：只给本来就天天聊的固定好友发，不要群发陌生人或改成营销话术。</li>
              <li><b>保持克制</b>：默认好友间隔 8–20 秒、单次人数上限、遇风控词立刻停手——请不要调激进。</li>
              <li><b>串行运行</b>：同一账号同一时刻只允许一个任务（控制台与定时任务通过账号文件锁互斥）。</li>
            </ul>
          </div></div></section>`;
  }

  /* ================= 新建账号 ================= */
  function openCreateAccount() {
    openModal({
      title: '新建账号',
      desc: '给每个抖音号建一个独立目录：登录态、名单、账本互不影响。',
      body: `<div class="field"><label for="m-acc-name">账号目录名</label><input class="input" id="m-acc-name" placeholder="me（小写字母 / 数字 / - / _）" maxlength="24" autocomplete="off"></div>
        <div class="field"><label for="m-acc-label">显示标签</label><input class="input" id="m-acc-label" placeholder="默认与目录名相同" maxlength="40" autocomplete="off"></div>
        <div class="field"><label for="m-acc-targets">初始名单（每行一个，可留空）</label><textarea class="input" id="m-acc-targets" rows="4" placeholder="好友A&#10;好友B"></textarea></div>`,
      actions: [
        { label: '取消', kind: 'plain', attrs: 'data-act="modal-close"' },
        { label: '创建账号', kind: 'primary', attrs: 'data-act="create-account-submit"' },
      ],
    });
  }
  async function submitCreateAccount(btn) {
    const name = (($('#m-acc-name') || {}).value || '').trim();
    const label = (($('#m-acc-label') || {}).value || '').trim();
    const rawTargets = (($('#m-acc-targets') || {}).value || '');
    const targets = rawTargets.split('\n').map((s) => s.trim()).filter(Boolean);
    if (!name) { toast('请填写账号目录名', 'err'); return; }
    if (btn) btn.disabled = true;
    try {
      const res = await api('/api/accounts', { method: 'POST', body: { name, label: label || name, targets } });
      closeModal();
      S.overview = null;
      toast(`已创建账号：${res.account.label}`, 'ok');
      go('#/accounts/' + enc(name));
    } catch (e) { toast(e.message, 'err', 3600); }
    finally { if (btn) btn.disabled = false; }
  }

  /* ================= 令牌 ================= */
  function applyToken(tok) {
    S.token = (tok || '').trim();
    if (S.token) localStorage.setItem('spark.token', S.token); else localStorage.removeItem('spark.token');
  }
  async function submitGate() {
    const inp = $('#gate-token'); if (!inp) return;
    const v = inp.value.trim(); if (!v) { toast('请输入访问令牌', 'err'); return; }
    applyToken(v); S.overview = null; S.system = null;
    try {
      await bootData();
      toast('令牌已生效', 'ok');
      location.hash = '#/overview'; render();
    } catch (e) {
      applyToken('');
      toast(e.status === 401 ? '令牌不正确' : (e.message || '连接失败'), 'err', 3200);
      renderTokenGate();
    }
  }
  async function submitTokenFromSettings() {
    const inp = $('#set-token'); if (!inp) return;
    const v = inp.value.trim();
    if (!v) { toast('请输入令牌内容', 'info'); return; }
    applyToken(v); S.overview = null; S.system = null;
    try { await bootData(); toast('令牌已生效', 'ok'); render(); }
    catch (e) { toast(e.status === 401 ? '令牌不正确' : (e.message || '连接失败'), 'err'); }
  }
  function clearToken() {
    applyToken(''); S.overview = null; S.system = null;
    toast('已清除本机保存的令牌', 'ok');
    render();
  }

  /* ================= 轮询 ================= */
  async function tick() {
    if (document.hidden) return;
    if (!$('#content') || $('#gate-token')) return;
    try {
      const jobsRes = await api('/api/jobs');
      const running = jobsRes.jobs.filter((j) => j.state === 'running').length;
      updateNavBadge(running);
      const r = S.route || parseHash();
      if (r.view === 'jobs') {
        S.jobs = jobsRes.jobs;
        if (S.jobId && !S.jobs.some((j) => j.id === S.jobId)) S.jobId = S.jobs.length ? S.jobs[0].id : null;
        if (S.jobId) { try { S.jobDetail = await api('/api/jobs/' + enc(S.jobId)); } catch (e) { S.jobDetail = null; } }
        else S.jobDetail = null;
        paintJobsView();
      } else if (r.view === 'overview' && S.overview && running !== (S.overview.jobs_running || 0)) {
        S.overview = await api('/api/overview');
        paintOverview();
      } else if (r.view === 'accounts' && running > 0) {
        const ov = await api('/api/overview'); S.overview = ov;
        const content = $('#content');
        if (content && r.view === 'accounts') content.innerHTML = `<div class="acc-grid" style="margin-top:4px">${ov.accounts.map(accountCard).join('')}</div>`;
      }
    } catch (e) {
      if (e instanceof ApiError && e.status === 0) updateSideConnection(false, '服务未连接');
    }
  }

  /* ================= 事件绑定 ================= */
  function bindEvents() {
    document.addEventListener('click', async (ev) => {
      const el = ev.target.closest('[data-act]');
      if (!el) return;
      const act = el.dataset.act;
      try {
        switch (act) {
          case 'modal-backdrop':
            if (ev.target === el) { if (S.modalResolve) S.modalResolve(false); else closeModal(); }
            break;
          case 'modal-close': {
            const v = el.dataset.reason === '1';
            if (S.modalResolve) S.modalResolve(v); else closeModal();
            break;
          }
          case 'refresh': render(); break;
          case 'new-account': openCreateAccount(); break;
          case 'create-account-submit': await submitCreateAccount(el); break;
          case 'run-action': {
            const prev = el.disabled; el.disabled = true;
            try { await runAction(el.dataset.account, el.dataset.action); }
            finally { if (document.body.contains(el)) el.disabled = prev; }
            break;
          }
          case 'cancel-job': await cancelJob(el.dataset.id); break;
          case 'dismiss-job': S.job = null; S.activeJobId = null; stopAcctPoll(); paintJobSection(); break;
          case 'set-opt': setOption(el.dataset.key, el.dataset.value); break;
          case 'toggle-opt': toggleOption(el.dataset.key); break;
          case 'set-appearance': setAppearance(el.dataset.value); break;
          case 'gate-submit': await submitGate(); break;
          case 'token-save': await submitTokenFromSettings(); break;
          case 'token-clear': clearToken(); break;
          case 'save-config': await saveConfig(el); break;
          case 'reset-config':
            if (S.detail) { S.draft = clone(S.detail.config); S.draftDirty = false; paintAccountAll(); toast('已还原为已保存的配置', 'info'); }
            break;
          case 'add-target': await addTarget(); break;
          case 'remove-target': await removeTarget(el.dataset.name); break;
          case 'view-log': openLogModal(el.dataset.account, el.dataset.path); break;
          case 'log-account':
            S.logAccount = el.dataset.name; S.logSel = null; S.logContent = null; S.logImage = false;
            location.hash = '#/logs/' + enc(el.dataset.name); render();
            break;
          case 'log-file': await openLogFile(el.dataset.path); break;
          case 'close-log': S.logSel = null; S.logContent = null; S.logImage = false; paintLogPreview(); break;
          default: break;
        }
      } catch (e) {
        console.error(e);
        toast(e.message || '操作失败', 'err', 3200);
      }
    });

    document.addEventListener('input', (ev) => {
      const t = ev.target; if (!t || !t.id || !S.draft) return;
      switch (t.id) {
        case 'f-label': S.draft.label = t.value; S.draftDirty = true; break;
        case 'f-messages': S.draft.messages = t.value.split('\n'); S.draftDirty = true; break;
        case 'f-max_targets': S.draft.options.max_targets = numOr(t.value, S.draft.options.max_targets); S.draftDirty = true; break;
        case 'f-delay-min': S.draft.options.delay_sec[0] = numOr(t.value, 0); S.draftDirty = true; break;
        case 'f-delay-max': S.draft.options.delay_sec[1] = numOr(t.value, 0); S.draftDirty = true; break;
        case 'f-webhook_url': S.draft.options.webhook_url = t.value; S.draftDirty = true; break;
        case 'f-login_timeout': S.draft.options.login_timeout = numOr(t.value, 300); S.draftDirty = true; break;
        default: break;
      }
    });

    document.addEventListener('change', (ev) => {
      const t = ev.target;
      if (t && t.id === 'log-account-select') {
        S.logAccount = t.value; S.logSel = null; S.logContent = null; S.logImage = false;
        go('#/logs/' + enc(t.value));
      }
    });

    document.addEventListener('keydown', (ev) => {
      if (ev.key === 'Escape') {
        if (S.modalResolve) S.modalResolve(false);
        else if ($('#modal-root').innerHTML) closeModal();
      }
      const t = ev.target;
      if (ev.key === 'Enter' && t && t.id === 'new-target') { ev.preventDefault(); addTarget(); }
      if (ev.key === 'Enter' && t && t.id === 'gate-token') { ev.preventDefault(); submitGate(); }
      if (ev.key === 'Enter' && t && t.id === 'm-acc-name') { ev.preventDefault(); submitCreateAccount(null); }
    });
  }

  /* ================= 启动 ================= */
  async function boot() {
    applyAppearance();
    bindEvents();
    window.addEventListener('hashchange', () => { stopAcctPoll(); render(); });
    setInterval(tick, 2200);
    try { await bootData(); }
    catch (e) {
      if (e instanceof ApiError && e.status === 401) { renderTokenGate(); return; }
      updateSideConnection(false, e.status === 0 ? '服务未连接' : '连接异常');
    }
    render();
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
})();
