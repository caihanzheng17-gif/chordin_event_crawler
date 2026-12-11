# M7 北京剩余缺口分析：第二阶段证据追踪

- 当前交付：`20261127-231338-240598`
- 调查性质：只读；未重跑采集/身份匹配、未写入 Event/Runtime、未改采集器或 Frozen Core、未发布。

## 结论

1. 35 条 Runtime 未交付候选：**0 条**已能逐条证明具体未交付原因；**35 条**仍因候选明细与运行时诊断关联材料缺失而阻塞。确认当前交付包有 NCPA 70 条、北京音乐厅 7 条 event observation（共 77 条），但这并不能确定其中哪 33 条对应候选，也不能区分 2 条同场次多 observation 的当前 run 对应项。
2. 原始 142 条候选逐条明细：**未恢复**。仓库 `_recon_tmp/` 只有与本次身份核验无关的 smoke 文件；全仓限定文件名搜索未找到 `beijing_142_verification_details.csv/.json` 或候选 JSON。历史报告只引用路径，未嵌入原始逐条数据。
3. 86 条候选的后续分类材料：**不齐备**。缺少 142 行候选（标题、日期、时间、场馆、原分类、来源 URL）及逐条映射；不得分类为真实漏采。
4. 正式 CSV 中当前 NCPA INCLUDED 为 25 条，不是早先报告所说的 29；25 条的节目、演出者、票价均为空，票务状态均为 UNKNOWN。当前 CSV 中北京音乐厅标签经 UTF-8 确认为“北京音乐厅”，其 INCLUDED 共 2 条；均缺节目、演出者、source_url、venue_hall。
5. 字段缺失层次已有可定位证据：北京音乐厅的节目/演出者/URL/厅名在 Adapter 明确按上游 API 能力不提供或不输出；价格与售票状态则从 API round 的 priceList/eventSaleState 生成。NCPA 交付字段缺失与 Adapter 当前日历构建路径一致：日历只产生标题、日期、时间、场馆和列表 URL；曲目/演出者不在日历字段，票价/状态需可选 wticket enrichment。投影/CSV 没有再删掉本应有的这些字段的证据。

## B1：Runtime 到当前交付的追踪

### 当前包直接可证事实

Manifest 指向 10 个输入文件。NCPA NDJSON 含 70 个 `type=event` 观察、北京音乐厅 NDJSON 含 7 个 `type=event` 观察，合计 77。每个 event 记录内有 `obs_id`、`source_url` 和 `event_json`（包含 event_id、event_name、event_date、start_time、venue、data_status、music_scope 等）。因此 observation 与其 Event 身份可在原始 NDJSON 内连接。

但是该 Run 目录只含 manifest、推荐 CSV 和原始 inputs；没有 SQLite/投影数据库、单条 recommendation decision log、被过滤事件清单、逐条候选表，也没有记录“为何不在 CSV”的诊断字段。CSV 是投影结果，通常只保留 INCLUDED/OUTSIDE_WINDOW 推荐行；单凭 absence 无法区分 `NEEDS_REVIEW`、`OUTSIDE_WINDOW`、非推荐、未投影、身份未命中或不同候选对应关系。

### 35 条逐条结论状态

| 分组 | 条数 | 当前逐条可确认程度 | 原因/证据 |
|---|---:|---|---|
| NCPA Runtime-only | 29 | 未能关联具体候选行；不能给出逐条 event/推荐原因 | 历史分类汇总有 29，但明细表不存在；本 Run NCPA 70 条不能反推哪 29 条 |
| 北京音乐厅 Runtime-only | 4 | 未能关联具体候选行；不能给出逐条 event/推荐原因 | 历史分类汇总有 4，但明细表不存在；本 Run BMH 7 条不能反推哪 4 条 |
| 同场次多 observation #5《锦鲤》 | 1 个候选 / 2 条历史 observation | 历史证据可确认 observation 与 event 关联；本 Run 当前是否同一 observation 未证明 | 历史记录：`4825e694b8d54bed827e82fc448a9230:14`、`:15`，event_id `f18ab4ef0188de2b`；当前 Run 缺历史分类与当前 observation 的映射表 |
| 同场次多 observation #23 瓦因施泰因独奏 I/II/III/IV | 1 个候选 / 2 条历史 observation | 历史证据可确认 observation 与 event 关联；本 Run 当前是否同一 observation 未证明 | 历史记录：`4825e694b8d54bed827e82fc448a9230:40`、`:41`，event_id `5486a119283d3482`；当前 Run 缺映射表 |

因此本轮可给出的“具体未交付原因”数量为 **0/35**，数据关联/诊断阻塞为 **35/35**。这不等于 Runtime 候选实际上没有推荐资格，也不等于投影故障。对《锦鲤》的古典范围判断仍需业务决定；Runtime 历史记录存在不构成纳入交付的批准。

要完成逐条追踪的最小补充材料：原身份核验 details CSV/JSON（含候选 ID、来源、标题、日期/时间/场馆、关联 event_id/latest_obs_id、原分类），以及该 77 observation 对应运行的逐条推荐决策输出（或原可重建数据库/完整投影材料）。不需要重新抓取官网或重跑身份匹配。

## B2：142 条材料恢复调查

已检查：

- 仓库 `_recon_tmp/`：仅有 `_verify_wu.py`、`smoke_gzsz_real.txt`、`smoke_gzsz_today0901.txt`；无北京 142 明细。
- 交付 Run 目录：仅 manifest、CSV、10 个 inputs NDJSON；不含候选表/身份复核报告。
- 仓库文件名搜索：未发现 142 候选 JSON、核验 CSV/JSON 或对应逐条报告；`M7_BEIJING_REMAINING_GAPS_ANALYSIS.md` 仅记录缺失路径，没有数据内嵌。
- manifest 能恢复当前交付包的输入路径与数量，但不是先前身份比对所用 77 observation 清单与 142 候选表之间的映射材料。

**状态：原始明细未恢复；86 条后续分类所需材料未齐。** 最小需要用户提供/恢复的材料是此前 `beijing_142_verification_details.csv` 或 `.json` 原件（任一含全部 142 行和 observation/event 关联字段的文件即可）；若其中不含原始 142 候选字段，还需原始 candidate JSON。仅提供汇总表不够做逐条分析。

## B3：当前正式交付字段质量

### UTF-8 确认及字段缺失

对 `m4_s3_recommendations.csv` 使用 Python `encoding='utf-8-sig'` 读取并按原始字段值统计。中文 source 标签可正确读为 NCPA 与北京音乐厅。此前 PowerShell/本机 GBK 管道出现的乱码属于显示编码问题，不是 CSV 内容损坏。

- NCPA：25 条 INCLUDED；`program` 25/25 空、`performers` 25/25 空、`ticket_price` 25/25 空、`ticket_status=UNKNOWN` 25/25；`source_url`、`venue_hall` 均非空。逐条主键与定位字段可从 CSV 直接取得：event_id、标题、日期、时间、venue/hall、latest_obs_id。当前 CSV 标题在旧控制台乱码，原文件是 UTF-8，回读时应保留 UTF-8 输出。
- 北京音乐厅：2 条 INCLUDED；`program`、`performers`、`source_url`、`venue_hall` 均 2/2 空；票价两条均非空，ticket status 两条均为 `ON_SALE`。这里仅复述来源显式状态，不代表票务状态可以外推到其他记录。
- 当前 CSV 两个来源实际 INCLUDED 总数为 27。历史“北京音乐厅 3 条”与当前指针不一致，以本 CSV 为准。

### NCPA 字段生成路径与层次

1. 来源层：`ncpa.py` 的日历记录字段包括标题、campus/hall、show date、play time、product ID、通用列表 source URL。该日历不含结构化 program/performers/票价/票务状态。
2. Adapter/候选构建：`calendar_to_events()` 构造 RawCandidate 时 `raw_program_text=None`、`raw_price_text=None`、`raw_ticket_status=None`，将日历标题/日期时间/场馆与 URL 交给共享 `build_event`。节目和演出者缺失因此在来源字段与 Adapter 输入阶段已发生，不是 SQLite/CSV 投影丢失。
3. 可用补充路径：同一 `ncpa.py` 有 `parse_detail_to_raw_candidates()`，可从项目详情页抽取分场次正文作为 `raw_program_text`；函数注释指出演出者可能嵌在正文中，但 `raw_performer_text=None`，仍需看正文结构和解析覆盖。当前运行的 70 条 URL 指向项目详情页，但本次包没有保存详情响应正文，无法证明详情字段是否在本次运行请求/解析过。另有 opt-in `_enrich_from_sessions`/`session_fetch`，尝试按 `product_id` 补票价和状态；代码备注 wticket robots 限制及 busy/未知响应会保持空值/UNKNOWN。当前 CSV 空值与“未运行或未成功补充”一致，但不能从 CSV 单独区分未调用与接口失败。
4. 共享模型/投影：NDJSON `event_json` 和 CSV 均有对应字段列；本次没有证据表明共享模型或投影主动清空非空字段。

### 北京音乐厅字段生成路径与层次

1. 来源层：Adapter 文档说明 list API 项目 round 提供 eventStartTime、eventName、eventSaleState、priceList；不提供结构化 performers/conductor/soloists/program，也没有对具体演出页面 URL 的字段。
2. Adapter：`project_rounds()` 解析日期和价格；`build_events()` 仅用 title 分类，按设计传入 `source_url=""`，`program_text=""`、`performer_text=""`；`venue=北京音乐厅`。round payload 没有被用于填充 `venue_hall`，且 canonical venue 只设场馆名，不推断厅名。
3. 共享模型与 CSV：空值一路保留；票价和状态从 `priceList`/`eventSaleState` 来。代码明确把只有观测到的 sale state=2 映射 ON_SALE，其余为 UNKNOWN。
4. 归因：program/performers 是来源 API 未提供结构化字段；source_url 是 Adapter 设计上不输出；venue_hall 是 Adapter 未从 round 中映射且现有上游记录没有可用独立厅字段的结果；不是 CSV 丢列或投影丢值。

## 可进入下一轮最小实现的问题

- **可做小范围实现评估**：NCPA 复用已有详情页解析 seam，把详情正文中的节目字段接到现有候选路径；先以已保存/许可可用的 fixture 验证字段映射，再决定是否运行。票务 enrichment 必须遵守来源访问限制，不把 UNKNOWN 改成 ON_SALE。
- **可做小范围实现评估**：北京音乐厅若 API round 实际带有 venue/hall 字段，增加显式映射前先用现有 fixture 检查；当前实现已明确无结构化 program/performers 与 URL，不建议为这三项先造复杂机制。可评估是否存在官方可定位详情 URL，但本轮只读且不访问网络。
- **暂不进入实现**：35 条逐条“未交付根因”修复任务；当前证据不足，先恢复诊断材料。也不对 86 条安排补采。

## 需要业务决定

- 《锦鲤》舞剧是否属于产品古典音乐推荐范围；本报告不自动纳入。
- Runtime-only 记录是否有资格进入未来正式交付；需业务确认，不由 observation 存在推断。
- NCPA 在节目/演出者/票价缺失且票务 UNKNOWN 时，是否仍接受 INCLUDED 展示；这是产品取舍。
- 北京音乐厅在无 source_url/venue_hall、但有价格及 ON_SALE 时，展示是否可接受；source URL 空值不代表身份异常。

## 本轮限制与证据路径

- 正式 CSV：`m4_s5_s1_root_sIVxcE/M4_S3_RUNS/20261127-231338-240598/m4_s3_recommendations.csv`
- Manifest：同目录 `m4_s3_manifest.json`
- 77 条北京原始输入：`inputs/NCPA-4825e694b8d54bed827e82fc448a9230.ndjson`（70 events）、`inputs/_____-f8893688e4b8419f8efed614cb75a6cb.ndjson`（7 events）。manifest 也包含完整相对路径。
- 推荐规则：`chordin_event_crawler/pipeline/recommend.py`、`recommendation_filter.py`；Event 重建投影：`pipeline/sqlite_store.py`；本次 Run 没有相应逐条 decision artifact/database。
- 来源实现：`chordin_event_crawler/sources/ncpa.py`、`beijing_music_hall.py`。
- 历史来源/接入证据：`M6_BJ_SH_COVERAGE_AND_QUALITY_ASSESSMENT.md`、`M7_SOURCE_ONBOARDING_PUBLISH_REPORT.md`、`M7_SOURCE_MAINLINE_INTEGRATION_SUMMARY_REPORT.md`。

本轮通过 UTF-8 回读核实了正式 CSV 和来源代码路径；没有声称 35 条逐条追踪完成，也没有把材料恢复、代码存在或历史运行当成问题解决。
