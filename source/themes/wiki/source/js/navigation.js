(function initializeNavigation() {
  'use strict';

  const categories = document.getElementById('categories');
  const tags = document.getElementById('tags');
  const indexToggle = document.getElementById('index-toggle');
  const keywordToggle = document.getElementById('keyword-toggle');
  const expandAll = document.getElementById('allExpand');
  const filterInput = document.getElementById('index-filter');
  const sortSelect = document.getElementById('index-sort');
  const emptyMessage = categories && categories.querySelector('.index-empty');
  const SORT_KEY = 'wiki:indexSort';

  if (!categories || !tags || !indexToggle || !keywordToggle || !expandAll) {
    return;
  }

  function setPanel(panel, toggle, visible) {
    panel.hidden = !visible;
    toggle.setAttribute('aria-expanded', String(visible));
    toggle.classList.toggle('is-active', visible);
  }

  function closeDrawers() {
    setPanel(categories, indexToggle, false);
    setPanel(tags, keywordToggle, false);
    expandAll.hidden = true;
  }

  function togglePanel(panel, toggle, otherPanel, otherToggle) {
    const showPanel = panel.hidden;
    setPanel(panel, toggle, showPanel);
    setPanel(otherPanel, otherToggle, false);
    expandAll.hidden = panel !== categories || !showPanel;
    if (panel === categories && showPanel && filterInput) filterInput.focus({ preventScroll: true });
  }

  function childList(directory) {
    return Array.from(directory.children).find(child => child.tagName === 'UL');
  }

  function directoryToggle(directory) {
    return directory.querySelector(':scope > .directory-row > [data-role="directory"], :scope > [data-role="directory"]');
  }

  function setDirectoryExpanded(directory, expanded) {
    const toggle = directoryToggle(directory);
    const subtree = childList(directory);

    if (!toggle || !subtree) {
      return;
    }

    directory.classList.toggle('open', expanded);
    toggle.setAttribute('aria-expanded', String(expanded));
    const icon = toggle.querySelector('.fa');

    if (icon) {
      icon.classList.toggle('fa-folder-open', expanded);
      icon.classList.toggle('fa-folder', !expanded);
    }
  }

  function syncExpandAllButton() {
    const dirs = Array.from(categories.querySelectorAll('.directory'));
    const allOpen = dirs.length > 0 && dirs.every(dir => dir.classList.contains('open'));
    expandAll.setAttribute('aria-expanded', String(allOpen));
    expandAll.setAttribute('aria-label', allOpen ? 'Collapse all categories' : 'Expand all categories');
    const icon = expandAll.querySelector('.fa');
    const label = expandAll.querySelector('span');
    if (icon) {
      icon.classList.toggle('fa-angle-double-up', allOpen);
      icon.classList.toggle('fa-angle-double-down', !allOpen);
    }
    if (label) {
      label.textContent = allOpen ? 'Collapse all' : 'Expand all';
    }
  }

  indexToggle.addEventListener('click', () => {
    togglePanel(categories, indexToggle, tags, keywordToggle);
  });

  keywordToggle.addEventListener('click', () => {
    togglePanel(tags, keywordToggle, categories, indexToggle);
  });

  document.querySelectorAll('[data-close-drawers]').forEach(button => {
    button.addEventListener('click', closeDrawers);
  });

  document.addEventListener('keydown', event => {
    if (event.key !== 'Escape') return;
    if (filterInput && document.activeElement === filterInput && filterInput.value) return;
    if (!categories.hidden || !tags.hidden) {
      closeDrawers();
    }
  });

  // Track user's manual expand/collapse state separately from temporary filter expansion.
  const userOpenState = new Map(Array.from(categories.querySelectorAll('.directory'), directory => [directory, directory.classList.contains('open')]));

  categories.addEventListener('click', event => {
    const toggle = event.target.closest('[data-role="directory"]');
    if (!toggle) return;
    const directory = toggle.closest('.directory');
    const nextState = !directory.classList.contains('open');
    setDirectoryExpanded(directory, nextState);
    if (!filterInput || !filterInput.value.trim()) {
      userOpenState.set(directory, nextState);
    }
    syncExpandAllButton();
  });

  expandAll.addEventListener('click', () => {
    const expanded = expandAll.getAttribute('aria-expanded') !== 'true';
    categories.querySelectorAll('.directory').forEach(directory => {
      setDirectoryExpanded(directory, expanded);
      userOpenState.set(directory, expanded);
    });
    syncExpandAllButton();
  });

  // Sorting: folders and articles within each folder, by name or by last update.
  function sortTree(mode) {
    categories.querySelectorAll('ul.category-tree').forEach(list => {
      const items = Array.from(list.children).filter(item => item.tagName === 'LI');
      const compare = mode === 'updated'
        ? (a, b) => (b.dataset.updated || '').localeCompare(a.dataset.updated || '')
        : (a, b) => (a.dataset.name || '').localeCompare(b.dataset.name || '');
      const folders = items.filter(item => item.classList.contains('directory')).sort(compare);
      const files = items.filter(item => item.classList.contains('file')).sort(compare);
      list.append(...folders, ...files);
    });
  }

  if (sortSelect) {
    try {
      sortSelect.value = window.localStorage.getItem(SORT_KEY) || 'name';
    } catch (error) {
      sortSelect.value = 'name';
    }
    if (sortSelect.value !== 'name') sortTree(sortSelect.value);
    sortSelect.addEventListener('change', () => {
      sortTree(sortSelect.value);
      try {
        window.localStorage.setItem(SORT_KEY, sortSelect.value);
      } catch (error) {
        // Preference is not remembered when storage is unavailable.
      }
    });
  }

  function applyFilter() {
    const terms = filterInput.value.toLowerCase().split(/\s+/).filter(Boolean);

    if (!terms.length) {
      categories.querySelectorAll('.directory, .file').forEach(item => {
        item.hidden = false;
      });
      userOpenState.forEach((open, directory) => setDirectoryExpanded(directory, open));
      syncExpandAllButton();
      if (emptyMessage) emptyMessage.hidden = true;
      return;
    }

    const matches = item => terms.every(term => (item.dataset.search || '').includes(term));

    function visit(list, ancestorMatched) {
      let anyVisible = false;
      Array.from(list.children).forEach(item => {
        if (item.classList.contains('file')) {
          item.hidden = !(ancestorMatched || matches(item));
        } else if (item.classList.contains('directory')) {
          const selfMatched = ancestorMatched || matches(item);
          const childVisible = visit(childList(item), selfMatched);
          item.hidden = !(selfMatched || childVisible);
          setDirectoryExpanded(item, childVisible && !item.hidden);
        }
        if (!item.hidden) anyVisible = true;
      });
      return anyVisible;
    }

    const root = categories.querySelector('ul.category-tree');
    const anyVisible = visit(root, false);
    if (emptyMessage) emptyMessage.hidden = anyVisible;
  }

  if (filterInput) {
    filterInput.addEventListener('input', applyFilter);
    filterInput.addEventListener('keydown', event => {
      if (event.key === 'Escape') {
        if (filterInput.value) {
          event.stopPropagation();
          filterInput.value = '';
          applyFilter();
        } else {
          closeDrawers();
        }
      }
    });
  }

  syncExpandAllButton();

  if (window.location.hash === '#index') {
    togglePanel(categories, indexToggle, tags, keywordToggle);
  }
})();
