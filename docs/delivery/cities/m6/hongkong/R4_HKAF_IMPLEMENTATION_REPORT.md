# R4 — 香港艺术节官方来源 Adapter 实施报告

- **日期**：2026-12-10
- **来源**：Hong Kong Arts Festival（香港艺术节，`hk.artsfestival.org`），SOURCENAME `hkaf`，run_hkaf@r4
- **性质**：候选交付（**未正式发布、未切换 current_run、未 Git commit/push**）
- **基线**：当前正式 `20261210-111400-007675`（R2 HK Phil，today=2026-12-10）；本候选在其上追加 hkaf，同 today 口径对比
- **一句话结论**：香港艺术节官方 Gatsby `page-data.json` 直连、无需逆向，本轮适配完成并验证——真实采集 **92 场**（全香港、全 UNKNOWN、时间语义 UTC→Asia/Hong_Kong 与官方锚一致），其中 **11 场 CLASSICAL（可推荐）** 全部落在 2027-02/03 当前窗口外（INCLUDED 0），故对现有正式数据**零回归、零冲突**，是标准「先发现、后完善」的远期覆盖源。

---

## 1. 官方页面与数据结构的实际证据

### 1.1 数据入口（真实读取，2026-12-10）
艺术节用 **Gatsby 静态站点**，程序数据以 **page-data JSON** 发布（无 JS 门槛、无 anti-bot、无分页）：

| 入口 | 请求 | 实测 |
|---|---|---|
| 节目列表索引 | `GET /page-data/en/programme/page-data.json` | **HTTP 200 / 232,411 B** |
| 单节目详情 | `GET /page-data/en/programme/{Permalink}/page-data.json` | **HTTP 200**（如 Bruce Liu：62,095 B） |
| 公开详情页（source_url） | `https://www.hk.artsfestival.org/en/programme/{Permalink}` | 200 |

- **列表 `pageContext.listingLdProgrammes`** 共 **45 个节目**，每项 `Permalink / MainBillEn|Tc|Sc / ShortTitleEn|Tc|Sc / Thumbnail / Weight`（**含简体 Sc 标题**，供 Frozen 简体分类器识别）。
- **详情 `templateData.translationData.en`** 为扁平（dotted）key 字典，含 `programme.programmeDetail.{Permalink}.` 下：
  - `PerformanceDetail.{N}.StartTime / EndTime / Title / Ticketed`（逐场次）
  - `PerformanceDetail.{N}.PerformanceVenue.{V}.Address`（场馆）
  - `PerformanceDetail.{N}.PerformancePrice.{M}.Price / PriceCategory / Zone`（票价层级）
  - 节目级 `Genre / TimeRemark / PriceRange / ProgramRepertoire.*.Name / ProgramCastAndProduction.*.Name / ProgramAboutContent.*.Content`
- **多场次**：`PerformanceDetail.{N}` 数组，N=0,1,2…（当前实测 A-Midsummer-Nights-Dream=3 场、京昆盛典=3 场、巴赫受难曲=2 场 → 逐一拆分为独立 Event；多数节目单场）。

### 1.2 结构稳定性
实时重读（与 R3 预检相隔数小时）列表 `listingLdProgrammes` 仍为 45、字段一致 → 结构稳定；详情字段在 10+ fixture 全一致。全网无登录、无鉴权、无分页参数。

---

## 2. 时间字段语义核实结论与依据

**结论：`StartTime/EndTime` 是真实 UTC 时间戳；Event 的日期/时间 = StartTime(UTC) + 8h（Asia/Hong_Kong，无夏令时）。**

### 判断依据（多节目交叉验证，非盲加 8）
| 节目 | `StartTime`（UTC） | Adapter 换算香港本地 | 官方展示锚 `TimeRemark`/`DateText` | 一致 |
|---|---|---|---|---|
| Bruce Liu / OSM | `2027-02-18 12:00:00+00:00` | `2027-02-18 20:00` | `18 Feb 20:00【Festival Opening】` | ✅ |
| Steven Isserlis 大提琴 | `2027-03-08 12:15:00+00:00` | `2027-03-08 20:15` | `08 Mar 20:15` | ✅ |
| 巴赫《圣马太受难曲》 | `2027-03-15 11:30:00+00:00` | `2027-03-15 19:30` | `15 Mar 19:30` | ✅ |

- 艺术节把 `StartTime` 存为真实 UTC（带 `+00:00`），前台用 `Asia/Hong_Kong`（UTC+8，香港无夏令时）渲染本地墙钟；`TimeRemark`/`DateText` 正是页面展示的本地时间锚。
- **关键反证排除「本地被误标 UTC」**：若 `12:00` 是香港本地被误标 UTC，页面应显示 `12:00`；但官方锚显示 `20:00`/`20:15`/`19:30`——恰为 `StartTime+8`。故必为真实 UTC。
- 跨天处理：`23:00Z → 次日 07:00`（datetime 运算自动进位）。
- 无法解析的时间 → 丢弃（不猜测、不生成错误场次）。测试 `test_utc_to_hk_local_cross_day` / `test_local_time_matches_official_display_anchor` 固化此规则并在官方锚上断言。
- **保守处理**：任何无法确定时间的场次不产出（本轮 92 场时间均可解析，无误弃）。

---

## 3. Adapter 实现与文件变更清单

本次**仅新增**以下文件（未修改任何既有源码 / Frozen Core / HK Phil）：

| 文件 | 说明 |
|---|---|
| `chordins_core/sources/hkaf.py` | 新 Adapter（约 400 行）。`SOURCE_NAME="hkaf"`；`discover()` 抓列表 page-data；`parse_programme_detail()` 解析扁平 key → 逐 `PerformanceDetail`；`utc_to_hk_local()` UTC→Asia/Hong_Kong；`build_performance_event()` 复用以 `build_event(city="香港", year_hint=…)`；`_is_hk_venue()` 香港场馆门 |
| `scripts/run_hkaf.py` | 新 Runner（模式镜像 run_hkphil.py）：discover→逐场→past-date gate→audit NDJSON→`sqlite_store.rebuild`；`--real` 实时、默认离线 fixture |
| `tests/test_hkaf_adapter.py` | 新测试，17 项（见 §7） |
| `chordins_core/fixtures/hkaf/` | 真实抓取 fixture：`list_page.json` + `details/*.json`（10 个节目详情） |
| `.r4_hkaf_candidate/` `/.r4_hkaf_candidate_m4/` | 候选交付证据（NDJSON / manifest / CSV） |

**复用不变式**：`build_event / validate / make_event_id / classify / normalize / audit_log / sqlite_store` 全部原样复用；`CITY_TZ["香港"]="Asia/Hong_Kong"` 与 `_CITY_CANONICAL` 已在 R2 授权扩展，本轮**不加任何新前置**。不新增跨源合并逻辑。

---

## 4. 古典音乐筛选规则与边界样本

遵循既有质量体系，**不降标准**：
- **分类输入**：Frozen 分类器 `classify(program_text, performer_text, title_text)`，喂**简体 Sc 标题**（`ShortTitleSc`/`MainBillSc`）+ 真实节目文本。folder classify 权威判定 → CLASSICAL / NON_CLASSICAL / None。
- **Sc 标题命中（CLASSICAL，11 场）**：史蒂芬・伊瑟利斯大提琴独奏会、柳爱莎小提琴与张昊辰钢琴演奏会、陈玮亮与林芍彬管风琴演奏会、杰登・伊积-祖高的钢琴前奏曲、曾韵×韦子健 圆号及钢琴音乐会×2、巴赫受难曲×2、圣约翰、圣马太、演前讲座巴赫圣约翰。理由：Sc 标题携带「大提琴/小提琴/钢琴/管风琴/圆号」「独奏会/演奏会/音乐会」等 Frozen 词表形式词。
- **边界样本（不强行标记，None→NEEDS_CHECK，80 场）**：
  - 刘晓禹与蒙特利尔交响乐团 / 杰登×蒙特利尔交响乐团（纯交响，Sc 标题无类别词 → None，如实 NEEDS_CHECK）
  - 京剧（京昆盛典/名剧展演）、舞剧（仲夏夜之梦芭蕾/王子复仇记/斯巴达卡斯/阿莱城姑娘）、木偶、展览（深空同游）、爵士流行（HKS 小交响 Jazz、K-pop）→ Frozen 分类器 None/NON_CLASSICAL，**不因「艺术节来源」放宽**。
- **边界透明**：11 CLASSICAL 全部 `data_status=VERIFIED`、可推荐（`is_recommendable` ⇒ VERIFIED ∧ CLASSICAL）；1 NON_CLASSICAL VERIFIED（明确非古典，不可推荐）；80 None → `NEEDS_CHECK`。**不追求数量，不人为抬分**。

---

## 5. 场次拆分与来源身份处理

- **一场次一 Event**：枚举 `PerformanceDetail.{N}`，每个 N 生成独立 Event（event_id 唯一，测试 `test_multiperformance_split_one_event_each` 断言）。实测巴赫受难曲 2 场 → 2 Event；A-Midsummer-Nights-Dream 3 场 → 3 Event。
- **来源身份**：`SOURCE_NAME="hkaf"`，全部 Event `source=hkaf`；**绝不冒充 HKSL / HK Phil / 任一乐团第一方**。与 HK Phil `hkphil` 的 event_id **交集 = 0**（验证），无自动合并；任何潜在跨源关系留给既有 sidecar 机制（本轮不新增）。
- **香港场馆门**：`PerformanceVenue.0.Address` 必须含正向香港信号（Hong Kong/香港/大馆/中环/屯门/荃湾/西九）；无场馆/「To be confirmed」/海外场馆 → 丢弃（测试 `test_non_hk_venue_dropped`）。92 场全部真香港（文化中心 Grand/Studio/Concert Hall、大会堂 Concert/Theatre Hall、APA Lyric、香港艺术中心 Shouson 等）。
- **source_url**：官方公开详情页 `https://www.hk.artsfestival.org/en/programme/{Permalink}`，37 个唯一、全部存在（测试 `test_source_url_stable_and_official`）。

---

## 6. 真实采集结果

`python scripts/run_hkaf.py --real --today 2026-12-10`

- run_id `9095b8edfe3245378c6487d1474199a2`（与既有源无冲突）
- **EVENTS_RECORDED = 92**（45 节目、37 详情页；多场次节目拆分为 92 场）
- city：`香港 × 92`（**非香港误标 = 0**）
- ticket_status：`UNKNOWN × 92`（page-data 只有价格、无 on-sale/sold-out token，不凭空推断）
- data_status：`VERIFIED 12`（11 CLASSICAL + 1 NON_CLASSICAL）、`NEEDS_CHECK 80`
- music_scope：`CLASSICAL 11 / NON_CLASSICAL 1 / None 80`
- source_url：全部存在
- 日期范围：`2027-02-18 … 2027-03-27`（**全部在当前 30 天窗口之外**）

---

## 7. 测试命令与完整通过数量

```
PYTHONUTF8=1 python -m pytest tests/test_hkaf_adapter.py -q
=> 17 passed
PYTHONUTF8=1 python -m pytest tests/test_hkphil_adapter.py -q   # 回归，确认零破坏
=> 17 passed
```

**hkaf 17 项覆盖**：节目列表解析、Sc 标题、详情解析+场馆、时间 UTC→HK（跨天/无效）、本地时间对官方锚、Event 墙钟、非香港场次剔除、香港场馆信号、Sc 标题命中 CLASSICAL、古典场次归类可推荐、不可判定场次保持 NEEDS_CHECK、source_url 稳定、ticket_UNKNOWN、来源独立不合并 hkphil、多场次拆分、runner 离线冒烟、全 fixture 事件正向断言。

---

## 8. 候选 M4 rebuild 结果

隔离候选目录 `.r4_hkaf_candidate_m4/`，inputs = **正式基线 17 源（16 大陆 + hkphil）＋ hkaf**，today=2026-12-10：

```
rebuild:               PASS
run_id_conflicts:      {}
cross_source_fid_groups: 8   （无 hkaf 参与）
runs_rebuilt:          18
observations:          901   （809 → +92 = hkaf）
events_projected:      835   （743 → +92）
recommendable_rows:    215   （204 → +11 = hkaf CLASSICAL）
INCLUDED:              71    （= 71，hkaf 全窗外无增量）
OUTSIDE_WINDOW:        144   （133 → +11）
on_sale:               30    （= 30）
```

---

## 9. 相对正式基线（20261210-111400-007675，同 today）的增量对比

| 指标 | 正式基线 | 候选（含 hkaf） | 净变化 |
|---|---|---|---|
| observations | 809 | 901 | **+92** |
| recommendable rows | 204 | 215 | **+11** |
| INCLUDED | 71 | 71 | **0** |
| OUTSIDE_WINDOW | 133 | 144 | **+11** |
| on_sale | 30 | 30 | 0 |
| hkaf INCLUDED | — | **0**（全窗口外） | — |
| hkaf OUTSIDE_WINDOW | — | **11** | — |

- 新增行全部来自 hkaf（92 observations / 11 recommendable）。hkaf 的艺术节演出均在 2027-02/03，当前今天=2026-12-10（窗口至 2027-01-09）**全部窗口外**，故 INCLUDED=0——这是「先发现、后完善」的远期覆盖：随窗口滑入（2027-01-09 后）会成为可推荐增量。

---

## 10. 五城零回归核验

同 today=2026-12-10 口径，候选剔除 hkaf 行后与正式基线逐条对比：

```
非 hkaf recommendable: base 204 = cand 204
REMOVED: 0      ADDED(非hkaf): 0
per-city INCLUDED（base = cand）:
  上海 14=14 OK   北京 20=20 OK   天津 5=5 OK   广州 13=13 OK   深圳 14=14 OK
  香港(HK Phil) 5=5 OK
非香港误入 hkaf: 0
hkaf ∩ hkphil event_id: 0（无冲突/无合并）
```

**五城（北京/上海/深圳/广州/天津）＋ HK Phil 香港均零回归；INCLUDED 总量 71 不变。**

---

## 11. 已知限制与后续建议

- **时间窗口**：艺术节 2027-02/03 全窗口外，短期内 0 可推荐；真正增量出现在 2027-01-09 后滑入窗口。适合作为**远期发现的低成本预留源**，无需频繁采集。
- **分类诚实性**：部分纯交响（刘晓禹/杰登×蒙特利尔）因 Sc 标题无类别词落在 None→NEEDS_CHECK，如实保留；如需提升覆盖率只能靠 Frozen 词表演进（非本轮职权，不为此改分类器）。
- **fixture 覆盖**：10 个细节 fixture 已覆盖列表、多场次、古典、非古典、单场、香港门；建议后续把经典多场次（仲夏夜之梦 3 场）纳入断言集（当前由巴赫受难曲 2 场覆盖多场次）。
- **LCSD**：R3 判定可作低成本发现层，后续可作为独立候选项评估（不在本轮范围）。
- **来源身份**：hkaf 独立；若未来发现与 HKCO/HKSL 某场同一演出，走既有 cross_source_matching sidecar，不自动合并。

---

## 12. 本轮边界声明

- ✅ **未正式发布**：未运行 `publish_m4_s3_current.py`，未写入 `M4_S3_RUNS/<delivery_id>/` 正式归档。
- ✅ **未切换 `current_run`**：`M4_S3_CURRENT/current_run.json` 仍指向 `20261210-111400-007675`（R2 正式基线，未动）。
- ✅ **未 Git commit / push**：git log 最新仍为既往 `b74c8a3`；新增文件全部未跟踪、无已跟踪源文件被修改。
- ✅ 未修改 HK Phil Adapter 或任何既有正式输入；未修改 Frozen Core / 分类器 / 推荐 / 去重 / DB schema / Event V1.1 / 推荐规则。
- ✅ 未新增跨源自动合并；未逆向票务平台/绕过访问控制；未更新 Notion。
- ✅ 候选证据留存：`.r4_hkaf_candidate/audit/hkaf-9095b8ed….ndjson`、`.r4_hkaf_candidate_m4/{m4_s3_manifest.json, m4_s3_recommendations.csv}`、`chordins_core/fixtures/hkaf/`。

**结论**：香港艺术节 Adapter 候选交付完成——真实采集 92 场（香港，时间语义官方锚验证），11 场 CLASSICAL 可推荐（远期窗口外），当前零回归、零冲突、零误标。**等待单独正式发布授权，本轮不自行发布。**
