# M7_GZDJY_REAL_RUN_VERIFICATION — 广州大剧院 Adapter 真实运行验证（任务 A 受控真实验证）

- 日期: 2026-12-02
- 前置: `M7_GZDJY_ADAPTER_IMPLEMENTATION_REPORT.md`（离线实施完成）+ `M7_GUANGZHOU_THEATRE_ADAPTER_IMPLEMENTATION_PLAN.md`(DP-1)
- 状态: 真实运行验证完成；**未发布正式交付**
- 范围: 4 个验证任务（会员下午茶分类核实 / 票务-推荐语义修正 / 受控 REAL 运行 / Runtime 验证）

---

## Task 1 — 会员下午茶（节目 24244）CLASSICAL 判定核实

### 事件原始路径
- discovery 记录（fixtures/gzdjy/searchV5_all.json, pid=24244）：
  - TITLE `【艺生活-会员下午茶】乘着音乐游世界+原创歌剧《再别康桥》音乐会版`
  - CATEGORY `音乐会`，DATE `2026年12月25日（周五）19:30`，VENUE `广州大剧院+实验剧场`
  - PRICE `年费会员：120元/人  220元（120*2）  原价：150元/人  260元（150*2）`，HID_STATE `1`(预售)，ON_SALE `False`
- 离线 fixture **无 detail_24244.html** → 该事件走 **discovery-only** 路径：`program=None, performers=None`（离线 artifact 已核实）。

### 触发机制（精确）
`music_scope=CLASSICAL` 完全由 **标题子串 `歌剧`**（在 `原创歌剧…音乐会版`）经 `CLASSICAL_FORM_WORDS` 触发。
实证：`classify(program='', performer='', title=标题)` → CLASSICAL；命中的 form word 仅 `['歌剧']`，
无 composer、无 instrument 命中；`音乐会`/`会员下午茶` 本身为刻意非信号（`GENERIC_FORM_WORDS`），不触发。

### 真实详情页证据（GET /piao/4/24244.html, HTTP 200, 2026-12-02 实采）
- **真实活动确实是古典/歌剧演出**（推翻了“会员活动误标”假设）：
  - 定性：`原创歌剧《再别康桥》音乐会版` — 中国首部小剧场歌剧，**中山大学艺术学院** 张海庆教授（著名男中音歌唱家、副院长）领衔策划，学院师生出演。
  - **真实曲目单**：22 首编号作品（《挽歌》《白日飞升》《再别康桥》…，含 林徽因独唱/陆小曼清唱/四重唱 等角色分配）。
  - **表演者/艺术指导**：钢琴艺术指导 符瀛（星海音乐学院声乐歌剧系，古典钢琴伴奏背景）、指挥 黄敬一（星海音乐学院合唱指挥硕士、广州市合唱协会理事）、男高音/男中音/女高音 学生演员；bio 中出现 莫扎特/马勒 等（国际声乐赛事伴奏背景）。
  - 形式：`歌剧音乐会版`＝歌剧(声乐)音乐会 → **CLASSICAL 判定实质正确**。
- **但是**：本任务数据中所存储的证据是 **仅标题级**。离线无详情；真实详情虽有丰富曲目/演员，
  但 `_extract_programme` 存在 **锚点错位 bug**：`find("演出曲目")` 先命中曲目单末尾的页脚
  “**以上演出曲目及顺序以现场实际为准**”（该串含字面“演出曲目”），于是把其后的 活动支持/温馨提示/整段JS
  作为 program 返回（垃圾值）；`_extract_performer_intro` 在真实页同样未取到 bio（实测返回 None）。
  → **真实跑即使采到该详情，program/performers 也不会正确落库**。

### 结论
1. **实际活动确实包含现场古典（歌剧）音乐演奏** —— 是、且证据充分（真实22首曲目单 + 演员艺术指导 + 歌剧音乐会版形式）。
2. **存在具体曲目、演奏者、乐器/演出形式证据** —— 页面上有；但**本管道未利用**（离线无详情、真实提取错位）。
3. **当前 CLASSICAL 触发来源** —— 我们数据里是 **标题级 `歌剧` 子串**，未用到 programme/performer（因为没提取到）。
4. **是否误标为古典?** —— **否**。尽管有“会员下午茶/艺生活”会员场框架与“年费会员”票制，
   **内容就是一场真实歌剧音乐会版**，CLASSICAL 判定**实质正确**，不构成泛娱乐/餐饮活动误标。

**待修复项（不属本次 4 任务，已如实留待下一工作包）**：`_extract_programme`/`_extract_performer_intro`
的“演出曲目”锚点错位导致真实详情页的曲目/演员证据无法落库。此为**元数据/信息完整度缺陷**，
**不影响** 推荐资格（program/performers 不入 `is_recommendable` 闸门）。按要求**未改动 classifier/推荐规则/提取代码**。

---

## Task 2 — 票务状态与推荐资格的语义修正（以实际实现为准）

此前报告三处表述需要澄清，**以代码为准修正**：

| 表述 | 实况 | 结论 |
|---|---|---|
| ticket_status 全部 UNKNOWN | 是（per-scene `GetStrPriceInfoByTicketId` 本会话/本次真实均未给可靠逐场票态） | ✅ 准确 |
| 三条事件 is_recommendable=1 | 是 | ✅ 准确，且**与 ticket 正交** |
| 推荐项将不含票态为 ON_SALE 的项 | **表述错误/自相矛盾** | ❌ 需修正 |

**准确语义（以代码为准，pipeline/recommend.py + recommendation_filter.py）：**

1. **`is_recommendable`**（`events.is_recommendable` 派生列）= **古典演出资格**，仅 `data_status==VERIFIED AND music_scope==CLASSICAL`。
   **与 ticket_status 完全无关**——UNKNOWN 票态事件依然 `is_recommendable=1`。所以“3 条 rec=1 + 全 UNKNOWN”**不是矛盾，是设计使然**。
2. **`ticket_status`** = 是否有可靠逐场售票状态证据。本次全 UNKNOWN（源端 per-scene 买态不可得；不把预/正售项目级标记当逐场证据）。
3. **可行动性**（用户购票）＝下游**产品层**（`recommendation_filter`）独立于 `is_recommendable` 的另一开关：
   `ticket_saleable = True 仅当 ticket_status==ON_SALE`；UNKNOWN → `ticket_label=票务未知`，**不在可购子集内**。
   即：**UNKNOWN 票态事件可被推荐（看什么）但不可行动购票（无买态）**。

**修正后的正确表述**：`is_recommendable=1` 不代表可购票；UNKNOWN 票态事件保留在古典推荐主列表中（标注“票务未知”），
仅被排除在**可行动（可购）子集**之外。本次 3 条可推荐事件**全部可看不可购**（无 ON_SALE 证据）。
**未修改推荐规则，未将任何 UNKNOWN 转换为 ON_SALE/NOT_ON_SALE。**

---

## Task 3 — 受控 REAL 运行

### 执行前检查
- `--real` 参数存在；audit-dir 须为全新隔离目录。建 `._m7_gzdjy_real_20261202`（确认不存在、不覆盖任何历史归档；`._m7_gzdjy_offline_taskA` 保持原样未动）。
- 请求频率：1 次低频连通性探测（`GetNowTimeStamp`，成功：server now `2026/12/2`）→ 正式跑。
  discovery 全量 + 每音乐会节目 1 详请求，总量个位数，符合既有来源惯例。
- `--today 2026-12-02`（与服务器时钟一致，客户端过去门确定性）。
- 传输：环境 `HTTPS_PROXY=127.0.0.1:7890`；适配器用与既有源一致的标准 `urllib.urlopen`（无内嵌代理/证书改动）。

### 运行结果
```
RUN_ID 38341c1511c4492c9d70a871ca6cdc8e  (REAL)
EVENTS_RECORDED: 0
REAL_MODE       : true  (# 0 programme-level failures recorded)
REBUILD_STATUS=OK  runs_rebuilt=1  observations=0  events_projected=0
```

- **Discovery 项目数/分页**：真实接口现仅返回 **1 项**（category `舞蹈`），分页第 2 页即空 → paginate-until-empty 停止。
  额外交叉验证：`IsHistory=0` 与 `IsHistory=1` 均只返回这同一 1 项（舞蹈）→ 非参数/分页伪影，是实时目录当前即近空。
- **详情请求成功/失败**：无音乐会节目 → 实际 0 详情请求，0 失败（0 REAL_FAIL 记录）。
- **生成具体场次**：0。
- **program/performers/price/source_url 填充**：无事件可统计。
- **music_scope/data_status/is_recommendable 分布**：空集。
- **ticket_status 分布**：空集。
- **会员下午茶是否再次出现**：**未出现在实时目录**（实时目录仅舞蹈）；其分类证据取自定向真实详情页 GET（见 Task 1）。
- **多场次/venue/hall/event_id 稳定性**：本次无事件；稳定性由离线 artifact 覆盖（9 事件/9 唯一 event_id/venue·hall 正确）。

### 实时 vs 离线 fixture 差异（Task 3 §5 / 报告 §5）
- fixture（16:32 捕获）：16 节目 → 6 音乐会 → **9 事件**（3 CLASSICAL rec=1 + 4 NON_CLASSICAL + 1 None）。
- 实时（~18:00 捕获）：**1 节目（舞蹈）→ 0 音乐会 → 0 事件**。
- **基于实时响应如实：0 事件，`ok_zero`，非故障、无伪造**。差异根因=实时目录随发布/时间段变化（当前近空）。
  （不因“想保留三条推荐”而降低过滤或改动分类/来源。）

---

## Task 4 — Runtime 验证

### 离线运行（._m7_gzdjy_offline_taskA, RUN_ID f997db9…）
- NDJSON：`run_header`(STARTED) 先于一切 event；尾 `run_meta` `{outcome:"ok_with_output", events_emitted:9, page_errors:0}` = State C。
- SQLite rebuild：`runs_rebuilt=1, observations=9, events_projected=9`；`crawl_runs` `audit_status=complete, query_eligible=1`。
- **无重复 event_id / 无错误多场次身份**：9 事件 → **9 唯一 event_id**；多场次正确拆分（24245→2 场同日，24233→3 场跨日），venue/hall 正确（实验剧场/歌剧厅）。
- UNKNOWN tick 态**保持真实**（全事件 UNKNOWN，未伪造 ON_SALE）。

### 真实运行（._m7_gzdjy_real_20261202, RUN_ID 38341c15…）
- NDJSON：`run_header` + `run_meta` `{outcome:"ok_zero", events_emitted:0, page_errors:0}` 完整。
- SQLite rebuild：`observations=0, events_projected=0`；`crawl_runs` 记录 `ok_zero, audit_status=complete, query_eligible=1`。
- **失败正确记录、不静默丢弃整个来源**：目录近空被如实记作 `ok_zero`（非 State A 中止），0 page_errors。
  每节目 `try/except` 失败记录路径（REAL_FAIL）代码在位，本次无事件故未被实际触发（如实说明）。
- 无重复 event_id（0 事件）。

---

## 报告交付检查（对应任务清单）
1. ✅ 会员下午茶分类证据与结论（Task 1: CLASSICAL 实质正确，真实页有充分曲目/演员证据；我们数据仅标题级；提取锚点有缺陷待修）
2. ✅ 票务状态与推荐资格准确语义（Task 2: is_recommendable 与 ticket 正交；可行动购票另由 ticket_saleable 决定；修正原报告错误表述）
3. ✅ 真实运行覆盖统计（Task 3: discovery 1 舞蹈项、0 音乐会、0 事件、0 失败）
4. ✅ 真实 Runtime 重建结果（Task 4: 两条 run 均 header+meta 完整、rebuild OK、无重复 id、UNKNOWN 保持真实、空目录如实 ok_zero）
5. ✅ 与离线 fixture 差异（16→1 节目，9→0 事件，实时为准）
6. ⚠️ 是否具备进入下一次正式交付条件——**如下“未解决事项”**

---

## 与离线 fixture 的差异（汇总）
| 维度 | 离线 fixture | 真实运行 |
|---|---|---|
| discovery 节目数 | 16 | 1（舞蹈）|
| 音乐会节目 | 6 | 0 |
| 事件数 | 9 | 0 |
| 3 条可推荐 | 有（rec=1）| 无 |
| 详情页可用 | 2（24233/24246）| 实时目录无音乐会 → 未采到 |
| 结论 | 链路/分类/多场次已验证 | 实时目录近空，如实 ok_zero |

## 是否具备进入下一次正式交付的条件
**暂不具备——需先解决下述阻塞/待确认项后再走正式发布决策；本任务不发布。**
- 阻塞(可行动)：① 实时目录近空，正式交付拿不到 3 条推荐引用的现场 re-verify，且**会员下午茶(24244)需在下一次含该节目的实时目录下复采详情**才能把曲目/演员证据正确落库；② `_extract_programme`/`_extract_performer_intro` 锚点错位（真实页曲目/演员无法提取）建议作为下一工作包优先修复（元数据完整性，不影响推荐闸门）。
- 语义确认：per-scene 票态仍未取得，正式交付时 3 条（或届时的新候选）将维持 “可看不可购（票务未知）”。

## 未解决事项
1. `_extract_programme` 先命中“以上演出曲目及顺序以现场实际为准”页脚 → program 取到垃圾/错过真实22首；`_extract_performer_intro` 真实页返 None。修向=改锚点（定位真实曲目单/演员段，而非首个“演出曲目”字串）。属信息完整度缺陷，不影响推荐资格。
2. per-scene `GetStrPriceInfoByTicketId` 仍空 → ticket_status 恒 UNKNOWN，可行动购票子集为空。正售项复探不在本次阻塞范围，未做。
3. 实时目录近空：正式发布前需在目录非空时段复采，或接受窗内候选稀少。
4. `_collect_events_real` 的每节目失败记录路径本次未实际触发（0 音乐会节目）；逻辑在代码中，待下一次非空实时运行实证。

## 边界遵守
未改 Frozen Core / CITY_TZ / classifier / 推荐规则 / 其他源 Adapter / current_run.json；未发布正式交付；未覆盖历史归档；未编辑 Notion；未降低判断标准；未为数量修改过滤或分类逻辑。UNKNOWN 票态保持真实，未转换。
