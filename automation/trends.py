#!/usr/bin/env python3
"""7-day trend tracking + weekly priority plan.

Google Trends' public RSS feed only exposes *today's* trending searches, so a
true 7-day view has to be accumulated. Every run records today's signals in
``data/trend_history.json``; the plan then scores each keyword by how many of
the last 7 days it appeared, how strong Google's autocomplete still is for it,
whether the site already covers it, how stale that page is and how weakly it is
internally linked.

Run:
  python automation/trends.py                 # record snapshot + write plan
  python automation/trends.py --report-only   # write plan from existing history
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import seo_common as C  # noqa: E402

HISTORY = C.DATA / "trend_history.json"
WINDOW_DAYS = 7

INTENT_WORDS = ("cost", "roi", "calculator", "price", "vs", "best", "guide",
                "how to", "2026", "implementation", "software", "tools", "why")

# Autocomplete returns a lot of junk that has no commercial value for this site
# ("oeep login", "oee full form", "salary", ...). Filter it before it reaches
# the plan, otherwise the writer burns tokens on terms nobody will convert on.
JUNK = re.compile(
    r"\b(login|log in|signin|sign in|signup|sign up|full form|kya|hota|hai|"
    r"salary|salaries|jobs?|vacanc\w*|download|apk|pdf|wiki\w*|wikipedia|"
    r"interview|questions?|exam\w*|results?|syllabus|admit card|"
    r"whatsapp|instagram|facebook|youtube|cricket|movie|song|"
    r"near me|course|courses|college|university|admission|"
    r"upsc|ias|gate|neet|training|expo|conclave|summit|conference|webinar|event|"
    r"outlet|house|generator|magazine|portal|show|shop|store)\b", re.I)

# Relevance weighting for autocomplete terms. A term must score >= 2 to be
# planned, which keeps "oee formula" and drops "factory outlet" / "production house".
STRONG = {"oee", "maintenance", "quality", "supply", "downtime", "scrap", "defect",
          "yield", "predictive", "inventory", "erp", "mes", "tpm", "fmea", "lean",
          "kaizen", "copq", "takt", "mtbf", "mttr", "changeover", "throughput", "otif"}
WEAK = {"factory", "production", "manufacturing", "industry", "industrial", "plant",
        "machine", "equipment", "automation", "robotics", "warehouse", "logistics"}
INTENT = {"ai", "artificial", "intelligence", "analytics", "data", "software", "agent",
          "agentic", "digital", "twin", "copilot", "llm", "platform", "optimization",
          "optimisation", "roi", "cost", "calculator", "bi", "dashboard", "tools"}


SHORT_OK = {"ai", "bi", "erp", "mes", "oee", "roi", "tpm", "iot", "llm", "iiot",
            "coo", "cfo", "ceo", "sap", "tqm", "spc", "cmms", "plm", "otif", "mtbf",
            "mttr", "fmea", "copq", "sme", "msme", "b2b", "b2c", "kpi", "kpis"}
GENERIC = {"artificial intelligence", "manufacturing", "factory", "production",
           "automation", "industry 4.0", "industry 4", "erp", "ai", "business",
           "machine learning", "digital twin", "business intelligence"}
# A term only reaches the plan when it reads like a content brief, not a brand,
# place or exam name ("erp ramanujan" and "factory outlet" must not pass).
SHAPE = {"formula", "calculation", "calculator", "meaning", "definition", "benefits",
         "benefit", "examples", "example", "vs", "difference", "cost", "costs", "roi",
         "price", "software", "tools", "tool", "platform", "system", "solution",
         "solutions", "best", "guide", "how", "what", "why", "implementation",
         "metrics", "kpi", "kpis", "benchmark", "benchmarks", "tips", "strategy",
         "trends", "2026", "2027", "case", "study", "checklist", "template",
         "framework", "optimization", "optimisation", "reduction", "improvement",
         "analysis", "analytics", "dashboard", "training", "process", "planning"}


def acceptable(term: str, seeds: list[str]) -> bool:
    """Keep only terms that read like a content brief for this site."""
    if len(term) < 4 or len(term.split()) > 9:
        return False
    if term.strip() in GENERIC or JUNK.search(term):
        return False
    if not any(re.search(rf"\b{re.escape(s)}\b", term) for s in seeds):
        return False
    toks = re.findall(r"[a-z0-9]+", term)
    if any(len(t) <= 3 and t not in SHORT_OK for t in toks):
        return False
    tset = set(toks)
    if not (tset & (STRONG | WEAK)):
        return False
    return bool(tset & SHAPE)


# --------------------------------------------------------------------------- #
# signal collection
# --------------------------------------------------------------------------- #
SUGGEST_CACHE = C.DATA / "suggest_cache.json"
_SUGGEST: dict | None = None


def google_suggest(q: str, geo: str = "IN") -> list[str]:
    """Public autocomplete endpoint (no key), cached for the day.

    Without the cache every plan run spent minutes on one HTTP call per
    unmatched keyword. The cache makes a daily run finish in seconds.
    """
    global _SUGGEST
    if _SUGGEST is None:
        _SUGGEST = C.load_json(SUGGEST_CACHE, {})
        if not isinstance(_SUGGEST, dict):
            _SUGGEST = {}
    key = f"{geo.lower()}:{q.lower()}"
    today = dt.date.today().isoformat()
    hit = _SUGGEST.get(key)
    if isinstance(hit, dict) and hit.get("date") == today:
        return hit.get("s", [])
    url = ("https://suggestqueries.google.com/complete/search?client=firefox"
           f"&hl=en&gl={geo.lower()}&q={urllib.parse.quote(q)}")
    code, body = C.http_get(url, timeout=8)
    out: list[str] = []
    if code == 200:
        try:
            data = json.loads(body)
            out = [s for s in data[1] if isinstance(s, str)][:12]
        except Exception:  # noqa: BLE001
            out = []
    _SUGGEST[key] = {"date": today, "s": out}
    C.save_json(SUGGEST_CACHE, _SUGGEST)
    return out


def trending_now(geo: str) -> list[str]:
    """Today's trending search titles from Google Trends RSS."""
    import xml.etree.ElementTree as ET
    code, body = C.http_get(f"https://trends.google.com/trending/rss?geo={geo}", timeout=20)
    if code != 200 or not body:
        return []
    try:
        root = ET.fromstring(body.encode("utf-8", "ignore"))
        return [t.text.strip() for t in root.iter("title") if t.text][1:]
    except Exception:  # noqa: BLE001
        return []


def load_history() -> dict:
    h = C.load_json(HISTORY, {})
    return h if isinstance(h, dict) else {}


def record_snapshot(geo: str) -> dict:
    """Merge today's trending + autocomplete signals into the history file."""
    hist = load_history()
    terms = hist.setdefault("terms", {})
    today = dt.date.today().isoformat()

    observed: set[str] = set()
    seeds = list(dict.fromkeys(C.CFG.get("trend_seed_terms", []) +
                               [k.split()[0] for k in C.CFG.get("keywords", [])]))
    seed_list = [s.lower() for s in seeds]
    for s in seeds[:14]:
        observed.update(x.lower() for x in google_suggest(s, geo))
    observed.update(t.lower() for t in trending_now(geo))

    for term in observed:
        term = re.sub(r"\s+", " ", term.strip())[:120]
        if not acceptable(term, seed_list):
            continue
        days = set(terms.get(term, []))
        days.add(today)
        terms[term] = sorted(days)

    # prune anything older than 60 days so the file stays small
    cutoff = (dt.date.today() - dt.timedelta(days=60)).isoformat()
    for term in list(terms):
        terms[term] = [d for d in terms[term] if d >= cutoff]
        if not terms[term]:
            del terms[term]

    hist["updated"] = today
    hist["terms"] = terms
    C.save_json(HISTORY, hist)
    return hist


def recent_terms(hist: dict, days: int = WINDOW_DAYS) -> dict[str, int]:
    """term -> number of distinct days seen inside the window."""
    cutoff = (dt.date.today() - dt.timedelta(days=days - 1)).isoformat()
    out = {}
    for term, dates in hist.get("terms", {}).items():
        n = len([d for d in dates if d >= cutoff])
        if n:
            out[term] = n
    return out


# --------------------------------------------------------------------------- #
# inventory + link graph
# --------------------------------------------------------------------------- #
def inventory() -> list[dict]:
    rows = []
    for p in sorted(C.BLOG.glob("*.html")):
        if p.name in ("index.html",):
            continue
        info = C.parse_page(p)
        if not info["h1"]:
            continue
        slug = p.stem
        mtime = dt.date.fromtimestamp(p.stat().st_mtime)
        rows.append({
            "slug": slug,
            "url": f"{C.SITE}/blog/{slug}",
            "title": info["title"],
            "description": info["description"],
            "keywords": info["keywords"],
            "h2": info["h2"],
            "words": info["words"],
            "age_days": (dt.date.today() - mtime).days,
            "mtime": mtime.isoformat(),
            "tokens": set(re.findall(r"[a-z0-9]+", " ".join(
                [slug.replace("-", " "), info["title"], " ".join(info["keywords"])]).lower())),
        })
    return rows


def inbound_links() -> dict[str, int]:
    """Inbound internal link count per published URL (page paths, not anchors)."""
    counts: dict[str, int] = {}
    for p in C.all_pages():
        info = C.parse_page(p)
        for href in info["hrefs"]:
            tgt = C.internal_target(href, p)
            if tgt is None:
                continue
            if tgt == p:            # self link does not count
                continue
            key = tgt.relative_to(C.PUBLIC).as_posix()
            counts[key] = counts.get(key, 0) + 1
    return counts


def inbound_for(slug: str, inbound: dict) -> int:
    return inbound.get(f"blog/{slug}.html", 0)


# --------------------------------------------------------------------------- #
# scoring
# --------------------------------------------------------------------------- #
STOP = {"in", "for", "the", "a", "an", "of", "and", "to", "with", "your", "how",
        "what", "why", "is", "are", "on", "vs", "best", "2026", "business", "ai"}


def meaningful(tokens: set[str]) -> set[str]:
    return {t for t in tokens if t not in STOP and len(t) > 2}


def best_match(keyword: str, rows: list[dict]) -> dict | None:
    kt = meaningful(set(re.findall(r"[a-z0-9]+", keyword.lower())))
    if not kt:
        return None
    best, best_score = None, 0.0
    for r in rows:
        rt = meaningful(r["tokens"])
        if not rt:
            continue
        overlap = len(kt & rt) / len(kt)
        if overlap > best_score:
            best, best_score = r, overlap
    return best if best_score >= 0.6 else None


def priority_weight(keyword: str) -> float:
    """Config-driven weight; falls back to a neutral 8."""
    weights = C.CFG.get("priority_keywords", {})
    kl = keyword.lower()
    for k, w in weights.items():
        if k.lower() in kl:
            return float(w)
    return 8.0


def has_intent(keyword: str) -> bool:
    kl = keyword.lower()
    return any(w in kl for w in INTENT_WORDS)


def cluster_of(keyword: str) -> str:
    """Group near-duplicate keywords ('oee formula' / 'oee calculation')."""
    toks = [t for t in re.findall(r"[a-z0-9]+", keyword.lower()) if t not in STOP]
    if not toks:
        return keyword.lower()
    if toks[0] in ("ai", "best", "free", "what", "how", "the"):
        return " ".join(toks[:2])
    return toks[0]


def build_plan(hist: dict, live: bool = True) -> dict:
    rows = inventory()
    inbound = inbound_links()
    recent = recent_terms(hist)
    keywords: list[str] = []

    # 1) config keywords first (curated commercial terms)
    keywords += C.CFG.get("keywords", [])
    # 2) autocomplete terms that survived into the 7-day window
    keywords += [t for t, n in sorted(recent.items(), key=lambda x: -x[1]) if n >= 2]
    # 3) trending searches that match a seed term
    seeds = [s.lower() for s in C.CFG.get("trend_seed_terms", [])]
    for t in recent:
        if any(s in t for s in seeds) and t not in keywords:
            keywords.append(t)

    seen_kw = set()
    items = []
    for kw in keywords:
        kw = re.sub(r"\s+", " ", kw.strip())
        if not kw or kw.lower() in seen_kw:
            continue
        seen_kw.add(kw.lower())

        trend_days = recent.get(kw.lower(), 0)
        match = best_match(kw, rows)
        kw_tokens = meaningful(set(re.findall(r"[a-z0-9]+", kw.lower())))
        sugg = 0
        if not match and live:
            sugg = min(6, len(google_suggest(kw)))  # still-searched even if no page

        score = priority_weight(kw)                    # 0-25
        score += min(28, trend_days * 4)               # 0-28 persistence
        score += min(7, sugg)                          # 0-7 live demand
        score += 10 if has_intent(kw) else 0           # 0-10
        reasons = [f"priority {priority_weight(kw):.0f}"]
        if trend_days:
            reasons.append(f"seen {trend_days}/7 days")
        if has_intent(kw):
            reasons.append("commercial intent")

        if match is None:
            score += 25
            reasons.append("no page yet")
            action = "new"
        else:
            inb = inbound_for(match["slug"], inbound)
            if match["age_days"] >= 120:
                score += 15
                reasons.append(f"stale ({match['age_days']}d)")
            elif match["age_days"] >= 60:
                score += 10
                reasons.append(f"aging ({match['age_days']}d)")
            if inb < 2:
                score += 10
                reasons.append(f"only {inb} internal links")
            if match["words"] < 900:
                score += 5
                reasons.append(f"thin ({match['words']} words)")
            action = "refresh"

        score = min(100, round(score, 1))
        items.append({
            "keyword": kw,
            "score": score,
            "action": action,
            "trend_days": trend_days,
            "existing": match["slug"] if match else None,
            "existing_url": match["url"] if match else None,
            "age_days": match["age_days"] if match else None,
            "inbound": inbound_for(match["slug"], inbound) if match else 0,
            "words": match["words"] if match else 0,
            "tokens": sorted(kw_tokens),
            "reasons": reasons,
        })

    items.sort(key=lambda x: -x["score"])
    for it in items:
        if it["action"] == "refresh" and it["score"] < 30:
            it["action"] = "skip"
        if it["action"] == "new" and it["score"] < 40:
            it["action"] = "watch"

    # One row per page: several keywords can point at the same article.
    seen_pages: set[str] = set()
    refresh: list[dict] = []
    for it in items:
        if it["action"] != "refresh" or it["existing"] in seen_pages:
            continue
        seen_pages.add(it["existing"])
        refresh.append(it)

    # One row per topic cluster: do not plan three near-identical OEE posts.
    seen_clusters: set[str] = set()
    fresh_ideas: list[dict] = []
    for it in items:
        if it["action"] != "new":
            continue
        cl = cluster_of(it["keyword"])
        if cl in seen_clusters:
            continue
        seen_clusters.add(cl)
        fresh_ideas.append(it)

    plan = {
        "generated": dt.date.today().isoformat(),
        "window_days": WINDOW_DAYS,
        "articles": len(rows),
        "new": fresh_ideas[:12],
        "refresh": refresh[:12],
        "watch": [i for i in items if i["action"] == "watch"][:10],
        "orphans": sorted(
            [r["slug"] for r in rows if inbound_for(r["slug"], inbound) == 0]),
        "low_links": sorted(
            [r["slug"] for r in rows if inbound_for(r["slug"], inbound) < 2]),
        "hashtags": pick_hashtags(items),
    }
    return plan


def pick_hashtags(items: list[dict]) -> list[str]:
    """Brand tag + cluster tags + tags derived from this week's top keywords."""
    tags = ["#HarmonyAI"]
    mapping = {
        "maintenance": "#PredictiveMaintenance",
        "quality": "#AIQualityControl",
        "supply": "#SupplyChainAI",
        "cost": "#ManufacturingCostReduction",
        "oee": "#OEE",
        "agent": "#AgenticAI",
        "digital twin": "#DigitalTwin",
        "industry 4": "#Industry40",
        "industry 5": "#Industry50",
        "safety": "#IndustrialSafety",
        "energy": "#EnergyEfficiency",
        "chatgpt": "#ChatGPT",
        "gemini": "#Gemini",
        "claude": "#ClaudeAI",
        "tools": "#AITools",
        "roi": "#AIROI",
        "six sigma": "#LeanSixSigma",
        "erp": "#ERP",
        "sme": "#MSME",
    }
    for it in items[:10]:
        kl = it["keyword"].lower()
        for k, tag in mapping.items():
            if k in kl and tag not in tags:
                tags.append(tag)
    for tag in C.CFG.get("hashtags", []):
        if len(tags) >= 10:
            break
        if tag not in tags:
            tags.append(tag)
    return tags[:10]


# --------------------------------------------------------------------------- #
# output
# --------------------------------------------------------------------------- #
def write_plan(plan: dict) -> Path:
    C.ensure_dirs()
    path = C.REPORTS / f"plan_{plan['generated']}.md"
    C.save_json(C.REPORTS / "plan_latest.json", plan)
    lines = [
        f"# Weekly SEO priority plan — {plan['generated']}",
        "",
        f"Window: last {plan['window_days']} days · published articles: {plan['articles']}",
        "",
        "## Write new (highest opportunity)",
        "",
        "| Score | Keyword | Trend | Why |",
        "|------:|---------|-------|-----|",
    ]
    for it in plan["new"]:
        lines.append(f"| {it['score']:.0f} | {it['keyword']} | {it['trend_days']}/7 | "
                     f"{'; '.join(it['reasons'])} |")
    lines += ["", "## Refresh existing", "",
              "| Score | Page | Age | Inbound | Why |",
              "|------:|------|----:|--------:|-----|"]
    for it in plan["refresh"]:
        lines.append(f"| {it['score']:.0f} | /blog/{it['existing']} | {it['age_days']}d | "
                     f"{it['inbound']} | {'; '.join(it['reasons'])} |")
    if plan["watch"]:
        lines += ["", "## Watch list", ""]
        lines += [f"- {it['keyword']} (score {it['score']:.0f})" for it in plan["watch"]]
    if plan["orphans"]:
        lines += ["", "## Orphan articles (no internal links pointing in)", ""]
        lines += [f"- /blog/{s}" for s in plan["orphans"]]
    lines += ["", "## Hashtags for this cycle", "",
              " ".join(plan["hashtags"]), ""]
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--report-only", action="store_true",
                    help="do not fetch new signals; score existing history")
    ap.add_argument("--geo", default=C.CFG.get("region", "IN"))
    args = ap.parse_args()

    C.ensure_dirs()
    hist = load_history() if args.report_only else record_snapshot(args.geo)
    plan = build_plan(hist)
    path = write_plan(plan)
    print(f"[trends] {len(plan['new'])} new, {len(plan['refresh'])} refresh, "
          f"{len(plan['orphans'])} orphans -> {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
