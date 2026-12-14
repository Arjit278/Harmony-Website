#!/usr/bin/env python3
"""Backlink engine: syndication tracking, link verification, submission queue.

Two kinds of backlink are handled:

1. **Automated** - the channels in syndicate.py (DEV.to, Hashnode, Mastodon,
   Telegram, Blogger, LinkedIn). They run only when their credential exists in
   ``.env``; every successful post is recorded here and re-checked later to
   confirm the link is still live.

2. **Queued** - directories and communities that require a human (Product Hunt,
   G2, AlternativeTo, AI-tool directories...). This module turns the curated
   list in ``backlink_targets.json`` into a copy-paste queue with the exact
   text to submit, and tracks what has been done.

Run:
  python automation/backlinks.py --status
  python automation/backlinks.py --queue
  python automation/backlinks.py --verify
  python automation/backlinks.py --mark producthunt=live
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import datetime as dt
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import seo_common as C  # noqa: E402

HERE = Path(__file__).resolve().parent
TARGETS_FILE = HERE / "backlink_targets.json"
STATE_FILE = C.DATA / "backlinks.json"

CHANNEL_CREDS = {
    "linkedin": ("LINKEDIN_ACCESS_TOKEN", "LINKEDIN_AUTHOR_URN"),
    "devto": ("DEVTO_API_KEY",),
    "hashnode": ("HASHNODE_TOKEN", "HASHNODE_PUBLICATION_ID"),
    "mastodon": ("MASTODON_INSTANCE", "MASTODON_TOKEN"),
    "telegram": ("TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID"),
    "blogger": ("BLOGGER_ACCESS_TOKEN", "BLOGGER_BLOG_ID"),
}

_OK_URL = re.compile(r"https?://[^\s\"'<>)]+")


def load_targets() -> list[dict]:
    return C.load_json(TARGETS_FILE, {}).get("targets", [])


def load_assets() -> dict:
    return C.load_json(TARGETS_FILE, {}).get("assets", {})


def load_state() -> dict:
    st = C.load_json(STATE_FILE, {})
    if not isinstance(st, dict):
        st = {}
    st.setdefault("posts", [])
    st.setdefault("targets", {})
    st.setdefault("updated", "")
    return st


def save_state(st: dict) -> None:
    st["updated"] = dt.date.today().isoformat()
    C.save_json(STATE_FILE, st)


# --------------------------------------------------------------------------- #
# automated channels
# --------------------------------------------------------------------------- #
def channel_status() -> dict[str, dict]:
    env = C.load_env()
    out = {}
    for ch, keys in CHANNEL_CREDS.items():
        missing = [k for k in keys if not env.get(k)]
        out[ch] = {"configured": not missing, "missing": missing}
    return out


def record_syndication(slug: str, site_url: str, results: dict) -> list[dict]:
    """Store one row per channel attempt. ``results`` is syndicate()'s dict."""
    st = load_state()
    today = dt.date.today().isoformat()
    rows = []
    for channel, value in results.items():
        ok = str(value).startswith("ok")
        m = _OK_URL.search(str(value))
        row = {
            "slug": slug,
            "site_url": site_url,
            "channel": channel,
            "status": "posted" if ok else ("skipped" if "not configured" in str(value) else "failed"),
            "detail": str(value)[:300],
            "external_url": m.group(0) if m and ok else "",
            "posted": today,
            "checked": "",
            "backlink_ok": None,
        }
        # replace an earlier row for the same slug+channel so re-runs stay clean
        st["posts"] = [p for p in st["posts"]
                       if not (p.get("slug") == slug and p.get("channel") == channel)]
        st["posts"].append(row)
        rows.append(row)
    save_state(st)
    return rows


def _check(row: dict) -> dict:
    url = row.get("external_url")
    row["checked"] = dt.date.today().isoformat()
    if not url:
        row["backlink_ok"] = None
        return row
    code, body = C.http_get(url, timeout=25)
    if code == 0:
        row["backlink_ok"] = None
        row["detail"] = f"unreachable: {body[:120]}"
        return row
    if code in (403, 429):
        row["backlink_ok"] = None
        row["detail"] = f"HTTP {code} (blocked checker - open manually)"
        return row
    has_link = C.HOST in body
    row["backlink_ok"] = bool(code == 200 and has_link)
    if code != 200:
        row["detail"] = f"HTTP {code}"
    elif not has_link:
        row["detail"] = "live but link to site not found (canonical may be missing)"
    else:
        row["detail"] = "live backlink confirmed"
    return row


def verify(limit: int = 40) -> list[dict]:
    st = load_state()
    rows = [r for r in st["posts"] if r.get("status") == "posted"][-limit:]
    if not rows:
        return []
    with cf.ThreadPoolExecutor(max_workers=6) as ex:
        checked = list(ex.map(_check, rows))
    by_key = {(r["slug"], r["channel"]): r for r in checked}
    st["posts"] = [by_key.get((p["slug"], p["channel"]), p) for p in st["posts"]]
    save_state(st)
    return checked


# --------------------------------------------------------------------------- #
# manual queue
# --------------------------------------------------------------------------- #
def queue() -> Path:
    C.ensure_dirs()
    st = load_state()
    assets = load_assets()
    targets = load_targets()
    done = st.get("targets", {})

    pending = [t for t in targets
               if done.get(t["id"], {}).get("status", "todo") in ("todo", "rejected")]
    order = {"high": 0, "medium": 1, "low": 2}
    effort = {"low": 0, "medium": 1, "high": 2}
    pending.sort(key=lambda t: (order.get(t["quality"], 3), effort.get(t["effort"], 3)))

    lines = [
        f"# Backlink submission queue — {dt.date.today().isoformat()}",
        "",
        f"{len(pending)} pending · {len(targets) - len(pending)} already handled.",
        "Submit top to bottom. Each takes 2-10 minutes. Copy the block below.",
        "",
        "## Copy-paste listing block",
        "",
        "```",
        f"Name: {assets.get('name','Harmony AI')}",
        f"Tagline (60): {assets.get('tagline','')}",
        f"Short (160): {assets.get('short','')}",
        f"Long (500): {assets.get('long','')}",
        f"Categories: {', '.join(assets.get('categories', []))}",
        f"Tags: {', '.join(assets.get('tags', []))}",
        f"Website: {assets.get('key_urls', {}).get('home', C.SITE)}",
        f"Free tools: {assets.get('key_urls', {}).get('tools', C.SITE + '/tools/')}",
        f"Blog: {assets.get('key_urls', {}).get('blog', C.SITE + '/blog/')}",
        "```",
        "",
        "## Pending targets",
        "",
    ]
    for t in pending:
        lines += [
            f"### [ ] {t['name']} · {t['quality']} quality · {t['effort']} effort",
            f"- Submit: {t['submit_url']}",
            f"- Needs: {t['requires']}",
            f"- Notes: {t['notes']}",
            f"- After submitting: `python automation/backlinks.py --mark {t['id']}=submitted`",
            "",
        ]
    lines += ["## Already handled", ""]
    for t in targets:
        s = done.get(t["id"], {})
        if s.get("status") and s["status"] not in ("todo",):
            lines.append(f"- {t['name']}: {s['status']} ({s.get('updated','')})")
    path = C.REPORTS / f"backlink_queue_{dt.date.today().isoformat()}.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def mark(target_id: str, status: str) -> bool:
    st = load_state()
    ids = {t["id"] for t in load_targets()}
    if target_id not in ids:
        return False
    st["targets"][target_id] = {"status": status, "updated": dt.date.today().isoformat()}
    save_state(st)
    return True


def summary() -> dict:
    st = load_state()
    chans = channel_status()
    posted = [p for p in st["posts"] if p.get("status") == "posted"]
    verified = [p for p in posted if p.get("backlink_ok") is True]
    targets = load_targets()
    done = st.get("targets", {})
    live_targets = [t for t in targets if done.get(t["id"], {}).get("status") == "live"]
    return {
        "channels_configured": [c for c, v in chans.items() if v["configured"]],
        "channels_missing": {c: v["missing"] for c, v in chans.items() if not v["configured"]},
        "posts_recorded": len(posted),
        "backlinks_verified": len(verified),
        "targets_total": len(targets),
        "targets_live": len(live_targets),
        "targets_pending": len([t for t in targets
                                if done.get(t["id"], {}).get("status", "todo") == "todo"]),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--status", action="store_true")
    ap.add_argument("--queue", action="store_true")
    ap.add_argument("--verify", action="store_true")
    ap.add_argument("--mark", default=None, help="target_id=status")
    args = ap.parse_args()

    if args.mark:
        k, _, v = args.mark.partition("=")
        print("ok" if mark(k.strip(), v.strip() or "done") else f"unknown target {k}")
        return 0
    if args.verify:
        rows = verify()
        ok = sum(1 for r in rows if r.get("backlink_ok"))
        print(f"[backlinks] checked {len(rows)} posts, {ok} confirmed")
        for r in rows:
            print(f"  {r['channel']:9} {r['status']:8} {r['detail'][:90]}")
        return 0
    if args.queue:
        p = queue()
        print(f"[backlinks] queue -> {p}")
        return 0

    s = summary()
    print(json.dumps(s, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
