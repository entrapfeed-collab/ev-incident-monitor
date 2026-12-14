"""News sources: Google News RSS (per edition/language), GDELT DOC 2.0, extra RSS feeds.

All sources are public RSS/JSON endpoints. No page scraping, no logins, no keys.
Each source yields plain dicts with a common shape (see `_item`).
"""
from __future__ import annotations

import calendar
import json
import logging
import time
import urllib.parse
from datetime import datetime, timezone
from html import unescape
import re

import feedparser
import requests

from . import config

log = logging.getLogger("evmon.sources")
_session = requests.Session()
_session.headers["User-Agent"] = config.USER_AGENT


def _item(source, title, url, published, summary="", outlet="", lang="", gl="", country="", query=""):
    return {
        "source": source, "title": (title or "").strip(), "url": url, "published": published,
        "summary": _strip_html(summary)[:1200], "outlet": outlet, "lang": lang, "edition": gl,
        "source_country": country, "query": query,
    }


def _strip_html(s: str) -> str:
    return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", s or ""))).strip()


def _ts(struct) -> str:
    if not struct:
        return datetime.now(timezone.utc).isoformat(timespec="seconds")
    return datetime.fromtimestamp(calendar.timegm(struct), tz=timezone.utc).isoformat(timespec="seconds")


def _get(url, timeout=25):
    r = _session.get(url, timeout=timeout)
    if r.status_code == 429:      # rate limited: wait once, then try again
        time.sleep(20)
        r = _session.get(url, timeout=timeout)
    r.raise_for_status()
    return r


def google_news(edition: dict, query: str):
    q = f"{query} {config.RECENCY}".strip()
    url = ("https://news.google.com/rss/search?" + urllib.parse.urlencode(
        {"q": q, "hl": edition["hl"], "gl": edition["gl"], "ceid": edition["ceid"]}))
    feed = feedparser.parse(_get(url).content)
    for e in feed.entries:
        title = e.get("title", "")
        outlet = (e.get("source") or {}).get("title", "")
        # Google appends " - Outlet" to titles
        if outlet and title.endswith(" - " + outlet):
            title = title[: -len(outlet) - 3]
        # Google's summary is usually just the headline plus the outlet name, which
        # causes false hits (an outlet called "Drive Tesla" is not a Tesla). Drop it then.
        summary = _strip_html(e.get("summary", ""))
        if not summary or summary.startswith(title[:40]) or (outlet and summary.endswith(outlet)):
            summary = ""
        yield _item("google_news", title, e.get("link"), _ts(e.get("published_parsed")),
                    summary, outlet, edition["lang"], edition["gl"], "", query)


def gdelt(query: str):
    params = {"query": query, "mode": "artlist", "format": "json", "sort": "datedesc",
              "maxrecords": config.GDELT_MAX_RECORDS, "timespan": config.GDELT_TIMESPAN}
    url = "https://api.gdeltproject.org/api/v2/doc/doc?" + urllib.parse.urlencode(params)
    r = None
    for wait in (0, 15, 45):      # GDELT allows roughly one request per 5 s and answers 429 if pushed
        time.sleep(wait)
        try:
            r = _get(url, timeout=40)
            break
        except requests.HTTPError as exc:
            if exc.response is None or exc.response.status_code != 429:
                raise
    if r is None:
        raise RuntimeError("GDELT kept answering 429 Too Many Requests")
    try:
        data = r.json()
    except json.JSONDecodeError:
        log.warning("GDELT returned non-JSON (often a rate-limit message): %s", r.text[:120])
        return
    for a in data.get("articles", []):
        seen = a.get("seendate", "")
        try:
            published = datetime.strptime(seen, "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)\
                .isoformat(timespec="seconds")
        except ValueError:
            published = datetime.now(timezone.utc).isoformat(timespec="seconds")
        yield _item("gdelt", a.get("title", ""), a.get("url"), published, "", a.get("domain", ""),
                    _gdelt_lang(a.get("language", "")), "", a.get("sourcecountry", ""), query)


_GDELT_LANGS = {"english": "en", "german": "de", "french": "fr", "spanish": "es", "italian": "it",
                "portuguese": "pt", "dutch": "nl", "norwegian": "no", "swedish": "sv", "polish": "pl",
                "chinese": "zh", "japanese": "ja", "korean": "ko", "indonesian": "id", "thai": "th",
                "vietnamese": "vi", "turkish": "tr", "russian": "ru", "danish": "da", "finnish": "fi"}


def _gdelt_lang(name: str) -> str:
    return _GDELT_LANGS.get((name or "").lower(), (name or "")[:2].lower())


def extra_feed(feed_cfg: dict):
    feed = feedparser.parse(_get(feed_cfg["url"]).content)
    for e in feed.entries:
        yield _item("rss:" + feed_cfg.get("name", "feed"), e.get("title", ""), e.get("link"),
                    _ts(e.get("published_parsed") or e.get("updated_parsed")), e.get("summary", ""),
                    feed_cfg.get("name", ""), feed_cfg.get("lang", "en"))


def collect(use_google=True, use_gdelt=True, use_extra=True, languages=None):
    """Run every configured query. Failures are logged and skipped, never fatal."""
    stats = {"requests": 0, "errors": 0, "items": 0}
    out = []
    if use_google:
        for ed in config.GOOGLE_NEWS_EDITIONS:
            if languages and ed["lang"] not in languages:
                continue
            for q in config.QUERIES.get(ed["lang"], []):
                stats["requests"] += 1
                try:
                    got = list(google_news(ed, q))
                    out.extend(got)
                    log.info("google %s %-5s %3d items  %s", ed["gl"], ed["lang"], len(got), q[:60])
                except Exception as exc:  # network, HTTP 429/503, parse
                    stats["errors"] += 1
                    log.warning("google %s failed: %s", ed["gl"], exc)
                time.sleep(config.REQUEST_DELAY_SECONDS)
    if use_gdelt:
        for q in config.GDELT_QUERIES:
            stats["requests"] += 1
            try:
                got = list(gdelt(q))
                out.extend(got)
                log.info("gdelt %3d items  %s", len(got), q[:60])
            except Exception as exc:
                stats["errors"] += 1
                log.warning("gdelt failed: %s", exc)
            time.sleep(config.GDELT_DELAY_SECONDS)
    if use_extra:
        for f in config.EXTRA_FEEDS:
            stats["requests"] += 1
            try:
                out.extend(extra_feed(f))
            except Exception as exc:
                stats["errors"] += 1
                log.warning("feed %s failed: %s", f.get("name"), exc)
    stats["items"] = len(out)
    return out, stats


def load_fixture(path: str):
    """Offline input: a JSON list of items in the same shape (for tests/demos)."""
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    return [_item(d.get("source", "fixture"), d["title"], d.get("url", ""),
                  d.get("published") or datetime.now(timezone.utc).isoformat(timespec="seconds"),
                  d.get("summary", ""), d.get("outlet", ""), d.get("lang", "en"),
                  d.get("edition", ""), d.get("source_country", "")) for d in data]
