# M7 NCPA 与北京音乐厅 source_url 局部代码追踪

- 日期：2026-11-29（Asia/Shanghai）
- 对象：正式交付 `20261127-231338-240598` 中 NCPA 与北京音乐厅 `INCLUDED` observation；Adapter、共享 Event 构建和 observation 写入路径。
- 边界：只读代码/fixture/既有文档检查；NCPA 只对两条交付中原样保存的逐场 URL 做 GET；北京音乐厅官方接口只请求 2026-12 的单页列表。未改代码、Runtime、数据库、配置、Notion 或 `sources/`；未运行采集/发布，也未运行测试；未涉及 Frozen Core、Event Schema V1.1、推荐/发布链。

## 结论摘要

1. **NCPA 的正式交付差异由一次性输入修复脚本造成，不在当前 Adapter 的 Event 构建函数中。** `ncpa.py` 先从日历行生成 `/ycxm/...` URL，再经 `RawCandidate` 和 `build_event` 原样传入 Event。`audit_log.append_event()` 同时把 `event.to_dict()` 作为 `event_json`，并从该 JSON 复制顶层 `source_url`；因此正常写入时两处相同。正式交付的 NCPA 输入文件却呈现外层仍是旧 `/ycxm/...`、内层变为 `/ycgp_220/`。`m6_ncpa_source_url_fix_driver.py` 的 `build_fixed_ncpa()` 只改 `event_json.source_url`，正好产生这种结构。
2. **被保留在外层的逐场 URL 不可用。** 对交付原样 URL 做了两个有限 GET，HTTP 均为 404；对应日期、标题和 URL 在同一 observation 中，因此能确认这些链接被挂在相应场次上，但不能确认页面内容/链接有效地对应场次。既有 `M6_NCPA_DETAIL_ENRICHMENT_PREFLIGHT.md` 另记录了 29/29 条同类链接 404。不得把这类 URL 恢复到 Event。
3. **北京音乐厅 Adapter 当前明确生成空 URL；现有材料未给出逐场页面链接。** `projectRound` 提供 `projectId`、`eventId`、日期/时间、票价等，但没有页面 URL 字段；fixture 与测试也没有逐场 URL 形式。2026-12 官方列表接口单页返回 6 个项目，其项目/场次字段中同样没有 URL 字段。由 ID 拼造链接没有证据，故逐场 URL 结论为 **UNKNOWN**。

## NCPA：赋值路径与降级位置

### Adapter 到 observation 的路径

- `chordin_event_crawler/sources/ncpa.py:100-136`：`parse_calendar()` 读取日历 `SHOWDATE` 和 `PRODUCTID`，在 `:131-134` 组装 `https://www.chncpa.org/ycxm/{YYYYMM}/t{YYYYMMDD}_{PRODUCTID}.html`；这不是从官方接口直接取回的页面链接字段，而是 Adapter 按现有路径规则构造。
- `chordin_event_crawler/sources/ncpa.py:181-194`：`calendar_to_events()` 把 `s.source_url` 放进 `RawCandidate.source_url`。
- `chordin_event_crawler/pipeline/build_event.py:51-86`：共享 `build_event()` 在 `:81` 将 `candidate.source_url` 赋给 `Event.source_url`。此处没有列表页 fallback 或替换。
- `chordin_event_crawler/pipeline/audit_log.py:129-146`：`append_event()` 在 `:133` 取得 `event.to_dict()`，`:143` 将其中 `source_url` 复制到 observation 顶层，`:145` 原样嵌入 `event_json`。正常代码路径不会在两个字段间产生不同值。

### 正式交付的差异及原因

交付文件 `m4_s5_s1_root_sIVxcE/M4_S3_RUNS/20261127-231338-240598/inputs/NCPA-4825e694b8d54bed827e82fc448a9230.ndjson` 中，seq 0 的《魔笛》2026-11-24 observation 外层为 `/ycxm/202611/t20261124_10002930.html`、内层为 `/ycgp_220/`；seq 34 的《渡江1949》2026-12-16 外层为 `/ycxm/202612/t20261216_10002975.html`、内层仍为 `/ycgp_220/`。

`m6_ncpa_source_url_fix_driver.py:73-96` 派生输入副本时，`:92-95` 只读取并替换 `ev['source_url']`，没有同步 `rec['source_url']`。其配套说明 `M6_NCPA_SOURCE_URL_FIX_PUBLISH_REPORT.md` §1 也明确描述只替换 `event_json.source_url`。所以本次正式交付不是 Adapter 将 Event 降级，而是单次发布输入预处理留下了外层旧值、只替换内层值。CSV 跟随 `event_json` 的列表页值，因而展示列表页。

### 有限可达性验证

从上述交付原样选取 seq 0 和 seq 34 的 URL，各 GET 一次，结果均 HTTP 404。两条 URL 都与 observation 的日期/节目记录并列，说明 URL 是按场次记录传递下来的；但 404 页面无法提供独立页面证据来核对节目对应关系。已有 `M6_NCPA_DETAIL_ENRICHMENT_PREFLIGHT.md` §1 记录旧 `/ycxm/` 交付 URL 抽查/逐条检查 29/29 为 404，且 `/ycgp_220/` 为可访问的栏目页。当前没有任何证据支持把旧逐场 URL 当成有效链接。

## 北京音乐厅：URL 生成/保存路径与证据

- `chordin_event_crawler/sources/beijing_music_hall.py:106-125`：`parse_list()` 仅保存 `projectId`、`projectName`、分类、售票状态及 `projectRound` 原始 JSON。
- `:130-153`（`project_rounds()`）：从轮次提取 `eventId`、`eventStartTime`、票价、售票状态等，不读取 URL。
- `:191-236`（`build_events()`）：`:220-221` 生成 event identity 时传入空 `source_url`，`:234-235` 写入 Event 的 `source_url` 也为空；这解释了两个 observation 字段都为空。
- observation writer 的 `audit_log.py:133-145` 会把 Event 中的空值复制到外层，因此不是 observation 序列化阶段遗漏。
- `chordin_event_crawler/fixtures/beijing_music_hall/list_2026_11.json` 和 `tests/test_beijing_music_hall_adapter.py` 的结构都只证实项目/场次 ID 与场次信息，没有公开页面链接。只读请求官方 `GET /yjzd-webapp/api/project/list?...&yyyyMM=2026-12...`（单页，HTTP 200，6 项目）；返回顶层字段及 `projectRound` 字段也没有 URL。Fixture 中出现的图片 URL、座位图资源 URL 不是演出详情页链接，不能替代逐场来源 URL。

**判定：** Adapter 空值赋值点明确；接口是否另有官方详情页路由、ID 是否可通过前端路由映射到可访问逐场页面，现有代码、fixtures、文档和这次单页响应都没有证据，标为 **UNKNOWN**。不以 `projectId`/`eventId` 推导或试探 URL。

## 最小修改方案（建议，未实施）

| 来源 | 文件/赋值点 | 建议 | 验证要求 | 可能副作用 |
|---|---|---|---|---|
| NCPA | `m6_ncpa_source_url_fix_driver.py:92-95` 的派生 observation 改写 | 保持当前已证实可访问的官方栏目入口作为 Event 值；写副本时同步设置 observation 顶层 `source_url` 与 `event_json.source_url` 为同一个值，避免一个 observation 声称逐场链接、Event/CSV 却指向栏目页。不得沿用已 404 的旧顶层链接，也不得从日期/产品 ID 重新拼接详情 URL。 | 对派生副本逐行验证顶层 URL 与 `event_json.source_url` 相同；抽查 CSV 与 Event 一致；再以少量 GET 确认栏目入口可访问。发布/回填需另行授权与验收。 | observation 顶层 URL 会从旧死链变为栏目页；消费者若读取 envelope 外层将看到变化。保持 Event/CSV 值为栏目页，不触碰事件身份、推荐规则或冻结链路。 |
| 北京音乐厅 | `chordin_event_crawler/sources/beijing_music_hall.py:220-221,234-235` | 目前保持空值。只有当官方接口明确给出公开逐场 URL，或官方页面/文档证明一个具体可访问的 URL 路由及其场次映射后，才在 `Project`/`RoundSession` 传递该实证 URL 并赋给 Event。不要由 `projectId`/`eventId` 猜路由。 | 以至少一条官方响应/文档中明示的 URL 验证 HTTP 可达，并核对标题、日期/场次 ID 对应；覆盖多场次项目确认链接粒度。之后再检查 Event/observation/CSV 一致性。 | 新的 URL 会改变 Event 输出及 observation 快照；如 URL 被纳入身份键，必须维持当前 ID 语义并单独评估影响。未获证据前的空值是诚实状态。 |

## 范围与限制

- 本报告追踪的是指定交付、Adapter、Event 构建和 observation 保存点，不是全仓审计。
- NCPA URL 的验证只对两条保存 URL 做本轮 GET；接口响应、页面内容和映射关系没有通过 404 获得证实。已引用的 29/29 结论来自既有预检文档。
- 北京音乐厅检查仅覆盖已有 Adapter 契约、仓库 fixture/测试/文档及官方列表接口单页；未搜索全站、未批量请求，也没有猜测或构造详情 URL。
- 本次没有修改代码、运行时、数据库、配置、Notion 或发布产物；没有运行测试。
