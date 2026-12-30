# Cognitive Computing — ashwinram.org

Personal research blog, publications archive, patents, and talks of **Dr. Ashwin Ram** (*Distinguished Engineer & Senior Director of AI, Office of the CTO, Google Cloud; Adjunct Associate Professor, Georgia Tech*).

## Contents
- **186 Entries** (`data/site-data.json` & `public/api/site-data.json`): All 172 migrated posts from WordPress plus post-2019 talks, podcasts, Google Cloud OCTO / Forbes articles, and granted/published patents.
- **117 Archived Papers** (`public/papers/`): Self-hosted publications library (116 browser-ready PDFs including 5 legacy `.ps`/`.ps.Z`/`.ps.zip`/`.doc`/`.rtf` conversions, plus 1 HTML paper) with 301 redirects for legacy filenames.
- **5 Profile & Archive Pages**: About Me (`/ashwinram/`), Formal Bio (`/bio/`), Products & Systems (`/products/`), Startups (`/startups/`), and Students & Alumni (`/ccl-team/`).
- **Legacy WordPress URL Compatibility**: Preserves `/YYYY/MM/DD/slug/`, `/category/:slug/`, `/tag/:slug/`, and page paths.

## Hosting (Firebase Hosting — Free Spark Plan)
Configured via `firebase.json` and `.firebaserc` (`solid-runway-m3x0l`):
```bash
npx firebase-tools deploy --only hosting
```

## Local Development
```bash
npm install
npm start
# Opens on http://localhost:8080
```
