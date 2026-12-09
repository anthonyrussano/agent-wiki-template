(function initializeDashboard() {
  'use strict';

  const state = {
    tab: 'overview',
    classification: 'real',
    classificationAutoSwitched: false,
    project: '',
    days: '30',
    dashboard: null,
    epPage: 0,
    epLimit: 25,
    epTotal: 0,
    epQuery: '',
    epModel: '',
    epWorkflow: '',
    epOutcome: '',
    drawerEpisodeId: null,
    reviewTarget: null,
  };

  function el(tag, attrs, ...children) {
    const node = document.createElement(tag);
    if (attrs) {
      Object.entries(attrs).forEach(([k, v]) => {
        if (v === undefined || v === null) return;
        if (k === 'class') node.className = v;
        else if (k === 'text') node.textContent = String(v);
        else if (k.startsWith('on') && typeof v === 'function') node.addEventListener(k.slice(2), v);
        else node.setAttribute(k, String(v));
      });
    }
    children.forEach(child => {
      if (child === null || child === undefined) return;
      if (typeof child === 'string' || typeof child === 'number') {
        node.appendChild(document.createTextNode(String(child)));
      } else {
        node.appendChild(child);
      }
    });
    return node;
  }

  function svgEl(tag, attrs) {
    const node = document.createElementNS('http://www.w3.org/2000/svg', tag);
    if (attrs) {
      Object.entries(attrs).forEach(([k, v]) => node.setAttribute(k, String(v)));
    }
    return node;
  }

  function fmtInt(n) {
    if (n === null || n === undefined) return '—';
    return Number(n).toLocaleString('en-US');
  }

  function fmtCompact(n) {
    if (n === null || n === undefined) return '—';
    const v = Number(n);
    if (v >= 1_000_000) return `${(v / 1_000_000).toFixed(2)}M`;
    if (v >= 1_000) return `${(v / 1_000).toFixed(1)}k`;
    return String(v);
  }

  function fmtPct(ratio) {
    if (ratio === null || ratio === undefined) return '—';
    return `${(Number(ratio) * 100).toFixed(1)}%`;
  }

  function fmtUsd(usd) {
    if (usd === null || usd === undefined) return '—';
    return `$${Number(usd).toFixed(usd >= 1 ? 2 : 4)}`;
  }

  function fmtDur(sec) {
    if (sec === null || sec === undefined) return '—';
    const s = Math.round(Number(sec));
    if (s < 60) return `${s}s`;
    const m = Math.floor(s / 60);
    const rem = s % 60;
    return `${m}m ${rem}s`;
  }

  function safeExternalUrl(value) {
    try {
      const u = new URL(value);
      if (u.protocol === 'https:' && (u.hostname === 'wiki.internal' || u.hostname === 'github.com')) {
        return u.href;
      }
    } catch (e) {
      return null;
    }
    return null;
  }

  function statusPill(status) {
    const map = {
      passed: 'pill-green',
      success: 'pill-green',
      approved: 'pill-green',
      improvement: 'pill-green',
      successful: 'pill-green',
      failed: 'pill-red',
      failure: 'pill-red',
      rejected: 'pill-red',
      regression: 'pill-red',
      partial: 'pill-amber',
      pending: 'pill-amber',
      mixed: 'pill-amber',
    };
    return el('span', { class: `pill ${map[status] || 'pill-neutral'}`, text: status || 'unknown' });
  }

  function setError(msg) {
    const banner = document.getElementById('error-banner');
    if (!msg) {
      banner.hidden = true;
      banner.textContent = '';
    } else {
      banner.textContent = msg;
      banner.hidden = false;
    }
  }

  async function apiGet(path) {
    const resp = await window.fetch(path, { headers: { Accept: 'application/json' } });
    if (!resp.ok) {
      let detail = `Request failed (${resp.status})`;
      try {
        const body = await resp.json();
        if (body && body.error) detail = body.error;
      } catch (e) {}
      throw new Error(detail);
    }
    return resp.json();
  }

  async function apiPostReview(payload, passphrase) {
    const headers = {
      'Content-Type': 'application/json',
      Accept: 'application/json',
      'X-Agent-Learning-UI': 'web-dashboard-v1',
    };
    if (passphrase) {
      headers['X-Agent-Learning-Reviewer'] = passphrase;
    }
    const resp = await window.fetch('/v1/reviews', {
      method: 'POST',
      headers,
      body: JSON.stringify(payload),
    });
    const body = await resp.json().catch(() => ({}));
    if (!resp.ok) {
      throw new Error(body.error || `Review request failed (${resp.status})`);
    }
    return body;
  }

  function readSessionPassphrase() {
    try { return window.sessionStorage.getItem('learning:reviewerPass') || ''; } catch (e) { return ''; }
  }

  function saveSessionPassphrase(value) {
    try {
      if (value) window.sessionStorage.setItem('learning:reviewerPass', value);
      else window.sessionStorage.removeItem('learning:reviewerPass');
    } catch (e) {}
  }

  function initTheme() {
    try {
      const saved = window.localStorage.getItem('learning:theme');
      const prefersDark = window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches;
      document.documentElement.dataset.theme = saved === 'light' || saved === 'dark' ? saved : (prefersDark ? 'dark' : 'light');
    } catch (e) {
      document.documentElement.dataset.theme = 'dark';
    }
    document.getElementById('btn-theme').addEventListener('click', () => {
      const next = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
      document.documentElement.dataset.theme = next;
      try { window.localStorage.setItem('learning:theme', next); } catch (e) {}
    });
  }

  function switchTab(name) {
    state.tab = name;
    document.querySelectorAll('.tab').forEach(btn => {
      btn.classList.toggle('is-active', btn.dataset.tab === name);
    });
    document.querySelectorAll('.tab-panel').forEach(panel => {
      panel.hidden = panel.id !== `panel-${name}`;
    });
    if (name === 'episodes') loadEpisodes();
    if (name === 'audit') loadAudit();
  }

  function renderKpis(data) {
    const grid = document.getElementById('kpi-grid');
    const t = data.totals;
    const autoPassed = data.verification.automated.passed || 0;
    const autoTotal = autoPassed + (data.verification.automated.failed || 0);
    const autoRate = autoTotal ? autoPassed / autoTotal : null;
    const hasTokens = (t.tokens_known_count || 0) > 0;

    const epSubParts = [`${data.counts.feedback || 0} feedback`, `${data.counts.experiment || 0} experiments`];
    if (state.classification === 'real' && (t.synthetic_episodes || 0) > 0) {
      epSubParts.push(`${t.synthetic_episodes} synthetic hidden`);
    }

    const cards = [
      {
        label: 'Episodes',
        value: fmtInt(t.episodes),
        sub: epSubParts.join(' · '),
      },
      {
        label: 'Automated Verified',
        value: autoRate !== null ? fmtPct(autoRate) : '—',
        sub: autoTotal ? `${autoPassed}/${autoTotal} checked (${data.verification.human.passed || 0} human approved)` : 'No automated checks yet',
      },
      {
        label: 'Prompt Cache Hit',
        value: fmtPct(t.cache_hit_rate),
        sub: hasTokens ? `${fmtCompact(t.cached_input_tokens)} cached / ${fmtCompact(t.input_tokens)} input` : 'No token telemetry yet',
      },
      {
        label: 'Total Tokens',
        value: hasTokens ? fmtCompact(t.total_tokens) : '—',
        sub: hasTokens ? `${fmtCompact(t.non_cached_input_tokens)} uncached · ${fmtCompact(t.output_tokens)} out` : 'Use draft-episode --codex-log to capture',
      },
      {
        label: 'Est. API Cost',
        value: fmtUsd(t.cost_usd),
        sub: t.cost_known_count ? `API-equiv across ${t.cost_known_count} priced session(s)` : 'No priced sessions yet',
      },
      {
        label: 'Avg Duration / Turns',
        value: fmtDur(t.avg_duration_seconds),
        sub: t.avg_turns !== null ? `${t.avg_turns} turns avg · ${fmtInt(t.tool_calls_sum)} tool calls` : (t.tool_calls_sum ? `${fmtInt(t.tool_calls_sum)} tool calls` : 'Duration not recorded yet'),
      },
    ];

    grid.replaceChildren(...cards.map(c =>
      el('div', { class: 'kpi' },
        el('div', { class: 'kpi-label', text: c.label }),
        el('div', { class: 'kpi-value', text: c.value }),
        el('div', { class: 'kpi-sub', text: c.sub }),
      )
    ));
  }

  function renderImpact(data) {
    const host = document.getElementById('impact-grid');
    const note = document.getElementById('impact-note');
    const assisted = data.impact.assisted || { episodes: 0 };
    const unassisted = data.impact.unassisted || { episodes: 0 };

    function cohortCard(title, badgeText, pillClass, cohort, isAssisted) {
      const box = el('div', { class: `cohort-box${isAssisted ? ' is-assisted' : ''}` },
        el('div', { class: 'cohort-head' },
          el('span', { class: 'cohort-title', text: title }),
          el('span', { class: `pill ${pillClass}`, text: `${cohort.episodes} session(s) · ${badgeText}` }),
        ),
      );
      const metrics = el('div', { class: 'cohort-metrics' },
        metricTile('Auto Verified', fmtPct(cohort.automated_pass_rate)),
        metricTile('Failure Rate', fmtPct(cohort.failure_rate)),
        metricTile('Cache Hit', fmtPct(cohort.cache_hit_rate)),
        metricTile('Avg Tokens', fmtCompact(cohort.avg_tokens)),
        metricTile('Avg Duration', fmtDur(cohort.avg_duration_seconds)),
        metricTile('Avg API Cost', fmtUsd(cohort.avg_cost_usd)),
      );
      box.appendChild(metrics);
      return box;
    }

    function metricTile(label, value) {
      return el('div', {},
        el('div', { class: 'cohort-stat-label', text: label }),
        el('div', { class: 'cohort-stat-val', text: value }),
      );
    }

    host.replaceChildren(
      cohortCard('With Agent Wiki / Learning', 'Context Retrieved', 'pill-blue', assisted, true),
      cohortCard('Unassisted Sessions', 'No Wiki/Learning Context', 'pill-neutral', unassisted, false),
    );

    if (assisted.episodes > 0 && unassisted.episodes < 3) {
      note.textContent = `Baseline sample is currently small (${unassisted.episodes} unassisted episode${unassisted.episodes === 1 ? '' : 's'}) because episodes are normally captured during wiki documentation/research sessions. Capture unassisted sessions via "agent-learning draft-episode --codex-log ..." for a balanced before/after ROI comparison.`;
      note.hidden = false;
    } else {
      note.hidden = true;
    }
  }

  function renderDailyChart(daily) {
    const host = document.getElementById('chart-daily');
    const titleEl = document.getElementById('daily-title');
    const subEl = document.getElementById('daily-subtitle');
    const legendEl = document.getElementById('daily-legend');
    if (!daily.length) {
      host.replaceChildren(el('p', { class: 'empty-state', text: 'No session activity in this time window.' }));
      return;
    }
    const useEpisodesOnly = daily.every(d => (d.non_cached_input + d.cached_input + d.output_tokens) === 0);
    if (useEpisodesOnly) {
      titleEl.textContent = 'Daily Episodes & Verification';
      subEl.textContent = 'Episodes recorded per day (token telemetry will stack here automatically once captured)';
      legendEl.hidden = true;
    } else {
      titleEl.textContent = 'Daily Token Usage & Sessions';
      subEl.textContent = 'Stacked non-cached input, cached input (prompt cache hits), and output tokens';
      legendEl.hidden = false;
    }

    const width = Math.max(460, daily.length * 36 + 56);
    const height = 210;
    const padL = 44;
    const padB = 34;
    const padT = 16;
    const plotH = height - padB - padT;
    const maxTok = Math.max(1, ...daily.map(d => d.non_cached_input + d.cached_input + d.output_tokens));
    const maxVal = useEpisodesOnly ? Math.max(1, ...daily.map(d => d.episodes)) : maxTok;

    const svg = svgEl('svg', { class: 'chart-svg', viewBox: `0 0 ${width} ${height}`, role: 'img', 'aria-label': useEpisodesOnly ? 'Daily episodes chart' : 'Daily token usage chart' });
    for (let i = 0; i <= 3; i++) {
      const y = padT + (plotH * i) / 3;
      const val = Math.round(maxVal * (1 - i / 3));
      svg.appendChild(svgEl('line', { x1: padL, y1: y, x2: width - 10, y2: y, stroke: 'var(--border)', 'stroke-dasharray': i === 3 ? '' : '3 3' }));
      const lbl = svgEl('text', { x: padL - 6, y: y + 4, 'text-anchor': 'end', fill: 'var(--muted)', 'font-size': 10 });
      lbl.textContent = useEpisodesOnly ? String(val) : fmtCompact(val);
      svg.appendChild(lbl);
    }

    const slot = (width - padL - 12) / daily.length;
    const barW = Math.min(26, Math.max(10, slot - 8));

    daily.forEach((d, idx) => {
      const x = padL + idx * slot + (slot - barW) / 2;
      const base = padT + plotH;
      if (useEpisodesOnly) {
        const h = (d.episodes / maxVal) * plotH;
        const rect = svgEl('rect', { x, y: base - h, width: barW, height: Math.max(2, h), rx: 3, fill: 'var(--accent)' });
        const title = svgEl('title');
        title.textContent = `${d.date}: ${d.episodes} episode(s), ${d.verified_passed} verified`;
        rect.appendChild(title);
        svg.appendChild(rect);
      } else {
        const segs = [
          { val: d.non_cached_input, fill: 'var(--accent)' },
          { val: d.cached_input, fill: 'var(--green)' },
          { val: d.output_tokens, fill: 'var(--purple)' },
        ];
        let curY = base;
        segs.forEach(s => {
          if (!s.val) return;
          const h = (s.val / maxVal) * plotH;
          curY -= h;
          const rect = svgEl('rect', { x, y: curY, width: barW, height: Math.max(1, h), fill: s.fill });
          const title = svgEl('title');
          title.textContent = `${d.date} (${d.episodes} ep): ${fmtCompact(d.non_cached_input)} uncached, ${fmtCompact(d.cached_input)} cached, ${fmtCompact(d.output_tokens)} out`;
          rect.appendChild(title);
          svg.appendChild(rect);
        });
      }
      if (daily.length <= 14 || idx % Math.ceil(daily.length / 10) === 0 || idx === daily.length - 1) {
        const lbl = svgEl('text', { x: x + barW / 2, y: height - 10, 'text-anchor': 'middle', fill: 'var(--muted)', 'font-size': 10 });
        lbl.textContent = d.date.slice(5);
        svg.appendChild(lbl);
      }
    });
    host.replaceChildren(svg);
  }

  function renderVerification(verif, total) {
    const host = document.getElementById('chart-verification');
    const axes = [
      { key: 'agent_reported', label: 'Agent Reported', passKey: 'success', failKey: 'failure', partialKey: 'partial' },
      { key: 'automated', label: 'Automated Tests', passKey: 'passed', failKey: 'failed' },
      { key: 'runtime', label: 'Runtime Checks', passKey: 'passed', failKey: 'failed' },
      { key: 'human', label: 'Human Acceptance', passKey: 'passed', failKey: 'failed' },
    ];
    if (!total) {
      host.replaceChildren(el('p', { class: 'empty-state', text: 'No episodes recorded yet.' }));
      return;
    }
    host.replaceChildren(...axes.map(axis => {
      const counts = verif[axis.key] || {};
      const pass = counts[axis.passKey] || 0;
      const fail = counts[axis.failKey] || 0;
      const partial = axis.partialKey ? (counts[axis.partialKey] || 0) : 0;
      const other = Math.max(0, total - pass - fail - partial);

      const track = el('div', { class: 'bar-track' });
      [
        [pass, 'bar-pass'],
        [partial, 'bar-partial'],
        [fail, 'bar-fail'],
        [other, 'bar-unknown'],
      ].forEach(([val, cls]) => {
        if (!val) return;
        const seg = el('div', { class: `bar-seg ${cls}` });
        seg.style.width = `${(val / total) * 100}%`;
        track.appendChild(seg);
      });

      return el('div', {},
        el('div', { class: 'bar-row-head' },
          el('strong', { text: axis.label }),
          el('span', { class: 'mono', text: `${pass} pass · ${fail} fail · ${other + partial} unverified/other` }),
        ),
        track,
      );
    }));
  }

  function renderFailuresAndTools(failures, tools) {
    const fHost = document.getElementById('chart-failures');
    if (!failures.length) {
      fHost.replaceChildren(el('p', { class: 'card-sub', text: 'No categorized failures recorded in this window.' }));
    } else {
      const maxF = Math.max(1, ...failures.map(f => f.count));
      fHost.replaceChildren(...failures.map(f => {
        const seg = el('div', { class: 'bar-seg bar-fail' });
        seg.style.width = `${(f.count / maxF) * 100}%`;
        return el('div', {},
          el('div', { class: 'bar-row-head' },
            el('span', { class: 'mono', text: f.classification }),
            el('strong', { text: String(f.count) }),
          ),
          el('div', { class: 'bar-track' }, seg),
        );
      }));
    }

    const tbody = document.querySelector('#table-tools tbody');
    if (!tools.length) {
      tbody.replaceChildren(el('tr', {}, el('td', { colspan: 4, class: 'empty-state', text: 'No tool telemetry recorded yet.' })));
      return;
    }
    tbody.replaceChildren(...tools.slice(0, 10).map(t => {
      const rate = t.calls ? t.errors / t.calls : 0;
      return el('tr', {},
        el('td', { class: 'mono', text: t.name }),
        el('td', { class: 'num', text: fmtInt(t.calls) }),
        el('td', { class: 'num', text: fmtInt(t.errors) }),
        el('td', { class: 'num' }, t.errors ? el('span', { class: 'pill pill-red', text: fmtPct(rate) }) : el('span', { class: 'pill pill-green', text: '0.0%' })),
      );
    }));
  }

  function renderModelsTable(models) {
    const tbody = document.querySelector('#table-models tbody');
    if (!models.length) {
      tbody.replaceChildren(el('tr', {}, el('td', { colspan: 6, class: 'empty-state', text: 'No model usage recorded yet.' })));
      return;
    }
    tbody.replaceChildren(...models.map(m => {
      const tot = m.input_tokens + m.output_tokens;
      const cache = m.input_tokens ? m.cached_input_tokens / m.input_tokens : null;
      return el('tr', {},
        el('td', { class: 'mono', text: m.name }),
        el('td', { class: 'num', text: fmtInt(m.episodes) }),
        el('td', { class: 'num', text: `${m.verified_passed}/${m.episodes}` }),
        el('td', { class: 'num', text: tot ? fmtCompact(tot) : '—' }),
        el('td', { class: 'num', text: fmtPct(cache) }),
        el('td', { class: 'num', text: m.cost_known ? fmtUsd(m.cost_usd) : '—' }),
      );
    }));
  }

  function renderProjectsTable(projects) {
    const tbody = document.querySelector('#table-projects tbody');
    if (!projects.length) {
      tbody.replaceChildren(el('tr', {}, el('td', { colspan: 7, class: 'empty-state', text: 'No projects recorded yet.' })));
      return;
    }
    tbody.replaceChildren(...projects.map(p => {
      const tot = p.input_tokens + p.output_tokens;
      const cache = p.input_tokens ? p.cached_input_tokens / p.input_tokens : null;
      return el('tr', {},
        el('td', {}, el('strong', { text: p.name })),
        el('td', { class: 'num', text: fmtInt(p.episodes) }),
        el('td', { class: 'num', text: `${p.verified_passed}/${p.episodes}` }),
        el('td', { class: 'num', text: fmtInt(p.failures) }),
        el('td', { class: 'num', text: tot ? fmtCompact(tot) : '—' }),
        el('td', { class: 'num', text: fmtPct(cache) }),
        el('td', { class: 'num', text: p.cost_known ? fmtUsd(p.cost_usd) : '—' }),
      );
    }));
  }

  function renderReviewQueue(queue, service) {
    const host = document.getElementById('review-list');
    const badge = document.getElementById('review-mode-badge');
    const hint = document.getElementById('review-setup-hint');
    document.getElementById('tab-count-review').textContent = String(queue.length);

    const reviewUiEnabled = Boolean(service && service.review_ui_enabled);
    const passRequired = Boolean(service && service.review_passphrase_required);

    if (reviewUiEnabled) {
      badge.className = 'pill pill-green';
      badge.textContent = passRequired ? 'Web review enabled (passphrase-gated)' : 'Web review enabled (trusted LAN)';
      hint.hidden = true;
    } else {
      badge.className = 'pill pill-neutral';
      badge.textContent = 'SSH-only review mode';
      hint.hidden = false;
    }

    if (!queue.length) {
      host.replaceChildren(el('p', { class: 'empty-state', text: 'No episodes awaiting human review in this scope.' }));
      return;
    }
    host.replaceChildren(...queue.map(item => {
      const actions = [];
      const inspectBtn = el('button', { class: 'btn', type: 'button', text: 'Inspect' });
      inspectBtn.addEventListener('click', () => openEpisodeDrawer(item.id));
      actions.push(inspectBtn);

      if (reviewUiEnabled) {
        const approveBtn = el('button', { class: 'btn btn-approve', type: 'button', text: '✓ Approve' });
        approveBtn.addEventListener('click', () => openReviewModal(item, 'approved'));
        const rejectBtn = el('button', { class: 'btn btn-reject', type: 'button', text: '✕ Reject' });
        rejectBtn.addEventListener('click', () => openReviewModal(item, 'rejected'));
        actions.push(approveBtn, rejectBtn);
      } else {
        const copyBtn = el('button', { class: 'btn', type: 'button', text: 'Copy chat review prompt' });
        copyBtn.addEventListener('click', () => {
          const snippet = `Review episode ${item.id} (project ${item.project}) using agent-learning get episode ${item.id} and show evidence before recording human approval.`;
          if (navigator.clipboard) navigator.clipboard.writeText(snippet).catch(() => {});
          copyBtn.textContent = 'Copied!';
          window.setTimeout(() => { copyBtn.textContent = 'Copy chat review prompt'; }, 1600);
        });
        actions.push(copyBtn);
      }

      return el('div', { class: 'review-item' },
        el('div', { class: 'review-item-main' },
          el('div', {},
            el('span', { class: 'ep-id', text: item.id }),
            ' · ',
            el('strong', { text: item.project }),
            ' · ',
            el('span', { class: 'card-sub', text: `${item.agent}/${item.model || 'unknown'} · ${item.recorded_at.slice(0, 10)}` }),
          ),
          el('div', { class: 'ep-summary', text: item.summary }),
          el('div', { class: 'card-sub' },
            'Agent: ', statusPill(item.agent_reported),
            ' Auto: ', statusPill(item.automated),
            ' Runtime: ', statusPill(item.runtime),
            ` · ${item.evidence_count} evidence ref(s)`,
          ),
        ),
        el('div', { class: 'review-item-actions' }, ...actions),
      );
    }));
  }

  function renderExperiments(experiments, comparisons) {
    document.getElementById('tab-count-experiments').textContent = String(experiments.length);
    const eBody = document.querySelector('#table-experiments tbody');
    if (!experiments.length) {
      eBody.replaceChildren(el('tr', {}, el('td', { colspan: 5, class: 'empty-state', text: 'No experiments in this scope (try Scope: All records to view synthetic benchmarks).' })));
    } else {
      eBody.replaceChildren(...experiments.map(exp =>
        el('tr', {},
          el('td', { class: 'mono', text: exp.id }),
          el('td', { text: `${exp.kind} · ${exp.retrieval}` }),
          el('td', { text: `${exp.dataset} (${exp.split})` }),
          el('td', { class: 'num', text: fmtPct(exp.scores.correctness) }),
          el('td', { class: 'num', text: fmtPct(exp.scores.context_recall) }),
        )
      ));
    }

    const cBody = document.querySelector('#table-comparisons tbody');
    if (!comparisons.length) {
      cBody.replaceChildren(el('tr', {}, el('td', { colspan: 4, class: 'empty-state', text: 'No comparisons in this scope.' })));
    } else {
      cBody.replaceChildren(...comparisons.map(c =>
        el('tr', {},
          el('td', { class: 'mono', text: c.id }),
          el('td', { class: 'mono', text: `${c.baseline_id} → ${c.candidate_id}` }),
          el('td', {}, statusPill(c.status)),
          el('td', { text: `+${c.improvements.length} / -${c.regressions.length}` }),
        )
      ));
    }
  }

  function syncSelect(select, values, current, allLabel) {
    select.replaceChildren(el('option', { value: '', text: allLabel }));
    values.forEach(v => {
      const opt = el('option', { value: v, text: v });
      if (v === current) opt.selected = true;
      select.appendChild(opt);
    });
  }

  async function loadDashboard() {
    setError(null);
    const params = new URLSearchParams();
    if (state.project) params.set('project', state.project);
    if (state.days) params.set('days', state.days);
    if (state.classification) params.set('classification', state.classification);
    try {
      const data = await apiGet(`/v1/dashboard?${params.toString()}`);

      // If default "real" scope has 0 real episodes but synthetic episodes exist (e.g. demo mode),
      // auto-switch once to "All records" so preview demos never look empty.
      if (!state.classificationAutoSwitched && state.classification === 'real' && data.totals.real_episodes === 0 && data.totals.synthetic_episodes > 0) {
        state.classificationAutoSwitched = true;
        state.classification = '';
        document.getElementById('filter-classification').value = '';
        return loadDashboard();
      }

      state.dashboard = data;
      const revRaw = String(data.service.revision || 'development');
      const revLabel = /^[a-f0-9]{40}$/i.test(revRaw) ? revRaw.slice(0, 10) : revRaw;
      const reviewMode = data.service.review_ui_enabled
        ? (data.service.review_passphrase_required ? 'Passphrase-gated UI review' : 'Trusted-LAN UI review')
        : 'Read-only LAN Dashboard';
      document.getElementById('service-subtitle').textContent = `Mode: ${data.service.access_mode} · Rev: ${revLabel} · ${reviewMode}`;
      document.getElementById('trust-banner').textContent = data.service.trust;

      const wikiLink = document.getElementById('wiki-link');
      const safeWiki = safeExternalUrl(data.service.wiki_url);
      if (safeWiki) wikiLink.href = safeWiki;

      syncSelect(document.getElementById('filter-project'), data.facets.projects, state.project, 'All projects');
      syncSelect(document.getElementById('ep-model'), data.facets.models, state.epModel, 'All models');
      syncSelect(document.getElementById('ep-workflow'), data.facets.workflows, state.epWorkflow, 'All workflows');

      document.getElementById('tab-count-episodes').textContent = String(data.counts.episode || 0);
      renderKpis(data);
      renderImpact(data);
      renderDailyChart(data.daily);
      renderVerification(data.verification, data.totals.episodes);
      renderFailuresAndTools(data.failures, data.top_tools);
      renderModelsTable(data.by_model);
      renderProjectsTable(data.by_project);
      renderReviewQueue(data.review_queue, data.service);
      renderExperiments(data.experiments, data.comparisons);

      if (state.tab === 'episodes') loadEpisodes();
      if (state.tab === 'audit') loadAudit();
    } catch (err) {
      setError(`Could not load dashboard metrics: ${err.message}`);
    }
  }

  async function loadEpisodes() {
    const params = new URLSearchParams({
      kind: 'episode',
      limit: String(state.epLimit),
      offset: String(state.epPage * state.epLimit),
    });
    if (state.project) params.set('project', state.project);
    if (state.classification) params.set('classification', state.classification);
    if (state.epQuery) params.set('q', state.epQuery);
    if (state.epModel) params.set('model', state.epModel);
    if (state.epWorkflow) params.set('workflow', state.epWorkflow);
    if (state.epOutcome) params.set('outcome', state.epOutcome);

    try {
      const data = await apiGet(`/v1/records?${params.toString()}`);
      state.epTotal = data.total;
      document.getElementById('episodes-summary').textContent = `${data.total} matching episode(s)`;
      const tbody = document.querySelector('#table-episodes tbody');
      if (!data.records.length) {
        tbody.replaceChildren(el('tr', {}, el('td', { colspan: 8, class: 'empty-state', text: 'No episodes match these filters.' })));
      } else {
        tbody.replaceChildren(...data.records.map(item => {
          const ep = item.record;
          const m = ep.metrics || {};
          const tot = (m.input_tokens || 0) + (m.output_tokens || 0);
          const cache = m.input_tokens ? (m.cached_input_tokens || 0) / m.input_tokens : null;
          const humanEff = item.effective_human_status || ep.outcome.human.status;
          const verifCell = el('td', {},
            statusPill(ep.outcome.agent_reported), ' ',
            el('span', { class: 'card-sub', text: `auto:${ep.outcome.automated.status}` }),
          );
          if (humanEff === 'passed' || humanEff === 'failed') {
            verifCell.appendChild(document.createTextNode(' '));
            verifCell.appendChild(statusPill(humanEff === 'passed' ? 'approved' : 'rejected'));
          }
          return el('tr', { onclick: () => openEpisodeDrawer(ep.id) },
            el('td', { class: 'mono', text: ep.recorded_at.slice(0, 10) }),
            el('td', {},
              el('div', { class: 'ep-id', text: ep.id }),
              el('div', { class: 'ep-summary', text: ep.task.summary }),
            ),
            el('td', { text: ep.project || 'General' }),
            el('td', { class: 'mono', text: `${ep.agent.name} / ${ep.agent.model || 'unknown'}` }),
            verifCell,
            el('td', { class: 'num', text: tot ? fmtCompact(tot) : '—' }),
            el('td', { class: 'num', text: fmtPct(cache) }),
            el('td', { class: 'num', text: fmtDur(m.duration_seconds) }),
          );
        }));
      }
      const totalPages = Math.max(1, Math.ceil(data.total / state.epLimit));
      document.getElementById('ep-page-info').textContent = `Page ${state.epPage + 1} of ${totalPages}`;
      document.getElementById('ep-prev').disabled = state.epPage === 0;
      document.getElementById('ep-next').disabled = (state.epPage + 1) * state.epLimit >= data.total;
    } catch (err) {
      setError(`Could not load episodes: ${err.message}`);
    }
  }

  async function loadAudit() {
    try {
      const data = await apiGet('/v1/audit?limit=100');
      const tbody = document.querySelector('#table-audit tbody');
      if (!data.events.length) {
        tbody.replaceChildren(el('tr', {}, el('td', { colspan: 7, class: 'empty-state', text: 'No audit entries yet.' })));
        return;
      }
      tbody.replaceChildren(...data.events.map(ev =>
        el('tr', {},
          el('td', { class: 'num', text: String(ev.sequence) }),
          el('td', { class: 'mono', text: ev.recorded_at }),
          el('td', { text: ev.actor }),
          el('td', { text: ev.action }),
          el('td', {}, el('span', { class: 'pill pill-neutral', text: ev.kind })),
          el('td', { class: 'mono', text: ev.record_id }),
          el('td', { class: 'mono', text: ev.sha256.slice(0, 12) }),
        )
      ));
    } catch (err) {
      setError(`Could not load audit trail: ${err.message}`);
    }
  }

  async function openEpisodeDrawer(episodeId) {
    state.drawerEpisodeId = episodeId;
    const drawer = document.getElementById('drawer');
    const body = document.getElementById('drawer-body');
    const title = document.getElementById('drawer-title');
    const meta = document.getElementById('drawer-meta');
    title.textContent = episodeId;
    meta.textContent = 'Loading…';
    body.replaceChildren();
    drawer.hidden = false;

    try {
      const [payload, fbPayload] = await Promise.all([
        apiGet(`/v1/episodes/${encodeURIComponent(episodeId)}`),
        apiGet(`/v1/episodes/${encodeURIComponent(episodeId)}/feedback`).catch(() => ({ records: [] })),
      ]);
      const ep = payload.record;
      const linked = fbPayload.records || [];
      const reviews = linked.filter(x => x.record.type === 'review');
      const latestReview = reviews.length ? reviews[0].record : null;
      const effectiveHuman = latestReview
        ? (latestReview.decision === 'approved' ? 'passed (approved)' : latestReview.decision === 'rejected' ? 'failed (rejected)' : ep.outcome.human.status)
        : ep.outcome.human.status;

      const m = ep.metrics || {};
      const tel = ep.telemetry || {};
      meta.textContent = `${ep.project || 'General'} · ${ep.task.workflow} · ${ep.agent.name}/${ep.agent.model || 'unknown'} · ${ep.recorded_at}`;

      const sections = [];
      const reviewEnabled = Boolean(state.dashboard && state.dashboard.service && state.dashboard.service.review_ui_enabled);

      if (reviewEnabled) {
        const bar = el('div', { class: 'drawer-review-bar' },
          el('span', { text: latestReview ? `Latest human review: ${latestReview.decision} (${latestReview.recorded_at.slice(0, 10)})` : 'Awaiting human review decision' }),
          el('button', {
            class: 'btn btn-approve', type: 'button', text: '✓ Approve',
            onclick: () => openReviewModal({ id: ep.id, project: ep.project || 'General', summary: ep.task.summary, automated: ep.outcome.automated.status, runtime: ep.outcome.runtime.status }, 'approved'),
          }),
          el('button', {
            class: 'btn btn-reject', type: 'button', text: '✕ Reject',
            onclick: () => openReviewModal({ id: ep.id, project: ep.project || 'General', summary: ep.task.summary, automated: ep.outcome.automated.status, runtime: ep.outcome.runtime.status }, 'rejected'),
          }),
        );
        sections.push(bar);
      }

      sections.push(el('div', { class: 'detail-section' },
        el('h3', { text: 'Task Summary' }),
        el('p', { text: ep.task.summary }),
      ));

      const nonCached = m.input_tokens != null ? Math.max(0, m.input_tokens - (m.cached_input_tokens || 0)) : null;
      const cacheRate = m.input_tokens ? (m.cached_input_tokens || 0) / m.input_tokens : null;
      sections.push(el('div', { class: 'detail-section' },
        el('h3', { text: 'Session Telemetry & Verification' }),
        el('div', { class: 'detail-grid' },
          kv('Agent Reported', ep.outcome.agent_reported),
          kv('Automated', ep.outcome.automated.status),
          kv('Runtime', ep.outcome.runtime.status),
          kv('Human', effectiveHuman),
          kv('Uncached In', fmtCompact(nonCached)),
          kv('Cached In', m.input_tokens ? `${fmtCompact(m.cached_input_tokens)} (${fmtPct(cacheRate)})` : '—'),
          kv('Output Tokens', fmtCompact(m.output_tokens)),
          kv('Est. Cost', fmtUsd(m.cost_usd)),
          kv('Duration', fmtDur(m.duration_seconds)),
          kv('Turns / Tools', `${m.turn_count ?? '—'} / ${m.tool_call_count ?? ep.tools.length}`),
          kv('Compactions', m.compaction_count ?? '—'),
          kv('Wiki/Learning', tel.retrieval_used || ep.knowledge.length ? 'Used' : 'Not recorded'),
        ),
      ));

      if (linked.length) {
        sections.push(el('div', { class: 'detail-section' },
          el('h3', { text: `Linked Reviews & Feedback (${linked.length})` }),
          el('ul', { class: 'detail-list' }, ...linked.map(item => {
            const fb = item.record;
            return el('li', {},
              statusPill(fb.decision), ' ',
              el('span', { class: 'pill pill-neutral', text: fb.type }), ' ',
              el('strong', { text: fb.proposal }),
              el('div', { class: 'card-sub mono', text: `${fb.recorded_at} · by ${item.provenance.ingested_by} · ${fb.id}` }),
            );
          })),
        ));
      }

      if (ep.approaches.length) {
        sections.push(el('div', { class: 'detail-section' },
          el('h3', { text: 'Approaches' }),
          el('ul', { class: 'detail-list' }, ...ep.approaches.map(a =>
            el('li', {}, statusPill(a.result), ' ', a.summary)
          )),
        ));
      }

      if (ep.knowledge.length) {
        sections.push(el('div', { class: 'detail-section' },
          el('h3', { text: 'Wiki Knowledge Referenced' }),
          el('ul', { class: 'detail-list' }, ...ep.knowledge.map(k => {
            const safe = safeExternalUrl(k.url);
            return el('li', {},
              safe ? el('a', { href: safe, target: '_blank', rel: 'noopener', text: k.url }) : el('span', { class: 'mono', text: k.url }),
              el('div', { class: 'card-sub mono', text: `rev ${k.revision.slice(0, 12)}` }),
            );
          })),
        ));
      }

      if (ep.evidence.length) {
        sections.push(el('div', { class: 'detail-section' },
          el('h3', { text: 'Evidence References' }),
          el('ul', { class: 'detail-list' }, ...ep.evidence.map(ev => {
            const safe = safeExternalUrl(ev.ref);
            return el('li', {},
              el('span', { class: 'pill pill-neutral', text: ev.kind }), ' ',
              el('strong', { class: 'mono', text: ev.id }), ': ', ev.summary,
              el('div', { class: 'card-sub mono' },
                safe ? el('a', { href: safe, target: '_blank', rel: 'noopener', text: ev.ref }) : ev.ref
              ),
            );
          })),
        ));
      }

      if (ep.failures.length) {
        sections.push(el('div', { class: 'detail-section' },
          el('h3', { text: 'Failures' }),
          el('ul', { class: 'detail-list' }, ...ep.failures.map(f =>
            el('li', {}, el('span', { class: 'pill pill-red', text: f.classification }), ' ', f.summary)
          )),
        ));
      }

      if (ep.limitations.length) {
        sections.push(el('div', { class: 'detail-section' },
          el('h3', { text: 'Limitations' }),
          el('ul', { class: 'detail-list' }, ...ep.limitations.map(l => el('li', { text: l }))),
        ));
      }

      body.replaceChildren(...sections);
    } catch (err) {
      body.replaceChildren(el('p', { class: 'empty-state', text: `Unable to load episode: ${err.message}` }));
    }
  }

  function openReviewModal(item, defaultDecision) {
    state.reviewTarget = item;
    document.getElementById('review-modal-episode').textContent = `${item.id} · ${item.project}`;
    document.getElementById('review-modal-context').textContent = `${item.summary} (automated: ${item.automated}, runtime: ${item.runtime})`;
    document.getElementById('review-decision').value = defaultDecision || 'approved';
    document.getElementById('review-summary').value = '';
    const errEl = document.getElementById('review-modal-error');
    errEl.hidden = true;
    errEl.textContent = '';

    const passRequired = Boolean(state.dashboard && state.dashboard.service && state.dashboard.service.review_passphrase_required);
    const passField = document.getElementById('review-passphrase-field');
    const passInput = document.getElementById('review-passphrase');
    passField.hidden = !passRequired;
    passInput.required = passRequired;
    if (passRequired) {
      const cached = readSessionPassphrase();
      passInput.value = cached;
      document.getElementById('review-remember-tab').checked = Boolean(cached);
    } else {
      passInput.value = '';
      document.getElementById('review-remember-tab').checked = false;
    }

    document.getElementById('review-modal').hidden = false;
    document.getElementById('review-summary').focus();
  }

  function closeReviewModal() {
    document.getElementById('review-modal').hidden = true;
    state.reviewTarget = null;
  }

  function kv(k, v) {
    return el('div', { class: 'detail-kv' },
      el('div', { class: 'detail-kv-k', text: k }),
      el('div', { class: 'detail-kv-v', text: String(v) }),
    );
  }

  function closeDrawer() {
    document.getElementById('drawer').hidden = true;
    state.drawerEpisodeId = null;
  }

  function bindEvents() {
    document.querySelectorAll('.tab').forEach(btn => {
      btn.addEventListener('click', () => switchTab(btn.dataset.tab));
    });
    document.getElementById('filter-classification').addEventListener('change', e => {
      state.classification = e.target.value;
      state.classificationAutoSwitched = true;
      state.epPage = 0;
      loadDashboard();
    });
    document.getElementById('filter-project').addEventListener('change', e => {
      state.project = e.target.value;
      state.epPage = 0;
      loadDashboard();
    });
    document.getElementById('filter-days').addEventListener('change', e => {
      state.days = e.target.value;
      loadDashboard();
    });
    document.getElementById('btn-refresh').addEventListener('click', loadDashboard);

    let searchTimer = null;
    document.getElementById('ep-search').addEventListener('input', e => {
      window.clearTimeout(searchTimer);
      searchTimer = window.setTimeout(() => {
        state.epQuery = e.target.value.trim();
        state.epPage = 0;
        loadEpisodes();
      }, 200);
    });
    ['ep-model', 'ep-workflow', 'ep-outcome'].forEach(id => {
      document.getElementById(id).addEventListener('change', e => {
        if (id === 'ep-model') state.epModel = e.target.value;
        if (id === 'ep-workflow') state.epWorkflow = e.target.value;
        if (id === 'ep-outcome') state.epOutcome = e.target.value;
        state.epPage = 0;
        loadEpisodes();
      });
    });
    document.getElementById('ep-prev').addEventListener('click', () => {
      if (state.epPage > 0) { state.epPage -= 1; loadEpisodes(); }
    });
    document.getElementById('ep-next').addEventListener('click', () => {
      if ((state.epPage + 1) * state.epLimit < state.epTotal) { state.epPage += 1; loadEpisodes(); }
    });

    document.getElementById('drawer-close').addEventListener('click', closeDrawer);
    document.getElementById('drawer-backdrop').addEventListener('click', closeDrawer);

    document.getElementById('review-modal-close').addEventListener('click', closeReviewModal);
    document.getElementById('review-modal-backdrop').addEventListener('click', closeReviewModal);
    document.getElementById('review-cancel').addEventListener('click', closeReviewModal);

    document.getElementById('review-form').addEventListener('submit', async e => {
      e.preventDefault();
      if (!state.reviewTarget) return;
      const errEl = document.getElementById('review-modal-error');
      const submitBtn = document.getElementById('review-submit');
      errEl.hidden = true;

      const passRequired = Boolean(state.dashboard && state.dashboard.service && state.dashboard.service.review_passphrase_required);
      const decision = document.getElementById('review-decision').value;
      const summary = document.getElementById('review-summary').value.trim();
      const passphrase = passRequired ? document.getElementById('review-passphrase').value : '';
      const remember = passRequired && document.getElementById('review-remember-tab').checked;

      submitBtn.disabled = true;
      submitBtn.textContent = 'Saving…';
      try {
        await apiPostReview({ episode_id: state.reviewTarget.id, decision, summary }, passphrase);
        if (passRequired) saveSessionPassphrase(remember ? passphrase : '');
        const targetId = state.reviewTarget.id;
        closeReviewModal();
        await loadDashboard();
        if (state.drawerEpisodeId === targetId) {
          await openEpisodeDrawer(targetId);
        }
      } catch (err) {
        if (err.message.toLowerCase().includes('passphrase')) saveSessionPassphrase('');
        errEl.textContent = err.message;
        errEl.hidden = false;
      } finally {
        submitBtn.disabled = false;
        submitBtn.textContent = 'Record Decision';
      }
    });

    document.addEventListener('keydown', e => {
      if (e.key === 'Escape') {
        if (!document.getElementById('review-modal').hidden) closeReviewModal();
        else closeDrawer();
      }
    });
  }

  initTheme();
  bindEvents();
  loadDashboard();
})();
