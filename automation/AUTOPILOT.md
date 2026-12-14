# Harmony SEO autopilot — one click, self-running

Everything lives in `automation/`. The pipeline updates the site, re-links it,
rebuilds sitemaps/feed, pings IndexNow, syndicates, verifies backlinks and
pushes to GitHub → Cloudflare Pages deploys.

## Start it (pick one)

**A. One click, stays running (recommended now)**

Double-click `START_AUTOPILOT.bat`.

It starts a background process (no console window). It:

- catches up immediately if the last successful run is older than 20 h
- runs the light daily cycle at **11:00** (`config.json → daily_schedule`)
- runs the full weekly cycle on **Monday** (3-4 articles, 6 refreshes, 3 expanded
  thin pages, backlinks, title rewrites)
- writes `logs/autopilot.log` and a heartbeat `data/autopilot.json`
- never overlaps a scheduled-task run (pipeline lock)

From a shell in this session:

```powershell
cd F:\gomasterg\ClaudeAgent\harmony-site
.\.venv\Scripts\pythonw.exe -X utf8 automation\autopilot.py     # background, no window
# or, to watch it in this terminal:
.\.venv\Scripts\python.exe -X utf8 automation\autopilot.py
```

**B. One click, Windows Task Scheduler (survives reboot, no session needed)**

Double-click `INSTALL_AUTOPILOT.bat` — it repairs the daily 11:00 task and runs
a full cycle now. The task launches `run_hidden.vbs`, so there is no console
window to close. This replaces the old task that died every morning with
`0xC000013A` (Ctrl+C / closed console) and was set to stop on battery.

Verify:

```powershell
Get-ScheduledTaskInfo -TaskName 'Harmony SEO Daily 11AM'
```

**Do not run A and B expecting double output** — the lock makes the second one
exit cleanly.

## Run one cycle by hand

```powershell
cd F:\gomasterg\ClaudeAgent\harmony-site\automation
.\RUN_HARMONY_SEO.bat            # auto: weekly Monday, daily otherwise
.\RUN_HARMONY_SEO.bat weekly     # 3 new + 6 refresh + 3 expand + backlinks
.\RUN_HARMONY_SEO.bat daily      # 1 new + 1 refresh + 1 expand
.\RUN_HARMONY_SEO.bat full       # weekly + AI trend sections
.\RUN_HARMONY_SEO.bat dry        # plan only, no writes
.\RUN_HARMONY_SEO.bat audit      # live SEO + backlink audit
.\RUN_HARMONY_SEO.bat growth     # traffic report (after adding GSC CSV)
.\RUN_HARMONY_SEO.bat quality    # thin-content report
.\RUN_HARMONY_SEO.bat expand     # expand 3 thin articles now
.\RUN_HARMONY_SEO.bat status     # backlink channels configured?
.\RUN_HARMONY_SEO.bat setup      # connect Dev.to / Mastodon / Hashnode
```

## Unlock automated backlinks (one manual step, once)

Double-click `SETUP_BACKLINKS.bat`, paste tokens for **Dev.to**, **Mastodon**,
**Hashnode** and/or **Telegram**. Every token is tested live before it is saved
to `F:\gomasterg\ClaudeAgent\.env`. From then on every new article is
re-posted with a canonical link on each configured platform, recorded in
`data/backlinks.json`, and re-verified every week.

Free, 5-minute accounts:

| Channel | Where to get the token |
|---|---|
| Dev.to | dev.to → Settings → Extensions → DEV Community API Keys |
| Mastodon | mastodon.social → Preferences → Development → New application (read+write) |
| Hashnode | hashnode.com → Settings → Developer → Personal access token |
| Telegram | @BotFather → `/newbot`, then add the bot to your channel as admin |

LinkedIn needs the OAuth helper: `python automation/linkedin_auth.py`.
The 30 directory/community targets that need a human are in
`reports/backlink_queue_<date>.md`, highest quality first.

## How priorities are chosen each run

1. **7-day trends** (`trends.py`): Google autocomplete + Google Trends RSS,
   accumulated into `data/trend_history.json`. Scored by persistence, commercial
   intent, priority weight (`config.json → priority_keywords`), staleness, thin
   content and weak internal linking.
2. **Search Console demand** (`growth.py`), once you drop a CSV in
   `data/gsc/`: content gaps (impressions, no page), striking-distance pages
   (position 4-15), and high-impression/low-CTR pages that get new titles.
3. **Audit** (`seo_audit.py`): technical failures, live sitemap health,
   soft-404s, backlink status.
4. **Quality gate** (`quality.py`): nothing under 700 words is published;
   under 900 words is queued for expansion with new sections + FAQ.

## Measure progress to 6,000 clicks/month

Once a month (2 minutes):

1. Search Console → Search results → Last 28 days → Export → CSV
2. Save into `automation/data/gsc/` (name it `2026-12.csv`)
3. `RUN_HARMONY_SEO.bat growth`

`reports/traffic_<date>.md` shows current monthly clicks vs 6,000, the gap, and
the exact next actions. The pipeline folds those actions into the same run.

## Files that matter

| File | Role |
|---|---|
| `data/state.json` | last run, last success, run history |
| `data/autopilot.json` | heartbeat (alive, next run) |
| `data/trend_history.json` | 7-day trend accumulation |
| `data/backlinks.json` | syndicated posts + verified links + manual targets |
| `data/gsc/*.csv` | your Search Console exports |
| `reports/run_*.md` | what each run did |
| `reports/traffic_*.md` | clicks vs the 6,000 goal |
| `reports/quality_*.md` | thin pages and their issues |
| `reports/seo_audit_*.md` | technical + backlink audit |
| `reports/plan_*.md` | this week's priorities and hashtags |
| `logs/autopilot.log` | autopilot output |
| `logs/run_*.log` | each one-click run |
