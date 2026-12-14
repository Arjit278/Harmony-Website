#!/usr/bin/env python3
"""Refresh existing pages using the weekly priority plan.

Every operation is idempotent and safe to re-run:

* trim over-long <title>/<meta description> by dropping redundant brand suffix
* add/refresh "Updated <date>" on articles and bump JSON-LD dateModified
* repair internal linking - each article gets a "Free tools" block, each tool
  page gets related-tool + glossary + article links (the tools hub only linked
  4 of 48 calculators before this)
* rebuild the "Related reading" list from real keyword overlap
* optionally (--ai) append one trend-driven section + FAQ written by the LLM
  chain in seo_engine

Run:
  python automation/update_articles.py --dry-run
  python automation/update_articles.py --limit 6
  python automation/update_articles.py --limit 2 --ai
"""
from __future__ import annotations

import argparse
import datetime as dt
import html as htmlmod
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import seo_common as C  # noqa: E402

BRANDISH = {"harmony ai", "harmony business ai", "harmony", "harmony systems",
            "harmony systems worldwide", "manufacturing ai", "business ai"}
TOOLS_MARK = "<!-- seo:tools -->"
TREND_MARK = "<!-- seo:trend -->"
STOP = {"the", "and", "for", "with", "that", "this", "from", "your", "into",
        "how", "what", "why", "are", "you", "can", "not", "but", "its", "our"}


def today_long() -> str:
    return dt.date.today().strftime("%d %B %Y")


def tokens(text: str) -> set[str]:
    return {t for t in re.findall(r"[a-z0-9]+", text.lower())
            if len(t) > 2 and t not in STOP}


# --------------------------------------------------------------------------- #
# title / description
# --------------------------------------------------------------------------- #
def trim_title(title: str, limit: int = 65) -> str:
    """Drop redundant trailing brand segments from an over-long title."""
    if len(title) <= limit:
        return title
    parts = [p.strip() for p in title.split(" | ")]
    while len(" | ".join(parts)) > limit and len(parts) > 1 \
            and parts[-1].lower() in BRANDISH:
        parts.pop()
    out = " | ".join(parts)
    return out if len(out) >= 25 else title


def trim_desc(desc: str, limit: int = 160) -> str:
    if len(desc) <= limit:
        return desc
    cut = desc[:limit]
    for sep in (". ", " — ", ", "):
        pos = cut.rfind(sep)
        if pos > limit * 0.8:
            out = cut[:pos + 1] if sep == ". " else cut[:pos]
            out = out.strip().rstrip(",;:—- ")
            return out if out.endswith((".", "!", "?")) else out + "."
    out = cut.rsplit(" ", 1)[0].rstrip(" ,;:—-")
    # do not end on a dangling connector
    words = out.split()
    while words and words[-1].lower() in ("and", "or", "the", "a", "an", "to", "of",
                                          "with", "for", "when", "how", "in", "on",
                                          "that", "which", "but", "as", "by"):
        words.pop()
    out = " ".join(words).rstrip(" ,;:—-")
    return out + "." if out and out[-1] not in ".!?" else out


def _sub_tag(raw: str, pattern: str, new_value: str, group: int = 1) -> str:
    safe = htmlmod.escape(new_value, quote=True)
    return re.sub(pattern, lambda m: m.group(0)[:m.start(group) - m.start(0)] + safe
                  + m.group(0)[m.end(group) - m.start(0):], raw, count=1, flags=re.S | re.I)


def apply_title_desc(raw: str, old_title: str, old_desc: str) -> tuple[str, list[str]]:
    notes = []
    new_title = trim_title(old_title)
    new_desc = trim_desc(old_desc)
    if new_title != old_title:
        raw = _sub_tag(raw, r"<title>(.*?)</title>", new_title)
        raw = _sub_tag(raw, r'(<meta\s+property="og:title"\s+content=")(.*?)(")', new_title, group=2)
        raw = _sub_tag(raw, r'(<meta\s+name="twitter:title"\s+content=")(.*?)(")', new_title, group=2)
        notes.append(f"title {len(old_title)}->{len(new_title)} chars")
    if new_desc != old_desc:
        raw = _sub_tag(raw, r'(<meta\s+name="description"\s+content=")(.*?)(")', new_desc, group=2)
        raw = _sub_tag(raw, r'(<meta\s+property="og:description"\s+content=")(.*?)(")', new_desc, group=2)
        raw = _sub_tag(raw, r'(<meta\s+name="twitter:description"\s+content=")(.*?)(")', new_desc, group=2)
        notes.append(f"description {len(old_desc)}->{len(new_desc)} chars")
    return raw, notes


# --------------------------------------------------------------------------- #
# inventory
# --------------------------------------------------------------------------- #
def article_registry() -> list[dict]:
    rows = []
    for p in sorted(C.BLOG.glob("*.html")):
        if p.name == "index.html":
            continue
        info = C.parse_page(p)
        if not info["h1"]:
            continue
        rows.append({
            "slug": p.stem, "path": p, "title": info["title"],
            "description": info["description"],
            "tokens": tokens(f"{p.stem.replace('-', ' ')} {info['title']} {' '.join(info['keywords'])}"),
        })
    return rows


def tool_registry() -> list[dict]:
    rows = []
    for p in sorted(C.TOOLS.glob("*.html")):
        if p.name == "index.html":
            continue
        info = C.parse_page(p)
        if not info["h1"]:
            continue
        rows.append({
            "slug": p.stem, "path": p, "title": info["title"],
            "description": info["description"],
            "tokens": tokens(f"{p.stem.replace('-', ' ')} {info['title']} {info['description']}"),
        })
    return rows


def glossary_registry() -> list[dict]:
    rows = []
    if not C.GLOSSARY.exists():
        return rows
    for p in sorted(C.GLOSSARY.glob("*.html")):
        if p.name == "index.html":
            continue
        info = C.parse_page(p)
        if not info["h1"]:
            continue
        rows.append({
            "slug": p.stem, "path": p,
            "title": info["title"] or p.stem.replace("-", " ").title(),
            "tokens": tokens(f"{p.stem.replace('-', ' ')} {info['title']} {info['description']}"),
        })
    return rows


def closest(seed: set[str], rows: list[dict], k: int = 4, exclude: str = "") -> list[dict]:
    scored = []
    for r in rows:
        if r["slug"] == exclude:
            continue
        inter = len(seed & r["tokens"])
        if not inter:
            continue
        score = inter / max(1, len(seed) ** 0.5)
        scored.append((score, r))
    scored.sort(key=lambda x: -x[0])
    return [r for _, r in scored[:k]]


# --------------------------------------------------------------------------- #
# blocks
# --------------------------------------------------------------------------- #
def tools_block(tool_rows: list[dict], glossary: list[dict], articles: list[dict],
                seed: set[str], heading: str = "Related free tools",
                exclude_article: str = "", exclude_tool: str = "") -> str:
    picks = closest(seed, tool_rows, 5, exclude=exclude_tool)[:4]
    if not picks:
        return ""
    items = "\n".join(
        f'<li><a href="/tools/{t["slug"]}">{htmlmod.escape(t["title"].split(" | ")[0])}</a></li>'
        for t in picks)
    extra = ""
    gl = closest(seed, glossary, 1)
    ar = closest(seed, articles, 3, exclude=exclude_article)
    if gl:
        extra += (f' Related concept: <a href="/tools/glossary/{gl[0]["slug"]}">'
                  f'{htmlmod.escape(gl[0]["title"].split(" | ")[0])}</a>.')
    if ar:
        extra += (f' Read next: <a href="/blog/{ar[0]["slug"]}">'
                  f'{htmlmod.escape(ar[0]["title"].split(" | ")[0])}</a>.')
    return (f'\n{TOOLS_MARK}\n<section class="card related-tools" style="margin-top:28px;">'
            f'<h2>{heading}</h2>\n<ul>\n{items}\n</ul>\n<p>{extra.strip()}</p>\n</section>\n')


def related_block(rows: list[dict], seed: set[str], exclude: str) -> str:
    picks = closest(seed, rows, 6, exclude=exclude)[:3]
    if not picks:
        return ""
    items = "\n".join(
        f'<li><a href="/blog/{r["slug"]}">{htmlmod.escape(r["title"].split(" | ")[0])}</a></li>'
        for r in picks)
    return ("<section class=\"related\">\n<strong>Related reading</strong>\n"
            f"<ul>\n{items}\n</ul>\n</section>")


# --------------------------------------------------------------------------- #
# article refresh
# --------------------------------------------------------------------------- #
META_RE = re.compile(r'(<p class="meta">)(.*?)(</p>)', re.S)
RELATED_RE = re.compile(r'<section class="related">.*?</section>', re.S)


def refresh_article(row: dict, articles: list[dict], tools: list[dict],
                    glossary: list[dict], use_ai: bool = False,
                    keyword: str = "", dry_run: bool = False) -> list[str]:
    path: Path = row["path"]
    original = path.read_text(encoding="utf-8")
    raw = original
    notes: list[str] = []
    seed = tokens(f"{row['slug'].replace('-', ' ')} {row['title']}")

    new, n = apply_title_desc(raw, row["title"], row["description"])
    if new != raw:
        raw, notes = new, notes + n

    if '<meta name="robots"' not in raw:
        raw = raw.replace("</title>", '</title>\n<meta name="robots" content="index, follow, max-image-preview:large">', 1)
        notes.append("added robots meta")

    # freshness
    new = raw
    if '"dateModified"' in new:
        new = re.sub(r'"dateModified"\s*:\s*"[^"]*"',
                     f'"dateModified": "{dt.date.today().isoformat()}"', new, count=1)
    m = META_RE.search(new)
    if m:
        body = re.sub(r'\s*&middot;\s*Updated\s+\d{1,2}\s+\w+\s+\d{4}', "", m.group(2)).rstrip()
        body += f" &middot; Updated {today_long()}"
        new = new[:m.start(2)] + body + new[m.end(2):]
    if new != raw:
        notes.append("freshness date")
        raw = new

    # internal links: related tools block (idempotent)
    block = tools_block(tools, glossary, articles, seed, exclude_article=row["slug"])
    if block:
        new = raw
        if TOOLS_MARK in raw:
            new = re.sub(re.escape(TOOLS_MARK) + r".*?</section>\n?", block, raw, flags=re.S)
        else:
            anchor = '<section class="hashtags"'
            if anchor in raw:
                new = raw.replace(anchor, block + anchor, 1)
            elif '<section class="related">' in raw:
                new = raw.replace('<section class="related">', block + '<section class="related">', 1)
            else:
                new = raw.replace("</article>", block + "</article>", 1)
        if new != raw:
            notes.append("related-tools block")
            raw = new

    # related reading rebuilt from real overlap
    new_rel = related_block(articles, seed, row["slug"])
    if new_rel and RELATED_RE.search(raw):
        old = RELATED_RE.search(raw).group(0)
        if old != new_rel:
            raw = raw.replace(old, new_rel, 1)
            notes.append("related reading refreshed")

    if use_ai and keyword and TREND_MARK not in raw:
        sec = ai_trend_section(keyword, row["title"], raw)
        if sec:
            raw = inject_section(raw, sec["block"], sec.get("faq"))
            notes.append(f"AI trend section: {sec['heading'][:50]}")

    if dry_run or raw == original:
        return notes if raw != original else []
    path.write_text(raw, encoding="utf-8")
    return notes


def inject_section(raw: str, block: str, faq: list[dict] | None = None) -> str:
    anchor = '<section class="hashtags"'
    if anchor in raw:
        raw = raw.replace(anchor, block + "\n" + anchor, 1)
    elif '<section class="related">' in raw:
        raw = raw.replace('<section class="related">', block + "\n" + '<section class="related">', 1)
    else:
        raw = raw.replace("</article>", block + "\n</article>", 1)
    if faq:
        ld = {
            "@context": "https://schema.org", "@type": "FAQPage",
            "mainEntity": [{"@type": "Question", "name": q["q"],
                            "acceptedAnswer": {"@type": "Answer", "text": q["a"]}} for q in faq],
        }
        raw = raw.replace("</head>", f'<script type="application/ld+json">\n'
                                     f'{json.dumps(ld, ensure_ascii=False, indent=2)}\n</script>\n</head>', 1)
    return raw


def ai_trend_section(keyword: str, title: str, existing: str) -> dict | None:
    import seo_engine as E
    h2s = re.findall(r"<h2[^>]*>(.*?)</h2>", existing, re.S)
    prompt = (
        "You are updating an existing B2B manufacturing-analytics article for Harmony AI.\n"
        f"Article title: {title}\nArticle existing sections: {'; '.join(h.strip() for h in h2s[:12])}\n"
        f"New search trend to cover this week: {keyword}\n"
        "Return STRICT JSON: {\"heading\": string (<=70 chars), "
        "\"html\": string (HTML with one <p> and a <ul> of 3-4 <li>, 180-260 words total), "
        "\"faq\": [{\"q\": \"...\", \"a\": \"...\"}] with exactly 2 items}.\n"
        "Rules: do not repeat existing sections, do not invent statistics, no markdown, no <h2> inside html."
    )
    try:
        data = E.ai_json(prompt, max_tokens=1600, temperature=0.5, label="refresh")
    except Exception as e:  # noqa: BLE001
        print(f"[refresh] AI section skipped ({str(e)[:160]})", file=sys.stderr)
        return None
    heading = str(data.get("heading", "")).strip()[:90]
    body = str(data.get("html", "")).strip()
    if not heading or "<p" not in body:
        return None
    faq = [x for x in data.get("faq", []) if isinstance(x, dict) and x.get("q") and x.get("a")][:2]
    block = (f"{TREND_MARK}\n<h2>{htmlmod.escape(heading)}</h2>\n{body}\n"
             f"<p class=\"meta\">Updated {today_long()} to reflect this week&rsquo;s search trends.</p>")
    return {"heading": heading, "block": block, "faq": faq}


# --------------------------------------------------------------------------- #
# thin-page expansion
# --------------------------------------------------------------------------- #
EXPAND_MARK = "<!-- seo:expanded -->"


def expansion_plan(keyword: str, title: str, existing: str) -> dict | None:
    """LLM writes 2-4 new sections + FAQ for a thin article."""
    import seo_engine as E
    h2s = [re.sub(r"<[^>]+>", "", h) for h in re.findall(r"<h2[^>]*>(.*?)</h2>", existing, re.S)]
    words = C.words(existing)
    prompt = (
        "You are expanding a thin B2B manufacturing-analytics article for Harmony AI "
        "so it can rank on Google.\n"
        f"Title: {title}\nCurrent word count: {words}\n"
        f"Existing sections: {'; '.join(h.strip() for h in h2s[:12]) or 'none'}\n"
        f"Primary keyword: {keyword or title}\n"
        "Add ONLY genuinely new substance: concrete steps, metrics, trade-offs, "
        "and worked examples a plant head or CFO would use. Do not repeat existing "
        "sections, do not invent statistics or client names.\n"
        'Return STRICT JSON: {"sections": [{"heading": string (<=70 chars), '
        '"html": string (one <p> + optional <ul> with 3-5 <li>)}], '
        '"faq": [{"q": string, "a": string}] with exactly 3 items}.\n'
        "3 sections, 150-220 words each. No markdown, no <h2> inside html."
    )
    try:
        data = E.ai_json(prompt, max_tokens=3000, temperature=0.5, label="expand")
    except Exception as e:  # noqa: BLE001
        print(f"[expand] skipped ({str(e)[:160]})", file=sys.stderr)
        return None
    sections = []
    for s in data.get("sections", [])[:4]:
        if not isinstance(s, dict):
            continue
        head = str(s.get("heading", "")).strip()
        body = str(s.get("html", "")).strip()
        if head and "<p" in body:
            sections.append({"heading": head[:100], "html": body})
    faq = [x for x in data.get("faq", [])
           if isinstance(x, dict) and x.get("q") and x.get("a")][:3]
    if not sections:
        return None
    return {"sections": sections, "faq": faq}


def expand_article(row: dict, keyword: str = "", dry_run: bool = False) -> list[str]:
    """Append new sections to a thin article once, idempotently."""
    path: Path = row["path"]
    raw = path.read_text(encoding="utf-8")
    # Up to two passes: a 200-word page needs both to clear 900 words.
    if raw.count(EXPAND_MARK) >= 2:
        return []
    if C.words(raw) >= int((C.CFG.get("quality", {}) or {}).get("warn_words", 900)):
        return []
    plan = expansion_plan(keyword, row["title"], raw)
    if not plan:
        return []
    blocks = "\n".join(
        f"<h2>{htmlmod.escape(s['heading'])}</h2>\n{s['html']}" for s in plan["sections"])
    block = (f"\n{EXPAND_MARK}\n{blocks}\n"
             f"<p class=\"meta\">Expanded {today_long()} with practical guidance.</p>\n")
    new = inject_section(raw, block, plan["faq"])
    if '"dateModified"' in new:
        new = re.sub(r'"dateModified"\s*:\s*"[^"]*"',
                     f'"dateModified": "{dt.date.today().isoformat()}"', new, count=1)
    if dry_run:
        return [f"would expand by {len(plan['sections'])} sections"]
    path.write_text(new, encoding="utf-8")
    return [f"expanded by {len(plan['sections'])} sections + FAQ"]


# --------------------------------------------------------------------------- #
# tool page refresh
# --------------------------------------------------------------------------- #
def refresh_tool(row: dict, tools: list[dict], glossary: list[dict],
                 articles: list[dict], dry_run: bool = False) -> list[str]:
    path: Path = row["path"]
    original = path.read_text(encoding="utf-8")
    raw = original
    notes: list[str] = []
    seed = tokens(f"{row['slug'].replace('-', ' ')} {row['title']} {row['description']}")

    new, n = apply_title_desc(raw, row["title"], row["description"])
    if new != raw:
        raw, notes = new, notes + n

    block = tools_block(tools, glossary, articles, seed,
                        heading="Related calculators and guides", exclude_tool=row["slug"])
    if block:
        new = raw
        if TOOLS_MARK in raw:
            new = re.sub(re.escape(TOOLS_MARK) + r".*?</section>\n?", block, raw, flags=re.S)
        else:
            matches = list(re.finditer(r"</div>\s*\n\s*<footer>", raw))
            if matches:
                pos = matches[-1].start()
                new = raw[:pos] + block + raw[pos:]
            else:
                new = raw.replace("<footer>", block + "<footer>", 1)
        if new != raw:
            notes.append("related tools/glossary/article links")
            raw = new

    if dry_run or raw == original:
        return notes if raw != original else []
    path.write_text(raw, encoding="utf-8")
    return notes


# --------------------------------------------------------------------------- #
# main
# --------------------------------------------------------------------------- #
def run_refresh(limit: int = 6, tools: int = 0, use_ai: bool = False,
                only: set[str] | None = None, dry_run: bool = False,
                plan_path: Path | None = None, expand: int = 0,
                refresh_tools: bool = True) -> int:
    """Refresh up to ``limit`` articles plus tool pages. Returns pages changed."""
    articles = article_registry()
    tool_rows_all = tool_registry()
    glossary = glossary_registry()
    print(f"[refresh] {len(articles)} articles, {len(tool_rows_all)} tools, "
          f"{len(glossary)} glossary terms")

    # Bulk metadata pass: trims every over-long title/description on the site,
    # not only the handful selected by the plan. This is what removes most of
    # the audit's 80+ title/description warnings in one run.
    changed_total = 0
    meta_fixed = 0
    for row in articles + tool_rows_all:
        raw = row["path"].read_text(encoding="utf-8")
        new, notes = apply_title_desc(raw, row["title"], row["description"])
        if new != raw:
            meta_fixed += 1
            if not dry_run:
                row["path"].write_text(new, encoding="utf-8")
    if meta_fixed:
        print(f"[refresh] metadata trimmed on {meta_fixed} pages"
              + (" (dry run)" if dry_run else ""))
        changed_total += meta_fixed if not dry_run else 0

    plan = C.load_json(plan_path or (C.REPORTS / "plan_latest.json"), {})
    refresh_targets = list(plan.get("refresh", []))
    orphan_set = set(plan.get("orphans", []))
    for r in articles:
        if r["slug"] in orphan_set:
            refresh_targets.append({"existing": r["slug"], "keyword": "", "score": 0})

    done: set[str] = set()
    for t in refresh_targets:
        slug = t.get("existing")
        if not slug or slug in done:
            continue
        if only and slug not in only:
            continue
        if len(done) >= limit:
            break
        row = next((r for r in articles if r["slug"] == slug), None)
        if not row:
            continue
        notes = refresh_article(row, articles, tool_rows_all, glossary,
                                use_ai=use_ai, keyword=t.get("keyword", ""),
                                dry_run=dry_run)
        done.add(slug)
        if notes:
            changed_total += 1
            print(f"  /blog/{slug}: {', '.join(notes)}")

    # explicit --only slugs that were not in the plan
    if only:
        for slug in only - done:
            row = next((r for r in articles if r["slug"] == slug), None)
            if not row:
                continue
            notes = refresh_article(row, articles, tool_rows_all, glossary,
                                    use_ai=use_ai, dry_run=dry_run)
            if notes:
                changed_total += 1
                print(f"  /blog/{slug}: {', '.join(notes)}")

    # thin pages: add real substance while the LLM is available
    if expand > 0:
        import quality
        kw_by_slug = {t.get("existing"): t.get("keyword", "")
                      for t in refresh_targets if t.get("existing")}
        thin = [t for t in quality.thin_articles()
                if t["path"].startswith("blog/")]
        expanded = 0
        for t in thin:
            if expanded >= expand:
                break
            if dry_run:
                print(f"  /{t['path']}: would expand ({t['words']} words)")
                expanded += 1
                continue
            slug = Path(t["path"]).stem
            row = next((r for r in articles if r["slug"] == slug), None)
            if not row:
                continue
            notes = expand_article(row, kw_by_slug.get(slug, ""), dry_run=dry_run)
            if notes:
                expanded += 1
                changed_total += 1
                print(f"  /blog/{slug}: {', '.join(notes)} "
                      f"({t['words']} words before)")

    # tool pages: add the internal link block once (idempotent afterwards)
    tool_rows = tool_rows_all if tools == 0 else tool_rows_all[:tools]
    for row in (tool_rows if refresh_tools else []):
        notes = refresh_tool(row, tool_rows_all, glossary, articles, dry_run=dry_run)
        if notes:
            changed_total += 1
            print(f"  /tools/{row['slug']}: {', '.join(notes)}")

    state = C.load_json(C.DATA / "state.json", {})
    state["last_refresh"] = dt.date.today().isoformat()
    state["refreshed"] = sorted(set(state.get("refreshed", [])) | done)
    if not dry_run:
        C.save_json(C.DATA / "state.json", state)

    verb = "would change" if dry_run else "updated"
    print(f"[refresh] {verb} {changed_total} pages")
    return changed_total


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=6, help="articles to refresh")
    ap.add_argument("--tools", type=int, default=0, help="tool pages to link (0 = all)")
    ap.add_argument("--ai", action="store_true", help="add a trend section with the LLM")
    ap.add_argument("--expand", type=int, default=0,
                    help="expand N thin articles with new sections + FAQ")
    ap.add_argument("--skip-tools", action="store_true",
                    help="do not touch calculator pages (used for expand-only runs)")
    ap.add_argument("--only", default=None, help="comma-separated slugs")
    ap.add_argument("--plan", default=None, help="path to plan json (default: reports/plan_latest.json)")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    run_refresh(limit=args.limit, tools=args.tools, use_ai=args.ai,
                only=set(args.only.split(",")) if args.only else None,
                dry_run=args.dry_run, expand=args.expand,
                refresh_tools=not args.skip_tools,
                plan_path=Path(args.plan) if args.plan else None)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
