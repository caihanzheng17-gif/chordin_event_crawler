# 浙江交响乐团（zjso）Adapter 最小实现与隔离真实验证

- 日期：2026-12-15
- 性质：**实现 + 隔离真实验证**。新增强 jso Adapter 实现并完成真实官网隔离采集，不写正式数据库、不生成正式 delivery、不切换指针、不提交/不推送、不更新 Notion。
- 前置依据：`docs/verification/HANGZHOU_ZJSO_SOURCE_RECONNAISSANCE_20261215.md`（Owner Review 通过 → 「值得实现」）。

## 〇、结论速览

| 项 | 结果 |
|---|---|
| 2026-12-27 新年音乐会进入正式链路 | ✅ **成功**（真实采集 → Event → VERIFIED+CLASSICAL → recommendable → INCLUDED） |
| 开演时间 / 日期 / 场馆 / 城市 | ✅ 19:30 / 2026-12-27 / 杭州运河大剧院・歌剧厅 / 杭州（Asia/Shanghai） |
| 节目 / 演出人员 | ✅ iCal DESCRIPTION 完整曲目 + 独唱演员提取 |
| 票态 | UNKNOWN（官网未公布，不阻塞推荐） |
| 全量测试 | 2039 passed（含新增 16）；无既有回归 |
| 2027-03-26 金沙湖静态卡 | ⚠️ 不在 Tribe 结构化覆盖内（如实记录，未伪装） |

**核心目标达成：2026-12-27「2027 新年音乐会」经正式处理链路形成真实 Event，且在当前 30 天窗口内得 INCLUDED。**

---

## 一、实际修改文件及原因

### 修改（4 个）
| 文件 | 改动 | 原因 |
|---|---|---|
| `chordins_core/pipeline/recommendation_filter.py` | `CITY_TZ["杭州"]="Asia/Shanghai"` | Owner 决策：杭州入正式城市时区（+08:00，无 DST） |
| `chordins_core/pipeline/normalize.py` | `_CITY_CANONICAL` 增 `"杭州市":"杭州"` | Owner 决策：省后缀变体归一（供 dedup/fingerprint） |
| `chordins_core/sources/registry.py` | `default_registry()` 增 zjso `SourceCapability`（杭州，concrete_stop） | 按架构注册来源能力；不新增基础设施 |
| `tests/test_dedup_d1_boundary.py` | `test_8` 中「杭州市」由"未知城市透传"示例改为"已归一城市"，改用一个真正未知城市（桂林市）保透传断言 | 杭州入规范必需配套更新（与南京/天津加入时同一做法）；未改核心语义 |

### 新增（4 类）
- `chordins_core/sources/zjso.py` — zjso Adapter
- `scripts/m7/hangzhou/run_zjso.py` — 正式 runner（离线 fixture / `--real` 真实模式）
- `tests/m7/hangzhou/test_zjso_adapter.py` — 16 项测试
- `chordins_core/fixtures/zjso/` — 真实抓取 fixture（sitemap XML、yugao.ics、2027 新年音乐会详情页 HTML）

**未改动**：Event V1.1、冻结核心（build_event/validate/classify/dedup/recommend/sqlite_store）、其它来源 Adapter、`M4_S3_CURRENT/current_run.json`、正式数据库/正式运行数据。

---

## 二、Adapter / Runner / Registry 接入

### 2.1 Adapter 发现主干（`zjso.py`）【实】

官方结构化出口三合一：
1. **sitemap** `wp-sitemap-posts-tribe_events-1.xml` → 枚举 `/event/{slug}/` 详情 URL（发现主干）。
2. **iCal** `/yugao/?ical=1` → 结构化 DTSTART/DTEND（TZID=Asia/Shanghai）、SUMMARY、DESCRIPTION（完整曲目）、LOCATION（场馆+地址）、URL。
3. **详情 JSON-LD** `/event/{slug}/` → 确认 `startDate(+08:00)`、`eventStatus`、`location{name,address}`、`name`、`description`。

### 2.2 关键语义（诚实性）
- **绝对日期 + 明确时区**：DTSTART/startDate 带 Asia/Shanghai / +08:00，绝不从 `M.DD` 推断年份；`_parse_ical_datetime` 支持 `TZID` 与 ISO+offset 两种，统一转 +08:00 墙钟。
- **只处理真实具体演出**：每 VEVENT 一个 Event。
- **过滤非正常排期**：JSON-LD `eventStatus != EventScheduled`（含 EventCancelled）→ 跳过不建 Event；`event_status` 对 cancelled 不置 NORMAL。
- **不用页面发布时间当开演时间**：只用 DTSTART/startDate；CREATED/LAST-MODIFIED 仅作溯源信息，永不作为演出时间。
- **票态缺失 → UNKNOWN**；不因票态缺失阻塞真实场次进入推荐链路。
- **去重**：sitemap 与 iCal 同一 URL 折叠；`build_all` 以 event_id 去重。
- **不造空壳 Event**：缺 `start_iso` 或未确认 scheduled → 跳过；缺失必要字段 → validate 判 NEEDS_CHECK（非 VERIFIED），不伪造。
- **music_scope 由冻结分类器裁决**（本 Adapter 不自判 CLASSICAL）。

### 2.3 Runner（`run_zjso.py`）
完全复用既有 runner 模式（`run_tjyy8.py` 同构）：`audit_log.start`（先 fsync 头）→ append_event（NDJSON）→ finish（三态终止）→ `sqlite_store.rebuild`。含 past-date gate（history 不进候选，30 天窗口由下游 recommend 处理）。`--real` 走真实官网，默认离线读 fixtures。不引入新运行基础设施。

### 2.4 Registry
`default_registry()` 增加 zjso 能力登记（杭州，concrete_stop）。registry 是只读能力登记，不影响 M4 正式输入集合；既有 registry 测试无回归。

---

## 三、测试结果

`tests/m7/hangzhou/test_zjso_adapter.py` 16 项，覆盖任务要求：

| # | 要求 | 测试 |
|---|---|---|
| 1 | iCal 正常解析 | `test_ical_parses_concrete_event`（start/end/venue/address/programme） |
| 2 | sitemap 详情 URL 发现 | `test_sitemap_discovers_event_urls` / `test_discover_default_surface_uses_sitemap` |
| 3 | JSON-LD 解析及字段补充 | `test_json_ld_confirms_fields` / `test_json_ld_overrides_ical_when_authoritative` |
| 4 | startDate 时区处理 | `test_absolute_date_no_year_inference` / `test_iso_with_offset_converted_to_cn_wall_clock` |
| 5 | 取消/非正常状态过滤 | `test_cancelled_event_is_filtered` |
| 6 | 票态缺失保持 UNKNOWN | `test_ticket_unknown_does_not_block_event` |
| 7 | 重复 URL / 重复 Event 去重 | `test_duplicate_sitemap_url_dedup` / `test_build_all_dedups_event_id` |
| 8 | 缺失必要字段不生成错误 Event | `test_missing_date_no_event` / `test_missing_required_field_not_verified` |
| 9 | 杭州城市归一和时区 | `test_hangzhou_city_and_window_included` / `test_normalize_city_hangzhou` |
| 10 | 正式 runner → Event 端到端 | `test_runner_offline_emit_and_past_gate`（含 past-date gate） |

**全量回归：`2039 passed, 3 skipped`**（skipped 为环境权限既有项，与本任务无关）。新增 16 + 既有 2023 无回归。

---

## 四、真实隔离采集结果（--real，2026-12-15 CST）

使用 `scripts/m7/hangzhou/run_zjso.py --real` 连真实官网，独立 audit-dir / out.db（**不写正式数据**）：

| 指标 | 值 |
|---|---|
| sitemap 发现 event URL 数 | **1** |
| iCal VEVENT 事件数 | **1** |
| 详情 JSON-LD 解析 成功/失败 | **1 / 0** |
| past-date gate 后 Event 数 | **1** |
| audit 结果 | `ok_with_output`, emitted=1 |
| 推荐资格 `is_recommendable` | **1**（VERIFIED + CLASSICAL） |
| M4 隔离推荐 `recommendation_status` | **INCLUDED**（30 天窗口内） |
| on-sale 子集 | 0（ticket=UNKNOWN，正确不含） |

最终 Event 样例（真实官网数据）：
`2027新年音乐会 | 2026-12-27 19:30 | 杭州 | 杭州运河大剧院・歌剧厅 | CLASSICAL | VERIFIED | ticket=UNKNOWN`
节目（iCal DESCRIPTION）：罗西尼《威廉退尔》序曲、邬娜《诗画浙江》、雷哈尔、普契尼《野蜂飞舞》《今夜无人入睡》、郑秋枫《我爱你中国》…；演出者：马亚囡（女高音）、沈佳瑜（男高音）、浙江省直机关/政协/浙交合唱团。
source_url：`https://www.zjso.org/event/2027newyearsconcert/`

---

## 五、2026-12-27 场次是否成功进入正式处理链路

**是。** 完整链路验证（隔离、不触碰正式数据）：
1. 真实官网采集（sitemap + iCal + JSON-LD）→ `build_event` 构造 Event。
2. Event：`event_date=2026-12-27`、`start_time=19:30`、`city=杭州`、`venue=杭州运河大剧院・歌剧厅`、`music_scope=CLASSICAL`、`data_status=VERIFIED`、`ticket_status=UNKNOWN`。
3. `sqlite_store.rebuild` → `is_recommendable=1`（VERIFIED+CLASSICAL，未放宽门槛）。
4. `run_m4_s3_recommendations.py`（隔离输入该源 NDJSON）→ **`recommendation_status=INCLUDED`**（2026-12-27 在 today(12-15)..+30=01-14 窗口内；杭州已入 CITY_TZ，未知城市门不触发）。
5. on-sale 子集 = 0（ticket UNKNOWN，正确不含）。

---

## 六、推荐资格及窗口结果

- **推荐资格**：`is_recommendable = VERIFIED + CLASSICAL = True`（未放宽冻结规则）。
- **窗口**（today=2026-12-15，window 30 天=至 2027-01-14）：
  - 2026-12-27 → **INCLUDED**（窗口内）。
  - 以 2027-02-01 为 today → **OUTSIDE_WINDOW**（测试验证，窗口过滤正确）。

---

## 七、2027-03-26「永恒的乐圣」静态卡未覆盖问题

- 该场次当前仅存在于官网**首页 Elementor 静态宣传卡**，**未录入 Tribe Events 结构化排期**：
  - sitemap（`wp-sitemap-posts-tribe_events-1.xml`）当前仅列 `/event/2027newyearsconcert/`（1 场）【实】；
  - iCal（`/yugao/?ical=1`）当前仅 1 个 VEVENT【实】；
  - 首页的 `2027-03-26 19:30 / 杭州金沙湖大剧院·歌剧厅 / 贝多芬(韦子健)+英雄 / 指挥张艺` 卡**无独立 `/event/` 详情页、不在上述结构化出口、【立即注册】为空链接**【实】。
- **首轮 Adapter 以 Tribe 结构化为主干，不为金沙湖场次构建首页卡爬取逻辑，也不将其伪装成已覆盖**【如实记录】。
- **后续观察条件**：若官方将该场次录入 Tribe 排期（sitemap/iCal 出现其 event），则再跑一轮即自动进入发现主干，无需改 Adapter。

---

## 八、尚存问题及是否影响交付

| 事项 | 状态 | 影响 |
|---|---|---|
| 当前 Tribe 排期仅 1 场未来 | 如实观察 | 不阻塞交付；Adapter 发现面正确，随官方录入自动扩展 |
| 2027-03-26 金沙湖静态卡未覆盖 | 已知边界，如实记录 | 不阻塞；按要求不伪装覆盖 |
| 票价/票态缺失 | 保持 UNKNOWN | 不阻塞（任务明确允许）；on-sale 子集为 0 属正确语义 |
| venue 含厅区「・歌剧厅」不拆分 | 与其它非上海城市一致 | 可接受；未改冻结 split_venue |
| `docs/README.md` 的 M（既有遗留） | 非本次引入 | 不影响交付 |

**均不影响本次交付。** 核心目标（构成 2026-12-27 真实 Event 并进入推荐链路）已达成。

---

## 九、保护范围核对

- ✅ 未修改 Event V1.1。
- ✅ 未修改冻结核心（build_event/validate/classify/dedup/recommend/sqlite_store）及其语义。
- ✅ 未放宽 `is_recommendable = VERIFIED + CLASSICAL`。
- ✅ 未自动跨来源合并。
- ✅ 未改变 `ticket_status=UNKNOWN` 处理。
- ✅ 未修改其它来源 Adapter 行为（全量测试无回归证明）。
- ✅ 未生成正式 M4 delivery、未切换 `current_run.json`、未改正式数据库/正式运行数据。
- ✅ 未提交、未推送 Git、未更新 Notion。

---

## 十、Git 状态

**本次变更已正式同步 GitHub**：
- Commit：`559c9ba`（`feat(zjso): add Zhejiang Symphony Orchestra adapter + Hangzhou city support`）。
- 13 个文件，`+2203/-1`：Adapter、Runner、Registry、杭州时区与城市归一、16 项 Adapter 测试、Dedup 配套测试、3 个真实抓取 fixtures、本交付报告，以及 `docs/README.md` / 根目录 `README.md` 状态索引。
- GitHub `master` 已基于 `97b9d124` 快进并包含本提交；提交后本地 `master` 与 `origin/master` 一致（按交付报告记录）。
- 定向回归：27 passed；实现验收时全量测试：2039 passed / 3 skipped。

**正式发布边界保持不变**：
- 未生成正式 M4 delivery，未切换 `M4_S3_CURRENT/current_run.json`；正式指针仍为 `20261214-150239-306383`。
- 未将 ZJSO 数据纳入正式 delivery；当前状态为 Adapter 已实现、Owner Review 通过、代码已同步，等待后续正式发布决策。
