# M7_TASK_F_GD_APPROVAL_BBC_SHENZHEN_DISCOVERY_RECHECK — BBC威尔士深圳定向 Discovery 复验

- 日期：2026-12-03
- 性质：**单场次受控 Discovery 复验**（只复用现有 Adapter，零代码改动）
- 前置：Task E `M7_GD_APPROVAL_SHENZHEN_CANDIDATE_CORRELATION`（判定 BBC威尔士为 EARLY_LEAD / 真实发现缺口）
- 边界遵守：未改 Frozen Core；未改 identity/dedup/推荐/跨源匹配；未改 Task C Tracker；未改 current_run.json / M4 正式目录 / 发布指针；**未运行深圳全量 Runtime**（仅单个 szyyt 首页 + 单详情页受控抓取）；未重做 Task E 盘点；未开发新来源/新 Adapter；未生成/合并 Event。

---

## 0. 结论速览

| 项 | 结果 |
|---|---|
| 第一方是否已上线具体场次 | ✅ **官网已上线**（SZYYT 首页 2027-01-01 20:00 深圳音乐厅） |
| Adapter 是否发现 | ✅ **能发现**（复用 `szyyt.discover`/`parse_detail`/`build_event`，非缺口） |
| 正式交付是否包含 | ❌ **未包含**（M4_S3_RUNS/20261201-201121-900717 无此场） |
| 最终分类 | **FOUND_NOT_PROJECTED** |
| 需不需要 Adapter 修复 | **不需要**（Adapter 无缺口） |
| 后续动作 | 一次新的 szyyt Discovery 复跑 + 重投影即可纳入（未执行，待总控） |

---

## 1. 查询范围与执行时间

- 日期：**2026-12-03 21:32–21:35（Asia/Shanghai）**
- 手段（全部复用现有 `sources/szyyt.py`，无新逻辑）：
  1. `szyyt.fetch(BASE_URL)` 抓 SZYYT 首页 → `._m7_bbc_recheck/szyyt_home.html`（101974 B）
  2. `szyyt.discover(home, today=2026-12-03)` 定向解析推广卡（单场次/有限窗口）
  3. 命中 BBC威尔士卡片 → `szyyt.fetch(show_url)` 抓详情 → `._m7_bbc_recheck/szyyt_show_100001108167168.html`（35998 B）
  4. `szyyt.parse_detail` + `szyyt.build_event` 成 Event 证据
- 关键词：BBC / 威尔士 / Welsh / Wales / 国家交响乐团 / 新年音乐会 / 2027-01-01 / 2026-12-27..2027-01-09 邻窗
- 未命中只代表首页推广位不含该项目时已专门核对对应日期节目列表（见本报告 §2 全卡盘点）。

---

## 2. SZYYT 官网实际发现结果

### 2.1 命中：具体场次已上线
今天首页推广卡（`discover` 28 张）含：
```
2027-01-01 20:00 | 交通银行之夜 BBC威尔士国家交响乐团2027新年音乐会 | show_id 100001108167168
```
详情页 + Adapter 建 Event（权威证据，`._m7_bbc_recheck/szyyt_show_100001108167168.html`）：
- event_id `90b1c8f7e2d4a91a`
- event_name 「交通银行之夜 BBC威尔士国家交响乐团2027新年音乐会」
- **event_date 2027-01-01 20:00**
- **city 深圳 / venue 深圳音乐厅 / hall 二楼演奏大厅**
- music_scope **CLASSICAL**，data_status **VERIFIED**
- ticket_status UNKNOWN；票价 1680（VIP）/1480/1280/1080/880/680/480/280 元
- source `szyyt`，source_url `https://www.szyyt.com/performance/show_100001108167168.html`

与审批记录 `440304120051`（BBC 威尔士国家交响乐团新年音乐会，2027-01-01，深圳音乐厅，举办=深圳音乐厅运营）**核心身份字段闭合**：城市=深圳、日期=2027-01-01、场馆=深圳音乐厅、演出身份=威尔士国家交响乐团新年音乐会。标题多「交通银行之夜」赞助前缀 +「2027」年份（审批页无），属同场。

### 2.2 邻窗全卡盘点（确认非 mis-positioning）
首页 2026-12-27..2027-01-09 卡序列：
```
12-27 意大利爱乐乐团2027新年音乐会
12-28 圣彼得堡爱乐乐团2027新年音乐会
12-30 俄罗斯新西伯利亚爱乐乐团2027新年音乐会
01-01 20:00 交通银行之夜 BBC威尔士国家交响乐团2027新年音乐会  ← 命中
01-09 11:00/16:00/20:30 拉赫林的疯狂一日 I/II/III
```
→ BBC威尔士**确实在官网 01-01 节目位**，非他日错位；与 Task E「12-28→01-09 间隙」精准填补。

### 2.3 三种情况判定（官网/Adapter/交付）
1. **官网确实没上线**？→ 否，**已上线**（今日首页可见、详情可抓）。
2. **官网有项目但 Adapter 未发现**？→ 否，**Adapter 能发现**（`discover` 直接命中、`build_event` 成功）。
3. **Adapter 已发现但正式交付未包含**？→ **是，正是本情况（FOUND_NOT_PROJECTED）**。

**为何交付缺**：正式交付 2026-12-01 的 szyyt 输入（`inputs/szyyt-*.ndjson`，30 卡，show_id 区间 `[100000988433573..100001068294823]`）**不含** show_id `100001108167168`；今日首页另有多张 id 高于交付最大值的新卡（12-30 新西伯利亚 `100001110956763` / 01-01 BBC `100001108167168` / 01-16 天鹅湖 `100001109529788` / 01-22 谭盾 `100001105393844`）→ 这些首页卡在 **12-01 快照之后才上线**，故交付未及包含。属**快照陈旧**，非 Adapter 缺陷。

---

## 3. SZSO / SZBO 轻量交叉核对

仅查交付原始输入是否含该项目/别名（未重跑两源全量采集）：

- **SZSO**（`inputs/szso-d8e546d89f7d4b60891698c2a156d9f8.ndjson`，14 事件）：0 条含 BBC/威尔士/Wales/交通银行/国家交响乐团。→ 无关联（SZSO=深圳交响乐团，BBC威尔士举办单位=深圳音乐厅运营，非同团，属预期无对应）。
- **SZBO**（`inputs/szbo-6a33e1cb2c43423c8ba0888d10b24ceb.ndjson`，10 事件）：0 条含上述关键词。→ 无关联（SZBO=深圳滨海艺术中心，BBC威尔士在深圳音乐厅，场馆不同，属预期无对应）。

→ 第一方该场次**唯一承载点 = SZYYT（深圳音乐厅）**，已获确凿证据。

---

## 4. 最终分类及证据

**分类：FOUND_NOT_PROJECTED**
- 第一方（SZYYT）已找到具体场次：**2027-01-01 20:00，深圳音乐厅二楼演奏大厅，show_id 100001108167168**，城市深圳、日期、场馆、演出身份全部成立（审查 §2.1）。
- 现有正式交付（delivery `20261201-201121-900717`）**未包含**该场。

证据保存：
- `._m7_bbc_recheck/szyyt_home.html`（首页，含 BBC威尔士卡）
- `._m7_bbc_recheck/szyyt_show_100001108167168.html`（详情页）
- `._m7_bbc_recheck/README.md`（采集/建 Event/对照说明）
- 建成的 Event 字段（见 §2.1）即为采集结果快照

---

## 5. Adapter 缺口判定与建议

**无 Adapter 缺口** — 现有 `szyyt.discover` / `parse_detail` / `build_event` 对该场**完整可用**，无需新增代码/测试、无需修改 Adapter（未经总控批准不动 Adapter，本例也不需动）。

**建议（待总控，未执行）**：
1. 对 BBC威尔士/及今日首页新增的 12-30、01-16、01-22 等新卡，作一次**新的 szyyt Discovery 复跑 + M4 重投影**，即可将 FOUND_NOT_PROJECTED 升级为纳入推荐候选。
2. 该场非本任务范围可自动并入交付（不逐自发布）；仅确认其已可被现有链路发现与建模。

---

## 6. 工程边界遵守情况

- ✅ 未改 Frozen Core / identity / dedup / 推荐 / 跨源匹配规则。
- ✅ 未改 Task C Tracker。
- ✅ 未改 current_run.json / M4 正式目录 / 正式发布指针。
- ✅ 未运行深圳全量 Runtime（仅 szyyt 单首页 + 单详情受控抓取；SZSO/SZBO 只读查交付输入）。
- ✅ 未重做 Task E 审批候选盘点。
- ✅ 未开发新来源 / 新 Adapter / 新爬虫逻辑（全复用 `sources/szyyt.py`）。
- ✅ 未生成并入库 Event / 未自动合并（仅本地 parse+build 作只读证据，未写 M4）。

---

**本任务完成即暂停；等待总控验收。**
