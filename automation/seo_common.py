#!/usr/bin/env python3
"""Shared helpers for the Harmony SEO automation suite.

Kept separate from seo_engine.py so the audit / trends / backlink modules can
be imported without pulling in the article writer.
"""
from __future__ import annotations

import html
import json
import os
import re
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent                      # harmony-site/
PUBLIC = ROOT / "public"
BLOG = PUBLIC / "blog"
TOOLS = PUBLIC / "tools"
GLOSSARY = TOOLS / "glossary"
DATA = HERE / "data"
REPORTS = HERE / "reports"
LOGS = HERE / "logs"

CFG = json.loads((HERE / "config.json").read_text(encoding="utf-8"))
SITE = CFG["site"].rstrip("/")
HOST = SITE.replace("https://", "").replace("http://", "").split("/")[0]
BRAND = CFG.get("brand", "Harmony AI")

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")


def ensure_dirs() -> None:
    for d in (DATA, REPORTS, LOGS):
        d.mkdir(parents=True, exist_ok=True)


def esc(s: str) -> str:
    return html.escape(s, quote=True)


def slugify(s: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")
    return re.sub(r"-{2,}", "-", s)


def load_env() -> dict:
    env: dict[str, str] = {}
    for p in (ROOT.parent / ".env", ROOT / ".env"):
        if p.exists():
            for line in p.read_text(encoding="utf-8", errors="ignore").splitlines():
                line = line.strip()
                if "=" in line and not line.startswith("#"):
                    k, v = line.split("=", 1)
                    env[k.strip()] = v.strip().strip('"').strip("'")
    env.update({k: v for k, v in os.environ.items() if k.isupper()})
    return env


def http_get(url: str, timeout: int = 20) -> tuple[int, str]:
    req = urllib.request.Request(url, headers={"User-Agent": UA,
                                               "Accept-Language": "en-IN,en;q=0.9"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode("utf-8", "ignore")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "ignore")
    except Exception as e:  # noqa: BLE001
        return 0, str(e)


# --------------------------------------------------------------------------- #
# page parsing
# --------------------------------------------------------------------------- #
_TITLE = re.compile(r"<title>(.*?)</title>", re.S | re.I)
_DESC = re.compile(r'<meta\s+name=["\']description["\']\s+content=["\'](.*?)["\']', re.S | re.I)
_CANON = re.compile(r'<link\s+rel=["\']canonical["\']\s+href=["\']([^"\']+)["\']', re.I)
_ROBOTS = re.compile(r'<meta\s+name=["\']robots["\']\s+content=["\']([^"\']+)["\']', re.I)
_KW = re.compile(r'<meta\s+name=["\']keywords["\']\s+content=["\'](.*?)["\']', re.S | re.I)
_H1 = re.compile(r"<h1[^>]*>(.*?)</h1>", re.S | re.I)
_H2 = re.compile(r"<h2[^>]*>(.*?)</h2>", re.S | re.I)
_JSONLD = re.compile(r'<script\s+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>', re.S | re.I)
_IMG = re.compile(r"<img\b[^>]*>", re.I)
_HREF = re.compile(r'<a\b[^>]*href=["\']([^"\']+)["\']', re.I)


def strip_tags(s: str) -> str:
    s = re.sub(r"<script.*?</script>|<style.*?</style>", " ", s, flags=re.S | re.I)
    return html.unescape(re.sub(r"<[^>]+>", " ", s)).strip()


def words(s: str) -> int:
    return len(strip_tags(s).split())


def page_url(path: Path) -> str:
    rel = path.relative_to(PUBLIC).as_posix()
    if rel.endswith("index.html"):
        return f"{SITE}/" + rel[: -len("index.html")]
    if rel.endswith(".html"):
        return f"{SITE}/" + rel[: -len(".html")]
    return f"{SITE}/{rel}"


def parse_page(path: Path) -> dict:
    raw = path.read_text(encoding="utf-8", errors="ignore")
    t = _TITLE.search(raw)
    d = _DESC.search(raw)
    c = _CANON.search(raw)
    r = _ROBOTS.search(raw)
    k = _KW.search(raw)
    h1s = [strip_tags(x) for x in _H1.findall(raw)]
    h2s = [strip_tags(x) for x in _H2.findall(raw)]
    ld_ok, ld_types = True, []
    for block in _JSONLD.findall(raw):
        try:
            obj = json.loads(block, strict=False)
            if isinstance(obj, dict):
                ld_types.append(str(obj.get("@type", "")))
        except Exception:  # noqa: BLE001
            ld_ok = False
    imgs = _IMG.findall(raw)
    no_alt = [i for i in imgs if not re.search(r'\balt=["\'][^"\']+["\']', i, re.I)]
    return {
        "path": path,
        "url": page_url(path),
        "raw": raw,
        "title": html.unescape(t.group(1).strip()) if t else "",
        "description": html.unescape(d.group(1).strip()) if d else "",
        "canonical": c.group(1).strip() if c else "",
        "robots": r.group(1).strip() if r else "",
        "keywords": [x.strip() for x in (k.group(1) if k else "").split(",") if x.strip()],
        "h1": h1s,
        "h2": h2s,
        "jsonld_ok": ld_ok,
        "jsonld_types": ld_types,
        "images": len(imgs),
        "images_no_alt": len(no_alt),
        "words": words(raw),
        "hrefs": _HREF.findall(raw),
    }


def all_pages() -> list[Path]:
    out = [p for p in PUBLIC.rglob("*.html")]
    return sorted(out)


def internal_target(href: str, base: Path) -> Path | None:
    """Map an internal href to the file it should resolve to, or None."""
    if not href or href.startswith(("http://", "https://", "mailto:", "tel:", "#", "javascript:")):
        return None
    href = href.split("#")[0].split("?")[0]
    if not href.startswith("/"):
        # relative link – resolve against the page's directory
        target = (base.parent / href).resolve()
    else:
        target = (PUBLIC / href.lstrip("/")).resolve()
    try:
        rel = target.relative_to(PUBLIC.resolve())
    except ValueError:
        return None
    if rel.suffix == "":
        if (PUBLIC / rel / "index.html").exists():
            return PUBLIC / rel / "index.html"
        if (PUBLIC / (str(rel) + ".html")).exists():
            return PUBLIC / (str(rel) + ".html")
        if str(rel) == "":
            return PUBLIC / "index.html"
        return None
    return target if target.exists() else None


def load_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return default


def save_json(path: Path, obj) -> None:
    ensure_dirs()
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False), encoding="utf-8")
