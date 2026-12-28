import {
  renderDayDetail,
  renderFooter,
  renderHeader,
  renderKpiCards,
  renderPaperLibrary,
  renderTopicChart,
} from './components.js';
import {
  buildHeatmapGrid,
  escapeHtml,
  getFilteredDayInfo,
  parseIsoDate,
  renderHeatmapHtml,
} from './heatmap.js';
import { messages } from './i18n.js';

const params = new URLSearchParams(window.location.search);

const state = {
  data: null,
  isEmbed: params.get('embed') === 'true' || params.get('embed') === '1',
  lang: params.get('lang') || localStorage.getItem('zg-lang') || 'ko',
  theme: params.get('theme') || localStorage.getItem('zg-theme') || 'system',
  palette: params.get('palette') || localStorage.getItem('zg-palette') || 'green',
  yearMode: 'rolling',
  activeTag: null,
  selectedDate: null,
  libraryTab: 'all',
  searchQuery: '',
  sortBy: 'recent',
};

function resolveTheme(pref) {
  if (pref === 'dark' || pref === 'light') return pref;
  return window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
}

function applyThemeAndPalette() {
  const resolved = resolveTheme(state.theme);
  document.documentElement.setAttribute('data-theme', resolved);
  document.documentElement.setAttribute('data-palette', state.palette);
  document.documentElement.lang = state.lang;
  if (state.isEmbed) {
    document.documentElement.classList.add('is-embed');
    document.body.classList.add('is-embed');
  }
}

function findMostRecentActiveDate(dailyActivity, activeTag, grassConfig, yearMode = 'rolling') {
  const dates = Object.keys(dailyActivity || {})
    .filter((iso) => yearMode === 'rolling' || iso.startsWith(`${yearMode}-`))
    .sort()
    .reverse();
  for (const iso of dates) {
    const info = getFilteredDayInfo(dailyActivity[iso], activeTag, grassConfig);
    if (info && info.level >= 1) return iso;
  }
  return dates[0] || null;
}

function render() {
  const root = document.getElementById('app');
  if (!root || !state.data) return;

  const data = state.data;
  const t = messages[state.lang] || messages.ko;
  const refDateIso = (data.updatedAt || new Date().toISOString()).slice(0, 10);

  const grid = buildHeatmapGrid(
    data.dailyActivity || {},
    state.yearMode,
    refDateIso,
    state.activeTag,
    data.grassConfig
  );

  const selectedDayInfo = state.selectedDate
    ? getFilteredDayInfo((data.dailyActivity || {})[state.selectedDate], state.activeTag, data.grassConfig)
    : null;

  const heatmapSection = `
    <section class="card heatmap-section" aria-label="Paper reading contribution graph">
      ${renderHeatmapHtml(grid, state, t, data)}
      ${renderDayDetail(state.selectedDate, selectedDayInfo, state, t)}
      ${
        state.isEmbed
          ? `<div style="margin-top:12px; text-align:right;"><a class="embed-footer-link" href="./" target="_top">${escapeHtml(t.viewFullPage)} &nearr;</a></div>`
          : ''
      }
    </section>
  `;

  if (state.isEmbed) {
    root.innerHTML = heatmapSection;
  } else {
    root.innerHTML = `
      ${renderHeader(data, { ...state, theme: resolveTheme(state.theme) }, t)}
      ${renderKpiCards(data, t)}
      ${heatmapSection}
      <div class="lower-grid">
        ${renderTopicChart(data, state, t)}
        ${renderPaperLibrary(data, state, t)}
      </div>
      ${renderFooter(data, t)}
    `;
  }

  bindEvents();
}

function bindEvents() {
  const root = document.getElementById('app');
  if (!root) return;

  // Search input (preserve cursor without full re-render flicker)
  const searchEl = document.getElementById('paper-search');
  if (searchEl) {
    searchEl.addEventListener('input', (e) => {
      state.searchQuery = e.target.value;
      const pos = e.target.selectionStart;
      render();
      const refreshed = document.getElementById('paper-search');
      if (refreshed) {
        refreshed.focus();
        if (pos !== null) refreshed.setSelectionRange(pos, pos);
      }
    });
  }

  const sortEl = document.getElementById('paper-sort');
  if (sortEl) {
    sortEl.addEventListener('change', (e) => {
      state.sortBy = e.target.value;
      render();
    });
  }
}

function setupDelegatedHandlers() {
  const root = document.getElementById('app');
  const tooltip = document.getElementById('tooltip');
  if (!root) return;

  root.addEventListener('click', (e) => {
    const target = e.target.closest('button');
    if (!target) return;

    if (target.hasAttribute('data-toggle-theme')) {
      const next = resolveTheme(state.theme) === 'dark' ? 'light' : 'dark';
      state.theme = next;
      localStorage.setItem('zg-theme', next);
      applyThemeAndPalette();
      render();
      return;
    }

    if (target.hasAttribute('data-toggle-lang')) {
      state.lang = state.lang === 'ko' ? 'en' : 'ko';
      localStorage.setItem('zg-lang', state.lang);
      applyThemeAndPalette();
      render();
      return;
    }

    if (target.hasAttribute('data-set-palette')) {
      const p = target.getAttribute('data-set-palette');
      if (p) {
        state.palette = p;
        localStorage.setItem('zg-palette', p);
        applyThemeAndPalette();
        render();
      }
      return;
    }

    if (target.hasAttribute('data-year')) {
      state.yearMode = target.getAttribute('data-year') || 'rolling';
      state.selectedDate = findMostRecentActiveDate(
        state.data?.dailyActivity,
        state.activeTag,
        state.data?.grassConfig,
        state.yearMode
      );
      render();
      return;
    }

    if (target.hasAttribute('data-date')) {
      state.selectedDate = target.getAttribute('data-date');
      render();
      return;
    }

    if (target.hasAttribute('data-clear-tag')) {
      state.activeTag = null;
      state.selectedDate = findMostRecentActiveDate(
        state.data?.dailyActivity,
        null,
        state.data?.grassConfig
      );
      render();
      return;
    }

    if (target.hasAttribute('data-tag')) {
      const clicked = target.getAttribute('data-tag');
      state.activeTag = state.activeTag === clicked ? null : clicked;
      state.selectedDate = findMostRecentActiveDate(
        state.data?.dailyActivity,
        state.activeTag,
        state.data?.grassConfig
      );
      render();
      return;
    }

    if (target.hasAttribute('data-tab')) {
      state.libraryTab = target.getAttribute('data-tab') || 'all';
      render();
      return;
    }
  });

  // Hover tooltip for grass cells
  root.addEventListener('pointerover', (e) => {
    const cell = e.target.closest('.day-cell[data-date]');
    if (!cell || !tooltip) return;

    const t = messages[state.lang] || messages.ko;
    const iso = cell.getAttribute('data-date');
    const notes = Number(cell.getAttribute('data-notes') || 0);
    const hl = Number(cell.getAttribute('data-highlights') || 0);
    const papers = Number(cell.getAttribute('data-papers') || 0);
    const dt = parseIsoDate(iso);
    const wd = t.weekdays[dt.getDay()];

    const summaryLine =
      papers > 0 || notes > 0 || hl > 0
        ? t.tipSummary(papers, notes, hl)
        : t.noActivity;

    tooltip.innerHTML = `
      <strong>${escapeHtml(iso)} (${escapeHtml(wd)})</strong>
      <div>${escapeHtml(summaryLine)}</div>
      ${papers > 0 ? `<div class="tip-sub">${escapeHtml(t.tipClickHint)}</div>` : ''}
    `;
    tooltip.hidden = false;

    const rect = cell.getBoundingClientRect();
    const tipRect = tooltip.getBoundingClientRect();
    let left = rect.left + rect.width / 2 - tipRect.width / 2;
    left = Math.max(8, Math.min(window.innerWidth - tipRect.width - 8, left));
    let top = rect.top - tipRect.height - 8;
    if (top < 8) top = rect.bottom + 8;

    tooltip.style.left = `${left}px`;
    tooltip.style.top = `${top}px`;
  });

  root.addEventListener('pointerout', (e) => {
    const cell = e.target.closest('.day-cell[data-date]');
    if (cell && tooltip) {
      tooltip.hidden = true;
    }
  });

  window.addEventListener(
    'scroll',
    () => {
      if (tooltip && !tooltip.hidden) tooltip.hidden = true;
    },
    { passive: true }
  );
}

async function init() {
  applyThemeAndPalette();
  setupDelegatedHandlers();

  try {
    const res = await fetch('./data/reading-data.json', { cache: 'no-cache' });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    state.data = data;

    // Apply defaults from data.site when user hasn't manually overridden them
    if (!params.get('lang') && !localStorage.getItem('zg-lang') && data.site?.defaultLang) {
      state.lang = data.site.defaultLang;
    }
    if (!params.get('theme') && !localStorage.getItem('zg-theme') && data.site?.defaultTheme) {
      state.theme = data.site.defaultTheme;
    }
    if (!params.get('palette') && !localStorage.getItem('zg-palette') && data.site?.accentPalette) {
      state.palette = data.site.accentPalette;
    }
    if (data.profile?.name && data.site?.title) {
      document.title = `${data.profile.name} · ${data.site.title}`;
    }

    state.selectedDate = findMostRecentActiveDate(
      data.dailyActivity,
      state.activeTag,
      data.grassConfig
    );

    applyThemeAndPalette();
    render();
  } catch (err) {
    const root = document.getElementById('app');
    const t = messages[state.lang] || messages.ko;
    if (root) {
      root.innerHTML = `<div class="card" style="padding:28px; text-align:center;">
        <p style="margin:0 0 8px; font-weight:600;">${escapeHtml(t.errorLoad)}</p>
        <p style="margin:0; font-size:12.5px; color:var(--fg-muted);">${escapeHtml(String(err))}</p>
      </div>`;
    }
  }
}

init();
