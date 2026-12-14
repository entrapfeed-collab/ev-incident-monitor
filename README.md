# Global EV Incident Monitor

Screens world news for **EV, hybrid/PHEV, e-bus and e-truck incidents**: fires (driving, charging,
parked, in garages/structures, spontaneous), post-crash fires, crashes, submersion/flood events,
entrapment/extrication and vessel (ferry/car-carrier) fires. E-bike/e-scooter incidents are kept
on a **separate micromobility list** so they do not swamp the vehicle feed.

Output, rebuilt every run:

| File | What it is |
|---|---|
| `docs/index.html` | Self-contained feed page: search, filter by vehicle class, incident type, country, date range |
| `docs/incidents.csv` | One row per incident (opens in Excel) |
| `docs/incidents.json` | Same data with every source article per incident |
| `docs/feed.xml` | RSS of vehicle incidents (no micromobility), usable in any reader or a social scheduler |
| `data/ev_incidents.sqlite` | Every screened article, kept and rejected, with the reason codes |

`docs/sample/` holds a demo build made from real headlines (see Testing below).

## Fields per incident

date first/last seen · vehicle class (passenger EV, hybrid/PHEV, bus, truck, micromobility) ·
incident types (multi-label) and a primary type · make and model when named · country (from
the text, else the outlet's country, else the news edition) · English headline plus the original ·
number of outlets reporting · **suppression/ops notes** pulled from the text (water volume,
duration, reignition, immersion/container/quarantine, special tools, toxic gas, evacuation) ·
links to every source.

## Sources (all public, no keys, no page scraping)

1. **Google News RSS search**: 26 national editions, queries written in 17 languages
   (EN, DE, FR, NL, IT, ES, PT, NO, SV, PL, ZH, JA, KO, ID, TH, VI, TR). Edit `evmon/config.py`.
2. **GDELT DOC 2.0 API**: global news index across ~65 languages.
3. **Extra RSS feeds**: add any outlet or fire-service feed to `EXTRA_FEEDS` in `evmon/config.py`.

Curated incident databases (EV FireSafe, etc.) are not pulled automatically because their terms
restrict reuse; use them alongside this feed.

## How filtering works

Each headline (plus summary when present) is scored on multilingual keyword groups: an EV signal
(EV terms, EV-only brands and models, "electric <make>"), an event type (fire/crash/water), an
event verb (caught fire, destroyed, killed, trapped, 起火, 전소…), concrete detail (responders,
place, casualties, a named make), minus points for explainer/statistics/policy/markets framing,
questions, plural "EV fires" topics and recalls. Score ≥ 5 (`MIN_SCORE`) counts as an incident.
Every kept and rejected article keeps its reason codes in the database, so tuning is easy.

**De-duplication**: reports within 4 days are clustered by normalized headline tokens (CJK
bigrams for Asian scripts), with a bonus for the same make and country and a penalty for a
different make. It errs toward keeping two reports separate rather than merging two different fires.

**Translation**: optional, via `deep-translator` (free Google Translate endpoint), cached in the
database. If it fails the run continues with the original text; filtering does not depend on it.

## Run it

**Windows**: install Python 3.11+ from python.org (tick "Add to PATH"), then double-click
`run_windows.bat`. It installs the three dependencies, runs once and opens the feed page.

**Linux/macOS**: `./run.sh`  (or `pip install -r requirements.txt && python -m evmon run`).

Options: `--lang en,de,ko` (limit languages) · `--no-gdelt` · `--no-translate` · `-v` (print
every keep/drop decision) · `--fixture file.json` (offline run from saved headlines) ·
`python -m evmon render` (rebuild outputs from the database only).

A full run makes about 85 requests and takes about 3 minutes because of polite delays.

## Schedule it

- **GitHub Actions** (free): put this folder in a repository and the workflow in
  `.github/workflows/evmon.yml` runs every 6 hours and commits the updated `docs/` and database.
  Turn on GitHub Pages for `docs/` to get a live web page.
- **Windows Task Scheduler**: point a task at `run_windows.bat` (remove the last line if you don't
  want the page to open).
- **cron**: `17 */6 * * * /path/to/ev-incident-monitor/run.sh >> /tmp/evmon.log 2>&1`

## Testing

`python -m pytest tests` runs the filter against real headlines collected on 2026-12-14:

- `tests/real_headlines_2026-12.json`: 62 headlines (EN, DE, FR, ZH, KO), used to tune the rules.
- `tests/heldout_headlines_2026-12.json`: 32 different headlines scored before any further tuning:
  precision 100%, recall 75% (missed "electric Mercedes", a Xiaomi crash without a model name, a
  Spanish "explotó" headline and a Switch Mobility bus). Those four gaps were then fixed.

Expect lower precision on a live feed than on these sets: news volume is larger and messier.
Check `drop`/`KEEP` lines with `-v` after the first runs and adjust the term lists.

## Limits

- Headline-level screening: it does not open article pages, so suppression notes appear only when
  the headline or RSS summary carries them (GDELT gives titles only).
- Google News links are Google redirect links; they open the original article in a browser.
- Country is a best guess when the text names no place.
- Chinese 电动车/電動車 often means e-bike/e-scooter; alone it is routed to micromobility.
