// GitHub-style 52-week heatmap grid builder & date helpers

export function escapeHtml(str) {
  return String(str ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

export function safeUrl(url) {
  if (!url || typeof url !== 'string') return null;
  const trimmed = url.trim();
  if (trimmed.startsWith('https://') || trimmed.startsWith('http://')) {
    return trimmed;
  }
  return null;
}

export function parseIsoDate(iso) {
  const [y, m, d] = iso.split('-').map(Number);
  return new Date(y, m - 1, d);
}

export function formatIsoDate(dt) {
  const y = dt.getFullYear();
  const m = String(dt.getMonth() + 1).padStart(2, '0');
  const d = String(dt.getDate()).padStart(2, '0');
  return `${y}-${m}-${d}`;
}

export function addDays(dt, n) {
  const copy = new Date(dt.getTime());
  copy.setDate(copy.getDate() + n);
  return copy;
}

/**
 * Filter a single day's activity entry when a topic tag is selected.
 * Recomputes level using grassConfig thresholds so tag-filtered grass stays accurate.
 */
export function getFilteredDayInfo(dayInfo, activeTag, grassConfig) {
  if (!dayInfo) return null;
  if (!activeTag) return dayInfo;

  const matched = (dayInfo.papers || []).filter(
    (p) => !p.isPrivate && (p.tags || []).includes(activeTag)
  );
  if (matched.length === 0) return null;

  const notes = matched.reduce((acc, p) => acc + (p.dayNotes || 0), 0);
  const highlights = matched.reduce((acc, p) => acc + (p.dayHighlights || 0), 0);
  const pages = matched.reduce((acc, p) => acc + (p.dayPages || 0), 0);
  const minNotes = grassConfig?.minNotesForActive ?? 1;
  const minHl = grassConfig?.minHighlightsFallback ?? 0;
  const noteWeight = grassConfig?.noteWeight ?? 1;
  const hlWeight = grassConfig?.highlightWeight ?? 0;
  const thresholds = grassConfig?.levelThresholds ?? [1, 2, 4, 7];

  const score = Math.round((notes * noteWeight + highlights * hlWeight) * 100) / 100;
  const isActive = notes >= minNotes || (minHl > 0 && highlights >= minHl);
  let level = 0;
  if (isActive) {
    if (score >= thresholds[3]) level = 4;
    else if (score >= thresholds[2]) level = 3;
    else if (score >= thresholds[1]) level = 2;
    else level = 1;
  }

  return {
    level,
    score,
    notes,
    highlights,
    pages,
    paperCount: matched.length,
    papers: matched,
  };
}

/**
 * Build the 53-week (Sunday-aligned) grid cells & month headers for either
 * 'rolling' (last 52 weeks ending on endDate) or a specific calendar year.
 */
export function buildHeatmapGrid(dailyActivity, yearMode, referenceDateIso, activeTag, grassConfig) {
  const refDate = parseIsoDate(referenceDateIso);
  let rangeStart;
  let rangeEnd;

  if (yearMode === 'rolling') {
    rangeEnd = refDate;
    const daysSinceSunday = rangeEnd.getDay(); // 0=Sun..6=Sat
    const currentWeekSunday = addDays(rangeEnd, -daysSinceSunday);
    rangeStart = addDays(currentWeekSunday, -52 * 7);
  } else {
    const y = Number(yearMode);
    rangeStart = new Date(y, 0, 1);
    rangeEnd = new Date(y, 11, 31);
  }

  const gridStart = addDays(rangeStart, -rangeStart.getDay());
  const gridEnd = addDays(rangeEnd, 6 - rangeEnd.getDay());

  const cells = [];
  const monthLabels = new Map(); // colIndex (0-based) -> monthIndex (0..11)
  let lastLabeledMonth = -1;
  let activeDaysInRange = 0;
  let notesInRange = 0;

  let cursor = gridStart;
  let colIndex = 0;

  while (cursor <= gridEnd) {
    // Track month label on week column start
    const weekCheckDate = cursor < rangeStart ? rangeStart : cursor;
    if (weekCheckDate <= rangeEnd) {
      const m = weekCheckDate.getMonth();
      if (m !== lastLabeledMonth && (colIndex === 0 || weekCheckDate.getDate() <= 7)) {
        monthLabels.set(colIndex, m);
        lastLabeledMonth = m;
      }
    }

    for (let row = 0; row < 7; row++) {
      const d = addDays(cursor, row);
      const inBounds = d >= rangeStart && d <= rangeEnd;
      if (!inBounds) {
        cells.push({ empty: true });
      } else {
        const iso = formatIsoDate(d);
        const info = getFilteredDayInfo(dailyActivity[iso], activeTag, grassConfig);
        const level = info ? info.level : 0;
        if (level >= 1) activeDaysInRange += 1;
        if (info) notesInRange += info.notes || 0;
        cells.push({
          empty: false,
          iso,
          level,
          notes: info ? info.notes : 0,
          highlights: info ? info.highlights : 0,
          paperCount: info ? info.paperCount : 0,
        });
      }
    }

    cursor = addDays(cursor, 7);
    colIndex += 1;
  }

  return {
    numWeeks: colIndex,
    cells,
    monthLabels,
    activeDaysInRange,
    notesInRange,
  };
}

export function renderHeatmapHtml(grid, state, t, data) {
  const { numWeeks, cells, monthLabels, activeDaysInRange } = grid;
  const years = getAvailableYears(data.dailyActivity, data.updatedAt);

  const heading =
    state.yearMode === 'rolling'
      ? t.heatmapHeadingRolling(activeDaysInRange)
      : t.heatmapHeadingYear(state.yearMode, activeDaysInRange);

  const monthSpans = [];
  // Column 1 is weekday gutter spacer
  monthSpans.push('<span></span>');
  for (let c = 0; c < numWeeks; c++) {
    const mIdx = monthLabels.get(c);
    if (mIdx !== undefined) {
      monthSpans.push(`<span class="month-label">${t.months[mIdx]}</span>`);
    } else {
      monthSpans.push('<span></span>');
    }
  }

  const cellButtons = cells
    .map((c) => {
      if (c.empty) {
        return '<span class="day-cell empty" aria-hidden="true"></span>';
      }
      const selectedCls = state.selectedDate === c.iso ? ' selected' : '';
      return `<button
        type="button"
        class="day-cell${selectedCls}"
        data-date="${c.iso}"
        data-level="${c.level}"
        data-notes="${c.notes}"
        data-highlights="${c.highlights}"
        data-papers="${c.paperCount}"
        aria-label="${c.iso}: ${c.notes} notes"
      ></button>`;
    })
    .join('');

  const yearButtons = [
    `<button type="button" class="year-btn${state.yearMode === 'rolling' ? ' active' : ''}" data-year="rolling">${t.rollingYear}</button>`,
    ...years.map(
      (y) =>
        `<button type="button" class="year-btn${state.yearMode === String(y) ? ' active' : ''}" data-year="${y}">${y}</button>`
    ),
  ].join('');

  const filterPill = state.activeTag
    ? `<span class="active-filter-pill">#${escapeHtml(state.activeTag)} <button type="button" data-clear-tag aria-label="Clear filter">&times;</button></span>`
    : '';

  const minNotes = data.grassConfig?.minNotesForActive ?? 1;

  return `
    <div class="heatmap-header">
      <div class="heatmap-title-group">
        <h2 class="section-title">${escapeHtml(heading)}</h2>
        ${filterPill}
      </div>
      <div class="year-tabs" role="tablist">${yearButtons}</div>
    </div>

    <div class="heatmap-scroll">
      <div class="heatmap-canvas">
        <div class="month-row" style="grid-template-columns: 30px repeat(${numWeeks}, 13px);">
          ${monthSpans.join('')}
        </div>
        <div class="grid-body">
          <div class="weekday-col" aria-hidden="true">
            <span></span>
            <span>${t.mon}</span>
            <span></span>
            <span>${t.wed}</span>
            <span></span>
            <span>${t.fri}</span>
            <span></span>
          </div>
          <div class="weeks-grid">${cellButtons}</div>
        </div>
      </div>
    </div>

    <div class="heatmap-footer">
      <span>${escapeHtml(t.ruleHint(minNotes))}</span>
      <div class="legend-wrap" aria-label="Activity level legend">
        <span>${t.less}</span>
        <span class="legend-box l0"></span>
        <span class="legend-box l1"></span>
        <span class="legend-box l2"></span>
        <span class="legend-box l3"></span>
        <span class="legend-box l4"></span>
        <span>${t.more}</span>
      </div>
    </div>
  `;
}

export function getAvailableYears(dailyActivity, updatedAtIso) {
  const yearSet = new Set();
  if (updatedAtIso && updatedAtIso.length >= 4) {
    yearSet.add(Number(updatedAtIso.slice(0, 4)));
  }
  for (const iso of Object.keys(dailyActivity || {})) {
    const y = Number(iso.slice(0, 4));
    if (y >= 2000) yearSet.add(y);
  }
  return Array.from(yearSet).sort((a, b) => b - a).slice(0, 5);
}
