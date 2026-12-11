# ChordinEngine Event Crawler (`chordins-core`)

Classical-music event discovery adapters, shared normalization/dedup/lifecycle pipeline, and offline verification suite.

## Repository Structure

- [`chordins_core/`](chordins_core/) — Canonical Python package:
  - [`chordins_core/models/`](chordins_core/models/) — Frozen Event schema & candidate models
  - [`chordins_core/pipeline/`](chordins_core/pipeline/) — Normalization, session split, classification, dedup, validation, lifecycle, SQLite projection & M4 recommendation
  - [`chordins_core/sources/`](chordins_core/sources/) — Venue & promoter source adapters across Beijing, Shanghai, Guangzhou, Shenzhen, Tianjin, Hong Kong, and national project leads
  - [`chordins_core/fixtures/`](chordins_core/fixtures/) — Offline HTML/JSON test fixtures (excluded from wheel build)
- [`scripts/`](scripts/) — Operational runners, smoke checks, M4 publish/render utilities, and one-shot data repair/verification drivers
- [`tests/`](tests/) — Automated `pytest` test suite
- [`docs/`](docs/README.md) — Categorized documentation index:
  - [`docs/README.md`](docs/README.md) — Documentation hub & formal delivery status overview
  - [`docs/architecture/`](docs/architecture/) — System architecture, runtime data layer, and package structure baselines
  - [`docs/delivery/`](docs/delivery/) — National & city-level delivery reports
  - [`docs/sources/`](docs/sources/) — Cross-source matching, source trust matrix, and source lifecycle docs
  - [`docs/verification/`](docs/verification/) — Architecture consistency verification, data quality audits, and repository cleanup reports
  - [`docs/archive/`](docs/archive/) — Historical phase records (`V1.x`, `M1`–`M7`, `DQ`, `S1`, etc.)

## Quick Start

```bash
# Install dependencies (using uv)
uv sync --extra dev

# Run the test suite
uv run pytest
```

---

## Historical V1 Notes (Preserved)

> **V1.2 — Data Quality layer (derived, non-mutating).** Added
> `pipeline/quality.py` + `tests/test_quality.py` + the offline
> `scripts/quality_report.py`. This is a **derived audit layer**, not a schema
> change: it reads events and returns a separate quality report. It **does not
> add any field** to the frozen Event schema (no `quality_reason` etc.), and it
> **never changes** `data_status` / `event_status` / `ticket_status`. See
> "§9 Data Quality layer" below.

> **Status note (2026-09-18 freeze audit) — this file is the V1-era README and is
> now substantially out of date.** What follows describes the original
> NCPA-only V1 build (13 tests). The project has since grown into **Shanghai V1.1
> + Beijing V1 / V1.1**: 10 adapters (NCPA, 北京音乐厅, CNSO, CPO, 北京旅游网,
> SSO, SHOAC, 上海音乐厅, 乐游上海/LeYou, Wu Promotion, Anticket), a shared
> Discovery→normalize→session-split→classify→validate→lifecycle→dedup pipeline,
> and **528 tests** across `tests/` as of 2026-09-19 (497 V1.1 + 24 V1.2 Data Quality
> + 7 concurrent Source Trust/Provenance tests — see
> `BEIJING_V11_REPORT.md`,
> `BEIJING_V11_FINAL_QA.md`, `BEIJING_V1_REPORT.md` for the newer city-line
> reports). The shared-pipeline model / frozen 20-field schema / no-LLM /
> no-embedding constraints described below still hold. The fixes from the
> 2026-09-18 Freeze audit are listed in the Freeze Checklist elsewhere in this
> workspace.

## 0. Before reading further: what I found first

Two things worth flagging up front, because they change the shape of "V1
done" from what the spec assumed:

1. **There is no existing repository.** This is a fresh container — no prior
   ChordinEngine code, no `test.csv`, nothing carried over from earlier
   sessions (the sandbox filesystem resets between tasks). Step 1 of the
   spec ("inspect existing repo") turned up nothing to inspect, so this is
   a from-scratch build, not an integration into something already there.
2. **This sandbox cannot make live HTTP requests to chncpa.org.** `bash_tool`'s
   network egress is limited to package registries (pypi/npm/github/etc.),
   not arbitrary websites. So a Python `requests.get("https://chncpa.org/...")`
   run *inside this container* will simply fail — not a code bug, an
   environment limit. What I *could* do is fetch pages with my own
   (separate) web-fetch tool and use that real content as fixtures. That's
   what I did — the fixtures below are genuine captured NCPA content, not
   invented text, but the adapter's own fetch step is a stub until this
   code runs somewhere with real internet access (e.g. your own machine/CI).

I did not stop and ask before building, per your instruction not to make you
re-explain — but wanted these two flagged clearly rather than glossed over,
since they materially affect what "tested against the real site" can mean
here.

## 1. Real-site findings (NCPA)

- `www.chncpa.org` — homepage and `/ycxm/...` project detail pages are
  plain server-rendered HTML/markdown-extractable text. No JS needed, no
  anti-bot wall hit. Fetched successfully twice (listing + one detail page).
- Detail pages give: per-date program breakdown (session split confirmed:
  a real 3-date project split cleanly into 3 sessions), performers embedded
  in the program text, composer/work names.
- Detail pages do **not** give: exact clock time, ticket price, or ticket
  sale status. Those live on `wticket.chncpa.org`, whose `robots.txt`
  disallows automated access — confirmed by an actual fetch attempt
  (`ROBOTS_DISALLOWED`). We respect that; there is no workaround in V1.
- **Consequence:** every NCPA-only event will have `start_time = null`
  (spec forbids guessing it) and therefore lands in `NEEDS_CHECK`, never
  `VERIFIED`, until a second, robots-permitting source supplies the time as
  the fallback (same Primary+1-fallback pattern already agreed for Work DB
  sourcing). This is the correct, honest V1 outcome, not a bug.
- No dynamic-loading/API-JSON shortcut was found or assumed — I only
  parsed what actually rendered in the fetch.

## 2. What was built

```
chordin_event_crawler/
  models/
    event.py            # the 20 frozen fields, untouched from spec
    raw_candidate.py
  pipeline/
    normalize.py         # date/time/venue cleanup, no over-cleaning
    session_split.py      # project -> per-date sessions
    classify.py           # rule-based CLASSICAL/MIXED/NON_CLASSICAL, no LLM
    dedup.py               # fingerprint + string similarity, no embeddings
    validate.py             # decides data_status only; never touches event_status
    build_event.py           # glues the above into one Event
  sources/
    ncpa.py                  # discovery regex + detail parser; fetch is a stub seam
  fixtures/
    ncpa_detail_papano.txt    # REAL captured NCPA page (Pappano/LSO, 3 dates)
    synthetic_cases.py         # clearly-labeled synthetic cases for paths the
                                 # one real page doesn't happen to cover
  tests/                        # 13 tests, all passing (see below)
```

Nothing outside this folder was touched. Work DB / `test.csv` were never
opened.

## 3. Deliberately NOT built (per spec §23, still true)

No LLM classification, no embeddings/vector DB, no automatic Work matching,
no nationwide crawler, no queues/k8s/microservices/proxy pool/captcha
bypass. `conductor` and `soloists` are currently `None` for NCPA — the raw
text doesn't clearly separate them from the general program text on the one
page I saw, and I didn't want to guess a splitting rule off a sample of one.
Flagging this as a likely near-term follow-up once more real pages are seen,
not solving it speculatively now.

## 4. How to run

```bash
cd chordin_event_crawler
pip install pytest --break-system-packages
python3 -m pytest tests/ -v
```

## 5. Test count & result

**13 tests, 13 passing.** Covering all 8 required cases from spec §21:
session split (3→3), missing-time→NEEDS_CHECK, cross-source dedup,
CLASSICAL/MIXED/NON_CLASSICAL, sold-out ≠ closed, raw preservation — plus a
couple of extra tests run directly against the real NCPA fixture (not just
synthetic data) to make sure the real page actually produces the expected
`NEEDS_CHECK` / `CLASSICAL` outcome, not just the synthetic ones.

## 6. Did real NCPA scraping actually succeed?

Partially, and I want to be precise about which part:

- **My own fetch of the live site (this conversation):** yes — I pulled the
  real homepage and one real project detail page and used that content
  as the basis for the fixture and the discovery-regex test.
- **The adapter code running as a standalone crawler:** not tested live,
  because this sandbox has no outbound network access to chncpa.org. The
  parsing logic runs correctly against the real captured content (that's
  what the tests check), but the "hit the live URL" step is a stub
  (`fetch_project_page`) that raises unless you inject real content — by
  design, so it can never silently pretend to have fetched something it
  didn't.

## 7. Known limitations right now

- `start_time`, `ticket_price`, `ticket_status` unavailable from NCPA's
  public pages (robots-blocked ticket subdomain) — see §1.
- `conductor`/`soloists` not split out yet from NCPA program text.
- Classification keyword list is small and illustrative, not a taxonomy —
  expected to need real-data-driven expansion once more pages are seen.
- Adapter fetch layer is a stub pending an execution environment with real
  internet access.
- Only one real detail page was captured (time/cost tradeoff for this
  pass) — the discovery regex has only been checked against one real
  listing row shape; other categories (歌剧/舞蹈/戏剧/戏曲/音乐剧) may format
  slightly differently and haven't been checked yet.

## 8. Suggested next step (not started — your call)

Given the ticket-subdomain block, the highest-leverage next move is
probably: pick one robots-permitting ticketing/aggregator source to serve
as the fallback that fills `start_time`/`ticket_price`/`ticket_status`, and
validate that choice against a handful of real events the way IMSLP/MusicWeb
were validated for Work DB — before wiring it in as a second adapter. I
haven't started that; flagging it as the next decision point rather than
just building it.

## 9. Data Quality layer (V1.2)

**What it is.** A *derived* audit over the frozen Event schema. `pipeline/quality.py`
reads `Event` objects and produces:

* `check_event(event) -> list[str]` — stable reason-keys for one event.
* `status_risks(event) -> list[str]` — `event_status`/`ticket_status`
  combination risks (derived findings only).
* `summarize(events) -> dict` — aggregate statistics (totals by data_status,
  music_scope, per-source counts / VERIFIED ratio / NEEDS_CHECK-reason
  distribution, and whole-population issue frequencies).

**Non-invasive by contract (and enforced by tests):**

* **No new Event fields.** The frozen 20-field schema is untouched — there is
  no `quality_reason`, no quality tag, nothing added to `Event`. Findings are
  returned as derived output only.
* **`data_status` semantics unchanged.** The quality layer never mutates and
  never reads data_status to *decide* anything in `validate.py`. It only
  *categorizes* by data_status in `summarize`. An event with
  `ticket_status = UNKNOWN` stays exactly where `validate.py` put it (e.g.
  `VERIFIED` if date/time/city/venue/title/music_scope are present) while the
  quality layer *separately* flags `ticket_unknown` — the layer is independent
  of the validation outcome by design.
* **No network, no live smoke.** The report entry point
  `scripts/quality_report.py` only reads a local JSON dump of events (or a
  bundled synthetic sample); it never fetches anything.

**Covered checks:** missing date / missing time / time being a non-concrete
token ("待公布", "待核") / missing city / missing venue / missing title /
music_scope undetermined / ticket_status UNKNOWN / missing source / missing
source_url / and `event_status×ticket_status` combination risks
(cancelled-or-postponed but tickets on sale; cancelled but data_status
VERIFIED). SOLD_OUT / CLOSED are deliberately never a risk (consistent with the
lifecycle rule that sale state is not a cancellation signal).

**Offline run:**

```bash
python scripts/quality_report.py --sample      # built-in demo dataset
python scripts/quality_report.py events.json   # your own Event[] dump
python scripts/quality_report.py events.json --json   # machine-readable only
```

**Tests:** `tests/test_quality.py` (24 tests) covers every fixture above plus
the non-mutation contract.
