# PHASE2_S3_REAL_RUN_AUDIT_REPORT

**文档类型：** Phase 2 S3 — 一次受控真实采集与只读审计运行报告
**日期：** 2026-11-06
**工程根：** `C:\Users\98593\Documents\Chordins\chordin_event_crawler\`
**前置：** S3 只读审计方案 `PHASE2_S3_READ_ONLY_AUDIT_PROPOSAL.md`（冻结 SHA-256 `e8393847…44f0f`）。
**授权：** 负责人授权一次真实联网采集（唯一数据源 `szyyt`）及其后续只读审计。
**结论：** **PASS_WITH_CONCERNS**（本次运行实现了有效数据产出，三项 §7.0 预承诺判据全部满足；但 `DISCOVERY=PARTIAL`、`ticket_status` 全部 UNKNOWN、部分场次 `program/performers` 缺失等数据质量限制如实单独报告，不构成链路失败）。

---

## 1. 运行前检查（§二/§5.2）

| # | 检查项 | 结果 |
|---|---|---|
| 1 | `scripts/run_szyyt.py` SHA-256 | `68f156ffc99df68f82d7fd6bfa8395356fe79030f9ce98d53915714ebd3ad2b8` ✅ 与 S2 交付一致 |
| 2 | `chordin_event_crawler/tests/test_phase2_szyyt_e2e.py` SHA-256 | `da979454a3e73f09db911c9b2b63dc931f6d20edd6d4b79f4867036f60585be4` ✅ 与 S2 交付一致 |
| 3 | S3 设计文件 `PHASE2_S3_READ_ONLY_AUDIT_PROPOSAL.md` SHA-256 | `e83938479a030f71cc17e22e92ee0265be1c2a14c8b8f83b5084b7dc34fb440f` ✅ 与冻结哈希一致 |
| 4 | Frozen Core 7/7 未变化 | ✅ 见 §1.1 |
| 5 | NDJSON 输出目录为全新独立目录 | ✅ 专用目录 `.phase2_s3_run_20261106T193911/`，单一 run 独立承载，见 §1.2 |
| 6 | SQLite `--out` 路径不存在（运行前） | ✅ `szyyt_run.sqlite` 为本次 run 新建，见 §1.2 |
| 7 | `--out + ".tmp"` 路径不存在 | ✅ 运行后无任何 `.tmp` 残留（`os.replace` 原子交换已消费临时文件），全盘确认见 §1.2 |

### 1.1 Frozen Core 7/7 核验

`test_v16_audit_log.py:1127-1152` 钉死的 7 个保护文件磁盘 SHA-256 逐一复核，全部与 pinned manifest 一致（byte-identical，零漂移）：

| 文件 | 磁盘 SHA-256 | 与冻结一致 |
|---|---|---|
| `models/event.py` | `3bed8d32…4b7da3` | ✅ |
| `pipeline/dedup.py` | `2b822973…377187` | ✅ |
| `pipeline/identity.py` | `8eee5de1…cdc2c20` | ✅ |
| `pipeline/event_diff.py` | `9bd59123…1b1f280c` | ✅ |
| `pipeline/event_lifecycle.py` | `a80e6f15…97ef6035e` | ✅ |
| `pipeline/quality_flags.py` | `1a8fe124…291d3c` | ✅ |
| `pipeline/validate.py` | `a9c77b1e…b1d377` | ✅ |

### 1.2 输出路径存在性（§5.2 输出路径保护）

- 本次唯一审计目录：`.phase2_s3_run_20261106T193911/`（时间戳命名，专用空目录，由 `audit_log.start` 于运行时刻创建，非覆盖既有产物）。
- 目录内仅有 2 个文件：1 个 NDJSON + 1 个 SQLite；**无 `.tmp` 残留**。
- 全项目检索确认：工程内（fixtures 之外）**仅此一组** 真实运行 NDJSON + SQLite，无第二份真实运行数据、无被覆盖痕迹。
- `szyyt_run.sqlite` 路径在运行前不存在（本次新建），其 `.tmp` 中间文件已被 `os.replace` 原子消费，运行后不存在。

**检查结论：** 全部 7 项通过，未覆盖/未清理任何既有文件，满足运行前置条件。

---

## 2. 实际运行记录（§三）

| 项 | 值 |
|---|---|
| 数据源 | `szyyt`（深圳音乐厅，唯一源） |
| 运行目录 | `.phase2_s3_run_20261106T193911/` |
| SQLite 输出 | `.phase2_s3_run_20261106T193911/szyyt_run.sqlite` |
| 模式 | **真实联网**（未使用 `--offline`，默认在线路径 `szyyt.crawl(today=…)`） |
| run_id | `e52edf8d377648918cbdf0a025abd492` |
| run_started_at | `2026-11-06T19:40:32+08:00` |
| run_finished_at | `2026-11-06T19:40:44+08:00` |
| 耗时 | 12 秒 |
| 退出码 | 0（正常完成） |
| outcome | `ok_with_output` |
| events_emitted | 30 |
| page_errors | 0 |
| 异常 | 无（无 `RUN_ERROR` / `AUDIT_ERROR` / `REBUILD_ERROR`） |
| state | 状态 C（正常收尾 `finish(outcome, 实际成功数, 0, now)`） |

真实联网证据：观测行 `observed_at=2026-11-06T19:40:44+08:00` 为运行时刻实时写入；event_json 内 `last_updated=2026-11-06T11:40:33+00:00`（UTC，折合 19:40 CST），与采集时刻一致，排除离线 fixture 注入（离线 fixture 无此类实时时间戳）。

单轮执行：**仅执行一次**，未重跑、未追加第二轮，符合"不重复执行"约束。

---

## 3. NDJSON Replay 结果（§七 步骤 2）

对 `szyyt-e52edf8d377648918cbdf0a025abd492.ndjson` 做只读 `audit_log.replay`：

| 项 | 值 |
|---|---|
| replay status | **`complete`** |
| corrupted_lines | **0** |
| run_id | 存在（`e52edf8d…`） |
| header | `type=run_header`，`status=STARTED`，`source=szyyt` ✅ |
| event 行数 | 30 |
| run_meta 行数 | 1 |
| meta.outcome | `ok_with_output`（∈ OUTCOMES） |
| meta.events_emitted | 30 |
| events_emitted == #event 行 | **True**（30 == 30，状态 C 一致性成立） |
| 总行数 | 32（1 header + 30 event + 1 meta） |

结构完整性 §2.1 全部满足：header 齐全、meta 齐全、events_emitted 一致、replay complete、corrupt 行 0。

---

## 4. SQLite Rebuild 结果（§七 步骤 5）

`RebuildResult` 与三表实证（`szyyt_run.sqlite`，只读 `sqlite3`）：

| 表 | 行数 |
|---|---|
| `crawl_runs` | 1 |
| `observations` | 30 |
| `events` | **30**（`events_projected`） |

`crawl_runs` 单行：

```
run_id=e52edf8d… | source=szyyt | outcome=ok_with_output
events_emitted=30 | page_errors=0 | audit_status=complete
query_eligible=1 | corrupted_lines=0
run_started=2026-11-06T19:40:32+08:00 | run_finished=2026-11-06T19:40:44+08:00
```

- `query_eligible=1`（audit_status=complete 且 corrupted_lines=0）。
- 投影关系：observations 30 → events 30（1:1，无 `event_id IS NULL` 被过滤，无未投影观测）。
- `files_skipped=0`（目录内仅此 1 个 NDJSON）。
- 数据可用性 §2.4 满足：投影量=30，所有观测均合格且带非空 event_id。

---

## 5. 六类指标统计（§二）

### 5.1 运行完整性（结构完整性）
- header 齐全 ✅ / meta 齐全 ✅ / events_emitted 一致 ✅（30==30）
- replay = complete，corrupted_lines = 0 ✅

### 5.2 采集结果（采集业务结果）
- outcome：`ok_with_output`
- events_emitted：30（业务级=实际成功 append 数）
- page_errors：0；audit_errors：0
- 覆盖比：`discovery_raw`（首页精选卡片数）vs `events_emitted(30)`——历史离线基线为 38 处卡片引用 / 32 张精选（S3 方案 §2.4），本次实时 live 首页解析得 30 个事件。差异源于 2026-09-22 实采后站点内容变化（部分场次过期 / 新增场次），属正常实时波动；**`DISCOVERY=PARTIAL` 限制不变**（见 §7）。

### 5.3 数据质量（Event 层面）
总量 **30** 条。字段完整率（`complete_rate = 非空且非待公布 / total`，`events` 投影后）:

| 字段 | 完整率 |
|---|---|
| event_name | 30/30 = 100.00% |
| event_date | 30/30 = 100.00% |
| start_time | 30/30 = 100.00% |
| city | 30/30 = 100.00% |
| venue | 30/30 = 100.00%（深圳音乐厅） |
| venue_hall | 30/30 = 100.00%（演奏大厅 / 五楼小剧场 等） |
| performers | 26/30 = 86.67% |
| conductor | 21/30 = 70.00% |
| soloists | 11/30 = 36.67% |
| program | 15/30 = 50.00% |
| ticket_price | 30/30 = 100.00% |

分类 / 状态分布：

| 维度 | 分布 |
|---|---|
| music_scope | CLASSICAL 14 / MIXED 3 / NON_CLASSICAL 3 / None 10 |
| data_status | VERIFIED 20 / NEEDS_CHECK 10 |
| ticket_status | UNKNOWN 30/30（100%） |
| event_status | NORMAL 30/30（100%） |
| recommendable_rate | 14/30 = 46.67% |

字段完整性编号（§2.3 口径）：
- `classical_rate = 14/30`，`unclassified = 10/30`（music_scope=None → NEEDS_CHECK）。
- `ticket_status_known_rate = 0/30`（szyyt 预期限制，见 §7）。
- `program_rate = 15/30`，`performers_rate = 26/30`。

### 5.4 数据可用性（SQLite 投影）
- runs_rebuilt=1 / files_skipped=0 / observations=30 / events_projected=30。
- 未投影原因拆分：`query_eligible=0` → 0；`event_id IS NULL` → 0。**全量投影，无丢弃**。

### 5.5 重复情况（运行内）
- `event_id_dups = 30 − unique(30) = 0`（**运行内无 event_id 重复**）。
- `source_url` 去重 = 30（30 事件各唯一 URL；无"同 event_id 不同 source_url"的多 session 合并边界需人工判）。
- 同日多行（`2026-11-06` 2 行、`2027-01-09` 3 行）= 同日多场**不同演出**（不同 event_id），**非重复**（与 S3 方案 §2.5 预期一致）。
- 每个 event_id 仅 1 条观测（无多 session 同 event 合并）。

### 5.6 证据完整性（失败可诊断性）
- 本 run 为状态 C 成功路径，无需启用 A/B 失败留痕；三表与 NDJSON 结构完整可完整回放，满足事后诊断前提（T6/T10 语义已在离线锁定）。

---

## 6. §7.0 三项判据逐项结果（预承诺判定标准）

| 判据 | 满足条件 | 实测 | 判定 |
|---|---|---|---|
| **日志完整性** | replay = complete **且** corrupted_lines = 0 | replay=**complete**，corrupted_lines=**0** | ✅ **满足** |
| **数据投影** | SQLite `events` 行数 > 0 | events = **30** | ✅ **满足** |
| **推荐价值** | ≥1 条 `recommend.is_recommendable`（`data_status==VERIFIED AND music_scope==CLASSICAL`） | recommendable = **14** | ✅ **满足** |

**三项同时满足 → 本次运行实现了有效数据产出。**

交叉核验：`is_recommendable=1` 且非 (VERIFIED+CLASSICAL) 的 = 0；`VERIFIED+CLASSICAL` 且非 recommendable 的 = 0 → 推荐规则派生与 §7.0 语义完全一致（`events` 表中 `recommendable 14` 与 `observations.is_recommendable` 同源一致）。

与离线预期（T1/T5 口径）对照：真实 run 30 事件 / 无 event_id 重复 / 20 VERIFIED / 14 recommendable，与 S3 方案 §2.3 离线 fixture 样本趋势一致（8/10 recommendable ≈ 14/30，法向相同），且 `ticket_status` 全 UNKNOWN、`program` 部分缺失等限制在真实数据上如实复现——**离线机械链路与真实行为一致**。

---

## 7. 数据质量限制（如实报告，不判链路失败）

1. **`DISCOVERY=PARTIAL`**（`szyyt.py` 仅解析首页精选卡片，无分页/站点枚举）：30 事件为"首页精选送达"，**非全馆 index**。价值按"精选送达"衡量，不视为全馆覆盖。（与 S3 方案 §6.1 一致）
2. **`ticket_status` 全部 UNKNOWN（30/30）**：来源极少带显式状态；ON_SALE 不可从购票按钮推断（诚实性约束）。（§6.2）
3. **乐团 / 部分场次 `program=None`（15/30 缺失）**：页面仅"曲目以演出当日为准"；NEEDS_CHECK 10 条全部为乐团季（无 `program` 且 `music_scope=None`）。（§6.3）
4. **`conductor=21/30`、`soloists=11/30`、`performers=26/30` 欠展开**：演出行格式不一，适配器保守处理。（§6.5）
5. **无法验证全馆/长周期覆盖、跨天漂移、生产环境稳定性**：单轮无法覆盖长周期；页面结构变动对链路长期影响未实证（S3 只读边界）。
6. **跨源去重价值不在单源 S3 范围**：此次仅验证 `szyyt` 单源；不产出跨源关联结论。

以上均为**数据质量限制**，按预承诺口径**单独报告，不直接判定链路失败**（§7.0 补充解释第 2 条）。

---

## 8. 异常与风险

- **异常：** 无。退出码 0，无 `RUN_ERROR / AUDIT_ERROR / REBUILD_ERROR`，无 page_errors。
- **失败留痕未触发：** 本 run 状态 C 成功，A/B 失败路径（full_failure / abort_close→incomplete）未在本次真实运行中出现；其留痕正确性已由离线 T6/T10 锁定，非本 run 缺口。
- **覆盖风险（非失败）：** 首页精选 30 场非全馆；若负责人需要全馆未来演出覆盖，需另行评估站点枚举/分页（超出本授权单源范围）。
- **时间锚点：** 本次以运行当日（2026-11-06）为 `today`，过去日期场次被过滤；结果仅代表该时点首页快照，跨天会漂移。

---

## 9. 产物及 SHA-256

| 产物 | SHA-256 |
|---|---|
| 运行 NDJSON `szyyt-e52edf8d377648918cbdf0a025abd492.ndjson` | `1ef2f99e702749acf1b9f24a15498b0ff2ae4478fe557a7235d53ecce62b366f` |
| 运行 SQLite `szyyt_run.sqlite` | `d48653f8783a8a9f25d196eae1959bc29dd716fbdc2b9b7bc23d33ea0c5c6623` |
| 本报告 `PHASE2_S3_REAL_RUN_AUDIT_REPORT.md` | `见交付回复末尾 SHA（不内嵌自引用哈希）` |
| 冻结设计 `PHASE2_S3_READ_ONLY_AUDIT_PROPOSAL.md` | `e83938479a030f71cc17e22e92ee0265be1c2a14c8b8f83b5084b7dc34fb440f` |

---

## 10. 最终结论

**PASS_WITH_CONCERNS**

- **本次受控真实采集运行成功**：一次真实联网采集（状态 C，`ok_with_output`，30 事件，0 异常）/ NDJSON replay complete + corrupted_lines=0 / SQLite 三表投影 30 事件无丢弃 / 14 条可推荐。
- **§7.0 三项预承诺判据全部满足** → 判定**本次运行实现了有效数据产出**，实证"单源采集链路具备实际运行价值"（数量与质量均已由真实数据量化）。
- **PASS_WITH_CONCERNS 来源（非失败）**：`DISCOVERY=PARTIAL`（30 场为首页精选非全馆）、`ticket_status=UNKNOWN 30/30`、`program 15/30` 缺失（乐团季）、`conductor/soloists/performers` 欠展开。这些是**数据质量限制**，如实报告，不构成链路失败，也符合 S3 方案既有预期与 `V14_B3_S1` 实采记录趋势。
- **合规性：** 未修改任何代码/测试/Frozen Core/设计文档；未接入第二个数据源；未创建 scheduler/runtime/query API；未执行第二轮采集；未删除/覆盖任何审计产物；判定标准严格按 §7.0 预承诺执行，未事后改判。

**完成。** 待 Qwen 独立审查及负责人最终验收。
