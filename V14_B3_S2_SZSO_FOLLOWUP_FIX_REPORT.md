# SZSO FOLLOW-UP FIX REPORT (V1.4-B3-S2)

Date: 2026-09-22
Scope: Focused Follow-up Fix Batch for `sources/szso.py` (adapter-layer only).
Status: **READY_FOR_REVIEW** (NOT FROZEN — awaiting Qwen independent follow-up review).

## 1. Changes

All changes are **adapter-layer only** (`sources/szso.py`, `tests/test_szso_adapter.py`,
`scripts/szso_smoke.py`) plus 5 new live-derived fixtures. No Frozen Core, no
normalize/classify/validate/dedup/lifecycle/session_split, no Event model, no
general adapter framework touched.

### P0 — Date parser (the Qwen Freeze blocker)
Rewrote `_DATE_FULL_RE` / `_DATE_MD_RE` to allow whitespace around 年/月/日 and
the separators `年 . - /`. Now supports:
- `YYYY年M月D日` and `YYYY 年 M 月 D 日` (spaced) — the Qwen `2024 年 11 月 15 日` blocker
- `YYYY/M/D` and `YYYY-M-D` (slash / ISO dash) — the DP audit gap
- all previously-working forms (`2026年10月16日`, `2027.01.09`, `2026.09.06`, …)
- still **rejects** season ranges `2024-2025音乐季` / `2026-2027音乐季` (no false year)

Because past slash/spaced-dated concerts can now have their date read, `_is_past`
correctly filters them — **past events no longer leak into upcoming**.

### P1 — Venue / hall resolver
- Garbage-venue (山海湾: show title contains the venue): `resolve_venue` now
  skips `作者:/浏览:/浏览量` meta noise and reads the real `地址`/`活动地点` value.
- 购票小程序 (唐璜 buy-button page): `_strip_venue_ui` drops `购票小程序|购票|订票`
  tokens, and `_split_venue_text` refuses a purchase-UI hall → `深圳音乐厅`, hall=None.
- `地 点：深圳西乡会堂` (spaced label) and `📍地址` (emoji label): `_VENUE_LABEL_RE`
  is whitespace/emoji-tolerant but **not** ASCII-wrapper tolerant (so `-演出地点-`
  decor no longer yields a `-` venue / 龙岗 regression).
- `活动地点` → `深圳美术馆一层大堂` (山海和鸣) now recognized; 西乡会堂/深圳美术馆
  added to the adapter's venue token set.

### P1 — Program parser
Headerless `作曲者 : 作品名` template (Hämmerlin Ravel/Berlioz) now detected via
`_is_work_line` (a work-line = `NAME : TITLE`, non-prose, tiny, and NOT a
指挥/钢琴/时间… role label). Real repertoire is preserved:
`拉威尔 G大调 / D大调(左手) / 柏辽兹 幻想交响曲` no longer set to None.

### P1 — Fixtures + regression tests
Added 5 live-captured fixtures:
- `detail_hammerlin_ravel.html` (slash date 2025-09-26 PAST + headerless program)
- `detail_shanhaiwan.html` (title-holds-venue, 地址 card, yearless→NEEDS_CHECK)
- `detail_tangxie_donjuan.html` (购票小程序 page)
- `detail_shanhai_heming.html` (spaced 2026-10-01 FUTURE + 活动地点 深圳美术馆)
- `detail_xixiang_huitang.html` (spaced 地 点： label + 2026-02-02 PAST + 西乡会堂)

Added 16 regression tests (TestFollowUpDateParsing / VenueParsing / ProgramParsing).

### Smoke metric correction
Split the misleading `UPCOMING` into `CONFIRMED_UPCOMING` (date resolved AND
date >= today) vs `NEEDS_CHECK_UNDATED` (no resolvable date), plus `PAST_FILTERED`.
NEEDS_CHECK is counted honestly, never force-filtered to inflate a number.

## 2. Tests

- SZSO adapter: **51 passed** (35 existing + **16 new**), 0 failed.
- Full suite: **877 passed / 0 failed / 0 skipped / 0 error** (baseline 861 → +16).

## 3. Smoke (live, re-run this session)

```
RAW_COUNT=117
DISCOVERY_STATUS=PARTIAL
CONFIRMED_UPCOMING=7   NEEDS_CHECK_UNDATED=6   PAST_FILTERED=106   EXCEPTION_COUNT=0
total built events=13; RAW rows=117
CITY_COUNT=13   VENUE_COUNT=5 (distinct venue+hall slots)
CLASSICAL=7  MIXED=2  NON_CLASSICAL=0
TICKET_STATUS=UNKNOWN=13
PROGRAM_COVERAGE=12/13
MULTI_SESSION_DAYS=3
```

The date fix corrected history: **106 past sessions** that previously leaked into
"UPCOMING" as NEEDS_CHECK noise are now past-filtered. Only 7 genuinely-future
events remain in CONFIRMED_UPCOMING (光明之声 09-23, 山海和鸣 10-01, 新世界 10-16,
继续宠爱 10-27, 拉赫林 2027-01-09 ×3).

## 4. Frozen Core SHA

`models/event.py`, `pipeline/{dedup,identity,event_diff,event_lifecycle,quality_flags,validate}.py`
— **7/7 SHA256 = V13_FREEZE_MANIFEST.md** (recomputed). `normalize/classify/lifecycle/session_split`
all unchanged (hashes identical to prior baseline).

## 5. Date parser verification

| format | result |
|---|---|
| 2024年11月15日 | 2024-11-15 |
| 2024 年 11 月 15 日 | 2024-11-15 |
| 2025/9/26 | 2025-09-26 |
| 2025/11/16 | 2025-11-16 |
| 2026年10月16日 | 2026-10-16 |
| 2026-10-16 | 2026-10-16 |
| 2027.01.09…11:00/16:00/20:30 | 2027-01-09 + 3 times |
| 2024-2025音乐季 | None (rejected) |

- Past events (Hämmerlin 2025-09-26, 西乡会堂 2026-02-02) → **not in upcoming** (0 events).
- Future events (山海和鸣 2026-10-01) → **in upcoming** (1 event, VERIFIED).
- Undatable (yearless 山海湾) → **NEEDS_CHECK**, never assigned a fake future slot.
- Original formats unchanged (no regression).

## 6. Venue verification

| page | before | after |
|---|---|---|
| 山海湾 | garbage `"交响乐《山海湾》…作者:…浏览:4053"` | `深圳万象天地剧场` |
| 唐璜 | `深圳音乐厅` / hall=`购票小程序` | `深圳音乐厅` / hall=`None` |
| 山海和鸣 | venue=None | `深圳美术馆一层大堂` |
| 西乡会堂 | `地点：深圳西乡会堂` (label leaked) | `深圳西乡会堂` |
| 龙岗 (fixture) | `龙岗国际艺术中心·歌剧厅` | unchanged (no regression) |

All canonicalization stays in the adapter; normalize.py untouched.

## 7. Program verification

Headerless Ravel/Berlioz page (Hämmerlin): previously `program=None` → now preserved
(`拉威尔 G大调 / D大调"左手" / 柏辽兹 幻想交响曲`). Cast lines (指挥/钢琴) are NOT
swallowed as program. All 14 detail fixtures keep program (prog=Y); the only live
program-less event is the genuinely program-less 清华专场 (undatable, venue=None).

## 8. Cross-source verification

All SZSO↔SZYHT positives/negatives unchanged:
- 拉赫林 11:00 ↔ real SZYHT fixture → **True**; 16:00/20:30 ↔ SZYHT I → **False**.
- 新世界 2026-10-16 20:00 ↔ SZYHT mirror → **True**.
- Negatives (different show/venue) → **False**.
- Full-cast performers-conflict (`_aux_conflicts`) documented limitation → unchanged (frozen engine).
- Multi-session rakhlin still **3 events, 3 distinct F-ids** (8fb1/10a4/df6c), VERIFIED,
  per-session programs (Bach/Prokofiev/Berg) — F-ids byte-identical to before the fix.

## 9. Remaining concerns

- **No BLOCKER.** All three review blockers (spaced-date, venue garbage, headerless
  program) are fixed with evidence.
- Minor/non-blocking: `19:30-20:30` time-ranges collapse to the start time (correct,
  not two sessions); tangential `continue_love` (non-classical) routing to
  NEEDS_CHECK is pre-existing pipeline/classifier behavior, unrelated to these fixes.
- Live archive is non-deterministic run-to-run (a page may time out), so exact live
  smoke counts can shift slightly; the direction and honesty of the metrics are stable.
- Declining to extend `test_dedup_cross_source_v14.py` (cross-source coverage lives in
  `test_szso_adapter.py`, consistent with prior batches).

## 10. Recommendation

**READY_FOR_REVIEW** — proceed to Qwen independent follow-up review. No frozen-Core
change is required; all concerns are adapter-layer and evidenced. (I do not self-declare
FROZEN.)
