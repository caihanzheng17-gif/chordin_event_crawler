# HPO 杭州爱乐乐季 Discovery → M4 隔离接入报告

- **日期**：2026-12-18
- **任务**：承接既有 HPO Discovery（`c537d15`），把 HPO 乐季**具体场次**接入正式 M4 主链（隔离验证，不发布）。
- **性质**：隔离 M4 验证 + 最小适配（新增 Event-builder + Runner + 测试）；**未**发布正式数据、未切 `current_run` 指针。
- **基线**：HEAD 前 = `45f937a`（本任务前确认）；城市前置（`CITY_TZ["杭州"]`、`_CITY_CANONICAL["杭州市"]`）已在 `559c9ba` 具备。

---

## 一、承接与结论速览

| 维度 | 结果 |
|---|---|
| HPO Discovery 项目数 | 1（乐季页官方排期面，`source=hpo`，category=Discovery） |
| 具体场次数（官网乐季 2026-2027） | **10 场**（标题 + 完整绝对日期） |
| 今日 2026-12-18 过历史门的未来场次 | **5 场**（2027-01-15/01-23/01-24/03-27/04-11） |
| 可进入 M4 **推荐 Event** 的场次数 | **0 场** |
| 不能进入的原因 | 官网乐季页**只给「标题 + 完整绝对日期」**，缺 `start_time` + `venue` → `data_status=NEEDS_CHECK`（非 VERIFIED）→ `is_recommendable(VERIFIED AND CLASSICAL)=0`。按任务纪律，缺字段**一律不推断/不提升**。 |
| VERIFIED / CLASSICAL / INCLUDED / OUTSIDE_WINDOW / NEEDS_REVIEW | VERIFIED=0；CLASSICAL=3（金笛之夜、宁峰莫扎特 I/II）；(见下分布)；INCLUDED=0；OUTSIDE_WINDOW=0；NEEDS_REVIEW=0（本链无 NEEDS_REVIEW 状态；NEEDS_CHECK 5） |
| ON_SALE / UNKNOWN | ON_SALE=0；**UNKNOWN=5**（官网无在售声明） |
| 实际新增推荐 Event 数 | **0** |
| 与 ZJSO 重合 | 无（见第六节） |
| 测试 | 全量 **2120 passed / 3 skipped**（新增 `tests/m7/hangzhou/test_hpo_m4.py` 8 项，零回归） |

**一句话**：本轮把 HPO Discovery 承接为一条**诚实、冻结边界内的 M4 通道**——官网乐季页只有标题+日期，缺 `start_time`+`venue`，故全部具体场次停在 `NEEDS_CHECK`、`is_recommendable=0`、**0 进 M4 推荐/INCLUDED**。这与 HZPH-2「HPO 定位为官方排期确认 / Discovery 核验通道，非推荐 Event 主干」的结论一致；把 HPO 推向 VERIFIED/推荐需**新的权威来源**补 `start_time`+`venue`（详情页正文为海报图需 OCR/逆向，属 M8 范围，本任务不做）。

---

## 二、做了什么（遵守严格边界，未重调查已完成的杭州来源）

1. **`chordins_core/sources/hpo_discovery.py`**（扩，非改既有逻辑）：新增 `build_event_for(SeasonEvent) -> Event` 与 `build_all(...)`。复用冻结 `build_event` / `validate` / `classify` / `make_event_id`；`SeasonEvent` 的 `start_time=None`、`venue=None` 原样传入，**绝不发明**。
2. **`scripts/m7/hangzhou/run_hpo.py`**（新）：与 `run_zjso.py` 同构的 M4 单源 Runtime——`fixtures/hpo/plan*.html`（或 `--real` 官网）→ SeasonEvent → `build_event_for` → 历史门（丢弃 before-today）→ `audit_log.start/append_event/finish` → `sqlite_store.rebuild → --out`。仅写 `--audit-dir` 与 `--out` 隔离路径。
3. **`tests/m7/hangzhou/test_hpo_m4.py`**（新，8 项）：冻结 Event 链字段诚实、NEEDS_CHECK 非 VERIFIED、即使 CLASSICAL 也 `is_recommendable=0`、票态 UNKNOWN、历史门、`source=hpo` 独立身份、Runner 端到端隔离、无 `--out` 拒绝。
4. **未**：改 Core/Event V1.1/classify/validate/sqlite_store/registry；未新增 P7；未开发公众号爬虫或吴氏 Adapter（留待 M8）；未重调查杭州场馆/批文；未碰 11 项其他会话遗留未跟踪文件；未改 ZJSO 正式交付；未切 `current_run`。

---

## 三、字段映射与证据缺口

| M4 Event 字段 | HPO 来源值 | 证据状态 |
|---|---|---|
| `event_date` | 官网乐季页 `<div data-time="YYYY-MM-DD">` | ✅ 完整绝对日期（官方直接给出） |
| `start_time` | **None** | ❌ 官网乐季页不提供；详情页正文为海报图（HZPH-2 §1.5） |
| `venue` | **None** | ❌ 同上（未从海报/JS 逆向，未推断） |
| `event_name` | 标题 | ✅ |
| `city` | 杭州 | ✅（`CITY_TZ` 已具备） |
| `music_scope` | 冻结 classify | ✅（真实曲目标题可为 CLASSICAL，如瓦格纳/贝多芬/莫扎特） |
| `ticket_status` | UNKNOWN | ✅ 官网无在售声明（不虚构） |

**证据缺口**：`start_time` 与 `venue` 缺失 → 任务纪律要求此类场次**不得推断或提升为 VERIFIED**，故 HPO 具体场次不能成为 M4 推荐事件。这是如实、证据边界内的正确结果，而非实现缺陷。

---

## 四、隔离 M4 验证结果（today=2026-12-18，`run_hpo.py --today 2026-12-18`）

隔离审计目录 + 隔离 SQLite（绝不落正式数据）。`source=hpo`，10 场建出，历史门后 5 场未来：

| 日期 | 事件 | music_scope | data_status | ticket_status | recommendable |
|---|---|---|---|---|---|
| 2027-01-15 | 金笛之夜（贝多芬200周年Ⅰ） | CLASSICAL | NEEDS_CHECK | UNKNOWN | 0 |
| 2027-01-23 | 宁峰莫扎特小提琴协奏曲 I | CLASSICAL | NEEDS_CHECK | UNKNOWN | 0 |
| 2027-01-24 | 宁峰莫扎特小提琴协奏曲 II | CLASSICAL | NEEDS_CHECK | UNKNOWN | 0 |
| 2027-03-27 | 余隆的俄罗斯之夜 | undetermined | NEEDS_CHECK | UNKNOWN | 0 |
| 2027-04-11 | 帕格尼尼金奖之夜 | undetermined | NEEDS_CHECK | UNKNOWN | 0 |

**分布**：
- data_status：NEEDS_CHECK 5（VERIFIED 0）
- music_scope：CLASSICAL 3、undetermined 2
- ticket_status：UNKNOWN 5（ON_SALE 0）
- `is_recommendable`：**0**
- 实际进入 M4 推荐 / M4-S3 INCLUDED：**0**
- NEEDS_REVIEW / OUTSIDE_WINDOW：0（本链不产生这两个状态）

> 说明：M4-S3 的 INCLUDED/OUTSIDE_WINDOW 只作用于 `is_recommendable=1` 的事件；HPO 无 recommendable 事件，故该两层均空。窗口语义（today..+30）仍由冻结 filter 持有，未在本 Runner 重实现。

---

## 五、ON_SALE / UNKNOWN 与 VERIFIED+CLASSICAL 条件

- 官网不发布在售状态 → 全部 `ticket_status=UNKNOWN`（不虚构 ON_SALE）。
- 推荐条件严格为 `VERIFIED AND CLASSICAL`（`pipeline/recommend.is_recommendable`）。HPO 场次缺失 start_time+venue → 不 VERIFIED → **即使 title 被判 CLASSICAL 也不推荐**（`is_recommendable=0`，3 场 CLASSICAL 均验证为 0）。

---

## 六、与 ZJSO 的潜在重合及处理

- **不同机构**：HPO = 杭州爱乐乐团（`www.hzpo.org`），ZJSO = 浙江交响乐团（`www.zjso.org`），两支独立乐团。
- **不合并/不覆盖**：HPO event_id 走 `make_event_id` 的 **`P|` 临时分支**（因缺 start_time+venue，折叠 `source=hpo`+`source_url`）；ZJSO 走 **`F|` 规范分支**（完整 fields）。两个命名空间前缀不同、键含 source，**天然不可能产生同一 event_id 合并或覆盖**；`source` 独立，`observations` 中 `source='hpo'` 与 `source='zjso'` 互不干扰。
- **场地可能重合**（如杭州运河大剧院/金沙湖）与**曲目可能同题材**（如 2027 贝多芬/莫扎特纪念）——但因 HPO 事件当前不可推荐且 ID 独立，不存在 M4 层合并风险；未来若 HPO 补全字段进入 F|，再由冻结跨源匹配（sim≥0.8→SAME）在展示层去重，本任务不变更该机制。

---

## 七、测试

- 新增 `tests/m7/hangzhou/test_hpo_m4.py`（8 项）：字段诚实、NEEDS_CHECK 非 VERIFIED、CLASSICAL 但不可推荐、票态 UNKNOWN、历史门、`source=hpo` 独立、Runner 端到端隔离、无 `--out` 拒写。
- 既有 `tests/m7/hangzhou/test_hpo_discovery.py` + `tests/m7/hangzhou/test_zjso_adapter.py` 无回归。
- **全量 2120 passed / 3 skipped**（previous 2112 + 8 新增；3 skip 为环境 symlink 限制）。

---

## 八、Git 与工作区

- **HEAD 前**：`45f937a`；分支 `master`。
- **变更文件**：
  - `chordins_core/sources/hpo_discovery.py`（新增 `build_event_for`/`build_all`）
  - `scripts/m7/hangzhou/run_hpo.py`（新增 Runner）
  - `tests/m7/hangzhou/test_hpo_m4.py`（新增 8 项测试）
  - `docs/reports/HPO_M4_INTEGRATION_20261218.md`（本报告）
  - `docs/README.md`（登记）
- **未触碰**：11 项其他会话遗留未跟踪文件（`ARCHITECTURE_IMPLEMENTATION_PLAN_20261211.md`、`_hz_plan_entry.html`、`_hzph2/`、`_m7f_*`、`_wxtmp/`、`docs/verification/*`）；未改 Frozen Core / ZJSO / 正式数据 / `M4_S3_CURRENT/current_run.json`。隔离运行目录不带入 Git。
- **提交 / 推送**：见 Git 交付。

---

## 九、严格范围确认

✅ 未修改 Frozen Core / Event V1.1 / 推荐语义；未新增 P7 / 未引入新基础设施；未开发公众号爬虫或吴氏 Adapter（留 M8）；未重复调查已完成的杭州来源；未清理/覆盖/移动/提交 11 项遗留未跟踪文件；未修改 ZJSO 正式交付；**未切换正式 M4 `current_run` 指针、未发布正式数据**。

**下一步（待 Owner Review）**：本任务为隔离验证，已完成并停在此处，不自行发布。若 Owner 决定推进 HPO 到正式推荐，需先解决 `start_time`+`venue` 的**权威补全**（M8：公众号海报 OCR / 官方详情 JS 接口），届时再评估 HPO 是否升级为推荐 Event 源。
