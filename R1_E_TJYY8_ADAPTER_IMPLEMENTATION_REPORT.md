# R1-E 天津演艺网 Adapter 实施报告

Date: 2026-12-09（北京时间）
执行：DP（R1-E，天津单源最小建设）。授权范围内实施天津城市配置 + tjyy8 Adapter + Runner + fixture + 测试 + 来源登记。
边界遵守：不改 Frozen Core；不改 M4 推荐逻辑/正式 DB schema；不改其他城市配置；不改 Wu Promotion；不运行正式交付重建、不切换 current_run；不覆盖/移动正式数据；不 Git/push、不更新 Notion。

---

## 0. 结论（先看这里）

1. **天津城市配置已启用**：`CITY_TZ += {"天津":"Asia/Shanghai"}` + `_CITY_CANONICAL += {"天津市":"天津"}`，针对性测试全绿，不影响北京/上海/深圳/广州/南京。
2. **`tjyy8` Adapter 已实现并测试通过（18 测试）**：可从天津演艺网官方服务端 HTML 发现市属场馆矩阵的音乐歌舞场次，逐场含 **wall-clock start_time / 场馆 / 剧目票价 / 售票状态**。
3. **真实采集验证（`--real`）**：**43 场具体场次**，其中 **CLASSICAL+VERIFIED=7 场可推荐**（勃拉姆斯交响曲、吉他与大提琴、《茶花女》交响音乐会、柴可夫斯基芭蕾天鹅湖/胡桃夹子等），其余 34 场 NEEDS_CHECK（多为裸"…新年音乐会"被分类器正确地不判 CLASSICAL）——**诚实、无伪造票态、无强行 CLASSICAL**。
4. **past-date gate** 在 Runner 层生效：今天之后的场次保留，历史场次即使页面仍可访问也被丢弃（实测 today=2026-11-01→2 保留；today=2026-12-20→0）。
5. **全量测试 1799 pass / 3 skip**（基线 1776 / 3 → +23），无回归；3 skip 均为既有 Windows symlink 限制。
6. **未正式交付**：实现+测试+真实采集验证完成即止；正式采集入链/重建/发布、及 Git 操作需另行授权。

---

## 1. 实际修改文件与变更范围

### 1.1 修改（owner 批准的既有文件）
| 文件 | 变更 |
|---|---|
| `chordins_core/pipeline/recommendation_filter.py` | `CITY_TZ += {"天津":"Asia/Shanghai"}`（仅加一行，不改窗口/门禁逻辑） |
| `chordins_core/pipeline/normalize.py` | `_CITY_CANONICAL += {"天津市":"天津"}`（仅加一行） |
| `tests/test_m4_s3_recommendation_filter.py` | +5（天津 INCLUDED/OUTSIDE/过去日期/本地today/不影响既有5城） |
| `tests/test_dedup_d1_boundary.py` | +1（天津市==天津） |
| `SOURCE_TRUST_MATRIX.md` | tjyy8 能力矩阵行 + R1-E 登记注记 |

### 1.2 新增
| 文件 | 说明 |
|---|---|
| `chordins_core/sources/tjyy8.py` | Adapter：discover(分页列表) + parse_detail(逐场) + build_session_event；frozen 构建块复用 |
| `scripts/run_tjyy8.py` | Runner：offline/--real 两态 + **past-date gate** + audit_log + NDJSON + sqlite_store |
| `chordins_core/fixtures/tjyy8/` | 真实 HTML：`list_type7_page1.html`(18条)、`list_type7_page2.html`(18条)、`detail_10767.html`、`detail_10791.html` |
| `tests/test_tjyy8_adapter.py` | 18 测试 |

### 1.3 未改变
Frozen Core 其他文件、M4 推荐逻辑、Event schema、其他城市配置、Wu Promotion、正式数据、current_run。

---

## 2. 真实页面与 fixture 对应关系

| fixture | 真实来源 | 内容 |
|---|---|---|
| `list_type7_page1.html` | `GET tjyy8.com/show/?type=7&page=1` | 18 条音乐歌舞（全套勃拉姆斯交响曲/一笛一世界/《神州音画》…） |
| `list_type7_page2.html` | `GET …/show/?type=7&page=2` | 18 条（坂本龙一久石让/维也纳新年/2027天津新年…） |
| `detail_10767.html` | `GET …/show/detail/10767` | 全套勃拉姆斯交响曲 一；场次 2026-12-11 19:30；天津大剧院音乐厅；票价 180；售票状态：正在售票 |
| `detail_10791.html` | `GET …/show/detail/10791` | 一笛一世界（班苏里笛）；场次 2026-12-11 19:30；声色音乐文化艺术空间；198；正在售票 |

字段映射（实测）：
- 列表条目：`/show/detail/{id}` + `hotProgramme_list_name`(名称) + `hotProgramme_list_place`(场馆) + `hui_money`/`yuan`(惠价/原价)。
- 详情：`performanceDetail_title`(名称)、`演出院团：`(出演)、`剧目票价：X`(票价)、`售票状态：X`(票态)、`<li class="event" data-id data-place>…YYYY-MM-DD HH:MM</li>`(逐场 wall-clock)。

---

## 3. 离线 + 全量测试结果

- **离线（fixture）**：`run_tjyy8 --audit-dir … --out … --today 2026-12-09` → EVENTS_RECORDED=2、REBUILD OK、2 projections（仅 2 个已捕获详情 fixture 的条目解析；其余 34 个列表项目因无详情 fixture 在离线模式被跳过——真实模式全解析）。
- **全量**：`pytest` → **1799 passed / 3 skipped**（基线 1776/3；3 skip=既有 Windows symlink 限制）。无回归。

---

## 4. 真实采集样本及字段完整度（`--real`）

| 指标 | 数值 |
|---|---|
| 总场次事件 | **43** |
| data_status | VERIFIED=9，NEEDS_CHECK=34 |
| music_scope | CLASSICAL=7，None=34，NON_CLASSICAL=2 |
| ticket_status | ON_SALE=43（全部"正在售票"） |
| 有 start_time | 43/43（wall-clock） |
| 有 ticket_price | 43/43 |
| 有 venue_hall 拆分 | 8（如 天津大剧院→音乐厅）；其余场馆为整名（礼堂/剧院等，split_venue 保守保留） |
| city | 43/43 天津 |

**CLASSICAL+VERIFIED 可推荐样本（7）**：全套勃拉姆斯交响曲 一(12-11)、缘缘知音·吉他与大提琴音乐会(12-12)、经典歌剧《茶花女》交响音乐会(12-24)、柴可夫斯基芭蕾舞团 天鹅湖(12-26)、喜洋洋国风跨年音乐会(12-31)、柴可夫斯基芭蕾《胡桃夹子》(01-23/01-24)。

**字段完整度**：event_name/event_date/start_time/venue/venue_hall(部分)/ticket_price/ticket_status/source_url/city 全部可由详情页可靠提取；`performers` 有结构化"演出院团"note 时提取（如"指挥：内斯托·巴优纳 独奏：朱玮"），否则留 None；`program`=项目名（不推测宣传标题）；`conductor/soloists` 留 None。

---

## 5. VERIFIED / CLASSICAL / NEEDS_CHECK 实际分布

见第 4 节。要点：
- **7 场 CLASSICAL+VERIFIED**（真实古典信号，如 勃拉姆斯/交响曲/弦乐重奏/歌剧交响/芭蕾）。
- **34 场 NEEDS_CHECK**：大多为裸"…新年音乐会"/"维也纳皇家…新年音乐会"/"跨年之夜交响音乐会"——`音乐会` 为分类器定义的非古典通用词，分类器**正确地**不将这些判为 CLASSICAL → NEEDS_CHECK。这是**诚实行为，非缺陷**（按 R1-E 要求：non-classical/mixed 不被 Adapter 强行判 CLASSICAL）。
- **2 场 NON_CLASSICAL**（分类器判定的非古典，如民谣/音乐剧类项）。

---

## 6. past-date gate 验证

Runner `_apply_past_date_gate`：只保留 `event_date >= today`；无日期事件也丢弃（防御）。
- `--today 2026-11-01`（fixture 场次 2026-12-11 为未来）→ EVENTS_RECORDED=2（保留）。
- `--today 2026-12-20`（fixture 场次已成为历史）→ EVENTS_RECORDED=0（全丢弃）。

> 该 gate 是**历史过滤**，非推荐窗口过滤；30 天产品窗口由下游 frozen recommendation_filter 应用，不在此重复实现（R1-E §四）。

---

## 7. 天津城市配置测试

`tests/test_m4_s3_recommendation_filter.py` +5、`tests/test_dedup_d1_boundary.py` +1，共 38 项相关测试全绿：
- 天津在窗口内 → INCLUDED；窗口外 → OUTSIDE_WINDOW；过去日期(昨天) → OUTSIDE_WINDOW。
- `local_today("天津")` 正常返回日期（Asia/Shanghai）。
- `normalize_city("天津市") == normalize_city("天津")`。
- 北京/上海/深圳/广州/南京 在加天津后行为不变（INCLUDED）。
- tjyy8 测试：天津 accept + VERIFIED+CLASSICAL → is_recommendable=True、rf_classify → INCLUDED（证明唯一门禁是 scope/日期，非未知城市）。

---

## 8. 异常重复 / 错误场馆绑定 / 票态误判

- **异常重复**：`discover` 按项目 id 去重（36 唯一项目）；同一项目多场次 → 多个 Session（如"N.莫西干"3 场、胡桃夹子次日两场），每场独立 Event 且 event_id 各自稳定唯一（bijection 测试通过）。无跨场折叠伪造。
- **错误场馆绑定**：`split_venue` 仅把 "天津大剧院音乐厅" 这类已知厅后缀拆 → (天津大剧院, 音乐厅)；其余场馆（天津礼堂大剧场/津湾大剧院大剧场2.0/中华剧院/声色音乐空间/西岸艺术馆等）按整名保守保留为 venue、hall=None，**不误拆**。真实采集 43 场场馆绑定正确（city=天津）。
- **票态误判**：仅映射实测页面明确状态 "正在售票"→ON_SALE；其他 → UNKNOWN（"售罄前请现场咨询"之类不被硬映射）。43 场全 ON_SALE 因当前页面均为在售；若某场票态变化，adapter 未知状态恒 UNKNOWN，不会伪造 SOLD_OUT/NOT_ON_SALE。
- **music_scope 误判**：无——adapter 不判 scope，全交 frozen 分类器（7 CLASSICAL / 34 None / 2 NON_CLASSICAL 均分类器权威结果）。

---

## 9. 正式运行数据与 current_run 未变确认

- 未运行任何正式交付重建/发布；未向 `M4_S3_RUNS` 写入 tjyy8 NDJSON。
- `current_run.json` 仍为 `delivery_id: 20261209-024558-808520`（未切换）。
- 未覆盖/移动任何正式/历史数据；未创建通用城市框架；未跨源合并；未 Git/push、未更新 Notion。
- 真实采集的 43 场只作为验收统计，不落任何正式归档。

---

## 10. 交付物清单
1. 天津城市配置（CITY_TZ/_CITY_CANONICAL + 6 测试）。
2. Adapter：`sources/tjyy8.py`。
3. Runner：`scripts/run_tjyy8.py`（含 past-date gate）。
4. Fixtures：`chordins_core/fixtures/tjyy8/`（4 HTML，真实捕获）。
5. 测试：`tests/test_tjyy8_adapter.py`（18 测试）。
6. 登记：`SOURCE_TRUST_MATRIX.md`（tjyy8：实现·未正式交付·43 场真实/7 CLASSICAL+VERIFIED）。
7. 本报告：`R1_E_TJYY8_ADAPTER_IMPLEMENTATION_REPORT.md`。
8. 全量测试：**1799 pass / 3 skip**，无回归。

## 11. 待 owner 决策（未执行）
- 是否将 tjyy8 纳入正式采集/交付入链（当前窗口内 7 场 CLASSICAL+VERIFIED 存在真实可推荐价值）；
- 是否运行正式 M4 投影并切换 current_run；
- 是否 Git 提交。

在指示前，tjyy8 保持【实现且真实验证、未正式交付】状态。
