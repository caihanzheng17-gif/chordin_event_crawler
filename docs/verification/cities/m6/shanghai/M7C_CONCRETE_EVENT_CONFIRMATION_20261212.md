# M7-C 验证报告：G1/G2 Concrete Event 确认条件与推荐损失验证

- 日期：2026-12-12（**2026-12-13 实施 M7-D 时按 Owner 指示做统计口径修正**：① R1-R3 满足数量＝G1 42 项而非 46；② G2 不满足 R2，不计入 G1 fallback 触发；③ 22826 当前可参加推荐增量重算（其 12-12 19:30 已过，当前=0）；④ 区分 Discovery 首场事实与多日逐场事实。本报告就地修正，不另建重复报告。）
- 前置：M7-B（`456170c`）、M7-A/Eifman（`0e77b54`）。
- 性质：**只读优先的定向验证**（复用已批准 Anticket 上海大剧院/大歌剧院共享后端 + 1125 fallback）。**初稿未实施任何代码修改**；M7-D 依此做受控最小实施（见下文）。
- 交付：本报告 + `docs/README.md` 索引；**无代码改动，故无待推送提交**。等待 Owner Review。

---

## 结论速览

- **G1（42 项）**：全部满足"Discovery 具备具体非占位 startTime + 全发布元数据 + 显式 startTime 请求真实返回 1125"。现有 `discovered_show_fallback_events` 一旦被触达，已能产出**完整 Event V1.1 对象**（VERIFIED / CLASSICAL / venue_hall / city / price / ticket=UNKNOWN），**无需任何字段补全**。缺口仅是"空枚举时 fallback 不可达"。
- **G2（4 项）**：根因非 Frozen Core / 推荐门槛排除，而是**快照时点 + 分类门槛**；其中 22794 已在 Event 层（12-10 input），仅因 scope=None 未过推荐门槛。**G2 当前可推荐增量 = 0**（唯一 CLASSICAL 的 22870 在未来窗口 02-26）。
- **C3 离线增量（严格现有标准）**：**达候选安全条件（R1-R3）的仅为 G1 的 42 项**（G2 四项有真实 session 日期，不满足 R2 干净空枚举，不计入 G1 fallback 触发条件）；其中 CLASSICAL=5（22626/22826/22828/22837/22870）。
- **22826 当前可参加推荐收益需重算**：报告最初写"当前窗口(12-12..01-11)内 CLASSICAL=1（22826 @12-12，就在今天）→ 潜在新增 recommendable = 1"。**该论断在报告定稿时点已失效**：22826 演出时间＝2026-12-12 19:30，当前时间（13 日）已晚于其开始，**不得计为当前可参加推荐增量**。实际可参加增量＝0；未来可参加 CLASSICAL 另有 **合计 4 项**（G1 +3：22626 01-30 / 22828 02-10 / 22837 02-11；G2 +1：22870 02-26）待窗口到达。
- **首场事实 vs 多日逐场事实**：fallback 保留的是 **Discovery 行自带的单一首场事实**（Discovery startTime 描述的是一场具名演出），**不代表/不枚举该节目的多日逐场事实**。多日档期（如 G2 22454 有 13 个日期）仅能经 ticket 接口逐场枚举，fallback 只产出 Discovery 首日一场。

---

## 第一部分：G1 逐项核验（42 项）

### 1.1 方法

真实重抓 Discovery（50），对 42 项逐一抓取原始 `startTime/endTime/minPrice/maxPrice/supportSeat/venueId/addtime`、session 枚举原始返回、显式用 Discovery startTime 调 `fetch_sessions` 的结果。全部 42 项可复现证据统一如下（逐项差异仅 date/venue，见 1.2 表）。

### 1.2 统一证据（代表性逐项，均可复现）

| program | Discovery startTime | endTime | minPrice-maxPrice | supportSeat | session 枚举接口 | 显式 startTime→fetch_sessions | 音乐 scope |
|---|---|---|---|---|---|---|---|
| 22826 歌剧《义勇军进行曲》 | **2026-12-12 19:30** | 12-13 | 180-480 | Y | `errcode=0000 data=[]` | **1125 业务繁忙** | **CLASSICAL** |
| 22803 Eifman（已知） | 2026-12-09 19:30 | 12-18 21:20 | 180-1080 | Y | `errcode=0000 data=[]` | 1125 | None |
| 22823 芭蕾舞剧《胡桃夹子》 | 2026-12-24 19:30 | 12-27 21:20 | 80-680 | Y | `errcode=0000 data=[]` | 1125 | None |
| 22752 舞剧《咏春》 | 2026-12-18 19:30 | 12-20 21:30 | 180-880 | Y | `errcode=0000 data=[]` | 1125 | None |
| 22626 克莱德曼钢琴 | 2027-01-30 19:30 | 01-30 22:30 | 280-1280 | Y | `errcode=0000 data=[]` | 1125 | **CLASSICAL** |
| 22828 民族乐团《迎财神》 | 2027-02-10 19:30 | — | — | Y | `errcode=0000 data=[]` | 1125 | **CLASSICAL** |
| 22837 民族乐团《十二生肖》 | 2027-02-11 14:00 | — | — | Y | `errcode=0000 data=[]` | 1125 | **CLASSICAL** |
| 22825 新年音乐会 | 2026-12-20 14:30 | — | 180/… | Y | `errcode=0000 data=[]` | 1125 | None |
| 21973 脱口秀 | 2025-08-30 19:45 | 12-31 20:55 | 19-49 | N | `errcode=0000 data=[]` | 1125 | None |
| …（其余 33 项同理：具体时刻 start、endTime、minPrice≥0、seat=Y/N、`errcode=0000 data=[]`、显式 1125） | | | | | | | |

**整个 42 项 G1 无一是 00:00:00 占位**（占位占位项 21356 属 E 类，不在 G1）；**无一缺失 price/seat**。全部显式 startTime 请求返回 1125。

### 1.3 安全边界逐项验证（候选条件，非批准）

| 受控条件（任务 §二） | 对 G1 的验证结果 |
|---|---|
| ① Discovery 具体且非占位 startTime | ✅ 42/42 全部为具体时刻（HH:MM 非 00:00） |
| ② endTime 满足 Event V1.1 | ✅ Event 模型不要求 endTime（仅 event_date/start_time，见 `models/event.py`），Discovery endTime 不构成障碍 |
| ③ 原始 Discovery 可追溯 | ✅ 均有原始 JSON（`id/cnName/startTime/minPrice/maxPrice/supportSeat/venueId/addtime`） |
| ④ session 枚举正常返回空列表 | ✅ 42/42 `errcode=0000 success=True data=[]`（干净空，非异常/解析丢失） |
| ⑤ 显式具体 startTime 请求真实返回 1125 | ✅ 42/42 均 `Anticket business code '1125': 业务系统繁忙` |
| ⑥ 不允仅凭空日期触发 fallback | ✅ 需同时满足 ④+⑤（空枚举 **且** 显式 1125）才可；空枚举单证不够 |
| ⑦ ticket_status 不升级，保持 UNKNOWN | ✅ 现有 fallback 固定 `ticket_status=UNKNOWN` |
| ⑧ 不推算演出时间 | ✅ 用 Discovery startTime 原样，不推断 |
| ⑨ 不把项目日期转场次日期 | ✅ 以 Discovery 行自带具体 startTime 为准，非窗口/城市推断 |

**关键验证**：现有 `discovered_show_fallback_events(detailed, metadata)` 一旦被触达，产出的是**完整 Event V1.1 对象**（抽样 22826/22626 展示：`event_name/music_scope=CLASSICAL/event_date/start_time/city/venue/venue_hall=红厅(大剧场)/program 全量/ticket_price=¥180-480/ticket_status=UNKNOWN/data_status=VERIFIED/source=anticket`）。**无需任何字段补全即可满足 Event V1.1 与 VERIFIED**。

### 1.4 生成 Concrete Event 尚需满足（对照 Event V1.1）

按 `models/event.py` + `build_event.py`，Concrete Event 必需字段：`event_id`（dedup 指纹，已由 fallback 生成）、`event_name`、`event_date`（ISO）、`start_time`、`city`、`venue`、`source`。可选：`venue_hall/performers/program/ticket_price`（fallback 已给 venue_hall 与 program）。`data_status` 需 VERIFIED（fallback 已置 VERIFIED）。**G1 唯一缺口 = fallback 可达性**（触发点），非数据完整性。

---

## 第二部分：G2 四项根因分析

### 2.1 事实（真实 session 数据 + fallback 事件）

| program | session 枚举数据（本批） | 进入 Event 流程? | 生成 Event? | fallback 事件字段 | 其它来源/Event 层覆盖 |
|---|---|---|---|---|---|
| 22454 剧院魅影 | 13 日期（12-13..12-27） | ✅ 进入（dates 非空→按日 query） | 正常按日遇 1125→fallback 保留 1 | date=**09-29**(Discovery季首日) scope=**NON_CLASSICAL** VERIFIED | **不在** M4 输入/推荐 |
| 22794 巴黎圣母院 | 2 日期（02-08/09） | ✅ 进入 | 1125→fallback 1 | date=02-08 scope=**None** **NEEDS_CHECK** | ✅ **已在 12-10 M4 anticket 输入**（scope=None→未过推荐门槛） |
| 22870 大型原创歌剧《南迁》 | 2 日期（02-26/27） | ✅ 进入 | 1125→fallback 1 | date=02-26 scope=**CLASSICAL** VERIFIED | **不在** 12-10 输入（快照前瞻） |
| 22869 灵魂摆渡 | 3 日期（03-05..07） | ✅ 进入 | 1125→fallback 1 | date=03-05 scope=**NON_CLASSICAL** VERIFIED | **不在** 12-10 输入 |

### 2.2 根因定位（逐项，非推测）

- **G2 都能进入 Event 创建流程并产出 fallback Event**（`fetch_session_dates` 返回真实日期 → 按日 `fetch_sessions` 抛 1125 → fallback 触发）。**Frozen Core 未排除它们**。
- **是否进入 M4 推荐结果取决于三层**：
  1. **快照时点**：正式 M4 anticket 输入 NDJSON 生成于 `20261210-145414`（12-10），当时只枚举到 5 条（含 22794/22795/22782/e98）。**22454/22870/22869 在 12-10 快照中根本未出现**（本批 12-12 真实 Discovery 才枚举到）→ 非推荐门槛排除，而是**快照前瞻/枚举不完整**。
  2. **分类门槛**：22794 在 12-10 输入中 `music_scope=None / data_status=NEEDS_CHECK`（其 detail program 文本不触发 CLASSICAL）→ **被推荐门槛（is_recommendable=VERIFIED+CLASSICAL）过滤**，未进推荐结果。这**不是 Frozen Core bug**，是标准过滤。
  3. **scope 判定**：22454/22869 为 NON_CLASSICAL（音乐剧），22870 为 CLASSICAL。
- **M7-B 对 22794 的"未覆盖"归类需修正**：22794 **已在 12-10 M4 anticket 输入**（名差 "[上海大剧院]" 前缀导致 M7-B 精确名匹配漏判）。其未进推荐结果 = CLASSICAL 门槛正确过滤。

### 2.3 结论

**G2 的推荐损失 = 快照时点遗漏（3 项）+ 分类门槛（22794）**，均非确认能力缺陷，也非 Frozen Core/推荐门槛 bug。**G2 当前可推荐增量 = 0**（唯一 CLASSICAL 的 22870 在 02-26，未来窗口；22794 已获 Event 层覆盖但非 CLASSICAL）。

---

## 第三部分：候选安全 fallback 条件（供 Owner 决策，非批准）

针对 G1 的"让 fallback 在该场景可达"的**最保守候选边界**（仅验证其必要性，不改码）：

```
触发条件（需同时满足，缺一不可）：
  R1. Discovery 行携带具体且非占位 startTime 的完整时刻（HH:MM != 00:00）
  R2. fetch_session_dates(pid) 返回干净空列表（errcode=0000, success=True, data=[]）
  R3. 用该 Discovery startTime 显式 fetch_sessions(pid, date) 真实返回 1125（业务繁忙）
  R4. 仅当 R1∧R2∧R3 才调用 discovered_show_fallback_events(detailed, metadata)
保留语义：
  R5. 产出 1 event @ Discovery startTime，ticket_status=UNKNOWN（绝不升级）
  R6. 不推算、不补场次；多日期档期仅代表 Discovery 首日
禁止：
  R7. 00:00:00 占位 startTime（G3 类 21356）一律不触发
  R8. 仅空枚举（无显式 1125）不得触发
```

**验证结论**：R1/R2/R3 在 42 项 G1 全部可复现成立；R5/R7/R8 与现有 `discovered_show_fallback_events` 实现一致（它已固定 UNKNOWN、拒占位、只吃 Discovery startTime）。R4 是本候选边界唯一新增逻辑（把触发点从"按日枚举抛 1125"扩展到"空枚举 + 显式 1125 复核"）。

---

## 第四部分：C3 离线模拟推荐增量（写临时、不写正式 DB）

严格沿用现有 `is_recommendable=VERIFIED+CLASSICAL`、当前窗口 `today(12-12)..+30(2027-01-11)`：

| 指标 | 数量 | 明细 |
|---|---|---|
| **G1 满足候选安全条件（R1-R3）** | **42/42** | **仅 G1**。**G2 四项（22454/22794/22870/22869）有真实 session 日期，不满足 R2 干净空枚举，不计入本触发条件**（其 DID 触发的是"按日枚举遇 1125"的既有 fallback 路径，而非本 G1 空枚举复核路径） |
| G1 中 CLASSICAL | **4** | 22626、22826、22828、22837（G1 内无 22870，22870 属 G2） |
| G1+G2 合计 CLASSICAL | 5 | G1 4 项 + G2 22870 |
| 当前窗口内、且**未过演出开始时间**的 G1 CLASSICAL（**可参加推荐增量**） | **0** | **22826 定稿时点为 2026-12-12 19:30，当前时间（13 日）已晚于其开始**，不得计为当前可参加推荐增量 |
| 未来窗口 CLASSICAL（待窗口到达才可推荐） | **4** | G1：22626 01-30 / 22828 02-10 / 22837 02-11（**3 项**）；G2：22870 02-26（**1 项**）；合计 4（**22826 12-12 已过演出开始，不入未来窗口**） |
| 可能形成 Concrete Event（fallback 可达即成；fallback 保留 Discovery **首场事实**） | G1 42 | 每项 ≤1 event @ Discovery startTime；**不枚举多日逐场**，ticket_status=UNKNOWN |
| G2 四项实际可恢复（当前） | **0** | 22870 CLASSICAL 但 02-26 未来窗口；其余 NON_CLASSICAL/None |

- **首场事实与多日逐场区分的修正口径**：上述"可能形成 Concrete Event = G1 42 项"指 fallback 仅保留 **Discovery 首场事实**（每项 1 event、ticket=UNKNOWN）。**多日期档期的逐场事实**只能经 ticket 接口枚举补全，**不在本 fallback 范围内** —— G1 为空枚举，无逐场来源；G2 虽按日枚举到多日期并触发既有 fallback，但其 fallback 结果同样是 **仅 Discovery 首日一场**（见 2.1 表：22454 date=09-29、22794 date=02-08、22870 date=02-26、22869 date=03-05，均为 Discovery 季首日），其余日期的逐场事实未生成。
- 上述即严格现有口径、只读/临时模拟；**不修改任何分类/推荐标准**。

---

## 第五部分：可能涉及的最小代码修改范围（仅范围界定，不实施）

若 Owner 决定采纳候选边界（G1 fallback 可达），最小改动面为 `scripts/run_anticket.py` 的 `_collect_events_real`：
- 在 `dates == []` 分支，追加"用 Discovery startTime 显式 `fetch_sessions`，若真返 1125，则调用 `discovered_show_fallback_events`"的兜底（对应 R4）。
- **不改** `chordins_core/sources/anticket.py` 的 `discovered_show_fallback_events` 本身（已满足 R5-R8）。
- **不改** Frozen Core、Event V1.1、M4、推荐标准、正式数据/current_run。

（本任务不实施；此为范围界定。）

---

## 第六部分：风险与回归测试要求（仅建议）

| 风险 | 说明 | 建议回归 |
|---|---|---|
| 误触发（空枚举但非真场次） | R3 显式 1125 复核降低误判；但仍依赖"1125=业务繁忙"语义 | 需断点：仅 Discovery 具体时刻 + 显式 1125 才保留 |
| 多日期档期只取首日 | fallback 产出 1 event@Discovery startTime；实际演出多日未逐场入 | 明确语义：Representation=Discovery-confirmed 单场，不伪造逐场 |
| ticket 误标 | fallback 已固定 UNKNOWN，无升级路径 | `test_anticket_ticket_decoupling` 覆盖 1125→UNKNOWN、无场次→0 |
| 占位日期 | 00:00:00 绝不触发（R7） | 新增 1 断点测试：占位 startTime + 空枚举 + 无显式日期 → 0 event |
| scope 影响 | 仅 CLASSICAL 进推荐，其余 30 None / 11 NON_CLASSICAL 不推荐（符合标准） | 断言 22826 进、22772/22752 不进 |

回归基线：当前全量 ~1982+ passed；新增触发条件测试应只增不改。

---

## 第七部分：明确的 Owner 决策事项

1. **是否采纳候选安全边界（G1 fallback 可达，R1-R8）**：即"空枚举 + 显式 startTime 返 1125"触发 fallback。**收益口径修正（本次实施前）**：在定稿时点，"当前可参加推荐增量"已非 +1 —— 22826（12-12 19:30）在当前时间（13 日）已属过去，**当期可参加增量 = 0**；未来窗口另有 **G1 3 项 CLASSICAL（22626 01-30 / 22828 02-10 / 22837 02-11）+ G2 1 项（22870 02-26）= 合计未来窗口 4 项**（**G1 CLASSICAL 总数 4＝22626/22826/22828/22837，其中 22826 已过演出开始，不入未来窗口**）待窗口到达后可成为受控增量。收益**当前为 0、未来窗口 G1 +3 / 合计 +4（含 G2 22870）**；风险=R3 语义依赖 + 多日只取首日。**收益需按"当前 0 / 未来窗口 G1 +3 / 合计 +4"口径重新权衡**。
2. **快照完整性（G2 3 项 22454/22870/22869 未进 12-10 M4 输入）**：属正式采集/发布流程而非本适配层缺口，转正式采集评估（补抓 12-12 之后逐场）。
3. **22794 的 Event 层覆盖已存在但 scope=None**：维持现有 CLASSICAL 门槛不放宽（符合标准）；如需其可推荐，需其 detail 文本分类修正，非本层范围。
4. **是否需要"快照前瞻"记录**：可选低成本改进（run 层标记"Discovery-confirmed but session-enum empty"），供审计不静默。

---

## 边界与合规确认

- 未修改 Frozen Core / Event V1.1 / M4 / 正式数据 / current_run；未新增 Adapter / 架构层；未升级 ticket_status；未跨来源合并；未推算场次。
- 一切结论基于真实返回可复现证据；临时文件已清理；Git 未推送。
- 保护提交 `0e77b54`、`456170c` 及未跟踪架构计划文件。
- 未实施任何代码修改；本报告为只读验证交付。
