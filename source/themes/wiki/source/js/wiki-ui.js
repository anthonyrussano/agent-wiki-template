// Browser-side presentation for Git-derived dates, theme toggling, code/markdown
// copy actions, sticky TOC scrollspy, responsive tables, and sortable catalogs.
(function initializeWikiUi() {
  'use strict';

  const DAY = 86400000;
  const recentDays = Number(document.body.dataset.recentDays) || 7;
  const now = Date.now();

  function storage(kind) {
    try {
      return window[kind];
    } catch (error) {
      return null;
    }
  }

  function read(kind, key) {
    try {
      return storage(kind)?.getItem(key) || null;
    } catch (error) {
      return null;
    }
  }

  function save(kind, key, value) {
    try {
      storage(kind)?.setItem(key, value);
    } catch (error) {
      // Private browsing or blocked storage: the feature degrades silently.
    }
  }

  async function copyToClipboard(text) {
    if (navigator.clipboard && window.isSecureContext) {
      await navigator.clipboard.writeText(text);
      return;
    }
    const ta = document.createElement('textarea');
    ta.value = text;
    ta.setAttribute('readonly', '');
    ta.style.position = 'fixed';
    ta.style.opacity = '0';
    document.body.appendChild(ta);
    ta.select();
    document.execCommand('copy');
    ta.remove();
  }

  function flashButton(button, successText) {
    const label = button.querySelector('span') || button;
    const original = label.textContent;
    button.classList.add('is-copied');
    label.textContent = successText;
    window.setTimeout(() => {
      button.classList.remove('is-copied');
      label.textContent = original;
    }, 1800);
  }

  function age(milliseconds, short) {
    const units = [
      ['year', 365 * DAY, 'y'],
      ['month', 30 * DAY, 'mo'],
      ['week', 7 * DAY, 'w'],
      ['day', DAY, 'd'],
      ['hour', 3600000, 'h'],
      ['minute', 60000, 'm']
    ];
    for (const [name, size, abbreviation] of units) {
      const count = Math.floor(milliseconds / size);
      if (count >= 1) return short ? `${count}${abbreviation}` : `${count} ${name}${count === 1 ? '' : 's'}`;
    }
    return short ? 'now' : 'moments';
  }

  const startOfToday = new Date(now).setHours(0, 0, 0, 0);

  function relative(timestamp, short) {
    const elapsed = now - timestamp;
    if (elapsed < 60000) return short ? 'now' : 'just now';
    if (short) return age(elapsed, true);
    if (timestamp >= startOfToday) return `${age(elapsed, false)} ago`;
    const days = Math.round((startOfToday - new Date(timestamp).setHours(0, 0, 0, 0)) / DAY);
    if (days === 1) return 'yesterday';
    if (days < 14) return `${days} days ago`;
    return `${age(elapsed, false)} ago`;
  }

  document.querySelectorAll('time[data-relative]').forEach(element => {
    const timestamp = Date.parse(element.getAttribute('datetime'));
    if (Number.isNaN(timestamp)) return;
    const mode = element.dataset.relative;
    if (mode === 'append') element.textContent = `${element.textContent} (${relative(timestamp, false)})`;
    else element.textContent = relative(timestamp, mode === 'short');
  });

  document.querySelectorAll('.fresh-badge').forEach(badge => {
    const created = Date.parse(badge.dataset.created || '');
    const updated = Date.parse(badge.dataset.updated || '');
    const span = recentDays * DAY;
    if (!Number.isNaN(created) && now - created < span) {
      badge.textContent = 'New';
      badge.classList.add('fresh-new');
    } else if (!Number.isNaN(updated) && now - updated < span) {
      badge.textContent = 'Updated';
      badge.classList.add('fresh-updated');
    } else {
      return;
    }
    badge.title = `Within the last ${recentDays} days`;
    badge.hidden = false;
  });

  document.querySelectorAll('.stale-notice').forEach(notice => {
    const updated = Date.parse(notice.dataset.updated || '');
    const limit = Number(notice.dataset.staleDays) * DAY;
    if (Number.isNaN(updated) || !limit || now - updated < limit) return;
    notice.querySelector('[data-stale-age]').textContent = age(now - updated, false);
    notice.hidden = false;
  });

  document.querySelectorAll('[data-updated-since]').forEach(element => {
    const limit = Number(element.dataset.updatedSince) * DAY;
    const dates = (element.dataset.dates || '').split(',').map(Date.parse).filter(value => !Number.isNaN(value));
    element.textContent = String(dates.filter(value => now - value < limit).length);
  });

  initializeThemeToggle();
  initializeChangeFeed();
  initializeArticleTables();
  initializeArticleEnhancements();
  initializeTocScrollspy();

  function initializeThemeToggle() {
    const toggle = document.getElementById('theme-toggle');
    if (!toggle) return;

    function sync(theme) {
      document.documentElement.dataset.theme = theme;
      const isDark = theme === 'dark';
      toggle.setAttribute('aria-label', isDark ? 'Switch to light theme' : 'Switch to dark theme');
      toggle.title = isDark ? 'Switch to light theme' : 'Switch to dark theme';
      const icon = toggle.querySelector('.fa');
      if (icon) {
        icon.classList.toggle('fa-sun-o', isDark);
        icon.classList.toggle('fa-moon-o', !isDark);
      }
    }

    sync(document.documentElement.dataset.theme === 'dark' ? 'dark' : 'light');

    toggle.addEventListener('click', () => {
      const next = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
      save('localStorage', 'wiki:theme', next);
      sync(next);
    });
  }

  function initializeArticleEnhancements() {
    // Copy Markdown button (fetches canonical index.md export)
    document.querySelectorAll('[data-copy-markdown]').forEach(button => {
      button.addEventListener('click', async () => {
        const href = button.dataset.copyMarkdown;
        if (!href) return;
        try {
          const response = await window.fetch(href, { headers: { Accept: 'text/markdown, text/plain' } });
          if (!response.ok) throw new Error('fetch failed');
          const markdown = await response.text();
          await copyToClipboard(markdown);
          flashButton(button, 'Copied!');
        } catch (error) {
          flashButton(button, 'Copy failed');
        }
      });
    });

    // Copy arbitrary CLI snippet
    document.querySelectorAll('[data-copy-text]').forEach(button => {
      button.addEventListener('click', async () => {
        try {
          await copyToClipboard(button.dataset.copyText || '');
          flashButton(button, 'Copied!');
        } catch (error) {
          flashButton(button, 'Copy failed');
        }
      });
    });

    // Close <details class="agent-menu"> on outside click or Escape
    document.addEventListener('click', event => {
      document.querySelectorAll('details.agent-menu[open]').forEach(menu => {
        if (!menu.contains(event.target)) menu.removeAttribute('open');
      });
    });
    document.addEventListener('keydown', event => {
      if (event.key === 'Escape') {
        document.querySelectorAll('details.agent-menu[open]').forEach(menu => menu.removeAttribute('open'));
      }
    });

    const entry = document.querySelector('.article-entry');
    if (!entry) return;

    // Wrap Markdown tables (not Hexo code highlight tables) in horizontal scroll containers.
    entry.querySelectorAll('table').forEach(table => {
      if (table.closest('.highlight') || table.closest('.table-scroll')) return;
      const wrapper = document.createElement('div');
      wrapper.className = 'table-scroll';
      table.parentNode.insertBefore(wrapper, table);
      wrapper.appendChild(table);
    });

    // Add Copy Code buttons + language badges on Hexo highlight blocks & standalone <pre> blocks.
    entry.querySelectorAll('figure.highlight').forEach(figure => {
      if (figure.querySelector('.code-toolbar')) return;
      const langClass = Array.from(figure.classList).find(name => name !== 'highlight' && name !== 'plaintext');
      const codeCell = figure.querySelector('td.code pre') || figure.querySelector('pre');
      if (!codeCell) return;

      const toolbar = document.createElement('div');
      toolbar.className = 'code-toolbar';
      if (langClass) {
        const badge = document.createElement('span');
        badge.className = 'code-lang';
        badge.textContent = langClass;
        toolbar.appendChild(badge);
      }
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'code-copy-btn';
      btn.innerHTML = '<i class="fa fa-copy" aria-hidden="true"></i> <span>Copy</span>';
      btn.addEventListener('click', async () => {
        const lines = Array.from(codeCell.querySelectorAll('.line'));
        const text = lines.length ? lines.map(line => line.textContent).join('\n') : codeCell.textContent;
        try {
          await copyToClipboard(text);
          flashButton(btn, 'Copied');
        } catch (error) {
          flashButton(btn, 'Error');
        }
      });
      toolbar.appendChild(btn);
      figure.insertBefore(toolbar, figure.firstChild);
    });

    entry.querySelectorAll('pre').forEach(pre => {
      if (pre.closest('figure.highlight') || pre.parentElement?.classList.contains('code-wrap')) return;
      const wrap = document.createElement('div');
      wrap.className = 'code-wrap';
      pre.parentNode.insertBefore(wrap, pre);
      wrap.appendChild(pre);
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'code-copy-btn code-copy-floating';
      btn.innerHTML = '<i class="fa fa-copy" aria-hidden="true"></i> <span>Copy</span>';
      btn.addEventListener('click', async () => {
        try {
          await copyToClipboard(pre.textContent || '');
          flashButton(btn, 'Copied');
        } catch (error) {
          flashButton(btn, 'Error');
        }
      });
      wrap.appendChild(btn);
    });

    // Add clickable heading anchor permalinks without mutating static TOC or search text.
    entry.querySelectorAll('h2[id], h3[id], h4[id]').forEach(heading => {
      if (heading.querySelector('.heading-anchor')) return;
      const anchor = document.createElement('a');
      anchor.className = 'heading-anchor';
      anchor.href = `#${encodeURIComponent(heading.id)}`;
      anchor.setAttribute('aria-label', `Link to section ${heading.textContent.trim()}`);
      anchor.textContent = '#';
      anchor.addEventListener('click', event => {
        const url = new URL(window.location.href);
        url.hash = heading.id;
        copyToClipboard(url.href).catch(() => {});
      });
      heading.appendChild(anchor);
    });
  }

  function initializeTocScrollspy() {
    const tocNav = document.querySelector('.article-toc-nav');
    if (!tocNav || !('IntersectionObserver' in window)) return;
    const links = Array.from(tocNav.querySelectorAll('a.toc-link[href^="#"]'));
    if (!links.length) return;

    const pairs = links.map(link => {
      const id = decodeURIComponent(link.getAttribute('href').slice(1));
      return { link, target: document.getElementById(id) };
    }).filter(item => item.target);
    if (!pairs.length) return;

    let activeLink = null;
    function setActive(link) {
      if (activeLink === link) return;
      if (activeLink) activeLink.classList.remove('is-active');
      activeLink = link;
      if (activeLink) activeLink.classList.add('is-active');
    }

    const visible = new Set();
    const observer = new IntersectionObserver(entries => {
      entries.forEach(entry => {
        if (entry.isIntersecting) visible.add(entry.target);
        else visible.delete(entry.target);
      });
      const firstVisible = pairs.find(pair => visible.has(pair.target));
      if (firstVisible) {
        setActive(firstVisible.link);
      } else {
        // Pick the last heading scrolled past the top of the viewport.
        let candidate = pairs[0];
        for (const pair of pairs) {
          if (pair.target.getBoundingClientRect().top <= 120) candidate = pair;
          else break;
        }
        setActive(candidate.link);
      }
    }, { rootMargin: '-72px 0px -65% 0px', threshold: 0 });

    pairs.forEach(pair => observer.observe(pair.target));
    setActive(pairs[0].link);
  }

  function initializeChangeFeed() {
    const feed = document.querySelector('.home-changes');
    if (!feed) return;

    const commits = Array.from(feed.querySelectorAll('.change-commit'));
    const showOlder = document.getElementById('show-older-changes');
    const empty = feed.querySelector('.change-filter-empty');
    let filter = 'all';
    let expanded = false;

    let previousVisit = read('sessionStorage', 'wiki:previousVisit');
    if (previousVisit === null) {
      previousVisit = read('localStorage', 'wiki:lastVisit') || '';
      save('sessionStorage', 'wiki:previousVisit', previousVisit);
    }
    save('localStorage', 'wiki:lastVisit', new Date(now).toISOString());

    const since = Date.parse(previousVisit);
    if (!Number.isNaN(since)) {
      const unseen = commits.filter(commit => Date.parse(commit.dataset.date) > since);
      unseen.forEach(commit => commit.classList.add('is-unseen'));
      const note = feed.querySelector('.last-visit');
      note.textContent = unseen.length
        ? `${unseen.length} change${unseen.length === 1 ? '' : 's'} since your last visit ${relative(since, false)}.`
        : `No changes since your last visit ${relative(since, false)}.`;
      note.hidden = false;
    }

    function render() {
      let visibleCount = 0;
      commits.forEach(commit => {
        const items = Array.from(commit.querySelectorAll('.change'));
        items.forEach(item => {
          item.hidden = filter !== 'all' && item.dataset.status !== filter;
        });
        const matches = items.some(item => !item.hidden);
        const overflow = commit.hasAttribute('data-overflow') && !expanded && filter === 'all';
        commit.hidden = !matches || overflow;
        if (!commit.hidden) visibleCount += 1;
      });
      feed.querySelectorAll('.change-day').forEach(day => {
        day.hidden = !Array.from(day.querySelectorAll('.change-commit')).some(commit => !commit.hidden);
      });
      empty.hidden = visibleCount > 0;
      if (showOlder) showOlder.hidden = expanded || filter !== 'all';
    }

    feed.querySelectorAll('[data-change-filter]').forEach(button => {
      button.addEventListener('click', () => {
        filter = button.dataset.changeFilter;
        feed.querySelectorAll('[data-change-filter]').forEach(other => {
          other.setAttribute('aria-pressed', String(other === button));
        });
        render();
      });
    });

    if (showOlder) {
      showOlder.addEventListener('click', () => {
        expanded = true;
        render();
      });
    }
  }

  function initializeArticleTables() {
    document.querySelectorAll('table[data-sortable]').forEach(table => {
      const body = table.tBodies[0];
      const headers = Array.from(table.tHead.rows[0].cells);
      const panel = table.closest('.article-table-panel');
      const filter = panel && panel.querySelector('#article-table-filter');
      const count = panel && panel.querySelector('[data-table-count]');
      const empty = panel && panel.querySelector('.article-table-empty');

      headers.forEach((header, column) => {
        const button = header.querySelector('button');
        if (!button) return;
        button.addEventListener('click', () => {
          const current = header.getAttribute('aria-sort');
          const numeric = header.dataset.sort === 'number';
          // First click on text columns sorts A->Z (ascending); numbers/dates sort descending.
          const isDateCol = /updated|created/i.test(button.textContent);
          const descending = current ? current === 'ascending' : (numeric || isDateCol);
          headers.forEach(other => other.removeAttribute('aria-sort'));
          header.setAttribute('aria-sort', descending ? 'descending' : 'ascending');
          const rows = Array.from(body.rows).sort((a, b) => {
            const left = a.cells[column].dataset.value || '';
            const right = b.cells[column].dataset.value || '';
            const order = numeric ? Number(left) - Number(right) : left.localeCompare(right);
            return descending ? -order : order;
          });
          body.append(...rows);
        });
      });

      if (filter) {
        filter.addEventListener('input', () => {
          const terms = filter.value.toLowerCase().split(/\s+/).filter(Boolean);
          let shown = 0;
          Array.from(body.rows).forEach(row => {
            row.hidden = !terms.every(term => row.dataset.search.includes(term));
            if (!row.hidden) shown += 1;
          });
          if (count) count.textContent = String(shown);
          if (empty) empty.hidden = shown > 0;
        });
      }
    });
  }
})();
