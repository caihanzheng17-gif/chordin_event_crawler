# V1.2 Source Trust & Provenance Audit Report — 2026-09-19

Audit of source trust + source_url provenance across all ChordinEngine source
adapters. **Constraints honored:** Event schema frozen (V1.1, 20 fields); no
live smoke / no real website access; no new adapters / cities; no
classification / dedup / lifecycle changes; old reports marked historical-only;
no new live results fabricated.

Authoritative matrix: `chordin_event_crawler/SOURCE_TRUST_MATRIX.md`.

## A. 来源可信度矩阵 (summary)

Per-source capability matrix with Discovery/Detail/Ticketing, field
completeness, VERIFIED likelihood, source_url quality, recommended run
frequency — see SOURCE_TRUST_MATRIX.md §1 table (11 sources, SH+BJ).

## B. Provenance issues

| # | Issue | Adapters | Sev |
|---|---|---|---|
| P1 | `source_url == ""` (API-only, no verified page URL in-tree) | anticket, sso, 北京音乐厅 | LOW |
| P2 | `source_url == ""` (documented in-code) | SHOAC | LOW |
| P3 | `source_url` ledger-level (not per-event) | 北京旅游网 | LOW |
| P4 | `source` slug naming inconsistent (snake/CJK/brand) | all | NONE |

Every adapter has stable unified `source`; none bypass the shared pipeline.

## C. Fixes + regression tests (minimal, test-only)

- New `tests/test_source_provenance.py` — **7 tests**. Pins good-URL adapters
  (NCPA, 上海音乐厅, LeYou, 北京旅游网) AND pins that anticket / sso /
  北京音乐厅 must emit `source_url == ""` (never a fabricated URL).
- No schema / behavior change. Anti-fabrication rule upheld (SHOAC precedent).
- Quality layer `missing_source_url` flag = runtime signal for the empty ones.

## D. 遗留物清单 (NOT deleted, per constraint)

- `_recon_tmp/` — 37 recon files (html/txt/json/jsonp: ncpa/cpo/nbc/wu/zmyyh…)
- `_review_leyou_out.txt` — 28 KB LeYou review dump
- `_wt.txt` — 394 B wticket dump
- `__pycache__/` — 5 dirs; `.pytest_cache/` — repo root + inner

## E. Production vs Discovery grading

- **Production (on-sale calendars, VERIFIED-able):** 上海音乐厅, Anticket,
  SHOAC, SSO, NCPA, 北京音乐厅
- **Discovery / safety-net:** LeYou, Wu, 北京旅游网, CPO, CNSO
- CNSO 近期新闻流皆回顾 → live 0 节目 = expected, not an outage (恒 NEEDS_CHECK).

## F. Full test result

`python -m pytest chordin_event_crawler/tests -q` → **528 passed** (0 fail).
Baseline climb: 497 → 521 (concurrent quality layer) → **528** (+7 provenance).

## G. Next-stage run strategy

- Daily: 6 production on-sale calendars.
- Weekly: LeYou Discovery, 北京旅游网 ledger, CPO, CNSO, Wu.
- Quality gate each run: `quality.check_event`/`status_risks`; treat
  `missing_source_url` for the 4 API-only sources as explicit caveat, not error.
