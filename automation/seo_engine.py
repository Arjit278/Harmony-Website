#!/usr/bin/env python3
"""
Harmony AI SEO engine.

Shared by the one-off content build and the daily 11:00 job:
  * renders articles in the exact same layout as the existing blog posts
  * builds valid sitemaps (the live ones were broken)
  * adds/updates cards on the blog index
  * pulls Google Trends and writes a new article daily (OpenRouter, with a
    deterministic fallback so the job never fails)

Run:
  python automation/seo_engine.py --dry-run     # show what it would do
  python automation/seo_engine.py               # create + publish today's article
"""
from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

from urls import normalize_urls

ROOT = Path(__file__).resolve().parent.parent          # harmony-site/
PUBLIC = ROOT / "public"
BLOG = PUBLIC / "blog"
CFG = json.loads((Path(__file__).resolve().parent / "config.json").read_text(encoding="utf-8"))

SITE = CFG["site"]
BRAND = CFG["brand"]
TODAY = dt.date.today()
ISO = TODAY.isoformat()

CARD_ANCHOR = "<!-- AUTO-ARTICLES-END -->"


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #
def esc(s: str) -> str:
    return html.escape(s, quote=True)


def slugify(s: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")
    return re.sub(r"-{2,}", "-", s)


def load_env() -> dict:
    env = {}
    for p in (ROOT.parent / ".env", ROOT / ".env"):
        if p.exists():
            for line in p.read_text(encoding="utf-8", errors="ignore").splitlines():
                line = line.strip()
                if "=" in line and not line.startswith("#"):
                    k, v = line.split("=", 1)
                    env[k.strip()] = v.strip().strip('"').strip("'")
    env.update({k: v for k, v in os.environ.items() if k.startswith("OPENROUTER")})
    return env


# --------------------------------------------------------------------------- #
# Google Trends
# --------------------------------------------------------------------------- #
TREND_URL = "https://trends.google.com/trending/rss?geo={geo}"


def fetch_trends(geo: str = "IN") -> list[str]:
    """Return today's trending search titles (best effort)."""
    try:
        req = urllib.request.Request(
            TREND_URL.format(geo=geo),
            headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"},
        )
        raw = urllib.request.urlopen(req, timeout=25).read()
        root = ET.fromstring(raw)
        return [t.text.strip() for t in root.iter("title") if t.text][1:]  # skip channel title
    except Exception as e:  # noqa: BLE001
        print(f"[trends] unavailable ({e}); using keyword library", file=sys.stderr)
        return []


def pick_topic(trends: list[str], used: set[str]) -> str:
    """Prefer a trending term related to manufacturing/AI, else rotate keywords."""
    seeds = [s.lower() for s in CFG["trend_seed_terms"]]
    for t in trends:
        tl = t.lower()
        if any(s in tl for s in seeds):
            topic = f"AI in Manufacturing: What the '{t}' Trend Means for Factory Profitability"
            if slugify(topic) not in used:
                return topic
    for kw in CFG["keywords"]:
        topic = kw
        if slugify(topic) not in used:
            return topic
    return f"AI for Manufacturing Business {TODAY.year}"


# --------------------------------------------------------------------------- #
# writing
# --------------------------------------------------------------------------- #
SECTIONS = [
    ("Why this matters for manufacturing businesses right now",
     "Manufacturing leaders in India and worldwide are under pressure to raise output, cut waste and protect margin while energy, labour and material costs keep moving. {kw} is no longer a pilot-project experiment; it is the operating layer that connects machine data, ERP records and financial outcomes into decisions a plant head can defend in a board review."),
    ("Where conventional analytics break down",
     "Classic dashboards show what already happened. They report a drop in OEE, a spike in scrap or a slipping delivery date after the money is lost. Linear root-cause methods then chase one variable at a time, which is precisely the wrong approach for a factory where quality, throughput, maintenance and working capital interact simultaneously."),
    ("A multivariable view of the production system",
     "Harmony AI models the plant as a connected system rather than a set of isolated KPIs. Contribution scoring shows which combination of variables - shift pattern, machine vibration, supplier batch, operator skill, changeover sequence - is actually driving a loss. That turns an argument about symptoms into a quantified conversation about causes."),
    ("Practical applications on the shop floor",
     "Teams apply {kw} to predictive maintenance, dynamic production planning, defect elimination, supplier risk and energy optimisation. Each use case starts from a measurable baseline, so improvement is provable in rupees or output rather than in slideware."),
    ("What good implementation looks like",
     "Start with one high-value line or product family. Instrument it, establish a clean baseline, run the multivariable analysis, and act on the top three contributing factors. Scale only after the first result is banked. This avoids the common failure mode of buying a platform and expecting a transformation without changing any decision."),
    ("Measuring return honestly",
     "Track unplanned downtime hours, first-pass yield, schedule adherence, inventory turns and contribution margin before and after. A credible {kw} programme moves at least two of those within a quarter. If it does not, the model is not connected to the decisions that matter."),
    ("How Harmony AI fits",
     "Harmony Business Intelligence combines Advanced-RAG over your documents, ERP and quality logs with a patent-filed multivariable matrix framework. It is delivered as an AI-native SaaS platform under intellectual-property leasing, so manufacturers gain enterprise-grade intelligence without building a data-science department from scratch."),
]


def fallback_write(topic: str) -> dict:
    kw = topic.rstrip(".")
    title = kw if len(kw) < 62 else f"{kw[:58]}... | Harmony AI"
    title = f"{kw} | Harmony AI" if "Harmony" not in kw else kw
    desc = (f"{kw}: how manufacturers use multivariable AI analytics to cut downtime, "
            f"reduce cost and lift profitability with Harmony Business Intelligence.")
    body = []
    for i, (h, p) in enumerate(SECTIONS):
        body.append(f"<h2>{esc(h)}</h2>\n<p>{esc(p.format(kw=kw.lower()))}</p>")
        if i == 3:
            body.append(
                "<ul>\n"
                "<li>Prediction of equipment failure before unplanned stoppage</li>\n"
                "<li>Contribution scoring across quality, throughput and cost variables</li>\n"
                "<li>Demand and inventory alignment with supplier lead-time risk</li>\n"
                "<li>Energy and yield optimisation per line and per product</li>\n"
                "</ul>"
            )
    return {"title": title, "description": desc, "body": "\n".join(body), "source": "fallback"}


OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
HARBOR_URL = "https://tokenharbor.ai/v1/chat/completions"
HARBOR_MODEL = "deepseek-v4.1-flash-1017-fast"
BYNARA_URL = "https://router.bynara.id/v1/messages"  # Anthropic-style Messages API


def _response_text(resp: dict) -> str:
    """Assistant text from either an OpenAI or an Anthropic response body."""
    if "choices" in resp:
        return resp["choices"][0]["message"].get("content") or ""
    blocks = resp.get("content")
    if isinstance(blocks, list):
        return "".join(b.get("text", "") for b in blocks if isinstance(b, dict))
    return ""


def _parse_json(text: str) -> dict:
    t = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.M).strip()
    candidates = [t]
    if "{" in t and "}" in t:
        candidates.append(t[t.find("{"): t.rfind("}") + 1])
    # Models occasionally emit a Python-style dict (single quotes) - rescue it.
    candidates.append(t.replace("'", '"'))
    for c in candidates:
        try:
            return json.loads(c, strict=False)  # tolerates raw newlines in strings
        except Exception:  # noqa: BLE001
            pass
        try:
            import ast
            obj = ast.literal_eval(c)
            if isinstance(obj, dict):
                return obj
        except Exception:  # noqa: BLE001
            pass
    raise ValueError("model did not return parseable JSON")


def _provider_chain(env: dict) -> list[tuple[str, str, str, str]]:
    """Providers in cost order: OpenRouter, Bynara, Harbor free, Harbor paid."""
    providers: list[tuple[str, str, str, str]] = []
    # 1) OpenRouter (free-tier key): costs nothing, so it runs first.
    if env.get("OPENROUTER_API_KEY"):
        primary = env.get("OPENROUTER_MODEL", "openrouter/free")
        for m in dict.fromkeys([primary, "openrouter/free"]):
            providers.append(("openrouter", OPENROUTER_URL, m, env["OPENROUTER_API_KEY"]))
    # 2) Bynara router (Anthropic-style /v1/messages, 7M tokens/day).
    if env.get("BYNARA_API_KEY"):
        base = env.get("BYNARA_BASE_URL", BYNARA_URL)
        chain = env.get("BYNARA_MODELS") or (
            "qwen3.8-flash-abliterated,glm-5.3-flash-abliterated,gpt-5.6-luna,"
            "mimo-v2.6-flash,muse-spark-1.3-contributor,deepseek-v4-flash")
        for m in [x.strip() for x in chain.split(",") if x.strip()]:
            providers.append(("bynara", base, m, env["BYNARA_API_KEY"]))
    # 3) Token Harbor free models (zero USD per token), before any paid tier.
    #    mimo-v2.6-flash:free is reserved for CRM internal working (crm/llm.py).
    if env.get("TOKENHARBOR_KEY"):
        free_chain = env.get("HARBOR_FREE_MODELS") or "mimo-v2.6-flash:free,deepseek-v4.1-flash:free"
        for m in [x.strip() for x in free_chain.split(",") if x.strip()]:
            if m == "mimo-v2.6-flash:free":
                continue  # reserved for CRM internal working (crm/llm.py)
            providers.append(("harbor-free", HARBOR_URL, m, env["TOKENHARBOR_KEY"]))
    # 4) Token Harbor paid: last resort once the free quotas are used up.
    if env.get("TOKENHARBOR_KEY"):
        chain = env.get("HARBOR_MODELS", "").split(",") if env.get("HARBOR_MODELS") else [
            "deepseek-v4.1-flash-1017-fast", "deepseek-v4.1-flash",
            "deepseek-v4-flash", "deepseek-v4-pro"]
        for m in [x.strip() for x in chain if x.strip()]:
            providers.append(("harbor-paid", HARBOR_URL, m, env["TOKENHARBOR_KEY"]))
    return providers


HEALTH_FILE = Path(__file__).resolve().parent / "data" / "provider_health.json"
_DEAD_THIS_RUN: set[str] = set()


def _health_load() -> dict:
    try:
        return json.loads(HEALTH_FILE.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return {}


def _health_save(h: dict) -> None:
    try:
        HEALTH_FILE.parent.mkdir(parents=True, exist_ok=True)
        HEALTH_FILE.write_text(json.dumps(h, indent=2), encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass


def _provider_key(name: str, model: str) -> str:
    return f"{name}/{model}"


def ai_json(prompt: str, *, max_tokens: int = 8000, temperature: float = 0.6,
            label: str = "writer", retries: int = 1) -> dict:
    """Ask each configured provider in cost order until one returns valid JSON.

    Providers that returned 401/403/429 recently are skipped for a few hours,
    and the last successful provider is tried first. Without this a daily run
    spent 20+ minutes re-testing dead keys before reaching a working model.
    Raises only when every provider fails.
    """
    env = load_env()
    providers = _provider_chain(env)
    if not providers:
        raise RuntimeError("no LLM key configured (OPENROUTER_API_KEY / BYNARA_API_KEY / TOKENHARBOR_KEY)")

    health = _health_load()
    now = dt.datetime.now()
    alive: list[tuple[str, str, str, str]] = []
    for p in providers:
        k = _provider_key(p[0], p[2])
        if k in _DEAD_THIS_RUN:
            continue
        until = health.get(k, {}).get("skip_until", "")
        if until and until > now.isoformat():
            continue
        alive.append(p)
    # Last known-good provider first, then the normal cost order.
    alive.sort(key=lambda p: 0 if health.get(_provider_key(p[0], p[2]), {}).get("ok") else 1)
    providers = alive
    if not providers:
        raise RuntimeError("all configured providers are cooling down (see data/provider_health.json)")

    errors: list[str] = []
    for attempt in range(max(1, retries)):
        for name, url, model, key in providers:
            pkey = _provider_key(name, model)
            try:
                payload = {"model": model,
                           "messages": [{"role": "user", "content": prompt}],
                           "temperature": temperature, "max_tokens": max_tokens}
                if name == "openrouter":
                    # Forces valid JSON; the free router otherwise wraps it in prose.
                    payload["response_format"] = {"type": "json_object"}
                headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}
                if url.rstrip("/").endswith("/messages"):  # Anthropic-style router
                    headers["x-api-key"] = key
                    headers["anthropic-version"] = "2023-06-01"
                    # Cloudflare fronts the Bynara router and rejects the default
                    # Python-urllib UA with "error code: 1010".
                    headers["User-Agent"] = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                                             "Chrome/131.0.0.0 Safari/537.36")
                req = urllib.request.Request(url, data=json.dumps(payload).encode(),
                                             headers=headers)
                resp = json.load(urllib.request.urlopen(req, timeout=90))
                text = _response_text(resp).strip()
                data = _parse_json(text)
                data["source"] = name
                health[pkey] = {"ok": dt.datetime.now().isoformat(timespec="seconds")}
                _health_save(health)
                print(f"[{label}] {name}/{model} succeeded")
                return data
            except urllib.error.HTTPError as e:  # noqa: PERF203
                detail = e.read().decode("utf-8", "ignore").strip()[:200]
                errors.append(f"{name}/{model}: HTTP {e.code} {detail}")
                if e.code in (401, 403, 429):
                    hours = 24 if e.code in (401, 403) else 6
                    health[pkey] = {"skip_until": (dt.datetime.now()
                                                   + dt.timedelta(hours=hours)).isoformat(timespec="seconds"),
                                    "error": f"HTTP {e.code}"}
                    _DEAD_THIS_RUN.add(pkey)
                    _health_save(health)
                print(f"[{label}] {name}/{model} failed (HTTP {e.code} {detail}); "
                      "trying next provider", file=sys.stderr)
            except Exception as e:  # noqa: BLE001
                errors.append(f"{name}/{model}: {e}")
                print(f"[{label}] {name}/{model} failed ({e}); trying next provider",
                      file=sys.stderr)
    raise RuntimeError(f"all providers failed -> " + " | ".join(errors))


def ai_write(topic: str) -> dict:
    """Write a full article. Providers are tried in cost order."""
    prompt = (
        "You are a senior B2B manufacturing-analytics writer for Harmony AI. "
        f"Write a substantive, original SEO article about: {topic}.\n"
        "Return STRICT JSON with keys: title (<=60 chars), description (<=155 chars), "
        "body (HTML: 8-12 <h2> sections, <p>, <ul>, 1200-1800 words, no <h1>, no markdown fences), "
        "keywords (array of 8-12 search phrases), hashtags (array of 10 hashtags).\n"
        "Audience: plant heads, COOs, CFOs in manufacturing. Be concrete, no hype, no invented statistics. "
        "Escape all newlines inside JSON strings and return JSON only."
    )
    return ai_json(prompt, max_tokens=8000, label="writer")


def write_article(topic: str) -> dict:
    import time
    art = None
    for attempt in range(1, 3):
        try:
            art = ai_write(topic)
            break
        except Exception as e:  # noqa: BLE001
            print(f"[writer] attempt {attempt} failed ({e})", file=sys.stderr)
            time.sleep(20 if attempt == 1 else 0)
    if art is None:
        print("[writer] no LLM provider succeeded; using local writer", file=sys.stderr)
        art = fallback_write(topic)
    art.setdefault("keywords", CFG["keywords"])
    art.setdefault("hashtags", CFG["hashtags"])
    return art


# --------------------------------------------------------------------------- #
# render
# --------------------------------------------------------------------------- #
def render_article(slug: str, art: dict, related: list[str] | None = None) -> str:
    title = esc(art["title"])
    desc = esc(art["description"])
    kws = ", ".join(art.get("keywords", CFG["keywords"]))
    hashtags = " ".join(art.get("hashtags", CFG["hashtags"]))
    related = related or CFG["related_default"]
    url = f"{SITE}/blog/{slug}.html"

    related_html = "\n".join(
        f'<li><a href="/blog/{r}">{esc(r.replace("-", " ").replace(".html", "").title())}</a></li>'
        for r in related
    )

    article_ld = {
        "@context": "https://schema.org",
        "@type": "Article",
        "headline": art["title"],
        "description": art["description"],
        "image": CFG["og_image"],
        "datePublished": ISO,
        "dateModified": ISO,
        "author": {"@type": "Person", "name": CFG["author"]},
        "publisher": {
            "@type": "Organization",
            "name": BRAND,
            "logo": {"@type": "ImageObject", "url": f"{SITE}/assets/Harmony.png"},
        },
        "mainEntityOfPage": {"@type": "WebPage", "@id": url},
        "keywords": kws,
    }
    breadcrumb_ld = {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": f"{SITE}/"},
            {"@type": "ListItem", "position": 2, "name": "Blog", "item": f"{SITE}/blog/"},
            {"@type": "ListItem", "position": 3, "name": art["title"], "item": url},
        ],
    }

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{title}</title>
<meta name="description" content="{desc}">
<meta name="keywords" content="{esc(kws)}">
<meta name="author" content="{esc(CFG['author'])}">
<meta name="robots" content="index, follow, max-image-preview:large">
<link rel="canonical" href="{url}">

<!-- Open Graph / Twitter -->
<meta property="og:type" content="article">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{desc}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{CFG['og_image']}">
<meta property="og:site_name" content="{BRAND}">
<meta property="article:published_time" content="{ISO}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{title}">
<meta name="twitter:description" content="{desc}">
<meta name="twitter:image" content="{CFG['og_image']}">

<script async src="https://www.googletagmanager.com/gtag/js?id=G-GXFS7WLC4G"></script>
<script>
window.dataLayer=window.dataLayer||[];
function gtag(){{dataLayer.push(arguments);}}
gtag('js',new Date());
gtag('config','G-GXFS7WLC4G');
</script>

<script type="application/ld+json">
{json.dumps(article_ld, ensure_ascii=False, indent=2)}
</script>
<script type="application/ld+json">
{json.dumps(breadcrumb_ld, ensure_ascii=False, indent=2)}
</script>

<style>
body{{font-family:Inter,Arial,sans-serif;max-width:900px;margin:auto;padding:30px;line-height:1.7;color:#1e293b;}}
h1{{line-height:1.25;color:#0f172a;}}
h1,h2,h3{{margin-top:40px;}}
h2{{color:#0f172a;border-bottom:1px solid #e2e8f0;padding-bottom:6px;}}
a{{color:#2563eb;}}
.meta{{color:#64748b;font-size:14px;margin-top:-6px;}}
.breadcrumb{{font-size:13px;color:#64748b;margin-bottom:18px;}}
.cta{{background:#2563eb;color:#fff;padding:12px 20px;display:inline-block;margin:10px 5px;text-decoration:none;border-radius:6px;}}
.cta:hover{{background:#1d4ed8;}}
.hashtags{{margin-top:36px;padding-top:16px;border-top:1px dashed #cbd5e1;color:#475569;font-size:14px;word-spacing:4px;}}
.related{{background:#f8fafc;border:1px solid #e2e8f0;border-radius:10px;padding:18px 22px;margin-top:30px;}}
footer{{margin-top:60px;border-top:1px solid #ddd;padding-top:20px;font-size:14px;color:#334155;}}
</style>
</head>
<body>
<nav class="breadcrumb" aria-label="Breadcrumb">
<a href="/">Home</a> &rsaquo; <a href="/blog/">Blog</a> &rsaquo; <span>{title}</span>
</nav>

<article>
<h1>{art['title']}</h1>
<p class="meta">By {esc(CFG['author'])}, {esc(CFG['author_role'])} &middot; Published {TODAY.strftime('%d %B %Y')}</p>

{art['body']}

<a class="cta" href="/">Try Harmony AI</a>
<a class="cta" href="https://harmony-business-intelligence.streamlit.app/" target="_blank" rel="noopener">Try Live System</a>

<section class="hashtags" aria-label="Topics">
{hashtags}
</section>

<section class="related">
<strong>Related reading</strong>
<ul>
{related_html}
</ul>
</section>
</article>

<footer>
<p><a href="/">Harmony AI</a> is the business-intelligence platform from Harmony Systems Worldwide. <a href="/about">About Harmony AI</a>.</p>
<p>&copy; {TODAY.year} Harmony Systems Worldwide, Inc.</p>
<p>info@harmony-business-intelligence.xyz<br>+91-9818368339<br>contact@harmony-business-intelligence.xyz<br>+91-9560300666</p>
<p><a href="/">Home</a> | <a href="/try-live">Try Live Now</a> | <a href="/blog/">Blog</a> | <a href="/tools/">Free Tools</a> | <a href="/tools/glossary/">Glossary</a> | <a href="/support.html">Support</a> | <a href="/terms.html">Terms</a> | <a href="/privacy.html">Privacy</a> | <a href="/refund.html">Refund</a></p>
</footer>
</body>
</html>
"""


# --------------------------------------------------------------------------- #
# sitemap + index
# --------------------------------------------------------------------------- #
def url_entry(loc: str, lastmod: str, priority: str, changefreq: str = "monthly") -> str:
    return (f"  <url>\n    <loc>{loc}</loc>\n    <lastmod>{lastmod}</lastmod>\n"
            f"    <changefreq>{changefreq}</changefreq>\n    <priority>{priority}</priority>\n  </url>")


def build_sitemaps() -> tuple[str, str]:
    files = sorted(BLOG.glob("*.html"))
    posts = [f for f in files if f.name != "index.html"]
    lastmod = dt.date.fromtimestamp(BLOG.stat().st_mtime).isoformat()

    prio = {"index.html": ("1.0", "weekly"), "about.html": ("0.8", "monthly"),
            "try-live.html": ("0.9", "weekly"),
            "healwave.html": ("0.6", "monthly"), "support.html": ("0.5", "monthly")}
    site_urls = [url_entry(f"{SITE}/blog/", lastmod, "0.9", "daily")]
    for f in sorted(PUBLIC.glob("*.html")):
        if f.name in ("404.html",):
            continue                     # error page - never in the sitemap
        lm = dt.date.fromtimestamp(f.stat().st_mtime).isoformat()
        if f.name == "index.html":
            site_urls.insert(0, url_entry(f"{SITE}/", lm, "1.0", "weekly"))
            continue
        pr, cf = prio.get(f.name, ("0.4", "monthly"))
        site_urls.append(url_entry(f"{SITE}/{f.stem}", lm, pr, cf))
    for f in posts:
        lm = dt.date.fromtimestamp(f.stat().st_mtime).isoformat()
        site_urls.append(url_entry(f"{SITE}/blog/{f.name}", lm, "0.8", "monthly"))
    # free tools + glossary
    tools = PUBLIC / "tools"
    for f in sorted(tools.rglob("*.html")):
        rel = f.relative_to(PUBLIC).as_posix()
        lm = dt.date.fromtimestamp(f.stat().st_mtime).isoformat()
        pr = "0.7" if f.name == "index.html" else "0.6"
        site_urls.append(url_entry(f"{SITE}/{rel}", lm, pr, "monthly"))
    site = ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            + "\n".join(site_urls) + "\n</urlset>\n")

    blog_urls = [url_entry(f"{SITE}/blog/", lastmod, "0.9", "daily")]
    for f in posts:
        lm = dt.date.fromtimestamp(f.stat().st_mtime).isoformat()
        blog_urls.append(url_entry(f"{SITE}/blog/{f.name}", lm, "0.8", "monthly"))
    blog = ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            + "\n".join(blog_urls) + "\n</urlset>\n")
    return site, blog


def build_feed(limit: int = 30) -> str:
    files = sorted((f for f in BLOG.glob("*.html") if f.name != "index.html"),
                   key=lambda x: x.stat().st_mtime, reverse=True)[:limit]
    items = []
    for f in files:
        t = f.read_text(encoding="utf-8")
        tm = re.search(r"<title>(.*?)</title>", t, re.S)
        dm = re.search(r'<meta name="description" content="(.*?)"', t, re.S)
        title = html.unescape(tm.group(1).strip()) if tm else f.stem
        desc = html.unescape(dm.group(1).strip()) if dm else ""
        pub = dt.datetime.fromtimestamp(f.stat().st_mtime, dt.timezone.utc).strftime("%a, %d %b %Y %H:%M:%S +0000")
        link = f"{SITE}/blog/{f.stem}"
        items.append(f"<item><title>{esc(title)}</title><link>{link}</link><guid>{link}</guid>"
                     f"<pubDate>{pub}</pubDate><description>{esc(desc)}</description></item>")
    now = dt.datetime.now(dt.timezone.utc).strftime("%a, %d %b %Y %H:%M:%S +0000")
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0"><channel>'
            f"<title>Harmony AI Insights</title><link>{SITE}/blog/</link>"
            "<description>Manufacturing AI, industrial analytics and business intelligence.</description>"
            f"<language>en</language><lastBuildDate>{now}</lastBuildDate>" + "".join(items) +
            "</channel></rss>")


def add_index_card(slug: str, title: str, tag: str, blurb: str, img: str = "/assets/office.png") -> bool:
    idx = BLOG / "index.html"
    text = idx.read_text(encoding="utf-8")
    if f'href="/blog/{slug}"' in text:
        return False
    if CARD_ANCHOR not in text:
        raise SystemExit(f"missing anchor {CARD_ANCHOR} in blog/index.html")
    card = (f'        <div class="card">\n'
            f'            <img src="{img}" alt="{esc(title)}">\n'
            f'            <div>\n'
            f'                <div class="card-tag">{esc(tag)}</div>\n'
            f'                <a href="/blog/{slug}">{esc(title)}</a>\n'
            f'                <p>{esc(blurb)}</p>\n'
            f'            </div>\n'
            f'        </div>\n\n')
    text = text.replace(CARD_ANCHOR, card + CARD_ANCHOR)
    idx.write_text(text, encoding="utf-8")
    return True


def publish(slug: str, art: dict, tag: str, blurb: str, img: str = "/assets/office.png") -> Path:
    path = BLOG / f"{slug}.html"
    path.write_text(normalize_urls(render_article(slug, art)), encoding="utf-8")
    add_index_card(slug, art["title"], tag, blurb, img)
    site, blog = build_sitemaps()
    (PUBLIC / "sitemap.xml").write_text(normalize_urls(site), encoding="utf-8")
    (BLOG / "sitemap.xml").write_text(normalize_urls(blog), encoding="utf-8")
    (BLOG / "feed.xml").write_text(normalize_urls(build_feed()), encoding="utf-8")
    return path


def _git(*args: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(ROOT), *args], check=check,
                          capture_output=True, text=True, encoding="utf-8",
                          errors="ignore")


def _branch() -> str:
    try:
        return _git("rev-parse", "--abbrev-ref", "HEAD").stdout.strip() or "main"
    except Exception:  # noqa: BLE001
        return "main"


def git_sync() -> bool:
    """Fetch and rebase local work on top of the remote branch.

    The old pipeline pushed straight after committing. Once the remote moved
    (GitHub web edits), every later push was rejected with "fetch first" and
    the site stopped receiving content - without any error the task reported.
    """
    branch = _branch()
    try:
        _git("fetch", "origin", "--prune", check=False)
        r = _git("rebase", "--autostash", f"origin/{branch}", check=False)
        if r.returncode != 0:
            _git("rebase", "--abort", check=False)
            print("[git] rebase failed (conflict?): "
                  + (r.stderr or r.stdout).strip()[:400], file=sys.stderr)
            return False
        print(f"[git] synced with origin/{branch}")
        return True
    except Exception as e:  # noqa: BLE001
        print(f"[git] sync error: {e}", file=sys.stderr)
        return False


def git_publish(message: str) -> bool:
    branch = _branch()
    try:
        _git("add", "-A")
        staged = _git("diff", "--cached", "--quiet", check=False).returncode != 0
        if staged:
            _git("commit", "-m", message)
            print("[git] committed")
        else:
            print("[git] nothing to commit")

        # Anything to push? Covers commits left behind by an earlier failed run.
        if _git("rev-list", f"origin/{branch}..HEAD", "--count", check=False).stdout.strip() in ("", "0"):
            if not staged:
                return False

        for attempt in (1, 2):
            r = _git("push", "origin", f"HEAD:{branch}", check=False)
            if r.returncode == 0:
                print("[git] pushed; Cloudflare Pages will deploy")
                return True
            print(f"[git] push attempt {attempt} failed: "
                  + (r.stderr or r.stdout).strip()[:300], file=sys.stderr)
            if attempt == 1:
                if not git_sync():
                    break
        return False
    except subprocess.CalledProcessError as e:
        print(f"[git] failed: {e} {(e.stderr or '')[:300]}", file=sys.stderr)
        return False


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--no-push", action="store_true")
    ap.add_argument("--topic", default=None)
    ap.add_argument("--allow-fallback", action="store_true",
                    help="publish the generic local writer if no LLM provider works")
    args = ap.parse_args()

    used = {p.stem for p in BLOG.glob("*.html")}
    trends = fetch_trends(CFG["region"])
    topic = args.topic or pick_topic(trends, used)
    slug = slugify(topic)[:60]
    if slug in used:
        slug = f"{slug}-{ISO}"

    print(f"[daily] date={ISO} trends={len(trends)} topic={topic!r} slug={slug}")
    if args.dry_run:
        return 0

    art = write_article(topic)
    if art.get("source") == "fallback" and not args.allow_fallback:
        print("[daily] no LLM available; refusing to publish duplicate fallback text. "
              "Add a valid OPENROUTER_API_KEY or TOKENHARBOR_KEY, or pass --allow-fallback.",
              file=sys.stderr)
        return 2
    tag = "Manufacturing AI"
    blurb = art["description"][:150]
    img = CFG.get("default_image", "/assets/office.png")
    path = publish(slug, art, tag, blurb, img)
    print(f"[daily] wrote {path} (source={art.get('source')})")

    if not args.no_push:
        git_publish(f"seo: daily article {ISO} - {topic}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
