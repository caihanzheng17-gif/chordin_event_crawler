# M6 SHOAC Program 最小补全：改动验收验证

- 日期：2026-12-02
- 性质：**只读验证**（不改代码/测试/fixture/Frozen/推荐规则/发布/current_run/归档/Notion）
- 对象：SHOAC program 最小补全改动（`sources/shoac.py`、`scripts/run_shoac.py`、`tests/test_shoac_program_enrichment.py`、3 个真实 project-detail fixture）
- 交付指针：`M4_S3_CURRENT/current_run.json` 未动（`20261201-201121-900717`），未发布。

---

## 0. 执行方式与证据来源（可复现）

验证脚本全部用真实 fixture + 真实 live API（只读、低频），不使用会污染交付的写操作。关键证据：

- 真实 project-detail fixture：`fixtures/shoac/project_detail_{1324677180130902016,1317843831251361792,1291426021638946816}.json`（星河旅馆 / 探索俄罗斯·柴科夫斯基之夜 / 跨年专场，**均为 live API 原样保存**）。
- live show-detail 取证：对两个 program-bearing project 各发 1 次 `GET /good/shows/old/{projectId}`（只读）→ 两者均返 `showInfoDetailList=[]`、`productStatus=07`（下架/已过）——见 §2。
- 对照走完整链路：`parse_show_detail_to_events → build_event → validate → apply_lifecycle → recommend.is_recommendable → recommendation_filter.classify`（today=2026-11-27 与 2026-12-02 两档）。

---

## 1. 真实节目内容对事件状态的影响（逐字段 A/B）

A = program=None；B = program=真实提取内容（星河 / 柴科夫斯基两组分别注入）。

**关键前提（决定当前交付可观察性）**：当前唯一能产出事件的在售项目是「跨年专场」`1291426021638946816`，其 project-detail 的 `projectDesp` **没有 `曲目`/`演出曲目` 标题**（仅 3 条 `*` notice，831 字符）→ `extract_program` 返回 None → **B == A**（无任何变化）。两个 program-bearing project（星河 `13246…`、柴 `13178…` 的 show-detail 现返 0 场次、`productStatus=07`）→ **本轮 run 不产出事件**。

因此：**在当前交付数据上，program 补全不改变任何真实事件的字段** —— 改动是**能力/潜伏态**，不在当前 610 observation / 99 recommendable 上产生任何可观察增量。

为回答“若发生会怎样”，用同一真实 show-detail（跨年 3 个真实 session）+ 注入真实提取的 program 做机制验证：

### 1a. 真实 session（事件日期 2026-09-20/21/22，均为过去）

TODAY=2026-11-27 与 2026-12-02 两档结果一致：

| case | program | data_status | music_scope | is_recommendable | is_info_rich | cls status | ticket |
|---|---|---|---|---|---|---|---|
| A(none) | None | NEEDS_CHECK | None | 0 | 0 | OUTSIDE_WINDOW | ON_SALE |
| B(星河) | 星河13曲目 | NEEDS_CHECK | None | 0 | **1** | OUTSIDE_WINDOW | ON_SALE |
| B(柴) | 4协奏曲 | **VERIFIED** | **CLASSICAL** | **1** | **1** | OUTSIDE_WINDOW | ON_SALE |

### 1b. 构造的在窗 session（仅把 date 投影到 2026-12-15；venue/status/price 不变，TEST 用，非交付物）

| case | data_status | music_scope | is_recommendable | cls status | **INCLUDED** |
|---|---|---|---|---|---|
| A(none) | NEEDS_CHECK | None | 0 | INCLUDED | **否**（上游 is_recommendable=0 拦截） |
| B(星河) | NEEDS_CHECK | None | 0 | INCLUDED | **否** |
| B(柴) | VERIFIED | CLASSICAL | 1 | INCLUDED | **是** |

### 明确回答逐项问题

1. **是否仅发生质量分类变化？** 否。变化 = program 内容 + `is_info_rich`（0→1）；且**仅当真实内容证明 CLASSICAL 时**才连带升 `data_status`→VERIFIED、`music_scope`→CLASSICAL。星河（合唱套曲）内容**不**改变分类（classifier 对合唱-only 正确返回 None，未误标）。
2. **NEEDS_CHECK→VERIFIED？** 有，仅 B(柴)：真实柴科夫斯基协奏曲内容正当触发。星河/None 均保持 NEEDS_CHECK。
3. **music_scope None→CLASSICAL？** 有，仅 B(柴)，由真实曲目文本驱动。星河保持 None（正确，非伪造类目）。
4. **is_recommendable 0→1？** 有，仅 B(柴)，随 VERIFIED+CLASSICAL 而升。
5. **推荐/INCLUDED 状态变化？** **有**（构造在窗场景）：A/B(星河) 均被上游 `is_recommendable=0` 排除出交付；B(柴) 在窗 → **INCLUDED=True**。即 program 补全可将“不可推荐(排除)”→“INCLUDED 入链”，**但只发生在真实内容证明古典、且 session 在 30 天窗内**时。当前交付因无此类在售项目而 0 变化。
6. **ticket_status 意外改变？** **无**。所有 case ticket 恒 ON_SALE，program 不触票态（代码与结果双确认）。

**event_id / F-id / P-id / dedup 不变**：所有 A/B 同一 session 的 `event_id` 相同（program 不在 identity fingerprint；测试 `test_program_does_not_change_identity_or_dedup` 亦覆盖）。**注意**：event_id 不变 ≠ 推荐/INCLUDED 不变——见问题 5，二者明确区分。

---

## 2. 产品语义判断

Chordins 原则对照：
- **真实具体场次优先**：program 补全不建场次、不改场次，只在既有真实 session 上补充真实曲目，不新增/不伪造场次。✓
- **真实节目单是有效古典证据**：B(柴) 的 NEEDS_CHECK→VERIFIED+CLASSICAL 正是把缺失证据（无 program → classifier None）补成真实证据后的正当升阶；**这是启用真实证据，不是压制旧分类**。✓
- **不伪造节目/不推断票态**：`extract_program` 无标题/空块/畸形→None（如实）；星河合唱-only 未臆断 CLASSICAL；ticket_status 恒未动。✓
- **不为维持旧分类压制真实证据**：未因“想保持 NEEDS_CHECK”而丢弃真实柴科夫斯基节目——B(柴) 如实升到 VERIFIED+CLASSICAL。✓ 同时未因“想多推”而把星河合唱误标古典（classifier 未被篡改）。

**结论**：当前变化属于**真实证据带来的合理升阶**，完全在 program 补全预期范围内；未越界到表演者提取、票态推断、classifier/推荐规则改动。

**对“不得笼统描述为仅补充字段”的响应**：本验证已**明确列出**：program 补全在真实证据为古典、且场次在窗时，可将事件从“排除（unrecommendable）”**实际推入 INCLUDED**。当前交付未发生该跃迁的唯一原因是**现实数据中不存在同时满足（在售 session + projectDesp 含曲目）的项目**——是数据时机问题，非实现缺陷。

---

## 3. 全量测试两个失败的基线核对

**仓库无 git**（快照追踪）。基线核验采用三重证据：

1. **静态隔离（最强、决定性的）**：我的改动集合恰为 `{sources/shoac.py, scripts/run_shoac.py, tests/test_shoac_program_enrichment.py, 3 fixtures}`。两个失败测试 `test_m4_s4_s2_read_current.py`、`test_source_provenance.py` 及其被测代码 `sources/ncpa.py`/发布读取层**均不 import/不引用 shoac 或 run_shoac**（grep 核实）。故我的改动**不可能**引入或改变这两个失败→它们在改动前后行为一致（与“改动前”等价）。
2. **失败内容定位**：
   - `test_m4_s4_s2_read_current.py::test_success_via_frozen_publisher`（L170）：`assert res["counts"]["on_sale_observed"] == 1` 得 `0`。测试用冻结的 szso 事件 + 运行时 `today` 的 **日期漂移** 导致不在窗/不在售，与内存记录的既有“日期漂移”基线一致；纯 M4-S3 发布读取路径，唯一失败记录 **30 处**于历史报告。
   - `test_source_provenance.py::test_ncpa_carries_verified_concert_hall_url`（L67）：断言旧 `/ycxm/` 前缀，adapter 现产 `/ycgp_220/`——是 **M6 NCPA source_url 修复**（把死链 ycxm 换为官方栏目链）引入的既有测试-代码漂移；`sources/ncpa.py` 本次未动。
3. **历史基线文档**：多份 prior 报告（M4/M5 系列、M7 交付报告）均记录这两项为既有失败/漂移；本次全量 1565 passed / 3 skipped / 2 failed = 报告基线 1553 passed / 3 skipped / 2 failed **恰好 +12（新增测试）**，二失败名单与基线完全一致。

**明确标记**：因无 git，无法提供“字节级改动前快照回放”，故基线以「静态隔离 + 失败根因 + 历史文档」三重证据支持，**非**仅凭“历史已知问题标签”。此三项证据相互独立且指向同一结论：两失败为既有、与本次无关。

---

## 4. 最小范围检查（仅限本次改动相关）

| 检查项 | 结果 |
|---|---|
| detail 请求每个 project 仅一次 | ✓ 离线 seam `_project_detail` 按 project_id 键控 dict；real 按 discovery set 每 project 仅 `fetch_project_detail` 一次（不随 session 循环重复） |
| detail 失败只影响 program、不丢场次 | ✓ real 内层 `try/except` 仅包 `fetch_project_detail+extract_program`，失败记入 `failures`，session 事件照常以 program=None 产出 |
| 异常过宽捕获致关键错误不可见 | ✓ 内层 except 仅覆盖可选 enrichment；`parse_show_detail_to_events` 错误落外层 per-project except，全部经 `failures`+`REAL_FAIL` 打印可见。唯一细微点：`extract_program` 本身内部 bug（若有）会被吞成“program skipped”，但只丢可选 program、永不丢事件——可接受 |
| 额外请求/抓取频率 | ✓ 离线=0 网络；real=1 discovery + N×(1 show-detail + 1 project-detail)/project，无扇出/无轮询风暴。Discovery 单页不足完整性的既有限制不变 |
| fixture 与真实页面结构一致 | ✓ 3 个 project-detail 均为 live API 原样保存（projectDesp 11552/15316/831 字符）；提取行为与其真实 HTML 分行结构吻合（见 §1）。已用 live 取证确认星河/柴为已过项目（`productStatus=07`），跨年为无曲目项目——fixture 无虚构 |

---

## 5. 明确结论

**A. 可以按当前实现进入后续真实运行验证。**

依据（均证据支撑，非主观）：
- 实现正确：提取仅取真实曲目、停于 简介/*notice/演出时长/主办方，不误抓 cast/散文/票据文案；无标题/空/畸形→None 如实降级；失败隔离不丢场次；请求去重每 project 一次；ticket_status 恒未动；event_id/F-id/P-id/dedup 不变。
- 行为诚实：真实古典内容可 NEEDS_CHECK→VERIFIED+CLASSICAL 且可将在窗事件推入 INCLUDED（§1），星河合唱未误标古典，未伪造、未推断票态。
- 零回归：全量 1565 passed / 3 skipped / 2 failed，两失败为既有（§3 三重证据）。

**运行验证时的注意点（必须写明）**：
1. 当前交付数据上该补全**不可观察**（0 行为变化）——因在售项目无曲目、曲目项目已过。真实运行验证须**显式选取一个在售且 projectDesp 含 `曲目/演出曲目` 的项目**才能观测到 program 落地与其对 INCLUDED 的影响。
2. 未覆盖型（异形 projectDesp：无标题但正文含曲目、纯英文 Program、`：`变体非首列）→恒 None，需逐项目人工核对，但无安全风险（最多少 enrich，不误报）。
3. `extract_program` 内部异常被降级为“program skipped”——如后续发现某 project 意外掉 program，从 `failures` 的 `project-detail program skipped` 行可定位，属可选 enrich 降级非事件丢失。
