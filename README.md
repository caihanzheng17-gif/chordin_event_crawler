# Chordins (`chordins-core`)

A classical-music event discovery and near-term attendable concert recommendation system for the Chinese market (Mainland China and Hong Kong).

Rather than attempting exhaustive scraping of every performance nationwide, Chordins focuses on curated, high-value official sources and strict data quality to surface trustworthy, near-term attendable classical concerts.

> **文档入口（Documentation hub）**：仓库全部交付报告、来源研究、架构决策与发布记录集中在 [`docs/README.md`](docs/README.md)（含当前生产 M4 指针、各城市/全国来源状态、目录导览）。本根 README 仅作仓库入口与工程快速上手。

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
2. **Project Lead Lifecycle** *(P1 — implemented, integrated)* — Tracks `ACTIVE` / `INACTIVE` / `CLOSED` project states alongside per-city observation status and maturity.
3. **Concrete Event Confirmation** *(P2+ — implemented, integrated)* — Confirms real, concrete event sessions from project leads and other discovery sources.
4. **Evidence Claim & Fact Assessment** *(implemented, integrated)* — Manages field-level evidence, source independence, freshness, conflicts, retractions, and corrections.
5. **Existing Event Pipeline & M4** — Processes confirmed events through normalization, session splitting, rule-based classification, deduplication, validation, lifecycle tracking, SQLite projection, and M4 recommendation filtering.

### Key Architectural Boundaries

- **Many-to-Many**: Project Leads and `Event` records have a many-to-many relationship.
- **Lifecycle Transitions**: Lack of new observations alone does not mean a project is inactive or closed; `INACTIVE` and `CLOSED` require their respective evidence and transition rules.
- **Candidates Stay Candidates**: Uncertain project-to-session links remain in candidate layers and are never promoted to confirmed associations automatically.
- **Conservative Cross-Source Relations**: Low-confidence cross-source relations never directly create an `Event`, generate a recommendation, or trigger an authoritative merge.
- **Recommendation Gate**: `is_recommendable = VERIFIED + CLASSICAL` remains the core recommendation gate and is not modified by auxiliary layers.

---

## Current Production Status

- **生产 M4 指针**：`M4_S3_CURRENT/current_run.json` → `M4_S3_RUNS/20261220-083045-579264/`
- **29 个生产来源输入**（含 whqt / njsjy / cqdjy / wzdjy / cpo 等），local_today=2026-12-20，窗口 30 天
- **982 observations / 972 projected / 225 recommendable / 78 INCLUDED / 137 OUTSIDE_WINDOW / 10 NEEDS_REVIEW / 25 on-sale**
- 完整、准确、逐城的最新状态（含每城来源接入、正式发布记录、DEFER 调查）见 **`docs/README.md`**；生产指针变更请以 `docs/README.md` 第 11 行为准。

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

> **Windows 编码提示**：部分消费脚本（M4 渲染 / 发布 driver）在主流程中写入文件时需 `PYTHONUTF8=1` 以保证 UTF-8 输出；macOS 默认即 UTF-8，无需额外设置。

---

## Documentation

- **Documentation Hub & delivery index**: [docs/README.md](docs/README.md)
- **Architecture & engineering baselines**: `docs/architecture/`（含 [CHORDINS_ENGINEERING_AND_REPO_CHARTER.md](docs/architecture/CHORDINS_ENGINEERING_AND_REPO_CHARTER.md) —— 仓库工程基线、Frozen Core 清单、多 Agent Git 纪律）
- **Delivery reports (national & city)**: `docs/delivery/{national,cities/*}/`
- **Source research & trust matrix**: `docs/sources/`
- **Verification & audits**: `docs/verification/`
- **Historical archives**: `docs/archive/`

完整分类导览、逐城最新状态与近期验证报告见 **`docs/README.md`**。
