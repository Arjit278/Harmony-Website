#!/usr/bin/env python3
"""One-time LinkedIn OAuth helper for automatic article sharing.

Prerequisites (create an app at https://www.linkedin.com/developers/apps):
  - add the "Share on LinkedIn" product (scope w_member_social)
  - add your redirect URI under Auth
  - put these in the project .env:
        LINKEDIN_CLIENT_ID=...
        LINKEDIN_CLIENT_SECRET=...
        LINKEDIN_REDIRECT_URI=https://www.harmony-business-intelligence.xyz/callback

Usage:
  python automation/linkedin_auth.py            # prints the consent URL
  python automation/linkedin_auth.py --code XXX # exchanges code, writes tokens to .env

After that the 11:00 job posts every new article to your LinkedIn profile.
Access tokens last ~60 days; re-run when it expires.
"""
from __future__ import annotations

import argparse
import json
import secrets
import sys
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENV = ROOT.parent / ".env"
SCOPE = "openid profile w_member_social"


def load_env() -> dict:
    env = {}
    if ENV.exists():
        for line in ENV.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if "=" in line and not line.startswith("#"):
                k, v = line.split("=", 1)
                env[k.strip()] = v.strip().strip('"').strip("'")
    return env


def save_env(pairs: dict) -> None:
    lines = ENV.read_text(encoding="utf-8").splitlines() if ENV.exists() else []
    keys = set(pairs)
    out = [l for l in lines if l.split("=", 1)[0].strip() not in keys]
    out += [f"{k}={v}" for k, v in pairs.items()]
    ENV.write_text("\n".join(out) + "\n", encoding="utf-8")


def consent_url(env: dict) -> str:
    q = urllib.parse.urlencode({
        "response_type": "code", "client_id": env["LINKEDIN_CLIENT_ID"],
        "redirect_uri": env["LINKEDIN_REDIRECT_URI"],
        "scope": SCOPE, "state": secrets.token_hex(8),
    })
    return "https://www.linkedin.com/oauth/v2/authorization?" + q


def exchange(env: dict, code: str) -> dict:
    data = urllib.parse.urlencode({
        "grant_type": "authorization_code", "code": code,
        "redirect_uri": env["LINKEDIN_REDIRECT_URI"],
        "client_id": env["LINKEDIN_CLIENT_ID"],
        "client_secret": env["LINKEDIN_CLIENT_SECRET"],
    }).encode()
    req = urllib.request.Request("https://www.linkedin.com/oauth/v2/accessToken", data=data,
                                 headers={"Content-Type": "application/x-www-form-urlencoded"})
    tok = json.load(urllib.request.urlopen(req, timeout=30))
    req = urllib.request.Request("https://api.linkedin.com/v2/userinfo",
                                 headers={"Authorization": f"Bearer {tok['access_token']}"})
    me = json.load(urllib.request.urlopen(req, timeout=30))
    return {"token": tok["access_token"], "refresh": tok.get("refresh_token", ""),
            "sub": me.get("sub", ""), "name": me.get("name", "")}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--code")
    args = ap.parse_args()
    env = load_env()
    missing = [k for k in ("LINKEDIN_CLIENT_ID", "LINKEDIN_CLIENT_SECRET", "LINKEDIN_REDIRECT_URI") if not env.get(k)]
    if missing:
        print("Missing in .env: " + ", ".join(missing), file=sys.stderr)
        print("Add them from https://www.linkedin.com/developers/apps then re-run.", file=sys.stderr)
        return 1
    if not args.code:
        print("1) Open this URL and approve access:\n")
        print(consent_url(env))
        print("\n2) Copy the ?code=... value from the redirect and run:\n")
        print("   python automation/linkedin_auth.py --code <CODE>")
        return 0
    res = exchange(env, args.code)
    save_env({"LINKEDIN_ACCESS_TOKEN": res["token"],
              "LINKEDIN_AUTHOR_URN": f"urn:li:person:{res['sub']}",
              "LINKEDIN_REFRESH_TOKEN": res["refresh"]})
    print(f"Connected LinkedIn as {res['name']} ({res['sub']}). Tokens saved to .env.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
