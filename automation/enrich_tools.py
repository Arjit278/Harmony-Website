#!/usr/bin/env python3
"""Add real explanatory content to the calculator pages.

All 47 calculators are the site's best backlink and long-tail assets, but each
had only ~250 words, which is thin for queries like "oee calculator". This
module appends a practical explainer (meaning, formula in words, typical
benchmark band, improvement levers) plus a short FAQ and FAQPage schema.

Idempotent: the block is wrapped in <!-- seo:enrich --> and replaced on re-run.
Uses the same free-first LLM chain as the article writer; if no provider is up
the page is simply left alone.

Run:
  python automation/enrich_tools.py --limit 3
  python automation/enrich_tools.py --limit 3 --dry-run
"""
from __future__ import annotations

import argparse
import html as htmlmod
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import seo_common as C  # noqa: E402
import seo_engine as E  # noqa: E402
import update_articles as UA  # noqa: E402

MARK = "<!-- seo:enrich -->"
FAQ_ANCHOR = '<section class="card faq">'


CORE = ("oee", "maintenance", "cost", "quality", "downtime", "scrap", "production",
        "inventory", "supply", "capacity", "cycle", "first-pass", "takt", "copq",
        "mtbf", "mttr", "changeover", "energy", "labor", "working-capital",
        "ai-roi", "automation", "token")


def candidates(limit: int) -> list[dict]:
    rows = UA.tool_registry()
    out = []
    for r in rows:
        raw = r["path"].read_text(encoding="utf-8", errors="ignore")
        if MARK in raw:
            continue
        info = C.parse_page(r["path"])
        out.append({**r, "words": info["words"], "h2": info["h2"],
                    # core manufacturing calculators first, then thinnest pages
                    "rank": (0 if any(k in r["slug"] for k in CORE) else 1, info["words"])})
    out.sort(key=lambda r: r["rank"])
    return out[:limit]


def prompt_for(row: dict) -> str:
    return (
        "You are writing supporting content for a free manufacturing calculator page on Harmony AI.\n"
        f"Calculator title: {row['title']}\n"
        f"Description: {row['description']}\n"
        f"Existing sections: {'; '.join(row['h2'][:8])}\n\n"
        "Return STRICT JSON with keys:\n"
        "  \"intro\": 60-90 words explaining what the metric is and why a plant head should care.\n"
        "  \"sections\": array of exactly 2 objects {\"h2\": string, \"html\": string}. "
        "The html is one <p> of 70-110 words plus a <ul> of 3 <li>. "
        "Section 1 explains the formula in plain words (input by input). "
        "Section 2 gives typical benchmark ranges and three practical improvement levers.\n"
        "  \"faq\": array of exactly 3 objects {\"q\": string, \"a\": string} (35-60 words each).\n\n"
        "Rules: no invented statistics - describe ranges as 'typical' or 'commonly cited'. "
        "Do not repeat the page title as an h2. No markdown, no <h2> inside html strings, "
        "no marketing hype. Plain, specific, operator-level language."
    )


def build_block(data: dict) -> str:
    intro = str(data.get("intro", "")).strip()
    sections = [s for s in data.get("sections", []) if isinstance(s, dict) and s.get("h2") and s.get("html")]
    faq = [x for x in data.get("faq", []) if isinstance(x, dict) and x.get("q") and x.get("a")][:3]
    if not intro or not sections:
        return "", []
    parts = [f"{MARK}", '<section class="card">']
    parts.append(f"<p>{intro}</p>")
    for s in sections[:2]:
        parts.append(f"<h2>{htmlmod.escape(str(s['h2']))}</h2>")
        parts.append(str(s["html"]))
    parts.append("</section>")
    if faq:
        parts.append('<section class="card"><h2>More questions</h2>')
        for x in faq:
            parts.append(f"<h3>{htmlmod.escape(str(x['q']))}</h3><p>{htmlmod.escape(str(x['a']))}</p>")
        parts.append("</section>")
    return "\n".join(parts), faq


def add_faq_schema(raw: str, faq: list[dict]) -> str:
    if '"FAQPage"' in raw:
        return raw
    ld = {"@context": "https://schema.org", "@type": "FAQPage",
          "mainEntity": [{"@type": "Question", "name": str(q["q"]),
                          "acceptedAnswer": {"@type": "Answer", "text": str(q["a"])}} for q in faq]}
    return raw.replace("</head>",
                       f'<script type="application/ld+json">\n{json.dumps(ld, ensure_ascii=False, indent=2)}\n</script>\n</head>', 1)


def enrich(row: dict, dry_run: bool = False) -> bool:
    try:
        data = E.ai_json(prompt_for(row), max_tokens=2200, temperature=0.5, label="enrich")
    except Exception as e:  # noqa: BLE001
        print(f"  /tools/{row['slug']}: skipped ({str(e)[:120]})", file=sys.stderr)
        return False
    block, faq = build_block(data)
    if not block:
        print(f"  /tools/{row['slug']}: model returned unusable JSON", file=sys.stderr)
        return False
    path: Path = row["path"]
    raw = path.read_text(encoding="utf-8")
    new = raw
    if MARK in raw:
        new = re.sub(re.escape(MARK) + r".*?(?=<section class=\"card faq\">|<p class=\"hashtags\")",
                     block + "\n", raw, count=1, flags=re.S)
    elif FAQ_ANCHOR in raw:
        new = raw.replace(FAQ_ANCHOR, block + "\n" + FAQ_ANCHOR, 1)
    else:
        new = raw.replace('<p class="hashtags">', block + '\n<p class="hashtags">', 1)
    new = add_faq_schema(new, faq)
    if new == raw:
        return False
    if not dry_run:
        path.write_text(new, encoding="utf-8")
    print(f"  /tools/{row['slug']}: +{len(block.split())} words" + (" (dry run)" if dry_run else ""))
    return True


def run(limit: int = 3, dry_run: bool = False) -> int:
    rows = candidates(limit)
    if not rows:
        print("[enrich] every calculator page already has an explainer")
        return 0
    done = sum(1 for r in rows if enrich(r, dry_run))
    print(f"[enrich] {done}/{len(rows)} calculator pages enriched")
    return done


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=3)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    run(args.limit, args.dry_run)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
