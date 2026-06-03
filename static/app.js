/* ============================================================
   ShipFlow AI — Dashboard SPA
   ============================================================ */
(() => {
  'use strict';



  // ─── Config ────────────────────────────────────────────────
  const BASE = '';
  const POLL_INTERVAL = 30000;
  const DEBOUNCE_DELAY = 300;
  const TOAST_DURATION = 4000;
  const COUNTER_DURATION = 1000;

  // Category colors
  const CATEGORY_COLORS = {
    TONNAGE:  '#0ea5e9',
    CARGO_VC: '#10b981',
    CARGO_TC: '#f59e0b',
    UNKNOWN:  '#64748b',
  };

  // ─── Utility Functions ─────────────────────────────────────
  function formatDate(dateStr) {
    if (!dateStr) return '—';
    const d = new Date(dateStr);
    if (isNaN(d)) return dateStr;
    return d.toLocaleDateString('en-GB', { day: '2-digit', month: 'short', year: 'numeric' }) +
      ' ' + d.toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' });
  }

  function formatDateShort(dateStr) {
    if (!dateStr) return '—';
    const d = new Date(dateStr);
    if (isNaN(d)) return dateStr;
    return d.toLocaleDateString('en-GB', { day: '2-digit', month: 'short' });
  }

  function formatNumber(n) {
    if (n == null) return '0';
    return Number(n).toLocaleString('en-US');
  }

  function truncate(text, len = 150) {
    if (!text) return '';
    return text.length > len ? text.slice(0, len) + '…' : text;
  }

  function getCategoryColor(cat) {
    return CATEGORY_COLORS[(cat || '').toUpperCase()] || CATEGORY_COLORS.UNKNOWN;
  }

  function getCategoryBadgeHTML(cat) {
    const c = (cat || 'UNKNOWN').toUpperCase();
    const cls = c.toLowerCase().replace(/ /g, '_');
    const label = c.replace(/_/g, ' ');
    return `<span class="badge badge-${cls}">${label}</span>`;
  }

  function debounce(fn, delay) {
    let t;
    return (...args) => { clearTimeout(t); t = setTimeout(() => fn(...args), delay); };
  }

  function getScoreClass(score) {
    if (score >= 80) return 'high';
    if (score >= 60) return 'medium';
    return 'low';
  }

  // ─── API Helpers ───────────────────────────────────────────
  async function api(url, opts = {}) {
    try {
      const resp = await fetch(BASE + url, {
        headers: { 'Content-Type': 'application/json', ...opts.headers },
        ...opts,
      });
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      return await resp.json();
    } catch (err) {
      console.warn('API Error:', url, err);
      return null;
    }
  }
  function apiGet(url) { return api(url); }
  function apiPost(url, body) {
    return api(url, { method: 'POST', body: body ? JSON.stringify(body) : undefined });
  }

  // ─── DOM Helpers ───────────────────────────────────────────
  const $ = (sel, ctx = document) => ctx.querySelector(sel);
  const $$ = (sel, ctx = document) => [...ctx.querySelectorAll(sel)];

  // ─── Toast Notifications ──────────────────────────────────
  function showToast(message, type = 'info') {
    const container = $('#toastContainer');
    const toast = document.createElement('div');
    toast.className = `toast toast-${type}`;
    const icons = {
      success: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><polyline points="22 4 12 14.01 9 11.01"/></svg>',
      error: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/><line x1="15" y1="9" x2="9" y2="15"/><line x1="9" y1="9" x2="15" y2="15"/></svg>',
      info: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/><line x1="12" y1="16" x2="12" y2="12"/><line x1="12" y1="8" x2="12.01" y2="8"/></svg>',
    };
    toast.innerHTML = `${icons[type] || icons.info}<span>${message}</span>`;
    container.appendChild(toast);
    setTimeout(() => {
      toast.classList.add('toast-out');
      toast.addEventListener('animationend', () => toast.remove());
    }, TOAST_DURATION);
  }

  // ─── Animated Counter ─────────────────────────────────────
  const currentStatValues = {};

  function animateCounter(el, target) {
    const key = el.id;
    const from = currentStatValues[key] || 0;
    const to = Number(target) || 0;
    if (from === to) return;
    currentStatValues[key] = to;

    const card = el.closest('.stat-card');
    if (card) {
      card.classList.remove('pulse-anim');
      void card.offsetWidth;          // reflow
      card.classList.add('pulse-anim');
    }

    const start = performance.now();
    function step(now) {
      const progress = Math.min((now - start) / COUNTER_DURATION, 1);
      const eased = 1 - Math.pow(1 - progress, 3);      // easeOutCubic
      const current = Math.round(from + (to - from) * eased);
      el.textContent = formatNumber(current);
      if (progress < 1) requestAnimationFrame(step);
    }
    requestAnimationFrame(step);
  }

  // ─── Clock ─────────────────────────────────────────────────
  function updateClock() {
    const el = $('#headerClock');
    if (el) el.textContent = new Date().toLocaleTimeString('en-GB', {
      hour: '2-digit', minute: '2-digit', second: '2-digit',
    });
  }
  setInterval(updateClock, 1000);
  updateClock();

  // ─── Sidebar Toggle (mobile) ──────────────────────────────
  const sidebar     = $('#sidebar');
  const overlay     = $('#sidebarOverlay');
  const hamburger   = $('#hamburgerBtn');
  const sidebarClose = $('#sidebarClose');

  function openSidebar()  { sidebar.classList.add('open'); overlay.classList.add('visible'); }
  function closeSidebar() { sidebar.classList.remove('open'); overlay.classList.remove('visible'); }

  hamburger.addEventListener('click', openSidebar);
  sidebarClose.addEventListener('click', closeSidebar);
  overlay.addEventListener('click', closeSidebar);

  // ─── Router ────────────────────────────────────────────────
  const pages = ['dashboard', 'vessels', 'cargo', 'matches', 'emails', 'settings'];
  const pageTitles = {
    dashboard: 'Dashboard',
    vessels: 'Vessels',
    cargo: 'Cargo',
    matches: 'Matches',
    emails: 'Emails',
    settings: 'Settings',
  };

  function navigate(page) {
    if (!pages.includes(page)) page = 'dashboard';
    $$('.page-section').forEach(s => s.classList.remove('active'));
    const target = $(`#page-${page}`);
    if (target) {
      target.classList.remove('active');
      void target.offsetWidth;
      target.classList.add('active');
    }
    $$('.nav-item').forEach(n => n.classList.toggle('active', n.dataset.page === page));
    $('#pageTitle').textContent = pageTitles[page] || page;
    closeSidebar();

    // Load page data
    switch (page) {
      case 'dashboard': loadDashboard(); break;
      case 'vessels':   loadVessels();   break;
      case 'cargo':     loadCargo();     break;
      case 'matches':   loadMatches();   break;
      case 'emails':    loadEmails();    break;
      case 'settings':  loadSettings();  break;
    }
  }

  function currentPage() {
    return (location.hash || '#dashboard').replace('#', '') || 'dashboard';
  }

  window.addEventListener('hashchange', () => navigate(currentPage()));

  // ─── Loading overlay helper ────────────────────────────────
  function showLoading() { $('#loadingOverlay').classList.add('visible'); }
  function hideLoading() { $('#loadingOverlay').classList.remove('visible'); }

  // ─── Skeleton rows ─────────────────────────────────────────
  function skeletonRows(count = 5, cols = 7) {
    return Array.from({ length: count }, () =>
      `<tr>${Array.from({ length: cols }, () => '<td><div class="skeleton" style="height:14px;width:80%"></div></td>').join('')}</tr>`
    ).join('');
  }

  // ─── PAGINATION HELPER ────────────────────────────────────
  function renderPagination(containerId, page, totalPages, onChange) {
    const el = $(`#${containerId}`);
    if (!el) return;
    if (totalPages <= 1) { el.innerHTML = ''; return; }
    el.innerHTML = `
      <button class="btn btn-secondary btn-sm" ${page <= 1 ? 'disabled' : ''} data-dir="prev">← Prev</button>
      <span class="page-info">Page ${page} of ${totalPages}</span>
      <button class="btn btn-secondary btn-sm" ${page >= totalPages ? 'disabled' : ''} data-dir="next">Next →</button>
    `;
    el.querySelectorAll('button').forEach(btn => {
      btn.addEventListener('click', () => {
        const dir = btn.dataset.dir;
        onChange(dir === 'prev' ? page - 1 : page + 1);
      });
    });
  }

  // ============================================================
  //  DASHBOARD
  // ============================================================
  let previousMatchCount = null;

  async function loadDashboard() {
    const res = await apiGet('/api/dashboard/');
    if (!res || res.status !== 'success') return;
    const data = res.data;

    // Stats
    const statKeys = ['total_emails', 'vessel_count', 'tonnage_count', 'cargo_vc_count', 'cargo_tc_count', 'match_count'];
    statKeys.forEach(key => {
      const el = $(`#stat-${key}`);
      if (el) animateCounter(el, data[key] ?? 0);
    });

    // Toast if new matches
    const mc = data.match_count ?? 0;
    if (previousMatchCount !== null && mc > previousMatchCount) {
      showToast(`🎯 ${mc - previousMatchCount} new match(es) found!`, 'success');
    }
    previousMatchCount = mc;

    // Recent emails
    renderRecentEmails(data.recent_emails || []);
    // Recent matches
    renderRecentMatches(data.recent_matches || []);
    // Chart
    loadChart();
  }

  function renderRecentEmails(emails) {
    const container = $('#recentEmails');
    if (!emails.length) {
      container.innerHTML = '<div class="empty-state-mini">No emails yet</div>';
      return;
    }
    container.innerHTML = emails.slice(0, 5).map(e => `
      <div class="recent-item">
        <div class="recent-item-left">
          <span class="recent-item-title">${e.subject || 'No subject'}</span>
          <span class="recent-item-sub">${e.sender || ''} · ${formatDateShort(e.received_date || e.date)}</span>
        </div>
        ${getCategoryBadgeHTML(e.category)}
      </div>
    `).join('');
  }

  function renderRecentMatches(matches) {
    const container = $('#recentMatches');
    if (!matches.length) {
      container.innerHTML = '<div class="empty-state-mini">No matches yet</div>';
      return;
    }
    container.innerHTML = matches.slice(0, 5).map(m => {
      const score = m.score ?? 0;
      const cls = getScoreClass(score);
      return `
        <div class="recent-item">
          <div class="recent-item-left">
            <span class="recent-item-title">${m.vessel_name || 'Vessel'} ↔ ${m.cargo_name || 'Cargo'}</span>
            <span class="recent-item-sub">${formatDateShort(m.created_at || m.date)}</span>
          </div>
          <span class="badge badge-score score-${cls}">${score}%</span>
        </div>
      `;
    }).join('');
  }

  // ─── Chart ─────────────────────────────────────────────────
  async function loadChart() {
    const res = await apiGet('/api/stats/chart/');
    if (res && res.status === 'success') {
      drawChart(res.data.days);
    } else {
      drawChart(null);
    }
  }

  function drawChart(data) {
    const canvas = $('#emailChart');
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    const dpr = window.devicePixelRatio || 1;
    const rect = canvas.parentElement.getBoundingClientRect();
    const W = rect.width;
    const H = 280;
    canvas.width = W * dpr;
    canvas.height = H * dpr;
    canvas.style.width = W + 'px';
    canvas.style.height = H + 'px';
    ctx.scale(dpr, dpr);
    ctx.clearRect(0, 0, W, H);

    // If no data, show placeholder
    const categories = ['TONNAGE', 'CARGO_VC', 'CARGO_TC', 'UNKNOWN'];
    let days = [];
    let seriesMap = {};

    if (data && data.labels && data.datasets) {
      days = data.labels;
      data.datasets.forEach(ds => { seriesMap[ds.label] = ds.data; });
    } else if (data && Array.isArray(data)) {
      // Might be an array of { date, tonnage, cargo_vc, cargo_tc, unknown }
      days = data.map(d => d.date || d.day || '');
      seriesMap = {
        TONNAGE:  data.map(d => d.tonnage ?? d.TONNAGE ?? 0),
        CARGO_VC: data.map(d => d.cargo_vc ?? d.CARGO_VC ?? 0),
        CARGO_TC: data.map(d => d.cargo_tc ?? d.CARGO_TC ?? 0),
        UNKNOWN:  data.map(d => d.unknown ?? d.UNKNOWN ?? 0),
      };
    }

    if (!days.length) {
      // Demo fallback: last 7 days with 0s
      const today = new Date();
      for (let i = 6; i >= 0; i--) {
        const d = new Date(today);
        d.setDate(d.getDate() - i);
        days.push(d.toLocaleDateString('en-GB', { day: '2-digit', month: 'short' }));
      }
      categories.forEach(c => { seriesMap[c] = new Array(7).fill(0); });
    }

    // Compute max
    let maxVal = 1;
    for (const cat of categories) {
      const arr = seriesMap[cat] || [];
      for (const v of arr) if (v > maxVal) maxVal = v;
    }
    maxVal = Math.ceil(maxVal * 1.2) || 5;

    // Dimensions
    const pad = { top: 20, right: 20, bottom: 40, left: 50 };
    const chartW = W - pad.left - pad.right;
    const chartH = H - pad.top - pad.bottom;

    // Grid lines
    ctx.strokeStyle = 'rgba(255,255,255,0.04)';
    ctx.lineWidth = 1;
    const gridLines = 5;
    for (let i = 0; i <= gridLines; i++) {
      const y = pad.top + (chartH / gridLines) * i;
      ctx.beginPath();
      ctx.moveTo(pad.left, y);
      ctx.lineTo(W - pad.right, y);
      ctx.stroke();
      // Y-axis label
      ctx.fillStyle = '#64748b';
      ctx.font = '11px Inter, sans-serif';
      ctx.textAlign = 'right';
      ctx.fillText(Math.round(maxVal - (maxVal / gridLines) * i), pad.left - 10, y + 4);
    }

    // Bars
    const n = days.length;
    const groupW = chartW / n;
    const barCount = categories.length;
    const barGap = 3;
    const barW = Math.min((groupW - barGap * (barCount + 1)) / barCount, 18);
    const totalBarGroupW = barW * barCount + barGap * (barCount - 1);

    categories.forEach((cat, ci) => {
      const arr = seriesMap[cat] || [];
      const color = CATEGORY_COLORS[cat] || '#64748b';
      ctx.fillStyle = color;
      arr.forEach((val, di) => {
        const barH = (val / maxVal) * chartH;
        const x = pad.left + di * groupW + (groupW - totalBarGroupW) / 2 + ci * (barW + barGap);
        const y = pad.top + chartH - barH;
        ctx.globalAlpha = 0.85;
        roundedRect(ctx, x, y, barW, barH, 3);
        ctx.fill();
        ctx.globalAlpha = 1;
      });
    });

    // X-axis labels
    ctx.fillStyle = '#64748b';
    ctx.font = '11px Inter, sans-serif';
    ctx.textAlign = 'center';
    days.forEach((label, i) => {
      const x = pad.left + i * groupW + groupW / 2;
      ctx.fillText(label, x, H - 10);
    });

    // Legend
    const legendEl = $('#chartLegend');
    if (legendEl) {
      legendEl.innerHTML = categories.map(c => {
        const color = CATEGORY_COLORS[c];
        return `<span class="chart-legend-item"><span class="chart-legend-dot" style="background:${color}"></span>${c.replace(/_/g, ' ')}</span>`;
      }).join('');
    }
  }

  function roundedRect(ctx, x, y, w, h, r) {
    if (h < 1) return;
    r = Math.min(r, h / 2, w / 2);
    ctx.beginPath();
    ctx.moveTo(x + r, y);
    ctx.lineTo(x + w - r, y);
    ctx.quadraticCurveTo(x + w, y, x + w, y + r);
    ctx.lineTo(x + w, y + h);
    ctx.lineTo(x, y + h);
    ctx.lineTo(x, y + r);
    ctx.quadraticCurveTo(x, y, x + r, y);
    ctx.closePath();
  }

  // Redraw chart on resize
  let resizeTimer;
  window.addEventListener('resize', () => {
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(() => {
      if (currentPage() === 'dashboard') loadChart();
    }, 250);
  });

  // ============================================================
  //  VESSELS
  // ============================================================
  let vesselPage = 1;
  const vesselSearchInput = $('#vesselSearch');

  async function loadVessels(page = 1) {
    vesselPage = page;
    const search = vesselSearchInput ? vesselSearchInput.value : '';
    const body = $('#vesselsBody');
    body.innerHTML = skeletonRows(5, 7);
    $('#vesselsEmpty').classList.remove('visible');

    const params = new URLSearchParams({ page, ...(search && { search }) });
    const res = await apiGet(`/api/vessels/?${params}`);
    const data = (res && res.status === 'success') ? res.data : null;

    if (!data || !(data.results || data.vessels || []).length) {
      body.innerHTML = '';
      $('#vesselsEmpty').classList.add('visible');
      renderPagination('vesselsPagination', 1, 1, () => {});
      return;
    }

    const items = data.results || data.vessels || data || [];
    const totalPages = data.total_pages || Math.ceil((data.count || items.length) / 20) || 1;

    body.innerHTML = items.map(v => `
      <tr>
        <td><strong>${v.name || v.vessel_name || '—'}</strong></td>
        <td>${formatNumber(v.dwt) || '—'}</td>
        <td>${v.open_port || '—'}</td>
        <td>${formatDateShort(v.open_date)}</td>
        <td>${v.vessel_type || v.type || '—'}</td>
        <td>${v.account || '—'}</td>
        <td>${formatDateShort(v.received_date || v.created_at)}</td>
      </tr>
    `).join('');

    renderPagination('vesselsPagination', vesselPage, totalPages, loadVessels);
  }

  if (vesselSearchInput) {
    vesselSearchInput.addEventListener('input', debounce(() => loadVessels(1), DEBOUNCE_DELAY));
  }

  // ============================================================
  //  CARGO
  // ============================================================
  let cargoType = 'vc';
  let cargoPage = 1;
  const cargoSearchInput = $('#cargoSearch');

  function switchCargoTab(type) {
    cargoType = type;
    $$('.tab-btn').forEach(b => b.classList.toggle('active', b.dataset.tab === type));
    $('#cargoVCSection').style.display = type === 'vc' ? '' : 'none';
    $('#cargoTCSection').style.display = type === 'tc' ? '' : 'none';
    loadCargo(1);
  }

  $('#tabVC').addEventListener('click', () => switchCargoTab('vc'));
  $('#tabTC').addEventListener('click', () => switchCargoTab('tc'));

  async function loadCargo(page = 1) {
    cargoPage = page;
    const search = cargoSearchInput ? cargoSearchInput.value : '';
    const bodyId = cargoType === 'vc' ? 'cargoVCBody' : 'cargoTCBody';
    const emptyId = cargoType === 'vc' ? 'cargoVCEmpty' : 'cargoTCEmpty';
    const pagId = cargoType === 'vc' ? 'cargoVCPagination' : 'cargoTCPagination';
    const cols = 6;
    const body = $(`#${bodyId}`);
    body.innerHTML = skeletonRows(5, cols);
    $(`#${emptyId}`).classList.remove('visible');

    const params = new URLSearchParams({ type: cargoType, page, ...(search && { search }) });
    const res = await apiGet(`/api/cargoes/?${params}`);
    const data = (res && res.status === 'success') ? res.data : null;

    if (!data || !(data.results || data.cargoes || []).length) {
      body.innerHTML = '';
      $(`#${emptyId}`).classList.add('visible');
      renderPagination(pagId, 1, 1, () => {});
      return;
    }

    const items = data.results || data.cargoes || data || [];
    const totalPages = data.total_pages || Math.ceil((data.count || items.length) / 20) || 1;

    if (cargoType === 'vc') {
      body.innerHTML = items.map(c => `
        <tr>
          <td><strong>${c.cargo_name || c.name || '—'}</strong></td>
          <td>${c.load_port || '—'}</td>
          <td>${c.discharge_port || '—'}</td>
          <td>${c.laycan || formatDateShort(c.laycan_from) || '—'}</td>
          <td>${c.quantity || '—'}</td>
          <td>${c.cargo_type || c.type || '—'}</td>
        </tr>
      `).join('');
    } else {
      body.innerHTML = items.map(c => `
        <tr>
          <td><strong>${c.cargo_name || c.name || '—'}</strong></td>
          <td>${c.delivery_port || '—'}</td>
          <td>${c.redelivery_port || '—'}</td>
          <td>${c.duration || '—'}</td>
          <td>${c.laycan || formatDateShort(c.laycan_from) || '—'}</td>
          <td>${c.cargo_type || c.type || '—'}</td>
        </tr>
      `).join('');
    }

    renderPagination(pagId, cargoPage, totalPages, loadCargo);
  }

  if (cargoSearchInput) {
    cargoSearchInput.addEventListener('input', debounce(() => loadCargo(1), DEBOUNCE_DELAY));
  }

  // ============================================================
  //  MATCHES
  // ============================================================
  let matchPage = 1;

  async function loadMatches(page = 1) {
    matchPage = page;
    const grid = $('#matchesGrid');
    const empty = $('#matchesEmpty');
    grid.innerHTML = Array.from({ length: 4 }, () => '<div class="skeleton skeleton-card"></div>').join('');
    empty.classList.remove('visible');

    const res = await apiGet(`/api/matches/?page=${page}`);
    const data = (res && res.status === 'success') ? res.data : null;

    if (!data || !(data.results || data.matches || []).length) {
      grid.innerHTML = '';
      empty.classList.add('visible');
      renderPagination('matchesPagination', 1, 1, () => {});
      return;
    }

    const items = data.results || data.matches || data || [];
    const totalPages = data.total_pages || Math.ceil((data.count || items.length) / 20) || 1;

    grid.innerHTML = items.map((m, i) => {
      const score = m.score ?? 0;
      const cls = getScoreClass(score);
      return `
        <div class="match-card" style="animation-delay:${i * 60}ms">
          <div class="match-card-header">
            <div class="match-pair">
              <span class="match-vessel">${m.vessel_name || 'Vessel'} <small style="color:var(--text-muted)">${formatNumber(m.vessel_dwt || m.dwt)} DWT</small></span>
              <span class="match-arrow">⟷</span>
              <span class="match-cargo">${m.cargo_name || 'Cargo'}</span>
            </div>
            <span class="badge badge-score score-${cls}">${score}%</span>
          </div>
          <div class="match-details">
            <span>📍 ${m.ports || m.load_port || '—'}</span>
            <span>📅 ${formatDateShort(m.created_at || m.date)}</span>
          </div>
          <div class="match-score-bar">
            <div class="match-score-fill ${cls}" style="width:${score}%"></div>
          </div>
          <div class="match-meta">
            <span>${m.reason || ''}</span>
          </div>
        </div>
      `;
    }).join('');

    renderPagination('matchesPagination', matchPage, totalPages, loadMatches);
  }

  // ============================================================
  //  EMAILS
  // ============================================================
  let emailPage = 1;
  const emailSearchInput = $('#emailSearch');
  const emailCatFilter   = $('#emailCategoryFilter');

  async function loadEmails(page = 1) {
    emailPage = page;
    const search   = emailSearchInput ? emailSearchInput.value : '';
    const category = emailCatFilter   ? emailCatFilter.value   : '';
    const list  = $('#emailList');
    const empty = $('#emailsEmpty');

    list.innerHTML = Array.from({ length: 4 }, () => '<div class="skeleton skeleton-card" style="height:110px;margin-bottom:12px"></div>').join('');
    empty.classList.remove('visible');

    const params = new URLSearchParams({
      page,
      ...(search && { search }),
      ...(category && { category }),
    });
    const res = await apiGet(`/api/emails/?${params}`);
    const data = (res && res.status === 'success') ? res.data : null;

    if (!data || !(data.results || data.emails || []).length) {
      list.innerHTML = '';
      empty.classList.add('visible');
      renderPagination('emailsPagination', 1, 1, () => {});
      return;
    }

    const items = data.results || data.emails || data || [];
    const totalPages = data.total_pages || Math.ceil((data.count || items.length) / 20) || 1;

    list.innerHTML = items.map((e, i) => `
      <div class="email-card" style="animation-delay:${i * 50}ms">
        <div class="email-card-header">
          <span class="email-sender">${e.sender || e.from || '—'}</span>
          <span class="email-date">${formatDate(e.received_date || e.date)}</span>
        </div>
        <div class="email-subject">${e.subject || 'No Subject'}</div>
        <div class="email-body-preview">${truncate(e.body || e.snippet || '', 150)}</div>
        <div class="email-footer">
          ${getCategoryBadgeHTML(e.category)}
        </div>
      </div>
    `).join('');

    renderPagination('emailsPagination', emailPage, totalPages, loadEmails);
  }

  if (emailSearchInput) {
    emailSearchInput.addEventListener('input', debounce(() => loadEmails(1), DEBOUNCE_DELAY));
  }
  if (emailCatFilter) {
    emailCatFilter.addEventListener('change', () => loadEmails(1));
  }

  // ============================================================
  //  SETTINGS
  // ============================================================
  async function loadSettings() {
    const res = await apiGet('/api/settings/');
    if (!res || res.status !== 'success') return;
    const s = res.data;
    if (s.host)     $('#imapHost').value     = s.host;
    if (s.port)     $('#imapPort').value     = s.port;
    if (s.username) $('#imapUsername').value  = s.username;
    if (s.password) $('#imapPassword').value = s.password;
    if (s.folder)   $('#imapFolder').value   = s.folder ?? 'INBOX';
    $('#imapSSL').checked    = s.use_ssl  !== false;
    $('#imapActive').checked = s.is_active === true || s.active === true;

    // Status
    $('#statusConnection').textContent  = s.is_active || s.active ? '● Connected' : '○ Inactive';
    $('#statusConnection').style.color  = (s.is_active || s.active) ? 'var(--success)' : 'var(--text-muted)';
    $('#statusLastFetch').textContent   = s.last_fetch ? formatDate(s.last_fetch) : 'Never';
    $('#statusEmailCount').textContent  = formatNumber(s.email_count ?? s.total_emails ?? 0);
  }

  $('#settingsForm').addEventListener('submit', async (e) => {
    e.preventDefault();
    const payload = {
      host:      $('#imapHost').value,
      port:      Number($('#imapPort').value) || 993,
      username:  $('#imapUsername').value,
      password:  $('#imapPassword').value,
      folder:    $('#imapFolder').value || 'INBOX',
      use_ssl:   $('#imapSSL').checked,
      is_active: $('#imapActive').checked,
    };
    const res = await apiPost('/api/settings/', payload);
    if (res) {
      showToast('Settings saved successfully!', 'success');
      loadSettings();
    } else {
      showToast('Failed to save settings.', 'error');
    }
  });

  $('#btnFetchNow').addEventListener('click', async () => {
    showToast('Fetching emails…', 'info');
    const res = await apiPost('/api/fetch-emails/');
    if (res && res.status === 'success') {
      const count = res.new_emails ?? res.count ?? 0;
      showToast(`Fetched ${count} new email(s).`, 'success');
      alert(`Successfully fetched and processed ${count} new shipping emails!`);
      loadSettings();
      if (currentPage() === 'dashboard') loadDashboard();
    } else {
      const msg = res ? (res.message || 'Failed to fetch emails.') : 'Failed to fetch emails.';
      showToast(msg, 'error');
      alert(`Failed to fetch emails:\n${msg}`);
    }
  });

  // ============================================================
  //  DEMO CONTROLS
  // ============================================================
  $('#btnGenerateDemo').addEventListener('click', async () => {
    const btn = $('#btnGenerateDemo');
    btn.disabled = true;
    showToast('Generating demo data…', 'info');
    const res = await apiPost('/api/demo/generate/');
    btn.disabled = false;
    if (res) {
      const msg = res.message || `Generated ${res.emails ?? ''} emails, ${res.vessels ?? ''} vessels, ${res.cargoes ?? ''} cargoes.`;
      showToast(msg, 'success');
      loadDashboard();
    } else {
      showToast('Failed to generate demo data.', 'error');
    }
  });

  $('#btnClearData').addEventListener('click', async () => {
    if (!confirm('Are you sure you want to clear all data? This action cannot be undone.')) return;
    showToast('Clearing data…', 'info');
    const res = await apiPost('/api/demo/clear/');
    if (res) {
      showToast('All data cleared.', 'success');
      previousMatchCount = null;
      loadDashboard();
    } else {
      showToast('Failed to clear data.', 'error');
    }
  });

  // ============================================================
  //  LIVE POLLING
  // ============================================================
  setInterval(() => {
    if (currentPage() === 'dashboard') loadDashboard();
  }, POLL_INTERVAL);

  // ============================================================
  //  INIT
  // ============================================================
  navigate(currentPage());
})();
