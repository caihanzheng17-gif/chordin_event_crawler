# Owner Review 补充核验：news_1436 → 星海音乐厅 ownership Claim 的直接来源证据

- 日期：2026-12-12
- 范围：仅核验提交 `b5a51d2` 中"news_1436 → 星海音乐厅 2026-09-24（event 21920）`project_ownership` Claim 是否有原始来源直接支持"，并做必要的最小纠正。
- 遵守：不改 Frozen Core / Event·M4 主链 / 正式数据 / current_run；不新增架构层；不重跑全量测试（已跑，见 §四）；不推送；等待 Owner 复核。

---

## 一、核验结论（一句话）

**news_1436 原始来源直接支持"广州 09-24 是 Gerstein 首次中国巡演的一站"，但并没有把
"星海音乐厅"与"广州 09-24"同句直接关联 —— 该 venue 是适配层跨句推导/补全的值。因此
`build 于 b5a51d2` 中据其落出的 广州 ownership Claim 不满足"来源直接陈述 venue"的既定
证据标准，应按 P2 撤回、P6-C 不得据此维持 CONFIRMED，广州站保留为候选。**

## 二、原始来源定位与文本

来源：Wu Promotion（官方巡演机构）新闻页
**URL**：`http://wupromotion.com/en/news/1436`
news_id：`1436`；fixture：`chordins_core/fixtures/wu_promotion/news_1436.html`

### 段落一（叙事句，直接点名 city+date，未写 venue）

> "Gerstein will start his recital tour in Tianjin on the 18th, followed by his tours in
> Xi'an on the 20th, Shanghai on the 22nd, **Guangzhou on the 24th**, and he will close his
> first China tour on the 26th in Shenzhen. Here’s the links to the tickets:"

### 段落二（"Here's the links to the tickets:" 之后的票链段，另起一段）

五个锚文本：`天津大剧院` · `snpac.com/sxtheatre/index.html#/ticket/detail/6016` ·
`凯迪拉克•上海音乐厅` · **`星海音乐厅`**（→ `https://wap.concerthall.com.cn/news/v?id=11825`）·
`星辰与诗篇——基里尔•格斯坦演绎李斯特`（→ `https://www.szyyt.com/performance/show_100001012253485.html`）

### 定位说明

- "Guangzhou on the 24th" 与"星海音乐厅"票链分属**两个不同段落**（中间以 "Here's the links to the tickets:" 分隔），来源**没有**在 广州 24th 同句/同行写出 星海音乐厅。
- 票链段中 星海音乐厅 锚文本**不带日期、不带"广州"字样**（城市仅由场馆实名隐含）。

## 三、三类信息区分

### 3.1 来源直接声明的巡演站信息
1. **广州 09-24 是 Gerstein 首次中国巡演的一站**（叙事句直接点名）。
2. 该巡演页给出 **星海音乐厅 的票链**锚文本（存在一张本次巡演的星海票）。

### 3.2 通过 `resolve_event_id` 从现有 Event 解析出来的信息
- 真实 event_id = `cb77160564e33c1f`（星海 21920 真实 F-ID：`make_event_id(广州, 2026-09-24, 20:00:00, 星海音乐厅, 基里尔·格斯坦钢琴独奏会, source=xinghai)`）。
- event 的 venue/日期/艺术家/标题均来自**星海 venue 源**的 concrete event 21920。

### 3.3 由程序推导/补全的信息
- **把"星海音乐厅"venue 关联到"广州 09-24"站**：适配层 `wu_promotion._match_city_tour_link` 在整个 prose 中扫描票链锚文本 `星海音乐厅`，再经硬编码 `_TICKET_ANCHOR_VENUE`（venue→城市 广州 映射，见 `_YA_FORM_B_VENUE_CITY` 行 `("星海音乐厅","星海音乐厅","广州")`）回填到叙事句的 广州 站。这是**跨不同语句的推导**，不是来源同句直接陈述。
- 佐证推导非直接：5 个票链锚文本 ≠ 5 个巡演城市严格按位置对应——第 2 个锚 `snpac.com/sxtheatre/6016`（≈苏州文化艺术中心票链）并不在叙事城市（天津/西安/上海/广州/深圳）中，西安也无独立票链；说明"票链↔站"的对应依赖现实世界 venue→city 知识，而非来源文字直接绑定。

**结论**：归属联项的 venue 组件属 3.3 程序推导/补全，不满足"来源直接陈述实名 venue+date"的既定标准。

## 四、最小纠正（已实施）

在 `ownership_claim.py` 增加 **`venue_direct` provenance 门**，并据此修正测试与真实样本驱动：

- **代码**：`OwnershipStatement` 增 `venue_direct: bool = True`；`resolve_event_id` 在 `venue 存在但 venue_direct=False`（跨句推导）时**一律拒绝**（即使存在同名 venue event）；`statements_from_tour_stops` 承载该标记。
- **测试**（`tests/test_ownership_claim_production.py`，11 项全过）：
  - `test_scenario1`：改为"来源同句直接关联 venue+date"的直接语句 → 机制正确落 Claim（`xinghai:21920`）。
  - `test_scenario1b`（新增）：news_1436 广州站 venue 为跨句推导（`venue_direct=False`，即 b5a51d2 原本的取值）→ 拒绝、无 Claim。
  - `test_scenario10`（新增）：历史据推导 venue 落过的 Claim → 按 P2 撤回，P6-C `ensure_formal` 拒绝、formal=0，候选与 Discovery 历史保留。
  - 场景 6/7/8 改用"同句直接关联"构造验证撤回、幂等、P6-C 消费机制。
- **真实样本驱动**（`scripts/run_ownership_claim_real_sample.py`）已改为诚实口径：
  ```
  [3] produce_ownership_claims(严格): created=0 refused=3 claims=0
       上海 -> REFUSED(推导venue)  广州 -> REFUSED(推导venue)  深圳 -> REFUSED(venue-less)
       [对照-同句直接] created=1 event=cb77160564e33c1f
  [4] 历史推导venue Claim 撤回后: is_withdrawn=True ensure_formal_ok=False
       (claim is withdrawn) formal_links=0 candidates=1
  ```
- **交付**：`docs/verification/OWNERSHIP_CLAIM_PRODUCTION_IMPLEMENTATION_20261212.md` 已同步更正（§五明确直接 vs 推导、逐场次结论改为候选/拒绝；§八明确真实样本**无正式 Link**）。

**对照说明**：对照分支证明机制本身正确——当来源**同句直接关联** `广州 09-24 星海音乐厅`（且点名艺术家）时，能正确落 1 条归属 Claim 并让 P6-C 建立 CONFIRMED Link；只是 news_1436 自身不满足该直接口径。

## 五、测试与回归

- 本轮相关 11 项测试全部通过。
- 全量：**1982 passed, 3 skipped**（基线 1971 + 11；3 个为 Windows symlink 权限 skip，与既有一致）。无 Frozen Core / M4 / Event 回归。

## 六、边界与合规确认

- 未改 Frozen Core、Event/M4 主链、`sqlite_store`、`current_run`、正式运行目录、正式 DB；未新增架构层 / 未建 P7；未开发新 Adapter。
- 先验证真实来源（news_1436 原文 + 星海 21920 真实 event）再做的判定与最小纠正。
- 未把 DERIVED/跨句推导事实重新分类为独立归属证据；归属证据标准**收紧**到"venue 须来源同句直接关联"，未降低。
- 工作区仅本次范围文件 + 预存在未追踪 `ARCHITECTURE_IMPLEMENTATION_PLAN_20261211.md`（未触碰）。
- **未推送**，等待 Owner 复核。
