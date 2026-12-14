#!/usr/bin/env python3
"""Daily pipeline: article -> free glossary page -> tools hub -> sitemaps -> push."""
from __future__ import annotations

import datetime as dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_more_tools as BMT  # noqa: E402
import free_pages as F  # noqa: E402
import indexnow  # noqa: E402
import seo_engine as E  # noqa: E402
import syndicate  # noqa: E402
from urls import normalize_urls  # noqa: E402


def run() -> int:
    today = dt.date.today().isoformat()
    log = []

    # 1) daily article
    used = {p.stem for p in E.BLOG.glob("*.html")}
    trends = E.fetch_trends(E.CFG["region"])
    topic = E.pick_topic(trends, used)
    slug = E.slugify(topic)[:60]
    if slug in used:
        slug = f"{slug}-{today}"
    print(f"[1/4] article topic={topic!r} slice={len(trends)} trends")
    ping_urls: list[str] = []
    art = E.write_article(topic)
    if art.get("source") == "fallback":
        log.append("article: skipped (no LLM provider; fallback text not published)")
        print("      skipped: no LLM provider")
    else:
        E.publish(slug, art, "Manufacturing AI", art["description"][:150],
                  E.CFG.get("default_image", "/assets/office.png"))
        log.append(f"article: {slug}")
        ping_urls.append(f"{E.SITE}/blog/{slug}")
        print(f"      wrote /blog/{slug}")
        try:
            synd = syndicate.syndicate(art, slug)
            posted = [k for k, v in synd.items() if v.startswith("ok")]
            log.append("syndicated: " + (", ".join(posted) if posted else "none configured"))
        except Exception as e:  # noqa: BLE001
            log.append(f"syndication error: {e}")

    # 2) free glossary page
    term = F.publish_next_term()
    log.append(f"glossary: {term}" if term else "glossary: complete")
    print(f"[2/4] glossary term={term}")

    # 3) refresh tools hub (latest articles list) - must include ALL calculators
    n_tools = BMT.build_full_hub()
    log.append(f"tools hub refreshed ({n_tools} tools)")
    print(f"[3/4] tools hub refreshed ({n_tools} tools)")

    # 4) sitemaps + push
    site, blog = E.build_sitemaps()
    (E.PUBLIC / "sitemap.xml").write_text(normalize_urls(site), encoding="utf-8")
    (E.BLOG / "sitemap.xml").write_text(normalize_urls(blog), encoding="utf-8")
    (E.BLOG / "feed.xml").write_text(normalize_urls(E.build_feed()), encoding="utf-8")
    print("[4/4] sitemaps + feed rebuilt")

    ping_urls += [f"{E.SITE}/try-live", f"{E.SITE}/tools/", f"{E.SITE}/blog/", f"{E.SITE}/"]
    try:
        code, body = indexnow.ping(ping_urls)
        log.append(f"indexnow: {code}")
        print(f"[indexnow] {code} -> {len(ping_urls)} urls")
    except Exception as e:  # noqa: BLE001
        log.append(f"indexnow error: {e}")

    E.git_publish(f"seo: daily content {today} | " + "; ".join(log))
    return 0


if __name__ == "__main__":
    raise SystemExit(run())
