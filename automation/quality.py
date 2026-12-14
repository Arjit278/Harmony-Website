#!/usr/bin/env python3
"""Content quality gate for generated and refreshed pages.

Google does not rank thin, over-titled or under-linked pages, so publishing
volume without a gate is how a site stalls at a few hundred visits. This module
is the gate:

* ``normalize_article`` cleans an LLM article before it is rendered (title <=60,
  description <=155, no markdown fences, body must contain real HTML).
* ``check_page`` scores one rendered page and returns concrete issues.
* ``run`` checks the whole public/ tree and writes reports/quality_<date>.md.

Thresholds live in config.json -> "quality"; the defaults match the audit.

Run:
  python automation/quality.py            # report on every page
  python automation/quality.py --strict   # exit 1 when an article is thin
"""
from __future__ import annotations

import argparse
import datetime as dt
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import seo_common as C  # noqa: E402

DEFAULTS = {
    "min_words": 700,          # an article below this is expanded, not published
    "warn_words": 900,         # below this it is queued for expansion
    "title_max": 60,
    "desc_max": 155,
    "min_h2": 5,
    "min_internal_links": 3,
}


def limits() -> dict:
    q = dict(DEFAULTS)
    q.update(C.CFG.get("quality", {}) or {})
    return q


def _clip_words(text: str, limit: int) -> str:
    """Cut at a word boundary, never mid-word, without a trailing connector."""
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) <= limit:
        return text
    cut = text[:limit]
    cut = cut[: cut.rfind(" ")] if " " in cut else cut
    cut = cut.rstrip(" ,;:—-")
    for tail in (" and", " or", " the", " a", " an", " to", " of", " with",
                 " for", " when", " how", " in", " on", " that", " which"):
        if cut.lower().endswith(tail):
            cut = cut[: -len(tail)]
    return cut.rstrip(" ,;:—-")


def normalize_article(art: dict) -> dict:
    """Trim title/description and strip markdown fences from an LLM result."""
    q = limits()
    out = dict(art)
    title = str(out.get("title", "")).strip().strip('"')
    title = re.sub(r"^#+\s*", "", title)
    out["title"] = _clip_words(title, q["title_max"]) or "Manufacturing AI with Harmony"
    desc = str(out.get("description", "")).strip().strip('"')
    out["description"] = _clip_words(desc, q["desc_max"])
    body = str(out.get("body", ""))
    body = re.sub(r"^```(?:html)?|```$", "", body.strip(), flags=re.M).strip()
    if "<p" not in body and "\n\n" in body:
        # model returned plain text; wrap paragraphs and h2-ish lines
        parts = [p.strip() for p in body.split("\n\n") if p.strip()]
        body = "\n".join(
            f"<h2>{C.esc(p)}</h2>" if len(p) < 90 and "\n" not in p else f"<p>{C.esc(p)}</p>"
            for p in parts)
    out["body"] = body
    if not isinstance(out.get("keywords"), list) or not out["keywords"]:
        out["keywords"] = C.CFG.get("keywords", [])
    if not isinstance(out.get("hashtags"), list) or not out["hashtags"]:
        out["hashtags"] = C.CFG.get("hashtags", [])
    return out


def is_publishable(art: dict) -> tuple[bool, list[str]]:
    """Gate an article dict before it goes to render_article()."""
    q = limits()
    issues = []
    w = C.words(art.get("body", ""))
    if w < q["min_words"]:
        issues.append(f"too thin for publish: {w} words (min {q['min_words']})")
    if not re.search(r"<h2", art.get("body", ""), re.I):
        issues.append("no <h2> sections")
    if not art.get("title") or not art.get("description"):
        issues.append("missing title or description")
    if len(art.get("title", "")) > q["title_max"] + 5:
        issues.append(f"title {len(art['title'])} chars")
    return (not issues), issues


def check_page(path: Path) -> dict:
    q = limits()
    info = C.parse_page(path)
    issues = []
    if len(info["title"]) > q["title_max"]:
        issues.append(f"title {len(info['title'])}>{q['title_max']}")
    if len(info["description"]) < 70 or len(info["description"]) > q["desc_max"]:
        issues.append(f"description {len(info['description'])} chars")
    if not info["canonical"]:
        issues.append("no canonical")
    if not info["h1"]:
        issues.append("no h1")
    internal = 0
    for href in info["hrefs"]:
        if C.internal_target(href, path):
            internal += 1
    is_article = "blog" in path.parts and path.name not in ("index.html",)
    if is_article:
        if info["words"] < q["warn_words"]:
            issues.append(f"thin {info['words']} words")
        if len(info["h2"]) < q["min_h2"]:
            issues.append(f"only {len(info['h2'])} h2")
        if internal < q["min_internal_links"]:
            issues.append(f"only {internal} internal links")
    return {
        "path": path.relative_to(C.PUBLIC).as_posix(),
        "url": info["url"],
        "words": info["words"],
        "title_len": len(info["title"]),
        "desc_len": len(info["description"]),
        "h2": len(info["h2"]),
        "internal_links": internal,
        "is_article": is_article,
        "issues": issues,
    }


def thin_articles() -> list[dict]:
    q = limits()
    rows = [check_page(p) for p in sorted(C.BLOG.glob("*.html"))
            if p.name != "index.html"]
    return sorted([r for r in rows if r["words"] < q["warn_words"]],
                  key=lambda r: r["words"])


def run(write_report: bool = True) -> dict:
    C.ensure_dirs()
    rows = [check_page(p) for p in C.all_pages()]
    articles = [r for r in rows if r["is_article"]]
    bad = [r for r in rows if r["issues"]]
    summary = {
        "generated": dt.date.today().isoformat(),
        "pages": len(rows),
        "articles": len(articles),
        "with_issues": len(bad),
        "thin_articles": len([a for a in articles if any(i.startswith("thin") for i in a["issues"])]),
        "avg_article_words": round(sum(a["words"] for a in articles) / max(1, len(articles))),
    }
    if write_report:
        p = C.REPORTS / f"quality_{dt.date.today().isoformat()}.md"
        lines = [f"# Content quality — {summary['generated']}", "",
                 f"- pages: {summary['pages']} · articles: {summary['articles']}",
                 f"- avg article length: {summary['avg_article_words']} words",
                 f"- thin articles: {summary['thin_articles']}",
                 f"- pages with issues: {summary['with_issues']}", "",
                 "## Articles to expand (shortest first)", ""]
        for a in sorted(articles, key=lambda r: r["words"])[:20]:
            lines.append(f"- {a['words']:>4} words · /{a['path']} — {'; '.join(a['issues']) or 'ok'}")
        lines += ["", "## Other pages with issues", ""]
        for r in bad:
            if not r["is_article"]:
                lines.append(f"- /{r['path']} — {'; '.join(r['issues'])}")
        p.write_text("\n".join(lines) + "\n", encoding="utf-8")
        summary["report"] = str(p)
    C.save_json(C.REPORTS / "quality_latest.json", {
        "generated": summary["generated"], "summary": summary, "pages": rows})
    return summary


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--strict", action="store_true")
    args = ap.parse_args()
    s = run()
    print(f"[quality] {s['pages']} pages · {s['articles']} articles · "
          f"avg {s['avg_article_words']} words · thin {s['thin_articles']} · "
          f"issues {s['with_issues']}")
    print(f"[quality] report -> {s.get('report', 'not written')}")
    if args.strict and s["thin_articles"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
