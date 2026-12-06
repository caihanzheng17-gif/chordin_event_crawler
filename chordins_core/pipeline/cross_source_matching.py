"""M7 — independent, read-only Cross-Source Event Matching layer.

Deterministic, conservative, PROVISIONAL. Given two Event records from two
*different* sources that may describe the same physical performance, it returns
one of:

    SAME_EVENT        — high-confidence association (a *proposal*, never a merge)
    POSSIBLE_MATCH    — keep-for-review; do NOT upgrade automatically
    NOT_MATCHED       — hard slot conflict or weak name evidence

This layer is deliberately a **read-only side-branch**: it never writes,
never mutates an Event, never merges, never changes event_id / F-id / P-id,
never touches `pipeline/dedup.py`, identity, Event Schema, the recommendation
flow, `current_run.json`, any delivery, and never touches the network itself.

Design (M7_SHOAC_INDEPENDENT_AUDIT_AND_CROSS_SOURCE_MATCHING_DESIGN sec 10):

  * Hard blockers (a violation is always NOT_MATCHED, overriding any title
    similarity): missing/conflicting event_date; different canonical venue;
    both sides carry a concrete start_time and they differ; both sides carry a
    concrete hall token and they differ (a different physical sub-room of the
    same venue). Missing hall / missing time on one side is NEUTRAL — it never
    blocks and never corroborates.
  * A start_time that is concrete (present, != '待公布') on BOTH sides and equal
    is required before SAME_EVENT may be returned. If either side's time is
    missing / non-concrete, the slot is not fully confirmed (one date / venue /
    hall may hold several sessions), so the highest verdict is POSSIBLE_MATCH.
  * Only after the concrete slot is free of hard conflicts and (for an upgrade
    to SAME_EVENT) the time is confirmed do we compare the normalized name:
        name_sim >= 0.8  and time confirmed          -> SAME_EVENT
        name_sim >= 0.8  but time not confirmed      -> POSSIBLE_MATCH
        name_sim in [0.6, 0.8) AND both names embed
                the same known performing-ensemble token AND time confirmed -> SAME_EVENT
        name_sim in [0.6, 0.8) otherwise / time not confirmed  -> POSSIBLE_MATCH
        name_sim  <  0.6                              -> NOT_MATCHED,
            UNLESS the whole slot (date + time + venue + normalized hall) is
            fully confirmed AND an individual artist token is shared across
            the conductor / soloists fields (cross-field aware; the GZ minimal
            extension, design §B/§C) -> POSSIBLE_MATCH (never SAME_EVENT).
    If name_sim >= 0.8 but a clearly-conflicting corroborating field
    (performers / program / conductor) is present on both sides, we downgrade
    to POSSIBLE_MATCH rather than confirm SAME_EVENT.

Thresholds (0.8 / 0.6) are **PROVISIONAL** — they mirror the existing frozen
`dedup` constants; hard-conflict precedence is proven by tests.

Reused frozen primitives (read-only, never modified):
    `normalize.split_venue`, `dedup.clean_title`, `dedup.similarity`.

The performing-ensemble set used as the strong fuzzy-zone corroboration is a
small, curated, PROVISIONAL list — not a scoring system, no ML.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Optional, Tuple

from chordins_core.pipeline import normalize
from chordins_core.pipeline.dedup import clean_title, similarity

MATCHING_RULE_VERSION = "1.1.0-provisional"

# Verdicts
SAME_EVENT = "SAME_EVENT"
POSSIBLE_MATCH = "POSSIBLE_MATCH"
NOT_MATCHED = "NOT_MATCHED"
VERDICTS = (SAME_EVENT, POSSIBLE_MATCH, NOT_MATCHED)

# ---------------------------------------------------------------------------
# PROVISIONAL similarity thresholds (design sec 10.3; NOT validated yet)
# ---------------------------------------------------------------------------
SIM_HI = 0.8   # name similarity >= 0.8 -> SAME_EVENT (absent aux conflict)
SIM_LO = 0.6   # name similarity >= 0.6 -> fuzzy zone -> needs corroboration

# Auxiliary-field conflict threshold (mirrors frozen dedup CONFLICT_THRESHOLD).
_AUX_CONFLICT_THRESHOLD = 0.4

# Curated performing-ensemble tokens used ONLY as strong name-embedded
# corroboration in the fuzzy zone. PROVISIONAL, data-driven, deliberately small.
KNOWN_EMBEDDED_GROUPS = (
    "上海爱乐乐团",
    "上海交响乐团",
    "上海彩虹室内合唱团",
    "深圳交响乐团",
    "广州交响乐团",
    "北京交响乐团",
    "中国交响乐团",
    "中央音乐学院",
)

# Hall aliases: canonical venue -> {canonical_hall_token: set of raw hall strings}.
# This is a matching-layer-only normalization view (never written to an Event).
#
# NOTE the key is the *canonical* venue token produced by ``normalize.split_venue``:
# for 广州/星海 音乐厅 the frozen generic split carves the trailing "音乐厅" off
# the venue base, so the canonical venue token here is "星海" (NOT "星海音乐厅").
# The two GSO vs 星海 raw hall spellings describe the same physical sub-room
# (星海音乐厅 · 交响乐演奏大厅) under different tokens; mapping them to one
# canonical token is scoped to this venue only, so 上海东方艺术中心 (and every
# other venue) is never affected.
_HALL_ALIASES = {
    "上海东方艺术中心": {
        "音乐厅": {"音乐厅", "东方音乐厅"},
        "歌剧厅": {"歌剧厅", "东方歌剧厅"},
        "演奏厅": {"演奏厅", "东方演奏厅"},
    },
    "星海": {
        "交响乐厅": {"交响乐厅", "交响乐演奏大厅"},
        "室内乐厅": {"室内乐厅", "室内乐演奏厅"},
    },
}

_JOINED_HALL_SEPS = ("·", "-")
_DECOR_RE = re.compile(r"[“”\"'《》【】\[\]]+")

# ---------------------------------------------------------------------------
# Person-name positive corroboration (M7 GZ minimal extension, sees design §B).
#
# Deliberately NOT a general fuzzy entity matcher. It is a small, deterministic,
# token-overlap rule over *individual artists* in the conductor / soloists
# fields, used ONLY to rescue the low-name-sim branch (sim < 0.6) up to
# POSSIBLE_MATCH when the whole slot (date + time + venue + normalized hall) is
# fully confirmed. It never upgrades to SAME_EVENT and never overrides a hard
# conflict. The ``performers`` field is deliberately EXCLUDED: in this data it
# carries the performing *ensemble* (e.g. 广州交响乐团), shared by the whole
# season, so it is not discriminative between same-slot events.
#
# Nominal handling (data-driven, no ML):
#   * name order differences (王雅伦；曾韵 vs 曾韵；王雅伦)  -> set overlap
#   * middle-dot separator differences (· vs • vs ・)        -> unify to '·'
#   * Chinese-character transliteration differences          -> small curated
#         alias table (data-driven; the two conductors below are the only ones
#         seen across the real GSO↔星海 set)
#   * trailing Latin script on a CJK name ("… Alban Gerhardt")  -> stripped for
#         the CJK comparison token
#   * cross-field conductor ↔ soloists                        -> both fields feed
#         the same token bucket
# ---------------------------------------------------------------------------
_PERSON_SEPS = re.compile(r"[；;，,、/\n]+")
_PERSON_ROLE = re.compile(r"^[^：:]{1,8}[:：]\s*")
_PERSON_TRAILING_LATIN = re.compile(
    r"[A-Za-zÀ-ÖØ-öø-ÿ][A-Za-zÀ-ÖØ-öø-ÿ \.\-']*$", re.UNICODE)
_CJK = re.compile(r"[一-鿿]")
_PERSON_SEP_NOISE = re.compile(r"[\s\-—]+")

# Curated Chinese-transliteration aliases (normalized comparison token -> canonical).
# Only the distinguishing real spellings seen in the GSO↔星海 data are listed;
# they are belt-and-suspenders (every one of the 16 same-slot pairs also shares
# an exact normalized artist token), NOT a general transliteration model.
_PERSON_ALIASES = {
    "克劳斯·彼得·弗洛尔": "克劳斯·彼得·弗洛",      # 弗洛尔 (GSO) vs 弗洛 (星海)
    "西尔凡·坎布雷林": "西尔万·康布勒兰",      # 坎布雷林 (GSO) vs 康布勒兰 (星海)
}


def _unify_middle_dots(text: str) -> str:
    for c in ("•", "・", "‧"):
        text = text.replace(c, "·")
    return text


def _norm_person_token(segment: str) -> str:
    """One artist segment -> a comparable token (no dots / spaces / Latin)."""
    t = segment.strip()
    m = _PERSON_ROLE.match(t)
    if m:
        t = t[m.end():].strip()
    if _CJK.search(t):
        t = _PERSON_TRAILING_LATIN.sub("", t).strip()
    t = _unify_middle_dots(t)
    t = _PERSON_SEP_NOISE.sub("", t)
    return _PERSON_ALIASES.get(t, t)


def person_tokens(event: dict) -> set:
    """Individual normalized artist tokens from conductor + soloists (set)."""
    tokens: set = set()
    for field in ("conductor", "soloists"):
        raw = event.get(field)
        if not _present(raw):
            continue
        for seg in _PERSON_SEPS.split(str(raw)):
            tok = _norm_person_token(seg)
            if tok:
                tokens.add(tok)
    return tokens


def _shared_person_tokens(left_event: dict, right_event: dict) -> list:
    """Normalized artist tokens present on BOTH sides (cross-field aware)."""
    return sorted(person_tokens(left_event) & person_tokens(right_event))


# ---------------------------------------------------------------------------
# Normalization helpers (read-only derived; nothing is written back) ----------
# ---------------------------------------------------------------------------

def _present(value: Any) -> bool:
    return value is not None and str(value).strip() != ""


def _is_time_concrete(value: Any) -> bool:
    v = (value or "").strip()
    return v != "" and v != "待公布"


def _split_leftover(venue: Optional[str]) -> bool:
    """True when ``venue`` from split_venue ends with a separator — i.e. the
    frozen generic NCPA split carved a hall off a 'base·Hall' string and left
    the base with a dangling separator (e.g. '上海东方艺术中心·')."""
    return venue is not None and (venue.rstrip().endswith("·") or venue.endswith("-"))


def _split_trailing_hall(text: str) -> Tuple[str, Optional[str]]:
    """Split a trailing '·Hall' / '-Hall' suffix off a venue string.

    Only fires when a separator immediately precedes a non-empty hall token and
    a non-empty base remains. Any other string is returned unchanged, hall None.
    This handles the naming difference between SHOAC (separate venue_hall) and
    SPO (venue '东方艺术中心·音乐厅' as one string)."""
    for sep in _JOINED_HALL_SEPS:
        if sep in text:
            b, h = text.rsplit(sep, 1)
            b = b.strip().rstrip("-").strip()
            h = h.strip()
            if b and h:
                return b, h
    return text, None


def canonical_hall(canonical_venue: Optional[str], hall: Any) -> Optional[str]:
    """Map a raw hall string to a canonical hall *token* for matching.

    Returns None when the hall is absent/unusable (missing is NEUTRAL). Uses a
    small per-venue alias table first; unknown venues fall back to stripping a
    leading copy of the venue name. Never mutates any Event field."""
    if not _present(hall):
        return None
    raw = str(hall).strip()
    aliases = _HALL_ALIASES.get(canonical_venue or "")
    if aliases:
        for canon, raws in aliases.items():
            if raw in raws:
                return canon
        # Known venue but an unrecognized hall string: keep the raw stripped form.
        return raw
    if canonical_venue and raw.startswith(canonical_venue):
        raw = raw[len(canonical_venue):].lstrip("-· ").strip()
    return raw or None


def canonical_venue_and_hall(raw_venue: Any, venue_hall: Any) -> Tuple[Optional[str], Optional[str]]:
    """Resolve (canonical_venue, canonical_hall) for a single Event.

    Order of preference:
      1. If the whole venue string is already a recognized canonical venue
         (e.g. '凯迪拉克·上海音乐厅'), honor it as-is.
      2. If an explicit ``venue_hall`` is supplied, do not carve a hall out of
         the venue text.
      3. Otherwise split a trailing '·Hall' / '-Hall' suffix off the venue text.
    """
    text = (raw_venue or "").strip()
    if not text:
        return None, None

    ven0, hall0 = normalize.split_venue(text)
    if ven0 is not None and hall0 is None and not _split_leftover(ven0):
        return ven0, canonical_hall(ven0, venue_hall)

    if _present(venue_hall):
        base, embedded = text, None
    else:
        base, embedded = _split_trailing_hall(text)
    ven, _ = normalize.split_venue(base)
    if ven is None:
        ven = base
    hall = venue_hall or embedded or hall0
    return ven, canonical_hall(ven, hall)


def _decor_clean(name: Any) -> str:
    """Comparison-only cleaning for name similarity (never stored).

    Applies the frozen ``clean_title`` (lifecycle/promo/date-stamp stripping)
    and additionally removes decorative quotes/brackets so “探索俄罗斯” and
    《探索俄罗斯》 compare alike. ``similarity`` then normalizes separators."""
    t = clean_title(name)
    return _DECOR_RE.sub(" ", t).strip()


def name_similarity(name_a: Any, name_b: Any) -> float:
    return similarity(_decor_clean(name_a), _decor_clean(name_b))


# ---------------------------------------------------------------------------
# Auxiliary corroboration / conflict ------------------------------------------
# ---------------------------------------------------------------------------

def _aux_conflict(event_a: dict, event_b: dict) -> bool:
    """True when a corroborating field (performers / program / conductor) is
    PRESENT on both sides and clearly disagrees (< 0.4). Absent fields are
    neutral and never count as a conflict."""
    for key in ("performers", "program", "conductor"):
        fa, fb = event_a.get(key), event_b.get(key)
        if _present(fa) and _present(fb) and similarity(fa, fb) < _AUX_CONFLICT_THRESHOLD:
            return True
    return False


def _shared_embedded_group(name_a: Any, name_b: Any) -> Optional[str]:
    """Return a known performing-ensemble token embedded in BOTH names, else None.

    This is the design's 'both names embed the same ensemble' strong
    corroboration used to upgrade a fuzzy-zone match to SAME_EVENT. Deterministic."""
    ca = _decor_clean(name_a)
    cb = _decor_clean(name_b)
    for group in KNOWN_EMBEDDED_GROUPS:
        if group in ca and group in cb:
            return group
    return None


# ---------------------------------------------------------------------------
# Public matching --------------------------------------------------------------
# ---------------------------------------------------------------------------

@dataclass
class MatchResult:
    verdict: str = NOT_MATCHED
    name_sim: Optional[float] = None
    matched_fields: list = field(default_factory=list)
    evidence: list = field(default_factory=list)
    hard_conflict: Optional[str] = None    # date|date_missing|venue|hall|time|name

    def as_dict(self) -> dict:
        return {
            "verdict": self.verdict,
            "name_sim": self.name_sim,
            "matched_fields": self.matched_fields,
            "evidence": self.evidence,
            "hard_conflict": self.hard_conflict,
        }


def match(left_event: dict, right_event: dict) -> MatchResult:
    """Classify one cross-source event pair.

    ``left_event`` / ``right_event`` are frozen Event dicts (unmodified). Hard
    conflicts always take precedence over name similarity. Pure / deterministic.
    """
    res = MatchResult()
    la, lb = left_event, right_event

    lv, lh = canonical_venue_and_hall(la.get("venue"), la.get("venue_hall"))
    rv, rh = canonical_venue_and_hall(lb.get("venue"), lb.get("venue_hall"))

    # --- Hard blockers (design sec 10.3 step 1) ------------------------------
    if not _present(la.get("event_date")) or not _present(lb.get("event_date")):
        res.verdict, res.hard_conflict = NOT_MATCHED, "date_missing"
        res.evidence = ["missing_date"]
        return res
    if la.get("event_date") != lb.get("event_date"):
        res.verdict, res.hard_conflict = NOT_MATCHED, "date"
        res.evidence = ["date_conflict"]
        return res
    if lv != rv:
        res.verdict, res.hard_conflict = NOT_MATCHED, "venue"
        res.evidence = ["venue_conflict"]
        return res
    if lh is not None and rh is not None and lh != rh:
        res.verdict, res.hard_conflict = NOT_MATCHED, "hall"
        res.evidence = ["hall_conflict"]
        return res
    lc, rc = _is_time_concrete(la.get("start_time")), _is_time_concrete(lb.get("start_time"))
    if lc and rc and la.get("start_time").strip() != lb.get("start_time").strip():
        res.verdict, res.hard_conflict = NOT_MATCHED, "time"
        res.evidence = ["time_conflict"]
        return res

    # --- Slot agreed (design sec 10.3 step 2) --------------------------------
    res.matched_fields = ["event_date"]
    res.evidence = ["same_date"]
    if lv:
        res.matched_fields.append("venue")
        res.evidence.append("same_venue")
    if lh is not None and rh is not None and lh == rh:
        res.matched_fields.append("hall")
        res.evidence.append("same_hall")

    # A concrete start_time on BOTH sides, equal, is required before an
    # association may be confirmed as SAME_EVENT. If either side's time is
    # missing / non-concrete the slot is not fully confirmed (the same date /
    # venue / hall may hold several sessions), so the verdict is capped at
    # POSSIBLE_MATCH — never upgraded to SAME_EVENT. (M7 code-audit fix 1.)
    slot_time_confirmed = lc and rc and la["start_time"].strip() == lb["start_time"].strip()
    if slot_time_confirmed:
        res.matched_fields.append("start_time")
        res.evidence.append("same_time")

    sim = name_similarity(la.get("event_name"), lb.get("event_name"))
    res.name_sim = round(sim, 4)

    def _upgrade_to_same() -> bool:
        # Only a fully-confirmed time slot may yield SAME_EVENT.
        return slot_time_confirmed

    if sim >= SIM_HI:
        res.evidence.append(f"name_sim={sim:.4f}")
        if _aux_conflict(la, lb):
            res.verdict = POSSIBLE_MATCH
            res.evidence.append("aux_conflict_downgrade")
        elif not _upgrade_to_same():
            res.verdict = POSSIBLE_MATCH
            res.evidence.append("time_not_confirmed_cap")
        else:
            res.verdict = SAME_EVENT
        return res

    if sim >= SIM_LO:
        group = _shared_embedded_group(la.get("event_name"), lb.get("event_name"))
        res.evidence.append(f"name_sim={sim:.4f}")
        if group and _upgrade_to_same():
            res.verdict = SAME_EVENT
            res.evidence.append(f"shared_ensemble={group}")
        else:
            if group and not _upgrade_to_same():
                res.evidence.append("time_not_confirmed_cap")
            res.verdict = POSSIBLE_MATCH
        return res

    # Low-name-sim branch (M7 GZ minimal extension, design §C): a name too
    # different to confirm, but when the WHOLE slot (date + time + venue +
    # normalized hall) is fully confirmed AND an individual artist token is
    # shared across the conductor / soloists fields (cross-field aware), lift the
    # pair to POSSIBLE_MATCH (keep-for-review) — never to SAME_EVENT (that still
    # requires high name similarity). This is the safe, recall-gaining rescue for
    # the GSO "乐季音乐会 N" generic names vs 星海 artist/theme names.
    hall_confirmed = lh is not None and rh is not None and lh == rh
    person_slot_confirmed = slot_time_confirmed and hall_confirmed
    shared = _shared_person_tokens(la, lb) if person_slot_confirmed else []
    if shared:
        res.verdict = POSSIBLE_MATCH
        res.evidence.append("name_low_sim_person_corroborated")
        res.evidence.append(f"shared_person={'|'.join(shared)}")
        res.matched_fields.append("conductor_or_soloists")
        return res

    res.verdict, res.hard_conflict = NOT_MATCHED, "name"
    res.evidence.append(f"name_sim={sim:.4f}")
    return res
