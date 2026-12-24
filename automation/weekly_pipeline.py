#!/usr/bin/env python3
"""One-command SEO pipeline for harmony-business-intelligence.xyz.

A single run does, in this order:

  1. sync with origin (fetch + rebase) so a deploy can actually happen
  2. technical + backlink audit                  -> reports/seo_audit_*.md
  3. 7-day trend snapshot + priority plan         -> reports/plan_*.md
  4. write N new articles from the top plan items (LLM chain, skipped if down)
  5. refresh N existing articles/tool pages (links, freshness, trend section)
  6. rebuild the tools hub with all calculators
  7. rebuild sitemaps + RSS feed
  8. IndexNow ping (Bing, Yandex, Naver, Seznam)
  9. syndicate new posts + verify recorded backlinks + refresh the queue
 10. commit and push (Cloudflare Pages deploys)

Usage:
  python automation/weekly_pipeline.py                 # weekly cycle (3 new, 6 refresh)
  python automation/weekly_pipeline.py --mode daily    # 1 new, 1 refresh
  python automation/weekly_pipeline.py --dry-run       # plan only, writes nothing
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import backlinks as BL  # noqa: E402
import build_more_tools as BMT  # noqa: E402
import enrich_tools as ET  # noqa: E402
import free_pages as FP  # noqa: E402
import growth  # noqa: E402
import indexnow  # noqa: E402
import quality  # noqa: E402
import seo_audit  # noqa: E402
import seo_common as C  # noqa: E402
import seo_engine as E  # noqa: E402
import syndicate  # noqa: E402
import trends  # noqa: E402
import update_articles as UA  # noqa: E402
from urls import normalize_urls  # noqa: E402

STATE_FILE = C.DATA / "state.json"


# --------------------------------------------------------------------------- #
# small helpers
# --------------------------------------------------------------------------- #
class Run:
    def __init__(self):
        self.steps: list[dict] = []
        self.errors: list[str] = []
        self.new_urls: list[str] = []

    def step(self, name: str, ok: bool, detail: str = "") -> None:
        self.steps.append({"step": name, "ok": ok, "detail": detail})
        mark = "OK  " if ok else "FAIL"
        print(f"[{mark}] {name}" + (f" — {detail}" if detail else ""))
        if not ok:
            self.errors.append(f"{name}: {detail}")


def load_state() -> dict:
    st = C.load_json(STATE_FILE, {})
    return st if isinstance(st, dict) else {}


def save_state(st: dict) -> None:
    C.save_json(STATE_FILE, st)


def article_slugs() -> set[str]:
    return {p.stem for p in C.BLOG.glob("*.html")}


# --------------------------------------------------------------------------- #
# steps
# --------------------------------------------------------------------------- #
def step_new_articles(plan: dict, count: int, run: Run, dry_run: bool) -> list[dict]:
    if count <= 0:
        return []
    candidates = [x["keyword"] for x in plan.get("new", []) if x.get("action") == "new"]
    # Fallback pool: curated keywords the planner rated lower. Only reached when
    # the trend plan cannot fill the quota; slug/cluster checks stop duplicates.
    for kw in C.CFG.get("keywords", []):
        if kw not in candidates:
            candidates.append(kw)
    used = article_slugs()
    published = []
    seen_clusters: set[str] = set()
    for topic in candidates:
        if len(published) >= count:
            break
        # one article per topic cluster per run (avoid three OEE posts in a row)
        cluster = next((t for t in topic.lower().split() if len(t) > 2), topic.lower())
        if cluster in seen_clusters:
            continue
        slug = E.slugify(topic)[:60]
        if slug in used:
            continue
        if dry_run:
            print(f"       would write /blog/{slug} ({topic})")
            published.append({"slug": slug, "keyword": topic, "dry": True})
            continue

        print(f"       writing /blog/{slug} …")
        art = quality.normalize_article(E.write_article(topic))
        if art.get("source") == "fallback":
            print("       skipped: no LLM provider available")
            continue
        publishable, issues = quality.is_publishable(art)
        if not publishable:
            print(f"       skipped by quality gate: {'; '.join(issues)}")
            continue
        art.setdefault("keywords", C.CFG["keywords"])
        try:
            E.publish(slug, art, "Manufacturing AI", art["description"][:150],
                      C.CFG.get("default_image", "/assets/office.png"))
        except SystemExit as e:          # missing blog index anchor
            run.errors.append(f"publish failed for {slug}: {e}")
            continue
        used.add(slug)
        seen_clusters.add(cluster)
        url = f"{C.SITE}/blog/{slug}"
        run.new_urls.append(url)

        # internal links + freshness on the brand-new page
        rows = UA.article_registry()
        row = next((r for r in rows if r["slug"] == slug), None)
        if row:
            UA.refresh_article(row, rows, UA.tool_registry(), UA.glossary_registry())

        # syndicate + record
        try:
            results = syndicate.syndicate(art, slug)
            BL.record_syndication(slug, url, results)
            ok_channels = [k for k, v in results.items() if str(v).startswith("ok")]
            print(f"       syndicated: {', '.join(ok_channels) or 'none configured'}")
        except Exception as e:  # noqa: BLE001
            print(f"       syndeication skipped: {e}")

        published.append({"slug": slug, "keyword": topic, "source": art.get("source")})
    return published


def step_sitemaps(run: Run) -> None:
    site, blog = E.build_sitemaps()
    (C.PUBLIC / "sitemap.xml").write_text(normalize_urls(site), encoding="utf-8")
    (C.BLOG / "sitemap.xml").write_text(normalize_urls(blog), encoding="utf-8")
    (C.BLOG / "feed.xml").write_text(normalize_urls(E.build_feed()), encoding="utf-8")
    run.step("sitemaps + feed rebuilt", True)


def step_indexnow(urls: list[str], run: Run) -> None:
    extra = [f"{C.SITE}/", f"{C.SITE}/blog/", f"{C.SITE}/tools/", f"{C.SITE}/try-live"]
    payload = list(dict.fromkeys(urls + extra))
    try:
        code, body = indexnow.ping(payload)
        run.step("indexnow", 200 <= code < 300 or code == 0,
                 f"HTTP {code} · {len(payload)} urls")
    except Exception as e:  # noqa: BLE001
        run.step("indexnow", False, str(e)[:120])


def step_growth(plan: dict, run: Run) -> dict:
    """Read Search Console exports, write the traffic report, merge priorities."""
    export = growth.load_export()
    report = growth.write_report(export)
    if export.get("available"):
        feed = growth.growth_feed(export)
        have_new = {x["keyword"].lower() for x in plan.get("new", [])}
        for item in feed["new"]:
            if item["keyword"].lower() in have_new:
                continue
            plan.setdefault("new", []).append({
                "keyword": item["keyword"], "score": item["score"], "action": "new",
                "trend_days": 0, "existing": None, "existing_url": None,
                "age_days": None, "inbound": 0, "words": 0,
                "tokens": item["keyword"].lower().split(),
                "reasons": [item["reason"]],
            })
        have_ref = {x.get("existing") for x in plan.get("refresh", [])}
        for item in feed["refresh"]:
            if item["existing"] in have_ref:
                continue
            plan.setdefault("refresh", []).append({
                "keyword": item["keyword"], "score": item["score"], "action": "refresh",
                "trend_days": 0, "existing": item["existing"],
                "existing_url": f"{C.SITE}/blog/{item['existing']}",
                "age_days": 0, "inbound": 0, "words": 0, "tokens": [],
                "reasons": [item["reason"]],
            })
        plan["new"].sort(key=lambda x: -x["score"])
        plan["refresh"].sort(key=lambda x: -x["score"])
        plan["title_fixes"] = feed["title_fixes"]
        try:
            trends.write_plan(plan)   # rewrite the plan with GSC priorities merged
        except Exception:  # noqa: BLE001
            pass
        monthly = growth.monthly_clicks(export)
        run.step("growth / GSC", True,
                 f"{monthly:,.0f} clicks/mo · {len(feed['new'])} gaps · "
                 f"{len(feed['title_fixes'])} CTR fixes")
    else:
        plan.setdefault("title_fixes", [])
        run.step("growth / GSC", True, "no export yet - see reports/" + report.name)
    return export


def step_title_fixes(plan: dict, limit: int, run: Run, dry_run: bool) -> int:
    """Rewrite titles/descriptions of high-impression, low-CTR pages."""
    fixes = plan.get("title_fixes", [])[:max(0, limit)]
    if not fixes:
        return 0
    done = 0
    for f in fixes:
        if dry_run:
            print(f"       would retitle /blog/{f['slug']} for {f['query']!r}")
            continue
        new = growth.rewrite_title({"title": f.get("title", "")}, f["query"])
        if new and growth.apply_title_fix(f["slug"], new):
            done += 1
            print(f"       retitled /blog/{f['slug']}: {new['title']!r}")
    run.step("CTR title rewrites", True, f"{done}/{len(fixes)} pages")
    return done


def write_report(run: Run, audit: dict | None, plan: dict, published: list[dict],
                 refreshed: int, deployed: bool, args) -> Path:
    C.ensure_dirs()
    p = C.REPORTS / f"run_{dt.date.today().isoformat()}.md"
    lines = [
        f"# SEO pipeline run — {dt.datetime.now().strftime('%Y-%m-%d %H:%M')}",
        "",
        f"Mode: **{args.mode}**" + (" · dry run" if args.dry_run else ""),
        "",
        "## Steps",
        "",
    ]
    for s in run.steps:
        lines.append(f"- {'✅' if s['ok'] else '❌'} {s['step']}" + (f" — {s['detail']}" if s["detail"] else ""))
    lines += ["", "## Content", ""]
    if published:
        for p_ in published:
            lines.append(f"- new: /blog/{p_['slug']} ({p_.get('source', 'planned')})")
    else:
        lines.append("- no new articles this run")
    lines.append(f"- refreshed pages: {refreshed}")
    lines.append(f"- deployed: {'yes' if deployed else 'NO'}")

    if audit:
        lines += ["", "## Audit snapshot", "",
                  f"- score: {audit['score']}/100",
                  f"- fails: {audit['severity'].get('fail', 0)}, "
                  f"warnings: {audit['severity'].get('warn', 0)}",
                  f"- backlinks verified: {audit['backlinks']['backlinks_verified']}",
                  f"- backlink channels configured: "
                  f"{', '.join(audit['backlinks']['channels_configured']) or 'none'}"]
        if audit["live"].get("soft404") == 200:
            lines.append("- ⚠ unknown URLs still return 200 (soft 404)")

    traffic = C.load_json(C.REPORTS / "traffic_latest.json", {})
    if traffic:
        goal = traffic.get("goal_monthly", 6000)
        cur = traffic.get("monthly_clicks", 0) or 0
        lines += ["", "## Traffic", "",
                  f"- {cur:,.0f} / {goal:,} clicks per month "
                  f"({(cur / goal * 100) if goal else 0:.0f}% of goal)"]
        opp = traffic.get("opportunities", {})
        if opp:
            lines.append(f"- next levers: {len(opp.get('ctr_fixes', []))} retitles · "
                         f"{len(opp.get('striking_distance', []))} striking-distance pages · "
                         f"{len(opp.get('content_gaps', []))} content gaps")

    qual = C.load_json(C.REPORTS / "quality_latest.json", {}).get("summary", {})
    if qual:
        lines += ["", "## Content quality", "",
                  f"- pages: {qual.get('pages')} · articles: {qual.get('articles')}",
                  f"- avg article length: {qual.get('avg_article_words')} words · "
                  f"thin: {qual.get('thin_articles')} · issues: {qual.get('with_issues')}"]

    if plan.get("new"):
        lines += ["", "## Next priorities", ""]
        lines += [f"- {x['keyword']} (score {x['score']:.0f})" for x in plan["new"][:6]]
    if run.errors:
        lines += ["", "## Errors", ""] + [f"- {e}" for e in run.errors]
    p.write_text("\n".join(lines), encoding="utf-8")
    return p


# --------------------------------------------------------------------------- #
# main
# --------------------------------------------------------------------------- #
def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["daily", "weekly", "auto"], default="weekly")
    ap.add_argument("--articles", type=int, default=None)
    ap.add_argument("--refresh", type=int, default=None)
    ap.add_argument("--enrich", type=int, default=None,
                    help="calculator pages to give an explainer + FAQ")
    ap.add_argument("--expand", type=int, default=None,
                    help="thin articles to expand with new sections + FAQ")
    ap.add_argument("--ai", action="store_true", help="let the LLM write trend sections")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--no-push", action="store_true")
    ap.add_argument("--offline", action="store_true", help="skip git sync/push and live checks")
    args = ap.parse_args()

    # auto: full weekly cycle on Monday, light daily run otherwise
    if args.mode == "auto":
        args.mode = "weekly" if dt.date.today().weekday() == 0 else "daily"

    if args.articles is None:
        args.articles = 3 if args.mode == "weekly" else 1
    if args.refresh is None:
        args.refresh = 6 if args.mode == "weekly" else 1
    if args.enrich is None:
        args.enrich = 4 if args.mode == "weekly" else 0
    if args.expand is None:
        args.expand = 3 if args.mode == "weekly" else 1

    C.ensure_dirs()

    # A scheduled-task run and the autopilot must never overlap.
    lock = C.DATA / "pipeline.lock"
    if lock.exists() and (dt.datetime.now().timestamp() - lock.stat().st_mtime) < 6 * 3600 \
            and os.environ.get("HARMONY_LOCKED") != "1":
        print(f"[pipeline] another run holds {lock} - exiting")
        return 0

    run = Run()
    started = dt.datetime.now()
    print(f"=== Harmony SEO pipeline · {args.mode} · {started:%Y-%m-%d %H:%M} ===")

    # 1) git sync first - generation is pointless if we cannot publish
    if not args.offline and not args.dry_run:
        synced = E.git_sync()
        run.step("git sync", synced, "local rebased on origin" if synced else
                 "could not rebase - fix the conflict, then re-run")
        if not synced:
            print("\nAborting before generating content: the deploy path is blocked.",
                  file=sys.stderr)
            write_report(run, None, {}, [], 0, False, args)
            return 2
    else:
        run.step("git sync", True, "skipped")

    # 2) audit
    audit = None
    try:
        audit = seo_audit.run(offline=args.offline or args.dry_run)
        run.step("audit", True, f"score {audit['score']}/100")
    except Exception as e:  # noqa: BLE001
        run.step("audit", False, str(e)[:160])

    # 3) trends + plan
    plan = {}
    try:
        hist = trends.load_history() if (args.offline or args.dry_run) else trends.record_snapshot(
            C.CFG.get("region", "IN"))
        plan = trends.build_plan(hist, live=not (args.offline or args.dry_run))
        trends.write_plan(plan)
        run.step("trend plan", True,
                 f"{len(plan['new'])} new · {len(plan['refresh'])} refresh · "
                 f"{len(plan['orphans'])} orphans")
    except Exception as e:  # noqa: BLE001
        run.step("trend plan", False, str(e)[:160])

    # 3b) Search Console traffic + real-demand priorities
    try:
        step_growth(plan, run)
        if plan.get("title_fixes"):
            step_title_fixes(plan, 2 if args.mode == "weekly" else 1, run, args.dry_run)
    except Exception as e:  # noqa: BLE001
        run.step("growth / GSC", False, str(e)[:160])

    # 4) new articles
    published: list[dict] = []
    try:
        published = step_new_articles(plan, args.articles, run, args.dry_run)
        run.step("new articles", True, f"{len(published)} written")
    except Exception as e:  # noqa: BLE001
        run.step("new articles", False, str(e)[:160])
        traceback.print_exc()

    # 5) refresh existing articles/tool pages
    refreshed = 0
    try:
        refreshed = UA.run_refresh(limit=args.refresh, use_ai=args.ai,
                                   dry_run=args.dry_run, expand=args.expand)
        run.step("refresh existing pages", True, f"{refreshed} changed")
    except Exception as e:  # noqa: BLE001
        run.step("refresh existing pages", False, str(e)[:160])
        traceback.print_exc()

    # 6) calculator page explainers (weekly)
    if args.enrich and not args.dry_run:
        try:
            n_enriched = ET.run(limit=args.enrich, dry_run=False)
            run.step("enrich calculators", True, f"{n_enriched} pages")
        except Exception as e:  # noqa: BLE001
            run.step("enrich calculators", False, str(e)[:160])
    elif args.enrich:
        run.step("enrich calculators", True, "skipped in dry run")

    # 7) hub
    if args.dry_run:
        run.step("tools hub", True, "skipped in dry run")
    else:
        try:
            n = BMT.build_full_hub()
            run.step("tools hub", True, f"{n} calculators linked")
        except Exception as e:  # noqa: BLE001
            run.step("tools hub", False, str(e)[:160])

    # 7) glossary + sitemaps
    if args.mode == "weekly" and not args.dry_run:
        try:
            term = FP.publish_next_term()
            run.step("glossary", True, term or "complete")
        except Exception as e:  # noqa: BLE001
            run.step("glossary", False, str(e)[:160])

    if not args.dry_run:
        step_sitemaps(run)

    # 8) IndexNow
    if not args.dry_run:
        step_indexnow(run.new_urls, run)

    # 9) backlinks
    if not args.dry_run:
        try:
            verified = BL.verify() if args.mode == "weekly" else []
            q = BL.queue()
            okc = sum(1 for r in verified if r.get("backlink_ok"))
            run.step("backlinks", True,
                     f"{okc} confirmed · queue {q.name}")
        except Exception as e:  # noqa: BLE001
            run.step("backlinks", False, str(e)[:160])

    # 10) publish
    deployed = False
    if not args.dry_run and not args.no_push and not args.offline:
        msg = (f"seo: {args.mode} run {dt.date.today().isoformat()} | "
               f"{len(published)} new, {args.refresh} refreshed")
        deployed = E.git_publish(msg)
        run.step("deploy", deployed, "pushed to origin" if deployed else
                 "push failed - check the log above")
    else:
        run.step("deploy", True, "skipped")

    # state + report
    st = load_state()
    st["last_run"] = started.isoformat(timespec="seconds")
    st["last_mode"] = args.mode
    if deployed or args.dry_run:
        st["last_success"] = st["last_run"]
    st["runs"] = (st.get("runs", []) + [{"at": st["last_run"], "mode": args.mode,
                                         "new": len(published), "deployed": deployed}])[-50:]
    if not args.dry_run:
        save_state(st)

    qual = None
    try:
        qual = quality.run()
        run.step("quality gate", True,
                 f"avg {qual['avg_article_words']} words · thin {qual['thin_articles']}")
    except Exception as e:  # noqa: BLE001
        run.step("quality gate", False, str(e)[:160])

    report = write_report(run, audit, plan, published, refreshed, deployed, args)
    dur = (dt.datetime.now() - started).seconds
    print(f"\n=== finished in {dur}s · report: {report} ===")
    if run.errors:
        print("Errors:")
        for e in run.errors:
            print(f"  - {e}")
    return 0 if not run.errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
