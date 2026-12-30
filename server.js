'use strict';

const express = require('express');
const compression = require('compression');
const path = require('path');
const fs = require('fs');

const app = express();
const PORT = parseInt(process.env.PORT || '8080', 10);
const HOST = process.env.K_SERVICE ? '0.0.0.0' : '127.0.0.1';

const DATA_PATH = path.join(__dirname, 'data', 'site-data.json');
const INDEX_PATH = path.join(__dirname, 'public', 'index.html');

const siteData = JSON.parse(fs.readFileSync(DATA_PATH, 'utf8'));
const indexTemplate = fs.readFileSync(INDEX_PATH, 'utf8');

const postsByPath = new Map();
const postsBySlug = new Map();
for (const post of siteData.posts) {
  postsByPath.set(post.path.replace(/\/+$/, ''), post);
  postsBySlug.set(post.slug, post);
}

app.use(compression());

// Security and caching headers
app.use((req, res, next) => {
  res.setHeader('X-Content-Type-Options', 'nosniff');
  res.setHeader('Referrer-Policy', 'strict-origin-when-cross-origin');
  next();
});

// Redirect legacy non-PDF paper extensions to their converted modern PDFs
const LEGACY_PAPER_REDIRECTS = {
  '/papers/er-95-09.ps': '/papers/er-95-09.pdf',
  '/papers/er-96-04.rtf': '/papers/er-96-04.pdf',
  '/papers/er-98-04.doc': '/papers/er-98-04.pdf',
  '/papers/git-cc-03-01.ps.zip': '/papers/git-cc-03-01.pdf',
  '/papers/git-cc-97-08.ps.Z': '/papers/git-cc-97-08.pdf',
};

app.get(Object.keys(LEGACY_PAPER_REDIRECTS), (req, res) => {
  res.redirect(301, LEGACY_PAPER_REDIRECTS[req.path]);
});

// Serve archived papers with long cache headers
app.use(
  '/papers',
  express.static(path.join(__dirname, 'public', 'papers'), {
    maxAge: '30d',
    etag: true,
  })
);

// Serve static site assets (CSS, JS, images)
app.use(
  express.static(path.join(__dirname, 'public'), {
    index: false,
    maxAge: '1d',
    etag: true,
  })
);

// Serve JSON data API for instant SPA hydration & search
app.get('/api/site-data.json', (req, res) => {
  res.setHeader('Cache-Control', 'public, max-age=300');
  res.json(siteData);
});

// Health endpoint
app.get('/healthz', (req, res) => {
  res.status(200).json({ status: 'ok', posts: siteData.posts.length, papers: siteData.papers.length });
});

function escapeAttr(str) {
  return String(str || '')
    .replace(/&/g, '&amp;')
    .replace(/"/g, '&quot;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;');
}

function renderIndexWithMeta(reqPath) {
  const cleanPath = reqPath.replace(/\/+$/, '') || '/';
  let title = `${siteData.site.title} — ${siteData.site.subtitle}`;
  let description =
    'Research blog, publications archive, patents, and talks by Dr. Ashwin Ram — Distinguished Engineer & Senior Director of AI, Office of the CTO, Google Cloud.';

  if (postsByPath.has(cleanPath)) {
    const p = postsByPath.get(cleanPath);
    title = `${p.title} — ${siteData.site.title}`;
    description = p.excerpt;
  } else if (cleanPath.startsWith('/post/')) {
    const slug = cleanPath.replace('/post/', '');
    if (postsBySlug.has(slug)) {
      const p = postsBySlug.get(slug);
      title = `${p.title} — ${siteData.site.title}`;
      description = p.excerpt;
    }
  } else {
    const pageKey = cleanPath.replace(/^\//, '');
    if (siteData.pages[pageKey]) {
      const pg = siteData.pages[pageKey];
      title = `${pg.title} — ${siteData.site.title}`;
      description = pg.subtitle;
    } else if (cleanPath === '/papers') {
      title = `Publications & Papers Archive (${siteData.papers.length}) — ${siteData.site.title}`;
      description = `Complete locally archived library of ${siteData.papers.length} research papers, dissertations, and technical reports by Ashwin Ram and the Cognitive Computing Lab.`;
    }
  }

  return indexTemplate
    .replace(/<title>.*?<\/title>/, `<title>${escapeAttr(title)}</title>`)
    .replace(
      /<meta name="description" content="[^"]*"\s*\/?>/,
      `<meta name="description" content="${escapeAttr(description)}" />`
    )
    .replace(
      /<meta property="og:title" content="[^"]*"\s*\/?>/,
      `<meta property="og:title" content="${escapeAttr(title)}" />`
    )
    .replace(
      /<meta property="og:description" content="[^"]*"\s*\/?>/,
      `<meta property="og:description" content="${escapeAttr(description)}" />`
    );
}

// Legacy WordPress aliases & SPA catch-all
app.get('*', (req, res) => {
  res.setHeader('Content-Type', 'text/html; charset=utf-8');
  res.send(renderIndexWithMeta(req.path));
});

app.listen(PORT, HOST, () => {
  console.log(`Cognitive Computing site listening at http://localhost:${PORT}`);
});
