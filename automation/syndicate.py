#!/usr/bin/env python3
"""Cross-post the daily article to external platforms at 11:00.

Each platform is enabled only when its credential is present in the project .env
(or the process environment). Missing credentials are skipped, never fatal, so
the daily job keeps working while accounts are connected one at a time.

Supported out of the box (simple token APIs):
  LinkedIn  - LINKEDIN_ACCESS_TOKEN + LINKEDIN_AUTHOR_URN
  Dev.to    - DEVTO_API_KEY
  Hashnode  - HASHNODE_TOKEN + HASHNODE_PUBLICATION_ID
  Mastodon  - MASTODON_INSTANCE + MASTODON_TOKEN
  Telegram  - TELEGRAM_BOT_TOKEN + TELEGRAM_CHAT_ID
  Blogger   - BLOGGER_ACCESS_TOKEN + BLOGGER_BLOG_ID

See SYNDICATION.md for how to obtain each token.
"""
from __future__ import annotations

import html as _html
import json
import re
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

SITE = "https://harmony-business-intelligence.xyz"


def load_env() -> dict:
    env = {}
    root = Path(__file__).resolve().parent.parent.parent  # ClaudeAgent/
    for p in (root / ".env", root.parent / ".env"):
        if p.exists():
            for line in p.read_text(encoding="utf-8", errors="ignore").splitlines():
                line = line.strip()
                if "=" in line and not line.startswith("#"):
                    k, v = line.split("=", 1)
                    env[k.strip()] = v.strip().strip('"').strip("'")
    import os
    env.update(os.environ)
    return env


def html_to_markdown(src: str) -> str:
    s = src
    s = re.sub(r"<h2[^>]*>(.*?)</h2>", r"\n\n## \1\n\n", s, flags=re.S | re.I)
    s = re.sub(r"<h3[^>]*>(.*?)</h3>", r"\n\n### \1\n\n", s, flags=re.S | re.I)
    s = re.sub(r"<li[^>]*>(.*?)</li>", r"\n- \1", s, flags=re.S | re.I)
    s = re.sub(r"<strong[^>]*>(.*?)</strong>", r"**\1**", s, flags=re.S | re.I)
    s = re.sub(r"<b[^>]*>(.*?)</b>", r"**\1**", s, flags=re.S | re.I)
    s = re.sub(r"<a [^>]*href=\"([^\"]+)\"[^>]*>(.*?)</a>", r"[\2](\1)", s, flags=re.S | re.I)
    s = re.sub(r"<p[^>]*>(.*?)</p>", r"\n\n\1\n\n", s, flags=re.S | re.I)
    s = re.sub(r"<[^>]+>", "", s)
    s = _html.unescape(s)
    s = re.sub(r"[ \t]+", " ", s)
    s = re.sub(r"\n{3,}", "\n\n", s)
    return s.strip()


def caption(art: dict, url: str) -> str:
    tags = art.get("hashtags") or []
    tag_line = " ".join(t if t.startswith("#") else "#" + t for t in tags)
    return f"{art['title']}\n\n{art.get('description', '')}\n\nRead: {url}\n\n{tag_line}"[:2900]


def _post(url: str, payload: dict | None, headers: dict, method: str = "POST") -> tuple[int, str]:
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=45) as r:
            return r.status, r.read().decode("utf-8", "ignore")[:300]
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "ignore")[:300]
    except Exception as e:  # noqa: BLE001
        return 0, str(e)[:200]


def linkedin(env, art, url):
    tok = env.get("LINKEDIN_ACCESS_TOKEN")
    urn = env.get("LINKEDIN_AUTHOR_URN")
    if not (tok and urn):
        return None
    payload = {
        "author": urn,
        "lifecycleState": "PUBLISHED",
        "specificContent": {"com.linkedin.ugc.ShareContent": {
            "shareCommentary": {"text": caption(art, url)},
            "shareMediaCategory": "ARTICLE",
            "media": [{"status": "READY", "originalUrl": url,
                       "title": {"text": art["title"][:200]},
                       "description": {"text": art.get("description", "")[:256]}}],
        }},
        "visibility": {"com.linkedin.ugc.MemberNetworkVisibility": "PUBLIC"},
    }
    headers = {"Authorization": f"Bearer {tok}", "Content-Type": "application/json",
               "X-Restli-Protocol-Version": "2.0.0", "LinkedIn-Version": "202411"}
    return _post("https://api.linkedin.com/v2/ugcPosts", payload, headers)


def devto(env, art, url):
    key = env.get("DEVTO_API_KEY")
    if not key:
        return None
    tags = [re.sub(r"[^a-z0-9]", "", t.lower()) for t in (art.get("keywords") or [])[:4]]
    payload = {"article": {
        "title": art["title"][:128],
        "published": True,
        "body_markdown": html_to_markdown(art["body"]) + f"\n\n---\n\nOriginally published at [{SITE}]({url}).",
        "canonical_url": url,
        "description": art.get("description", "")[:150],
        "tags": [t for t in tags if t],
    }}
    return _post("https://dev.to/api/articles", payload,
                 {"api-key": key, "Content-Type": "application/json"})


def hashnode(env, art, url):
    tok, pub = env.get("HASHNODE_TOKEN"), env.get("HASHNODE_PUBLICATION_ID")
    if not (tok and pub):
        return None
    query = ("mutation P($input: PublishPostInput!) { publishPost(input: $input) "
             "{ post { url } } }")
    variables = {"input": {"title": art["title"], "publicationId": pub,
                           "contentMarkdown": html_to_markdown(art["body"]) + f"\n\nOriginal: {url}",
                           "tags": [{"name": t, "slug": re.sub(r"[^a-z0-9]+", "-", t.lower())}
                                    for t in (art.get("keywords") or [])[:3]]}}
    return _post("https://gql.hashnode.com",
                 {"query": query, "variables": variables},
                 {"Authorization": tok, "Content-Type": "application/json"})


def mastodon(env, art, url):
    inst, tok = env.get("MASTODON_INSTANCE"), env.get("MASTODON_TOKEN")
    if not (inst and tok):
        return None
    return _post_form(
        f"{inst.rstrip('/')}/api/v1/statuses",
        {"status": f"{art['title']}\n\n{url}"},
        {"Authorization": f"Bearer {tok}"})


def _post_form(url, fields, headers):
    data = urllib.parse.urlencode(fields).encode()
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=45) as r:
            return r.status, r.read().decode("utf-8", "ignore")[:200]
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "ignore")[:200]
    except Exception as e:  # noqa: BLE001
        return 0, str(e)[:200]


def telegram(env, art, url):
    tok, chat = env.get("TELEGRAM_BOT_TOKEN"), env.get("TELEGRAM_CHAT_ID")
    if not (tok and chat):
        return None
    return _post_form(f"https://api.telegram.org/bot{tok}/sendMessage",
                      {"chat_id": chat, "text": caption(art, url),
                       "disable_web_page_preview": "false"},
                      {"Content-Type": "application/x-www-form-urlencoded"})


def blogger(env, art, url):
    tok, blog = env.get("BLOGGER_ACCESS_TOKEN"), env.get("BLOGGER_BLOG_ID")
    if not (tok and blog):
        return None
    payload = {"kind": "blogger#post", "title": art["title"], "content": art["body"] + f'<p><a href="{url}">Read the original</a></p>'}
    return _post(f"https://www.googleapis.com/blogger/v3/blogs/{blog}/posts/", payload,
                 {"Authorization": f"Bearer {tok}", "Content-Type": "application/json"})


PLATFORMS = [("linkedin", linkedin), ("devto", devto), ("hashnode", hashnode),
             ("mastodon", mastodon), ("telegram", telegram), ("blogger", blogger)]


def syndicate(art: dict, slug: str) -> dict:
    env = load_env()
    url = f"{SITE}/blog/{slug}"
    results = {}
    for name, fn in PLATFORMS:
        try:
            res = fn(env, art, url)
        except Exception as e:  # noqa: BLE001
            res = (0, f"exception: {e}")
        if res is None:
            results[name] = "not configured"
        else:
            code, body = res
            ok = 200 <= code < 300
            results[name] = f"ok ({code})" if ok else f"failed ({code}) {body[:120]}"
            print(f"[syndicate] {name}: {results[name]}")
    return results


if __name__ == "__main__":
    # demo/test with a tiny article
    demo = {"title": "Test", "description": "Test", "body": "<p>Hello</p>", "hashtags": ["#test"]}
    print(syndicate(demo, "test"))
