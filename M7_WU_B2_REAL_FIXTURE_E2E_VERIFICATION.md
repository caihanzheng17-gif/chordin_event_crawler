# M7 — Wu Promotion B2：真实页面 Fixture 与端到端验证

- 日期：2026-12-01
- 范围：本任务专用（Wu B2）。只读核查既有 B1；以真实页面响应获取并保存 fixture；用真实 fixture 验证 B1 dispatch；按真实外部 HTML 决定并实现最小 Verbier 采集器；隔离 Runtime 验证；跨来源候选只报告不合并。
- 仓库无 git，以下以**实际文件改动清单**报告。**未发布正式交付、未改 `current_run.json`、未动任何 Frozen Core / 既有 wu_promotion / related_sources 生产代码**。

---

## 一、核心回答（完成标准）

> **Wu B1 的相关来源派发机制，是否已经通过真实页面完成端到端验证？Verbier 是否能够从真实外部页面发现具体演出场次？**

1. **B1 派发机制** 是**可复用、可测试的库函数**（`sources/related_sources.py::extract_related_links` / `dispatch_related_links`），且**已用真实页面数据完成端到端验证**（本次新增 3 项真实 fixture 驱动的 e2e 测试全过，见 §三）。**但该机制并未接入任何 Runtime 主链**：`run_wu_promotion.py` 从不调用 `dispatch_related_links`，`article.related_links` 在运行时无人消费。因此「在真实运行链路里自动派发」**尚未成立**——它是一个已实现、已单测、本次已用真实页验证、但未接入运行时的组件。不同任务背景中「B1 已实现」对应的正是这个库函数层，而非运行时集成。
2. **Verbier 是**能够**从真实外部页面发现具体演出场次的**。真实公告（news_1448，已捕获）直接链接 `www.verbierfestivalshenzhen.com/en/news/index-95.html`，该页含 **27 场 2027-02-09 至 02-18** 的逐场结构化节目（日期/时间/场馆/标题/票价/演出者/曲目）。本次实现了最小采集器并完成离线 + 独立 `--real` Runtime 验证（27/27 事件，0 错误）。

---

## 二、真实页面证据（fixture 均来自真实响应，非拼接）

### 2.1 已捕获并存盘的真实 HTML

| 证据文件（本任务存档 `_m7_wu_b2_evidence/`） | 真实 URL | 获取结果 |
|---|---|---|
| `wu_home_live.html`（38343 B） | `http://wupromotion.com/` | 200 |
| `wu_news_1411_live.html`（17208 B） | `http://wupromotion.com/en/news/1411`（Verbier 中国首秀旧公告） | 200 |
| `wu_news_index_live.html`（27331 B） | `http://wupromotion.com/en/news` | 200 |
| `wu_news_1448_live.html`（15625 B） | `http://wupromotion.com/en/news/1448`（"Pre-sale Opens for Shenzhen Verbier Festival 2027!"，**2027 版公告**） | 200 |
| `szyyt_home_live.html`（111541 B） | `https://www.szyyt.com/`（深圳音乐厅官网） | 200 |
| `szyyt_news_verbier.html`（111390 B） | `https://szyyt.com/news/news_100000704069773.html`（"2027深圳韦尔比耶音乐周" 逐场排期） | 200 |
| `vbs_index_live.html`（164371 B） | `https://www.verbierfestivalshenzhen.com/en/news/index-95.html`（Verbier 中国官网逐场节目） | 200 |
| `wu_news_1441_live.html`（15480 B） | `http://wupromotion.com/en/news/1441`（"Shenzhen Verbier Festival 2027 Programme is Released!"，任务所引公告，**后经多次重试成功捕获**） | 200 |
| `verbierfestival_com_2027_live.html`（344430 B） | `https://verbierfestival.com/en/shenzhen-verbier-festival-2027/`（1441 所链瑞士官网节目页） | 200 |

已落入 fixture 目录的（在仓库内可离线复现）：
- `chordin_event_crawler/fixtures/verbier_festival/programme_2027.html` —— **与实时重抓字节一致**（164371 B，MD5 `bf067f8e108a187165e18b2bc998b7f0` 与二次实时响应完全相同）。满足「fixture 来自真实页面」。
- `chordin_event_crawler/fixtures/wu_promotion/news_1448.html` —— 真实公告 1448，作为「公告发现 → 派发 → 采集」链路的真实输入。
- `chordin_event_crawler/fixtures/wu_promotion/news_1441.html` —— 真实公告 1441，任务所引公告。
- 既有 `fixtures/wu_promotion/news_1411.html` 经与实时 1411 页逐段比对，**正文一致**（12 段相等，仅首尾/注释长度略有差异），确认其为真实拷贝。

### 2.2 关键事实核对（消除任务背景与真实的差异）

- 任务背景称「公告 1441 涉及 2027-02-09…02-18、28 场」。真实**2027 版**公告在 `/en/news` 索引上同时存在 **1441（"Shenzhen Verbier Festival 2027 Programme is Released!"）** 与 **1448（"Pre-sale Opens…"）**。`news_1411` 是**更早的 2026 首秀公告**（正文写明 "30 January to 8 February 2026"、21 场），并非 2027 版。
- **官方口径为 27 场**（news_1448 正文："Among the **27 concerts**, 22 at Shenzhen Concert Hall, 5 at Antuoshan Public Cultural Center"）。真实外部节目页共解析出 **27 场**，与官方数一致；任务中的「28 场」与真实官方口径不符，按真实页为准。
- **日期 2027-02-09 … 2027-02-18** 得到两个独立真实来源证实：szyyt 官网新闻页（"2027年2月9日 – 2月18日"）与 verbierfestivalshenzhen 官网（"February 9, 2027 to February 18, 2027"）。✓
- **两份真实 2027 公告所链外部 host 不同**：news_1441 链 `verbierfestival.com`（瑞士官方站，WordPress 版式），news_1448 链 `verbierfestivalshenzhen.com`（中国专站，微信图文版式）。两页**静态 HTML 均含真实逐场节目**，但版式标记不同。本任务对**1448→verbierfestivalshenzhen.com** 链完成端到端验证（§三/§四/§五）；**1441→verbierfestival.com** 页面已取证（§2.1）但未为第二种版式另建解析器（边界内，见 §九）。

### 2.3 网络障碍如实报告

- `wupromotion.com` 属**间歇性 502**（共享后端）。本次首页、news 索引、news_1411、news_1441、news_1448 均已成功捕获（1441 经多次重试最终成功）。**采集全程未见其它不可达阻碍**。
- `www.verbierfestivalshenzhen.com`、`www.szyyt.com`、`verbierfestival.com` 稳定 200。

---

## 三、B1 dispatch 端到端验证（真实 fixture 驱动）

新增 `chordin_event_crawler/tests/test_wu_b2_real_dispatch.py`（**3 项全过**），用真实页数据复现并验证完整链路：

1. **`test_real_announcement_dispatch_exact_host_only_no_recursion`**——真实 news_1411 外链 3 个 host（szyyt.com / www.trip.com / mp.weixin.qq.com），注册 `szyyt.com`：**仅 szyyt 被派发一次、trip/weixin 记入 unregistered 且从不采集、无递归、来源归属校验通过**。
2. **`test_unknown_host_never_collected_real_absence`**——只注册 szyyt，其余真实 host 一律不调用。
3. **`test_full_chain_announcement_dispatch_to_verbier_collector`**——**完整 B1→B2 真实链路**：真实公告 1448 → `extract_related_links` 得出唯一直链 `www.verbierfestivalshenzhen.com/en/news/index-95.html` → `dispatch_related_links`（注册该 host，精确匹配）→ verbier 采集器解析真实节目页 → **27 个 Event**，`source=verbier_festival`、`source_url` 为派发 URL，日期 2027-02-09…02-18，无 fail、无 unregistered、无递归。

验证确认的 B1 保证：**host 精确匹配**（含 `www.` 前缀不做抹平——真实链接 host 是 `www.verbierfestivalshenzhen.com`）；**不递归**；**未注册 host 不误采**；**来源归属校验维持有效**。

> 补充说明：因 dispatch 按 hostname 精确匹配且不抹 `www.`，注册表必须登记链接的真实 hostname。这是既有既定语义，本次实测确认。

---

## 四、Verbier collector 决策与最小实现

**决策：有必要新增 Verbier 专用采集器。** 真实外部节目页（`www.verbierfestivalshenzhen.com/.../index-95.html`，公告 1448 直接链接）**结构清晰且含真实具体场次**（日期/时间/场馆/标题/票价/演出者/曲目，一绩效一块）。

按「沿用现有项目 Adapter 模式、最小解析」实现：

- **新增 `chordin_event_crawler/sources/verbier_festival.py`**：`SOURCE_NAME="verbier_festival"`、`city=深圳`。`parse_schedule(html, source_url)` 逐场解析（按 `Day, Month D, YYYY` 划分天、按 `Time:` 起一笔演出），`build_events_from_schedule(...)` 走既有 `classify → validate → lifecycle → make_event_id` 标准管线。
- **字段诚实性**：日期/时间/场馆/标题/票价/演出者/指挥/独奏/曲目 均只读页面实际写出值；场馆按真实英文串映射到 `深圳音乐厅(演奏大厅/小剧场)`、`安托山公共文化中心音乐厅`（未观察到的串原样保留，不猜）；**ticket_status 恒 UNKNOWN（从页面不推断票务状态）**；「22:30 午夜玫瑰（TBC 盲盒）」无场馆/无票价 → 如实留空 `None`，票价纯 `TBC/TBD/待定` 一律按无定价置空。
- **不特判 Verbier 名称/日期**：解析器按真实页面版式（多日 festival 节目页）通用解析，不写死节名或场次特判。
- 因独立域名发布场次事实，`source` 归属 `verbier_festival` 而非 wu / szyyt（符合 B1 设计「解析器归属实际发布事实的域名」）。

### 测试
新增 `chordin_event_crawler/tests/test_verbier_festival.py`（**3 项全过**）：真实页→27 场且字段完整；TBC/缺失字段留空不伪造；Entity 均 source=verbier_festival、ticket_status=UNKNOWN、日期在 2027-02-09…18 内。

---

## 五、隔离真实 Runtime 验证

新增 `chordin_event_crawler/scripts/run_verbier_festival.py`（镜像既有 run_*.py 的三态收尾 + `audit_log`/`sqlite_store`），写入本任务隔离目录（**不触碰 `current_run.json`**）：
- **OFFLINE**：RUN `d43137cd`，`EVENTS_RECORDED=27`，rebuild OK（observations 27 / events_projected 27）。
- **REAL（真实抓取 `www.verbierfestivalshenzhen.com`）**：RUN `76e4b4a0`，**27 场**逐场打印、`EVENTS_RECORDED=27`、rebuild OK（27/27），0 页错误、0 失败。

---

## 六、发现的场次与字段（真实页，27 场）

- 全部 **2027-02-09 … 2027-02-18**；21 场在 深圳音乐厅（演奏大厅/小剧场）、5 场在 安托山公共文化中心音乐厅、1 场（元宵夜 22:30 盲盒）无场馆。
- 每场：日期、时间（11:00/14:30/19:30/20:00/22:30）、场馆+厅、标题（Opening/Recital/Chamber/Symphony/Closing 等）、票价档（如 980…100 惠民票）、演出者（琵琶王羽佳、贝尔、麦斯基、巴巴扬、卢甘斯基、阿布杜瑞莫夫、塔梅斯蒂、康珠美等）、指挥（塔卡克斯-纳吉、艾布拉姆斯）、完整曲目。

---

## 七、跨来源匹配候选（只报告，不改 dedup / 不合并）

- verbier 源 21/27 在 **深圳音乐厅**（szyyt 既有源同一规范场馆）。
- 但 szyyt 官网首页 Discoverable 卡片面**当前未挂出** 2027-02-09…18 的 Verbier 场次（当日首页成功 `szyyt.discover` 得到 28 场，0 场落入该窗口）。故**当前不构成同场合并候选**。
- **待观察**：一旦 szyyt 官网把这些 Verbier 音乐周场次挂上其卡片页，即与 verbier 源形成**同场跨来源候选**（同场馆、部分同标题艺人）——届时可走既有跨来源匹配/提示链路，**本次不合并、不改 dedup**。

---

## 八、测试与真实 Runtime 结果汇总

- 新增测试：`test_wu_b2_real_dispatch.py` 3 + `test_verbier_festival.py` 3 = **6 项全过**。
- Wu 相关 + related + 新场景定向套件：**72 passed**（62 Wu 既有 + 4 related + 6 新增）；外加 szyyt/szso 连跑 **137 passed**，0 回归。
- 隔离 Runtime：OFFLINE 与 **REAL 各 27/27** 事件，rebuild OK，0 错误。

**改动清单（全部为新增文件，未改任何既有生产/冻结文件）**
```
+ chordin_event_crawler/sources/verbier_festival.py
+ chordin_event_crawler/tests/test_verbier_festival.py
+ chordin_event_crawler/tests/test_wu_b2_real_dispatch.py
+ chordin_event_crawler/fixtures/verbier_festival/programme_2027.html   (真实页，与实时字节一致)
+ chordin_event_crawler/fixtures/wu_promotion/news_1448.html            (真实公告 1448)
+ chordin_event_crawler/fixtures/wu_promotion/news_1441.html            (真实公告 1441, 任务所引)
+ scripts/run_verbier_festival.py                        (隔离 Runtime，非发布链)
证据留存：_m7_wu_b2_evidence/*.html（真实响应原始档，含 verbierfestival.com 2027 页）
```

---

## 九、尚未解决的问题 / 边界声明

1. **1441 已捕获但对其第二版式未另建解析器**：news_1441（任务所引公告）已真实捕获并入库 fixture，其外部直链 `verbierfestival.com`（瑞士官方站）静态 HTML 含真实逐场节目，但为 **WordPress 版式**（与 1448 所链 `verbierfestivalshenzhen.com` 的微信图文版式不同）。本任务对 1448→verbierfestivalshenzhen.com 链完成采集器 + 端到端 Runtime 验证；**未**为 verbierfestival.com 版式另建解析器（此为额外决策，需单独评估）。
2. **B1 dispatch 未接入运行时主链**：`dispatch_related_links` / `SourceRegistration` 仍是库函数 + 测试，`run_wu_promotion.py` 未调用。要让真实公告在运行链路里**自动化**「发现→派发→采集」，需另做运行时注册表与 `run_*` 集成（超出本任务「验证 B1」边界，未实施）。
3. **采集器未接入发布链**：`run_verbier_festival.py` 写入隔离目录，不触碰 `current_run.json`；如需正式纳入发布，需产品级接入决策。
4. **英中对场馆的中文规范映射为一次性直译**：真实节目页用英文场馆名，本实现映射为 szyyt 同一规范中文（演奏大厅/小剧场/安托山公共文化中心音乐厅）。若日后官方中文场馆名与现映射不一致，需订正（不伪造，仅保守映射已观察串）。
5. **未完整体采集第二 host**（同 #1）；未改动 SZYYT/szyyt adapter，未做任何 dedup/identity/发布改动。
