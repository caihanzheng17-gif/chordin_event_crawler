# R2 — 香港 HK Phil 来源接入与候选交付实施报告

- **日期**：2026-12-10
- **性质**：香港地区首个高价值古典来源（香港管弦乐团 HK Phil）真实接入 + 真实采集 + 候选 M4 交付核验
- **原则**：先发现后完善；先确认真实具体场次再进入事件推荐；不修改 Frozen Core / M4 推荐逻辑 / 正式 DB schema；候选交付与正式发布分离——**本轮只完成候选交付，正式发布等待 Owner 验收授权**
- **约束**：不 Git commit/push、不更新 Notion、不自动切换 `current_run.json`

---

## 0. 总体结论（一句话）

**HK Phil（`hkphil.org`）官方简体版 `/sc/concert` 接入成功：真实采集 56 个香港具体场次（CLASSICAL+VERIFIED=42，recommendable），候选 M4 构建 PASS，香港新增 5 个窗内 INCLUDED 场次，原北京/上海/深圳/广州/天津五城推荐零变化无异常。**

---

## 1. 实际修改文件及修改目的

| 文件 | 类型 | 修改目的 |
|---|---|---|
| `chordins_core/pipeline/recommendation_filter.py` | 修改 | `CITY_TZ` 加 `"香港": "Asia/Hong_Kong"`（R2 owner 授权；香港为 UTC+8，用正确的 IANA 区，非 Asia/Shanghai） |
| `chordins_core/pipeline/normalize.py` | 修改 | `_CITY_CANONICAL` 加 `香港/香港特别行政区` 自洽归一 + `"Hong Kong": "香港"`（英文变体防从英文内容提取城市） |
| `chordins_core/sources/hkphil.py` | 新增 | HK Phil 官方来源 Adapter（详见 §3） |
| `scripts/run_hkphil.py` | 新增 | HK Phil Runner（离线 fixture + 真实采集，复用 audit_log / sqlite_store 主链） |
| `tests/test_hkphil_adapter.py` | 新增 | 17 个 fixture 测试（详见 §4） |
| `chordins_core/fixtures/hkphil/concert_list_sc.html` | 新增 | 真实简体版列表页 fixture（现场捕获 2026-12-10，490KB） |
| `chordins_core/fixtures/hkphil/concert_list_en.html` | 新增 | 英文版列表页 fixture（对照，证明解析面选择） |

**未修改**：Frozen Core、`classify.py`、`validate.py`、`recommend.py`、`dedup.py`、`build_event.py`、M4 推荐逻辑 `run_m4_s3_recommendations.py`、正式 DB schema、`current_run.json`。

只做了 owner 已授权的香港城市/时区配置（Task 三），未扩展成通用城市框架。

---

## 2. 城市及时区配置变更

`recommendation_filter.py`：
```python
CITY_TZ = {
    "深圳": "Asia/Shanghai", "广州": "Asia/Shanghai", "上海": "Asia/Shanghai",
    "北京": "Asia/Shanghai",
    "南京": "Asia/Shanghai",   # R1
    "天津": "Asia/Shanghai",   # R1-E
    "香港": "Asia/Hong_Kong",  # R2 (2026-12-10, owner 决策) — UTC+8 独立 IANA 区
}
```

`normalize.py` `_CITY_CANONICAL` 追加：
```python
"香港": "香港",          # R2 — dedup/fingerprint 自洽
"Hong Kong": "香港",     # R2 — HK Phil 源可能surface英文城市token
"香港特别行政区": "香港",   # R2 — 官方全称变体
```

验证：
- `local_today("香港") = 2026-12-10`（`Asia/Hong_Kong` 正常，UTC+8 无 DST，与内地同日）
- `normalize_city("Hong Kong") == "香港"`、`normalize_city("香港特别行政区") == "香港"`
- 推荐层 `classify` 因香港在 `CITY_TZ`，香港场次不再落入"未知城市 → NEEDS_REVIEW"

---

## 3. Adapter 与 Runner 实现说明

### 3.1 解析面选择（关键决策）
HK Phil 官方站点有四个语言/子站 edition，预检已证：
- `/`（en）、`/tc`（繁中）：节目/表演者/标题为**英文或繁中** → Frozen 简体中文关键字分类器映射为 None（undetermined）→ 事件落 `NEEDS_CHECK`，永不 recommendable（与既往 Verbier 英文边界一致）
- **`/sc`（简体中文）**：节目/表演者/标题为**内容等价的简体中文**（贝多芬×18、交响曲×32、协奏曲×31…），Frozen 分类器可直接识别命中 CLASSICAL

**选择 `/sc` 不是改分类器、不是绕过分类机制**——是供给 Frozen 分类器它在官方简体页面上本来就能识别的真实中文文本。Adapter 仍**只调用未改的 `build_event`/`classify`/`validate`/`make_event_id`**。

### 3.2 城市判定（仅从场馆出发）
列表页混合了香港场次、大陆巡演（广州/深圳/北京/成都/东莞/上海）和欧洲巡演（德国/奥地利/西班牙/芬兰）。且**slug 不可靠**（`shanghai-pre-tour`/`chengdu-pre-tour` 的真实场馆是香港文化中心）。因此：

- **只保留场馆含香港正面信号的场次**（`香港/大馆/中环/屯门/荃湾/西九/…`，共 10 个香港场馆）
- **非香港场馆 → 直接丢弃**（不误标香港，不猜城市）
- 验证：66 块中保留 50 个香港卡，丢弃 16 个非香港（大陆 5 + 欧洲 11），零误判

### 3.3 逐场 Session 拆分
- 每卡日期块用 `<br>` 拆成多行，每行 `2026年12月18日（星期五）7:30pm` → 一个 Session
- 12h am/pm → 24h（`5:00pm → 17:00`）
- 一 Session = 一 Event（50 卡 → 83 事件，多场次正确拆分）
- `year_hint` 取自日期；`raw_date_text` 用 `YYYY-MM-DD HH:MM` 交 Frozen `build_event` 解析

### 3.4 字段映射（honesty）
| 页面字段 | Event 字段 | 说明 |
|---|---|---|
| 标题（简体） | `event_name` | 去 HTML（含 `<br>`） |
| 日期/时间 | `event_date` + `start_time` | 香港本地墙钟，12h→24h |
| 场馆 | `venue` + `venue_hall` | `香港文化中心音乐厅` → 经 Frozen `split_venue` 拆为 `香港文化中心`+`音乐厅` |
| 票价（HKD） | `ticket_price` | 原样保留 `$780 $600 $420`；免费场保留"免费入场…"文本 |
| 表演者 | `performers` | 艺术家名+角色（指挥/钢琴/女中音…）拼接 |
| 节目单 | `program` | 作曲者+曲目多段拼接 |
| 票态 | `ticket_status` | **列表页无售票/售罄/开售token → 恒 `UNKNOWN`**（不虚构） |
| 详情链接 | `source_url` | `/sc/concert/{slug}` 稳定 Gatsby 路由 |
| 城市 | `city` | 恒 `"香港"`（仅香港场馆入场） |

### 3.5 Runner
`run_hkphil.py` 复用 `run_tjyy8.py` 的三态终止 + 审计链路：
`discover → 每卡逐 Session 建 Event → past-date gate(保今日+未来) → audit_log.start/append/finish → sqlite_store.rebuild`
- `--real`：真抓实 `https://www.hkphil.org/sc/concert`
- 默认离线：注入 `fixtures/hkphil/concert_list_sc.html`
- **past-date gate 在 Runner**（历史页可达但仍不进入候选处理），30 天产品窗口由下游 Frozen 推荐过滤器处理，不在此重复实现

---

## 4. Fixtures 和测试结果

**Fixtures**：`chordins_core/fixtures/hkphil/concert_list_sc.html`（真实简体版，2026-12-10 现场捕获，490KB）+ `concert_list_en.html`（英文对照）。

**测试** `tests/test_hkphil_adapter.py`（17 个，全 fixture 无网络）覆盖：
1. 城市门（city 仅从 venue 判定；大陆/欧洲巡演丢弃，无误标）
2. 多场次拆分（胡桃夹子 12/18 19:30 + 12/19 17:00 拆成两个独立 Event）
3. 12h→24h 边界转换
4. 日期/时间/场馆/hall 正确构建（`香港文化中心`+`音乐厅`）
5. 票价原样（HKD/免费文本）
6. 票态恒 UNKNOWN
7. source_url 稳定详情路由
8. 香港在 CITY_TZ → 推荐层不落"未知城市"；CLASSICAL+VERIFIED → recommendable
9. event_id 稳定（同 session 两次构建一致）
10. **Frozen 分类器权威**：标准译名（莫扎特协奏曲/海顿交响曲）→ CLASSICAL；非标译名（浦罗哥菲夫/拉赫曼尼诺夫全场）→ None → NEEDS_CHECK → 不 recommendable（不被 adapter 强制 CLASSICAL）
11. 空页/畸形块/缺失字段不崩溃
12. Runner past-date gate
13. Runner 离线端到端 smoke（audit NDJSON + SQLite rebuild）

**结果**：`17 passed`。相关回归全量并集 **89 passed（6 个直接相关测试文件）**，城市/时区改动未破坏基线。完整命令：

```
pytest tests/test_hkphil_adapter.py tests/test_m4_s3_recommendation_filter.py \
       tests/test_dedup_d1_boundary.py tests/test_tjyy8_adapter.py \
       tests/test_recommend.py tests/test_dedup.py
```

> 口径说明：此前分别出现的 **73**（4 文件：`hkphil + filter + dedup_d1 + tjyy8`）与 **58**（3 文件：`hkphil + filter + recommend`）是两个存在交集（交集 = `hkphil` + `filter`，共 44 项）的子集统计；最终以 6 文件并集 **89 passed** 为准（每个测试恰好执行一次）。hk_adapter 单文件为 `17 passed`，含于上述 89 之内。

---

## 5. 真实采集统计

`run_hkphil.py --real --today 2026-12-10`（真实 GET `https://www.hkphil.org/sc/concert`）：

| 指标 | 值 |
|---|---|
| RUN_ID | `ca3857f9d6f74991ab245703341ab14b` |
| 页面解析事件块（HK 卡） | 50 卡 |
| 原始 Session（含历史场次） | 83 |
| past-date gate 后保留（EVENTS_RECORDED） | **56** |
| 城市分布 | 全部 `香港`（零误标） |
| music_scope 分布 | CLASSICAL 42 / None 10 / MIXED 4 |
| data_status 分布 | VERIFIED 46 / NEEDS_CHECK 10 |
| recommendable（CLASSICAL+VERIFIED） | **42** |
| ticket_status | 全部 UNKNOWN（列表页无票态token，如实） |
| 场馆 | 香港文化中心40/屯门大会堂5/港大3/港科大2/大馆2/文化中心大剧院2/香港大会堂2 |
| 日期范围 | 2026-12-17 → 2027-07-03 |
| source_url 缺失 | 0（recommendable 全覆盖） |

**City 判定核验**：56 场全部 `香港`，无广州/深圳/北京/成都/东莞/欧洲场误标。

---

## 6. 具体 Session 与分类结果

真实采集 56 个具体 Session（每场一 Event）。其中 **recommendable 42** 场（CLASSICAL+VERIFIED）。说明：
- **Not recommendable 14**（None 10：整场节目用非标译名或无信号，如"浦罗哥菲夫/拉赫曼尼诺夫"变体；加 MIXED 4）——如实保留，不冒充 Event 推荐，与 Frozen 分类器一致。
- 窗内（30 天，2026-12-10 → 2027-01-09）**INCLUDED 5 场**，完整清单（见候选 CSV）：

| 日期 | 时间 | 场馆 | 演出 | 票价(HKD) |
|---|---|---|---|---|
| 2026-12-18 | 19:30 | 香港文化中心音乐厅 | 中国联通荣誉呈献：钦米尼亚尼卓夫的胡桃夹子 | $680 $540 $400 $260 |
| 2026-12-19 | 17:00 | 香港文化中心音乐厅 | 同上（第二场） | $680 $540 $400 $260 |
| 2026-12-22 | 19:30 | 香港文化中心音乐厅 | 中国工商银行（亚洲）荣誉呈献：节庆华彩：张贝芝的梦幻圣诞乐章 | $680 $540 $400 $260 |
| 2026-12-23 | 19:30 | 香港文化中心音乐厅 | 同上（第二场） | $680 $540 $400 $260 |
| 2027-01-06 | 19:30 | 香港文化中心音乐厅 | 太古轻松乐聚系列：杜博斯与魔幻的莱格管风琴 | $520 $420 $320 $220 |

其余 37 场 recommendable 均在 30 天窗口外（`OUTSIDE_WINDOW`，2027-01 之后），属正常窗口过滤。

---

## 7. 候选 M4 构建结果

**交付目录**：`.r2_hk_candidate_m4_20261210/`
- `inputs/`：17 个 NDJSON（16 个正式基线输入副本 + `hkphil-ca3857f9….ndjson` 真实采集）
- `m4_s3_manifest.json`：构建结果
- `m4_s3_recommendations.csv`：候选推荐（204 行 recommendable 富化）

**构建（`run_m4_s3_recommendations.py`，`today=rf.local_today("香港")=2026-12-10`）**：

| 指标 | 正式基线(20261209) | 候选（+hkphil） | 增量 |
|---|---|---|---|
| run_id 冲突 | — | **无** | — |
| rebuild | PASS | **PASS** | — |
| observations | 753 | **809** | +56（hkphil） |
| recommendable_rows | 162 | **204** | +42（hkphil） |
| INCLUDED | 66* | **71** | **+5（全香港）** |
| on_sale | 30 | **30** | 0（香港票态 UNKNOWN） |
| OUTSIDE_WINDOW | 100 | 133 | +33（香港2027窗外场次） |

\* 正式 manifest 记录 INCLUDED=62 是按生成日 `local_today=2026-12-09` 窗口；用同 today（2026-12-10）重跑 16 源基线为 INCLUDED=66（窗口自然滑动+4），与候选严格可比。

**render**：候选推荐 CSV 直接可读/可渲染，香港行含 `source_url/ticket_price/venue_hall` 可行动字段。

---

## 8. 相对正式基线的增量

> **对比口径**：本节五城 INCLUDED 统计（北京 20 / 上海 14 / 深圳 14 / 广州 13 / 天津 5）采用**同日对比口径**——16 源基线以 `today=2026-12-10` 重跑后与 17 源候选（同 `today=2026-12-10`）逐条比较。正式基线（`20261209-225954-000948`）生成时采用 `today=2026-12-09`，其 INCLUDED 组合（如深圳=8 / 北京=21 / 上海=15）与本节数字的差异完全来自 30 天推荐窗口自然滑动一天（今日由 12-09 进到 12-10）；**16 源基线单独以 `today=2026-12-10` 重跑同样出现该窗口变化（深圳 8→14）**，故该差异**与 HK Phil 接入无关**。同日口径下：五城 recommendable 仍为 **162=162，removed=0，added=0**。

- **净增量是纯新增、零回退**：北京 20 / 上海 14 / 深圳 14 / 广州 13 / 天津 5 的 INCLUDED **与同日基线逐条一致，base 中无一行被移除（removed=0）**；新增 5 行全部为香港，非香港新增=0。
- **跨源无异常**：`cross_source_fid_groups=8` 全部为既有源间正常关联（gso×xinghai、SHOAC×meet-in-shanghai）；**hkphil 的 42 个 event_id 与任何现有源零重叠**（全新城市+新场馆），无异常跨源合并/F-id 碰撞。
- `run_id_conflicts` 为空（hkphil run 与 16 基线 run 无冲突）。

---

## 9. 香港时区、票价、场馆和跨源关联核验

- **时区**：`CITY_TZ["香港"]="Asia/Hong_Kong"`，`local_today("香港")=2026-12-10`；场次时间为香港本地墙钟（`7:30pm→19:30`、`5:00pm→17:00` 正确转换），UTC+8 无 DST 与内地同日，无时区偏移（currect 语义独立于 Asia/Shanghai 配置）。
- **票价**：HKD 档位原样保留（`$680 $540…`）；免费场保留"免费入场，需预先登记"文本；缺失→空，不虚构。
- **场馆**：50 场内全部为香港场馆，Frozen `split_venue` 正确拆分（`香港文化中心`+`音乐厅`/`大剧院`、`香港大会堂`+`音乐厅`、屯门/荃湾大会堂、港大/港科大、大馆、西九）。
- **跨源**：见 §8——hkphil 零跨源重叠，不触发任何错误合并或 F-id 碰撞。

---

## 10. 未解决问题及后续建议

1. **票态缺失**：列表页无售票/售罄 token，香港场 `ticket_status` 恒 `UNKNOWN`，故 `on_sale` 0 增量（但 INCLUDED 5 场仍以"票务未知"进主列表）。后续可评估 HK Phil 详情页 SPA 或 URBTIX 票务旁路是否值得反向（**当前不逆向鉴权/不绕过访问控制**）。
2. **分类边界（英文/非标译名）**：HK Phil 官方简体版自身使用非标译名（浦罗哥菲夫/拉赫曼尼诺夫/钦米尼亚尼卓夫/杜博斯），凡整场节目都是非标译名 → Frozen 分类器 None → NEEDS_CHECK（14 场）。这是如实结果，**不改分类器**；后续如 owner 扩词表，需走 Frozen 变更流程，不在本任务范围。
3. **补充源未做**：香港小交响 hksl / 香港艺术节 / LCSD 本环境不可达（000），保留既往 DISCOVERY_ONLY/DEFER 状态，未虚构。
4. **语言面固化**：Adapter 依赖 `/sc` 简体面；若 HK Phil 未来移除 `/sc`，需重新评估（当前该面稳定、SSR、无 anti-bot）。

**未解决但非阻塞**：以上均不阻塞"真实具体场次进入候选链路"的完成标准。

---

## 11. `current_run` 状态

**`M4_S3_CURRENT/current_run.json` 保持不变**，仍指向正式交付 `20261209-225954-000948`（天津 R1-T1 基线）。候选交付位于 `.r2_hk_candidate_m4_20261210/`（独立目录），**未切换**。正式发布等待 Owner 验收和授权。

---

## 12. 交付物清单

- 代码：`chordins_core/sources/hkphil.py`、`scripts/run_hkphil.py`、`tests/test_hkphil_adapter.py`
- 配置：`recommendation_filter.py`(CITY_TZ+香港)、`normalize.py`(_CITY_CANONICAL+香港)
- Fixtures：`chordins_core/fixtures/hkphil/concert_list_sc.html`、`concert_list_en.html`
- 候选交付：`.r2_hk_candidate_m4_20261210/{inputs, m4_s3_manifest.json, m4_s3_recommendations.csv}`
- 真实采集证据：`.r2_hk_precheck/run_real/audit/hkphil-ca3857f9….ndjson`
- 对照：`.r2_hk_precheck/compare_base/`、`.r2_hk_precheck/compare_cand/`

**本轮未执行**：Git commit/push、Notion 更新、`current_run` 切换、正式发布。
