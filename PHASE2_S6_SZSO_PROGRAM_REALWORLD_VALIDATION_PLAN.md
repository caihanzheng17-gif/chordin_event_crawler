# PHASE2_S6_SZSO_PROGRAM_REALWORLD_VALIDATION_PLAN — 修订版

**文档类型：** Phase 2 S6 — SZSO 节目单提取 真实世界验证 执行方案（最小修订版）
**日期：** 2026-11-07
**范围：** 仅修订 S6 执行方案文档。**不执行真实联网采集；不修改任何 Python 代码/测试/S5 修复/Event Schema/Frozen Core；不新增脚本或抽象层；不重建 SQLite；不修改其他报告；不触碰 S3 数据。**
**修订依据：** Qwen 独立只读审查结果。

> **修订说明（前后 SHA）：** 本方案在上一轮（chat 输出）中从未落盘为文件，因此磁盘上**无"修订前"文档 SHA-256** 可报。本文件为 S6 执行方案文档的**首个磁盘版本**（即修订后文档）。修订前的方案仅存在于对话记录，未写成文件，故不虚构 Before-SHA。本文件的当前 SHA-256 见文末。

---

## A. 实际检查过的文件及 SHA-256（磁盘实测）

| 文件 | SHA-256 (磁盘实测) | 状态/说明 |
|---|---|---|
| `chordin_event_crawler/sources/szyyt.py` | `bf22b2e54a46311a1f5651a387cd726cd66665c2b3a4f982700a6db7fc262823` | S5 修复版 `_program` 已就位（`演出曲目[：:]?</strong>(.*?)(?=</div>)`） |
| `scripts/run_szyyt.py` | `68f156ffc99df68f82d7fd6bfa8395356fe79030f9ce98d53915714ebd3ad2b8` | 受保护入口，完整 SHA（见下） |
| `scripts/rebuild_sqlite.py` | `ced03fae6a62cd93bc55c066965987d77969b0ac76b7f185dbd650404d546340` | Phase 1 手动重建 CLI |
| `chordin_event_crawler/pipeline/audit_log.py` | `c1ba8bca27f100f763d83f64fb2c271c8bb69aaacfdca03e6d885e6d054617c5` | `start`/`replay` 接口核实 |
| `chordin_event_crawler/pipeline/sqlite_store.py` | `ff7fefad3512aba2d5c25a1df1726ad24f504d8f56f9de52b00a6daaf8181557` | `rebuild`/三表 DDL 核实 |
| `PHASE2_S3_REAL_RUN_AUDIT_REPORT.md` | `39cd166cc265be6fd07897116920b52f50648b845570c387c6dee7535ad544f5` | S3 基线 |
| `PHASE2_S4_DATA_QUALITY_AND_RECOMMENDATION_AUDIT.md` | `722fc70db0cb5ab176f23512b393aa4d13ebb800ec6cc40247bce0c1c0f798bf` | H1 根因/级联判定 |
| `PHASE2_S5_SZSO_PROGRAM_EXTRACTION_EXPERIMENT_REPORT.md` | `c8f59b60a2b2547088ea6293a3caf741466a8dd57ea1198cf66e14f89a25b3ac` | S5 修复结论 |
| `.phase2_s3_run_20261106T193911/szyyt-e52edf8d377648918cbdf0a025abd492.ndjson` | `1ef2f99e702749acf1b9f24a15498b0ff2ae4478fe557a7235d53ecce62b366f` | S3 唯一真实 NDJSON（**禁覆盖**） |
| `.phase2_s3_run_20261106T193911/szyyt_run.sqlite` | `d48653f8783a8a9f25d196eae1959bc29dd716fbdc2b9b7bc23d33ea0c5c6623` | S3 唯一真实 SQLite（**禁覆盖**） |
| `chordin_event_crawler/tests/test_phase2_s5_szso_program.py` | `e999275b2c137c41761bbde07f5b6ac5f5e10e46a8380ea4a261cc32099be967` | S5 新增 14 定向测试 |

**字段映射说明：** 任务所述 `verification_status` 在本 Schema 中对应 `data_status`（`VERIFIED` / `NEEDS_CHECK`）——这也是 recommend 规则与 S3/S4/S5 全链使用的口径。后续一律用 `data_status`。

---

## B. 准确运行命令（一次真实联网采集）

`run_szyyt.py` 以 `__file__` 解析代码根（`_CODE_ROOT = scripts/../chordin_event_crawler`），**CWD 无关**；默认不传 `--offline` 即真实联网。一次运行完整命令（含全新输出目录 + 全新 DB）：

```bash
cd C:\Users\98593\Documents\Chordins\chordin_event_crawler

python scripts/run_szyyt.py \
  --audit-dir .phase2_s6_run_YYYYMMDDTHHMMSS \
  --out      .phase2_s6_run_YYYYMMDDTHHMMSS/szyyt_run.sqlite
```

- 不含 `--offline` → `szyyt.crawl(today=…)` 正常联网，走在线路径（S3 同口径）。
- 可选 `--today YYYY-MM-DD`（默认 `date.today()`），S6 沿用默认即可，与 S3 一致取运行当日。
- 本命令内部按 S2/S3 设计链完整执行：crawl → `audit_log.start` → 逐 Event `append_event` → `finish(outcome, n, 0, now)` → **进程内** `sqlite_store.rebuild(audit_dir, out_db)`。即 NDJSON 采集与 SQLite 重建由该单条命令一次完成。

> `run_szyyt.py` **完整 SHA-256**（磁盘实测）：`68f156ffc99df68f82d7fd6bfa8395356fe79030f9ce98d53915714ebd3ad2b8`。Step 0 以此完整值核对。

> 注：`scripts/rebuild_sqlite.py` 是独立手动重建 CLI（`sys.path.insert(0, ".")` 需从工程根运行）。S6 主链由 `run_szyyt.py` 进程内重建即可；如需**独立**复核重建（第二重证据），用 D 节命令对已生成 NDJSON 重建到**不同** SQLite 路径。

---

## C. 新输出路径（全部为全新独立路径，不覆盖 S3）

| 用途 | 路径 | 约束 |
|---|---|---|
| NDJSON 审计目录 | `.phase2_s6_run_YYYYMMDDTHHMMSS/` | **新目录**；目录内无前置文件，由 `audit_log.start` 于运行时刻创建 |
| SQLite `--out` | `.phase2_s6_run_YYYYMMDDTHHMMSS/szyyt_run.sqlite` | 该路径**运行前不存在**（新建） |
| （可选）独立重建第二证据 | `.phase2_s6_run_YYYYMMDDTHHMMSS/szyyt_run_rebuild2.sqlite` | 仅 D 步手动 `rebuild_sqlite.py` 用，**与 `--out` 不同路径** |

**绝不触碰**：`.phase2_s3_run_20261106T193911/*`、任何 `.tmp`、既有报告。

---

## D. 一次运行的完整流程与审计步骤

**运行前置（Step 0）**（只读，权限自查）：
1. S3 NDJSON/DB SHA 复核 = A 表值，且 mtime 未变（未被触碰）。
2. Frozen Core 7/7 复核，逐项以磁盘完整 SHA 比对：
   - `models/event.py` = `3bed8d32c7b374e62647904f606379812c3daee70ea128345701b0a78f4b7da3`
   - `pipeline/dedup.py` = `2b8229738e51574f93f20509f262a06f862157b37b6352c86f84757051377187`
   - `pipeline/identity.py` = `8eee5de12a0303a8e12163a4324ad0a644124e8773f7aaac147e9d348cdc2c20`
   - `pipeline/event_diff.py` = `9bd591239697ca3a8045faf923ea52c5d957adfcdb049fb97921a0239b1f280c`
   - `pipeline/event_lifecycle.py` = `a80e6f15fa7e950c52f6f05104714195d8967ebec056261f7d5b2fc97ef6035e`
   - `pipeline/quality_flags.py` = `1a8fe124b2ed43b805ad3b64505d8d7b56348acdc28fedd88f6bca331a291d3c`
   - `pipeline/validate.py` = `a9c77b1eaa5bd501c7d72100ad2a21d06085dfda6f81b2dac373b753c8b1d377`
   - `scripts/run_szyyt.py` = `68f156ffc99df68f82d7fd6bfa8395356fe79030f9ce98d53915714ebd3ad2b8`
   - `tests/test_phase2_szyyt_e2e.py` = `da979454a3e73f09db911c9b2b63dc931f6d20edd6d4b79f4867036f60585be4`
3. 确认 `.phase2_s6_run_*` 不存在、`--out` 与其 `.tmp` 路径不存在（**保护措施仅此，保持简单——见下**）。

**Step 1 — 执行采集（B 节命令）**：观察输出 `RUN_ID / NDJSON 路径 / EVENTS_RECORDED / REBUILD_STATUS=OK / runs_rebuilt / files_skipped / observations / events_projected / WARNING`。退出码应为 `0`。**仅执行一次**，不重跑。

**Step 2 — replay 检查**（只读 `audit_log.replay`）：

工作目录必须是工程根 `C:\Users\98593\Documents\Chordins\chordin_event_crawler`（下文 `cd` 已进入）。`pipeline` 包位于子目录 `chordin_event_crawler\pipeline\`，故需将 `chordin_event_crawler\` 加入 `sys.path` 才能 `from pipeline import audit_log`。

NDJSON 命名恒为 `szyyt-<run_id>.ndjson`（S3 与 S6 一致），**两类路径均用 `szyyt-*.ndjson` 精确匹配**，不用裸 `*.ndjson`：
- **S3 历史数据验证路径**（只读，可随时独立重跑以复核机制）：`".phase2_s3_run_*/szyyt-*.ndjson"` → 现存唯一匹配 `szyyt-e52edf8d…ndjson`，预期输出 `complete 0 30 30`。
- **S6 新采集后 replay 路径**：`".phase2_s6_run_*/szyyt-*.ndjson"` → 匹配新目录下由本次运行新建的 NDJSON，预期 `complete 0 <N> <N>`。

**Windows PowerShell 可直接执行命令（PowerShell here-string 经管道喂给 `python -`，非 Unix 写法）：**

```powershell
cd C:\Users\98593\Documents\Chordins\chordin_event_crawler
$env:PYTHONIOENCODING = "utf-8"
@'
import sys, glob
sys.path.insert(0, r"C:\Users\98593\Documents\Chordins\chordin_event_crawler\chordin_event_crawler")
from pipeline import audit_log
# S3 历史数据验证路径（只读复核）：预期 complete 0 30 30
files_s3 = sorted(glob.glob(".phase2_s3_run_*/szyyt-*.ndjson"))
assert len(files_s3) == 1, f"expected exactly 1 S3 ndjson, got {files_s3}"
r3 = audit_log.replay(files_s3[0])
print("S3 status:", r3["status"], "corrupt:", r3["corrupted_lines"],
      "events:", len(r3["events"]), "meta_emitted:", r3["meta"]["events_emitted"])
# S6 新采集后 replay 路径：对 incrementally 新建的 S6 NDJSON 复合同一判据
files_s6 = sorted(glob.glob(".phase2_s6_run_*/szyyt-*.ndjson"))
assert len(files_s6) == 1, f"expected exactly 1 S6 ndjson, got {files_s6}"
r6 = audit_log.replay(files_s6[0])
print("S6 status:", r6["status"], "corrupt:", r6["corrupted_lines"],
      "events:", len(r6["events"]), "meta_emitted:", r6["meta"]["events_emitted"])
print("S6 ndjson :", files_s6[0])
print("S6 run_id :", r6["run_id"])
'@ | python -
```

判定（对 S3 与 S6 各自）：`status=="complete"` 且 `corrupted_lines==0` 且 `meta["events_emitted"]==len(events)`。

**Step 3 — SQLite rebuild**：主链已由 `run_szyyt.py` 进程内完成。可选独立复核：
```
cd C:\Users\98593\Documents\Chordins\chordin_event_crawler
PYTHONIOENCODING=utf-8 python scripts/rebuild_sqlite.py \
  --audit-dir .phase2_s6_run_YYYYMMDDTHHMMSS \
  --out      .phase2_s6_run_YYYYMMDDTHHMMSS/szyyt_run_rebuild2.sqlite
```
判定：`files_skipped==0`、`observations==events_projected`、`runs_rebuilt==1`。

**Step 4 — 只读质量统计**：对 `events` 表 / `event_json` 只读统计 E 节指标。全部只读，不写库、不改文件。

---

## E. 预期验收标准（与 S3 基线对比：既报绝对量又报比例）

S6 核心目标：验证 S5 `_program` 修复在**真实采集**上恢复 SZSO 乐季节目单，并据此交由现有下游链路（classify / 推荐规则）如实判定。

### 1. S3 基线（磁盘复核，与 szyyt 无关更正）

S3 真实运行 `music_scope` 分布（**None 单独计数，绝不并入 MIXED**）：

| music_scope | S3 绝对量 | S3 比例 |
|---|---|---|
| CLASSICAL | 14 | 14/30 = 46.7% |
| MIXED | 3 | 3/30 = 10.0% |
| NON_CLASSICAL | 3 | 3/30 = 10.0% |
| **None**（未分类） | **10** | **10/30 = 33.3%** |

其他 S3 基线：`data_status` = VERIFIED 20 / NEEDS_CHECK 10；`program` 非空 = 15/30 = 50%；recommendable = 14/30 = 46.7%。

> **更正**：将 None 单独列为独立档位（10/30），**不并入/不称为 MIXED**。MIXED=3 与 None=10 是两个互斥类别，成因不同：MIXED=混合节目，None=program 缺失或无法判定。

### 2. 因果口径（更正：program 非空 ≠ 直接 → VERIFIED）

正确因果链如下，**任何一步都不做直接等价推断**：

- **program 恢复** → 仅恢复 `program` 字段。之后 `music_scope` 由**现有 `classify()`** 根据节目内容（+标题/performers 等既有输入）判定——**不是** program 非空就直接定为某 scope。
- **data_status（VERIFIED / NEEDS_CHECK）由自身必需字段决定**（`_build_event` 既有字段完整性规则：date/time/venue/program 等必需字段是否齐备），与 program 是否恢复、music_scope 如何判**相互独立**，不得写成"program 恢复 ⇒ VERIFIED"。
- **recommendable 由现有推荐规则决定**（`pipeline/recommend.py`：`data_status==VERIFIED AND music_scope==CLASSICAL`），是 program → classify → data_status → 推荐规则的**最终派生**，不是任何单一字段的直接结果。

因此 S6 观测的是：**修复后，SZSO 真实场次 program 恢复非空 → 由 classify() 判出的 music_scope → 由字段完整性判出的 data_status → 由推荐规则判出的 recommendable**。是否转 CLASSICAL / VERIFIED / recommendable，全看上述下游链路在各场次的实际输出，**不做预判等价**。

### 3. 验收判定

| 指标 | S6 判定口径（数据量可变，量+比例双报） |
|---|---|
| observations / events | `observations==events_projected`，无 event_id 重复 |
| replay | `complete` 且 `corrupted_lines==0`，`events_emitted==#event 行` |
| program 非空 | 绝对量 + 比例双报；关注 SZSO 乐季场次 program None→非空 |
| music_scope 分布 | 与 S3 对比（CLASSICAL/MIXED/NON_CLASSICAL/**None 独立**），观察 None→CLASSICAL 转移 |
| data_status 分布 | 与 S3 对比；**如实**报告 NEEDS_CHECK 变化（字段完整性独立决定，不预设） |
| recommendable | 绝对量 + 比例双报；由推荐规则派生，不假设必然上升 |
| SZSO program 恢复示例 | 至少列出 ≥3 条实际恢复 program 的 Event（如海之交响 `艾尔玛·兰普森：《海之交响 I 》…`），证明修复在真实数据生效 |

**验收判定**：不预设固定命中数（页面快照会漂移）。PASS =（a）链路三项判据 replay complete + corrupt 0 + events>0 仍成立；（b）存在 SZSO 真实乐季场次 program 从 None 恢复为非空；（c）推荐比例相对 S3 **无下降**且恢复场次按其下游实际输出如实归类。若数据量过小或当日无 SZSO 场次，如实报告"本轮未采样到 SZSO 场次"，不视为修复失败。

---

## F. 可能失败的具体位置（及处置）

一次运行失败时——**停止，不重试，不清理证据，不覆盖文件。**

| # | 失败点 | 表现 | 处置 |
|---|---|---|---|
| 1 | `AUDIT_ERROR=header_write_failed` | stderr，返回 1 | 停止；保留目录供诊断；不重跑 |
| 2 | `RUN_ERROR` + State A（crawl 抛错、0 append） | `TERMINATION: state-A full_failure`，返回 3 | 停止；保留 `run_meta=full_failure` 证据；不清理 |
| 3 | `RUN_ERROR` + State B（append 中途失败） | `TERMINATION: state-B abort_close -> incomplete`，返回 3 | 停止；NDJSON 保留但不投影（query_eligible=0）；不清理、不补 append |
| 4 | `REBUILD_ERROR` | 返回 2，target DB 未触碰（temp 已清） | 停止；保留 NDJSON 权威证据；不重试 |
| 5 | 网络/超时/HTTP 异常 | crawl 抛 → 并入 2/3 | 同 2/3 |
| 6 | 非零退出码或 stdout 出现任一 `*_ERROR` | 任何一者 | 停止，记录退出码与 stderr，留全部证据，交由负责人/Qwen 复核 |

**统一原则**：失败即停，绝不自动清理 NDJSON/目录/temp，绝不删除或覆盖 S3 或本次 S6 任何证据，绝不重跑第二轮。所有诊断基于保留的原始证据。

---

## 保护措施（保持简单）

1. 确认新 `audit-dir`（`.phase2_s6_run_*/`）**不存在**。
2. 确认 `--out` 及其 `.tmp` 路径**不存在**。
3. 不触碰 S3 数据（`.phase2_s3_run_20261106T193911/*`）。

**禁止**：不修改任何 Python 代码/测试；不修改 S5 修复；不修改 Event Schema/Frozen Core；不新增脚本或抽象层；不执行联网采集；不重建 SQLite（除非按 D-Step3 对**新** S6 NDJSON 做可选独立只读复核）；不修改其他报告。

## 合规性声明

- **未执行真实联网采集**：本方案仅提交与校验命令的只读可行性；未调用 `run_szyyt.py` 真实联网路径，未触发 `szyyt.crawl` 联网。
- 本文档为修订后方案，唯一新增改动为 S6 方案文档本身；未修改任何 Python 代码/测试/S5 修复/Schema/Frozen/其他报告/既有数据。

## 文档 SHA-256

- **修订前（Before）：** 无磁盘文件（上一轮方案仅在对话输出，未落盘），如实不虚构。
- **修订后（After）— 本文档：** 以磁盘实测 SHA 为准（见交付回复，勿用本文内嵌值自引用——写入即变其值）。
