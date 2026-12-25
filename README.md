# Miyazato Eiichi Digital Memorial Museum (`miyazato.ogkk-hk.org`)

A trilingual (`zh-Hant` / `en` / `ja`) digital memorial archive honoring **Hanshi Eiichi Miyazato (1922–1999)**, Founder of the Jundokan and Chairman of the Okinawa Goju-ryu Karatedo Kyokai (OGKK). Built with **Astro 5**, **Tailwind CSS v4**, and static client-side interactivity — faithful to the 2001 clothbound memorial monograph (`宮里栄一先生三回忌追善記念誌`).

> **Editorial Note**: Per project policy, the outdated 2001 Dojo Directory (pp. 83–91) is intentionally excluded. Original book-printed romanizations (`Iha Kousin`, `Iraha Choketu`, `Tokeshi shinei`, `Kinjyo Tousei`, `Muramatu Masataka`, `Yogi Yuusuke`, etc.) are preserved verbatim.

## Project Structure
- `src/pages/` — Static routes for `/` portal, `/{zh,en,ja}/`, Master Timeline & Certificates, Tributes (+ individual essays), Photo Archive, Heritage & Lineage Tree, Teachings (1978 essays), About & Errata, `404`, and `/search-index.json`.
- `src/components/` — Reusable museum UI (`Header`, `Footer`, `SearchModal`, `ZoomLightbox`, `BeforeAfterSlider`, `SideBySideReader`, `LineageTree`).
- `src/data/` — Structured trilingual datasets verified from the 2001 monograph.
- `public/images/` — Individually cropped, deskewed, and restored WebP archival plates + thumbnails + before/after raw comparisons.
- `scripts/restore_photos.py` — Reproducible Python/OpenCV photo restoration pipeline.
- `wordpress/` — Tier 2 scoped `.mzm-` HTML heritage page for `https://www.ogkk-hk.org/eiichi-miyazato`.

## Local Development
```bash
npm install
npm run dev       # http://localhost:4321
npm run build     # Outputs static site to dist/
npm run preview   # Preview production build
```

## Deployment Guide

### Option A: Cloudflare Pages (Recommended)
1. Push this repository to GitHub (`BondChing/Miyasato-Sensei`).
2. In **Cloudflare Dashboard → Workers & Pages → Create → Pages → Connect to Git**, select `BondChing/Miyasato-Sensei`.
3. Build settings:
   - Framework preset: **Astro**
   - Build command: `npm run build`
   - Build output directory: `dist`
   - Environment variable: `NODE_VERSION=22`
4. Click **Save and Deploy**. Cloudflare Pages automatically honors `public/_headers` and `public/_redirects`.
5. **Custom Domain DNS (`miyazato.ogkk-hk.org`)**:
   - In Pages project → **Custom domains → Set up a custom domain** → enter `miyazato.ogkk-hk.org`.
   - At your DNS provider for `ogkk-hk.org`, add a **CNAME** record:
     - Name / Host: `miyazato`
     - Target: `<your-project>.pages.dev`
     - TTL: Auto / 300s
   - Wait for TLS certificate issuance (usually 1–5 minutes).

### Option B: Netlify
1. Connect `BondChing/Miyasato-Sensei` in **Netlify → Add new site → Import from Git**.
2. Build command: `npm run build` · Publish directory: `dist`.
3. Netlify automatically applies `public/_headers` and `public/_redirects`.
4. Add custom domain `miyazato.ogkk-hk.org` and create DNS CNAME:
   - Name: `miyazato` → Target: `<your-site>.netlify.app`.

### Step 3: Publish Tier 2 on WordPress.com
See [`wordpress/README.md`](./wordpress/README.md) to paste the concise heritage page onto `https://www.ogkk-hk.org/eiichi-miyazato`.
