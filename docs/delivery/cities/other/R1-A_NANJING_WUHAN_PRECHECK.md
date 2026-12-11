# R1-A 南京、武汉接入前置条件确认 — 只读检查与方案设计

Date: 2026-12-09
执行：DP 只读检查（未改任何代码）。约束遵守：不修改 Frozen Core / M4 推荐逻辑 / 正式 schema；不自动跨源合并；不运行正式采集/重建/发布；不切换 current_run；不移动/删除/覆盖正式数据；不提交 Git / push / Notion。

---

## 0. 结论速览

| 问题 | 结论 |
|---|---|
| 1. 南京/武汉当前是否满足工程前置？ | **不满足推荐读路径**：`CITY_TZ` 未含南京/武汉 → 事件一旦投影即被判 `NEEDS_REVIEW(未知城市)`，永远进不了 INCLUDED。工程(DB/指纹/时区)层面无硬阻塞，但**推荐闸门**是硬门槛。 |
| 2. CITY_TZ / _CITY_CANONICAL 是否需要扩展？ | **是（均需，1 行 + 1~2 行）**：CITY_TZ 加 `"南京":"Asia/Shanghai"` + `"武汉":"Asia/Shanghai"`；_CITY_CANONICAL 加 `"南京市":"南京"` / `"武汉市":"武汉"`（对称支护，防 江苏大剧院/琴台 源若产 "南京市/武汉市" 时与裸名指纹/dedup 分叉）。 |
| 3. 除城市配置外实际阻塞项？ | 来源侧：南京江苏大剧院逐场票态需麦座 iframe/签名 API 逆向（可能恒 NEEDS_CHECK）；武汉琴台需 `/platform-backend` 渠道鉴权参数逆向（一次性）。另有一处**触发点偏移**：Wu 全国项目线索的 Event 创建白名单 `cities=("上海","广州","深圳","北京")`（wu_project_lead/wu_promotion）——若要让南京/武汉国家巡演停靠也走项目线索→Event，需 owner 决定是否扩该白名单（与 CITY_TZ 联动考量）。 |
| 4. 最小补丁涉及哪些文件/改动？ | 见 §3（仅 2 个数据文件 + 测试）。 |
| 5. 需要哪些针对性测试？ | 见 §4。 |
| 6. 是否触及 Frozen Core/M4/正式数据/推荐规则？ | **未触及本质逻辑**：仅扩展两个数据常量表（CITY_TZ / _CITY_CANONICAL），二者本身即"可扩展的 owner 决策表"，非 Frozen 逻辑；M4 推荐规则 `is_recommendable=VERIFIED+CLASSICAL`、`classify` 结构、event_id 指纹、DB schema **全部不动**。 |
| 7. 南京/武汉能否分别独立启用？ | **可以**。各自只需在两张表各加一行；互不依赖。武汉仅 `Asia/Shanghai`（时间上加武汉一组即可）；南京同理。可先南京后武汉或反之。 |

---

## 1. 检查范围与关键链路（只读核对）

### 1.1 `CITY_TZ`（recommendation_filter.py:50-55）
```python
CITY_TZ: dict[str, str] = {
    "深圳": "Asia/Shanghai",
    "广州": "Asia/Shanghai",
    "上海": "Asia/Shanghai",
    "北京": "Asia/Shanghai",
}
```
两处消费（同一闸门，一致）：
- `classify(event, today)`（recommendation_filter.py:213）：`if city not in CITY_TZ -> NEEDS_REVIEW "未知城市"`。
- `local_today(city)`（recommendation_filter.py:132）：未知城市抛 `ValueError`（用于发布/投影的全局"今天"）。

### 1.2 `_CITY_CANONICAL`（normalize.py:57-62）
```python
_CITY_CANONICAL = {"上海市":"上海","北京市":"北京","广州市":"广州","深圳市":"深圳"}
```
消费点（`normalize_city`，normalize.py:65）：
- `make_event_id`（dedup.py:52）：市后缀与裸名指纹必须一致（P1.1/D1）。未知城市**透传不变**（test_dedup_d1_boundary:108 断言 `杭州市` 原样返回）。
- `is_probable_duplicate`（dedup.py:165）、`bridge_candidate.py:168`：跨源城市比较先归一。

### 1.3 新增城市对链路的影响（逐层核对）
| 层 | 是否阻塞 | 原因 |
|---|---|---|
| Event 构建（adapter → build_event） | 不阻塞 | `build_event(candidate, city=...)` 直接把 city 字符串写入事件；无城市白名单校验（gzdjy.py:645 city="广州" 等为硬编码源侧）。 |
| 指纹/event_id（make_event_id） | 不阻塞 | `normalize_city` 对未映射透传；city 参与 F/P key，但新城市照常生成唯一 id。|
| SQLite 投影（sqlite_store） | 不阻塞 | events/observations 表 `city TEXT` 无 enum（见 sqlite_store.py:92/103）；索引 `idx_ev_recommend(city,...)` 无约束。|
| 推荐过滤（classify） | **阻塞** | `city not in CITY_TZ -> NEEDS_REVIEW(未知城市)`（recommendation_filter.py:213）。|
| 正式发布/读取/渲染（publish/read/render） | 不阻塞 | 发布侧 `local_today("深圳")` 为**单一全局 today**（publish_m4_s3_current.py:86、run_m4_s3_recommendations.py:188）；大陆城市同属 `Asia/Shanghai`，单一时钟对南京/武汉成立，无 DST 分叉。read/render 无城市白名单（render_m4_s3_current.py:476 仅展示 city 字段）。|
| Wu 全国项目线索（project lead） | **阻塞（触发点偏移）** | `build_events_from_article(..., cities=("上海","广州","深圳","北京"))`（tests/test_wu_project_lead.py:363 实证）——非主城停靠(南京/武汉)只保留在项目线索层(city_maturity)，**绝不**物化为 Event（"线索永不 Event"，M7 设计）。若要让南京/武汉的国家巡演停靠也走线索→Event，需 owner 决定是否把这两城加入该白名单（**与 CITY_TZ 联动**；此处不自动改）。|

**结论**：唯一**硬性推荐阻塞** = `classify()` 的 `CITY_TZ` 门（1.3 推荐过滤层）。其余层均无城市白名单/枚举约束。

---

## 2. 对照储备证据（南京/武汉来源前置条件）

来源：`NEXT_REGIONS_DOMESTIC_CITY_RESERVE_MAP.md` §3.2(南京)/§3.3(武汉)、`SOURCE_PORTFOLIO_AND_DEFER_AUDIT.md` §2.5。

| | 南京 | 武汉 |
|---|---|---|
| 最高价值来源 | 江苏大剧院 jsartcentre.org（省属旗舰） | 琴台音乐厅 + 大剧院（Poly，同一主体） |
| 储备接入状态 | READY_WITH_CONCERNS | READY_WITH_CONCERNS |
| 发现层 | unauth JSON `guide/newOperasDetail`（VERIFIED，可枚 36 在售） | `/platform-backend` JSON 数据层可独立采集（CMS/theater/字典 200 实测） |
| **来源侧实际阻塞项** | 逐场票态/票价在**外链麦座 iframe + HaoConnect 签名 API**（需逆向，可能恒 NEEDS_CHECK）；节目单非结构化 | **渠道鉴权/venue 作用域逆向**（`search-products` 报 code 1038"未查询到分销渠道"）；SPA 购票挂滑块须走 API 层 |
| 城市门槛 | CITY_TZ 未含南京 | CITY_TZ 未含武汉 |
| 时区 | Asia/Shanghai（大陆，无 DST） | Asia/Shanghai（大陆，无 DST） |

→ **工程前置（CITY_TZ/_CITY_CANONICAL）先行 + 来源侧各有 1 个 API 合约逆向**，两条是独立工作项：城市配置不通则来源建了也永远进不了推荐；来源逆向不做则即便扩城也拿不到逐场完整字段（尤其武汉票态）。

---

## 3. 最小补丁方案（待 owner 确认后实施，本任务不落地）

### 3.1 `chordins_core/pipeline/recommendation_filter.py`（CITY_TZ）
在表中追加（改 3 行 + 1 行注释解释 owner 决策）：
```python
"CITY_TZ: dict[str, str] = {
     "深圳": "Asia/Shanghai",
     "广州": "Asia/Shanghai",
     "上海": "Asia/Shanghai",
     "北京": "Asia/Shanghai",
+    "南京": "Asia/Shanghai",   # R1 Nanjing (2026-12-09, owner 决策)
+    "武汉": "Asia/Shanghai",   # R1 Wuhan  (2026-12-09, owner 决策)
}"
```
（大陆城市统一 Asia/Shanghai，无需新时区代码。）

### 3.2 `chordins_core/pipeline/normalize.py`（_CITY_CANONICAL）
防市后缀/裸名分叉（对称支护，对齐 D1/P1.1 设计）：
```python
+    "南京市": "南京",
+    "武汉市": "武汉",
```
（若拟接入的江苏大剧院/琴台源硬编码产裸名"南京/武汉"，则此组只为对称/未来防护，非当前必需；建议一并加，代价一行、收益防 dedup 分叉。）

### 3.3 可选（联动考量，不自动改）— Wu 项目线索 Event 白名单
`wu_project_lead.py` / `wu_promotion.py` 中 `cities=("上海","广州","深圳","北京")`。**默认不动**；仅当 owner 希望南京/武汉国家巡演停靠也"线索→Event"时方需扩；且必须 CITY_TZ 先扩（否则事件恒 NEEDS_REVIEW）。此属于 R1-B 及后续，非本 R1-A 城市配置补丁范围。

---

## 4. 针对性测试（建议，待实施补丁时新增/调整）

1. **test_m4_s3_recommendation_filter.py**：新增
   - `test_nanjing_city_included`：`classify(_event(city="南京", date=IN窗口内))` → INCLUDED（区别于既有 `test_unknown_city_needs_review`，其用"某地"不受影响）。
   - `test_wuhan_city_included`：同理 → INCLUDED。
   - `test_local_today_nanjing_wuhan`：`local_today("南京")` / `local_today("武汉")` 返回合法 date（不再 ValueError）。
2. **test_dedup_d1_boundary.py**：`assert normalize_city("南京市") == normalize_city("南京")`、`normalize_city("武汉市") == normalize_city("武汉")`（对齐既有一组 D1 断言；并确认 `杭州市` 仍透传，保持透传语义不因新增而破坏）。
3. **回归**：全量 `pytest tests/ -q` 应保持 1763 pasСтskipped（补丁只加数据行，不改逻辑；既有所有将南京/武汉当未知的断言均为"某地/杭州市"类占位，无一被破坏——已核实 tests/ 无 `city="南京"`/`city="武汉"` 硬断言）。
4.（R1-B 才需要）江苏大剧院/琴台 Adapter + fixture + 端到端测试——本任务不建。

---

## 5. 触及范围确认

- ✅ **不修改 Frozen Core / M4 推荐规则结构 / 正式 schema**：CITY_TZ、_CITY_CANONICAL 是**显式标注的 owner 扩展表**（recommendation_filter.py:48-49 注释 "Extending this table is an owner decision"），加行即 owner 决策本身，非逻辑改动。
- ✅ **不修改 classify()/is_recommendable/event_id 指纹/DB schema**。
- ✅ **不运行正式采集/重建/发布、不切换 current_run、不移动正式数据**。
- ✅ **不自动跨源合并**（南京/武汉间、或与真实现有源之间均不合并）。
- ✅ **不提交 Git / push / Notion**。
- ⚠️ 唯一需 owner 亲自拍板的两点：(a) 是否扩 CITY_TZ+_CITY_CANONICAL（本报告推荐"是"）；(b) 是否同步处理 Wu 项目线索白名单（本报告推荐"独立于 R1-A、默认不动，留 R1-B 再议"）。

---

## 6. 独立启用可行性

- **南京、武汉可分别独立启用**：各自在两张常量表加各自的 1 行即可；不共享额外状态。可先南京（江苏大剧院发现层最省）后武汉（需渠道逆向），或反之。
- 每城启用 = CITY_TZ 加 1 行 + _CITY_CANONICAL 加 1 行 + 2 个测试 —— 共约 3 个文件、4 处小改。**最小、无框架化**。

---

## 7. 交付说明

- 本文件为 R1-A 只读交付物（待 owner 确认 CITY_TZ/_CITY_CANONICAL 扩展 + 测试清单）。
- 未开始南京/武汉 Adapter 开发（属 R1-B，待确认后另启）。
- 当前真实交付指针、正式数据、测试基线（1763 pass / 3 skip）均未变动。
