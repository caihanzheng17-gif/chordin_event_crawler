# M7 北京核心来源正式交付字段缺口审查

- 审查对象：正式交付 `20261127-231338-240598` 的北京 `INCLUDED` 记录，仅限 NCPA 与北京音乐厅。
- 证据：该交付的 `m4_s3_recommendations.csv`、`m4_s3_manifest.json` 和 `inputs/` 下由 `latest_obs_id` 指向的 NDJSON observation；辅以既有只读预检 `M6_NCPA_DETAIL_ENRICHMENT_PREFLIGHT.md` 解释 NCPA 页面可用性。
- 边界：只读。不改代码、Runtime、数据库、配置或 Notion。Frozen Core、Event Schema V1.1 及推荐/发布链均不在修改范围。

## 核验方法与限制

逐条用 `latest_obs_id` 的 run token 和序号定位正式交付 `inputs/` 中的 observation，并以 `event_id`、日期复核记录身份。对比 CSV 字段、observation 的 `event_json` 和 observation 顶层 `source_url`。该 bundle 保存的是规范化 Event observation，不含完整抓取 HTML/原始 API 响应；因此可核定字段在哪个已保存边界首次缺失，但不能对未保存的页面正文作猜测。

## 发现

| 来源/字段 | 正式 observation 证据 | 缺口归属 | 对交付和用户的影响 |
|---|---|---|---|
| NCPA `program`、`performers` | 对应 INCLUDED 记录的 `event_json.program` 与 `event_json.performers` 均为空，CSV 同样为空。 | 不是 CSV 发布阶段丢失：缺失在 observation 的规范化 Event 中已成立。已有 NCPA 预检记录显示日历 API 不含节目/演出者字段、列表页没有项目详情行，历史抽查的详情链接不可达；但正式 bundle 未包含原始页面正文，不能断言所有页面本身绝无相关信息。`performers` 是否可由标题或节目文本可靠抽取，当前证据 UNKNOWN。 | 用户仍可见节目名称、日期、时间、场馆和 CLASSICAL 分类，但不能据此了解曲目或表演阵容；对依赖演出内容筛选的推荐体验有实质信息损耗。`is_recommendable=1` / `INCLUDED` 不受这两个空字段阻止。 |
| NCPA `ticket_price`、`ticket_status` | `event_json.ticket_price` 为空、`ticket_status=UNKNOWN`，CSV 保持相同值。 | observation 阶段即无价格、无确定售票状态；没有证据表明投影丢弃了值。既有 NCPA 预检将 wticket 票务/票价接口列为受 robots/繁忙限制的路径且未调用，因此不可把它标成已售罄或无票；可售状态 UNKNOWN。 | 用户无法比较价格，也无法确认能否购票；推荐/包含状态仍为 `1` / `INCLUDED`，说明票务不确定性不构成当前纳入门槛。用户需要自行打开官方渠道核实。 |
| NCPA `source_url` | 样本对应的 observation 顶层 `source_url` 保存了逐场 `/ycxm/...` 地址；同一 observation 的 `event_json.source_url` 与 CSV 则均为通用 `/ycgp_220/` 列表页。该模式在本批 NCPA INCLUDED 记录中一致。 | URL 细节在保存的 observation envelope 与规范化 Event 之间已经不一致；CSV 跟随 `event_json`，没有显示逐场地址。故是 Event 构建/observation 边界前后的来源链接降级，非最终 CSV 发布阶段才丢失。此前预检抽样报告旧式 `/ycxm/` 链接不可达；本审查未重做网络探测，当前可达性 UNKNOWN。 | 用户点开列表页仍可到达来源首页面，但无法直接定位对应场次；逐场核验成本增加。虽有 `INCLUDED`，来源可追溯性弱于逐场链接。 |
| 北京音乐厅 `program`、`performers`、`source_url` | 两条记录对应的 `event_json` 中节目、演出者、URL 均为空，CSV 保持为空；外层 observation 的 `source_url` 也为空。 | 在可见 observation 边界已缺失，非 CSV 投影丢失。现有 adapter 文档说明官方列表/场次 API 没有结构化节目、演出者字段，因此节目与演出者应视为该来源当前接口未提供/adapter 未产出；具体页面正文是否含额外信息，formal bundle 无原始响应，UNKNOWN。官方场次 API 是否提供可作为 `source_url` 的公开逐场链接，formal bundle 无足够证据，UNKNOWN。 | 标题、日期、时间、场馆、票价与 ON_SALE 状态仍可用；节目和阵容无法供用户核对。空链接使用户无法从该行直接跳转回源。两条记录仍是 `is_recommendable=1` / `INCLUDED`，说明这些缺口没有阻止推荐纳入。 |

## 推荐链与实际影响

正式 CSV 证明上述缺字段没有改变这批记录的纳入结果：记录仍被标为可推荐并进入 `INCLUDED`。因此当前行为是“以已知日期/时间/场馆和音乐分类推荐，但接受内容细节或购票信息不完整”，而不是字段缺失导致记录被过滤。对用户而言，缺节目/演出者影响内容判断，缺票价/确定售票状态影响购买决策，缺逐场链接影响验证效率；这些是可用性和信任成本，不是当前交付中推荐状态被错误改写的证据。

证据不足以判断这些缺口是否改变排序、分数或用户实际点击/购买结果；CSV 没有提供这些因果证据，结论为 UNKNOWN。也没有证据证明缺字段造成误推荐或推荐错误。

## 最小修复建议（不触碰冻结链）

1. **NCPA 来源链接**：检查 adapter 产出 Event 时为何未采用 observation envelope 中的逐场 URL。仅在正式验证逐场 URL 可访问且对应到同一场次后，才把该已验证 URL写入 Event；若仍不可访问，则发布中明确使用列表页，并避免把失效逐场链接伪装成有效链接。不得由日期/产品 ID 自行推断可用地址。
2. **NCPA 内容字段**：暂不做泛化解析或填充。只有取得可访问、可归属到该场次的官方详情内容后，才评估最小的 program 提取；performers 需有独立、可验证的文本证据。若来源暂时不给出字段，保持空值，并在交付消费界面清楚显示“未提供/未知”。
3. **NCPA 票务**：仅接入许可且已有成功响应证据的官方票务字段；在此之前保持价格为空、售票状态 UNKNOWN，并让消费界面明确展示待核实状态，不能把 UNKNOWN 当作停售或可售。
4. **北京音乐厅**：保留节目/演出者空值，不从标题猜测。先用只读证据确认官方 API/页面是否有可用逐场链接；若有，再做来源链接映射的局部修复。若接口没有，则在展示层提示该来源不提供直达链接。
5. 所有后续变更限定在来源 adapter 或交付消费层，经单独授权和验收；不修改 Frozen Core、V1.1 Schema、推荐规则或发布链。本审查本身不实施变更。

## 结论

字段缺口主要已经存在于正式 observation 的规范化 Event 内，不能归咎于 CSV 发布投影。NCPA 唯一可明确定位的链路落差是逐场 URL 在 observation 外层存在、内嵌 Event/CSV 却只剩列表 URL；北京音乐厅的 URL 在 observation 里就为空。内容和票务空值使 Included 记录的用户决策信息不完整，但本次证据显示它们仍被纳入推荐；是否影响排序或最终决策 UNKNOWN。当前最小优先项是校验并恢复可用的逐场来源链接、保留显式 UNKNOWN 语义，并只在获得可访问的一手详情证据后再补节目或演出者。
