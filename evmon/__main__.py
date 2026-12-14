"""Command line entry point.

    python -m evmon run                 # collect from all sources, update DB, rebuild outputs
    python -m evmon run --fixture f.json  # offline run from a saved list of headlines
    python -m evmon render              # rebuild outputs from the DB only
    python -m evmon run --lang en,de    # limit Google News to some languages
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from datetime import datetime, timezone

from . import classify, config, dedup, render, sources, translate
from .store import Store, article_id

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def process(items, store: Store, verbose=False):
    new_articles = new_incidents_before = 0
    before = store.db.execute("SELECT count(*) FROM incidents").fetchone()[0]
    kept = rejected = dup = 0
    for it in items:
        if not it["title"]:
            continue
        aid = article_id(it)
        if store.has_article(aid) or store.has_title(it["title"]):
            dup += 1
            continue
        text = f'{it["title"]} {it["summary"]}'
        # Screen on the original text first (keyword lists are multilingual) and only
        # translate likely candidates, so the free translator is not rate-limited.
        a = classify.assess(text, "", it["edition"], it["source_country"], it["lang"])
        title_en, translated = it["title"], False
        if it["lang"] not in ("en", "") and (a.is_incident or a.score >= 3):
            title_en, translated = translate.to_english(it["title"], it["lang"], store)
            if translated:
                a = classify.assess(text, title_en, it["edition"], it["source_country"], it["lang"])
        store.add_article(it, a, title_en, translated)
        new_articles += 1
        if a.is_incident:
            kept += 1
        else:
            rejected += 1
        if verbose:
            print(f"{'KEEP' if a.is_incident else 'drop'} {a.score:>2} {a.category[:12]:12} "
                  f"{a.primary_type[:24]:24} {it['title'][:90]}")
    # merge the same event reported in different words or languages
    merged = dedup.consolidate(store.db)
    if verbose and merged:
        print(f"merged {merged} duplicate incidents across languages")
    after = store.db.execute("SELECT count(*) FROM incidents").fetchone()[0]
    store.commit()
    return {"new_articles": new_articles, "kept": kept, "rejected": rejected,
            "already_seen": dup, "new_incidents": after - before}


def reclassify(store: Store) -> int:
    """Update stored incident reports with the current make, country and type rules."""
    rows = store.db.execute("SELECT * FROM articles WHERE incident_id IS NOT NULL").fetchall()
    for r in rows:
        a = classify.assess(f'{r["title"]} {r["summary"] or ""}',
                            r["title_en"] if r["translated"] else "", r["edition"] or "",
                            r["source_country"] or "", r["lang"] or "")
        store.db.execute(
            "UPDATE articles SET category=?, types=?, primary_type=?, make=?, model=?, country=?, "
            "country_source=? WHERE id=?",
            (a.category, json.dumps(a.incident_types), a.primary_type, a.make, a.model, a.country,
             a.country_source, r["id"]))
    for (iid,) in store.db.execute("SELECT id FROM incidents").fetchall():
        dedup._recompute(store.db, iid)
    return len(rows)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="evmon")
    ap.add_argument("cmd", choices=["run", "render", "reclassify"],
                    help="reclassify: re-apply the current rules to stored articles, then re-merge")
    ap.add_argument("--db", default=os.path.join(ROOT, "data", "ev_incidents.sqlite"))
    ap.add_argument("--out", default=os.path.join(ROOT, "docs"))
    ap.add_argument("--fixture", help="offline JSON list of headlines instead of live sources")
    ap.add_argument("--lang", help="comma list of languages for Google News (default all)")
    ap.add_argument("--no-gdelt", action="store_true")
    ap.add_argument("--no-google", action="store_true")
    ap.add_argument("--no-translate", action="store_true")
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO if args.verbose else logging.WARNING,
                        format="%(levelname)s %(name)s: %(message)s")
    if args.no_translate:
        translate._disabled = True
    os.makedirs(os.path.dirname(args.db), exist_ok=True)
    store = Store(args.db)
    started = datetime.now(timezone.utc).isoformat(timespec="seconds")
    stats = {}
    if args.cmd == "run":
        if args.fixture:
            items, stats = sources.load_fixture(args.fixture), {"requests": 0, "errors": 0}
            stats["items"] = len(items)
        else:
            langs = set(args.lang.split(",")) if args.lang else None
            items, stats = sources.collect(not args.no_google, not args.no_gdelt, True, langs)
        res = process(items, store, args.verbose)
        store.log_run(started, stats, res["new_articles"], res["new_incidents"])
        store.commit()
        print(f"fetched {stats.get('items', 0)} items from {stats.get('requests', 0)} requests "
              f"({stats.get('errors', 0)} errors); new articles {res['new_articles']}: "
              f"{res['kept']} incident reports, {res['rejected']} filtered out, "
              f"{res['already_seen']} already seen; {res['new_incidents']} new incidents after de-dup")
        if stats.get("requests") and stats.get("errors") == stats.get("requests"):
            print("WARNING: every source request failed (network blocked?)", file=sys.stderr)
    if args.cmd == "reclassify":
        n = reclassify(store)
        print(f"re-applied rules to {n} stored incident reports; "
              f"merged {dedup.consolidate(store.db, lookback_days=config.FEED_DAYS)} duplicates")
        store.commit()
    incidents = store.incidents(days=config.FEED_DAYS)
    render.write_all(incidents, args.out, stats)
    print(f"wrote {len(incidents)} incidents to {args.out}/index.html, incidents.json, "
          f"incidents.csv, feed.xml")


if __name__ == "__main__":
    main()
