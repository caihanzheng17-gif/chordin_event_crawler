# PHASE2_S5_SZSO_PROGRAM_FREEZE_RECORD

**文档类型：** Phase 2 S5-F — S5 `_program` 修复正式冻结与 H1 问题登记
**日期：** 2026-11-07
**工程根：** `<HOME>\Documents\Chordins\chordin_event_crawler\`
**冻结对象：** S5 `_program` 修复版生产代码（`sources/szyyt.py`）
**冻结状态：** **FROZEN**（仅冻结 S5，不授权 H1 实施）
**验证依据：** S6 真实采集审计报告（结论 **PASS_WITH_CONCERNS**）
**范围：** 本任务仅新增本冻结记录文档；不启动 H1、不修改任何代码/测试/数据/其他报告。

---

## 1. 冻结基线（生产代码）

| 项 | 值 |
|---|---|
| 生产文件 | `chordin_event_crawler/sources/szyyt.py`（即约定路径 `sources/szyyt.py`） |
| SHA-256（磁盘实测） | `bf22b2e54a46311a1f5651a387cd726cd66665c2b3a4f982700a6db7fc262823` |
| S5 修复范围 | **仅 `_program`**（冒号变体 + 多 `<strong>` 捕获边界 + 占位/资金来源句清洗），未改其他函数/模块 |
| 修复变更前 SHA | `40802067316d9ed06a5aaa1cfed62edbf22893ddac04a4dc7ff301a607eb9293`（S5 报告 §1） |

S5 修复版由 `PHASE2_S5_SZSO_PROGRAM_EXTRACTION_EXPERIMENT_REPORT.md` 定义（EXPERIMENT_PASS_PENDING_INDEPENDENT_REVIEW），并已通过 Qwen 独立只读复审后续在 Phase 2 S6 真实采集验证。

## 2. 真实数据验证依据（S6 审计报告）

| 项 | 值 |
|---|---|
| 验证报告 | `PHASE2_S6_SZSO_PROGRAM_REALWORLD_VALIDATION_AUDIT_REPORT.md` |
| 报告最终 SHA-256（磁盘实测） | `0aa7173d7cf7a081f61246a24aea1c7a34c6aae7a0af68ee51c2430aa64b6b05` |
| S6 结论 | **PASS_WITH_CONCERNS** |
| S6 单次真实采集 | 28 条（`.phase2_s6_run_20261107T192809/`），replay=complete、corrupted=0、observations==events==28 |
| 覆盖率 / 质量分层 | 程序覆盖率 100%（28/28）；真实曲目提取覆盖率 100%（28/28）；纯错误提取 0%；**存在提取噪声 4/28 = 14.3%** |
| S5 修复效果 | program 非空 50%→100%；music_scope None 10→0；NEEDS_CHECK 10→0；recommendable 46.7%→78.6%（按比例对比，快照 30 vs 28） |

S6 NDJSON：`e31b1bbc…`；S6 SQLite：`32125d82…`（见 §6）。

## 3. 冻结内容与约束

**本冻结不修改任何既有文件，仅新增本记录以外无写入。**

冻结的当前 S5 生产代码版本，本任务（及 H1 实施前）**不允许修改**：
- `sources/szyyt.py`（SHA = §1）
- 测试文件（含 `test_phase2_szyyt_e2e.py`=`da979454…`、`test_phase2_s5_szso_program.py` 等）
- Event Schema / Frozen Core（7 项，含 `models/event.py`=`3bed8d32…`）
- `classify` / `recommend` / `validate`（`classify.py`=`88abdfd4…`、`recommend.py`、`validate.py`）
- S3 / S6 NDJSON 与 SQLite

不得重新采集、不得重建数据库。

## 4. H1 已知问题登记（暂不修复）

以下为 S6 独立验收发现、在 S5 冻结基线（`_program` 修复版）上仍存在的程序提取噪声，**登记为后续 H1 已知问题，本次不予修复**：

| # | 场次 | 日期 | 噪声类型 |
|---|---|---|---|
| 1 | 香港影视金曲（万里长城永不倒·香港影视金曲大型交响音乐会） | 2026-12-19 | 尾部残留曲目顺序占位文字（`曲目与顺序以当日演出为准！`） |
| 2 | 意大利爱乐乐团2027新年音乐会 | 2026-12-27 | 尾部残留曲目顺序占位文字（`注：曲目与顺序以当日演出为准！`） |
| 3 | 安德拉什·席夫爵士与德累斯顿国家管弦乐团音乐会 **I** | 2027-01-30 | 双 Tab 曲目区块重复 + 现场占位文字（`（曲目以现场演出为准）`）+ 宣传文案混入 |
| 4 | 安德拉什·席夫爵士与德累斯顿国家管弦乐团音乐会 **II** | 2027-01-31 | 双 Tab 曲目区块重复 + 现场占位文字（`（曲目以现场演出为准）`）+ 宣传文案混入 |

**H1 登记附注（如实，不预设）**：
- **4/28 条存在噪声**；真实曲目提取覆盖率**仍为 28/28**（纯错误提取 0%，噪声为干扰文本，不影响真实曲目可读性与 classify 判定）。
- **目前没有证据证明所有噪声均由 S5 修改引入**：部分为 S5 清洗正则未覆盖的占位措辞变体（如 `曲目与顺序以当日演出为准`、`曲目以现场演出为准`），属既有模板措辞差异，不应直接认定为 S5 回归。
- **席夫双 Tab 重复的具体根因尚未确认**（捕获边界跨越多个节目 tab 的机制与 S5 改动的关系需进一步证据，不预设结论）。
- **H1 后续应先设计、再独立授权实施**：本冻结不授权 H1；任何程序清理改动须另立设计、经独立复审/授权后实施，且不得改动本冻结基线之外的 Frozen Core。

## 5. 冻结验证（S5 修复在真实数据上的有效性，供冻结参考）

- 海之交响（SZSO 乐季，2026-11-27）program 从 S3 缺失恢复为真实曲目，classify→CLASSICAL / VERIFIED / recommendable。
- SZSO 乐季 13+ 场（海之交响、布鲁克纳的浪漫、醇享勃兰登堡、喜乐会、庄严巨制、命运的抉择、三生万物、乐圣与师徒、峰弦指上、法兰西绮梦、英伦之谜、琴歌共舞、布鲁克纳的丰碑等）均恢复真实节目单并转 CLASSICAL/VERIFIED/recommendable。
- 下游由既有 `classify()` / 字段完整性 / 推荐规则独立判定，`classify.py` / `recommend.py` 未修改。

## 6. 相关文件 SHA-256（磁盘实测，用于后续一致性核验）

| 文件 | SHA-256 |
|---|---|
| `chordin_event_crawler/sources/szyyt.py`（生产冻结） | `bf22b2e54a46311a1f5651a387cd726cd66665c2b3a4f982700a6db7fc262823` |
| `PHASE2_S6_SZSO_PROGRAM_REALWORLD_VALIDATION_AUDIT_REPORT.md`（验证依据） | `0aa7173d7cf7a081f61246a24aea1c7a34c6aae7a0af68ee51c2430aa64b6b05` |
| S3 NDJSON `szyyt-e52edf8d…ndjson` | `1ef2f99e702749acf1b9f24a15498b0ff2ae4478fe557a7235d53ecce62b366f` |
| S3 SQLite `szyyt_run.sqlite` | `d48653f8783a8a9f25d196eae1959bc29dd716fbdc2b9b7bc23d33ea0c5c6623` |
| S6 NDJSON `szyyt-fee84db6…ndjson` | `e31b1bbc474041b9195705c9b202c0aba2eb53fbb7b8cbd0732bfb0220208695` |
| S6 SQLite `szyyt_run.sqlite` | `32125d823a289da0bf15a1e0500231798133c1282eec6008c416131c8aca5d51` |
| `scripts/run_szyyt.py` | `68f156ffc99df68f82d7fd6bfa8395356fe79030f9ce98d53915714ebd3ad2b8` |

## 7. 合规性声明

- 本任务**仅新增本冻结记录**文档；除本记录外**没有其他文件被修改**（磁盘核验：仅新增本 `.md`，无代码/测试/数据/其他报告改动）。
- 未重新采集、未重建 SQLite、未启用任何 runtime/scheduler/抽象层。
- **未启动 H1**；本冻结仅登记 H1 已知问题，不实施任何程序清理修复。
- **不自行扩大冻结范围**；本冻结仅限 S5 `_program` 修复版。

**完成。** S5 冻结与 H1 登记交付，等待 ChatGPT 独立验收及负责人最终批准。
