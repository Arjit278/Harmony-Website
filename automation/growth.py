#!/usr/bin/env python3
"""Traffic growth tracker and priority feed, driven by Google Search Console.

The goal is in config.json -> traffic_goal_monthly (6,000 clicks/month). This
module turns real search data into next actions instead of guesses.

Data in:  data/gsc/*.csv  - Search Console exports ("Queries" or "Pages" report).
          The newest file is treated as the current period (28 days is normal).
          Name files YYYY-MM.csv if you keep monthly snapshots; the report then
          shows month-over-month growth as well.

Data out: reports/traffic_<date>.md, reports/traffic_latest.json, and a merged
          priority feed (growth_feed()) that weekly_pipeline.py applies:
            * queries with impressions but no matching page -> new articles
            * pages with impressions but CTR < 2%            -> title rewrite
            * pages ranking 4-15                             -> refresh + links

No API key is needed: export the Performance report from Search Console
(Search results -> Export -> CSV) and drop it in automation/data/gsc/.
"""
from __future__ import annotations

import csv
import datetime as dt
import io
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import seo_common as C  # noqa: E402

GSC = C.DATA / "gsc"
HISTORY = C.DATA / "traffic_history.json"
STOP = {"the", "and", "for", "with", "that", "this", "from", "your", "into",
        "how", "what", "why", "are", "you", "can", "not", "but", "its", "our",
        "a", "an", "of", "to", "in", "on", "by", "is", "vs", "best", "2026"}


# --------------------------------------------------------------------------- #
# parsing
# --------------------------------------------------------------------------- #
def _norm_header(h: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", h.strip().lower()).strip()


def _num(v: str) -> float:
    v = (v or "").strip().replace("%", "").replace(",", "")
    try:
        return float(v)
    except ValueError:
        return 0.0


def parse_csv(path: Path) -> dict | None:
    """Read one GSC export. Returns {'kind','rows'} or None if unusable."""
    text = path.read_text(encoding="utf-8-sig", errors="ignore")
    # GSC sometimes prefixes a title line; find the real header row.
    lines = text.splitlines()
    start = 0
    for i, line in enumerate(lines[:5]):
        if "clicks" in line.lower() and ("query" in line.lower() or "page" in line.lower()):
            start = i
            break
    reader = csv.reader(io.StringIO("\n".join(lines[start:])))
    rows = list(reader)
    if len(rows) < 2:
        return None
    header = [_norm_header(h) for h in rows[0]]
    idx = {h: i for i, h in enumerate(header)}

    def pick(*names):
        for n in names:
            if n in idx:
                return idx[n]
        return None

    i_key = pick("top queries", "query", "queries", "top pages", "page", "landing page")
    i_click = pick("clicks")
    i_imp = pick("impressions")
    i_ctr = pick("ctr")
    i_pos = pick("position", "average position")
    if i_key is None or i_click is None or i_imp is None:
        return None
    kind = "page" if "page" in header[i_key] else "query"
    out = []
    for r in rows[1:]:
        if len(r) <= max(i_key, i_click, i_imp):
            continue
        key = r[i_key].strip()
        if not key:
            continue
        out.append({
            "key": key,
            "clicks": _num(r[i_click]),
            "impressions": _num(r[i_imp]),
            "ctr": _num(r[i_ctr]) / (100 if "%" in r[i_ctr] else 1) if i_ctr is not None else 0.0,
            "position": _num(r[i_pos]) if i_pos is not None else 0.0,
        })
    return {"kind": kind, "rows": out, "file": path.name}


def load_export() -> dict:
    """Newest usable export in data/gsc/, plus month-over-month history."""
    files = sorted(GSC.glob("*.csv"), key=lambda p: p.stat().st_mtime) if GSC.exists() else []
    parsed = []
    for f in files:
        d = parse_csv(f)
        if d:
            d["mtime"] = dt.date.fromtimestamp(f.stat().st_mtime).isoformat()
            parsed.append(d)
    if not parsed:
        return {"available": False, "queries": [], "pages": [],
                "period": "", "files": [p.name for p in files]}
    current = parsed[-1]
    # Merge query and page reports from the same export date when both exist.
    same_day = [d for d in parsed if d["mtime"] == current["mtime"]]
    queries: dict[str, dict] = {}
    pages: dict[str, dict] = {}
    for d in same_day:
        bucket = queries if d["kind"] == "query" else pages
        for r in d["rows"]:
            prev = bucket.get(r["key"])
            if prev:
                prev["clicks"] += r["clicks"]
                prev["impressions"] += r["impressions"]
            else:
                bucket[r["key"]] = dict(r)
    rows_q = sorted(queries.values(), key=lambda r: -r["impressions"])
    rows_p = sorted(pages.values(), key=lambda r: -r["impressions"])
    totals = {"clicks": sum(r["clicks"] for r in rows_q),
              "impressions": sum(r["impressions"] for r in rows_q)}
    return {
        "available": True,
        "period": current["mtime"],
        "queries": rows_q,
        "pages": rows_p,
        "totals": totals,
        "files": [d["file"] for d in parsed],
        "history": _history_rows(parsed),
    }


def _history_rows(parsed: list[dict]) -> list[dict]:
    """One aggregate per export timestamp, for month-over-month trend."""
    by_period: dict[str, dict] = {}
    for d in parsed:
        if d["kind"] != "query":
            continue
        agg = by_period.setdefault(d["mtime"], {"period": d["mtime"], "clicks": 0.0,
                                                "impressions": 0.0})
        agg["clicks"] += sum(r["clicks"] for r in d["rows"])
        agg["impressions"] += sum(r["impressions"] for r in d["rows"])
    return sorted(by_period.values(), key=lambda r: r["period"])


# --------------------------------------------------------------------------- #
# inventory matching
# --------------------------------------------------------------------------- #
def _tokens(text: str) -> set[str]:
    return {t for t in re.findall(r"[a-z0-9]+", text.lower())
            if len(t) > 2 and t not in STOP}


def article_index(include_tools: bool = True) -> list[dict]:
    """Everything that can satisfy a query, so a tool page is not a 'gap'."""
    out = []
    groups = [(C.BLOG, "blog"), (C.TOOLS, "tool")]
    for folder, kind in groups:
        if not include_tools and kind == "tool":
            continue
        for p in sorted(folder.glob("*.html")):
            if p.name == "index.html":
                continue
            info = C.parse_page(p)
            if not info["h1"]:
                continue
            out.append({"slug": p.stem, "path": p, "kind": kind,
                        "title": info["title"],
                        "words": info["words"],
                        "tokens": _tokens(p.stem.replace("-", " ") + " " + info["title"]
                                          + " " + " ".join(info["keywords"]))})
    return out


def match_page(url_or_slug: str, articles: list[dict]) -> dict | None:
    m = re.search(r"/blog/([^/?#]+)", url_or_slug)
    slug = (m.group(1) if m else url_or_slug).replace(".html", "").strip("/")
    for a in articles:
        if a["slug"] == slug:
            return a
    # Prefer a page whose slug is contained in the query (or vice versa) before
    # falling back to token overlap - otherwise "ai quality control" matched
    # the OEE article simply because it came first alphabetically at 1.0.
    for a in articles:
        if slug.startswith(a["slug"]) or a["slug"].startswith(slug):
            return a
    toks = _tokens(slug.replace("-", " "))
    best, score = None, 0.0
    for a in articles:
        if not toks:
            break
        common = toks & a["tokens"]
        if not common:
            continue
        recall = len(common) / len(toks)
        precision = len(common) / max(1, len(a["tokens"]))
        s = recall * 0.7 + precision * 0.3
        if s > score:
            best, score = a, s
    return best if score >= 0.5 else None


# --------------------------------------------------------------------------- #
# analysis
# --------------------------------------------------------------------------- #
def baseline() -> tuple[float, int]:
    """Clicks/month the site had before this programme, used until GSC data exists."""
    g = C.CFG.get("growth", {}) or {}
    return float(g.get("baseline_monthly_clicks", 0) or 0), int(g.get("baseline_articles", 26) or 26)


def monthly_clicks(export: dict) -> float:
    if not export.get("available"):
        return baseline()[0]
    days = 28.0
    latest = export.get("period", "")[:7]
    if len(export.get("history", [])) >= 2:
        d1 = dt.date.fromisoformat(export["history"][-2]["period"])
        d2 = dt.date.fromisoformat(export["history"][-1]["period"])
        days = max(1, (d2 - d1).days)
    return round(export["totals"]["clicks"] * 30.0 / days, 0)


def opportunities(export: dict) -> dict:
    """Split real search demand into the three actions that move it."""
    articles = article_index()
    gaps, ctr_fixes, striking = [], [], []
    for q in export.get("queries", [])[:400]:
        if q["impressions"] < 10:
            continue
        hit = match_page(q["key"], articles)
        if hit is None and q["impressions"] >= 20:
            gaps.append(q)
        elif hit is not None and hit.get("kind") == "blog":
            if q["impressions"] >= 100 and q["ctr"] < 0.02 and q["position"] <= 20:
                ctr_fixes.append({**q, "slug": hit["slug"], "title": hit["title"]})
            if 3.5 <= q["position"] <= 15 and q["impressions"] >= 50:
                striking.append({**q, "slug": hit["slug"], "title": hit["title"]})
    for p in export.get("pages", []):
        if p["impressions"] >= 200 and p["ctr"] < 0.02 and p["position"] <= 20:
            hit = match_page(p["key"], articles)
            if hit and hit.get("kind") == "blog" and not any(
                    x["slug"] == hit["slug"] for x in ctr_fixes):
                ctr_fixes.append({**p, "slug": hit["slug"], "title": hit["title"]})
    return {
        "content_gaps": sorted(gaps, key=lambda r: -r["impressions"])[:12],
        "ctr_fixes": sorted(ctr_fixes, key=lambda r: -r["impressions"])[:8],
        "striking_distance": sorted(striking, key=lambda r: -r["impressions"])[:12],
    }


def growth_feed(export: dict) -> dict:
    """Inputs weekly_pipeline.py merges into the trend plan."""
    if not export.get("available"):
        return {"new": [], "refresh": [], "title_fixes": []}
    opp = opportunities(export)
    new = [{"keyword": q["key"], "score": min(90, 40 + q["impressions"] / 20),
            "impressions": q["impressions"], "reason": "GSC demand, no page"}
           for q in opp["content_gaps"]]
    refresh = [{"existing": r["slug"], "keyword": r["key"],
                "score": min(95, 45 + r["impressions"] / 20),
                "impressions": r["impressions"],
                "reason": f"position {r['position']:.0f}, {r['impressions']:.0f} impressions"}
               for r in opp["striking_distance"]]
    titles = [{"slug": r["slug"], "query": r["key"], "impressions": r["impressions"],
               "ctr": r["ctr"], "position": r["position"],
               "title": r["title"]} for r in opp["ctr_fixes"]]
    return {"new": new, "refresh": refresh, "title_fixes": titles}


def rewrite_title(page: dict, query: str) -> dict | None:
    """Ask the LLM for a click-worthy title + description for one page."""
    import seo_engine as E
    prompt = (
        "Rewrite the SEO title and meta description for an existing article so it "
        "earns more clicks. Keep the meaning, keep it factual.\n"
        f"Current title: {page['title']}\n"
        f"Top query: {query}\n"
        'Return STRICT JSON: {"title": string (<=60 chars, include the query naturally), '
        '"description": string (<=155 chars, concrete benefit, no hype)}.\n'
        "No quotes around the title, no markdown."
    )
    try:
        data = E.ai_json(prompt, max_tokens=300, temperature=0.4, label="ctr")
    except Exception:  # noqa: BLE001
        return None
    title = str(data.get("title", "")).strip().strip('"')
    desc = str(data.get("description", "")).strip().strip('"')
    if not (10 <= len(title) <= 65 and 60 <= len(desc) <= 165):
        return None
    return {"title": title, "description": desc}


def apply_title_fix(slug: str, new: dict) -> bool:
    """Replace title/description across the page's meta tags, safely."""
    path = C.BLOG / f"{slug}.html"
    if not path.exists():
        return False
    raw = path.read_text(encoding="utf-8")
    title = C.esc(new["title"])
    desc = C.esc(new["description"])
    before = raw
    raw = re.sub(r"<title>.*?</title>", f"<title>{title}</title>", raw, count=1, flags=re.S)
    for attr in ('name="description"', 'property="og:description"',
                 'name="twitter:description"'):
        raw = re.sub(rf'(<meta\s+{re.escape(attr)}\s+content=")(.*?)(")',
                     lambda m: m.group(1) + desc + m.group(3), raw, count=1, flags=re.S)
    for attr in ('property="og:title"', 'name="twitter:title"'):
        raw = re.sub(rf'(<meta\s+{re.escape(attr)}\s+content=")(.*?)(")',
                     lambda m: m.group(1) + title + m.group(3), raw, count=1, flags=re.S)
    if raw == before:
        return False
    path.write_text(raw, encoding="utf-8")
    return True


# --------------------------------------------------------------------------- #
# report
# --------------------------------------------------------------------------- #
def record(export: dict, monthly: float) -> None:
    hist = C.load_json(HISTORY, [])
    if not isinstance(hist, list):
        hist = []
    hist = [h for h in hist if h.get("at") != dt.date.today().isoformat()]
    hist.append({"at": dt.date.today().isoformat(), "monthly_clicks": monthly,
                 "impressions": export.get("totals", {}).get("impressions", 0),
                 "source": "gsc" if export.get("available") else "none"})
    C.save_json(HISTORY, hist[-60:])


def bar(current: float, goal: float, width: int = 24) -> str:
    pct = min(1.0, current / goal) if goal else 0
    fill = round(width * pct)
    return "[" + "#" * fill + "-" * (width - fill) + f"] {pct * 100:.0f}%"


def write_report(export: dict) -> Path:
    C.ensure_dirs()
    goal = int(C.CFG.get("traffic_goal_monthly", 6000))
    monthly = monthly_clicks(export)
    opp = opportunities(export) if export.get("available") else {
        "content_gaps": [], "ctr_fixes": [], "striking_distance": []}
    record(export, monthly)

    base_clicks, base_articles = baseline()
    source = "Search Console" if export.get("available") else "baseline (set in config.json)"
    lines = [f"# Traffic report — {dt.date.today().isoformat()}", "",
             f"**Goal: {goal:,} clicks/month**", "",
             f"`{bar(monthly, goal)}`  {monthly:,.0f} clicks/month ({source})", ""]
    if not export.get("available"):
        lines += [
            f"Baseline in use: **{base_clicks:,.0f} clicks/month** across "
            f"~{base_articles} articles. Add a Search Console CSV below to replace "
            "this estimate with measured clicks.", "",
            "## No Search Console data yet", "",
            "This is the one manual step, once a month (2 minutes):",
            "",
            "1. Open https://search.google.com/search-console",
            "2. Select harmony-business-intelligence.xyz -> Search results",
            "3. Date range: **Last 28 days**, then **Export -> CSV**",
            "4. Save the file into `automation/data/gsc/` (name it like `2026-12.csv`)",
            "5. Re-run `RUN_HARMONY_SEO.bat growth`",
            "",
            "Until then the pipeline optimises from keyword demand and the audit.",
        ]
    else:
        t = export["totals"]
        lines += [f"- Period: {export['period']} ({', '.join(export['files'][-2:])})",
                  f"- Clicks: {t['clicks']:,.0f} · Impressions: {t['impressions']:,.0f}",
                  f"- Gap to goal: **{max(0, goal - monthly):,.0f} clicks/month**", ""]
        hist = export.get("history", [])
        if len(hist) >= 2:
            prev, cur = hist[-2], hist[-1]
            delta = cur["clicks"] - prev["clicks"]
            lines += [f"- Previous period: {prev['clicks']:,.0f} clicks "
                      f"({'+' if delta >= 0 else ''}{delta:,.0f})", ""]
        lines += ["## Fastest levers this cycle", ""]
        lines += [f"### Pages to retitle (high impressions, low CTR) — {len(opp['ctr_fixes'])}",
                  ""]
        for r in opp["ctr_fixes"]:
            lines.append(f"- /blog/{r['slug']} · {r['impressions']:,.0f} impressions · "
                         f"CTR {r['ctr'] * 100:.1f}% · pos {r['position']:.0f} · query `{r['key']}`")
        lines += [f"", f"### Striking distance (position 4-15) — {len(opp['striking_distance'])}", ""]
        for r in opp["striking_distance"]:
            lines.append(f"- /blog/{r['slug']} · pos {r['position']:.0f} · "
                         f"{r['impressions']:,.0f} impressions · `{r['key']}`")
        lines += ["", f"### Content gaps (demand, no page) — {len(opp['content_gaps'])}", ""]
        for q in opp["content_gaps"]:
            lines.append(f"- `{q['key']}` · {q['impressions']:,.0f} impressions · "
                         f"pos {q['position']:.0f}")

    # What the goal requires, in plain arithmetic.
    per_article = (base_clicks / max(1, base_articles)) if base_clicks else 58.0
    need = max(0.0, goal - monthly)
    lines += ["", "## What 6,000/month requires", "",
              f"- Remaining gap: {need:,.0f} clicks/month",
              f"- A ranking article currently delivers ~{per_article:.0f} clicks/month, "
              f"so pure volume would need ~{need / per_article:,.0f} more",
              "- Do not rely on volume alone. Existing pages are cheaper: moving a page "
              "from position 12 to 5 commonly triples its clicks. The pipeline retitles "
              "the worst-CTR pages and expands the thinnest ones first.",
              "- Backlinks are the multiplier. Configure at least Dev.to + Mastodon "
              "(both free) with `SETUP_BACKLINKS.bat`; every article then gets 2-3 "
              "new referring pages on autopilot.",
              f"- Realistic path: 1 article/day + 3-4 expansions/week + 2-3 syndicated "
              f"links/article compounds to roughly 4x in {int(float(C.CFG.get('growth', {}).get('target_months', 3)))} "
              "months once the first 60 days of indexing are behind you.", ""]
    p = C.REPORTS / f"traffic_{dt.date.today().isoformat()}.md"
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    C.save_json(C.REPORTS / "traffic_latest.json", {
        "generated": dt.date.today().isoformat(),
        "goal_monthly": goal,
        "monthly_clicks": monthly,
        "available": export.get("available", False),
        "period": export.get("period", ""),
        "opportunities": opp,
    })
    return p


def main() -> int:
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--from-cache", action="store_true", help="do not rescan CSVs")
    args = ap.parse_args()
    export = load_export()
    p = write_report(export)
    print(f"[growth] monthly clicks ~{monthly_clicks(export):,.0f} / "
          f"{C.CFG.get('traffic_goal_monthly', 6000):,} goal -> {p}")
    if not export.get("available"):
        print(f"[growth] no GSC CSV in {GSC} - see the report for the 2-minute export step")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
