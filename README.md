# Chordins (`chordins-core`)

A classical-music event discovery and near-term attendable concert recommendation system for the Chinese market (Mainland China and Hong Kong).

Rather than attempting exhaustive scraping of every performance nationwide, Chordins focuses on curated, high-value official sources and strict data quality to surface trustworthy, near-term attendable classical concerts.

---

## Core Principles

1. **Discover first, enrich later** — Capture valid leads and observations early without fabricating missing fields.
2. **Confirm concrete sessions before recommendation** — Only verified, concrete event sessions enter the recommendation pipeline.
3. **Project Leads are not Events** — A Project Lead represents a specific concert project, tour, or festival edition. It is distinct from a concrete `Event` session and cannot be recommended directly.
4. **Evidence-backed sessions only** — Concrete sessions must be backed by real source evidence before entering the event recommendation flow.
5. **National scope (Mainland China + Hong Kong)** — Discovery covers both Mainland China and Hong Kong.
6. **National + regional synergy** — National-level promoter/tour sources work alongside city- and venue-level official sources.
7. **Quality over exhaustiveness** — Prioritize a focused set of high-value official sources rather than broad, low-trust scraping.
8. **No blind cross-source merging** — Authoritative `Event` records are never auto-merged solely because two sources look similar.

---

## Architecture

Chordins is organized as a **5-layer logical architecture** within a modular monolith (not microservices):

1. **Discovery** — Discovers national tours, artists, festivals, and project leads across national and regional sources.
2. **Project Lead Lifecycle** *(P1 — implemented in isolation, pending final verification & Owner acceptance)* — Tracks `ACTIVE` / `INACTIVE` / `CLOSED` project states alongside per-city observation status and maturity.
3. **Concrete Event Confirmation** *(P2+ — planned, not yet implemented)* — Confirms real, concrete event sessions from project leads and other discovery sources.
4. **Evidence Claim & Fact Assessment** *(P2+ — planned, not yet implemented)* — Manages field-level evidence, source independence, freshness, conflicts, retractions, and corrections.
5. **Existing Event Pipeline & M4** — Processes confirmed events through normalization, session splitting, rule-based classification, deduplication, validation, lifecycle tracking, SQLite projection, and M4 recommendation filtering.

### Key Architectural Boundaries

- **Many-to-Many**: Project Leads and `Event` records have a many-to-many relationship.
- **Lifecycle Transitions**: Lack of new observations alone does not mean a project is inactive or closed; `INACTIVE` and `CLOSED` require their respective evidence and transition rules.
- **Candidates Stay Candidates**: Uncertain project-to-session links remain in candidate layers and are never promoted to confirmed associations automatically.
- **Conservative Cross-Source Relations**: Low-confidence cross-source relations never directly create an `Event`, generate a recommendation, or trigger an authoritative merge.
- **Recommendation Gate**: `is_recommendable = VERIFIED + CLASSICAL` remains the core recommendation gate and is not modified by auxiliary layers.
- **Roadmap Status**: P1 lifecycle is currently in final targeted verification and is **not** yet formally accepted; P2–P5 are **not yet implemented**.

---

## Current Coverage & Status

Coverage is tracked strictly by delivery status (sources or cities present in code without confirmed formal sessions are **not** treated as live):

| Status | Scope | Notes & References |
|---|---|---|
| **Formally Delivered (Mainland Cities)** | **Beijing, Shanghai, Shenzhen, Guangzhou, Tianjin** | See [FINAL_GZ_NATIONAL_CLOSURE_REPORT_20261209.md](docs/delivery/national/FINAL_GZ_NATIONAL_CLOSURE_REPORT_20261209.md) and [R1_T1_TJYY8_FORMAL_PUBLISH_RECORD.md](docs/delivery/cities/tianjin/R1_T1_TJYY8_FORMAL_PUBLISH_RECORD.md). Guangzhou additionally formally onboarded the 广州大剧院 `gzdjy` source (full-catalogue, PageSize=5 fix) in [M7I_GZDJY_FORMAL_DELIVERY_20261213.md](docs/verification/M7I_GZDJY_FORMAL_DELIVERY_20261213.md); current formal M4 delivery `20261213-223907-462849` (20 inputs / 987 observations / 230 recommendable / 69 INCLUDED). |
| **Formally Published (Hong Kong)** | **HKAF R4 (`hkaf`), LCSD (`lcsd`)** | See [R4_HKAF_FORMAL_PUBLISH_REPORT.md](docs/delivery/cities/hongkong/R4_HKAF_FORMAL_PUBLISH_REPORT.md) and [HK_LCSD_FORMAL_PUBLISH_REPORT.md](docs/delivery/cities/hongkong/HK_LCSD_FORMAL_PUBLISH_REPORT.md). |
| **Candidate Implemented, Pending Formal Publish Authorization** | **Hong Kong HK Phil candidate M4 (`hkphil`)** | See [R2_HONGKONG_HKPHIL_IMPLEMENTATION_REPORT.md](docs/delivery/cities/hongkong/R2_HONGKONG_HKPHIL_IMPLEMENTATION_REPORT.md). |
| **Adapter Implemented, Owner Review Passed, Pending Formal Publish** | **Hangzhou — Zhejiang Symphony Orchestra (`zjso`)** | See [ZJSO_ADAPTER_IMPLEMENTATION_AND_LIVE_VALIDATION_20261215.md](docs/verification/ZJSO_ADAPTER_IMPLEMENTATION_AND_LIVE_VALIDATION_20261215.md). Tribe Events structured discovery (sitemap + iCal + JSON-LD); live isolated validation of the 2026-12-27 New Year concert → VERIFIED+CLASSICAL+INCLUDED. Not formally published: M4 pointer not switched, no ZJSO data in formal delivery. |
| **Implemented, Pending Owner Acceptance** | **P1 Project Lead Lifecycle** | Isolated sidecar SQLite lifecycle tracking; currently under final targeted verification. |
| **Ongoing Development** | **Nanjing, Wuhan**, national project discovery | Regional source prechecks/expansion and national promoter lead discovery. |
| **Observation / Deferred** | Other unconfirmed regional or deferred sources (e.g., Macau, `hksl`, `hkco`) | No confirmed formal sessions in production delivery; not marked as launched. |

> Chordins does not claim exhaustive coverage of all classical music performances across China.

---

## Repository Structure

```text
chordin_event_crawler/
├── README.md                  # Project overview, architecture, and entrypoints
├── pyproject.toml             # Package metadata (`chordins-core`) & pytest config
├── uv.lock                    # Locked dependency versions
├── requirements.txt           # Minimal runtime/test dependencies (`requests`, `pytest`)
├── .python-version            # Pinned Python version (3.12)
├── .gitignore                 # Excludes runtime runs, SQLite DBs, caches, and .venv
├── chordins_core/             # Canonical Python package
│   ├── models/                # Frozen Event schema & candidate models
│   ├── pipeline/              # Normalize, split, classify, dedup, validate, lifecycle, M4
│   ├── sources/               # Venue, regional, and national project-lead adapters
│   └── fixtures/              # Offline HTML/JSON test fixtures (excluded from wheel)
├── tests/                     # Automated pytest suite
├── scripts/                   # Operational runners, smoke scripts, and M4 publish utilities
└── docs/                      # Categorized project documentation (primarily in Chinese)
    ├── README.md              # Documentation hub & delivery index
    ├── architecture/          # System architecture, data layer, and package plans
    ├── delivery/              # National & city-level formal delivery reports
    ├── sources/               # Source trust matrix, cross-source matching, lifecycle docs
    ├── verification/          # Architecture consistency, quality audits, cleanup reports
    └── archive/               # Historical phase records
```

---

## Getting Started

- **Python**: `>=3.10` (`.python-version` specifies `3.12`)
- **Environment manager**: `uv`

```bash
# 1. Sync environment and dev dependencies
uv sync --extra dev

# 2. Verify package import
uv run python -c "import chordins_core; print(chordins_core.__file__)"

# 3. Run the test suite
uv run pytest
```

---

## Documentation

- **Documentation Hub**: [docs/README.md](docs/README.md)
- **Architecture & Engineering Baselines**:
  - [GLOBAL_ENGINEERING_STATUS_AUDIT.md](docs/architecture/GLOBAL_ENGINEERING_STATUS_AUDIT.md)
  - [RUNTIME_DATA_LAYER_ARCHITECTURE_PROPOSAL.md](docs/architecture/RUNTIME_DATA_LAYER_ARCHITECTURE_PROPOSAL.md)
  - [S2_CORE_PACKAGE_IMPLEMENTATION_PLAN.md](docs/architecture/S2_CORE_PACKAGE_IMPLEMENTATION_PLAN.md)
- **Formal Delivery Reports**:
  - [CHORDINS_PHASE_CLOSEOUT_AND_SYNC_REPORT_20261210.md](docs/delivery/national/CHORDINS_PHASE_CLOSEOUT_AND_SYNC_REPORT_20261210.md)
  - [FINAL_GZ_NATIONAL_CLOSURE_REPORT_20261209.md](docs/delivery/national/FINAL_GZ_NATIONAL_CLOSURE_REPORT_20261209.md)
  - [R1_T1_TJYY8_FORMAL_PUBLISH_RECORD.md](docs/delivery/cities/tianjin/R1_T1_TJYY8_FORMAL_PUBLISH_RECORD.md)
- **Verification & Audits**:
  - [V1_ARCHITECTURE_CONSISTENCY_VERIFICATION_20261211.md](docs/verification/V1_ARCHITECTURE_CONSISTENCY_VERIFICATION_20261211.md)
  - [REPOSITORY_STRUCTURE_CLEANUP_REPORT_20261211.md](docs/verification/REPOSITORY_STRUCTURE_CLEANUP_REPORT_20261211.md)
