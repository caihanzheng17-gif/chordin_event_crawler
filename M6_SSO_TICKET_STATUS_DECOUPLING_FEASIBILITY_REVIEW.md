# M6 — SSO 质量状态解耦可行性审查（Discovery + Detail + scheduleDateList）

- 日期：2026-11-24
- 性质：**纯只读审查**。未发起网络请求；未重跑爬虫/测试；未修改代码/测试/配置/数据/报告/Adapter/Frozen Core/Event Schema/质量规则/recommendation 门禁；未发布、未改 current pointer；未新增数据源；未使用 SHA-256/hash/文件指纹；未绕过 1125 门禁。
- 证据来源：`sources/sso.py`、`models/event.py`、`pipeline/validate.py` / `classify.py` / `quality_flags.py` / `recommend.py` / `recommendation_filter.py` / `sqlite_store.py`、`scripts/run_m4_s3_recommendations.py` / `render_m4_s3_current.py` / `publish_m4_s3_current.py`、`tests/test_sso_adapter.py` / `test_gso_adapter.py`、`fixtures/sso/*.json`、真实运行产物 `.m6_sso_real_run_20261123_115527/audit/*.ndjson`（直读 77 条事件行）、冻结清单 `V13_FREEZE_MANIFEST.md` / `M4_S4_S1_FREEZE_RECORD.md`。
- **结论：三维度（信息完整度 / 逐场售票状态 / 正式推荐资格）在质量规则与 schema 层面**已经解耦**，耦合点仅在** Adapter 自设门禁 `sso.py:298`。**故方案 B 在现有质量规则/冻结边界下可行**（不降已文档化标准、不触碰冻结 Core 与 Event Schema、不改 recommendable 门禁），但它是**产品层面的取舍**（放弃 Schedule 能提供的「逐场枚举完整性 + 同场同日异时刻去歧」两项确证），**不是规则层面的禁止**。详见 §7 裁决。**

---

## 0. 结论提要（判定先行）

| 问题 | 判定 |
|---|---|
| 现成架构中「信息完整度」与「逐场售票状态」是否已解耦？ | **是**（validate/quality 从不因 ticket_status 降级；Event §8 明确二者独立） |
| 「正式推荐资格」是否必须依赖 ON_SALE？ | **否**（`is_recommendable = VERIFIED AND CLASSICAL`，与 ticket 无关） |
| VERIFIED 与 ticket_status=UNKNOWN 并存是否合法/已有先例？ | **是**（GSO 测试 `test_ticket_status_unknown`+`test_data_status_verified` 同事件双断言；SZSO/SZDJY 同模式） |
| 下游 NDJSON/SQLite/推荐输出能否保存 VERIFIED+UNKNOWN？ | **能**（real run 已落盘全部 NEEDS_CHECK；recommendation_filter 规则 3 将 UNKNOWN 留在主表） |
| SSO 现全部 NEEDS_CHECK 的真正原因？ | **Adapter 自设门禁 `sso.py:298`（1125 或 price 缺→NEEDS_CHECK）+ 10 条 None-scope**，**非** quality 规则/Event schema 所致 |
| 方案 A / B / C 何者最符合架构与质量要求？ | **B（最小 Adapter 调整），带明确取舍**；A=现状保真但零价值；C=最侵入（需新存储路径） |
| 是否触碰冻结边界？ | B 仅改 `sources/sso.py`（非 V1.3 冻结 7/7、非任何 M 冻结记录），**不触碰**冻结 Core / Event Schema / recommendable 门禁 / quality 规则 |

---

## 1. 三维度的现状定义与真实归属（核心）

任务要求把以下三件事作为**分别判断**的维度。直读代码后，每一维度在现成架构中的归属如下：

| 维度 | 判什么 | 由谁决定（代码） | 是否依赖 ticket_status |
|---|---|---|---|
| **① 信息完整度/准确度（data_status）** | VERIFIED 或 NEEDS_CHECK | `pipeline/validate.py`：6 字段（event_date/start_time/city/venue/event_name/music_scope）齐全 + scope 有效 → VERIFIED | **否**——validate() 只读这 6 字段，从不读 ticket_status |
| **② 逐场售票状态（ticket_status）** | ON_SALE / SOLD_OUT / NOT_ON_SALE / UNKNOWN… | 各 Source Adapter 如实映射；SSO 仅从 Schedule session（`map_ticket_status`）获得 | 自成一维；Event §8 与 validate 文档明示「event_status 与 ticket_status 独立，且 validate 绝不基于 ticket_status 改状态」 |
| **③ 正式推荐资格（is_recommendable）** | 是否可推荐 | `pipeline/recommend.py`：`data_status==VERIFIED AND music_scope==CLASSICAL` | **否**——ticket_status 只经 `recommendation_filter` 生成 `ticket_label`/`ticket_saleable` 显示，**绝不从主推荐表剔除**；SOLD_OUT/NOT_ON_SALE/CLOSED 也仅离「可售子集」不失身份（规则 6） |

**结构判定：三维度在质量规则与 schema 层面已经解耦。** `validate`、`quality_flags`、`recommend`、`recommendation_filter` 没有任何一处把 ON_SALE 设为 VERIFIED 或可推荐的前提。耦合只出现在 **SSO Adapter 层**（见下）。

---

## 2. 只读逐项核对（任务「二」）

### 2.1 Event V1.1 字段与 ticket_status 语义
- `models/event.py`：`ticket_status: str = TicketStatus.UNKNOWN`（默认；`ALL={ON_SALE, NOT_ON_SALE, SOLD_OUT, FREE_RESERVATION, CLOSED, UNKNOWN}`）；`data_status` 默认 NEEDS_CHECK。
- 文档（§8，event.py:39-41）：**event_status 与 ticket_status 独立（SOLD_OUT 票 ≠ 已闭事件）**——ticket_status 是「购票侧事实」的独立表达，与事件是否可信/可推荐无关。

### 2.2 validate.py / classify.py / quality_flags.py 的实际规则
- `validate.py:23-39`：`REQUIRED_FOR_VERIFIED = [event_date, start_time, city, venue, event_name, music_scope]`；全齐 + scope∈ALL → VERIFIED，否则 NEEDS_CHECK。**不读 ticket_status。**
- `classify.py`：`music_scope` 由 program/performer/title 规则判定，CLASSICAL/MIXED/NON_CLASSICAL/None；**与售票状态、与 Schedule 完全无关。**
- `quality_flags.py`：仅报 `MISSING_*` 标志，**纯派生、永不改 data_status、不含任何 ticket 前提**（quality_verdict 只看 event 本身字段）。

### 2.3 sso.py 中 1125 门禁的作用范围
- 门禁在 **`sso.py:298-299`**（`build_events` 收尾）：
  ```python
  if schedule.temporary_error or price_payload is None:
      event.data_status = DataStatus.NEEDS_CHECK
  ```
  即便 `validate(event)` 已在 `sso.py:292` 判为 VERIFIED，这行也会**覆盖**为 NEEDS_CHECK。两个独立触发条件：
  1. `schedule.temporary_error` ← 1125（`parse_schedule` 见 1125 → `ScheduleResult([], temporary_error=True)`，sso.py:216-220）；
  2. `price_payload is None`（无所谓 1125）。
- **作用范围：仅覆盖 data_status；不碰 event_status/ticket_status/venue 等其余字段。** 当前 1125 全开 → 77 条全部命中条件 1（其中 12 条同时命中条件 2）。**这不是映射缺陷，是 Adapter 作者「无 Schedule 确认即不可信」的正确性选择**（模块 docstring sso.py:3-6 明示 1125 被当作可恢复条件、ticket 置 UNKNOWN）。

### 2.4 推荐资格是否必须依赖 ON_SALE
- **否。** `recommend.is_recommendable`（recommend.py:29-38）= `data_status==VERIFIED AND music_scope==CLASSICAL`。`recommendation_filter` 规则 3：**UNKNOWN 票仍留在主推荐表，标「票务未知」**；规则 4-6：FREE_RESERVATION/ON_SALE 才进「可售子集」，其余（含 UNKNOWN）保留事件身份不剔除。`ticket_saleable` 仅在 `status=="ON_SALE"` 为 True（显示用），**不是筛除条件**。

### 2.5 其他 Adapter 是否已有 VERIFIED + UNKNOWN 合法并存
- **是，且是稳定既有模式。**
  - `sources/gso.py:450`：`event.ticket_status = TicketStatus.UNKNOWN`，随后 `validate(event)`（gso.py:452）。测试 `test_gso_adapter.py::test_ticket_status_unknown`（断言 UNKNOWN）与 `test_data_status_verified`（断言 VERIFIED）——**同一 build 路径，一个断言 ticket=UNKNOWN、一个断言 data_status=VERIFIED**，即 VERIFIED+UNKNOWN 是被测试固定下来的合法组合。
  - `sources/szso.py`（resolve_ticket_status：无状态 token 时恒 UNKNOWN，szso.py:583-593）、`sources/szdjy.py:431`（恒 UNKNOWN）同模式。
  - 结论：**「信息完整（VERIFIED）」与「票态未知（UNKNOWN）」并存不仅有 schema 语义支持，且已有多个生产 Adapter 作为常态输出**——架构从未把二者绑定。

### 2.6 下游是否允许保存这类事件
- **能。** `sqlite_store.py:156-157`：`is_recommendable` 派生列 = `recommend.is_recommendable(Event(**event_json))`（只看 data_status+scope）；`run_m4_s3_recommendations.py` 以 `WHERE e.is_recommendable=1` 读推荐行，ticket_status 照常投影为列。recommendation_filter 把 UNKNOWN 映射为 `ticket_label=票务未知`、`ticket_saleable=False` 并保留 `recommendation_status=INCLUDED`。`render_m4_s3_current.py:350-361` 仅将 ON_SALE 渲染「可售」短语，其余（UNKNOWN/SOLD_OUT…）如实显示自己的标签，**不因票态剔除**。real 运行已将 77 条全部 NEEDS_CHECK 落盘 NDJSON+SQLite → 持久化路径对任何 data_status 均开放。

---

## 3. 方案 A / B / C 比较

### 3.1 现状（方案 A：无 Schedule → 全部 NEEDS_CHECK）

| 维度 | 判定 |
|---|---|
| 是否符合质量标准 | ✅（最保守，零风险） |
| 是否需改代码 | 否 |
| 是否触碰冻结边界 | 否 |
| 是否改变正式推荐结果 | **否（保持现状 0 贡献）** |
| 错/漏/误风险 | 无（全部按住） |

副作用：把 SSO 可靠提供的名称/日期/时间/场馆/节目/票价（77 条字段全、48 条可达 CLASSICAL 可推荐）**全部置于不可见**，直到 1125 恢复。这是「保真但低产出」。

### 3.2 最小 Adapter 调整（方案 B：保留可靠信息、ticket 恒 UNKNOWN、VERIFIED/可推荐按现有规则）

**B 的本质**：把 `sso.py:298` 的 `schedule.temporary_error` 触发臂从「强制 NEEDS_CHECK」调整为「ticket_status 如实 UNKNOWN、data_status 交回 `validate()` 判定」；保留 `price_payload is None` 触发臂不动。**不触碰** Event schema、validate/classify/quality_flags/recommend/recommendation_filter（全部冻结或只读）。

| 维度 | 判定 |
|---|---|
| 是否符合现有质量标准 | **是（不降已文档化标准）**——已文档化的 VERIFIED 门（validate 6 字段）与可推荐门（VERIFIED+CLASSICAL）都**从未包含 ticket_status**；VERIFIED+UNKNOWN 是 GSO/SZSO/SZDJY 既有的合法模式 |
| 是否需改代码 | 是（仅 `sources/sso.py` 一处门禁措辞 + 相应测试断言） |
| 是否触碰冻结边界 | **否**——`sources/sso.py` 不在 V1.3 冻结 7/7（models/event、pipeline/{dedup,identity,event_diff,event_lifecycle,quality_flags,validate}）内，不在任何 M 冻结记录（M3-S1 冻结的是 `sources/szso.py` 即深圳交，非 `sso.py` 上海交） |
| 是否改变正式推荐结果 | **是（增加，不减少）**——见 §4 量化 |
| 错/漏/误推荐风险 | **有明确取舍**：放弃 Schedule 的「逐场枚举完整性 + 同场同日异时刻去歧」两项确证；用 Discovery 拆行 + detail.startTime 兜底（§5） |

### 3.3 方案 C：保留 Schedule 门禁，但把 Discovery 数据另存为独立「非正式候选记录」

| 维度 | 判定 |
|---|---|
| 是否符合现有质量标准 | 依实现而异（候选若不入主推荐链，不违反；但需新建「候选」持久化路径，现无此机制） |
| 是否需改代码 | **是（最多）**——需新增存储/投影路径；`Event` schema 无「候选 vs 正式」槽位 |
| 是否触碰冻结边界 | **高风险**——要么改 Event/schema（冻结），要么新增旁路文件/DB/管道（与现代理旁路制的 `candidate_index` V1.6-B4 重叠但其只消费**已发布** NDJSON，非并行捕获） |
| 是否改变正式推荐结果 | 否（正式链不动；但「候选」不入正式推荐，等于把 48 条可推荐信息仍挡在正式推荐外） |
| 错/漏/误风险 | 新增独立记录可能造成「正式不再见 + 候选另放」的双轨不一致；且 SSO 官方源既然能出真实数据，另存为「非正式候选」是低价值的工作量 |

**裁决：C 是三者中最侵入、最不贴近架构的做法**——架构本就用 `candidate_index` 对**已发布**事件做候选归并，SSO 官方源直接给真实数据却被降级为「非正式候选」既浪费又双轨化。**不支持 C。**

---

## 4. B 若实施的实际影响（只读重算，非实施）

按现有规则（不动 validate/recommend），仅把 `schedule.temporary_error` 臂从 NEEDS_CHECK 拆除（**保留 price 臂**）对 77 条真实事件的推演：

| 情形 | 数量 | 说明 |
|---|---|---|
| 现 all data_status | 77 NEEDS_CHECK | sso.py:298 两臂全中 |
| 若不拆 1125 臂、仅 price 臂生效 | **55 VERIFIED / 22 NEEDS_CHECK** | 67 would-verify 中 12 条无 price → 仍 NEEDS_CHECK；10 条 None-scope 经 validate 恒 NEEDS_CHECK |
| 其中 CLASSICAL（⇒ 可推荐） | **48** | `is_recommendable`=VERIFIED+CLASSICAL |
| 其余 would-verify | 6 MIXED + 1 NON_CLASSICAL | 不可推荐，如实保留 |
| 恒不可推荐 | 10 None-scope + 12 无价格 | 不因 B 而放宽（质量规则不变） |

> 说明：以上按「1125 恢复后」情境（price 臂保留）推演；若 1125 持续、price 正常，B 仍只能让 55 条（48 可推荐）达 VERIFIED，因 price 臂独立。**B 在任何情境下都不会把 12 条无价格、10 条 None-scope 提为可推荐**——这两类严格保留 NEEDS_CHECK，不降低质量。

**B 改变正式推荐结果的唯一方式是「新增正确的可推荐事件」**（从 0 → 至多 48），**不改变任何既有事件的可推荐性**，也不移除任何现有推荐。这与「不降低质量」相容，但**确实改变正式推荐产出** → 属于需走设计-审查流程的产品改动，非无损旁路。

---

## 5. 特别核对：报告矛盾（任务「四」）——三维度不混淆

本任务背景列举：一边说「Discovery 的 startTime 已精确到分钟」，另一边又说「精确到日时刻细化仍依赖 Schedule」。直读代码与数据后，这不是矛盾，而是**三个层次被合并叙述**。明确区分：

| 层次 | 谁提供 | 现状 | 与 Schedule 的关系 |
|---|---|---|---|
| **(a) Discovery 每条具名演出的开演时间** | `detail.startTime`/`Discovery.startTime`（精确到 `HH:MM`，77/77 非空；65/77 日期与名称内嵌日期吻合） | ✅ 可靠、独立 | **不依赖** Schedule |
| **(b) 同一项目下全部场次的枚举完整性** | 权威枚举 = `listSchedule` 的 session 行；1125 下退化为「Discovery 拆行」兜底 | ⚠️ Discovery 已按每场拆 id（（一）（二）（三）/screening），但**发现完整性=UNKNOWN**，不能证明覆盖 100% 场次 | **依赖** Schedule 作权威枚举器 |
| **(c) Schedule 返回的逐场时间 + 逐场售票状态** | `listSchedule`：每场 `playDate`/`playTime`/`allowBuy`/`usedStatusMsg`（fixture `schedule_21756.json` 实证含单场 `playTime=19:30`、`usedStatusMsg=已约满`、`allowBuy=Y`） | 被 1125 锁死 | **唯一权威来源**（`listScheduleByDate` 同族亦 1125） |

**关键代码细节**：`build_events` 的 `start_time = _time_part(detail.start_time)`（sso.py:255）——**永远取自 detail，不取 schedule row 的 `playTime`**；schedule row 只用于 `event_date`（playDate）与 ticket 状态（`map_ticket_status`）。因此：
- **任何一条 Discovery 已列出的具名演出，其开演时间（a）由 startTime 精确给出，不欠 schedule。** 这是「Discovery 精确到分钟」的真实含义。
- **但「某节目是否存在同日异构的多场次」（同一 program 同一天 14:00 与 19:30 两场）无法由 Discovery 判出**（Discovery/Detail 各只含单 startTime），只有 `listSchedule` 的多 session 行才能权威枚举并去歧——这正是「精确到日日时刻细化仍依赖 Schedule」的真实含义（b/c 层次）。
- 与(a)不矛盾：(a) 对**已存在的那一行**是精确的；(b)(c) 管的是「是否还有别的行、以及每行是否在售」——后者确实依赖 Schedule。

**结论**：任务点名的「矛盾」实为 (a) 与 (b)+(c) 的层次混淆；三者本就分别成立，不存在一句对一句错。

---

## 6. 错场次 / 漏场次 / 误推荐风险（B 情境下的诚实清单）

| 风险 | 是否由 B 引入 | 证据 / 缓解 |
|---|---|---|
| 误合并成错误日期 | 否 | `make_event_id` 以「日期+时间+名称+场馆」作 F-id，77 条 event_id 全唯一 0 重复；Discovery 把多场次拆独立行 → 各成独立事件 |
| 漏场次（多场次塌缩为单事件） | **是（B 的真实代价）** | 1125 下每 program 只产 1 事件取 detail.startTime；Discovery 对「同日异构」不会拆行 → 同日第二场不被表示。需 owner 接受「对 certain 演出的日期/时间可靠，但对同日多场次枚举不保证完整」 |
| 误推荐（把在本不该推荐的事件提为可推荐） | 低且有屏障 | B 只影响 data_status；10 条 None-scope、12 条无价格、6 MIXED/1 NON 仍不可推荐；48 条 CLASSICAL 是程序级字段完整的事件，无程序则不致误 |
| 把票态虚标 | 否（如实 UNKNOWN） | ticket_status 恒 UNKNOWN，不经 ON_SALE 虚标；`ticket_saleable` 恒 False |
| 取消/延期误标 | 否 | HR-3 `apply_lifecycle` 仍把「取消/延期」标题降为 NEEDS_CHECK（测试 `test_cancel_marked_title_is_not_recommendable`） |

B 的净风险集中在**「同日多场次的枚举完整性与异时刻去歧」被放弃**——这正是 sso.py:298 门禁的原始意图。判定是否接受该取舍属产品决定，**不属规则禁止**。

---

## 7. 最终裁决

### 7.1 三维度可否分别判断
**可以，且架构已经这么做。** `validate`/`quality_flags`/`recommend` 从未把 ticket_status 设为 VERIFIED 或可推荐的前提；Event §8 明示 event_status 与 ticket_status 独立。**唯一把三者绑死的地方是 SSO Adapter 自设门禁 `sso.py:298`**——它把「无 Schedule」这一个条件（影响的是「逐场售票状态」与「逐场枚举完整性」，即维度②及(b)(c)）擅自升级为「整条事件不可信」（维度① NEEDS_CHECK 并连带维度③不可推荐）。

### 7.2 A / B / C 何者最符合现有架构与质量要求
**B 最符合。**
- **A**：现状保真、无风险，但把维度①的可靠成果（77 字段全、48 可推荐）全部埋没，直到外部 1125 恢复——不是架构问题，是「等」的策略。
- **B**：唯一不动冻结 Core/Event Schema/质量规则/recommendable 门禁、只动**非冻结 Adapter** 的选项；让维度①③按既有规则自然成立，维度②如实 UNKNOWN。**不降已文档化质量**（VERIFIED 门从未含 ticket），VERIFIED+UNKNOWN 是 GSO/SZSO/SZDJY 既有生产模式。
- **C**：最侵入，需新建「候选」持久化/投影路径，双轨化，与 `candidate_index` 职责重叠，且不把可靠信息送进正式推荐。

### 7.3 B 是否可行，具体阻碍是什么
**B 在现有规则下可行**（可分离维度①③与②而**不触碰任何冻结/质量/推荐门禁**）。它不违反已文档化质量标准的任何一条。

但必须如实列出的「阻碍/代价」（不是规则禁止，而是门禁原本要保证的确证被放弃）：
1. **逐场枚举完整性**不再被保证（Discovery 发现完整性=UNKNOWN；同日异构多场次可能漏）。
2. **逐场时刻去歧**（同 program 同日多 startTime）无法由 Discovery 判出，需 Schedule。
3. **逐场售票态**恒 UNKNOWN——这本身符合模型，但用户若期望「可推荐=可购票」，则需明确「可推荐」不等于「在售」。
4. **改变了正式推荐产出**（0 → 至多 +48 CLASSICAL），因此需走里程碑设计-独立审查流程，**不算无损旁路**。
5. 触发一次真实运行以核对 48 条推荐无同名/无跨源重复（本任务只读，未运行，规约外）。

> 若 owner 判定「宁可等待 1125 恢复、保持 SSO 暂不产出」，则维持 A；若判定「可靠信息应可被既有推荐机制正常呈现，票态如实 UNKNOWN」，则 B 是唯一符合架构的路径。

---

## 8. 执行边界声明
本任务严格只读：未发请求、未重跑、未改任何文件（含本报告外的一切）；未改 Event Schema/冻结 Core/质量规则/recommendation 门禁；未绕 1125；未发布/未改 current pointer；未用 hash/指纹。报告为唯一新产物。已完成并停止，等待独立审查。
