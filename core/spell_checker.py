"""
Spell checking via the LanguageTool public HTTP API.

Results are persisted in data/{proj}/spell_cache.json, keyed by a SHA-256
hash of the sentence text, so each unique sentence is only ever sent to the
API once.

Cache entry format:
  {
    "<sha256_hex>": {
      "sentence": "<original text>",
      "errors": [
        {
          "message":     "...",
          "short":       "...",
          "offset":      <int>,
          "length":      <int>,
          "replacements": ["...", ...],
          "rule_id":     "..."
        },
        ...
      ],
      "clean": <bool>,       # True iff errors list is empty
      "checked_at": "<ISO datetime>"
    }
  }
"""

import hashlib
import json
import os
from datetime import datetime, timezone

# ---------------------------------------------------------------------------
# Cache file path — set by resource_handler.init()
# ---------------------------------------------------------------------------
SPELL_CACHE_FILE = None

LANGUAGETOOL_URL = "https://api.languagetool.org/v2/check"
_REQUEST_TIMEOUT = 10  # seconds


# ---------------------------------------------------------------------------
# Cache I/O
# ---------------------------------------------------------------------------

def _sentence_key(sentence: str) -> str:
    return hashlib.sha256(sentence.strip().encode("utf-8")).hexdigest()


def _load_cache() -> dict:
    if not SPELL_CACHE_FILE:
        return {}
    try:
        with open(SPELL_CACHE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def _save_cache(cache: dict) -> None:
    if not SPELL_CACHE_FILE:
        return
    os.makedirs(os.path.dirname(SPELL_CACHE_FILE), exist_ok=True)
    with open(SPELL_CACHE_FILE, "w", encoding="utf-8") as f:
        json.dump(cache, f, indent=2, ensure_ascii=False)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def is_cached(sentence: str) -> bool:
    """Return True if this sentence already has a cached result."""
    key = _sentence_key(sentence)
    return key in _load_cache()


def get_cached_result(sentence: str):
    """Return the cached entry dict, or None if not yet checked."""
    key = _sentence_key(sentence)
    return _load_cache().get(key)


def check_sentence(sentence: str, language: str = "de-DE") -> dict:
    """
    Check a single sentence.  Returns the cache entry dict:
      {"sentence": ..., "errors": [...], "clean": bool, "checked_at": ...}

    If the sentence is already cached the cached result is returned without
    making any network request.  Otherwise LanguageTool is queried, the
    result is persisted, and then returned.

    On network / API error, an entry with errors=[] and clean=True is
    returned so the sentence is treated as clean and not re-queried.
    """
    sentence = sentence.strip()
    key = _sentence_key(sentence)
    cache = _load_cache()
    if key in cache:
        return cache[key]

    errors = _call_languagetool(sentence, language)
    entry = {
        "sentence": sentence,
        "errors": errors,
        "clean": len(errors) == 0,
        "checked_at": datetime.now(timezone.utc).isoformat(),
    }
    cache[key] = entry
    _save_cache(cache)
    return entry


def check_sentences_batch(sentences: list, language: str = "de-DE",
                          progress_callback=None) -> dict:
    """
    Check a list of sentences, skipping already-cached ones.

    progress_callback(done: int, total: int, sentence: str) is called after
    each API request (not for cache hits).

    Returns a dict mapping sentence → entry.
    """
    cache = _load_cache()
    results = {}
    to_check = []

    for s in sentences:
        key = _sentence_key(s)
        if key in cache:
            results[s] = cache[key]
        else:
            to_check.append(s)

    for i, s in enumerate(to_check):
        errors = _call_languagetool(s, language)
        entry = {
            "sentence": s,
            "errors": errors,
            "clean": len(errors) == 0,
            "checked_at": datetime.now(timezone.utc).isoformat(),
        }
        key = _sentence_key(s)
        cache[key] = entry
        results[s] = entry
        if progress_callback:
            progress_callback(i + 1, len(to_check), s)

    _save_cache(cache)
    return results


def unchecked_sentences(sentences: list) -> list:
    """Return only those sentences that are not yet in the cache."""
    cache = _load_cache()
    return [s for s in sentences if _sentence_key(s) not in cache]


# ---------------------------------------------------------------------------
# LanguageTool HTTP call
# ---------------------------------------------------------------------------

def _call_languagetool(sentence: str, language: str) -> list:
    """
    POST to LanguageTool API.  Returns list of error dicts.
    Returns [] on any failure so the caller degrades gracefully.
    """
    try:
        import urllib.request
        import urllib.parse

        # UNPAIRED_BRACKETS fires on sentences with an orphan closing quote
        # (when the opening quote is in a preceding sentence).  These are
        # structural false-positives when checking sentences in isolation.
        data = urllib.parse.urlencode({
            "text": sentence,
            "language": language,
            "enabledOnly": "false",
            "disabledRules": "UNPAIRED_BRACKETS",
        }).encode("utf-8")

        req = urllib.request.Request(
            LANGUAGETOOL_URL,
            data=data,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=_REQUEST_TIMEOUT) as resp:
            body = json.loads(resp.read().decode("utf-8"))

        errors = []
        for match in body.get("matches", []):
            errors.append({
                "message": match.get("message", ""),
                "short": match.get("shortMessage", ""),
                "offset": match.get("offset", 0),
                "length": match.get("length", 0),
                "replacements": [r["value"] for r in match.get("replacements", [])[:5]],
                "rule_id": match.get("rule", {}).get("id", ""),
            })
        return errors
    except Exception:
        return []
