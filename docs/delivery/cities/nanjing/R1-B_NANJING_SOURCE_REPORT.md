# R1-B 南京来源建设 — 实施报告

Date: 2026-12-09
执行：DP（南京单源最小建设）。约束遵守：不启用武汉；不改 Wu cities 白名单；不逆向破解票态/签名接口；不自动跨源合并；不运行正式采集/重建/发布；不切换 current_run；不移动/删除/覆盖正式数据；不提交 Git / push / Notion。

---

## 0. 结论（先看这里）

1. **前置配置已完成（owner 批准）**：`CITY_TZ += "南京":"Asia/Shanghai"`；`_CITY_CANONICAL += "南京市":"南京"`；+3 针对性测试。全量 **1776 pass / 3 skip**（原 1766 → +10 njsjy + 3 city）。
2. **南京第一方来源已实现 `njsjy`（江苏大剧院）**：官方身份 VERIFIED、发现层 `newOperasDetail`（unauth）真实可达、契约与分页稳定、live/离线均出 15 场。
3. **⚠️ 关键诚实结论**：该源**当前产出 0 条推荐行**。根因 = 发现层仅项目级，**无逐场 wall-clock `start_time`**（场次时间在麦座白标/签名 HostChannel API，任务明确不逆向）→ 每事件 `start_time=None` → `validate()` 判 `NEEDS_CHECK` → `is_recommendable()==False`。
4. **交付判定**：`njsjy` 作为**发现层/项目线索证据**实现并测试通过，但**未进入任何正式交付 input、不得标 ACTIVE**。是否推进"正式交付推荐"取决于是否存在"非逆向可读的逐场时间源"（目前无）——**留待 owner 决策，本轮不正式 deliver**。

---

## 1. 前置配置（Task #11，已完成）

| 文件 | 改动 |
|---|---|
| `chordins_core/pipeline/recommendation_filter.py` | `CITY_TZ += {"南京":"Asia/Shanghai"}` |
| `chordins_core/pipeline/normalize.py` | `_CITY_CANONICAL += {"南京市":"南京"}` |
| `tests/test_m4_s3_recommendation_filter.py` | +3（南京 INCLUDED/OUTSIDE/local_today） |
| `tests/test_dedup_d1_boundary.py` | +2（南京市==南京、is_probable_duplicate 南京市/南京） |

验证：南京在窗口内 `classify -> INCLUDED`；`local_today("南京")` 不再抛错；`normalize_city("南京市")==normalize_city("南京")`。武汉未启用，Wu cities 白名单未改。

---

## 2. 南京来源调研（真实验证，非重复全国审查）

### 2.1 来源选择与身份核验
- **首选：江苏大剧院 jsartcentre.org**（省属旗舰，音乐厅 15 个在售项目），符合 R1-A 储备表 READY_WITH_CONCERNS。
- 官方身份：`www.jsartcentre.org` / `wap.jsartcentre.org` title=江苏大剧院（VERIFIED）；`crmprod.jsartcentre.org:86`（damaiapi 后端）真实可达。

### 2.2 发现层契约（已实测）
`POST crmprod.jsartcentre.org:86/damaiapi/guide/newOperasDetail`（form-urlencoded `pageNum&pageSize`）→ PageHelper JSON：
- 字段：`project_id / project_name / location(厅) / project_start_date / project_end_date / min_price_fen / max_price_fen / play_time(分钟) / project_img_url`。
- 真实 total=37 项目，分页稳定（4 页取全）。
- `getAllClasses` 返回分类表（62070=音乐会 等）——但 `type` 参数在 detail 端不生效（返回 total:0），故用**音乐厅 location 预筛 + frozen 分类器**为权威。
- 逐场票态/票价 deep 层：在外链麦座 `jscpa.maitix.com` + 签名 HostChannel API → **不逆向**。
- 官网为纯 SPA、无服务端渲染 per-project 详情 URL（任意非 hash 路径 404）→ 无法诚实构造逐项目 source_url，取官网首页。

### 2.3 古典过滤（frozen 分类器为权威，adapter 不自判）
15 个音乐厅项目的 music_scope 实测：
- **CLASSICAL**：谭利华/谭小棠+江苏交响（贝多芬）、雅布隆斯基（不止肖邦）、孔嘉宁（乐圣的棱镜）、黄滨/史博阳（弦键芳华）、巴赫英国组曲、莫扎特之夜跨年 等 → 真实可推荐候选（若补齐 start_time）。
- **MIXED**：青岛流行合唱（含"流行"）。
- **None**：越剧团、龚琳娜琴歌、英伦瑰宝/海梅·马丁、苏韵华章 等 → NEEDS_CHECK-scope，不造假。

### 2.4 逐场时间缺口（决定推荐性的唯一硬门）
`newOperasDetail` 仅给 `play_time`（节目时长分钟），**无墙钟开演时间**。场次时间（几点演出）需麦座/签名 API —— 任务禁止逆向。→ **njsjy 每事件 start_time=None** → 恒 NEEDS_CHECK，0 推荐行。这与 R1-A 报告第 3 项"票态需逆向可能恒 NEEDS_CHECK"一致，但此处更根本：**不是票态，而是连 start_time 都无法从 unauth 层拿到**。

---

## 3. 最小 Adapter（已实现）

### 3.1 文件
| 文件 | 说明 |
|---|---|
| `chordins_core/sources/njsjy.py` | Adapter：discover(newOperasDetail 分页) → 音乐厅预筛 + 单日守卫 → build_event(南京) → d_classifier 权威。ticket=UNKNOWN、start_time=None、price=分→元区间、source_url=官网首页。 |
| `chordins_core/fixtures/njsjy/newOperasDetail.json` | 真实 37 项目离线 fixture（live 捕获）。 |
| `scripts/run_njsjy.py` | Runner：offline/--real 两态，audit_log → NDJSON → sqlite_store.rebuild。 |
| `tests/test_njsjy_adapter.py` | 10 测试（发现层/预筛/单日守卫/ticket 诚实/NEEDS_CHECK 不推荐/city 门/event_id 稳定）。 |
| `SOURCE_TRUST_MATRIX.md` | 登记 njsjy（实现·未交付）。 |

### 3.2 关键诚实约束
- `ticket_status` 恒 `UNKNOWN`（不逆向、不伪造 ON_SALE）。
- `start_time` 恒 `None`（unauth 层无墙钟；不逆向会话 API）。
- 事件 `validate()` → `NEEDS_CHECK`；`is_recommendable()==False`。
- multi-day / 非音乐厅项目不伪造 event_date（跨日守卫）。
- Adapter 不自判 CLASSICAL，frozen 分类器决定 music_scope。

### 3.3 验证
- 离线（fixture）：EVENTS_RECORDED=15，REBUILD OK。
- 真实（--real，live 端点）：EVENTS_RECORDED=15，REBUILD OK。
- 全量测试：**1776 pass / 3 skip**（无回归）。

---

## 4. 阻塞项与 owner 决策（不自动推进）

### 4.1 当前阻塞
- **唯一推荐前置缺口 = 逐场 `start_time`**。来源=麦座白标/签名 HostChannel API，需逆向（**任务明确禁止**）或官网补暴露场次 JSON（当前未暴露）。
- 因此 `njsjy` 现阶段**只作为发现层/项目线索证据**，不进推荐投影。

### 4.2 供 owner 选择的推进路径（本轮均不执行）
1. **仅保留发现层证据**（现状）：`njsjy` 实现+测试挂账，不进入任何正式交付 input。零推荐贡献，低维护成本。
2. **若未来出现非逆向可读的场次时间 JSON**：可在 adapter 内加一字段解析，Event 补齐 start_time → 达 VERIFIED+CLASSICAL → 入推荐。届时需重新真实核验并正式交付。
3. **若产品立项允许逆向麦座/HostChannel**（超出本任务"不逆向"边界）：另立项评估，本报告不越权。

### 4.3 明确不做的
- 不启用武汉（R1 明确未批）。
- 不改 Wu Promotion cities 白名单。
- 不建通用城市框架。
- 不把 NEEDS_CHECK 事件伪装成 VERIFIED / 不伪造票态 / 不逆向会话 API。
- 不向 `M4_S3_RUNS` 写入任何 njsjy NDJSON / 不改 current_run / 不发布。

---

## 5. 边界遵守确认
- [x] 仅改 owner 批准的 CITY_TZ / _CITY_CANONICAL；未改 Frozen Core / M4 推荐逻辑结构 / 正式 schema。
- [x] 未改 Wu 白名单；未启用武汉。
- [x] 未逆向麦座/签名票务 API；未伪造票态/start_time。
- [x] 未运行正式采集/重建/发布；未写入正式归档；未切 current_run（仍 `20261209-024558-808520`）；未动正式/历史数据。
- [x] 未新增通用城市框架；未跨源合并。
- [x] 未提交 Git / push / Notion。

---

## 6. 交付物清单
1. 前置配置：`CITY_TZ`/`_CITY_CANONICAL` + 测试（Task #11）。
2. Adapter：`sources/njsjy.py` + `fixtures/njsjy/` + `scripts/run_njsjy.py` + `tests/test_njsjy_adapter.py`（10 测试）。
3. 登记：`SOURCE_TRUST_MATRIX.md`（njsjy：实现·未交付·0 推荐行）。
4. 本报告：`R1-B_NANJING_SOURCE_REPORT.md`。
5. 全量测试基线：**1776 pass / 3 skip**。

---

## 7. 后续进展（2026-12-19，DP）

> 本报告历史结论（2026-12-09：njsjy 0 推荐、未正式交付、不切指针）当时成立。经后续 Owner
> 决策，南京已在 2026-12-19 正式进入生产推荐链，历史结论随下列进展更新（不改写上方历史正文）。

### 7.1 M7-P1-A-R（2026-12-19）：推荐阻塞定位与源特定最小修正
- **根因**：Frozen `validate.REQUIRED_FOR_VERIFIED` 把 `start_time` 当硬门；NJSJY `start_time`
  仅存在于签名门禁接口（非逆向不可得）→ 全 NEEDS_CHECK / 0 推荐——把「字段未完善」误当「真实性未确认」。
- **最小修正（仅非 Frozen、仅 NJSJY）**：`sources/njsjy.py` 新增 `_confirm_verified()`。对
  date/city/venue/name 全真且 scope∈ALL 的单日音乐厅场次置 VERIFIED（镜像 REQUIRED_FOR_VERIFIED
  减 start_time）；start_time/program/performers/ticket 恒保留 None/UNKNOWN，不伪造、不升级，
  MIXED 与 None-scope 不自动 CLASSICAL。**未触碰任何 Frozen Core / 全局契约**。
- **隔离验证**：16 场 → 修正后 9 可推荐（3 INCLUDED + 6 OUTSIDE_WINDOW），其他城市零回归。
- 报告：`docs/verification/M7_P1A_R_NJSJY_REAL_RUN_BLOCKER_FIX_20261219.md`。

### 7.2 正式 M4 集成与生产发布（2026-12-19，本文件补记）
- Owner 已授权正式发布；`delivery 20261219-232234-462537` 已生成，`current_run` 已切换。
- 南京 9 条 recommendable（3 INCLUDED + 6 OUTSIDE_WINDOW），全 CLASSICAL+VERIFIED+UNKNOWN；
  其他城市零回归。
- **详细发布报告**：`docs/delivery/cities/nanjing/M7_NJSJY_FORMAL_PUBLISH_20261219.md`。
- 至此 R1-B「0 推荐行 / 未正式交付」的历史状态已转变为**已正式接入生产推荐链**。
