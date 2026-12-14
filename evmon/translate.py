"""Optional translation to English.

Uses deep-translator's free Google Translate backend when installed and reachable.
If it is missing or fails, the original text is kept and the item is marked
untranslated; filtering still works because the keyword lists are multilingual.
Results are cached in the SQLite database so each headline is translated once.
"""
from __future__ import annotations

import logging
import time

log = logging.getLogger("evmon.translate")

try:
    from deep_translator import GoogleTranslator  # type: ignore
except Exception:  # pragma: no cover
    GoogleTranslator = None

_LANG_MAP = {"zh": "zh-TW", "no": "no", "he": "iw"}
_disabled = False


def available() -> bool:
    return GoogleTranslator is not None and not _disabled


def to_english(text: str, lang: str, cache) -> tuple[str, bool]:
    """Return (english_text, translated?)."""
    global _disabled
    if not text or lang in ("en", ""):
        return text, False
    hit = cache.get_translation(text)
    if hit is not None:
        return hit, True
    if not available():
        return text, False
    last = None
    for wait in (0.4, 5, 20):     # polite pacing, then back off on rate limits
        time.sleep(wait)
        try:
            out = GoogleTranslator(source="auto", target="en").translate(text[:4500]) or text
            cache.put_translation(text, out)
            return out, True
        except Exception as exc:
            last = exc
    log.warning("translation unavailable, continuing without it: %s", last)
    _disabled = True              # stop hammering a dead endpoint this run
    return text, False
