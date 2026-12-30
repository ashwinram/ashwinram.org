(() => {
  'use strict';

  const PAGE_SIZE = 15;
  let DATA = null;
  let state = {
    query: '',
    category: null,
    tag: null,
    decade: 'all',
    page: 1,
    paperQuery: '',
  };

  const mainEl = document.getElementById('main-content');
  const searchModal = document.getElementById('search-modal');
  const modalInput = document.getElementById('modal-search-input');
  const modalResults = document.getElementById('modal-search-results');
  const mobileDrawer = document.getElementById('mobile-nav-drawer');
  const mobileToggle = document.getElementById('mobile-menu-toggle');

  function esc(str) {
    return String(str || '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function formatDate(iso) {
    if (!iso) return '';
    const [y, m, d] = iso.split('-').map(Number);
    const dt = new Date(Date.UTC(y, (m || 1) - 1, d || 1));
    return dt.toLocaleDateString('en-US', {
      year: 'numeric',
      month: 'short',
      day: 'numeric',
      timeZone: 'UTC',
    });
  }

  function slugify(s) {
    return String(s || '')
      .toLowerCase()
      .trim()
      .replace(/[^a-z0-9]+/g, '-')
      .replace(/^-|-$/g, '');
  }

  function kindBadge(post) {
    if (post.kind === 'patent') return '<span class="kind-label kind-patent">Patent</span>';
    if (post.kind === 'talk') return '<span class="kind-label">Talk / Media</span>';
    if (post.kind === 'book') return '<span class="kind-label">Book</span>';
    if (post.papers && post.papers.length > 0) return '<span class="kind-label">Paper</span>';
    return '<span class="kind-label">Article</span>';
  }

  function updateActiveNav(pathname) {
    const clean = pathname.replace(/\/+$/, '') || '/';
    document.querySelectorAll('[data-nav]').forEach((a) => {
      const target = a.getAttribute('data-nav').replace(/\/+$/, '') || '/';
      a.classList.toggle('is-active', clean === target);
    });
  }

  function navigate(path, { replace = false } = {}) {
    if (mobileDrawer && !mobileDrawer.hidden) {
      mobileDrawer.hidden = true;
      mobileToggle.setAttribute('aria-expanded', 'false');
    }
    if (replace) {
      window.history.replaceState({}, '', path);
    } else if (window.location.pathname + window.location.search !== path) {
      window.history.pushState({}, '', path);
    }
    renderRoute();
    window.scrollTo({ top: 0, behavior: 'instant' });
  }

  function filterPosts() {
    const q = state.query.trim().toLowerCase();
    return DATA.posts.filter((p) => {
      if (state.category && !p.categories.some((c) => slugify(c) === state.category)) {
        return false;
      }
      if (state.tag && !p.tags.some((t) => slugify(t) === state.tag)) {
        return false;
      }
      if (state.decade !== 'all') {
        const y = p.year;
        if (state.decade === '2020s' && y < 2020) return false;
        if (state.decade === '2010s' && (y < 2010 || y > 2019)) return false;
        if (state.decade === '2000s' && (y < 2000 || y > 2009)) return false;
        if (state.decade === '1990s' && y >= 2000) return false;
      }
      if (q) {
        const hay = [
          p.title,
          p.excerpt,
          p.date,
          ...(p.categories || []),
          ...(p.tags || []),
          ...(p.papers || []),
          p.meta && p.meta.patentNumber,
          p.meta && p.meta.venue,
          p.meta && p.meta.assignee,
        ]
          .filter(Boolean)
          .join(' ')
          .toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }

  function renderEntryCard(post, isFeatured = false) {
    const paperLink =
      post.papers && post.papers.length > 0
        ? `<a class="pdf-quick-link" href="/papers/${encodeURIComponent(post.papers[0])}" target="_blank" rel="noopener">PDF ↗</a>`
        : post.meta && post.meta.patentNumber
          ? `<span class="pdf-quick-link" style="color:var(--brass)">${esc(post.meta.patentNumber)}</span>`
          : '';

    const tagsHtml = (post.categories || [])
      .slice(0, 3)
      .map(
        (c) =>
          `<a class="tag-pill" href="/category/${slugify(c)}/" data-internal="1">${esc(c)}</a>`
      )
      .join('');

    return `
      <article class="${isFeatured ? 'featured-card' : 'entry-row'}">
        <div>
          <div class="entry-meta-line">
            ${kindBadge(post)}
            <span>·</span>
            <time datetime="${esc(post.date)}">${formatDate(post.date)}</time>
            ${post.meta && post.meta.venue ? `<span>· ${esc(post.meta.venue)}</span>` : ''}
          </div>
          <h2 class="entry-title">
            <a href="${esc(post.path)}" data-internal="1">${esc(post.title)}</a>
          </h2>
          <p class="entry-excerpt">${esc(post.excerpt)}</p>
        </div>
        <div class="entry-footer-line">
          <div class="tag-row">${tagsHtml}</div>
          ${paperLink}
        </div>
      </article>
    `;
  }

  function renderHomeView() {
    const isFiltered = Boolean(state.category || state.tag || state.query.trim() || state.decade !== 'all');
    const filtered = filterPosts();
    const totalPages = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE));
    if (state.page > totalPages) state.page = 1;
    const startIdx = (state.page - 1) * PAGE_SIZE;
    const pagePosts = filtered.slice(startIdx, startIdx + PAGE_SIZE);

    const activeCatObj = state.category ? DATA.categories.find((c) => c.slug === state.category) : null;
    const activeTagObj = state.tag ? DATA.tags.find((t) => t.slug === state.tag) : null;

    document.title = activeCatObj
      ? `${activeCatObj.name} — ${DATA.site.title}`
      : activeTagObj
        ? `Tag: ${activeTagObj.name} — ${DATA.site.title}`
        : `${DATA.site.title} — ${DATA.site.subtitle}`;

    const heroHtml = !isFiltered && state.page === 1
      ? `
      <section class="editorial-hero" aria-label="Introduction">
        <div>
          <div class="hero-kicker">Research Journal &amp; Archive · Est. 1990</div>
          <h1 class="hero-headline">Cognitive Computing</h1>
          <p class="hero-summary">
            Writings, research papers, patents, and talks by <strong>Ashwin Ram, PhD</strong> — Distinguished Engineer &amp; Senior Director of AI in the Office of the CTO at Google Cloud, Adjunct Associate Professor at Georgia Tech, and former head of Alexa AI Science &amp; the Alexa Prize.
          </p>
          <div class="hero-affiliations">
            <span>Google Cloud</span>
            <span>· Amazon Alexa</span>
            <span>· Xerox PARC</span>
            <span>· Georgia Tech</span>
            <span>· Yale PhD</span>
          </div>
          <div class="hero-links">
            <a class="btn-inline btn-primary" href="/papers" data-internal="1">Browse ${DATA.site.stats.totalPapers} Archived Papers</a>
            <a class="btn-inline" href="/category/patents/" data-internal="1">Patents (${DATA.site.stats.totalPatents})</a>
            <a class="btn-inline" href="/category/talks/" data-internal="1">Keynotes &amp; Talks</a>
            <a class="btn-inline" href="/bio/" data-internal="1">Formal Bio</a>
          </div>
        </div>
        <div class="hero-portrait-wrap">
          <img src="/images/ashwin.jpg" alt="Dr. Ashwin Ram" class="hero-portrait" />
        </div>
      </section>

      <section class="hero-stats-strip" aria-label="Archive summary">
        <button type="button" class="stat-item" data-jump="/">
          <span class="stat-num">${DATA.site.stats.totalPosts}</span>
          <span class="stat-label">Entries</span>
        </button>
        <button type="button" class="stat-item" data-jump="/papers">
          <span class="stat-num">${DATA.site.stats.totalPapers}</span>
          <span class="stat-label">Archived Papers</span>
        </button>
        <button type="button" class="stat-item" data-jump="/category/patents/">
          <span class="stat-num">${DATA.site.stats.totalPatents}</span>
          <span class="stat-label">Patents</span>
        </button>
        <button type="button" class="stat-item" data-jump="/category/talks/">
          <span class="stat-num">${DATA.site.stats.totalTalks}</span>
          <span class="stat-label">Talks &amp; Media</span>
        </button>
      </section>

      <section aria-label="Latest highlights">
        <div class="section-header">
          <h2 class="section-title">Recent Highlights (2025–2026)</h2>
          <a href="/category/patents/" data-internal="1" style="font-size:0.82rem;font-family:var(--font-mono)">View all recent →</a>
        </div>
        <div class="featured-grid">
          ${DATA.posts.slice(0, 2).map((p) => renderEntryCard(p, true)).join('')}
        </div>
      </section>
      `
      : '';

    const activeFilterLabel = [
      activeCatObj ? `Category: <strong>${esc(activeCatObj.name)}</strong>` : '',
      activeTagObj ? `Tag: <strong>#${esc(activeTagObj.name)}</strong>` : '',
      state.decade !== 'all' ? `Era: <strong>${esc(state.decade)}</strong>` : '',
      state.query.trim() ? `Query: <strong>“${esc(state.query.trim())}”</strong>` : '',
    ]
      .filter(Boolean)
      .join(' · ');

    const filterBanner = isFiltered
      ? `
      <div class="active-filter-banner">
        <span>Showing <strong>${filtered.length}</strong> ${filtered.length === 1 ? 'entry' : 'entries'} — ${activeFilterLabel}</span>
        <button type="button" class="clear-filter-btn" id="clear-all-filters">Clear filters ×</button>
      </div>
      `
      : '';

    const decades = ['all', '2020s', '2010s', '2000s', '1990s'];
    const decadeBtns = decades
      .map(
        (d) =>
          `<button type="button" class="filter-chip ${state.decade === d ? 'is-active' : ''}" data-decade="${d}">${d === 'all' ? 'All Years' : d}</button>`
      )
      .join('');

    const catChips = [
      `<button type="button" class="filter-chip ${!state.category ? 'is-active' : ''}" data-cat="">All<span class="chip-count">${DATA.posts.length}</span></button>`,
      ...DATA.categories.map(
        (c) =>
          `<button type="button" class="filter-chip ${state.category === c.slug ? 'is-active' : ''}" data-cat="${c.slug}">${esc(c.name)}<span class="chip-count">${c.count}</span></button>`
      ),
    ].join('');

    const postsMarkup =
      pagePosts.length > 0
        ? pagePosts.map((p) => renderEntryCard(p, false)).join('')
        : `<div class="citation-card"><p>No matching entries found. Try clearing filters or searching another keyword.</p></div>`;

    const paginationHtml =
      filtered.length > PAGE_SIZE
        ? `
      <div class="pagination-bar">
        <button type="button" class="btn-inline" id="prev-page" ${state.page <= 1 ? 'disabled style="opacity:0.45;pointer-events:none"' : ''}>← Newer</button>
        <span class="pagination-info">Page ${state.page} of ${totalPages} (${filtered.length} entries)</span>
        <button type="button" class="btn-inline" id="next-page" ${state.page >= totalPages ? 'disabled style="opacity:0.45;pointer-events:none"' : ''}>Older →</button>
      </div>
      `
        : '';

    const sidebarCategories = DATA.categories
      .map(
        (c) =>
          `<li><a href="/category/${c.slug}/" data-internal="1"><span>${esc(c.name)}</span><span class="count">${c.count}</span></a></li>`
      )
      .join('');

    const sidebarTags = DATA.tags
      .slice(0, 28)
      .map(
        (t) =>
          `<a class="tag-pill" href="/tag/${t.slug}/" data-internal="1">#${esc(t.name)}</a>`
      )
      .join('');

    mainEl.innerHTML = `
      ${heroHtml}

      <section aria-label="Archive stream">
        <div class="section-header">
          <h2 class="section-title">${activeCatObj ? esc(activeCatObj.name) : activeTagObj ? 'Tag · ' + esc(activeTagObj.name) : 'Complete Research &amp; Writing Archive'}</h2>
          <span class="pagination-info">${filtered.length} entries</span>
        </div>

        <div class="archive-controls">
          <div class="controls-top-row">
            <div class="inline-search-box">
              <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>
              <input type="search" id="archive-search-input" value="${esc(state.query)}" placeholder="Filter archive by title, topic, patent #, or venue…" />
            </div>
            <div class="decade-tabs" role="group" aria-label="Filter by decade">
              ${decadeBtns}
            </div>
          </div>
          <div class="chip-strip" role="group" aria-label="Filter by category">
            ${catChips}
          </div>
        </div>

        ${filterBanner}

        <div class="journal-layout">
          <div>
            <div class="post-list">${postsMarkup}</div>
            ${paginationHtml}
          </div>

          <aside class="journal-sidebar" aria-label="Archive navigation">
            <div class="sidebar-block">
              <h3 class="sidebar-heading">Categories</h3>
              <ul class="sidebar-list">${sidebarCategories}</ul>
            </div>
            <div class="sidebar-block">
              <h3 class="sidebar-heading">Popular Topics</h3>
              <div class="sidebar-tag-cloud">${sidebarTags}</div>
            </div>
            <div class="sidebar-block">
              <h3 class="sidebar-heading">Profiles</h3>
              <ul class="sidebar-list">
                <li><a href="https://www.linkedin.com/in/ashwinram/" target="_blank" rel="noopener">LinkedIn <span>↗</span></a></li>
                <li><a href="https://scholar.google.com/citations?user=CvC5sDIAAAAJ&amp;hl=en" target="_blank" rel="noopener">Google Scholar <span>↗</span></a></li>
                <li><a href="https://patents.google.com/?inventor=Ashwin+Ram" target="_blank" rel="noopener">Google Patents <span>↗</span></a></li>
                <li><a href="https://en.wikipedia.org/wiki/Ashwin_Ram" target="_blank" rel="noopener">Wikipedia <span>↗</span></a></li>
              </ul>
            </div>
          </aside>
        </div>
      </section>
    `;

    // Wire interactive controls
    const inlineInput = document.getElementById('archive-search-input');
    if (inlineInput) {
      inlineInput.addEventListener('input', (e) => {
        state.query = e.target.value;
        state.page = 1;
        renderHomeView();
        const fresh = document.getElementById('archive-search-input');
        if (fresh) {
          fresh.focus();
          fresh.setSelectionRange(fresh.value.length, fresh.value.length);
        }
      });
    }

    document.querySelectorAll('[data-decade]').forEach((btn) => {
      btn.addEventListener('click', () => {
        state.decade = btn.getAttribute('data-decade');
        state.page = 1;
        renderHomeView();
      });
    });

    document.querySelectorAll('[data-cat]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const c = btn.getAttribute('data-cat');
        state.category = c || null;
        state.tag = null;
        state.page = 1;
        navigate(c ? `/category/${c}/` : '/', { replace: false });
      });
    });

    document.querySelectorAll('[data-jump]').forEach((btn) => {
      btn.addEventListener('click', () => {
        navigate(btn.getAttribute('data-jump'));
      });
    });

    const clearBtn = document.getElementById('clear-all-filters');
    if (clearBtn) {
      clearBtn.addEventListener('click', () => {
        state = { query: '', category: null, tag: null, decade: 'all', page: 1, paperQuery: '' };
        navigate('/');
      });
    }

    const prevBtn = document.getElementById('prev-page');
    if (prevBtn) {
      prevBtn.addEventListener('click', () => {
        state.page = Math.max(1, state.page - 1);
        renderHomeView();
        window.scrollTo({ top: 0, behavior: 'smooth' });
      });
    }
    const nextBtn = document.getElementById('next-page');
    if (nextBtn) {
      nextBtn.addEventListener('click', () => {
        state.page = Math.min(totalPages, state.page + 1);
        renderHomeView();
        window.scrollTo({ top: 0, behavior: 'smooth' });
      });
    }
  }

  function renderPostView(post) {
    document.title = `${post.title} — ${DATA.site.title}`;
    const idx = DATA.posts.findIndex((p) => p.id === post.id);
    const newerPost = idx > 0 ? DATA.posts[idx - 1] : null;
    const olderPost = idx >= 0 && idx < DATA.posts.length - 1 ? DATA.posts[idx + 1] : null;

    const paperBanner =
      post.papers && post.papers.length > 0
        ? `
      <div class="paper-action-banner">
        <div class="paper-action-label">
          <strong>Archived Paper Available</strong>
          Hosted directly in the ashwinram.org publications library (${post.papers.length} ${post.papers.length === 1 ? 'file' : 'files'})
        </div>
        <div style="display:flex;gap:0.5rem;flex-wrap:wrap">
          ${post.papers
            .map(
              (pf) =>
                `<a class="btn-inline btn-primary" href="/papers/${encodeURIComponent(pf)}" target="_blank" rel="noopener">Open ${esc(pf)} ↗</a>`
            )
            .join('')}
        </div>
      </div>
      `
        : '';

    const catsHtml = (post.categories || [])
      .map((c) => `<a class="tag-pill" href="/category/${slugify(c)}/" data-internal="1">${esc(c)}</a>`)
      .join('');
    const tagsHtml = (post.tags || [])
      .map((t) => `<a class="tag-pill" href="/tag/${slugify(t)}/" data-internal="1">#${esc(t)}</a>`)
      .join('');

    mainEl.innerHTML = `
      <article class="reading-container">
        <a class="back-crumb" href="/" data-internal="1">← Back to Journal</a>

        <header class="article-header">
          <div class="entry-meta-line">
            ${kindBadge(post)}
            <span>·</span>
            <time datetime="${esc(post.date)}">${formatDate(post.date)}</time>
            ${post.meta && post.meta.patentNumber ? `<span>· ${esc(post.meta.patentNumber)}</span>` : ''}
          </div>
          <h1 class="article-title">${esc(post.title)}</h1>
        </header>

        ${paperBanner}

        <div class="prose">${post.content}</div>

        <footer class="article-taxonomy-footer">
          ${catsHtml ? `<div class="tag-row"><span class="entry-meta-line" style="margin-right:0.35rem">Categories:</span>${catsHtml}</div>` : ''}
          ${tagsHtml ? `<div class="tag-row"><span class="entry-meta-line" style="margin-right:0.35rem">Tags:</span>${tagsHtml}</div>` : ''}
        </footer>

        <nav class="post-nav-grid" aria-label="Adjacent entries">
          ${
            newerPost
              ? `<a class="post-nav-card" href="${esc(newerPost.path)}" data-internal="1">
                   <span class="post-nav-dir">← Newer Entry</span>
                   <span class="post-nav-title">${esc(newerPost.title)}</span>
                 </a>`
              : '<div></div>'
          }
          ${
            olderPost
              ? `<a class="post-nav-card" href="${esc(olderPost.path)}" data-internal="1" style="text-align:right">
                   <span class="post-nav-dir">Older Entry →</span>
                   <span class="post-nav-title">${esc(olderPost.title)}</span>
                 </a>`
              : '<div></div>'
          }
        </nav>
      </article>
    `;
  }

  function renderPageView(pageObj) {
    document.title = `${pageObj.title} — ${DATA.site.title}`;
    mainEl.innerHTML = `
      <article class="reading-container" style="${pageObj.slug === 'ccl-team' ? 'max-width:960px' : ''}">
        <a class="back-crumb" href="/" data-internal="1">← Back to Journal</a>
        <header class="article-header">
          <div class="entry-meta-line"><span class="kind-label">Profile &amp; Archive</span></div>
          <h1 class="article-title">${esc(pageObj.title)}</h1>
          ${pageObj.subtitle ? `<p class="article-subtitle">${esc(pageObj.subtitle)}</p>` : ''}
        </header>
        <div class="prose">${pageObj.content}</div>
      </article>
    `;
  }

  function renderPapersView() {
    document.title = `Publications & Papers Archive (${DATA.papers.length}) — ${DATA.site.title}`;
    const q = state.paperQuery.trim().toLowerCase();
    const filtered = DATA.papers.filter((p) => {
      if (!q) return true;
      return (
        p.title.toLowerCase().includes(q) ||
        p.filename.toLowerCase().includes(q) ||
        String(p.year).includes(q) ||
        (p.categories || []).join(' ').toLowerCase().includes(q)
      );
    });

    const rowsHtml = filtered
      .map(
        (p) => `
      <div class="paper-row">
        <div class="paper-year">${p.year || '—'}</div>
        <div>
          <div class="paper-main-title">
            ${p.postPath ? `<a href="${esc(p.postPath)}" data-internal="1" style="color:inherit">${esc(p.title)}</a>` : esc(p.title)}
          </div>
          <div class="paper-submeta">
            <span>${esc(p.filename)}</span>
            <span>· ${p.sizeKb >= 1024 ? (p.sizeKb / 1024).toFixed(1) + ' MB' : p.sizeKb + ' KB'}</span>
            ${p.converted ? '<span style="color:var(--brass)">· Modernized PDF</span>' : ''}
            ${p.categories && p.categories.length ? `<span>· ${esc(p.categories.slice(0, 3).join(', '))}</span>` : ''}
          </div>
        </div>
        <div class="paper-actions">
          ${p.postPath ? `<a class="btn-inline" href="${esc(p.postPath)}" data-internal="1">Summary</a>` : ''}
          <a class="btn-inline btn-primary" href="${esc(p.url)}" target="_blank" rel="noopener">PDF ↗</a>
        </div>
      </div>
    `
      )
      .join('');

    mainEl.innerHTML = `
      <section>
        <a class="back-crumb" href="/" data-internal="1">← Back to Journal</a>
        <header class="article-header">
          <div class="entry-meta-line"><span class="kind-label">Complete Publications Archive</span></div>
          <h1 class="article-title">Archived Research Papers (${DATA.papers.length})</h1>
          <p class="article-subtitle">All research papers, technical reports, and dissertations preserved locally as modern browser-ready PDFs.</p>
        </header>

        <div class="controls-top-row" style="margin-bottom:1.5rem">
          <div class="inline-search-box">
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>
            <input type="search" id="papers-search-input" value="${esc(state.paperQuery)}" placeholder="Search papers by title, year, topic, or filename…" />
          </div>
          <span class="pagination-info">Showing ${filtered.length} of ${DATA.papers.length} papers</span>
        </div>

        <div class="papers-table-wrap">
          ${rowsHtml || '<p style="color:var(--ink-muted)">No papers match that query.</p>'}
        </div>
      </section>
    `;

    const pInput = document.getElementById('papers-search-input');
    if (pInput) {
      pInput.addEventListener('input', (e) => {
        state.paperQuery = e.target.value;
        renderPapersView();
        const fresh = document.getElementById('papers-search-input');
        if (fresh) {
          fresh.focus();
          fresh.setSelectionRange(fresh.value.length, fresh.value.length);
        }
      });
    }
  }

  function renderRoute() {
    if (!DATA) return;
    const rawPath = window.location.pathname;
    const clean = rawPath.replace(/\/+$/, '') || '/';
    updateActiveNav(rawPath);

    // 1. Papers archive
    if (clean === '/papers') {
      renderPapersView();
      return;
    }

    // 2. Static pages (with friendly aliases)
    const pageAliases = {
      '/about': 'ashwinram',
      '/ashwinram': 'ashwinram',
      '/bio': 'bio',
      '/products': 'products',
      '/startups': 'startups',
      '/students': 'ccl-team',
      '/ccl-team': 'ccl-team',
    };
    if (pageAliases[clean] && DATA.pages[pageAliases[clean]]) {
      renderPageView(DATA.pages[pageAliases[clean]]);
      return;
    }

    // 3. Category or Tag archives
    if (clean.startsWith('/category/')) {
      state.category = clean.replace('/category/', '');
      state.tag = null;
      state.page = 1;
      renderHomeView();
      return;
    }
    if (clean.startsWith('/tag/')) {
      state.tag = clean.replace('/tag/', '');
      state.category = null;
      state.page = 1;
      renderHomeView();
      return;
    }

    // 4. Individual post by WordPress path or slug
    const byPath = DATA.posts.find((p) => p.path.replace(/\/+$/, '') === clean);
    if (byPath) {
      renderPostView(byPath);
      return;
    }
    if (clean.startsWith('/post/')) {
      const slug = clean.replace('/post/', '');
      const bySlug = DATA.posts.find((p) => p.slug === slug);
      if (bySlug) {
        renderPostView(bySlug);
        return;
      }
    }

    // 5. Fallback / Home
    if (clean === '/') {
      state.category = null;
      state.tag = null;
      renderHomeView();
      return;
    }

    // Try matching by last segment slug for any legacy deep link
    const lastSeg = clean.split('/').pop();
    const fuzzy = DATA.posts.find((p) => p.slug === lastSeg);
    if (fuzzy) {
      renderPostView(fuzzy);
      return;
    }

    renderHomeView();
  }

  // Modal search
  function openSearch() {
    searchModal.hidden = false;
    modalInput.value = '';
    renderModalResults('');
    setTimeout(() => modalInput.focus(), 10);
  }

  function closeSearch() {
    searchModal.hidden = true;
  }

  function renderModalResults(qRaw) {
    const q = qRaw.trim().toLowerCase();
    if (!q) {
      modalResults.innerHTML =
        '<div class="search-empty-hint">Type keywords like <em>transactional agents</em>, <em>Alexa Prize</em>, <em>case-based reasoning</em>, or a patent number like <em>US12700400B2</em>.</div>';
      return;
    }
    const matches = DATA.posts
      .filter((p) => {
        const hay = [
          p.title,
          p.excerpt,
          p.date,
          ...(p.categories || []),
          ...(p.tags || []),
          ...(p.papers || []),
          p.meta && p.meta.patentNumber,
        ]
          .filter(Boolean)
          .join(' ')
          .toLowerCase();
        return hay.includes(q);
      })
      .slice(0, 14);

    if (!matches.length) {
      modalResults.innerHTML = `<div class="search-empty-hint">No results for “${esc(qRaw)}”.</div>`;
      return;
    }

    modalResults.innerHTML = matches
      .map(
        (p) => `
      <a class="search-result-item" href="${esc(p.path)}" data-modal-nav="1">
        <div class="search-result-title">${esc(p.title)}</div>
        <div class="search-result-meta">${formatDate(p.date)} · ${esc((p.categories || []).slice(0, 3).join(', '))}</div>
      </a>
    `
      )
      .join('');
  }

  // Global event delegation for SPA navigation
  document.addEventListener('click', (e) => {
    const a = e.target.closest('a');
    if (!a) return;
    if (a.target === '_blank' || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    const href = a.getAttribute('href');
    if (!href || href.startsWith('http') || href.startsWith('mailto:') || href.startsWith('#') || href.startsWith('/papers/')) {
      return;
    }
    if (a.hasAttribute('data-nav') || a.hasAttribute('data-internal') || a.hasAttribute('data-modal-nav')) {
      e.preventDefault();
      if (a.hasAttribute('data-modal-nav')) closeSearch();
      if (href === '/') {
        state.category = null;
        state.tag = null;
        state.query = '';
        state.decade = 'all';
        state.page = 1;
      }
      navigate(href);
    }
  });

  window.addEventListener('popstate', renderRoute);

  document.getElementById('search-trigger').addEventListener('click', openSearch);
  document.getElementById('search-close-btn').addEventListener('click', closeSearch);
  document.getElementById('search-backdrop').addEventListener('click', closeSearch);
  modalInput.addEventListener('input', (e) => renderModalResults(e.target.value));

  document.addEventListener('keydown', (e) => {
    if (e.key === '/' && !['INPUT', 'TEXTAREA'].includes(document.activeElement.tagName) && searchModal.hidden) {
      e.preventDefault();
      openSearch();
    } else if (e.key === 'Escape' && !searchModal.hidden) {
      closeSearch();
    }
  });

  document.getElementById('theme-toggle').addEventListener('click', () => {
    const isDark = document.documentElement.getAttribute('data-theme') === 'dark';
    const next = isDark ? 'light' : 'dark';
    document.documentElement.setAttribute('data-theme', next);
    localStorage.setItem('cc-theme', next);
  });

  mobileToggle.addEventListener('click', () => {
    const nextOpen = mobileDrawer.hidden;
    mobileDrawer.hidden = !nextOpen;
    mobileToggle.setAttribute('aria-expanded', String(nextOpen));
  });

  // Boot
  fetch('/api/site-data.json')
    .then((r) => r.json())
    .then((json) => {
      DATA = json;
      renderRoute();
    })
    .catch((err) => {
      mainEl.innerHTML = `<div class="loading-shell"><p>Unable to load archive (${esc(err.message)}).</p></div>`;
    });
})();
