# M3_S1_SZSO_RUNTIME_FREEZE_RECORD

**文档类型：** M3-S1 — SZSO 首个多源 Runtime 接入 — 正式冻结记录
**日期：** 2026-11-13
**工程根目录（规范绝对路径）：** `<HOME>\Documents\Chordins\chordin_event_crawler`
**代码根目录（规范绝对路径）：** `<HOME>\Documents\Chordins\chordin_event_crawler\chordin_event_crawler`

> 本记录为新增冻结记录，位于工程根目录（与 `M2_MULTI_SOURCE_RUNTIME_FREEZE_RECORD.md` 等既有冻结记录同级）。
> 本记录将已验收的 M3-S1 SZSO Runtime 实现正式记录为 **FROZEN**。本记录仅新增自身文件，不修改任何已有文件。

---

## 1. 冻结对象（最终交付）

| 项 | 值 |
|---|---|
| Runtime 入口 | `scripts/run_szso.py` |
| Runtime 入口 SHA-256 | `c8fc30b5a94b5cb0a36683e2d333a807c1e698dc7f079f45ab07d1af7f31c075` |
| Runtime 入口字节 / 行 | 15765 字节 / 342 行 |
| Offline E2E 测试 | `chordin_event_crawler/tests/test_m3_szso_runtime_e2e.py` |
| 测试 SHA-256 | `36f13eab629306151698c817fac260c7fe21766bd293976906eea17e62ab3564` |
| 测试字节 / 行 | 23393 字节 / 512 行 |

## 2. 测试证据（M3-S1-R1 执行结果）

> **重要说明（R2 隶属关系）：** 以下测试结果为 **M3-S1-R1** 阶段执行记录。M3-S1-R2 **仅**将 `run_szso.py` 的 State A 判断由 `handle.events_recorded == 0 and crawled_events is None` 简化为 `crawled_events is None`；**R2 未重新运行测试**。以下结果**不得**被表述为 R2 之后重新执行的测试结果。

- **M3-S1 E2E：** 11 passed（T1 / T2 / T3 / T4 / T5 / T5b / T8 / T8b / T9 / T9b / T10；含 R1 新增 State B 首次 append 失败、State A full_failure 两测试）。
- **SZSO 相关测试：** 76 passed（`test_szso_adapter.py` 51 + `test_phase2_s5_szso_program.py` 14 + `test_m3_szso_runtime_e2e.py` 11），0 failed。
- **全量 pytest：** 1245 passed / 1 skipped / 0 failed（唯一 skip 为既有环境性 symlink skip，非本次引入）。

## 3. 设计依赖（已核验，SHA 与磁盘逐字符一致）

| 依赖 | 路径 | SHA-256 |
|---|---|---|
| M2 设计 | `M2_MULTI_SOURCE_RUNTIME_DESIGN.md` | `9e85c585372d0d6e405a2243f97b8a8f89c5308ea57699d66f151b0c3516a331` |
| M2 冻结记录 | `M2_MULTI_SOURCE_RUNTIME_FREEZE_RECORD.md` | `9a4f8deeae2dc3a6735fbd1d28d7fa0500e2414485547f09e1dc802da58f998f` |
| M3-S0 准备报告 | `M3_S0_SZSO_RUNTIME_E2E_PREPARATION.md` | `74f1d2cacdc8ca045944e79bdd2cd97186e23f0b0516621830ef70bafdb08317` |
| M3-S0-R1 审查证据 | `M3_S0_R1_REVIEW_EVIDENCE.md` | `f2b2fedce000937fe0094f0327e84d6adfbdea935be861d5e4c74cea0bf628fe` |

## 4. 冻结边界

**明确冻结：**
- `scripts/run_szso.py`
- `chordin_event_crawler/tests/test_m3_szso_runtime_e2e.py`
- M3-S1 的 SZSO Runtime E2E 实现及其 Route A 语义（start → crawl → append → 三状态收尾 → SQLite rebuild 全链）。

**明确不包含（未授权、未实现、未冻结）：**
- `sources/szso.py` 修改
- `scripts/run_szyyt.py` 修改
- Event Schema 或 Frozen Core 修改
- `pipeline/audit_log.py`、`pipeline/sqlite_store.py` 修改
- 其他 source adapter（leyou / gso / 等）
- 在线运行或真实网络验证（本阶段全程离线）
- 通用 Runtime 框架、插件注册机制或调度器

**关键语义（Route A）：**
- Discovery 状态保持 **UNKNOWN**，不得写成 COMPLETE（不凭空页/模块常量/推测臆断完整）。
- **Discovery PARTIAL 不自动映射为 Runtime `partial_failure`**；`partial_failure` 本次 M3 不实现、不启用、不伪造。
- `query_eligible` 仅表示日志/投影资格，不代表运行成功，不代表事件可推荐。

## 5. 本冻结记录的 SHA 说明

本文档为该文件的当前版本。按既有冻结记录惯例（如 `M2_MULTI_SOURCE_RUNTIME_FREEZE_RECORD.md` §5），**本文档不在正文内自指自身 SHA**（无法引用一个尚未确定的值）；其最终 SHA-256、字节数、行数由交付报告（对话外部）另行实测给出。

## 6. 未修改声明

- 本阶段**仅新增**本冻结记录文件 `M3_S1_SZSO_RUNTIME_FREEZE_RECORD.md`。
- 未修改 `scripts/run_szso.py`、`chordin_event_crawler/tests/test_m3_szso_runtime_e2e.py`、`M2_MULTI_SOURCE_RUNTIME_DESIGN.md`、`M2_MULTI_SOURCE_RUNTIME_FREEZE_RECORD.md`、`M3_S0_SZSO_RUNTIME_E2E_PREPARATION.md`、`M3_S0_R1_REVIEW_EVIDENCE.md`、任何生产代码 / 测试 / fixture / 设计文档 / 已有冻结记录。
- 未运行 pytest；未访问网络；未执行真实采集 / Runtime；未创建或覆盖 NDJSON / SQLite 运行产物。

**结论：M3-S1 SZSO Runtime 接入 = FROZEN。** 等待独立复核。
