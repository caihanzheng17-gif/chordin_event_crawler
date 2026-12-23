> **HISTORICAL — V1/V1.1-era snapshot (2026-09).** Superceded by `chordin_event_crawler/SOURCE_TRUST_MATRIX.md` (V1.2 audit, 2026-09-19). Kept for record only; capability/VERIFIED claims may be stale.

# Beijing V1 适配器工作总结报告

**日期**：2026-09-18
**范围**：国家大剧院（NCPA）日历发现、wticket 场次/票价层、北京音乐厅日历、中国交响乐团（CNSO）节目发现
**状态**：全部实现并验证 ✅，447 测试全绿

---

## 一、背景与目标

这是 Beijing V1 的落地工作，承接此前（9 月中旬）的深度侦察（见 `beijing-source-recon`）。上海线（Shanghai V1.1）此前已完成；本次把北京四个来源全部做成**可测试的适配器**（source/*.py），走共享 pipeline：

```
RawCandidate → build_event → normalize → session_split → dedup → classify → validate → Event
```

**硬性约束**（贯穿始终）：
- 冻结 20 字段 Event schema，**不新增字段、不杜撰音乐元数据**
- 时间/票价/售票状态**只在确知时**填写；缺失 → `None`/`UNKNOWN` → `NEEDS_CHECK`
- 演出 `取消/延期` 走 `apply_lifecycle` → 恒 `NEEDS_CHECK`，**绝不标 CANCELLED**

---

## 二、交付内容

| 交付物 | 说明 |
|---|---|
| `sources/ncpa.py`（416 行） | 在原 HTML 基础上**新增日历发现层** + opt-in wticket enrichment，保留旧逻辑 |
| `sources/beijing_music_hall.py`（267 行） | 全新，JSON API 日历适配器 |
| `sources/cnso.py`（225 行） | 全新，SSR 新闻节目发现层 |
| `tests/test_ncpa_calendar.py`（19 测） | 含 7 个 wticket 场次/票价测试 |
| `tests/test_beijing_music_hall_adapter.py`（11 测） | |
| `tests/m6/beijing/test_cnso_adapter.py`（11 测） | |
| Fixtures | NCPA 3 个月 JSON、北京音乐厅 3 个 list JSON、CNSO 4 个 HTML — **全部真实 live 抓取** |
| Smoke 脚本 ×3 | `scripts/*_smoke.py`，非默认 pytest |

---

## 三、各适配器详解

### 3.1 国家大剧院 NCPA 日历发现层（质量：⭐⭐⭐⭐⭐）

**这是本次最重要的升级。** 旧 NCPA 适配器只能从 HTML 项目页做 Discovery，**永远到不了 VERIFIED**；新日历层直接从官方日历 JSON 拿到每场演出的精确日期 + 时间 + 场地。

**数据源**：`https://www.chncpa.org/was5/web/search?channelid=263964&ycid=73&month=YYYY-MM`（UTF-8 JSON 数组）。

**关键函数**：
- `parse_calendar(content, month)` → `List[DiscoveredSession]`。写了个 **容错的 `_calendar_rows()`**：先试 `json.loads(全文)`，失败则取 `["` 起手切片再解析（两种真实返回形状都能吃：裸数组 或 `{"data":[...]}` 包裹）。
- `_split_campus_hall(vname)` → 三校区拆分配对：
  - 前缀 `北京艺术中心-` → `(北京艺术中心, hall)`
  - `台湖剧场` → `(台湖剧场, None)`
  - 其余裸名 → `(国家大剧院, hall)`，如 音乐厅/歌剧院/戏剧场/小剧场
  - 开头 `_clean_vname()` 会剥掉 `（...）` 区县后缀（修正过直接输入的 `台湖剧场（北京市通州区）` 用例）。
- `calendar_to_events(sessions, today=None, session_fetch=None)` → 每个 dated session 生成一个 Event，`raw_date_text="YYYY-MM-DD HH:MM"`（空格分隔时间可被 build_event 解析）→ `build_event(city="北京")` → `apply_lifecycle`。
- `fetch_calendar(month, fetch_fn=None)` → 可注入的抓取缝（测试用 fixture，live 用真抓取）。

**现场 smoke（Oct–Dec 2026）**：**205 dated records → 87 VERIFIED**（39 场歌剧/舞蹈/古典均有），日期、19:30 时间、三校区 + 各厅全部正确拆分；其余 NEEDS_CHECK（非古典/范围未定，诚实）。

### 3.2 NCPA wticket 场次/票价层（opt-in best-effort）

**意图**：给 NCPA 事件补票价/售票状态。打 NCPA 开放 API `openapi.chncpa.org/api/v1/p/t?productId=X`。

**现实约束 + 应对（重点设计决策）**：
- openapi **live-busy**（code `20000001`，瞬时/持续繁忙，成功响应形状无法确认）。
- 因此实现为 **opt-in 的 best-effort enrichment**，不是默认行为：
  - `parse_sessions(payload)`：遇到 busy code → 返回 `None`（不猜测）；正常则从 `priceList[].price` + `canSale` 映射。
  - `_enrich_from_sessions(...)`：**永不杜撰、永不把 VERIFIED 降到 NEEDS_CHECK**——抓不到就当没有，事件保持原状。
  - 7 个单元测试覆盖 busy 降级路径，证明 graceful：抓不到时事件不被破坏。

**说明**：不在 live 反复锤这个繁忙服务器（几百个 productId × 超时=很慢），用单元测试验证降级行为即为充分且诚实的验证。

### 3.3 北京音乐厅（质量：⭐⭐⭐⭐⭐）

**数据源**：`https://www.bjconcerthall.cn/yjzd-webapp/api/project/list?...yyyyMM=YYYY-MM`（code 200，`data` 列表，`projectRound` 是 JSON 字符串需二次解析）。

**要点**：
- `parse_list(payload)` → `List[Project]`（project_id/title/first_class/sale_state/rounds_json）
- `project_rounds(project)` → 拆 `projectRound` JSON 字符串为 `RoundSession`（一场演出可能有多轮场次）。
- `price_string(prices_fen)` → `"¥99–199"`（**¥ 只在低价端一次**，与 SSO/pipeline 惯例一致；我最初测试写成 `¥99–¥199`，已按惯例修正）。
- `map_sale_state(2)` → `ON_SALE`，其余 `UNKNOWN`。
- `build_events(payload, today=None)` → 统一 build_event 路径；canonical venue 硬编码 `北京音乐厅`。

**现场 smoke（Oct–Nov）**：**8 events → 5 VERIFIED**，真实票价 ¥80–1310、ON_SALE。含 NSO 肖斯塔科维奇诞辰120周年、莫扎特室内乐、黄滨无伴奏小提琴等。**该源一个日历同时覆盖北京音乐厅自身音乐季 + 中国交响乐团音乐季**——覆盖面最优。

### 3.4 中国交响乐团 CNSO 节目发现（质量：⭐⭐⭐，最弱）

**数据源**：`http://www.cnso.com.cn/zgjxyt/ychd/xwdt.shtml`（SSR 新闻列表）+ 各文章页。从新闻 prose 正则提取指挥 / 独奏家 / 曲目。

**要点**：
- `extract_article_body(html)` → 正文文本；`parse_article` → `DiscoveryArticle(title, prose, published, url)`
- `extract_concert(article)` → `RawCandidate | None`（无时间/票价 → 恒 NEEDS_CHECK，诚实）
- `discover_article_urls(list_html)` → 列表页提取文章链接（节流抓取）

**正则调优（本次主要修 bug 处）**：
- 独奏家正则初版有**假阳性**：`小提琴家有很多非常个人化的速度` 误把"有很多非常个人化"当人名；`小提琴家丹尼尔·洛扎科维奇与中国` 里的 CJK 字符类吞掉了 与/中国。
  - 修复：人名改 lazy `{2,9}?` + 边界集合 `[、，。；()（）与及和\s]|$`，再加 `_SOLOIST_FILLER_STARTS`（有/很/多/之/等/这/那/其/同）过滤。
- 指挥正则 `(?<!的)(?:艺术指导|指挥)`，避免"的艺术指导"误配。

**现场 smoke 反映的根本现实（重要，非 bug）**：近期"演出活动"新闻流里**全是已办回顾/乐评**（2026/27 乐季 9 月初开幕后的 update 都是回顾：9/14 室内乐预演总结、乐评、快讯、9/1 演出回顾）。parser 对前瞻性节目宣布能正常 parse（11 测试证明），但 **feed 当前没有前瞻内容 → live 只发现 5 篇文章链接、0 节目事件**。这是预期的诚实结果：CNSO 产出完全取决于新闻后台发什么，是四源里最弱的。

---

## 四、验证与测试

| 校验 | 结果 |
|---|---|
| 全量测试 | **447 passed**（此前 406 + 新增 41） |
| 新增测试 | 19（NCPA calendar）+ 11（BMH）+ 11（CNSO）= 41 |
| NCPA live E2E | 205 records → 87 VERIFIED，三校区/各厅/时间正确 |
| 北京音乐厅 live E2E | 8 events → 5 VERIFIED，票价/ON_SALE 正确 |
| CNSO live E2E | 5 链接发现，0 节目（feed 内容所致，诚实） |
| wticket degradation | 7 单测确认 busy→graceful |
| CNSO cancel 守卫 | 合成"取消"标题文章 → NEEDS_CHECK，不标 CANCELLED |

---

## 五、关键设计决策汇总

1. **诚实优先**：抓不到的绝不猜。wticket busy → 无票价；CNSO 无时间 → 恒 NEEDS_CHECK。
2. **永不降级**：enrichment 失败不破坏已有 VERIFIED 事件。
3. **缓兵之计**：wticket 是 opt-in 而非默认，避免无谓打击繁忙服务器。
4. **容错解析**：NCPA `_calendar_rows` 兼容裸数组/包裹两种真实返回形状。
5. **正则防假阳性**：独奏家名字加边界与填充词过滤。
6. **可测试性**：`fetch_fn`/`today` 注入缝，fixture 全覆盖，smoke 非默认 pytest。

---

## 六、遗留 / 未做（明确记录）

- **CNSO 纵深有限**：仅节目发现，无时间/票价；feed 前瞻内容稀缺时产出低。
- **Damai（大麦）**：北京 fallback Discovery/Ticketing，但 X5Sec 反爬使其无法干净抓取 → 未做。
- **NBC 中央芭蕾舞团**：主场地天桥剧场"网站待上线" → 未做。
- **BJSO/CPO/CCNO/中山音乐堂/国图**：域名被劫持/park/未确认（见 recon）→ 无干净官方源，只能靠 Damai。
- **wticket live success 形状**：openapi 持续 busy，成功响应未实测确认 → 维持 best-effort、不当作 VERIFIED 依据。

---

## 七、总结

**Beijing V1 四源全部落地并通过验证**，与 Shanghai V1.1 一起把上海 + 北京两条城市线都打通。NCPA 从"永远到不了 VERIFIED"的 HTML Discovery 升级为**每天能产出 87 场 VERIFIED 的日历层**是最大突破；北京音乐厅单源覆盖两大乐团为覆盖面最优。CNSO 定位为补盲程序发现，诚实反映 feed 内容。整个工作严格遵守"不新增字段、不杜撰、不降级"的铁律，447 测试全绿。
