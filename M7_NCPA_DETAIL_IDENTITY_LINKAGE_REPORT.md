# M7 NCPA 详情关联：真实样本与 Identity 不变性验证

- 日期：2026-11-29
- 调查范围：NCPA 本地日历记录、历史 Event observations、详情 parser 和现有身份函数。未扩展其他来源。
- 结果：确认存在基于 `product_id` 的日历/详情 URL 关联路径证据，但未能取得可用详情正文样本；因此三类详情 fixture 未建立，当前采集链未接入详情补全。

## 1. 真实关联路径证据

### 日历字段

`chordin_event_crawler/sources/ncpa.py::parse_calendar()` 从官方日历 JSON 字段读取：`PRODUCTID`、`CALENDARSHOWNAME/PRODUCTNAME`、`SHOWDATE`、`PLAYTIME`、`VNAME`。这些字段形成 product 级身份和逐场日历记录。日历 parser 将 `source_url` 设为通用日历地址 `https://www.chncpa.org/ycgp_220/`；它没有详情 URL 字段。日历图片 URL 位于 `/ycxm/YYYYMM/P...jpg`，不等同于详情 HTML URL，不能据此猜页面路径。

### 历史 Event observations

正式 Run 输入和历史 M7 归因材料保存了实际按场次输出的官方 URL，结构为：

`https://www.chncpa.org/ycxm/YYYYMM/tYYYYMMDD_<product_id>.html`

例如，本地 observation 中 product `10002930`（《魔笛》）有 2026-11-24 至 2026-11-29 的逐场 Event URL；同一 product_id 对应多场，URL 日期各异。product `10002941` 的 2026-11-29 场对应 `t20261129_10002941.html`。这证明历史运行曾使用 product_id + 演出日期链接到场次详情地址，且不需要标题相似度猜测。

注意：当前 `DiscoveredSession` 的 `source_url` 实际是通用日历 URL，`calendar_to_events()` 也沿用该地址；而已保存的部分历史 observations 具有逐场详情 URL。两者不是同一字段状态。现有代码没有从当前 calendar session 直接生成或请求这个逐场详情 URL 的逻辑；目前只能证明历史输出采用过该 URL 形式，不能推断其当前采集调用链仍会成功访问详情正文。

## 2. 详情样本请求与 fixture 状态

本地已有：

- `chordin_event_crawler/fixtures/ncpa/calendar_2026_09.json`、`calendar_2026_10.json`、`calendar_2026_11.json`：包含日历侧 product_id、标题、日期、时间、场馆；没有详情正文。
- `chordin_event_crawler/fixtures/ncpa_detail_papano.txt`：帕帕诺/伦敦交响乐团多场正文样例，有清晰日期段和节目内容；但缺失可验证的 calendar product_id / 详情 URL 关联元数据，因此不能充当当前三种链接 fixture。
- 本地 NCPA inputs 和历史归因报告：保存了场次与具体详情 URL，但没有保存该 URL 返回的详情 HTML/正文。

依据已存在的真实 URL 模式，本轮对以下 3 个单项目官方详情地址各发起一次只读 GET，未访问 wticket 票务域：

- `.../t20261129_10002941.html`（单场 product 10002941）→ HTTP 404。
- `.../t20261127_10002930.html`（多场 product 10002930）→ HTTP 404。
- `.../t20261113_10002821.html`（日历中多场 product 10002821）→ HTTP 404。

因此没有保存新正文，也没有新增 fixture。404 只说明这些具体历史 URL 在此次请求时不可用；不能据此断言官方不再有详情接口或 URL 模式失效。也不能用页面内容缺失来推断字段不存在。

| 目标场景 | 日历侧证据 | 正文证据 | 详情与场次匹配结果 |
|---|---|---|---|
| 单场项目 | product 10002941，2026-11-29 19:30，日历记录有明确 product_id 与场次字段 | 官方 URL 请求 404；无正文 | product_id/日期在日历和历史 URL 形式中可对照；无法验证正文标题/节目是否对应 |
| 多场项目 | product 10002930，2026-11-24 至 11-29 多个日期、同 product_id | 代表场次 URL 请求 404；无正文 | 历史逐场 URL 表明每场有日期键；未取得正文验证详情页是否按场次返回或描述全部场次 |
| 标题/日期/正文格式变化 | 日历有多个项目及其 product_id；Papano fixture 展示了标题和正文格式 | Papano 正文无 product_id 关联；第三个官方 URL 请求 404 | 未建立可信匹配，不能据其宣称格式变化场景通过 |

## 3. `parse_detail_to_raw_candidates()` 复用评估

现有 parser 接受 `DiscoveredProject`（标题、项目 URL、起止日期）和原始正文，调用 `split_sessions()`，按正文里的日期标题拆分候选；每个候选保留 `raw_page_content`，`raw_program_text` 是分场正文，`raw_performer_text=None`。无可识别日期时会保留一条日期为空的 candidate，避免将日期范围猜成单场。

Papano fixture 支持 parser 的多场基本格式：三段日期标题，每场下是作品/作曲家行，部分曲目下有明确“钢琴/小提琴/中提琴独奏”标签。但它不足以证明：

1. 当前官方日历 product_id 能稳定解析成详情项目 URL；
2. 详情正文按某个 product 返回全部日期，还是逐日详情；
3. 当前 Event 的 date/time/venue 可与详情 session 无歧义对齐；
4. 标题/日期格式变化时 `split_sessions()` 仍能完整切分；
5. 某一项目的多个日期不会被错误地把同一节目文本复制到不适用的场次。

因此当前证据不足以安全复用 parser 接入 M4 正式采集链。不能只因 parser 能切分 Papano fixture，就证明当前项目与场次对齐正确。

## 4. Identity 不变性

`pipeline/dedup.py::make_event_id()` 对完整场次生成 F identity，使用规范化 `city + event_date + start_time + venue + event_name`；`source`、`source_url`、`program` 均不参与 F identity。RawCandidate 构建后的 `build_event()` 用同一场次字段生成 event_id，并把 program 写入 Event.program。

因此若在**已由当前日历路径构造的同一个 Event 对象**上仅赋入可信 `program` 文本，理论上不会改变 event_id/F-id 或下列字段：source、source_url、event_name、event_date、start_time、venue。此为代码静态追踪结论，**本轮没有执行 identity 不变性测试**，因为没有可靠 fixture 与 parser 输出可供对照。

未来最小接线方式应是：

1. 由 calendar session 的 product_id 获得官方明确详情 URL；
2. 使用已存在的 session 日期/时间/场馆 Event 作为权威身份对象；
3. 将详情 parser 输出的 program 仅作为 enrichment，按 product_id 加日期匹配后写入 program；
4. 不用详情标题、日期、时间、venue、source_url 重建或覆盖 Event；匹配不唯一时不补。

不需要修改 Frozen Core 或 identity 算法。接线前必须加测试断言补充前后 `event_id`、F-id 及所有指定身份字段逐值相同，并且只有 program 变化、performers 仍为空。

## 5. 最小实现结论

**本轮不实施。** 缺少的是详情正文的可用性和基于 product_id/日期的真实场次关联证据，不是构建新框架的理由。已有历史逐场 URL 能证明一条可能的确定性链接路径，但 3 个最小样本请求均 404，Papano fixture 又没有 product_id 关联；目前不足以形成单场、多场、格式变化三个合格 fixture，也不能完成 identity 前后对比测试。

没有修改采集代码、Frozen Core、identity/recommendation 规则或正式交付；没有新增 fixture/测试，也没有运行回归测试。没有访问票务子域、没有改变票务状态。

## 6. 下一步需要的最小材料

满足以下条件后即可进入小范围实现，而无需重做来源审计：

- 一份可用的官方 NCPA 详情正文原件（HTML 或原始正文），及其请求成功的官方 URL；
- 对应的一条 calendar fixture，能以相同 product_id 和场次日期明确映射；
- 样本至少包括一个单场项目、一个多场项目，以及一个标题/日期/正文格式变体；如果多场详情页只展示项目级统一节目，需要有证据证明该 program 适用于哪些日期；
- 允许作为 fixture 保存的本地副本或历史缓存。不要通过标题相似度补齐链接。

拿到这些材料后，复用 parser 只输出 program，增加三类 fixture 和针对性测试；测试 F-id/event_id 与 source/source_url/title/date/time/venue 全部不变，performers 继续为空。若只有部分样本可用，则只覆盖有证据的形态，其他页面不补。

## 证据路径

- 日历 parser/构建与详情解析：`chordin_event_crawler/sources/ncpa.py`
- 详情分场：`chordin_event_crawler/pipeline/session_split.py`
- Event identity：`chordin_event_crawler/pipeline/dedup.py`
- RawCandidate 到 Event 映射：`chordin_event_crawler/pipeline/build_event.py`
- 现有日历 fixture：`chordin_event_crawler/fixtures/ncpa/calendar_2026_09.json`、`calendar_2026_10.json`、`calendar_2026_11.json`
- 现有但无 product_id 关联的正文 fixture：`chordin_event_crawler/fixtures/ncpa_detail_papano.txt`
- 历史逐场 URL 和 event 对照：`m4_s5_s1_root_sIVxcE/M4_S3_RUNS/20261127-231338-240598/inputs/NCPA-4825e694b8d54bed827e82fc448a9230.ndjson`、`M7_BEIJING_M6_DELIVERY_ATTRIBUTION.md`
