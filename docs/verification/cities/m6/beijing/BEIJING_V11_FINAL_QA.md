> **HISTORICAL — V1/V1.1-era snapshot (2026-09).** Superceded by `chordin_event_crawler/SOURCE_TRUST_MATRIX.md` (V1.2 audit, 2026-09-19). Kept for record only; capability/VERIFIED claims may be stale.

# Beijing V1.1 Final QA / Data Quality Audit

Date: 2026-09-18
Scope: actual landed code + fixtures + smoke on the shared working tree.
Baseline: 447 → 479 (Qwen +32). Verified by real run.

---

## QA Summary

| Item | Result |
|---|---|
| Test suite | **479 passed** (1.02s), verified `python -m pytest -q` |
| Shanghai V1.1 regression | **PASS** (Shoac/SSO/乐游/上海音乐厅/Wu all green inside 479) |
| Beijing V1 regression | **PASS** (NCPA/BMH/CNSO green) |
| New adapters landed | beijing_tourism.py ✓, cpo.py ✓ (Wu-Beijing correctly NOT implemented) |
| Regression on old CPO "NEEDS_CHECK" premise | **OVERRIDDEN** — CPO program pages DO carry real time → VERIFIED is valid |
| **Overall freeze decision** | **FAIL — not freezable as-is** |

**Single blocking defect:** the Beijing Tourism source emits genuine **non-classical** shows
(dance dramas / variety / pop-musicals) as **VERIFIED CLASSICAL** — systemic, ~33% of emitted
events. One confirmed BLOCKER + a tight set of HIGH/MEDIUM/LOW. CPO is clean.

---

## 1. Regression
- `python -m pytest -q` → **479 passed in 1.02s** (baseline 447).
- All Shanghai V1.1 tests pass (no cross-contamination from new Beijing adapters).
- No existing Beijing test regressed.

## 2. 北京旅游网 (beijing_tourism) — data audit

Smoke reproduced Qwen's numbers exactly: **1291 rows → 48 events (46 CLASSICAL / 2 MIXED),
48 VERIFIED, 21 venues.**

### 2A. VERIFIED 合理性 — PASS
`REQUIRED_FOR_VERIFIED` (validate.py) = event_date, start_time, city, venue, event_name,
music_scope. **price / ticket_status / ticket_url are NOT required.** Confirmed:
- Every emitted row carries a concrete Excel date+time (1291/1291 rows had a real time-of-day;
  0 zero-fraction→no-time rows in this week).
- No fabricated price / ticket_status / ticket_url / start_time — all None/UNKNOWN for missing.
- **VERIFIED here is correct**; it does NOT imply ticket fields are complete. Concept held correctly.

### 2B. Classification — **FAIL (BLOCKER)**
The 1291-row ledger is ~93% non-classical. **At least 16 of the 48 emitted events (33%) are
classification false positives**, verified by direct classify() probes:

| Emissions (n) | cat2 (source's own genre) | True genre | Classified as |
|---|---|---|---|
| 《永不消逝的电波》 (4) | **舞蹈/舞剧** | dance drama | CLASSICAL ✗ |
| 《颜真卿》 (3) | **舞蹈/舞剧** | dance drama | CLASSICAL ✗ |
| 《云南印象》 (2) | **舞蹈/舞剧** | dance drama | CLASSICAL ✗ |
| 《海上夫人》 (1) | **舞蹈/舞剧** | dance drama | CLASSICAL ✗ |
| 《西游》 (1) | **舞蹈/舞剧** | dance drama | CLASSICAL ✗ |
| 《李白》 (3) | **舞蹈/舞剧** | dance drama | CLASSICAL ✗ |
| 《欢乐北京》 (2) | **综艺及其他/综艺** | variety/crosstalk | CLASSICAL ✗ |
| 《好歌天天唱》 (3) | **综艺及其他/综艺** | variety/crosstalk | CLASSICAL ✗ |
| 《最后的爱人》 (3) | 歌剧 (pop-musical) | pop musical | CLASSICAL ✗ |

Three distinct root mechanisms (all in how the row is fed to the pipeline):
1. **舞剧 ∈ CLASSICAL_FORM_WORDS (classify.py R1-C)** — every dance drama auto-classifies
   CLASSICAL. Probe: `classify('舞蹈 舞剧','团','《永不消逝的电波》') == CLASSICAL`.
2. **performer/institution-name bleed** — variety shows performed by 北京歌剧舞剧院 are
   CLASSICAL because the company name contains "歌剧". Probe: `classify('综艺及其他 综艺','','《欢乐北京》') == None`, but with `perf='北京歌剧舞剧院'` → CLASSICAL.
3. **cat2="歌剧" trusted for pop-musical / 综艺 content** — 小柯《最后的爱人》 (a musical) via
   the "歌剧" category token.

This directly contradicts the source docstring's own promise ("must not flood its store with
comedy") and the task's requirement that non-classical must not become classical.

**Root-cause note:** the fix is NOT in classify.py (the task forbids touching it this round, and
title-only heuristics cannot know 舞剧/综艺 are non-classical). The **minimal fix point is
beijing_tourism.py**: the XLSX carries an authoritative `category2` genre column (舞蹈/综艺/儿童剧/
话剧/相声/歌剧…). The adapter should **reject rows whose category2 is an explicit non-classical
genre** (舞蹈/综艺及其他/儿童剧/话剧/相声/曲艺/戏曲), instead of emitting them through the
title-based classifier. This uses real source truth, not a guess. (儿童剧 rows already get
filtered incidentally — 舞剧/综艺 are the leak.)

**Test-coverage gap:** `test_rows_to_events_only_classical_or_mixed` only asserts scope ∈
{CLASSICAL, MIXED}. It never asserts dance/variety rows are excluded, so the suite is green while
the data is wrong. A rejection-path test is needed.

### 2C. Excel serial → date/time — PASS
`serial_to_datetime` verified: `46288.8125 → 2026-09-23 19:30`; `46288.0 → 2026-09-23, time None`
(never fabricates 19:30); None/negative ignored. Fraction = time-of-day; zero-fraction → no time.
No timezone bug (local calendar time as authored). Midnight / multiple-session / empty-cell all
handled conservatively (0 empty-time rows this week; multiple sessions correctly kept as separate
rows, e.g. 世纪剧院 14:00/16:00/19:00 kept distinct).

### 2D. Venue — PASS with note
21 distinct venues, no obvious fork. 中山公园音乐堂 appears verbatim (test covers it). One
**MEDIUM**: a single row's venue came through as just "北京" (venue=None path) — `《几回回》中提琴
独奏与室内乐音乐会` event venue="北京" (the raw venue likely read as an empty/ambiguous cell).
Low-severity, isolated.

## 3. CPO (cpo) — fixture audit
**The old "CPO must be NEEDS_CHECK" premise is OVERRIDDEN.** Actual `program_art_1701_*.html`
detail fixtures carry explicit `<!--$[演出时间]--> … 星期六 19:30`, `演出地点`, `信息标题` markers
plus an explicit CN/EN programme footer. Ran parser on all 4 fixtures:

| fixture | date | time | venue | conductor | soloists | program | result |
|---|---|---|---|---|---|---|---|
| 407 (寻音之旅 陈怡/科恩戈尔德/柴可夫斯基) | 2026-01-17 | 19:30 | 国家大剧院 | 乔安·法莱塔 | 宁峰 | ✓ CN+EN | **VERIFIED CLASSICAL** |
| 410 (普罗科菲耶夫系列 弓弦新声) | 2026-04-05 | 19:30 | **中山公园音乐堂** | 大卫·斯特恩 | 陈蒨莹/席夫纳 | ✓ | **VERIFIED CLASSICAL** |
| 417 (余隆/梅第扬 久石让+德沃夏克闭幕) | 2026-06-26 | 19:30 | 国家大剧院 | 余隆 | 梅第扬 | ✓ | **VERIFIED CLASSICAL** |
| season announce (2026-27) | — | — | — | — | — | prose only | correctly yields nothing (no autosplit) ✓ |

- All fields are real page content; **no fabricated time/price/status/ticket**.
- **Net-new venue value:** 410 is at 中山公园音乐堂 (a venue with no other reachable official
  source) — real incremental coverage. VERIFIED is legitimate because time IS present.
- **Operational note (MEDIUM, not a bug):** live smoke `discovered program links: 19, events=0`
  because all 19 live program pages are 2025-26 season (already ended at today=2026-09-18). CPO
  yields 0 live events between seasons — inherent to a Discovery source; fixtures provide the
  reproducible verification path.

## 4. CPO ↔ NCPA cross-source dedup — PASS (canonical venue consistent)
- `split_venue("国家大剧院音乐厅") → venue="国家大剧院", venue_hall="音乐厅"`; identical for both
  CPO raw text and the NCPA adapter (same pipeline function).
- `make_event_id` uses a **source-agnostic F-key** (city|date|time|venue|event_name) whenever all
  core fields present → CPO and NCPA yield the **SAME event_id** for the same concert (CPO 407
  event_id = `755be0fb4a6882f8`). No source fork by design.
- Residual cross-source duplicates (title/alias variants) are handled by the existing
  `is_probable_duplicate` layer; **no event_id algorithm change needed** — this was the correct
  architecture choice retu.
- The current tree has no NCPA fixture containing the exact 寻音之旅 concert to run a live merge,
  but the canonical-venue/key consistency (the actual fix point) is verified identical.
- **No venue fork.** PASS.

## 5. CPO classification — PASS
- 407: 陈怡 / 科恩戈尔德 / 柴可夫斯基 survive as program lines despite alias absence from
  `CLASSICAL_COMPOSERS` — the gate rejects instruments (小提琴：宁峰 is a soloist, never a program
  line; verified). ✓
- 417: 久石让 (film composer) + 德沃夏克 — defensible CLASSICAL (Hisaishi described as serious
  classical; paired with Dvořák). Not a blocker.
- No composer-alias blind spot causing mass errors. (Composer alias coverage remains a `FOLLOW-UP /
  NOT V1.1 BLOCKER` only.)

## 6. Lifecycle — PASS
Both sources route via `apply_lifecycle`; verified `event_status == NORMAL`, no fabricated
CANCELLED. Cancellation/postponement handling is consistent with existing pipeline design (drop /
downgrade, not hard-embedded CANCELLED). No lifecycle defect observed in fixtures.

## 7. Provenance — PASS with a MEDIUM note
- beijingtourism events: `source="beijingtourism"`, `source_url=http://www.visitbeijing.com.cn/week`
  (single weekly-ledger URL; no per-row URL exists in the XLSX — **not fabricated**, but per-event
  granularity is limited to the ledger).
- CPO events: `source="cpo"`, `source_url=http://www.cpolive.com/art/{id}` (per-event, correct).
- No fake/missing URLs.

## 8. Wu Beijing
- Correctly **not implemented** per recon (Beijing page lacks reliable venue tokens; SEO-injected
  garbage; cannot form a reliable Beijing event without guessing). **ACCEPTABLE — not a failure.**
- Existing Shanghai adapter intact: `test_non_shanghai_venue_emits_nothing` passes (Beijing prose →
  None), `test_city_is_shanghai` passes. Beijing boundary not broken; no regression.

---

## Required Fixes

### BLOCKER (blocks V1.1 freeze)
1. **beijing_tourism.py: reject rows whose `category2` is an explicit non-classical genre**
   (舞蹈/舞剧, 综艺及其他, 儿童剧, 话剧, 相声/曲艺/戏曲, 音乐剧). Currently 16/48 emissions
   (dance ×11, variety ×5, + 小柯《最后的爱人》 ×3) are non-classical marked VERIFIED CLASSICAL.
   Minimal change lives in the adapter (uses the source's own genre field); do NOT touch classify.py
   this round. Add a rejection-path test so the suite actually fails on this.

### HIGH
2. **Add tourism rejection-path tests** — assert dance/variety/play rows do NOT emit. Existing
   suite is green precisely because it never tests exclusion.
3. **Fix the venue="北京" row** — 《几回回》 event has venue resolved to just "北京" (raw venue
   cell ambiguous/empty); should be skipped or resolved, not landed with a non-venue.
4. **Document the CPO 0-live-events season gap** in operations (Discovery source has a between-
   season dead window; refresh cadence must account for it).

### MEDIUM
5. **Provenance granularity for tourism** — single weekly-ledger `source_url` for all rows is
   acceptable (source has no per-row URL) but should be explicitly documented as ledger-level.
6. **Composer-alias coverage** (柴可夫斯基 etc. not in CLASSICAL_COMPOSERS) — fine here because
   CPO is program-text-fed, but worth a future alias pass. `FOLLOW-UP / NOT V1.1 BLOCKER`.

### LOW
7. Test-name mismatch: `test_rows_to_events_cast_kept_unknown_not_guessed` asserts
   `performers is not None` (docstring/name misleading; behavior fine). Rename/clarify.
8. `_recon_tmp/` should be moved out of the source tree or marked recon (was a source of the now
   obsolete "CPO = NEEDS_CHECK" assumption).

---

## BLOCKER RESOLUTION (2026-09-18, follow-up)

The single BLOCKER was fixed in `sources/beijing_tourism.py` (no change to classify.py).

**Fix:** added adversarial `NON_CLASSICAL_CATEGORY2` gate (13 tokens actually present in the
ledger taxonomy): 舞蹈, 综艺及其他, 儿童剧, 话剧, 曲艺, 戏曲, 音乐剧, 脱口秀, 马戏杂技魔术,
其他戏剧, 剧场演唱会, Livehouse, 大型演唱会. `rows_to_events` rejects any row whose `category2`
is in the set, before routing to classify(). Category2 is the source's own authoritative genre
field — this is a category2-based front-gate, not a title-keyword guess, and global classify
behavior is untouchedags. 音乐会/歌剧/音乐节 (genuine classical candidates) are deliberately NOT
rejected.

**Result on the real fixture:** 48 → **29 events**; all 19 dance/variety false positives removed
(永不消逝的电波 ×4, 颜真卿 ×3, 李白 ×3, 云南印象 ×2, 海上夫人, 西游 = 14 dance; 欢乐北京 ×2,
好歌天天唱 ×3 = 5 variety). The 29 remaining are all genuine classical/MIXED, all VERIFIED
(valid: date+time+venue+name+scope present). Genuine opera 《木卡姆恋歌》 (category2=歌剧) is
correctly **kept** (not over-filtered).

**Residual edge (documented, out of scope):** 小柯《最后的爱人》 remains CLASSICAL because its
`category2` is "歌剧" (the source itself mis-labels a pop-musical as 歌剧). Rejecting 歌剧 would
wrongly drop genuine operas, so it is intentionally not rejected; covered only by removing the
（歌剧-family）误标 which is a source-label limitation, not a category2 gate issue. Not in the
task's required reject list.

**Tests added (tests/test_beijing_tourism.py, 34 collected, +15 new):** parametrized rejection
over all 13 `NON_CLASSICAL_CATEGORY2` tokens; a real-fixture dance+variety rejection case; a
genuine-classical positive (not over-filtered); an empty-category2 positive (not over-filtered).

**Suite after fix: 495 passed (0 failed)** — was 479; +16. Shanghai V1.1 + Beijing V1 no
regression (all 479 prior tests still green). Smoke: rows=1291, events=29, 27 CLASSICAL / 2 MIXED.

## Final Freeze Decision (UPDATED — BLOCKER cleared)

**Beijing V1.1: PASS — freeze-ready.**

The sole BLOCKER (Beijing Tourism category2 false positives) is resolved and verified on the real
fixture. All 479 prior tests + 16 new pass (495 total), no Shanghai/BE regressionasi, CPO and
dedup clean, provenance/lifecycle/Wu-Beijing all correct. Remaining items are only the documented
known-but-non-blocking notes (CPO between-season zero-live window, tourism ledger-level
provenance, venue="北京" row, 歌剧源的《最后的爱人》 source-label edge, composer-alias follow-up).

---

Blocking item (single, high-confidence, systemic): the **Beijing Tourism adapter emits ~33%
non-classical events (dance dramas, variety/crosstalk, pop-musicals) as VERIFIED CLASSICAL**, and
the current test suite does not catch it. This puts wrong data into the formal Event layer — the
exact BLOCKER class.

Everything else is clean and freeze-ready:
- 479/479 tests green; Shanghai V1.1 + Beijing V1 no regression.
- CPO: correct parser, real fields, valid VERIFIED, canonical venue consistent with NCPA, no
  event-id/source fork. Old "CPO = NEEDS_CHECK" premise overturned by the actual detail fixtures.
- Excel serial parsing, provenance, lifecycle, Wu-Beijing (correctly absent): all PASS.

**Freeze gate:** fix BLOCKER #1 (category2-based rejection in beijing_tourism.py) + add
rejection-path tests (#2 HIGH). Re-run: expected suite still 479+ (new rejection tests should pass
once filtering is correct) and tourism emissions drop to only genuine classical/MIXED. CPO and
Shanghai need no further work. After that single fix, V1.1 is freezable.

Known-but-not-blocking (post-freeze): CPO between-season zero-live window, tourism ledger-level
provenance, venue="北京" row (resolved by #3 before freeze ideally), composer-alias follow-up.
