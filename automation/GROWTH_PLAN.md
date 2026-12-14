# From ~1,500 to 6,000 clicks/month

The autopilot does the work; this is the arithmetic and the order of operations.
Track it in `reports/traffic_<date>.md` after adding a Search Console export.

## Where the 4x comes from

| Lever | Current | Target | How the pipeline does it |
|---|---|---|---|
| Indexed long-tail articles | ~27 | 80-100 | 1 new article/day, 900+ words, quality-gated |
| Thin pages fixed | 20 under 900 words | 0 | 3 expansions/week (new sections + FAQ schema) |
| Internal links | many pages 0-1 | 3+ each | related-tools + related-reading blocks on every article |
| CTR on existing impressions | unknown | +1-2 points | retitle worst-CTR pages from Search Console |
| Referring pages | 0 automated | 2-3 per article | syndication to Dev.to, Mastodon, Hashnode, Telegram |
| Crawl/index latency | hours-days | hours | IndexNow + sitemaps on every run |

Volume alone would need roughly 500 new articles at today's average. The plan is
**not** volume alone: refresh + retitle + backlinks raise the per-page yield, so
the same ~90 articles reach 6,000.

## 90-day schedule

**Weeks 1-2 — foundation (this is already done/queued)**
- 404 fixed, metadata trimmed, internal links added across the site
- daily article + expansion running
- connect Dev.to + Mastodon (free, 10 minutes) via `SETUP_BACKLINKS.bat`
- export Search Console CSV → `data/gsc/2026-12.csv`

**Weeks 3-4 — compounding**
- ~14 new articles, ~20 pages expanded past 900 words
- first syndicated backlinks verified; submit the 10 highest-quality manual
  directory targets from `reports/backlink_queue_*.md`
- retitle the top 5 high-impression/low-CTR pages

**Weeks 5-8 — authority**
- 60+ articles indexed, every article has 3+ internal links
- 2 manual backlinks/week (directories, communities, partner pages)
- add 2-3 more syndication channels (Hashnode, Telegram, LinkedIn OAuth)
- watch striking-distance pages (position 4-15) and refresh them weekly

**Weeks 9-12 — harvest**
- 80-100 articles, 100+ referring pages
- refresh anything older than 90 days, retitle anything below 2% CTR
- expected run-rate: 4,000-6,000 clicks/month; the last push is usually
  internal links from the strongest new pages to the money pages
  (`/`, `/try-live`, `/tools/`, pricing/support pages)

## Non-negotiables

1. **Indexing.** Every run pings IndexNow and rebuilds sitemaps. Do not publish
   pages that are not in `public/sitemap.xml`.
2. **Quality gate.** Nothing under 700 words is published; under 900 is queued
   for expansion. Thin pages dilute the whole site.
3. **One canonical topic per page.** The planner de-duplicates clusters so you
   do not publish three OEE posts that compete with each other.
4. **Backlinks are pages, not pings.** A syndicated post with a canonical link
   counts; an IndexNow ping does not.
5. **Measure monthly.** One GSC CSV a month is enough to steer titles, refreshes
   and new topics toward actual demand.

## What still needs you (5-10 minutes/month)

- Paste backlink tokens once (`SETUP_BACKLINKS.bat`)
- Export the Search Console CSV once a month
- Do 2-4 manual directory/community submissions a week from the generated queue
- (Optional) connect LinkedIn OAuth with `python automation/linkedin_auth.py`
