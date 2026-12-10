# M7 北京来源建设：NCPA 详情补全与北京音乐厅最小改善评估

- 日期：2026-11-29
- 当前交付基线：`20261127-231338-240598`
- 范围：NCPA 详情解析/调用链，NCPA 票务 enrichment，北京音乐厅已有 fixture 与字段映射，142 条候选材料恢复。
- 本轮结论：**没有实施代码或 fixture 修改**。现有详情 fixture 能证明旧详情解析器可以按日期切分并把每场正文放入 RawCandidate，但不足以证明它能与当前日历 Event 安全关联并补充当前正式交付。强接入会有误关联或改变身份输入的风险；按约束先不接入。

## 1. NCPA 详情解析能力

### 现有解析函数及输入输出

`chordin_event_crawler/sources/ncpa.py::parse_detail_to_raw_candidates(project, detail_content, discovered_at)` 对详情正文调用共享 `split_sessions()`，每个识别出的日期场次生成一个 RawCandidate：

- `raw_title`：切分出的场次标题，缺省回退项目标题。
- `raw_date_text`：`月日`，供后续年份归一化；未识别日期时生成日期为空的 Needs Check 候选。
- `raw_program_text`：该场次正文整体。
- `raw_performer_text`：始终为 `None`。
- `raw_price_text`、`raw_ticket_status`：始终为 `None`。
- `raw_page_content`：保留完整原始页面文本。
- `raw_venue_text`：默认“国家大剧院”，函数注释明确此详情页不保证列出演出厅。

`pipeline/build_event.py::build_event()` 可以将 raw_program_text 写入 Event.program、raw_performer_text 写入 Event.performers；当前函数没有从正文分离人名、独奏者、指挥或乐团的逻辑。现有调用关系中，详情解析器只由 `test_ncpa_adapter.py` 调用；`run_ncpa_real.py` 和 `run_ncpa_offline.py` 均通过 `parse_calendar() -> calendar_to_events()` 直接构造 Event，没有调用 `parse_detail_to_raw_candidates()`。因此缺失的最小环节是**日历场次与详情页内容之间有证据的关联及调用接线**，不是 RawCandidate 到 Event 的共享映射。

### 现有详情 fixture 能证明什么

`chordin_event_crawler/fixtures/ncpa_detail_papano.txt` 是帕帕诺/伦敦交响乐团页面文本。它有清晰的加粗日期/场次标题；每场下有作品名和作曲家，且个别曲目下有“钢琴独奏/小提琴独奏/中提琴独奏”等明确角色行。既有测试断言解析成 3 个 RawCandidate 并保留整页正文。

从样例可作以下安全判断：

- **program**：当前解析器可以把整段场次正文存入 raw_program_text；适合原样保留作节目文本，但目前不是规范化作品/作曲家列表。对于这一个 fixture，作品与作曲家行可辨识；其他页面结构是否同样可靠，证据不足。
- **performers**：当前 parser 不抽取。样例中的有角色标签的人名有提取可能，但需要明确的角色行规则与多样页面 fixture；不能把标题里所有人名或任意正文人名填入 performers。
- **soloists / conductor / orchestra**：RawCandidate 没有对应独立字段；Event 有相关字段，但这条解析链不会将角色行分配到这些字段。不能基于当前一页扩展解析并宣称可靠。
- **venue/hall**：详情解析器用默认场馆，没有按日历场次携带具体 hall；不能用详情默认值覆盖日历中更精确的 venue/hall。
- **票价/票务**：详情解析器不提供这两项。

### 为什么本轮没有接线

当前 M4 日历 Event 使用日历上的明确日期、时间、场馆、标题、product ID；目录中详情解析 fixture 来自旧的项目列表页面路径。当前交付保存的 NCPA URL 是项目详情地址，但交付目录没有响应正文，也没有一份同时包含 calendar `product_id` 与 detail URL/内容的 fixture 映射。把整个详情页正文合并到 Event.program 还会改变 Event 内容，而 `build_event` 的 event_id 输入包含 event_name、日期、时间、场馆、source/source_url；详情解析若改标题、venue 或 source_url 会改变 identity。没有稳定场次关联键和跨场次对齐验证之前，不接线是最小且安全的决定。

下一步最小材料：一组从同一真实项目取得的日历记录与详情页正文，能用 product_id/详情 URL 明确关联；至少覆盖单场、多场、无日期标题/正文格式变化三种情形。需要确认当前正式字段预期是整段节目正文，还是作品/作曲家结构化字段。获得后再针对 parser 接线及 identity 不变性加测试。

## 2. 票价与票务 enrichment

`ncpa.py` 已有可选 `session_fetch` seam；`calendar_to_events(..., session_fetch=...)` 调 `_enrich_from_sessions()`，按 product_id 缓存请求并把解析到的票价与状态合并到 Event。`fetch_sessions()` 请求 wticket/openapi；`parse_sessions()` 将确证响应解析为价位和状态，busy/transport/未知响应不补值。

测试 `tests/test_ncpa_calendar.py` 覆盖了成功 enrichment、busy 保持 UNKNOWN、transport error 静默不补值，以及解析票价/状态。它们是**基于模拟 payload 的离线单元测试证据**，不是当前正式运行确实请求成功的证据。当前运行入口 `scripts/run_ncpa_real.py`、`run_ncpa_offline.py` 调用 `calendar_to_events()` 时没有传入 `session_fetch`；这条调用路径不会执行票务补充。因此当前 25 条 NCPA INCLUDED 的 ticket_price 空和 ticket_status UNKNOWN 是预期输出，不能归因为 enrichment 解析失败。未来真实请求还需遵守来源访问限制；本轮没有网络请求。

## 3. 北京音乐厅最小改善评估

已查 `fixtures/beijing_music_hall/list_2026_10.json`、`list_2026_11.json` 与 `list_all_page1.json`：API payload 的 `projectRound` 有 eventStartTime、eventName/eventId、eventSaleState、priceList、projectId 等；project 行有 `projectName`、`venueName="北京音乐厅1.0"`。没有发现 `venue_hall`/hall 字段或官方详情 URL 字段，也没有可稳定构造的详情路径证据。

现有 Adapter 的 `project_rounds()` 已提取日期和票价；`build_events()` 按设计输出 `source_url=""`，`venue="北京音乐厅"`，不生成 venue_hall；program/performers 留空并仅按 title 分类。与 fixture 相比，没有发现 Adapter 漏掉实际存在的厅名、详情 URL、结构化节目或演出者字段。venueName 的“1.0”是 API 版本标记，不是 hall，Adapter 注释说明会规范成场馆名。

**本轮不改北京音乐厅 Adapter。** 不猜详情 URL、不把项目图片 URL 当详情页、不从场馆名称推断厅名；program/performers 的结构化字段目前无源端证据。可改进字段仅在上游真实增加可验证字段或提供官方链接模板证据后再评估。

## 4. 142 条候选材料恢复

继续检查仓库 `_recon_tmp/`、本轮相关 M7 报告、候选/verification 文件名及 Run 输入目录。未找到此前身份复核的 142 行 CSV/JSON 或原始 candidate JSON。现有交付 Run 的 NCPA/BMH NDJSON 不能替代候选明细，也不能用于重新推断 142 条归属。本调查未重抓官网、未重跑身份匹配。

状态：**材料未恢复**。最小缺件仍是此前 `beijing_142_verification_details.csv` 或 JSON 原件；如它不含候选标题/日期/场馆与来源字段，再补原始候选 JSON。

## 5. 修改与测试记录

- 代码修改：无。
- fixture 修改/新增：无。
- 新测试：无。
- 测试执行：未运行。本轮评估没有实施改动；现有测试只证明旧 parser 的 session 切分及模拟 wticket enrichment，不证明当前正式调用链已经补全。
- 生产数据与交付：未修改、未发布。

这不是功能已完成的声明。尤其当前交付中的 NCPA 25 条仍缺节目、演出者、票价，票务仍 UNKNOWN；详情解析接线尚未具备安全关联证据。

## 6. 下一步最小实施建议

1. 获取同一项目可关联的 calendar row 与原始详情正文（包含 product_id/URL 关联键），先补 fixture；验证 session 对齐和标题/日期/场馆不漂移。
2. 先只把可信的每场正文接入 RawCandidate.raw_program_text；不要自动抽取 performers/soloists/conductor，除非补充多页面、明确角色标签样例及针对性测试。
3. 对当前日历运行调用链加一条字段补充路径前，确定不会改变 event_id 的 identity 输入；不得通过替换 source_url 或标题凑关联。
4. 票价/status 作为单独可选 enrichment；目前模拟测试通过不代表 wticket 真实可用。没有成功实跑证据时保留空票价/UNKNOWN。
5. 北京音乐厅等待上游提供新字段或官方详情链接证据，不为现有 API 结构建立复杂补充机制。

## 证据路径

- `chordin_event_crawler/sources/ncpa.py`
- `chordin_event_crawler/sources/beijing_music_hall.py`
- `chordin_event_crawler/pipeline/build_event.py`
- `chordin_event_crawler/tests/test_ncpa_adapter.py`
- `chordin_event_crawler/tests/test_ncpa_calendar.py`
- `chordin_event_crawler/fixtures/ncpa_detail_papano.txt`
- `chordin_event_crawler/fixtures/beijing_music_hall/list_2026_10.json`
- `chordin_event_crawler/fixtures/beijing_music_hall/list_2026_11.json`
- `m4_s5_s1_root_sIVxcE/M4_S3_RUNS/20261127-231338-240598/m4_s3_recommendations.csv`
- `m4_s5_s1_root_sIVxcE/M4_S3_RUNS/20261127-231338-240598/m4_s3_manifest.json`
