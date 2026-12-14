"""SQLite storage plus cross-outlet de-duplication into incidents."""
from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from datetime import datetime, timedelta, timezone

from . import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS articles (
  id TEXT PRIMARY KEY, url TEXT, title TEXT, title_en TEXT, summary TEXT, outlet TEXT,
  source TEXT, lang TEXT, edition TEXT, source_country TEXT, published TEXT, fetched TEXT,
  score INTEGER, is_incident INTEGER, is_recall INTEGER, category TEXT, types TEXT,
  primary_type TEXT, make TEXT, model TEXT, suppression TEXT, country TEXT, country_source TEXT,
  reasons TEXT, translated INTEGER, incident_id INTEGER
);
CREATE INDEX IF NOT EXISTS ix_art_incident ON articles(incident_id);
CREATE TABLE IF NOT EXISTS incidents (
  id INTEGER PRIMARY KEY AUTOINCREMENT, first_seen TEXT, last_seen TEXT, headline TEXT,
  headline_orig TEXT, lang TEXT, category TEXT, primary_type TEXT, types TEXT, make TEXT,
  model TEXT, country TEXT, suppression TEXT, n_reports INTEGER, tokens TEXT
);
CREATE TABLE IF NOT EXISTS translations (src TEXT PRIMARY KEY, en TEXT);
CREATE TABLE IF NOT EXISTS runs (
  started TEXT, finished TEXT, requests INTEGER, errors INTEGER, items INTEGER,
  new_articles INTEGER, new_incidents INTEGER
);
"""

STOP = set("""a an the of in on at to for from by with and or but is are was were be been after
before as into over near off up down out its it this that these those who what when where why how
car cars vehicle vehicles electric ev evs fire fires blaze crash says said police news video photos
update new one two three man woman driver after into via amid local""".split())


def article_id(item) -> str:
    key = (item.get("url") or "") + "|" + (item.get("title") or "")
    return hashlib.sha1(key.encode("utf-8")).hexdigest()[:16]


def tokens(text: str) -> set[str]:
    t = (text or "").lower()
    words = {w for w in re.findall(r"[a-z0-9À-ɏ\-]{3,}", t) if w not in STOP}
    # CJK/Hangul/Thai: character bigrams
    for chunk in re.findall(r"[぀-ヿ㐀-鿿가-힯฀-๿]+", t):
        words |= {chunk[i:i + 2] for i in range(len(chunk) - 1)}
    return words


def jaccard(a: set, b: set) -> float:
    return len(a & b) / len(a | b) if a and b else 0.0


class Store:
    def __init__(self, path: str):
        self.db = sqlite3.connect(path)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)

    # translation cache -------------------------------------------------------
    def get_translation(self, src):
        r = self.db.execute("SELECT en FROM translations WHERE src=?", (src,)).fetchone()
        return r[0] if r else None

    def put_translation(self, src, en):
        self.db.execute("INSERT OR REPLACE INTO translations VALUES (?,?)", (src, en))

    # articles -----------------------------------------------------------------
    def has_article(self, aid) -> bool:
        return self.db.execute("SELECT 1 FROM articles WHERE id=?", (aid,)).fetchone() is not None

    def has_title(self, title) -> bool:
        return self.db.execute("SELECT 1 FROM articles WHERE title=?", (title,)).fetchone() is not None

    def add_article(self, item, a, title_en, translated) -> int | None:
        aid = article_id(item)
        incident_id = None
        if a.is_incident:
            incident_id = self._attach_to_incident(item, a, title_en)
        self.db.execute(
            "INSERT OR IGNORE INTO articles VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (aid, item["url"], item["title"], title_en, item["summary"], item["outlet"], item["source"],
             item["lang"], item["edition"], item["source_country"], item["published"],
             datetime.now(timezone.utc).isoformat(timespec="seconds"), a.score, int(a.is_incident),
             int(a.is_recall), a.category, json.dumps(a.incident_types), a.primary_type, a.make,
             a.model, json.dumps(a.suppression_notes), a.country, a.country_source,
             json.dumps(a.reasons), int(translated), incident_id))
        return incident_id

    # incidents / dedup ----------------------------------------------------------
    def _attach_to_incident(self, item, a, title_en) -> int:
        toks = tokens(title_en) | tokens(item["title"])
        pub = _parse(item["published"])
        lo = (pub - timedelta(days=config.DEDUP_WINDOW_DAYS)).isoformat()
        hi = (pub + timedelta(days=config.DEDUP_WINDOW_DAYS)).isoformat()
        best, best_sim = None, 0.0
        for row in self.db.execute(
                "SELECT * FROM incidents WHERE last_seen>=? AND first_seen<=?", (lo, hi)):
            # e-bikes and scooters never merge with cars, buses or trucks
            if (row["category"] == "micromobility") != (a.category == "micromobility"):
                continue
            sim = jaccard(toks, set(json.loads(row["tokens"])))
            if a.make and row["make"] == a.make:
                sim += 0.10
            if a.country and row["country"] == a.country:
                sim += 0.06
            if row["make"] and a.make and row["make"] != a.make:
                sim -= 0.25
            if sim > best_sim:
                best, best_sim = row, sim
        if best is not None and best_sim >= config.DEDUP_SIMILARITY:
            self._merge(best, item, a, toks)
            return best["id"]
        cur = self.db.execute(
            "INSERT INTO incidents (first_seen,last_seen,headline,headline_orig,lang,category,"
            "primary_type,types,make,model,country,suppression,n_reports,tokens) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,1,?)",
            (item["published"], item["published"], title_en or item["title"], item["title"],
             item["lang"], a.category, a.primary_type, json.dumps(a.incident_types), a.make, a.model,
             a.country, json.dumps(a.suppression_notes), json.dumps(sorted(toks))))
        return cur.lastrowid

    def _merge(self, row, item, a, toks):
        types = list(dict.fromkeys(json.loads(row["types"]) + a.incident_types))
        supp = list(dict.fromkeys(json.loads(row["suppression"]) + a.suppression_notes))[:8]
        headline = row["headline"]
        if row["lang"] != "en" and item["lang"] == "en":   # prefer an English original headline
            headline = item["title"]
        self.db.execute(
            "UPDATE incidents SET first_seen=min(first_seen,?), last_seen=max(last_seen,?),"
            "headline=?, types=?, make=coalesce(nullif(make,''),?), model=coalesce(nullif(model,''),?),"
            "country=coalesce(nullif(country,''),?), suppression=?, n_reports=n_reports+1, tokens=? "
            "WHERE id=?",
            (item["published"], item["published"], headline, json.dumps(types), a.make, a.model,
             a.country, json.dumps(supp), json.dumps(sorted(set(json.loads(row["tokens"])) | toks)),
             row["id"]))

    def log_run(self, started, stats, new_articles, new_incidents):
        self.db.execute("INSERT INTO runs VALUES (?,?,?,?,?,?,?)",
                        (started, datetime.now(timezone.utc).isoformat(timespec="seconds"),
                         stats.get("requests", 0), stats.get("errors", 0), stats.get("items", 0),
                         new_articles, new_incidents))

    def commit(self):
        self.db.commit()

    # read-out -----------------------------------------------------------------
    def incidents(self, days=None, include_micromobility=True):
        q = "SELECT * FROM incidents"
        args = []
        if days:
            q += " WHERE last_seen>=?"
            args.append((datetime.now(timezone.utc) - timedelta(days=days)).isoformat())
        q += " ORDER BY first_seen DESC"
        out = []
        for r in self.db.execute(q, args):
            if not include_micromobility and r["category"] == "micromobility":
                continue
            d = dict(r)
            d["types"] = json.loads(d["types"])
            d["suppression"] = json.loads(d["suppression"])
            d.pop("tokens", None)
            d["sources"] = [dict(s) for s in self.db.execute(
                "SELECT title, title_en, url, outlet, lang, published FROM articles "
                "WHERE incident_id=? ORDER BY published", (r["id"],))]
            out.append(d)
        return out


def _parse(ts: str) -> datetime:
    try:
        d = datetime.fromisoformat(ts.replace("Z", "+00:00"))
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except Exception:
        return datetime.now(timezone.utc)
