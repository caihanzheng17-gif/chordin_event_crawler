# BJ-SH-S5-4 — 北京音乐厅接入阶段收口审查

- 日期：2026-11-22
- 审查性质：只读。未修改任何源码/测试/数据，未运行真实网络采集，未触碰 Frozen Core、Event Schema、adapter、classify、recommendation_filter、dedup 及任何既有实现逻辑。未以哈希/文件指纹作为验收依据。
- 审查方式：直接读取源码、测试、真实运行产物（NDJSON + SQLite），并运行离线测试验证链路由；以实际证据为准，不虚构缺失材料。

---

## 1. 阶段实施清单

**BJ-SH-S5（北京音乐厅接入）本阶段源码/测试/产物实体（均存在于仓库）：**

| 实体 | 类型 | 时间 | 说明 |
|---|---|---|---|
| `scripts/run_beijing_music_hall.py` | 新增 harness（唯一新运行入口） | 11-22 14:03 | fetch_list → build_events → audit_log → sqlite_store.rebuild 全链 |
| `chordin_event_crawler/tests/test_phase2_beijing_music_hall_e2e.py` | 新增 E2E 测试（10 例） | 11-22 14:11 | 正常运行/VERIFIED+CLASSICAL/票价/audit/跨月窗口/State A/State B |
| `.beijing_music_hall_run_20261122/` | 真实运行产物 | 11-22 16:04 | NDJSON(9 行 = header+7 event+meta) + SQLite(3 表) |
| `BJ_SH_S5_3_C_READONLY_DATA_QUALITY_AUDIT.md` | 独立只读数据质量审计 | 11-22 16:23 | 7 事件逐条核对 + 数据链/投影/完整性/窗口过滤审计 |

**审查材料中列出的其余阶段报告（S5-1 / S5-2 / S5-2-R1 / S5-3-A / S5-3-B）在仓库中不存在对应文件**（详见 §5 遗留问题 #3）。与之对应的实质性产物（S5-2 的 harness+E2E 代码、S5-3 的真实运行 NDJSON+SQLite）均存在并经本审查独立复核。

---

## 2. 测试与真实运行验收结果（独立复核）

### 2.1 离线 E2E 测试
- 定向运行 `test_phase2_beijing_music_hall_e2e.py`：**10 passed**（0.36s）。
- 全量测试套件：**1421 passed, 3 skipped, 0 failed**（15.65s）——本阶段新增 harness 未引入任何回归，既有 3 个 skip 为本阶段前已存在（`_PAGE_SIZE=50` 全冻结时代）的预期 skip。

### 2.2 真实运行（`.beijing_music_hall_run_20261122/`）
- `PRAGMA integrity_check` = **ok**；3 表（crawl_runs / observations / events）结构正常。
- crawl_runs 单行：`source=北京音乐厅`，`outcome=ok_with_output`，`events_emitted=7`，`audit_status=complete`，`query_eligible=1`。
- NDJSON 9 行 = run_header + 7 `type=event` + run_meta；run_meta `events_emitted=7`、`outcome=ok_with_output`、`page_errors=0`。
- observations 7 行 / events 7 行；7 个 event_id 集合在 `observations` 与 `events` **逐条一致**（子集成立，1:1，无悬空、无缺失）。
- 推荐资格投影：observations.is_recommendable = `[1,1,0,1,0,0,0]`，与 events 同值、与逐条事件 data_status/music_scope 一致。

---

## 3. 文件修改范围核验

### 3.1 本阶段新增（与授权一致）
仅 4 类：新 harness 脚本、新 E2E 测试、真实运行产物目录、S5-3-C 审计报告 + 本 S5-4 收口报告。无任何既有源码/测试被修改。

### 3.2 受保护文件核验（未被本阶段修改）
以「本阶段（11-22）无修改 + 内部实现保持旧有签名」为据（无 Git，按文件时间戳 + 源码只读比对）：全仓库 11-22 被修改的源码/测试仅限上述新增 harness/E2E 及其先前 S3 阶段文件；**下列既有文件均无 11-22 修改时间戳**：

- Frozen Core / 数据层：`pipeline/audit_log.py`(11-16 前)、`pipeline/sqlite_store.py`(11-05)、`pipeline/recommend.py`、`pipeline/classify.py`(09-16)、`pipeline/dedup.py`(09-16)、`pipeline/validate.py`、`pipeline/normalize.py`、`pipeline/recommendation_filter.py`(11-17)。
- Event Schema：`models/event.py`（09-12，V1.1 冻结）。
- Adapter：`sources/beijing_music_hall.py`（09-18，北京 V1 时代，未改）。

→ **Frozen Core、Event Schema、adapter、classify、recommendation_filter、dedup 均未被本阶段修改**。S5-3-C 亦明确声明未触碰这些实现。

---

## 4. 真实数据链路确认

逐级独立确认链路 `fetch_list → build_events → audit_log → sqlite_store.rebuild`贯通：

1. **fetch_list**（网络接缝）：`sources/beijing_music_hall.py:261` `fetch_list(yyyy_mm, page=1, page_size=_PAGE_SIZE)`，`_PAGE_SIZE=50`（line 58）单页、无分页循环。
2. **build_events**（适配纯函数）：`scripts/run_beijing_music_hall.py` 按窗口月份（`_months_in_window` 计算 `[today, today+WINDOW_DAYS]` 相交自然月，含跨年边界）逐月 fetch 一次并 `aggregated.extend(build_events(payload, today))`；跨月/跨年请求各一次（E2E test 5 实证）。
3. **audit_log**：`audit_log.start(...)` 先写 header → `handle.append_event(e, ...)` 逐条写 NDJSON 事件行 → `handle.finish(...)` 写 run_meta。三态收尾（State A full_failure / State B abort_close / State C finish）由 E2E test 6/7 实证。
4. **sqlite_store.rebuild**：进程内 `rebuild(audit_dir, out_db)` 做 3 表投影（crawl_runs/observations/events）。真实产物中 observations/events 各 7 行、crawl_runs 单行完整。

真实产物的 NDJSON 9 行与 SQLite 3 表字段（event_id、obs_id、data_status、music_scope、is_recommendable、source）逐条一致，链路闭合。

---

## 5. 真实数据质量结论（3 条可推荐 + 4 条 NEEDS_CHECK）

### 5.1 3 条 VERIFIED + CLASSICAL + recommendable=True（独立确认）

| seq | event_name（截） | event_date | start | price | ticket |
|---|---|---|---|---|---|
| 0 | 打开音乐之门——“无声之声”张楚晗音画钢琴独奏会 | 2026-11-22 | 19:30 | ¥99–399 | ON_SALE |
| 1 | 打开音乐之门·“弦音漫游”马魏家小提琴音乐会 | 2026-11-28 | 19:30 | ¥99–499 | ON_SALE |
| 3 | 乐见古典·盛原演绎勃拉姆斯晚期钢琴作品独奏音乐会 | 2026-12-19 | 19:30 | ¥99–499 | ON_SALE |

三者均为独奏音乐会（solo recital）。用冻结 `classify`（以 BMH 实际输入 = 纯标题、program/performers 为空）实证均返回 CLASSICAL（含「钢琴」/「小提琴」等 CLASSICAL_INSTRUMENTS + 「独奏音乐会」CLASSICAL_FORM_WORDS，盛原场另含「勃拉姆斯」CLASSICAL_COMPOSERS）。`data_status=VERIFIED`（6 字段齐备: date/time/city=北京/venue=北京音乐厅/name/scope），`is_recommendable=1` 与冻结 `recommend.is_recommendable` 一致。NDJSON 与 SQLite 投影逐条一致。**真实票价 ¥99–399/499 在链中保留，为主销可推荐产物。合理、可推荐。**

### 5.2 4 条 NEEDS_CHECK 事件（不可推荐，不能断言 CLASSICAL）

| seq | event_name（截） | event_date | start | scope |
|---|---|---|---|---|
| 2 | 中国交响乐团2026/27音乐季 “不朽之爱”——陈美安… | 12-18 | 19:30 | None |
| 4 | 中国交响乐团2026/27音乐季 中国交响乐团2027新年音乐会 | 12-26 | 19:30 | None |
| 5 | “音乐嘉年华”·《拉德斯基进行时》北京音乐厅新年音乐会 | 12-31 | 19:30 | None |
| 6 | “音乐嘉年华”·迎钟声·《凯旋之夜》北京音乐厅新年音乐会 | 12-31 | 22:30 | None |

冻结 `classify` 以 BMH 实际输入（纯标题、program/performers 恒 None——BMH API 不提供结构化曲目/演员）对 4 条标题**均返回 None**（None of the composer/form/instrument signals triggered；含「音乐季」「交响乐团」「音乐会」「嘉年华」等均为 `GENERIC_FORM_WORDS`，刻意非古典信号）。`validate` 因此置 NEEDS_CHECK，`is_recommendable=0`。**这是冻结分类器「不要猜」高精度路径的既定行为，非采集/投影缺陷。** 因源无节目单文本，**无法从当前产物断言这 4 场「必然属 CLASSICAL」**——仅标题形式（CNSO 乐季/新年音乐会）支持「合理假设」而非必然判定（如实，不臆断）。

### 5.3 推荐窗口过滤（独立实证）
对 7 条事件以 `today=2026-11-22` 跑 `recommendation_filter`：3 条 recommendable 全部 → **INCLUDED**（11-22/11-28/12-19）；12-26 与 12-31×2 → **OUTSIDE_WINDOW**（> today+30=12-22）。窗口外（12-31）事件仅存于 NDJSON，**下游过滤会正确排除，无推荐污染**。月份级采集保留窗口上界外事件属采集层正确职责，非缺陷。

---

## 6. 遗留问题（明确记录，不为 PASS 弱化）

**已确认、非本阶段可修、不阻断接入评估：**

1. **pageSize=50 单页覆盖风险未验证**：`fetch_list` 固定 `page=1&pageSize=50` 单页（adapter:58,261-267），无分页循环。真实产物只持久化已构建 Event 行，**不记录每月原始 `data.dataList` 项目总数/总页数**，因此**无法从 `.beijing_music_hall_run_20261122/` 自证 2026-11/2026-12 各月接口是否恰有 ≥50 条被截断**。最终事件数 7 ≪ 50 仅降低严重截断的直观概率，**不构成「未截断」的证明**。待后续以不越界方式（另行核对原始列表/分页）确认。
2. **4 条 NEEDS_CHECK 事件不能被直接认定为 CLASSICAL**：因源无 program/performers，冻结 classify 标题-only 返回 None → NEEDS_CHECK 不可推荐。能否覆盖需独立的 classify 词表/节目单接入项（**超出本任务范围，只报告不实施**）。真实票价（¥80–2027）已落入这些事件，若后续提升覆盖率可带来可推荐量增长。

**过程性遗留（本非阻断的文档缺口）：**

3. **审查材料所列 S5-1 / S5-2 / S5-2-R1 / S5-3-A / S5-3-B 五个阶段报告在仓库中不存在对应文件**。S5-2 的代码+E2E（10 例全绿）与 S5-3 的真实运行产物（NDJSON+SQLite）+ S5-3-C 独立审计均在且经本审查独立复核，因此**实质性证据齐备**；但「接入前只读核验」「实施报告」「独立只读核验」「真实运行前检查」「单次真实采集报告」五份前序文字的缺失，意味着本收口无法逐份引用其原始结论，只能以存活的能力证据 + 独立复核覆盖。建议后续补齐或归档这五份报告以闭合过程证据链（非接入阻断项，依只读限制不代写）。

---

## 7. 当前接入状态

- **接入已完成并可用**：新增 `scripts/run_beijing_music_hall.py` 已可离线全链跑通（10 个 E2E 全绿），并对真实源完成单次采集，产出 3 条可推荐（VERIFIED+CLASSICAL+真实票价）+ 4 条 NEEDS_CHECK，NDJSON↔SQLite 逐条一致。
- **真实数据质量良好**：3 条可推荐事件字段/分类/推荐资格投影合理；SQLite 完整性 ok；窗口过滤正确排除窗口外事件。
- **地域补缺达成**：当前推荐链此前 100% 深圳，BMH 是北京端首个入链的可推荐来源（真实票价是四源中唯一）。

---

## 8. 后续工作边界

**本阶段明确不做（范围约束，见任务「严格限制」）：**
- 不含长期调度（scheduler/cron）、自动重试、分页扩展。
- 不含分类修复 / classify 词表扩展 / 节目单接入。
- 不含北京旅游网、SHOAC、LeYou 或其他来源接入。
- 不新增通用框架或额外防御层；不修改 Frozen Core / Event Schema / adapter / 分类 / 推荐 / 去重逻辑。
- 不以哈希或文件指纹作为验收依据。

**建议后续（超出本阶段，仅记录不实施）：**
1. 以不越界方式核对 BMH 各月原始列表/分页，闭合 pageSize=50 截断风险（遗留 #1）。
2. 独立 classify 词表/节目单接入项以提升那 4 场 NEEDS_CHECK 的可推荐覆盖（遗留 #2）。
3. 补齐或归档 S5-1/-2/-2-R1/-3-A/-3-B 前序报告，闭合过程证据链（遗留 #3）。

---

## 9. 最终结论

**PASS_WITH_CONCERNS**

**PASS 依据（全部经独立复核，非仅引用前序）：**
- 数据链路 fetch_list → build_events → audit_log → sqlite_store.rebuild 全链贯通：离线 E2E **10/10** 通过，全量 **1421 passed / 3 skipped / 0 failed**（无回归）。
- 真实运行产物合规：PRAGMA integrity_check=ok，crawl_runs/observations/events 三表一致，7 event_id 在 observations 与 events 逐条一致，无悬空/缺失。
- 3 条 VERIFIED + CLASSICAL + recommendable=True 事件在 NDJSON 与 SQLite 投影逐条一致，分类/字段/推荐资格合理，含真实票价。
- Frozen Core、Event Schema、adapter、classify、recommendation_filter、dedup 均**未被本阶段修改**；新增文件范围与授权一致（仅 harness + E2E + 运行产物 + 报告）。
- 推荐窗口过滤对窗口外事件正确排除（OUTSIDE_WINDOW），无推荐污染。

**CONCERNS（明确遗留，均为非本阶段可修、不阻断当前接入评估）：**
1. **pageSize=50 单页与原始项目数是否截断「未验证」**（产物不含原始计数，最终 7≪50 不构成未截断证明）。
2. **4 条 NEEDS_CHECK 事件（约 57% 观察量）因冻结 classify 标题-only 返回 None 而不可推荐、且不能直接认定为 CLASSICAL**；后续覆盖需独立词表/节目单接入项。
3. **审查材料所引 S5-1 / S5-2 / S5-2-R1 / S5-3-A / S5-3-B 五份前序报告文件缺失**；实质性能力证据（harness/E2E/运行产物/S5-3-C）均在并经本审查独立复核，故不阻断，但过程文档链不完整，建议补齐归档。

整体判断：北京音乐厅接入的**能力与真实数据已验证成立**，达到「单次真实采集 + 可推荐产出」的收口预期；未发现数据完整性或推荐资格投影的实际异常。遗留项均为超出本阶段范围的后续事项，如实标注，不因此弱化结论、亦不虚报 PASS。
