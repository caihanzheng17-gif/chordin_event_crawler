# SOURCE_TRUST_MATRIX.md — ChordinSource Trust & Provenance (V1.2 Audit)

Status: **2026-09-19 audit baseline** (no live crawling performed per V1.2
constraints). All capability ratings are derived from in-tree adapter code +
fixtures, not from live smoke.
Event schema: V1.1 frozen (20 fields). No schema, classification, dedup, or
lifecycle changes were made in this audit.

Related: `V11_FREEZE_CHECKLIST.md` (V1.1), `BEIJING_V1_REPORT.md` /
`BEIJING_V11_REPORT.md` / `BEIJING_V11_FINAL_QA.md` (historical, V1/V1.1-era).

**2026-11-27 正式接入登记（source-integration onboarding, 非数据交付）**：Wu Promotion
(`wu`, `run_wu_promotion.py`，全国多城)、KAJIMOTO (`kajimoto`, `run_kajimoto.py`，沪/京/港)
已作为来源接入能力正式登记到本矩阵与本路由（每周 Discovery），当前真实采集均为 honest
`ok_zero`（KAJIMOTO 日程页无未来中国场次；Wu 仅区间+城市列表/历史场次）。**Anticket**
(`anticket`, `run_anticket.py`，上海大剧院 thvendor 共享后端) 亦正式登记，真实运行经 Task 6
过去日期门验证（RUN e5cde98b，5 条今天/未来场次保留、0 历史、6×1125 fallback 保持
ticket_status=UNKNOWN）。—— 三者登记的**都是来源接入能力，不是演出数据集**；未发布任何新
Event、未改动 `current` 指针，正式数据读路径不变。详见 `M7_SOURCE_MAINLINE_INTEGRATION_SUMMARY_REPORT.md`
与 `SOURCE_IMPLEMENTATION_ROADMAP.md`。

---

## 1. Per-source capability matrix

Legend
- **D / Detail / Ticketing** — Discovery (can enumerate), Detail (per-event
  deep page), Ticketing (price / ticket_status)
- **time / venue / price / ticket_status / program(performers)** — event-field
  completeness the source can supply
- **VERIFIED likelihood** — how quickly/strongly a Build Event reaches
  VERIFIED from this source alone (depends on REQUIRED_FOR_VERIFIED coverage)
- **source_url** — provenance pointer quality

| City | Source | source slug | Discovery | Detail | Ticketing | time | venue | price | ticket_status | program | VERIFIED likelihood | source_url | Run freq (rec.) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| SH | 上海音乐厅 | `上海音乐厅` | YES (id-walk) | YES | YES | ✓* | ✓ | ✓ | ✓ | ✗ (no cast) | HIGH | `showDetails?id=` verified | on-sale daily |
| SH | 大剧院 Anticket | `anticket` | YES | YES | price+1125-fallback | ✓* | ✓ | ✓ | ✗ (1125→UNKNOWN) | ✓ | HIGH | **empty** (no verified page) | daily (`run_anticket.py`) |
| SH | SHOAC | `SHOAC` | YES | YES | YES | ✓* | ✓ | ✓ | ✓ | ✓ | HIGH | **empty** (documented) | daily |
| SH | SSO | `sso` | YES | YES | YES | ✓ | ✓ | ✓ | ✓ | ✓ | HIGH | **empty** (no verified page) | daily |
| SH | 乐游上海 | `meet-in-shanghai` | YES | partial (SSR bridge, opt-in) | partial | ✓/TBA | ✓ | partial (bridge) | ✗ | partial | MEDIUM | detail URL verified | weekly (Discovery) |
| 全国(沪/京/穗/深/西/宁) | Wu Promotion | `wu` | YES (news/tour) | per-stop via article | ✗ | ✓(有逐场时) | ✓(有逐场时) | ✗ | ✗ | ✓ | MEDIUM | news URL verified | weekly |
| 全国(沪/京/港) | KAJIMOTO | `kajimoto` | YES (single SSR schedule) | YES (project detail) | partial (price via detail) | ✓* | ✓ | ✓(detail) | ✗ | ✓ | MEDIUM | detail URL verified | weekly (promoter) |
| BJ | NCPA | `NCPA` | YES (calendar) | opt-in (wticket) | opt-in | ✓* | ✓ (campus+hall) | opt-in | opt-in | ✓ | HIGH | `/ycxm/...html` verified | on-sale daily |
| BJ | 北京音乐厅 | `北京音乐厅` | YES | YES | YES | ✓* | ✓ | ✓ | ✓ | ✓ | HIGH | **empty** (no verified page) | daily |
| BJ | 北京旅游网 | `beijingtourism` | weekly ledger | NO | ✗ | ✓/TBA | ✓ | ✗ | ✗ | partial | MEDIUM | **ledger-level** `visitbeijing.com.cn/week` (documented) | weekly (safety net) |
| BJ | CPO | `cpo` | programme (season) | NO | ✗ | ✓ | ✓ | ✗ | ✗ | ✓ | MEDIUM | programme page verified | weekly (season) |
| BJ | CNSO | `cnso` | programme (news) | NO | ✗ | TBA | ✓ | ✗ | ✗ | ✓ | LOW | article URL verified | weekly (programme) |
| 广东(穗/深/佛/珠/中) | 广东省文旅厅审批公告 | `gd_whly_approval` | **candidate (审批)** | YES (审批详情) | ✗ | ✓* | ✓ | ✗ | ✗ | ✗ | — | content URL verified | weekly (candidate) |

\* real clock time present → dated session reaches VERIFIED on its own
\* TBA — may carry `待公布`非具体时间 (disqualified from VERIFIED, kept as NEEDS_CHECK)

**2026-12-03 Task D 登记：`gd_whly_approval`（广东省文旅厅审批结果公告）= 官方审批候选层**
`whly.gd.gov.cn/audit_newspjggg`（可分页 ≥113 页，20 条/页）→ `sources/gd_whly_approval.py` +
`scripts/run_gd_whly_approval.py`。域=**广东省级官方地区**（穗/深/佛/珠/中），非广州专属。
产出 `ApprovalCandidate`（证号/项目名称/举办单位/举办城市/审批日期/本地演出日期/原始链接），
**只作官方审批候选线索，绝不生成 Event / 绝不进推荐**（审批≠确认举办；页无 program/ticket/
逐场时间）。VERIFIED likelihood 栏标 "—"=候选层不判 VERIFIED。与 SZYYT/SZSO/SZBO 第一方
来源的候选关联为**后续只读设计**（未自动合并）。详见 `M7_GD_WHLY_APPROVAL_IMPLEMENTATION.md`。

---

## 2. Focus-audit findings (V1.2 point 3)

### NCPA wticket enrichment — BUSY-safe
`session_fetch` is opt-in; a busy/error returns `None`, so a dated calendar
session still reaches VERIFIED without ticket metadata. **No blocker.** The
enrichment *adds*, never *withholds*. Same seam model as 音乐厅.

### CPO season gap
Programme Discovery only (~2026-27 season 19 场). No live date/D-ticketing
beyond the programme page. **Known, honest** — CPO is a *programme*
Discovery source, not a calendar. VERIFIED only when full date+time rendered.

### 北京旅游网 weekly ledger + XLSX URL rotation
Ledger-level `source_url` is coarse but honest (xlsx has no per-row URL).
XLSX URL is rotated per-week (`fetch_xlsx` resolves from the landing page).
**Known failure mode:** if a rotated XLSX link changes layout, discovery drops
rows (non-fatal — ledger is a safety net only).

### LeYou discovery & detail bridge
Discovery returns city-level events with `source_url` pointing at the
canonical meet-in-shanghai detail page (verified). Detail bridge is **opt-in**
and SSR-parsed; recovers `start_time` + `ticket_price` only when exercised.
`待公布` time stays non-VERIFIED.

### CNSO retrospective articles
`近期新闻流` are retrospective reviews (past events), so live 节目 = 0.
**Not a bug** — the adapter only parses *upcoming* programme-bearing news.
Documented NEEDS_CHECK for 恒-ambiguous programme items.

### Wu date anchoring
News-dated anchoring; when the news item has no explicit performance date the
event may carry a coarse date. Honest: `source_url` = news article URL.

### SHOAC / SSO external API error degradation
Both fixtures include error codes (`shoac_detail_error_1002`,
`detail_missing_html`, `querySchedules_empty`, `getTicketPriceList_empty`):
empty/busy responses degrade to fewer/missed events rather than fabricated
ones. Honest degradation confirmed.

---

## 3. Provenance issues (V1.2 point 1/4)

| # | Issue | Severity | Adapters | Category |
|---|---|---|---|---|
| P1 | `source_url == ""` — API-only, no verified human-facing page URL in-tree | LOW (provenance only) | anticket, sso, 北京音乐厅 | provenance gap |
| P2 | `source_url == ""` — same, but explicitly documented in-code | LOW | SHOAC | documented |
| P3 | `source_url` is ledger-level (not per-event) | LOW | 北京旅游网 | coarse, documented |
| P4 | `source` slug naming is inconsistent: snake vs CJK vs brand | NONE (dedup-neutral) | mixed | stylistic |

Every adapter has a **stable, unified `source`** (foundation of source-unified
dedup) — task point 1 base PASS. No adapter **bypasses** the shared
`build_event → validate → lifecycle` pipeline.

**Fix decision (point 4):** No schema / behavior change. Per the anti-fabrication
rule we do NOT invent per-event URLs for anticket/sso/北京音乐厅 (their
human-facing page pattern is not verified in-tree; SHOAC sets the precedent).
The **minimal fix is regression tests** pinning the honest surface →
`tests/test_source_provenance.py` (7 tests). The quality layer's
`missing_source_url` flag already surfaces P1/P2 at runtime.

---

## 4. Production vs Discovery vs Manual-review grading (V1.2 point 8)

**Production (high trust, VERIFIED-able on-sale calendars):**
- 上海音乐厅 (`上海音乐厅`) — on-sale calendar, verified URL
- 大剧院 Anticket (`anticket`, `run_anticket.py`) — thvendor 上海大剧院 discovery+detail+price; past-date gate real-verified (5 今天/未来保留、0 历史); 1125-fallback 时 ticket_status 如实 UNKNOWN
- SHOAC (`SHOAC`) — on-sale calendar
- SSO (`sso`) — on-sale calendar
- NCPA (`NCPA`) — on-sale calendar, campus/hall split
- 北京音乐厅 (`北京音乐厅`) — on-sale calendar

**Discovery / safety-net (needs confirmation before VERIFIED, or coarse):**
- 乐游上海 (`meet-in-shanghai`) — city-level Discovery; detail bridge opt-in
- Wu Promotion (`wu`) — national tour Discovery (multi-city via /en/news + homepage slider); per-stop Event only when an official article carries "VENUE on Nth"; honest ok_zero when the source only gives range+city-list
- KAJIMOTO (`kajimoto`) — national promoter schedule (single SSR /concerts/schedule page, 沪/京/港); China session count is sparse; honest ok_zero when no future China session is listed
- 北京旅游网 (`beijingtourism`) — weekly ledger fallback
- CPO (`cpo`) — programme Discovery (seasonal)
- CNSO (`cnso`) — programme Discovery (news-driven, often retrospective)

No adapter is *manual-review-only*. CNSO's 恒-NEEDS_CHECK items are the closest
to manual review.

---

## 5. Recommended run strategy (V1.2 point 9)

- **Daily (on-sale calendars, production):** 上海音乐厅, Anticket, SHOAC, SSO,
  NCPA, 北京音乐厅 — these drive VERIFIED on-sale events.
- **Weekly (Discovery / safety-net):** LeYou (Discovery), 北京旅游网 ledger,
  CPO season, CNSO programme, Wu promotion (`run_wu_promotion.py`),
  KAJIMOTO (`run_kajimoto.py`; low-frequency promoter check).
- **Quality gate each run:** run `pipeline.quality.check_event` /
  `status_risks` per event; treat `missing_source_url` as an explicit provenance
  caveat (not an error) for the 4 API-only sources.
- **Backfill risk to watch:** CNSO live 节目 can be 0 when news is
  retrospective — this is expected, not an outage.
