#!/usr/bin/env python3
"""Idempotent SEO repair for the pre-existing blog posts."""
from __future__ import annotations

import datetime as dt
import html
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BLOG = ROOT / "public" / "blog"
SITE = "https://harmony-business-intelligence.xyz"
OG_IMAGE = f"{SITE}/assets/Harmony Business Intelligence.png"

HASHTAGS = ("#ManufacturingAI #IndustrialAI #SmartManufacturing #Industry40 "
            "#PredictiveMaintenance #BusinessIntelligence #EnterpriseAI #SupplyChainAI "
            "#DigitalTransformation #ManufacturingIndia #AIForBusiness #MakeInIndia "
            "#FactoryAutomation #OEE #HarmonyAI")

RELATED_POOL = [
    ("ai-solutions-manufacturing.html", "Industrial AI Solutions for Manufacturing"),
    ("ai-demand-forecasting-supply-chain.html", "AI Demand Forecasting & Supply Chain"),
    ("what-is-business-ai-2026.html", "What is Business AI? 2026 Guide"),
    ("best-bi-platforms-india.html", "Best BI Platforms in India"),
    ("ai-business-analysis-platform-india.html", "AI Product, Market & Financial Analysis"),
    ("ai-vs-traditional-bi.html", "AI Analytics vs Traditional BI"),
]


def fix(text: str, slug: str) -> tuple[str, list[str]]:
    changes = []

    # 1. canonical / placeholder domains
    new = re.sub(r"https://(?:www\.)?yourdomain\.com", SITE, text)
    new = new.replace("https://harmony-business-ai.xyx", SITE)
    new = new.replace("https://www.harmony-business-intelligence.xyz", SITE)
    if new != text:
        changes.append("canonical/domain")
    text = new

    # 2. malformed e-mail domains
    new = text.replace("harmony-business-intelligence.xyz.com", "harmony-business-intelligence.xyz")
    if new != text:
        changes.append("email")
    text = new

    title = re.search(r"<title>(.*?)</title>", text, re.S)
    title = html.unescape(title.group(1).strip()) if title else slug
    desc_m = re.search(r'<meta name="description" content="(.*?)"', text, re.S)
    desc = html.unescape(desc_m.group(1).strip()) if desc_m else title
    url = f"{SITE}/blog/{slug}.html"
    today = dt.date.today().isoformat()

    # 3. OG / Twitter
    if "og:title" not in text:
        og = f"""
<!-- Open Graph / Twitter -->
<meta property="og:type" content="article">
<meta property="og:title" content="{html.escape(title, quote=True)}">
<meta property="og:description" content="{html.escape(desc, quote=True)}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{OG_IMAGE}">
<meta property="og:site_name" content="Harmony AI">
<meta property="article:published_time" content="{today}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{html.escape(title, quote=True)}">
<meta name="twitter:description" content="{html.escape(desc, quote=True)}">
<meta name="twitter:image" content="{OG_IMAGE}">
"""
        text = text.replace("</head>", og + "\n</head>", 1)
        changes.append("og")

    # 4. Article + breadcrumb schema
    if not re.search(r'"@type"\s*:\s*"Article"', text):
        article_ld = {
            "@context": "https://schema.org", "@type": "Article",
            "headline": title, "description": desc, "image": OG_IMAGE,
            "datePublished": today, "dateModified": today,
            "author": {"@type": "Person", "name": "Arjit Chand"},
            "publisher": {"@type": "Organization", "name": "Harmony AI",
                          "logo": {"@type": "ImageObject", "url": f"{SITE}/assets/Harmony.png"}},
            "mainEntityOfPage": {"@type": "WebPage", "@id": url},
        }
        breadcrumb_ld = {
            "@context": "https://schema.org", "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Home", "item": f"{SITE}/"},
                {"@type": "ListItem", "position": 2, "name": "Blog", "item": f"{SITE}/blog/"},
                {"@type": "ListItem", "position": 3, "name": title, "item": url},
            ],
        }
        block = ("\n<script type=\"application/ld+json\">\n"
                 + json.dumps(article_ld, ensure_ascii=False, indent=2)
                 + "\n</script>\n<script type=\"application/ld+json\">\n"
                 + json.dumps(breadcrumb_ld, ensure_ascii=False, indent=2)
                 + "\n</script>\n")
        text = text.replace("</head>", block + "\n</head>", 1)
        changes.append("schema")

    # 5. breadcrumb nav after first h1
    if 'class="breadcrumb"' not in text:
        m = re.search(r"</h1>", text)
        if m:
            nav = ('\n<nav class="breadcrumb" aria-label="Breadcrumb" style="font-size:13px;color:#64748b;margin-bottom:18px;">'
                   f'<a href="/">Home</a> &rsaquo; <a href="/blog/">Blog</a> &rsaquo; <span>{html.escape(title)}</span></nav>\n')
            text = text[:m.end()] + nav + text[m.end():]
            changes.append("breadcrumb")

    # 6. hashtags + related before footer
    if "class=\"hashtags\"" not in text:
        related = [r for r in RELATED_POOL if r[0] != f"{slug}.html"][:3]
        rel_html = "\n".join(f'<li><a href="/blog/{u}">{html.escape(n)}</a></li>' for u, n in related)
        block = f"""
<section class="hashtags" style="margin-top:36px;padding-top:16px;border-top:1px dashed #cbd5e1;color:#475569;font-size:14px;word-spacing:4px;">
{HASHTAGS}
</section>

<section class="related" style="background:#f8fafc;border:1px solid #e2e8f0;border-radius:10px;padding:18px 22px;margin-top:30px;">
<strong>Related reading</strong>
<ul>
{rel_html}
</ul>
</section>

"""
        if "<footer>" in text:
            text = text.replace("<footer>", block + "<footer>", 1)
        else:
            text = text.replace("</body>", block + "</body>", 1)
        changes.append("hashtags+related")

    return text, changes


def main() -> None:
    for p in sorted(BLOG.glob("*.html")):
        if p.name == "index.html":
            continue
        original = p.read_text(encoding="utf-8")
        updated, changes = fix(original, p.stem)
        if updated != original:
            p.write_text(updated, encoding="utf-8")
        print(f"{p.name:52s} -> {', '.join(changes) if changes else 'already clean'}")


if __name__ == "__main__":
    main()
