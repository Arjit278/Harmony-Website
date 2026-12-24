#!/usr/bin/env python3
"""Full SEO + backlink audit for harmony-business-intelligence.xyz.

Produces a scorecard (Markdown + JSON) covering:

* on-page basics - title/description length, canonical, robots, single H1,
  JSON-LD validity, image alt text, thin content
* internal linking - broken links, orphan pages, pages with < 2 inbound links
* sitemaps - local vs live, duplicate / non-canonical URLs
* live site - HTTP status of every sitemap URL, soft-404 behaviour, robots.txt,
  IndexNow key file
* backlinks - configured channels, recorded posts, verified links, queue depth

Run:
  python automation/seo_audit.py              # full audit (uses network)
  python automation/seo_audit.py --offline    # local checks only
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import datetime as dt
import json
import re
import sys
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import backlinks as BL  # noqa: E402
import seo_common as C  # noqa: E402

NS = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
GOOD_TITLE = (30, 65)
GOOD_DESC = (70, 165)


def local_sitemap_urls() -> list[str]:
    urls: list[str] = []
    for name in ("sitemap.xml", "blog/sitemap.xml"):
        p = C.PUBLIC / name
        if not p.exists():
            continue
        try:
            root = ET.fromstring(p.read_text(encoding="utf-8"))
            urls += [e.text.strip() for e in root.findall(".//sm:loc", NS) if e.text]
        except Exception as e:  # noqa: BLE001
            print(f"[audit] bad sitemap {name}: {e}", file=sys.stderr)
    return list(dict.fromkeys(urls))


def check_page(info: dict) -> list[dict]:
    issues = []
    u = info["url"]

    def add(sev, code, msg):
        issues.append({"severity": sev, "code": code, "url": u, "message": msg})

    t, d = info["title"], info["description"]
    if not t:
        add("fail", "title", "missing <title>")
    elif not (GOOD_TITLE[0] <= len(t) <= GOOD_TITLE[1]):
        add("warn", "title", f"title length {len(t)} (target {GOOD_TITLE[0]}-{GOOD_TITLE[1]}): {t[:70]}")
    if not d:
        add("fail", "description", "missing meta description")
    elif not (GOOD_DESC[0] <= len(d) <= GOOD_DESC[1]):
        add("warn", "description", f"description length {len(d)} (target {GOOD_DESC[0]}-{GOOD_DESC[1]})")
    if not info["canonical"]:
        add("fail", "canonical", "missing canonical")
    elif info["canonical"].rstrip("/") != u.rstrip("/") and info["canonical"] + "/" != u:
        add("warn", "canonical", f"canonical {info['canonical']} != page {u}")
    if info["canonical"].endswith(".html"):
        add("fail", "canonical", "canonical contains .html (Cloudflare 308-redirects it)")
    if "noindex" in info["robots"].lower():
        add("fail", "robots", "page is noindex")
    if len(info["h1"]) == 0:
        add("fail", "h1", "no <h1>")
    elif len(info["h1"]) > 1:
        add("warn", "h1", f"{len(info['h1'])} <h1> tags")
    if not info["jsonld_ok"]:
        add("warn", "jsonld", "invalid JSON-LD block")
    if "Article" not in info["jsonld_types"] and "Blog" not in info["jsonld_types"] \
            and "/blog/" in u and not u.endswith("/blog/"):
        add("warn", "jsonld", "article page has no Article schema")
    if info["words"] < 300:
        add("warn", "thin", f"only {info['words']} words")
    if info["images_no_alt"]:
        add("info", "img_alt", f"{info['images_no_alt']}/{info['images']} images without alt")
    if re.search(r'href="/(?!https?:)[^"]*\.html', info["raw"]):
        add("warn", "html_links", "internal links point at .html (they 308-redirect)")
    return issues


def audit_links(pages: list[dict]) -> tuple[list[dict], dict[str, int]]:
    issues = []
    inbound: dict[str, int] = defaultdict(int)
    asset = (".js", ".css", ".png", ".jpg", ".jpeg", ".svg", ".webp", ".ico",
             ".xml", ".txt", ".pdf", ".woff", ".woff2", ".mp4")
    for info in pages:
        for href in info["hrefs"]:
            if href.startswith(("http://", "https://", "mailto:", "tel:", "#", "javascript:")):
                continue
            if href.split("?")[0].split("#")[0].lower().endswith(asset):
                continue
            tgt = C.internal_target(href, info["path"])
            if tgt is None:
                issues.append({"severity": "fail", "code": "broken_link",
                               "url": info["url"], "message": f"broken internal link -> {href}"})
                continue
            if tgt.suffix != ".html":
                continue
            inbound[tgt.relative_to(C.PUBLIC).as_posix()] += 1
    return issues, dict(inbound)


def live_check(urls: list[str], workers: int = 10) -> list[dict]:
    def one(u: str) -> dict:
        code, body = C.http_get(u, timeout=25)
        info = {"url": u, "code": code, "bytes": len(body)}
        if code == 200 and "<title>" in body:
            m = re.search(r"<title>(.*?)</title>", body, re.S | re.I)
            info["title"] = re.sub(r"\s+", " ", m.group(1)).strip() if m else ""
        return info

    with cf.ThreadPoolExecutor(max_workers=workers) as ex:
        return list(ex.map(one, urls))


def run(offline: bool = False) -> dict:
    C.ensure_dirs()
    files = [p for p in C.all_pages()
             if "/api/" not in p.as_posix() and p.name not in ("callback.html", "404.html")]
    pages = [C.parse_page(p) for p in files]
    issues: list[dict] = []
    for info in pages:
        issues += check_page(info)

    link_issues, inbound = audit_links(pages)
    issues += link_issues

    # orphan / weak pages (articles only)
    articles = [i for i in pages if "/blog/" in i["url"] and not i["url"].endswith("/blog/")]
    orphans, weak = [], []
    for info in articles:
        key = info["path"].relative_to(C.PUBLIC).as_posix()
        n = inbound.get(key, 0)
        if n == 0:
            orphans.append(info["url"])
            issues.append({"severity": "warn", "code": "orphan", "url": info["url"],
                           "message": "no internal links point to this article"})
        elif n < 2:
            weak.append(info["url"])

    # duplicate titles / descriptions
    for field, code in (("title", "dup_title"), ("description", "dup_desc")):
        counts = Counter(i[field] for i in pages if i[field])
        for value, n in counts.items():
            if n > 1:
                urls = [i["url"] for i in pages if i[field] == value]
                issues.append({"severity": "warn", "code": code, "url": urls[0],
                               "message": f"{n} pages share the same {field}: {value[:60]}"})

    local_urls = local_sitemap_urls()
    live = {"checked": 0, "ok": 0, "bad": [], "soft404": None, "robots": None,
            "sitemap_http": None, "indexnow_key": None, "missing_from_sitemap": []}

    # pages that exist but are absent from the sitemap
    published = {i["url"].rstrip("/") for i in pages}
    in_sitemap = {u.rstrip("/") for u in local_urls}
    missing = sorted(published - in_sitemap)
    if missing:
        live["missing_from_sitemap"] = missing
        for u in missing[:10]:
            issues.append({"severity": "warn", "code": "not_in_sitemap", "url": u,
                           "message": "page exists but is not in sitemap.xml"})

    if not offline and local_urls:
        results = live_check(local_urls)
        live["checked"] = len(results)
        live["ok"] = sum(1 for r in results if r["code"] == 200)
        for r in results:
            if r["code"] != 200:
                live["bad"].append(r)
                issues.append({"severity": "fail", "code": "live_status", "url": r["url"],
                               "message": f"HTTP {r['code']} live"})

        # soft-404: a random URL should NOT return 200
        probe = f"{C.SITE}/blog/qa-probe-{dt.date.today().strftime('%Y%m%d%H%M')}"
        code, _ = C.http_get(probe, timeout=20)
        live["soft404"] = code
        if code == 200:
            issues.append({"severity": "fail", "code": "soft404", "url": probe,
                           "message": "unknown URLs return HTTP 200 - add public/404.html"})

        code, _ = C.http_get(f"{C.SITE}/robots.txt", timeout=15)
        live["robots"] = code
        code, _ = C.http_get(f"{C.SITE}/sitemap.xml", timeout=20)
        live["sitemap_http"] = code

        from indexnow import KEY
        code, body = C.http_get(f"{C.SITE}/{KEY}.txt", timeout=15)
        live["indexnow_key"] = code == 200 and body.strip() == KEY

    bl = BL.summary()

    sev = Counter(i["severity"] for i in issues)
    passed = len(pages) * 8 - sev["fail"] - sev["warn"]
    score = max(0, min(100, round(100 * passed / max(1, len(pages) * 8))))
    report = {
        "generated": dt.datetime.now().isoformat(timespec="seconds"),
        "offline": offline,
        "pages": len(pages),
        "articles": len(articles),
        "score": score,
        "severity": dict(sev),
        "orphans": orphans,
        "weak_inbound": weak,
        "sitemap_urls": len(local_urls),
        "live": live,
        "backlinks": bl,
        "issues": sorted(issues, key=lambda i: {"fail": 0, "warn": 1, "info": 2}[i["severity"]]),
    }
    C.save_json(C.REPORTS / "audit_latest.json", report)
    write_markdown(report)
    return report


def write_markdown(r: dict) -> Path:
    path = C.REPORTS / f"seo_audit_{dt.date.today().isoformat()}.md"
    sev = r["severity"]
    lines = [
        f"# SEO & backlink audit — {r['generated'][:10]}",
        "",
        f"**Score: {r['score']}/100** · {r['pages']} pages · {r['articles']} articles · "
        f"{r['sitemap_urls']} sitemap URLs",
        "",
        f"Fails: **{sev.get('fail', 0)}** · Warnings: {sev.get('warn', 0)} · "
        f"Info: {sev.get('info', 0)}",
        "",
        "## Live site",
        "",
    ]
    L = r["live"]
    if r["offline"]:
        lines.append("- skipped (offline mode)")
    else:
        lines += [
            f"- Sitemap URLs checked: {L['checked']}, HTTP 200: {L['ok']}, broken: {len(L['bad'])}",
            f"- robots.txt: HTTP {L['robots']} · sitemap.xml: HTTP {L['sitemap_http']}",
            f"- IndexNow key file: {'valid' if L['indexnow_key'] else 'NOT valid'}",
            f"- Unknown-URL probe returned HTTP {L['soft404']}"
            + (" — **soft 404 problem, add public/404.html**" if L["soft404"] == 200 else ""),
        ]
        for b in L["bad"][:15]:
            lines.append(f"  - {b['code']} {b['url']}")

    b = r["backlinks"]
    lines += [
        "",
        "## Backlinks",
        "",
        f"- Channels configured: {', '.join(b['channels_configured']) or '**none**'}",
        f"- Channels missing credentials: {', '.join(b['channels_missing']) or 'none'}",
        f"- Posts recorded: {b['posts_recorded']} · live links confirmed: {b['backlinks_verified']}",
        f"- Manual targets: {b['targets_live']} live, {b['targets_pending']} pending "
        f"of {b['targets_total']}",
        "",
    ]
    if b["channels_missing"]:
        lines.append("> Syndication is the fastest free backlink source and it is **off**. "
                     "See `SYNDICATION.md` and add the tokens to `.env`.")
        lines.append("")

    lines += ["## Fix list (highest severity first)", ""]
    seen = set()
    shown = 0
    for i in r["issues"]:
        key = (i["code"], i["message"][:60])
        if key in seen:
            continue
        seen.add(key)
        lines.append(f"- **{i['severity'].upper()}** `{i['code']}` — {i['message']}  \n  {i['url']}")
        shown += 1
        if shown >= 40:
            break
    if len(r["issues"]) > shown:
        lines.append(f"- …and {len(r['issues']) - shown} more in `audit_latest.json`")

    if r["orphans"]:
        lines += ["", "## Orphan articles", ""] + [f"- {u}" for u in r["orphans"]]
    lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--json", action="store_true", help="print JSON summary")
    args = ap.parse_args()
    r = run(offline=args.offline)
    if args.json:
        print(json.dumps({k: r[k] for k in ("score", "pages", "severity", "backlinks")}, indent=2))
    else:
        print(f"[audit] score {r['score']}/100 · {r['pages']} pages · "
              f"fails={r['severity'].get('fail', 0)} warns={r['severity'].get('warn', 0)}")
        print(f"[audit] report -> {C.REPORTS / ('seo_audit_' + dt.date.today().isoformat() + '.md')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
