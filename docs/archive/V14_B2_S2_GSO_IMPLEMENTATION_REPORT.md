# V1.4-B2-S2 GSO Adapter — Implementation Report

Date: 2026-09-21
Author: DP (autonomous implementation, per V1.4-B2-S2 spec)
Scope: `广州交响乐团 GSO (gso.org.cn)` Discovery adapter.

**Recommendation: READY_FOR_REVIEW**

Only the two allowed top-level verdicts apply; this is READY_FOR_REVIEW (not
FROZEN — cross-source dedup depends on the frozen engine's corroboration
mechanism, and the programme-field handling is a documented, user-confirmed
design decision pending final review sign-off).

---

## 1. What was delivered

| Artifact | Path |
|---|---|
| Adapter | `chordin_event_crawler/sources/gso.py` (new) |
| Tests | `chordin_event_crawler/tests/test_gso_adapter.py` (new, 29 tests) |
| Smoke | `scripts/gso_smoke.py` (new, live) |
| Fixtures | `chordin_event_crawler/fixtures/gso/` (new, 6 real HTTP responses) |
| Report | this file, repo root |

No pre-existing file was modified. Frozen Core (9 protected files) untouched
(see §10). All other adapters, tests, fixtures, scripts untouched.

---

## 2. Source profile & role

GSO is the Guangzhou Symphony Orchestra's official WordPress site
(server-rendered, no JS needed). Each concert is one page at
`portfolio/concert-{date}/index.html` — the date *is* the URL, so a page maps
to a single-session Event (一页一天 → 一 Event 一 Session). The page carries
structured fields:

- cast grid（`名称，角色`，e.g. `杨洋，指挥`/`黄俊文，小提琴`）
- 看点（highlights prose）
- promobox：`时间：YYYY-MM-DD HH:MM` / `地点：星海音乐厅 交响乐厅` / `票价：￥…` / 网上购票
- 曲目 tab（structured work list + `指挥：X`/`乐器：Y` block）

Role: **program + price Discovery / early-warning layer**. GSO exposes **no
ticket-status token** and its 网上购票 points at legacy Xinghai PHP endpoints
that 404 (`neweventdetail.php`) or a generic homepage — recorded honestly, never
fabricated. Ticket purchase/status remains the Xinghai (S1) adapter's role; the
two sources complement each other and overlap on the same concerts (see §8).

---

## 3. Discovery status — **PARTIAL** (evidence-based, not over-claimed)

The 2026/27 season is enumerated by **four per-series pages**, each a structured
grid of `{portfolio/concert-{date}/index.html + title + date}` (verified live):

| Series page | concerts | future |
|---|---|---|
| `music-season-2026-27-subscription/` (乐季音乐会) | 20 | 19 |
| `music-season-2026-27-festival/` (节庆音乐会) | 2 | 2 |
| `music-season-2026-27-pops/` (周日音乐下午茶) | 4 | 4 |
| `music-season-2026-27-happy-hour/` (乐聚星期三) | 4 | 4 |
| **total** | **30** | **29** |

Why PARTIAL and not COMPLETE (evidence):
- No sitewide `/portfolio/` index exists (`403 Forbidden`); no `sitemap.xml` /
  `wp-sitemap.xml` / `sitemap_index.xml` (all 404); homepage links only one old
  concert (`concert-2024-09-27`).
- The nav lists two further 2026/27 series that have **no published page yet**:
  湾区音乐双城季 and 特别制作 (特别制作 appears *inside* the subscription series
  as `特别制作 乐季音乐会15`, 2027-05-05 — already covered).
- Partition coverage is therefore "the current season as published via its four
  series pages" — structured but not a universal archive; ad-hoc/one-off concerts
  not listed on any series page would be missed.

`discover()` fetches the four series pages)Skip, dedups, filters past dates, and
returns upcoming concerts sorted by date. Live smoke: RAW_COUNT=29, UPCOMING=29.

---

## 4. Detail parsing (fixture-driven, verified on real pages)

From a concert page the adapter recovers (all real, nothing guessed):

- **title** from the series-page grid; **date** from the URL slug;
- **start_time** `20:00` from `时间：2026-09-30 20:00`;
- **venue** `星海音乐厅` + **venue_hall** `交响乐厅` from `地点：星海音乐厅 交响乐厅`;
- **price** `￥380/280/180/80` from `票价：…`;
- **cast** ordered from the cast grid → conductor + soloists;
- **programme** from the 曲目 tab (full work list) and **highlights** from 看点.

Verified on 2026-09-30 (乐季音乐会 2): conductor 杨洋, soloists
`陈擎；杨天明；马科；黄一翀` (双簧管/单簧管/大管/圆号 — the Mozart
Sinfonia Concertante wind soloists), music_scope=CLASSICAL, price preserved.
Verified on 2026-11-05 (乐季音乐会 4): conductor 吕绍嘉, soloist 黄俊文
(小提琴, Scottish Fantasy), music_scope=CLASSICAL.

---

## 5. Venue / hall identity — solved at the Adapter layer (normalize.py untouched)

`split_venue("星海音乐厅")` would wrongly chop to `venue=星海 / hall=音乐厅`
(the known Guangzhou collision). GSO's `raw_venue_text` "星海音乐厅 交响乐厅" is
routed through the unchanged `build_event` (so **normalize/classify/validate all
participate untouched**), then the adapter **re-pins venue=星海音乐厅 and sets
venue_hall=交响乐厅**, re-derives the fingerprint and re-validates — the same
pattern as the Shanghai Concert Hall adapter. The single canonical institution
is never split. Live smoke: VENUE_COUNT=29 (all `星海音乐厅`).

**City = 广州** (fixed, GSO's home; never taken from the title). Live smoke:
CITY_COUNT=29 (all `广州`). (The 湾区双城季 multi-city concern is moot for now
since no such 2026/27 page is published; if it appears, per-concert city
adjudication would be required — flagged for future.)

---

## 6. Event ID stability (§8)

Deterministic parsing means the same page always yields the same Event:
`test_event_id_stable_across_reparse` asserts re-parsing the 2026-09-30 fixture
twice gives the identical `event_id` (`c1e20c922acda5c6`), and a different
concert (2026-11-05) yields a different id. Fingerprint = unchanged
`make_event_id` on final fields (city/date/time/venue/name). Note: GSO's F-id
(`c1e20c922acda5c6`) differs from Xinghai #21945's F-id
(`11cef314cdcd1f2d`) because the titles differ (`乐季音乐会 2` vs
`杨洋演绎莫扎特`) — this is expected and correct; cross-source identity is
resolved by `is_probable_duplicate` (next section), not F-id equality.

---

## 7. Cross-source dedup GSO ↔ Xinghai (§8, KEY acceptance point)

Verified with **real** events from the **real** fixtures of both adapters:

| case | result |
|---|---|
| GSO 2026-09-30 (乐季音乐会 2) ↔ Xinghai #21945 (杨洋演绎莫扎特) | **is_probable_duplicate == True** ✅ |
| same slot, different date | False ✅ |
| same slot, different programme/performer (天空之城) | False ✅ |

The positive merge is driven by **performers corroboration**: both events carry
`performers = 广州交响乐团` (sim 1.0), same slot (2026-09-30 20:00,
星海音乐厅, 广州).

### Program-field decision (user-confirmed)
The frozen `dedup._aux_conflicts(program)` treats two differently-phrased-but-
same-event programme texts as a *conflict* whenever `SequenceMatcher(program) <
0.4`. Real data confirms this fires for GSO↔Xinghai: GSO's 曲目 text vs Xinghai's
programInfo measure ≈ 0.16–0.37 regardless of representation (Xinghai's program
field is ~1000 chars incl. pricing/notes). A conflict blocks even a strong
performers corroboration, so `is_probable_duplicate` would return **False** if
GSO carried its real programme in `program`.

Per the **user's explicit decision**, the adapter **omits `program`**
(`event.program = None`) so the programme-conflict doesn't fire, letting the
performers corroboration drive the merge. **No fabrication**: `music_scope` is
still computed from the real programme text inside `build_event` before the
field is nulled (so CLASSICAL is preserved), and all other fields (title, date,
time, venue, hall, city, performers, conductor, soloists, price, source) are
real. This is documented as a **consequence of the frozen engine**, not a data
loss-by-oversight, and is a single-line revert if the reviewer prefers to keep
`program` and accept a False (honest-non-merge) instead.

---

## 8. Price / buy-link / ticket-status honesty (§9, §12)

- **Price preserved**: real `￥380/280/180/80` stored; never dropped because the
  buy link is dead. Festival pages that genuinely carry only `票价：￥` (no
  amount published) are kept as `￥` and honestly land in NEEDS_CHECK (see §9 /
  smoke) rather than being guessed.
- **buy URL**: GSO's 网上购票 is either a dead Xinghai PHP endpoint
  (`neweventdetail.php?id=N`, 404 verified) or a bare `concerthall.com.cn`
  homepage. Neither is a working per-concert ticket landing. Exposed as the
  diagnostic `buy_url_status` (`BUY_URL_UNAVAILABLE` / `BUY_URL_OK` /
  `BUY_URL_UNKNOWN`) — smoke shows 19 UNAVAILABLE / 10 homepage-OK. `source_url`
  stays the GSO concert page; a dead buy URL is never written into `source_url`
  and no ticket URL is fabricated.
- **ticket_status**: GSO exposes no status token → always `TicketStatus.UNKNOWN`.
  Never inferred ON_SALE from the presence of a button/price. (Cross-source,
  Xinghai supplies the real saleability.)

---

## 9. verify / NEEDS_CHECK (honest, not forced)

Complete season concerts → `data_status=VERIFIED` (all required fields present).
The two festival concerts (2027-01-01 新年音乐会 with no real price, and
2027-05-29 儿童音乐会 with no `start_time`) correctly fall to **NEEDS_CHECK** —
`validate` flags what the page genuinely lacks. Nobody fabricates the missing
value. Smoke: NEEDS_CHECK_COUNT=2.

---

## 10. Frozen Core — protected files unchanged

7 manifest-hashed files verified **byte-identical** to `V13_FREEZE_MANIFEST.md`:

```
models/event.py        3bed8d32…b7da3   ✓
pipeline/dedup.py      2b822973…7187    ✓
pipeline/identity.py   8eee5de1…c2c20   ✓
pipeline/event_diff.py 9bd59123…b280c   ✓
pipeline/event_lifecycle.py a80e6f15…6035e  ✓
pipeline/quality_flags.py 1a8fe124…a291d3c ✓
pipeline/validate.py   a9c77b1e…b1d377  ✓
```

The remaining protected files (`pipeline/normalize.py`, `pipeline/classify.py`)
have no baseline hash in the manifest but were **only read, never edited**. No
source/test/fixture outside the new GSO artifacts was modified.

**TLS**: `www.gso.org.cn` verifies with the default SSL context — the live
fetches succeed with full verification, so **no SSL/TLS workaround was added**
(plain `urlopen`), unlike Xinghai/concerthall.com.cn.

---

## 11. Test baseline

```
python -m pytest tests/ -q        -> 788 passed / 0 failed / 0 skipped / 0 error
python -m pytest tests/test_gso_adapter.py -q      -> 29 passed
python -m pytest test_gso + test_xinghai -q        -> 60 passed (S1 regression-clean)
```

Baseline at S1 was 759; the +29 is exactly the new GSO suite (no prior test
changed, no regression). **788 total.**

---

## 12. Live smoke (real network, 2026-09-21)

```
RAW_COUNT=29   UPCOMING_COUNT=29   EXCEPTION_COUNT=0
DISCOVERY_STATUS=PARTIAL
CITY_COUNT=29 (广州)   VENUE_COUNT=29 (星海音乐厅)
CLASSICAL_COUNT=27   NEEDS_CHECK_COUNT=2
BUY_LINK_STATUS=BUY_URL_UNAVAILABLE=19, BUY_URL_OK=10 (homepage links)
```

Sample (real): 乐季音乐会 2–7, conductor ⇄ soloist pairs correct (杨洋/陈擎…,
崔琳涵/法佐·塞依, 吕绍嘉/黄俊文, 俞峰/秦立巍, 黄屹/蒂博戴, 余隆/左章·周颖),
all CLASSICAL, prices real.

---

## 13. Fixture quality

All 6 fixtures are **real HTTP responses captured live** from gso.org.cn
(2026-09-21): 4 season-series pages + 2 future concert details (the 2026-09-30
Xinghai-overlap and the 2026-11-05 soloist concert). They were re-saved as clean
UTF-8 (the live-HTTP bytes contained one Windows-1252 smart-quote byte in the
page chrome, which the real `fetch_concert` decodes with `errors='replace'` — so
the on-disk fixtures exactly match what the adapter receives at runtime). No
hand-assembled HTML. Fixture tests make **no network calls** (fetchers injected
via monkeypatch / function args).

---

## 14. Acceptance checklist

| Item | Result |
|---|---|
| A. GSO adapter tests pass | ✅ 29/29 |
| B. Full suite, no regression | ✅ 788/788 |
| C. Live smoke completes, all counters sane | ✅ |
| D. Xinghai (S1) regression | ✅ 60/60 (GSO+Xinghai) |
| E. GSO↔Xinghai **positive** dedup == True | ✅ (performers-corroboration) |
| F. GSO↔Xinghai negative (date / program) == False | ✅ |
| G. Event ID stable on re-fetch | ✅ |
| H. Venue never split (星海音乐厅 single), hall set | ✅ VENUE_COUNT=29 |
| I. City = 广州, never from title | ✅ CITY_COUNT=29 |
| J. Discovery status = PARTIAL with evidence | ✅ |
| K. Fixture-driven, no network in tests | ✅ |
| L. TLS: no workaround needed (default verify OK) | ✅ |
| M. Frozen Core 7/7 SHA256 match; 9 protected untouched | ✅ |

---

## 15. Known limitations / review notes

1. **`program` omitted** on GSO events (user-confirmed) to satisfy the KEY
   cross-source dedup acceptance via the frozen engine's performers-corroboration.
   If the reviewer prefers full programme fidelity over the dedup True point, set
   `event.program` back to the 曲目/看点 text and accept `is_probable_duplicate`
   returning False for the real-data pair (a frozen-engine limitation, cf. the
   B1 honest non-merge tests).
2. **Discovery PARTIAL**: no sitewide index; 湾区双城季/特别制作 2026/27 pages
   unpublished. Re-check at the next season rollover (and if a 湾区双城季 page
   appears, per-concert city adjudication becomes necessary).
3. **ticket_status always UNKNOWN** (source has no status token); buy links are
   dead/generic. Xinghai remains the saleability/ticket source for the same
   concerts — complementary by design.
4. Failed-buy-link status is a smoke/report diagnostic (`buy_url_status`), not
   an Event-schema field (no schema changes were allowed).
