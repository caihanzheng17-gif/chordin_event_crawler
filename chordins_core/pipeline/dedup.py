"""
Deduplication (spec §18/§19/§20). Deterministic only:
  1. event_id = hash(city, date, time, normalized venue, normalized event_name)
  2. Same-fingerprint candidates are compared by normalized-string similarity
     on event_name / performers / program to catch near-duplicates across
     sources (e.g. punctuation differences between NCPA and a ticket site).

No embeddings, no vector DB, no LLM semantic dedup in V1 (explicitly out of
scope per spec §23).
"""
import hashlib
import re
from difflib import SequenceMatcher
from typing import Optional

from chordins_core.pipeline.normalize import normalize_city


def _norm(text: Optional[str]) -> str:
    if not text:
        return ""
    text = text.strip().lower()
    text = re.sub(r"[·\-—\s]+", "", text)  # drop separators/punctuation-ish noise
    return text


# 2B-1: F (canonical) vs P (provisional) identity.
#
#   F: built ONLY when every canonical field is concrete — city, event_date,
#      start_time, venue, event_name. F is source-agnostic: the same real event
#      from different sources gets the same F id. source / source_url / venue_hall
#      are never part of F.
#
#   P: when event_date or start_time (or city) is incomplete, the event is NOT
#      treated as canonical yet. P is a source-local provisional id that folds in
#      source + source_url so two distinct real records that happen to share the
#      same venue/title but lack a date/time do not risk collapsing onto one
#      dangerous id (no fictional DB/upsert assumed here — this only makes the
#      generated identity safe).
#
# An F/P provenance prefix keeps the two namespaces from ever colliding, and an
# F id is byte-for-byte unchanged from the pre-2B fingerprint for complete events.
def make_event_id(city: str, event_date: str, start_time: Optional[str],
                   venue: str, event_name: str, *, source: Optional[str] = None,
                   source_url: Optional[str] = None) -> str:
    # A "待公布" (TBA) time is not a concrete time -> still provisional.
    time_val = _norm(start_time or "")
    date_val = event_date or ""
    # Canonical city feeds the key so "上海市" and "上海" fingerprint identically
    # (P1.1 / D1). The key structure is unchanged — only the city value is
    # normalized to its canonical form first.
    city_val = _norm(normalize_city(city))
    if (_is_present(city) and _is_present(date_val) and time_val != ""
            and _is_present(venue) and _is_present(event_name) and time_val != "待公布"):
        key = "F|" + "|".join([
            city_val, date_val, time_val, _norm(venue), _norm(event_name),
        ])
    else:
        key = "P|" + "|".join([
            _norm(source or ""), _norm(source_url or ""),
            city_val, date_val, time_val, _norm(venue), _norm(event_name),
        ])
    return hashlib.sha256(key.encode("utf-8")).hexdigest()[:16]


def similarity(a: Optional[str], b: Optional[str]) -> float:
    return SequenceMatcher(None, _norm(a), _norm(b)).ratio()


# Auxiliary corroboration thresholds, deliberately coarse (we stay on the
# existing simple difflib-ratio idea rather than building a scoring system).
#  - CONFLICT: both sides carry a field that is clearly different (< 0.4).
#  - CONFIRM:  both sides carry a field that agrees strongly (>= 0.8).
CONFLICT_THRESHOLD = 0.4
CONFIRM_THRESHOLD = 0.8


def _is_present(value) -> bool:
    return value is not None and str(value).strip() != ""


def _aux_conflicts(a_field, b_field) -> bool:
    """Both sides carry the SAME corroborating field and it clearly disagrees,
    i.e. a positive signal these are DIFFERENT events. An absent field is
    UNKNOWN and never counted as a conflict (neutral)."""
    return _is_present(a_field) and _is_present(b_field) and \
        similarity(a_field, b_field) < CONFLICT_THRESHOLD


def _aux_confirms(a_field, b_field) -> bool:
    """Both sides carry the SAME corroborating field and it agrees strongly
    enough to corroborate a fuzzy title match. Absent fields are neutral."""
    return _is_present(a_field) and _is_present(b_field) and \
        similarity(a_field, b_field) >= CONFIRM_THRESHOLD


# --- H5: lightweight title cleaning (comparison only, never stored) -------------
# Real cross-source titles carry trailing date tokens, series/promo noise after
# "丨", and lifecycle/promo markers. clean_title strips ONLY the deterministic,
# already-observed noise classes so similarity can still see the bare title.
# It is deliberately conservative (no NLP, no aggressive fuzzy rewriting) and is
# used solely as the similarity input — the stored event_name is never altered.
_CLEAN_LEADING_CANCEL = re.compile(r"^(?:已取消|已延期|演出取消|演出延期|取消|延期)\s*")
_CLEAN_BRACKET_MARKER = re.compile(r"[（(][^（）()]{0,16}(?:取消|延期|演出|宣传|系列|开演|加场)[^（）()]{0,16}[）)]")
# Explicit date stamps only (YYYY-MM-DD / YYYYMMDD). A glued 4-digit year that
# is part of the title/series (e.g. "2026土库曼斯坦…") is left intact — we do
# not aggressively strip years that may be meaningful title text.
_CLEAN_DATE_TOKEN = re.compile(r"(?:20\d{2}[-/]\d{2}[-/]\d{2}|\d{8})")
_CLEAN_TAIL_PIPE = re.compile(r"[丨|].*$")
# Trailing date-form noise (P1.1 / D1): a "M月D日" directly at the END, preceded
# by a separator (· / - / — / space), is a date stamp glued onto the title by
# some sources (e.g. Le You "…音乐会·12月31日" vs SHOAC "…音乐会"). Stripping it
# makes clean titles equal so the exact-title dedup exception can fire. It only
# fires when the date is SEPARATOR-prefixed and AT THE END — a date that is part
# of the body of the title (no preceding separator) is left untouched.
_CLEAN_TRAILING_DATE = re.compile(r"(?:·|[-–—]|\s)\d{1,2}月\d{1,2}日\s*$")


def clean_title(title: Optional[str]) -> str:
    """Deterministic, comparison-only cleaning of a title for similarity.
    Does not mutate the original event_name."""
    if not title:
        return ""
    t = str(title)
    t = _CLEAN_TAIL_PIPE.sub("", t)                 # drop series/promo tail after 丨
    t = _CLEAN_DATE_TOKEN.sub("", t)                # drop date/year tokens
    t = _CLEAN_BRACKET_MARKER.sub("", t)            # drop lifecycle/promo brackets
    t = _CLEAN_LEADING_CANCEL.sub("", t)            # drop leading cancel marker
    t = _CLEAN_TRAILING_DATE.sub("", t)             # drop trailing ·12月31日 date form
    return re.sub(r"\s+", " ", t).strip()


def _start_time_present(event: dict) -> bool:
    tm = _norm(event.get("start_time")) or ""
    return tm != "" and tm != "待公布"


def is_probable_duplicate(event_a: dict, event_b: dict, threshold: float = 0.8) -> bool:
    """Two candidates are treated as the same real-world Event if they share the
    same concrete slot (city/date/time/venue) AND their name text is similar
    enough to survive superficial formatting differences between sources.

    H3: an event with no concrete date is never merged (undated vs undated and
    dated vs undated both return False) — we never guess a date to force a slot.

    H4: for the both-have-explicit-time case, title similarity is primary;
    performers/program corroborate a fuzzy (below ``threshold``) title instead of
    letting divergent titles cause a missed merge across sources. Absent
    auxiliary fields are neutral (never fabricate a conflict), while a clearly-
    conflicting auxiliary field present on both sides blocks even a strong title
    match (avoids wrong merges).

    H5: when BOTH dates exist and match but at least one side lacks an explicit
    start_time, precision-first: a strong clean title (>= 0.8) merges ONLY with
    performer/program corroboration; a middle title (>= 0.6) without
    corroboration does NOT merge. Explicit different times still never merge
    (the existing time-conflict protection is preserved). H3 is not relaxed.
    """
    # H3: undated events have no concrete slot to dedup on.
    if not event_a.get("event_date") or not event_b.get("event_date"):
        return False
    if event_a.get("event_date") != event_b.get("event_date"):
        return False
    # Compare canonical city so "上海市" and "上海" are the same slot (P1.1 / D1).
    if _norm(normalize_city(event_a.get("city"))) != _norm(normalize_city(event_b.get("city"))):
        return False
    if _norm(event_a.get("venue")) != _norm(event_b.get("venue")):
        return False

    both_have_time = _start_time_present(event_a) and _start_time_present(event_b)
    if both_have_time:
        # Explicit different times are different slots (time-conflict protection).
        if _norm(event_a.get("start_time")) != _norm(event_b.get("start_time")):
            return False
        return _dedup_explicit_time(event_a, event_b, threshold)

    # H5: one or both sides lack an explicit time -> precision-first branch.
    return _dedup_time_missing(event_a, event_b, threshold)


def _dedup_explicit_time(event_a: dict, event_b: dict, threshold: float) -> bool:
    """H4 body (both sides have the same explicit start_time)."""
    # A clearly-conflicting corroborating field blocks even a strong title match.
    if (_aux_conflicts(event_a.get("performers"), event_b.get("performers"))
            or _aux_conflicts(event_a.get("program"), event_b.get("program"))):
        return False

    title_sim = similarity(event_a.get("event_name"), event_b.get("event_name"))
    if title_sim >= threshold:
        return True

    # Title in the fuzzy zone: let performers/program corroborate (H4 漏去重).
    if (_aux_confirms(event_a.get("performers"), event_b.get("performers"))
            or _aux_confirms(event_a.get("program"), event_b.get("program"))):
        return True

    return False


def _dedup_time_missing(event_a: dict, event_b: dict, threshold: float) -> bool:
    """H5: both dates present+equal, at least one side lacks an explicit time."""
    # A clearly-conflicting corroborating field blocks even a strong title match.
    if (_aux_conflicts(event_a.get("performers"), event_b.get("performers"))
            or _aux_conflicts(event_a.get("program"), event_b.get("program"))):
        return False

    title_sim = similarity(
        clean_title(event_a.get("event_name")), clean_title(event_b.get("event_name"))
    )
    # P1.1 / D1 exact-title exception: when the CLEANED titles are byte-identical
    # (similarity == 1.0) AND the caller has already verified same canonical city,
    # same date, same canonical venue, with at least one side missing start_time,
    # this is the same real event even without performer/program corroboration
    # (e.g. SHOAC "…新年音乐会" vs Le You "…新年音乐会·12月31日" — the trailing date
    # is stripped by clean_title). A non-exact title (< 1.0) does NOT take this
    # path — the precision-first corroboration requirement below still applies.
    if title_sim == 1.0:
        return True
    # A. Strong title AND performer/program corroboration -> probable duplicate.
    if title_sim >= threshold and (
            _aux_confirms(event_a.get("performers"), event_b.get("performers"))
            or _aux_confirms(event_a.get("program"), event_b.get("program"))):
        return True
    # B. Middle zone (>= 0.6) without enough corroboration -> do NOT merge.
    # C. < 0.6 -> do NOT merge.
    return False
