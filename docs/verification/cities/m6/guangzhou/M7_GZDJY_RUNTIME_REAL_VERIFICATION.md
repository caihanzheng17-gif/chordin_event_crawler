# M7_GZDJY_RUNTIME_REAL_VERIFICATION — 广州大剧院 Runtime 接入与真实验证（任务 A）

- 日期：2026-12-03
- 前置：`M7_GZDJY_ADAPTER_IMPLEMENTATION_REPORT.md`（22 文件/30 测试离线）→ `M7_GZDJY_DETAIL_EXTRACTION_FIX.md`（`_extract_programme`/`_extract_performer_intro` 修复 + `detail_24244.html` 真实 fixture）→ `M7_GZDJY_REAL_RUN_VERIFICATION.md`（12-02 首轮受控 REAL，当场真实目录近空=ok_zero）
- 本轮任务 A：补齐/复核 Runtime 真实运行验证 + 隔离 M4 输入验证，交付本报告
- 状态：**四态验证完成；未发布正式交付，formal 指针未动**
- 范围：Adapter / Runtime / 受控 REAL 运行 / 隔离 M4 输入 四状态各记其实；不发布、不改 Frozen/CITY_TZ/classifier/推荐规则/其他源/current_run

---

## 0. 四态总览

| 状态 | 结论 | 证据 |
|---|---|---|
| ① Adapter | 详情提取修复已就位且**本轮在真实数据上可观察** | `sources/gzdjy.py` mtime 12-02 18:30；`detail_24244.html` 真实 fixture → 22 首曲目单 + 演员/主创 |
| ② Runtime（离线 E2E）| **PASS**：State C `ok_with_output`，9 事件 / 9 唯一 event_id，rebuild PASS | `._m7_gzdjy_runtime_verify/offline/` RUN `05e3e558` |
| ③ 受控 REAL 运行 | **State C `ok_zero`**：真实目录此刻为空，如实记录，未用 fixture 冒充 | `._m7_gzdjy_runtime_verify/real/` RUN `4e8571b6` |
| ④ 隔离 M4 输入 | **3 条可推荐全部 INCLUDED**，全「可看不可购」（ticket_saleable=False） | `._m7_gzdjy_runtime_verify/m4_input/gzdjy/` |

**结论**：Runtime 接入本身完整、真实、可靠（离线链路 + 三态终止 + 空目录诚实 ok_zero + M4 消费契约全过）。**临时阻塞 = 实时目录近空**（今天 live `searchV5` page-1 = 0 行），故无法在正式交付中拿到可 re-verify 的现场推荐。**未发布**。

---

## 1. Adapter 状态（①）

- `chordin_event_crawler/sources/gzdjy.py`（未改动，沿用 12-02 修复后的实现）：
  - `_extract_programme`：锚点 `演出节目单`（优先）→ 兜底 `演出曲目`（24246 式）；`_PROGRAMME_FOOTER_MARKERS` 含 `演出曲目及顺序以现场实际为准`/`活动支持`/`作品简介` 等 → 广告脚/JS 不再漏进曲目单；残余 `*以上` 页脚前缀被裁剪。
  - `_extract_performer_intro`：`<li id="page-text">` 锚定 → 良构 `<div>` 段取首条实质 bio（24246 式）；单未闭合 `<div>` 页（24244 式）走 `_extract_personnel_names` 紧凑主创/演员摘要 → 再兜底前导散文。
- **本轮可观察性**：`detail_24244.html` 现为真实捕获页（含 `演出节目单`×1、页脚 `演出曲目及顺序以现场实际为准`×1、`张海庆`×8、`符瀛`/`黄敬一` 各×1）。离线 E2E 对该事件的 program 取到**真实 22 首编号曲目单**（404 字符，含《序曲》…《再别康桥》四重唱），performers 取到**紧凑主创/演员摘要**（199 字符：孙越/常子豪（徐志摩饰演者）、王艺诺（林徽因饰演者）、张海庆（总导演）、黄敬一（指挥）、符瀛（钢琴艺术指导）…）。→ 12-02 报告的「`_extract_programme` 锚点错位导致真实曲目/演员无法落库」**未解决项已闭环**。

---

## 2. Runtime 状态（② 离线 E2E）

- 运行：`python scripts/run_gzdjy.py --audit-dir ._m7_gzdjy_runtime_verify/offline/audit --out .../events.db --today 2026-12-03`（默认离线，fixtures/gzdjy 注入 seam，零网络）。
- 结果：
  ```
  RUN_ID 05e3e558a9e74821a7c8acb3ee8bec2e  (OFFLINE)
  EVENTS_RECORDED: 9
  REBUILD_STATUS=OK  runs_rebuilt=1  observations=9  events_projected=9
  ```
- NDJSON：`run_header` → 9×`event` → `run_meta {outcome:"ok_with_output", events_emitted:9, page_errors:0}` = **State C**。
- SQLite `crawl_runs`：`audit_status=complete, query_eligible=1`。
- **身份稳定**：9 事件 / 9 唯一 event_id（events 与 observations 两表 `COUNT(*) == COUNT(DISTINCT event_id) == 9`）；多场次正确拆分（音乐剧《五味人生》12-31 两场；音乐剧明星新年音乐会 01-03 两场同日 + 01-02）。
- 事件明细（venue 恒 广州大剧院、venue_hall 恒 实验剧场/歌剧厅级联正确）：

| date | time | name | scope | status | rec | program/perf |
|---|---|---|---|---|---|---|
| 12-18 | 19:30 | 音乐后花园·法国乐享即兴木管五重奏音乐会 | CLASSICAL | VERIFIED | 1 | 0/0（discovery-only，无 24238 详情 fixture）|
| 12-25 | 19:30 | 【艺生活-会员下午茶】原创歌剧《再别康桥》音乐会版 | CLASSICAL | VERIFIED | 1 | 404/199（真实 22 首 + 主创/演员）|
| 12-31 | 22:30 & 19:30 | 音乐剧《五味人生》 | NON_CLASSICAL | VERIFIED | 0 | — |
| 2027-01-01 | 19:30 | 贝音回响 马里奥·阿隆索·爱列钢琴音乐会 | CLASSICAL | VERIFIED | 1 | 321/80（24246 真实）|
| 2027-01-02/03 | 19:30/14:30 | 音乐剧明星新年音乐会 | NON_CLASSICAL | VERIFIED | 0 | — |
| 2027-01-10 | 19:30 | 维也纳皇家爱乐乐团新年音乐会 | None | NEEDS_CHECK | 0 | 标题级无法确认古典 → NEEDS_CHECK 如实 |

- `is_recommendable`（古典资格）= `VERIFIED × CLASSICAL`，**与 ticket 正交**；全事件 `ticket_status` 恒 **UNKNOWN**（per-scene `GetStrPriceInfoByTicketId` 本阶段仍空，未伪造 ON_SALE）。

---

## 3. 受控 REAL 运行（③）

- 运行：`python scripts/run_gzdjy.py --real --audit-dir ._m7_gzdjy_runtime_verify/real/audit --out .../events.db --today 2026-12-03`。全新隔离审计目录，不覆盖任何历史归档（`._m7_gzdjy_offline_*`、`._m7_gzdjy_real_20261202` 均未动）。
- 传输：环境 `HTTPS_PROXY=127.0.0.1:7890`；适配器沿用标准 `urllib.urlopen`（无内嵌代理/证书改动）。
- 低频探针：先 `fetch_discovery` 直连探测 → **0 programs / 0 concerts**；`_post_search(1)` 直调 → **page-1 rows=0**（端点可达、返回合法空 rows，非传输异常）。
- 结果：
  ```
  RUN_ID 4e8571b6b6d245daaa87bb7fba9a29f5  (REAL)
  EVENTS_RECORDED: 0
  REAL_MODE       : true  (# 0 programme-level failures recorded)
  REBUILD_STATUS=OK  runs_rebuilt=1  observations=0  events_projected=0
  ```
- NDJSON：`run_header` + `run_meta {outcome:"ok_zero", events_emitted:0, page_errors:0}` 完整；SQLite `crawl_runs` `outcome=ok_zero, audit_status=complete, query_eligible=1` = **State C**。
- **诚实性**：0 page_errors、0 REAL_FAIL，但真实目录**此刻为空**（比 12-02 的 1 项舞蹈更空），如实记 `ok_zero`，**绝不拿 fixture 冒充真实结果**。每节目 `try/except` 失败记录路径在位但未被触发（无音乐会节目）。
- 与离线 fixture 差异 = 实时目录随时间/发布变化（16→0 节目，9→0 事件），实时为准。

---

## 4. 隔离 M4 输入验证（④）

- 方式：不触碰 formal 指针/`M4_S3_RUNS`/`M4_S3_CURRENT`，用 `run_m4_s3_recommendations.py --input "gzdjy=REAL_RUNTIME=<离线审计 NDJSON>"` 在隔离输出目录 `._m7_gzdjy_runtime_verify/m4_input/gzdjy/` 消费 GZDJY 事件投影。
- 备注：live 目录为空 → 真实现场 M4 输入本就为空；此处用**离线事件集（fixtures 捕获的真实数据）**验证投影/推荐资格（逻辑与 real 同一代码路径）。
- manifest：
  ```
  rebuild: PASS   runs_rebuilt=1  observations=9  events_projected=9
  recommendable_rows: 3   run_id_conflicts: {}   cross_source_fid_groups: 0
  status_counts: {INCLUDED: 3}
  on_sale_subset_count: 0
  local_today: 2026-12-03
  ```
- 3 条可推荐投影（`m4_s3_recommendations.csv`，22 列契约：19 原列 + source_url/ticket_price/venue_hall）：

| date | 名称 | scope/status | rec | INCLUDED | ticket_saleable | 证据 |
|---|---|---|---|---|---|---|
| 2026-12-18 | 木管五重奏音乐会 | CLASSICAL/VERIFIED | 1 | ✅ | False | 标题级（无详情）|
| 2026-12-25 | 会员下午茶·原创歌剧《再别康桥》音乐会版 | CLASSICAL/VERIFIED | 1 | ✅ | False | **program 404 + performers 199（真实 22 首 + 主创/演员）** |
| 2027-01-01 | 贝音回响·爱列钢琴音乐会 | CLASSICAL/VERIFIED | 1 | ✅ | False | program 321 + performers 80 |

- **推荐资格**：3/3 满足 `VERIFIED × CLASSICAL`，被推荐过滤层判 **INCLUDED**（含窗内 12-18/12-25/01-01，窗口 today=2026-12-03+30 天）。
- **可行动性**：全 3 条 `ticket_status=UNKNOWN → ticket_saleable=False`，即**「可看（被推荐）但不可购（无 per-scene 买态证据）」**——与 M7_GZDJY_REAL_RUN_VERIFICATION 修正后的语义一致，未把 UNKNOWN 转换为 ON_SALE。
- 非古典（音乐剧×NON_CLASSICAL）与 NEEDS_CHECK（维也纳皇家爱乐）不入可推荐，无误入。

---

## 5. 与 12-02 首轮 REAL 报告的差异 / 本轮净增量

| 维度 | 12-02（M7_GZDJY_REAL_RUN_VERIFICATION） | 12-03（本轮） |
|---|---|---|
| 实时目录 | 1 项（舞蹈）→ ok_zero | **0 项** → ok_zero（更空）|
| 离线详情 | 无 24244 详情 → program/performers 缺席 | **有 `detail_24244.html`** → 真实 22 首 + 主创/演员落库 |
| `_extract_programme` 锚点错位 | **未解决**（真实页曲目/演员拿不到）| **已闭环并实证**（24244 页 404/199 字符）|
| 隔离 M4 输入 | 未做 | **本轮新增**：3 INCLUDED，全 UNKNOWN 不可购，22 列契约全过 |
| formal 指针 | 未动 | 未动（仍 20261201-201121-900717）|

---

## 6. 是否具备进入下一次正式交付的条件

**暂不具备（同一临时阻塞，其余已就绪）**：
- **唯一阻塞（外部/数据侧，非代码）**：实时 `searchV5` 目录近空（今天 0 行；12-02 亦仅 1 项舞蹈）。正式交付若此刻发布，GZDJY 拿不到可 re-verify 的现场推荐（`ok_zero`），因此 GZDJY 对窗内推荐的贡献为 0。需在**实时目录非空时段**（含音乐会项目回归）复采后再评估正式发布。
- **语义已就绪**：届时若目录非空，离线已验证的 3 类（真实曲目单/主创、discovery-only 标题级、NEEDS_CHECK 保守）与全 UNKNOWN 票态（可看不可购）均已由隔离 M4 逐条确证。
- **代码侧无未决项**：Runtime 三态终止、详情提取、M4 消费契约、身份稳定（9/9 唯一）全部 PASS。

**边界遵守**：未改 Frozen Core / CITY_TZ / normalize / classifier / 推荐规则 / 其他源 Adapter / `current_run.json`；未发布正式交付；未覆盖历史归档；未编辑 Notion；未降低判断标准；未用 fixture 冒充真实结果；UNKNOWN 票态保持真实，未转换。
