import { escapeHtml, parseIsoDate, safeUrl } from './heatmap.js';
import { icons } from './icons.js';

export function renderHeader(data, state, t) {
  const profile = data.profile || {};
  const name = profile.name || 'Zotero Grass';
  const handle = profile.handle ? `@${profile.handle}` : '';
  const bio = state.lang === 'ko' ? profile.bioKo || profile.bio || '' : profile.bio || profile.bioKo || '';
  const initials = name
    .split(/\s+/)
    .map((s) => s[0])
    .join('')
    .slice(0, 2)
    .toUpperCase();

  const avatarSrc = safeUrl(profile.avatarUrl);
  const avatarInner = avatarSrc
    ? `<img src="${escapeHtml(avatarSrc)}" alt="${escapeHtml(name)}" onerror="this.style.display='none';this.nextElementSibling.style.display='flex'" /><span style="display:none">${escapeHtml(initials || 'ZG')}</span>`
    : `<span>${escapeHtml(initials || 'ZG')}</span>`;

  const links = [];
  const portfolio = safeUrl(profile.portfolioUrl);
  if (portfolio) {
    links.push(
      `<a class="link-pill" href="${escapeHtml(portfolio)}" target="_blank" rel="noopener noreferrer">${icons.globe(13)} ${t.portfolio}</a>`
    );
  }
  const github = safeUrl(profile.githubUrl);
  if (github) {
    links.push(
      `<a class="link-pill" href="${escapeHtml(github)}" target="_blank" rel="noopener noreferrer">${icons.github(13)} ${t.github}</a>`
    );
  }
  const scholar = safeUrl(profile.scholarUrl);
  if (scholar) {
    links.push(
      `<a class="link-pill" href="${escapeHtml(scholar)}" target="_blank" rel="noopener noreferrer">${icons.graduationCap(13)} ${t.scholar}</a>`
    );
  }

  const palettes = ['green', 'blue', 'purple', 'amber']
    .map(
      (p) =>
        `<button type="button" class="palette-dot${state.palette === p ? ' active' : ''}" data-set-palette="${p}" aria-label="${p} palette" title="${p}"></button>`
    )
    .join('');

  return `
    <header class="card profile-header">
      <div class="profile-identity">
        <div class="avatar-wrap">${avatarInner}</div>
        <div>
          <div class="profile-title-row">
            <h1 class="profile-name">${escapeHtml(name)}</h1>
            ${handle ? `<span class="profile-handle">${escapeHtml(handle)}</span>` : ''}
          </div>
          ${bio ? `<p class="profile-bio">${escapeHtml(bio)}</p>` : ''}
          ${links.length ? `<div class="profile-links">${links.join('')}</div>` : ''}
        </div>
      </div>

      <div class="header-controls">
        <div class="palette-dots" role="group" aria-label="Grass color palette">${palettes}</div>
        <button type="button" class="ctrl-btn" data-toggle-lang aria-label="Switch language">
          ${state.lang === 'ko' ? 'EN' : '한국어'}
        </button>
        <button type="button" class="ctrl-btn" data-toggle-theme aria-label="Toggle dark mode">
          ${state.theme === 'dark' ? icons.sun(14) : icons.moon(14)}
        </button>
      </div>
    </header>
  `;
}

export function renderKpiCards(data, t) {
  const s = data.summary || {};
  return `
    <section class="kpi-grid" aria-label="Reading summary">
      <div class="card kpi-card">
        <span class="kpi-label">${icons.calendar(14)} ${t.kpiActiveDays}</span>
        <span class="kpi-value">${(s.activeDaysThisYear ?? 0).toLocaleString()}</span>
        <span class="kpi-sub">${escapeHtml(t.kpiActiveDaysSub(s.activeDaysTotal ?? 0))}</span>
      </div>
      <div class="card kpi-card">
        <span class="kpi-label">${icons.flame(14)} ${t.kpiStreak}</span>
        <span class="kpi-value">${escapeHtml(t.kpiStreakUnit(s.currentStreak ?? 0))}</span>
        <span class="kpi-sub">${escapeHtml(t.kpiStreakSub(s.longestStreak ?? 0))}</span>
      </div>
      <div class="card kpi-card">
        <span class="kpi-label">${icons.book(14)} ${t.kpiPapers}</span>
        <span class="kpi-value">${escapeHtml(t.kpiPapersUnit(s.totalPapersTouched ?? 0))}</span>
        <span class="kpi-sub">${escapeHtml(t.kpiPapersSub(s.totalPapersFinished ?? 0, s.totalPapersReviewed ?? 0))}</span>
      </div>
      <div class="card kpi-card">
        <span class="kpi-label">${icons.comment(14)} ${t.kpiNotes}</span>
        <span class="kpi-value">${escapeHtml(t.kpiNotesUnit(s.totalNotes ?? 0))}</span>
        <span class="kpi-sub">${escapeHtml(t.kpiNotesSub(s.totalHighlights ?? 0))}</span>
      </div>
    </section>
  `;
}

/**
 * Render a single paper card used in both DayDetailPanel and PaperLibrary.
 * Cleanly differentiates papers WITH a linked blog review vs papers WITHOUT one.
 */
export function renderPaperCard(paper, state, t, mode = 'day') {
  const linkTarget = state.isEmbed ? '_top' : '_blank';

  if (paper.isPrivate) {
    return `
      <article class="paper-item is-private">
        <div class="paper-main">
          <h3 class="paper-title">${icons.lock(14)} ${escapeHtml(paper.title)}</h3>
          <div class="paper-meta">
            <span>${escapeHtml(t.privateSub)}</span>
          </div>
          <div class="paper-metrics">
            <span class="metric-chip">${icons.comment(12)} ${escapeHtml(t.noteCount(paper.dayNotes ?? 0))}</span>
            <span class="metric-chip">${icons.highlighter(12)} ${escapeHtml(t.highlightCount(paper.dayHighlights ?? 0))}</span>
            ${paper.dayPages ? `<span class="metric-chip">${escapeHtml(t.pageCount(paper.dayPages))}</span>` : ''}
          </div>
        </div>
      </article>
    `;
  }

  const reviewHref = safeUrl(paper.reviewUrl);
  const paperHref = safeUrl(paper.url);
  const primaryHref = reviewHref || paperHref;

  const topBadges = [];
  if (reviewHref) {
    topBadges.push(`<span class="badge badge-review">${icons.fileText(11)} ${t.reviewBadge}</span>`);
  }
  if (paper.isStarred) {
    topBadges.push(`<span class="badge badge-star">${icons.star(11)} ${t.starredBadge}</span>`);
  }
  if (paper.venue || paper.year) {
    const venueLabel = [paper.venue, paper.year].filter(Boolean).join(' ');
    topBadges.push(`<span class="badge badge-venue">${escapeHtml(venueLabel)}</span>`);
  }
  if (paper.status === 'finished') {
    topBadges.push(`<span class="badge badge-status">${t.statusFinished}</span>`);
  } else if (paper.status === 'reading') {
    topBadges.push(`<span class="badge badge-status">${t.statusReading}</span>`);
  }

  const titleHtml = primaryHref
    ? `<a href="${escapeHtml(primaryHref)}" target="${reviewHref ? linkTarget : '_blank'}" rel="noopener noreferrer">${escapeHtml(paper.title)}</a>`
    : escapeHtml(paper.title);

  const notesNum = mode === 'day' ? paper.dayNotes ?? 0 : paper.totalNotes ?? 0;
  const hlNum = mode === 'day' ? paper.dayHighlights ?? 0 : paper.totalHighlights ?? 0;
  const pagesNum = mode === 'day' ? paper.dayPages ?? 0 : paper.totalPages ?? 0;

  const tagsHtml = (paper.tags || [])
    .map((tag) => {
      const activeCls = state.activeTag === tag ? ' active' : '';
      return `<button type="button" class="tag-btn${activeCls}" data-tag="${escapeHtml(tag)}">#${escapeHtml(tag)}</button>`;
    })
    .join('');

  const actions = [];
  if (reviewHref) {
    actions.push(
      `<a class="btn btn-review" href="${escapeHtml(reviewHref)}" target="${linkTarget}" rel="noopener noreferrer" title="${escapeHtml(paper.reviewTitle || t.readReviewBtn)}">${icons.fileText(13)} ${t.readReviewBtn} ${icons.externalLink(12)}</a>`
    );
  }
  if (paperHref) {
    actions.push(
      `<a class="btn" href="${escapeHtml(paperHref)}" target="_blank" rel="noopener noreferrer">${t.openPaperBtn} ${icons.externalLink(12)}</a>`
    );
  }

  return `
    <article class="paper-item${reviewHref ? ' has-review' : ''}">
      <div class="paper-main">
        ${topBadges.length ? `<div class="paper-badges-top">${topBadges.join('')}</div>` : ''}
        <h3 class="paper-title">${titleHtml}</h3>
        <div class="paper-meta">
          ${paper.authors ? `<span>${escapeHtml(paper.authors)}</span>` : ''}
          ${mode === 'library' && paper.lastActiveDate ? `<span>${escapeHtml(t.lastActive(paper.lastActiveDate))}</span>` : ''}
        </div>
        <div class="paper-metrics">
          <span class="metric-chip">${icons.comment(12)} ${escapeHtml(t.noteCount(notesNum))}</span>
          <span class="metric-chip">${icons.highlighter(12)} ${escapeHtml(t.highlightCount(hlNum))}</span>
          ${pagesNum > 0 ? `<span class="metric-chip">${escapeHtml(t.pageCount(pagesNum))}</span>` : ''}
        </div>
        ${tagsHtml ? `<div class="paper-tags">${tagsHtml}</div>` : ''}
      </div>
      ${actions.length ? `<div class="paper-actions">${actions.join('')}</div>` : ''}
    </article>
  `;
}

export function renderDayDetail(selectedDate, dayInfo, state, t) {
  if (!selectedDate) {
    return `<div class="day-detail"><div class="empty-box">${escapeHtml(t.dayDetailEmpty)}</div></div>`;
  }

  const dt = parseIsoDate(selectedDate);
  const weekday = t.weekdays[dt.getDay()];
  const formattedDate = `${selectedDate} (${weekday})`;

  if (!dayInfo || !(dayInfo.papers || []).length) {
    return `
      <div class="day-detail">
        <div class="day-detail-header">
          <div class="day-detail-date">${icons.calendar(15)} ${escapeHtml(formattedDate)}</div>
        </div>
        <div class="empty-box">${escapeHtml(t.dayDetailEmpty)}</div>
      </div>
    `;
  }

  const cards = dayInfo.papers.map((p) => renderPaperCard(p, state, t, 'day')).join('');
  return `
    <div class="day-detail">
      <div class="day-detail-header">
        <div class="day-detail-date">${icons.calendar(15)} ${escapeHtml(formattedDate)}</div>
        <div class="day-detail-stats">
          <span>${escapeHtml(t.dayStatsSummary(dayInfo.paperCount, dayInfo.notes, dayInfo.highlights, dayInfo.pages))}</span>
        </div>
      </div>
      <div class="paper-list">${cards}</div>
    </div>
  `;
}

export function renderTopicChart(data, state, t) {
  const tags = (data.tagStats || []).slice(0, 12);
  if (!tags.length) {
    return `
      <aside class="card topics-card">
        <h2 class="section-title">${icons.tag(14)} ${t.topicsTitle}</h2>
        <div class="empty-box" style="margin-top: 12px;">${escapeHtml(t.topicsEmpty)}</div>
      </aside>
    `;
  }

  const maxCount = Math.max(...tags.map((x) => x.count), 1);
  const rows = tags
    .map((item) => {
      const pct = Math.max(8, Math.round((item.count / maxCount) * 100));
      const activeCls = state.activeTag === item.tag ? ' active' : '';
      return `
        <button type="button" class="topic-row${activeCls}" data-tag="${escapeHtml(item.tag)}">
          <div class="topic-row-top">
            <span class="topic-name">#${escapeHtml(item.tag)}</span>
            <span class="topic-count">${item.count}</span>
          </div>
          <div class="topic-bar-bg">
            <div class="topic-bar-fill" style="width: ${pct}%"></div>
          </div>
        </button>
      `;
    })
    .join('');

  return `
    <aside class="card topics-card">
      <h2 class="section-title">${icons.tag(14)} ${t.topicsTitle}</h2>
      <div class="topic-list">${rows}</div>
    </aside>
  `;
}

export function renderPaperLibrary(data, state, t) {
  const allPapers = data.papers || [];
  const counts = {
    all: allPapers.length,
    reviewed: allPapers.filter((p) => Boolean(p.reviewUrl)).length,
    picks: allPapers.filter((p) => p.isStarred).length,
    finished: allPapers.filter((p) => p.status === 'finished').length,
    reading: allPapers.filter((p) => p.status === 'reading').length,
  };

  let filtered = allPapers.filter((p) => {
    if (state.activeTag && !(p.tags || []).includes(state.activeTag)) return false;
    if (state.libraryTab === 'reviewed' && !p.reviewUrl) return false;
    if (state.libraryTab === 'picks' && !p.isStarred) return false;
    if (state.libraryTab === 'finished' && p.status !== 'finished') return false;
    if (state.libraryTab === 'reading' && p.status !== 'reading') return false;
    if (state.searchQuery) {
      const q = state.searchQuery.toLowerCase();
      const hay = [p.title, p.authors, p.venue, String(p.year || ''), ...(p.tags || [])]
        .join(' ')
        .toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });

  filtered = [...filtered].sort((a, b) => {
    if (state.sortBy === 'notes') {
      return (b.totalNotes || 0) - (a.totalNotes || 0) || (b.totalHighlights || 0) - (a.totalHighlights || 0);
    }
    if (state.sortBy === 'year') {
      return (b.year || 0) - (a.year || 0) || (b.lastActiveDate || '').localeCompare(a.lastActiveDate || '');
    }
    return (b.lastActiveDate || '').localeCompare(a.lastActiveDate || '') || (b.totalNotes || 0) - (a.totalNotes || 0);
  });

  const tabs = [
    ['all', t.tabAll, counts.all],
    ['reviewed', `📝 ${t.tabReviewed}`, counts.reviewed],
    ['picks', `⭐ ${t.tabPicks}`, counts.picks],
    ['finished', t.tabFinished, counts.finished],
    ['reading', t.tabReading, counts.reading],
  ]
    .map(
      ([id, label, count]) =>
        `<button type="button" class="tab-btn${state.libraryTab === id ? ' active' : ''}" data-tab="${id}">${label} <span class="tab-count">${count}</span></button>`
    )
    .join('');

  const listHtml = filtered.length
    ? `<div class="paper-list">${filtered.map((p) => renderPaperCard(p, state, t, 'library')).join('')}</div>`
    : `<div class="empty-box">${escapeHtml(t.libraryEmpty)}</div>`;

  return `
    <section class="card library-card" aria-label="Paper library">
      <div style="display:flex; justify-content:space-between; align-items:center; gap:8px; flex-wrap:wrap;">
        <h2 class="section-title">${icons.book(14)} ${t.libraryTitle}</h2>
      </div>
      <div class="library-toolbar">
        <div class="filter-tabs" role="tablist">${tabs}</div>
        <div class="search-controls">
          <input
            type="search"
            class="search-input"
            id="paper-search"
            value="${escapeHtml(state.searchQuery)}"
            placeholder="${escapeHtml(t.searchPlaceholder)}"
            aria-label="${escapeHtml(t.searchPlaceholder)}"
          />
          <select class="sort-select" id="paper-sort" aria-label="Sort papers">
            <option value="recent"${state.sortBy === 'recent' ? ' selected' : ''}>${t.sortRecent}</option>
            <option value="notes"${state.sortBy === 'notes' ? ' selected' : ''}>${t.sortNotes}</option>
            <option value="year"${state.sortBy === 'year' ? ' selected' : ''}>${t.sortYear}</option>
          </select>
        </div>
      </div>
      ${listHtml}
    </section>
  `;
}

export function renderFooter(data, t) {
  const updated = (data.updatedAt || '').replace('T', ' ').slice(0, 16);
  return `
    <footer class="site-footer">
      <span>${escapeHtml(t.updatedAt(updated || '-'))}</span>
      <span>
        ${escapeHtml(t.poweredBy)}
        <a href="https://github.com/Geonpyo-Kim/zotero-grass" target="_blank" rel="noopener noreferrer">${escapeHtml(t.openSourceText)}</a>
      </span>
    </footer>
  `;
}
