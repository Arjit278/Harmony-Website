"""Cloudflare Pages serves pretty URLs (/blog/foo, not /blog/foo.html).

Normalise every generated/canonical/internal URL to the final form so we never
emit links that 308-redirect.
"""
from __future__ import annotations

import re

_INDEX = re.compile(r'([^"\'\s>]*)/index\.html(?=["\'<>\s])')
_HTML = re.compile(r'(?<=[A-Za-z0-9_-])\.html(?=["\'<>\s])')


def normalize_urls(s: str) -> str:
    s = _INDEX.sub(r"\1/", s)
    s = _HTML.sub("", s)
    return s
