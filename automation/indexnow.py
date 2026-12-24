#!/usr/bin/env python3
"""IndexNow pings for Bing, Yandex, Naver and Seznam.

Google does not accept IndexNow, but it does read the sitemap; keep submitting
that in Search Console. This module makes the other engines pick up new pages
within hours rather than weeks.

The key file must stay published at:
  https://harmony-business-intelligence.xyz/<KEY>.txt   (contents = KEY)
"""
from __future__ import annotations

import json
import urllib.error
import urllib.request
from pathlib import Path

KEY = "8f3c2b1a9d4e6f708192a3b4c5d6e7f8"
HOST = "harmony-business-intelligence.xyz"
SITE = f"https://{HOST}"
KEY_LOCATION = f"{SITE}/{KEY}.txt"
ENDPOINT = "https://api.indexnow.org/indexnow"


def ping(urls: list[str]) -> tuple[int, str]:
    urls = [u for u in dict.fromkeys(urls) if u.startswith(SITE)]
    if not urls:
        return 0, "no urls"
    payload = {"host": HOST, "key": KEY, "keyLocation": KEY_LOCATION, "urlList": urls}
    req = urllib.request.Request(
        ENDPOINT, data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json; charset=utf-8"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, r.read().decode("utf-8", "ignore")[:200]
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "ignore")[:200]
    except Exception as e:  # noqa: BLE001
        return 0, str(e)[:200]


def all_site_urls() -> list[str]:
    """Read every <loc> from both sitemaps."""
    import xml.etree.ElementTree as ET
    public = Path(__file__).resolve().parent.parent / "public"
    urls = []
    for sm in (public / "sitemap.xml", public / "blog" / "sitemap.xml"):
        if sm.exists():
            root = ET.parse(sm).getroot()
            urls += [e.text for e in root.iter("{http://www.sitemaps.org/schemas/sitemap/0.9}loc")]
    return urls


if __name__ == "__main__":
    import sys
    urls = sys.argv[1:] or all_site_urls()
    code, body = ping(urls)
    print(f"IndexNow {code}: {len(urls)} urls {body[:120]}")
