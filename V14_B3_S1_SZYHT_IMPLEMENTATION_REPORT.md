# V1.4-B3-S1 SZYHT Implementation Report

Date: 2026-09-22
Adapter: `深圳音乐厅 szyyt.com`（Shenzhen Concert Hall）
Status: **READY_FOR_REVIEW**

---

## 1. Status

**READY_FOR_REVIEW**

- `sources/szyyt.py` completed and verified offline (real fixtures) and live (1 run).
- 38 new SZYHT tests; full suite **826 passed / 0 failed / 0 skipped / 0 error** (baseline 788 + 38).
- 7/7 Frozen Core **SHA256 MATCH** — zero core drift.
- Live smoke clean: 32/32 events, city=深圳, venue=深圳音乐厅, 0 exceptions.

_This adapter is not declared FROZEN here; that decision awaits an independent review._

---

## 2. Source Structure

- Official venue site, vanilla **SSR** (无 SPA/CSR/无 JSON API).
- **Homepage** (`https://www.szyyt.com/`) exposes a **curated hero slider + promo cards** (`<a href="/performance/show_<id>.html">` wrapping `name`/`time` divs). It is a featured/current slate, **not** a sitewide future-performance index.
- **Detail pages** `show_<id>.html` are真 HTML; field labels (`演出：`/`地点：`/`票价：`…) are real markup, not JS-rendered.
- **Tickets** live on a separate SPA sub-domain `tickets.szyyt.com/szconcerthall/#/ticket/detail/<id>`; the ticketing SPA is not crawled.

---

## 3. Adapter

`chordin_event_crawler/sources/szyyt.py` (single-file adapter, no BaseAdapter / GenericCrawler / Registry / Runner).

Pipeline path used: `build_event → normalize → classify → validate`, then `apply_lifecycle` — all core steps untouched.

- **Discovery**: anchor-scoped parse of homepage promo cards → `DiscoveredShow(show_id, title, event_date, start_time, source_url)`; dedups by `show_id`; filters past dates.
- **Detail**: `ParsedShow` with real `演出`/`地点`/`票价` extraction; venue/hall split at the adapter layer (venue=`深圳音乐厅`, hall=`二楼演奏大厅`/`五楼小剧场`/`演奏大厅` as the page writes it).
- **City**: pinned `深圳` from venue/address (stable, never guessed from title).
- **Identity**: `make_event_id` from pipeline.dedup (NOT reimplemented).
- **Source URL**: official detail page; `buy_url` kept as adapter-internal diagnostic only, never promoted into Event schema.

**Fix applied during completion** — homepage hero-slider mis-pairing: the hero slider carries bare `<a href="…show_X.html"><img></a>` anchors with no name/time; the earlier regex paired those hrefs with the *next* card's title/date (e.g. `show_100001048611151` 安娜·奈瑞贝科 was labeled 月满·流光). Discovery is now **anchor-scoped** (name/time read only inside the same `<a>…</a>`). Regression test: `test_discover_does_not_mis_paire_hero_slider`.

---

## 4. Fixtures

`chordin_event_crawler/fixtures/szyyt/` — all **real HTTP responses** captured live 2026-09-22 (no hand-fabricated HTML):

| File | Coverage |
|---|---|
| `homepage.html` | Discovery (curated slider + promo cards, 32 future) |
| `show_100001012253485.html` | 星辰与诗篇 (Liszt recital; **full programme + price + performer**) |
| `show_100001034626716.html` | 法佐·塞依 (priced) |
| `show_100001043029457.html` | 卡蒂雅 (**real SOLD_OUT token**) |
| `show_100000988433573.html` | 深圳交响乐团 海之交响 (orchestral; page lists only "曲目以演出当日为准" → program None) |
| `show_100001015027551.html` | 月满·流光 (fusion pops; hall 五楼小剧场) |
| `show_100001048611151.html` | 安娜·奈瑞贝科 (hero-slider mis-pair regression) |
| `show_100001026229427 / 027669173 / 029737768.html` | 拉赫林的疯狂一日 **I/II/III** (multi-session, same day) |
| `show_100001041637612.html` | 从莫扎特到拉赫玛尼诺夫 — 广州交响乐团 tour (cross-source case) |

Cross-source fixture added: `fixtures/gso/concert_2026-11-29.html` (the same GSO tour as listed by GSO).

---

## 5. Tests

`chordin_event_crawler/tests/test_szyyt_adapter.py` — **38 tests**, fixture-driven (no network).

- **Discovery**: finds real cards; detail URL correctness; hero-slider no-mis-pair; no duplicate ids; past filtering; missing-field safety.
- **Detail**: title/date/time; venue+hall split (all three hall variants); program preserved; price preserved; orchestral program None (honest); performers=soloist; conductor only-from-program; soloists not invented; ensemble text kept verbatim.
- **Ticket/status**: SOLD_OUT from real token; UNKNOWN without a token (buy-button ≠ ON_SALE); buy_url is diagnostic-only.
- **Event**: classify→CLASSICAL / pops NOT forced CLASSICAL; VALIDATE ✓; data_status VERIFIED vs NEEDS_CHECK (honest); SOLD_OUT ≠ CANCELLED.
- **Identity**: F-ID stable across re-parse; matches `make_event_id`; 3 multi-session IDs distinct; different programs distinct.
- **Negative**: non-target page → no discovery; invalid date → no event fields; sparse detail not fabricated as VERIFIED.
- **Cross-source dedup**: positive control (same real concert → True); negative date/slot (GSO tour → False, documented); negative program/performer → False.

---

## 6. Live Smoke

`chordin_event_crawler/scripts/szyyt_smoke.py` (added). Run 2026-09-22 (real network):

```
=== SZYHT (深圳音乐厅) live smoke (2026-09-22) ===
RAW_COUNT=32  UPCOMING_COUNT=32  EXCEPTION_COUNT=0
CITY_COUNT=32/32 (city=深圳)
VENUE_COUNT=32/32 (venue=深圳音乐厅)
CLASSICAL_COUNT=27  NEEDS_CHECK_COUNT=2
DISCOVERY_STATUS=PARTIAL
```

- `city == 深圳` ✓ and `venue == 深圳音乐厅` ✓ for all 32.
- 0 exceptions across all 32 detail fetches.
- Real prices and a real live `SOLD_OUT` token observed (汉努·林图/新加坡交响乐团, 2026-10-23).
- If network is down the script reports `LIVE_SMOKE=BLOCKED_BY_ENVIRONMENT` and exits 1 (fixture/offline suite unaffected).

---

## 7. Cross-source Dedup

`NO_VERIFIED_CROSS_SOURCE_OVERLAP` (at event-dict level), with one **real shared concert documented as an honest non-merge**:

- The same real 广州交响乐团 programme "从莫扎特到拉赫玛尼诺夫" appears on **szyyt.com** (2026-11-29 15:30, 深圳音乐厅) and on **gso.org.cn** `concert-2026-11-29` (raw page venue **深圳音乐厅**, 主办: 广州交响乐团、深圳音乐厅).
- However the **GSO adapter pins every concert to its canonical home venue 星海音乐厅/广州** (an intentional, frozen-adjacent choice for in-house season events), so it emits that tour with venue=星海音乐厅/city=广州.
- `is_probable_duplicate(szyht_event, gso_event)` is therefore **correctly False** (different venue+city). This is **not** a dedup-engine failure — it is a real venue-pinning divergence. Reported as an honest negative; **no overlap was manufactured**.
- Positive/negative controls run against the real fixtures confirm the frozen engine behaves correctly (same concert → True; different programme → False).

SZSO (深圳交响乐团) is recon-grade only (no adapter/fixture yet); Wu/Xinghai/NCPA/上海 are different cities — no same-slot overlap.

---

## 8. Data Integrity

- **VERIFIED statements**: title, date, time, city, venue, hall, performers (as-source), program (when present), price, event status NORMAL, and SOLD_OUT only from an explicit 已售罄 token. `buy_url` present on detail.
- **Honest absence (no fabrication)**:
  - `conductor` filled only when programme text names one (the 演出 line mixes 指挥/乐团/独奏 in inconsistent `指挥/张` vs `指挥：张` vs `曲子` formats, so it is not parsed speculatively).
  - `soloists` left None unless program-derived.
  - `ticket_status = UNKNOWN` when no explicit token (a buy button is not ON_SALE).
  - `program = None` when the page only says "曲目以演出当日为准".
  - `data_status = NEEDS_CHECK` for non-classical / program-less events; `VERIFIED` only for confirmed classical events.
- Event schema unchanged; no new event attributes; `source_url` always the official detail page.

---

## 9. Discovery Completeness

**`DISCOVERY_STATUS = PARTIAL`**

The homepage is a **curated hero slider + upcoming promo cards** (32 future shows observed). It is not a complete sitewide future-performance index and provides no pagination/sitemap enumeration here. Covering the full season would require a further index (e.g. an events listing/category page), which is out of scope for this adapter. PARTIAL is the accurate status — not COMPLETE.

---

## 10. Frozen Core Integrity

`chordin_event_crawler/V13_FREEZE_MANIFEST.md` — **7/7 SHA256 MATCH**:

| File | Status |
|---|---|
| `models/event.py` | ✅ `3bed8d32…` |
| `pipeline/dedup.py` | ✅ `2b822973…` |
| `pipeline/identity.py` | ✅ `8eee5de1…` |
| `pipeline/event_diff.py` | ✅ `9bd59123…` |
| `pipeline/event_lifecycle.py` | ✅ `a80e6f15…` |
| `pipeline/quality_flags.py` | ✅ `1a8fe124…` |
| `pipeline/validate.py` | ✅ `a9c77b1e…` |

`normalize.py`, `classify.py`, `lifecycle.py`, `quality.py` untouched. Only the SZYHT adapter, its tests, its smoke script, and its fixtures (plus one GSO cross-source fixture) were added.

---

## 11. Known Limitations

1. **Conductor/soloists under-elaborated**: SZYHT bundles 指挥/乐团/独奏 into the 演出 line in inconsistent formats; the adapter conservatively keeps that string in `performers` and only fills `conductor` from programme text. Fully separating cast would need fragile format parsing and risk mis-attribution — deferred.
2. **Orchestral programme often absent** on the source ("曲目以演出当日为准"); program stays None rather than guessed (SZSO site remains the richer 曲目 source, recon-grade only).
3. **GSO tour non-merge** (see §7): the GSO adapter's venue pinning means the shared 广州交响乐团 Shenzhen tour cannot merge at event-dict level. Core is not modified to "fix" this; it is documented.
4. **DISCOVERY = PARTIAL**: only the curated homepage slate is covered; a complete future-performance index is not exposed on this surface.
5. **ticket_status** is UNKNOWN for most events (source rarely carries an explicit status token); only 已售罄/售罄 and a few stop-sale tokens are mapped.

---

## 12. Final Verification

| Check | Result |
|---|---|
| Adapter implements pipeline path | ✅ build_event→normalize→classify→validate→lifecycle |
| Real fixtures (no fabricated HTML) | ✅ 11 szyyt + 1 GSO |
| Tests added | ✅ 38 new |
| Full suite | ✅ **826 passed / 0 failed / 0 skipped / 0 error** (baseline 788 + 38) |
| Live smoke | ✅ 32/32, city/venue correct, 0 exceptions, DISCOVERY=PARTIAL |
| Cross-source dedup | ✅ honest NO_VERIFIED + real non-merge documented + engine controls |
| Frozen Core 7/7 | ✅ SHA256 MATCH |
| Core/schema untouched | ✅ no Event-schema, dedup, identity, normalize, classify changes |

**Final status: READY_FOR_REVIEW.** Not frozen; an independent review should run before any freeze decision.
