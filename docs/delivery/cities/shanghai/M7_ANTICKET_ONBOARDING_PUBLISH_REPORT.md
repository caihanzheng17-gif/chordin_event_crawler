# M7 — Anticket 来源接入能力正式发布报告

- 日期：2026-11-27
- 性质：**来源接入能力（source-integration capability）正式登记**；**非演出数据交付**。
- 前置验收（Task 6）已确认，本次仅做正式登记 + 运行入口确认。

---

## 1. Anticket 正式接入状态与使用入口

| 项 | 值 |
|---|---|
| 适配器 | `sources/anticket.py` |
| 运行入口 | `scripts/run_anticket.py`（既有主链入口） |
| 覆盖 | 上海（上海大剧院 thvendor 共享后端；`cmpappkey=grandtheatrepc`） |
| 类型 | ticket-venue（API/thvendor JSON） |
| Discovery | YES（Discovery 枚举 → per-program detail/dates/sessions → sessions_to_events） |
| Detail / price | YES（program 详请含曲目/票价等） |
| Ticket fallback | 1125 门禁 fallback → Discovery-confirmed show，ticket_status 如实 UNKNOWN（不伪造） |
| 过去日期门 | Task 6 已真实验证（RUN e5cde98b：5 条今天/未来保留、0 历史） |
| 城市 | 上海市（build_event(city) 走后端 city 字段） |

## 2. 实际修改文件（最小、仅登记）

唯一改动的正式文件 = `chordin_event_crawler/SOURCE_TRUST_MATRIX.md`（3 处）：
1. **能力矩阵 Anticket 行**：补运行入口 `run_anticket.py`，ticket_status 列改为 `✗ (1125→UNKNOWN)`（如实，不夸大覆盖）。
2. **§4 Production 分级**：Anticket 行补 `run_anticket.py` + 过去日期门真实验证 + 1125-fallback 如实 UNKNOWN。
3. **文件头接入登记说明**：把 Anticket 纳入「2026-11-27 正式接入登记（非数据交付）」note，含 Task 6 验收证据（RUN e5cde98b）。

**未改动**：`anticket.py`、`run_anticket.py`、tests、fixtures、Frozen Core、Event V1.1、SQLite 核心、推荐规则、`publish_m4_s3_current.py`、`current_run.json`。

## 3. 定向测试结果

- Anticket 3 个测试文件（adapter + ticket_decoupling + past_date_gate）：**30 passed / 0 fail / 0 skip**。
- 全量套件：**1519 passed / 3 skipped / 1 failed** —— 与基线完全一致；唯一 fail = 既有冻结基准
  `test_m4_s4_s2_read_current.py::test_success_via_frozen_publisher`（0 引用 Anticket，非本批回归）。

## 4. 运行入口可识别、可调用证据

- `run_anticket.py --help` 正常，CLI 含 `--real` / `--today`（过去日期门）/ `--limit`。
- 隔离 scratch 离线调用（`_m7_onboard_check/anticket/`，未碰正式目录）：
  `REBUILD_STATUS=OK`，run_meta 完整（offline fixture 缺 detail/schedule → 0 events，如实）。
- **真实运行** Task 6 已证（RUN `e5cde98b0c8640289a4c9ce79d211d6a`，`--real`）：`ok_with_output`,
  **5 条今天/未来场次保留**、0 历史、6×1125 fallback 保持 UNKNOWN、page_errors=0。
  → 正式运行体系可识别并可调用 Anticket。

## 5. 明确：未发布演出数据、未改变 current 指针

- **未调用 `publish()`**；未将任何 Anticket 运行结果交付为正式数据。
- 正式运行时根 `m4_s5_s1_root_sIVxcE/M4_S3_CURRENT/current_run.json` **未动**（仍指向 SHOAC 交付
  `20261127-105809-426468`）；`M4_S3_RUNS/` 无新增归档。
- 官方真实数据读路径（`read_m4_s3_current.py` → CSV/SQLite）零改动。
- 真实 RUN `e5cde98b`（5 events）作为 Task 6 验收证据保留在 `.m7_anticket_real_gate_20261127/`，未作为新交付发布。
- 未重新采集；offline 检查落在隔离 scratch，非正式交付。

## 6. 最终状态

**Anticket：已正式接入（发布为来源接入能力）**。已在 `SOURCE_TRUST_MATRIX.md` 登记为
上海 thvendor ticket-venue 来源，运行入口 `scripts/run_anticket.py` 可被现有正式运行体系识别与调用，
并有 Task 6 真实验证证据（过去日期门 + 1125 fallback 如实 UNKNOWN）。登记的是来源接入能力，
未发布任何演出数据，未改变 `current` 指针或正式读路径。

---

## 边界 / 约束遵守
- 只读+登记：改的唯一正式文件为 `SOURCE_TRUST_MATRIX.md`；未改任何功能/冻结/规则/结构代码。
- 未新建顶层目录/平行发布体系；scratch 证据在既有仓库内 `_m7_onboard_check/`。
- 未重新实现 Task 6、未改真实验证过的过滤逻辑；未加多余防御/审计/重复校验。
- 未做无必要 SHA；未请求外部网络（Anticket 检查均离线）。
