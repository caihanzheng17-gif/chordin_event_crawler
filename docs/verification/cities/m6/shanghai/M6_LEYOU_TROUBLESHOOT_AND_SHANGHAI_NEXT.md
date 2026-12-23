# M6 — LeYou 数据质量问题排查 + 上海后续来源评估

- 日期：2026-11-23
- 性质：**只读排查**。未修改代码/测试/配置/数据；未执行真实网络采集；未修改 Frozen Core / Event Schema / 推荐逻辑 / 其他来源 / SSO；未重试 SSO 1125；未启动 API/App/S15。
- 依据：`sources/leyou_shanghai.py`、`scripts/run_leyou_shanghai.py`、tests（`test_leyou_detail_bridge.py` / adapter / lifecycle / r2 / m3-e2e）、`fixtures/leyou_shanghai/`（含 STATS.md、detail/*.html 实测页）、真实运行 `.m4_s3_s3_leyou_run_20261117/*.ndjson`、`sources/anticket.py` / `sources/shoac.py` 及既有 BJ_SH_S4/S6_0/S7/S11-B 结论。数字均为直接读取，非引用。

---

## 1. LeYou 字段缺失原因及证据

### 1.1 结论总览（330 条真实事件）

| 字段 | 真实运行实测 | 原因定性 |
|---|---|---|
| date（event_date） | 31/330 | **源端(Discovery API)缺失**，非解析缺口 |
| time（start_time） | 0/330 | Discovery 无时刻；detail bridge 未启用（真实跑为 DISCOVERY-only） |
| program | 0/330 | **源端无节目字段**（Discovery 与 Detail 均无） |
| performers | 0/330 | **源端无演出者字段**（Discovery 与 Detail 均无） |

### 1.2 问题 1：日期缺失是 Discovery 没有，还是 Detail 没提取？

**是 Discovery（源端）本身就没有；不是 Detail 提取缺口。**

- 真实运行 event_json：31/330 有 `event_date`，来源是 Discovery 记录的 `dateTimer` 经 `parse_date_timer()` 解析（正确解析）。
- Discovery API 记录字段实测（`page_1.json`，50 条）：`dateTimer` 存在于部分记录（全量 312 条仅 **45/312 = 14.4%** 有 `dateTimer`，fixture `STATS.md` §4）；**无 `dateTimer` 的记录（85.6%）在任何一层都没有具体日期**。
- `parse_date_timer()` 只提取显式 `YYYY-MM-DD`，从不推断年份（`leyou_shanghai.py:95-105`），测试覆盖正常。**无解析 bug**。
- Detail 页的 `时间段`（`detail_time_map`）只能服务「Discovery 已带日期」的记录——undated 记录无具体日期可对。

**结论**：日期缺口的根因在**源端 Discovery 数据稀疏**（85.6% 无 date），非代码可解。这是**真实源限制**，不绕过（R2 gate、`_is_past_event_date` 都诚实保留 undated 记录，不臆造）。

### 1.3 问题 2：时间、曲目、演出者能否从详情页/接口获取？

- **时间（HH:MM）—— 能，从 Detail 页获取**。
  - `parse_detail()` 提取 `时间段`（实测标签块：时间段/参考价/介绍/购票渠道），`detail_time_map()` 把 `2026-09-22-2026-09-22 19:30` → `{"2026-09-22":"19:30"}`（`test_time_map_*` 覆盖多场次/区间不猜日/变体）。Detail fixtures 实测均有具体时刻。
- **曲目（program）/ 演出者（performers）—— 不能，源端不提供**。
  - Discovery：`program/performers/cast 均 0/50`；`description 0/50`、`content 0/50`（`page_1.json` 实测）。
  - Detail：页面 label 块仅「时间段/参考价/介绍/购票渠道」，**无 节目/演出者/曲目 标签块**（4 个 detail fixture 实测，`program` 命中仅是 HTML 词，非结构化数据）。

**结论**：时间可从 detail 获取；**program 与 performers 是本源的硬性缺失**，任何代码都无法伪造（adapter 诚实留空）。

### 1.4 问题 3：是否存在明确的字段映射/解析缺口？

**唯一的「可行动缺口」是运行方式，不是解析 bug**：
- 真实 11-17 运行是 **DISCOVERY-only**（`BJ_SH_S11_B` 第 79 行明示 "meet-in-shanghai … 0 可推荐（DISCOVERY-only）"；真实 run 未启用 detail bridge）。
- 现有、已测的 **detail bridge 是 opt-in**（`run_leyou_shanghai.py --detail`），能把 时间+价格 合入候选。真实跑未启用 → 330 条全无 time/price。
- **无字段映射缺口**：`parse_date_timer`/`detail_time_map`/`_enrich_candidate` 均正确且经测试；program/performers 因源端无字段而**有意不填**（不是漏映射）。

### 1.5 问题 4：最小修复能否让真实事件达到 VERIFIED + CLASSICAL + 可推荐？

**能（对「有日期 + 详情可对时 + 标题 CLASSICAL」的子集），有实测佐证；但对全量仍受限。**

- detail bridge 达到 VERIFIED 已由 `test_leyou_detail_bridge.py` 实证：`test_enrichment_attaches_time_and_price_to_event` 与 `test_end_to_end_real_fixture_bridge` 均断言 `date + time + price → data_status=VERIFIED`。
- 真实运行 11-17 内可被桥接的候选子集（从 NDJSON 实测量化）：
  - 31 条 dated 事件中 **10 条 dated+CLASSICAL**（7 个去重演出）；
  - 其中 **4 条在推荐窗 [11-17,12-17]**（2026-11-22、11-28、12-05、12-09 四场——含 张楚晗音画钢琴 12-05、扬·利谢茨基钢琴 12-09 等）。若其 detail 页给出匹配的具体时刻，这 4 条可望 VERIFIED+CLASSICAL+INCLUDED。
- **限制**：
  1. 只覆盖 dated 记录（85.6% undated 无法救）；
  2. program/performers 仍为空 → CLASSICAL 仅靠标题判（对已标 CLASSICAL 的标题可过，但无节目佐证）；
  3. 需真实 `--detail` 跑一次确认“时间匹配命中率”（**待核实**；本轮只读不采集）。

**最小修复 = 用现有 `run_leyou_shanghai.py --detail` 重跑一次真实采集**（复用现成 detail bridge 与隔离目录、三态收尾），不新增代码。这是「启用既有已验证能力」，非绕过质量规则。

---

## 2. 最小可修复范围

| 项 | 范围 | 说明 |
|---|---|---|
| 代码改动 | **0 行** | 复用既有 `run_leyou_shanghai.py --detail` + 既有 `enrich_detail` bridge；不改 `sources/leyou_shanghai.py` |
| 运行方式 | 真实跑一次并带 `--detail` | 现 harness 默认 DISCOVERY-only；`--detail` 已是现成开关 |
| 隔离输出 | 全新 audit-dir/out | 不覆盖历史 `.m4_s3_s3_leyou_run_20261117/` |
| 预期产出 | dated+detail可对时+标题CLASSICAL 的少数事件 → VERIFIED | 全量仍多为 undated/无节目 → 不可推荐，如实保留 |
| 验收门槛 | ≥1 条 VERIFIED+CLASSICAL+recommendable+窗内 且 replay complete / SQLite ok | 不达标即不声称已接入，如实报告 |

> 明确边界：**program/performers 无法由任何最小修复补上**（源端不提供）。不编造、不绕过 validate 的 6 字段门槛、不把 UNKNOWN 当可售。

---

## 3. Anticket / SHOAC 对比

| 维度 | Anticket（上海大剧院白标后端） | SHOAC（上海东方艺术中心） |
|---|---|---|
| **真实数据路径是否存在** | ✅ 有网络函数（`fetch_discovery/detail/session`，`_request` GET/POST）；白标 thvendor 后端 | ✅ 有网络函数（`fetch_discovery` POST + `fetch_show_detail` N+1）；`dongyi_probe.py` 曾对 live API 验证 |
| **字段能力** | date/time/venue/hall/price/ticket 全；**`parse_program_metadata` 可取 program+performers**（`_first` 键含 program/programText/repertoire/performer/artist，anticket.py:206-213） | date/time/venue/hall/price/ticket 全；**无音乐元数据**（program/performers/conductor/soloists 恒空，shoac.py:25-26 明示 API 不暴露） |
| **CLASSICAL 判定** | 有 program 文本佐证 → 分类相对可靠 | **标题-only，不可靠**：芭蕾→误判 CLASSICAL、新年音乐会→漏判（S4 实证） |
| **主要阻塞** | ① **无 run harness**（仅 smoke）② 多场馆 appkey/参数需配置 ③ DISCOVERY=PARTIAL（场馆级/共享端） | ① **无 run harness**（仅 smoke）② **无音乐元数据→分类不可靠** ③ city=`上海市` 需 harness 层归一（类 S6/S7） |
| 真实运行产物 | 无 | 无 |
| 价值/成本（S7 判定） | **中**（元数据加分；配置复杂） | **低**（分类不可靠） |

**哪个更值得作为 LeYou 之后下一来源？→ Anticket。**

理由：
1. **唯一能补 program/performers 的上海候选**——这是当前所有上海已评估来源（LeYou/SMH/SHOAC）的共同硬伤，Anticket 的 `parse_program_metadata` 是差异化价值（S7 已记「巴赫」实证可行）。
2. SHOAC 标题分类不可靠 → 即便接入也大概率误灌/漏分（芭蕾当作 CLASSICAL 进推荐是产品级风险），与「不编造、不绕过」原则冲突。
3. 均缺 run harness，但 Anticket 的网络面已具（多场馆 appkey 是配置成本，非架构阻断），投入后可用元数据支撑 CLASSICAL。

> 注：Anticket 的 DISCOVERY=PARTIAL（跨场馆需逐场馆 appkey）与多场馆配置成本是其真实短板（S7 记「真实运行准备成本高于 SMH/SSO」），但仍优于 SHOAC 的分类不可靠。

---

## 4. 上海下一步实施建议（仅建议，不实施）

按「价值 / 成本 / 确定性」排序：

1. **优先：给 LeYou 做一次真实 `--detail` 运行**（0 行代码，复用现成 bridge）。
   - 目的：把「date+time+CLASSICAL 标题」的少数真实事件提到 VERIFIED，量化真实可推荐命中（当前 0 → 可能 3~10 条弱）。
   - 命门：**program/performers 仍缺失**；仅改善很小一块。属「低成本试一次」，不应被当作上海覆盖的主要解。
2. **次选：Anticket 作为 LeYou 之后的下一个上海来源**（需新写 run harness + 场馆 appkey 配置；能补 program/performers，是上海各源中数据完整度最高的增量）。
3. **SHOAC 暂缓**：无音乐元数据 + 标题分类不可靠，接入收益低且有过错分产品风险。
4. **SSO（前述 M6-SSO）**：在 leak **schedule 1125 恢复前暂不可接入**（服务器端阻塞，非代码）；恢复后重跑 real 模式是比 LeYou/Anticket 更强的完整数据来源，可后置复核。

**一次性建议优先级**：LeYou `--detail`（快、0 成本）→ Anticket（补元数据，下一正式源）→ SSO 待 1125 恢复（完整数据，后置）。

---

## 证据不足 / 待核实项（不推测）

1. LeYou `--detail` 真实「时间匹配命中率 / 可达 VERIFIED 的精确条数」——需真实运行确认（本轮只读禁采集）。
2. Anticket `parse_program_metadata` 在真实请求下的实际命中率（S7 记「巴赫」为单条实证，未全量统计）。
3. Anticket 各场馆 appkey 是否均可从公开前端配置获得——需实施期验证。
4. SHOAC 分类误分率未全体统计（天鹅湖/舞姬/新年音乐会 为逐条实证，非全量）。

---

**结论**：LeYou 的 date/time/program/performers 缺失，根因是**源端稀疏**（85.6% 无日期）+ **真实跑未启用 detail bridge**（time 可救）+ **源端根本无 program/performers**（不可救）；最小修复 = `--detail` 一次真实运行（0 代码），只能救「dated+CLASSICAL」子集。上海下一来源**推荐 Anticket**（唯一能补元数据），SHOAC 因分类不可靠暂缓。本排查只读完成，已停止，等待审查。
