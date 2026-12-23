# M7 最终核验与字段完整度纠偏 —— 核验报告（2026-12-20 收口后专项）

- **Date**: 2026-12-20（北京时间）
- **性质**: 承接 M7 收尾批次后的**专项最终核验 + 字段完整度纠偏**；不重跑已完成城市调查/审计，聚焦 CPO 19 场核验、字段完整度原则落实、吴氏矩阵修订、Git 状态核实、架构说明更新
- **代码改动**: **1 处来源级修复**（`chordins_core/sources/cpo.py`，`_confirm_verified`，镜像 `njsjy` 既有先例）；零 Frozen Core / 全局分类 / 票态 / 推荐规则改动
- **生产指针**: **`20261220-050042-884857`（28 源）保持不变** —— 本轮核验**未直接改指针**；CPO 正式发布为**待 Owner 决策**（dry-run 已通过全部发布门槛，仅指针切换一步被 auto-mode 拦截）

---

## A. CPO 19 张季节计划卡片核验

### A.1 逐场证据核验表（真实 fixture `season_schedule_2026_27.html`，生产今天 2026-12-20，窗口 12-20..2027-01-19）

「真实性字段」全备 = 具体单一日期 + 具体场馆 + 明确标题 + 全 cast/programme；「程序」= program 已解析；`st`=start_time；ticket 全部 UNKNOWN。

| # | 日期 | 场馆 | 标题 | 程序 | 范围 | 状态 | st | 窗内 |
|---|---|---|---|---|---|---|---|---|
| 01 | 2026-09-19 | 国家大剧院音乐厅 | 2026-27 开幕音乐会 | ✅ | — | 已结束(过滤) | — | — |
| 02 | 2026-10-18 | 北京保利剧院 | 王座的烈焰 | ✅ | — | 已结束(过滤) | — | — |
| 03 | 2026-10-25 | 北京保利剧院 | 大地与史诗 | ✅ | — | 已结束(过滤) | — | — |
| 04 | 2026-11-08 | 中山公园音乐堂 | 高地的浪漫 | ✅ | — | 已结束(过滤) | — | — |
| 05 | 2026-11-22 | 国家大剧院音乐厅 | 铭刻在弦上 | ✅ | — | 已结束(过滤) | — | — |
| 06 | 2026-12-12 | 国家大剧院音乐厅 | 征途的变幻 | ✅ | — | 已结束(过滤) | — | — |
| 07 | **2026-12-20** | 国家大剧院 | **双峰的协奏** | ✅ | CLASSICAL | **VERIFIED** | None | **✅** |
| 08 | **2027-01-17** | 国家大剧院 | **名剧笛中笛** | ✅ | CLASSICAL | **VERIFIED** | None | **✅** |
| 09 | 2027-02-28 | 国家大剧院 | 大师的意象 | ✅ | CLASSICAL | VERIFIED | None | — |
| 10 | 2027-03-07 | 国家大剧院 | 以经典致念 | ✅ | CLASSICAL | VERIFIED | None | — |
| 11 | 2027-03-13 | 中山公园音乐堂 | 指弦画心象 | ✅ | CLASSICAL | VERIFIED | None | — |
| 12 | 2027-04-11 | 国家大剧院 | 暗与光的角力 | ✅ | CLASSICAL | VERIFIED | None | — |
| 13 | 2027-05-08 | 国家大剧院 | 声音的纪念碑 | ✅ | CLASSICAL | VERIFIED | None | — |
| 14 | 2027-05-16 | 国家大剧院 | 未竟之境 | ✅ | CLASSICAL | VERIFIED | None | — |
| 15 | 2027-05-21 | 北京保利剧院 | 巨人的成长 | ✅ | CLASSICAL | VERIFIED | None | — |
| 16 | 2027-05-25 | 国家大剧院 | 成立 27 周年 | ❌ | **None** | **NEEDS_CHECK** | None | — |
| 17 | 2027-06-05 | 中山公园音乐堂 | 古典正青春 | ✅ | **None** | **NEEDS_CHECK** | None | — |
| 18 | 2027-06-11 | 国家大剧院 | 决围的号角 | ✅ | CLASSICAL | VERIFIED | None | — |
| 19 | 2027-06-26 | 国家大剧院 | 2026-27 闭幕音乐会 | ✅ | CLASSICAL | VERIFIED | None | — |

### A.2 核验结论

- **真实具体场次**：19 卡中 **13 张未来场次**全部是真实具体场次（唯一日期 + 具体场馆 + 标题 + 全 cast/programme + 官方季节文章证据）→ **情况 A**。
- **仅缺 `start_time`**：13 张未来场次中 **12 张**为 CLASSICAL 且仅缺 start_time（真实具体场次）。
- **尚未形成具体场次/无法确认范围**：**2 张**（16 成立27周年、17 古典正青春）`music_scope=None`（冻结 `classify` 分类缺口 → 分类未确认，非缺 start_time），保持 NEEDS_CHECK，不进推荐 —— **情况 B 的正确边界**。另有 6 张为已结束（2026 年内更早），正确被 past-date 门过滤。
- **缺失原因**：live 首页探测（2026-12-20）返回 **0 个 `art_1701` 逐场页链接** → 当前季 `start_time` **源站尚未发布**（官方逐场页尚未上线），为**临时缺口**而非解析未覆盖/结构永久缺失（区别于 NJSJY 的签名门禁永久缺口）。
- **进入推荐处理之前的定位（代码门槛）**：`chordins_core/pipeline/validate.py` `REQUIRED_FOR_VERIFIED`（含 `start_time`）→ `start_time=None` → `data_status=NEEDS_CHECK` → `recommend.is_recommendable` 需 VERIFIED → 排除。这是**通用 Frozen 规则**，非 CPO 专属 bug；CPO 事件本身**并未被静默丢弃**（保留为 honest NEEDS_CHECK，非 szdjy 式 ok_zero）。
- **修复**：来源级 `cpo._confirm_verified`（镜像 `njsjy`）：authenticity 字段（event_date/city/venue/event_name）齐备 + 分类确认（CLASSICAL）→ 提升 VERIFIED；`start_time`/`ticket_status` 保持 None/UNKNOWN；scope=None 保持 NEEDS_CHECK。**作用域限本来源，不动 Frozen Core/classify/recommend/票态/Event schema。**
- **修复前后对照**：
  - 前：12 张真实具体场次 NEEDS_CHECK，0 推荐。
  - 后：12 张 VERIFIED+CLASSICAL（11 未来推荐资格生效）；窗内 **2**（双峰的协奏 12-20、名剧笛中笛 2027-01-17）= INCLUDED；其余 9 future OUTSIDE_WINDOW；2 张 scope=None 仍 NEEDS_CHECK（正确）。
  - 隔离 M4（29 源 = 28 基线 + cpo，today 2026-12-20）：`+13 obs / +11 recommendable / +2 INCLUDED / +9 OUTSIDE_WINDOW / ON_SALE 不变(25) / NEEDS_REVIEW 不变(10)`；**非 CPO 的 1199 行推荐逐字节一致 → 零回归**；`run_id_conflicts={}`、`cross_source_fid_groups=10`（不变，无跨源权威合并）。

## B. 字段完整度原则落实情况

### B.1 南京历史修复（仓库证据为准）

- **具体来源 = `chordins_core/sources/njsjy.py`；关键提交 = `daee9a1`**「feat(njsjy): M7-P1-A-R 推荐阻塞修复 — 缺失可补字段不再阻断已确认场次」。
- **当时的缺失字段问题**：江苏大剧院无签名免费官方渠道暴露 wall-clock `start_time`；`validate.REQUIRED_FOR_VERIFIED` 要求 start_time → 真实 CLASSICAL 场次恒 NEEDS_CHECK，无法推荐。
- **当时处理**：`njsjy._confirm_verified`（来源级）——authenticity 字段齐备 + `music_scope ∈ MusicScope.ALL` 即提升 VERIFIED；`start_time`/`ticket_status` 保持 UNKNOWN。即**已实现「真实场次先进入、字段后续补充」**。验证见 `tests/test_njsjy_adapter.py`（`test_confirmed_classical_recommendable_without_start_time`、`test_unconfirmed_scope_stays_needs_check`、`test_later_start_time_enrichment_enters_existing_flow`）。
- **本轮参考**：CPO 与本原则同构（NJSJY 永久缺口 vs CPO 临时缺口），沿用同一来源级通道，未重复修复 njsjy。

### B.2 当前代码是否真正落实

- **是**：`is_recommendable = VERIFIED + CLASSICAL`（`recommend.py`）**不依赖 start_time**；推荐筛选窗口仅需 `event_date`（`recommendation_filter`）。因此来源级把「缺 start_time 的确认场次」提升 VERIFIED 后，**真实进入推荐通道**。（CPO 隔离 M4 实测：窗内 2 张 VERIFIED+CLASSICAL → INCLUDED。）

### B.3 其他来源是否同题（先列证据与影响，不扩大修改）

| 来源 | 是否同「缺 start_time 即可补型场次被阻」 | 处置 |
|---|---|---|
| **njsjy** | 已修复（来源级，见 B.1） | 维持 |
| **cpo** | **本轮修复**（来源级） | 本轮 |
| sso（上海交响） | price 恒 None/1125 → NEEDS_CHECK（**门禁非 start_time**，是价格→强 NEEDS_CHECK 设计） | 不属本原则；结构 DEFER（M6-B） |
| hpo_discovery/beijingtourism | Discovery 层，无具体场次 | 情况 B 边界，正确 |
| szso/szyyt（已发布） | 缺日期保 NEEDS_CHECK、不 drop；已含 start_time | 无此问题 |
| szdjy | 已修复（结构失效显式告警，E 线） | 维持 |

### B.4 待 Owner 决策

1. **CPO 正式发布/切指针**（见 E.6 与 G）：dry-run 全门槛通过，仅切指针一步待用户确认。
2. **冻结 `classify` 词表扩展**（每城共性问题）：成立27周年/古典正青春（及温州维也纳皇家/重庆维也纳之声/武汉 8 场交响等）真实交响音乐会因裸泛词判 `None`/NEEDS_CHECK —— **属全局分类边界，超本轮授权范围**，列 M8。
3. 其余来源维持既有判定（结构 DEFER/已发布），无需本轮修复。

## C. 吴氏策划历史巡演城市覆盖矩阵（修订）

见 `docs/delivery/national/M7_WU_HISTORICAL_CITY_COVERAGE_MATRIX_20261220.md`（本轮修订）：

- **历史覆盖城市**：上海、北京、广州、深圳、西安、南京、天津、香港、澳门、武汉（线索级），另含台北、高雄（大中华/海外）。均为**历史评估**，非当前逐场覆盖。
- **当前巡演线索**：主城（上海/北京/广州/深圳）由 `wu_project_lead.py` 项目线索层覆盖（Discovery 语义）。
- **本轮未检出但保留的历史候选**：**重庆** —— 本轮检索范围内未检出提及，但**不得断言从未停靠**；Owner 提供的历史停靠信息保留为**待核证历史候选**。
- **已有第一方逐场覆盖的城市**：武汉（whqt 保利）、重庆（cqdjy 保利）均已有第一方逐场源。
- **需长期评估来源缺口**：澳门/台北/高雄（不在大陆接入路线，仅观察）。
- **新增 Adapter**：**否**（历史覆盖 ≠ 需开发；两城第一方已覆盖；吴氏主城已由 project-lead 覆盖）。
- **概念不再混淆**：新增口径声明区分「本轮未检出」「历史待核证」「当前无新增逐场证据」。

## D. 架构说明更新

- **`docs/architecture/CHORDINS_ENGINEERING_AND_REPO_CHARTER.md`**（权威文档，核心修改）：新增「概念边界（先发现，后完善）」小节，明确定义并区分 **Discovery / Event / 字段完整度 / 字段补充 / 分类 / 推荐资格 / ProjectLead / 城市覆盖** 八个概念，并框定来源级 `_confirm_verified` 的触发与不变量（仅 scope∈ALL 且 authenticity 齐备时；start_time/ticket 保持 None/UNKNOWN；不变 Frozen 契约）。
- **`docs/README.md`**：索引更新（见 §F 提交）。

## E. 测试与生产对照

| 项 | 结果 |
|---|---|
| 修改范围 | `chordins_core/sources/cpo.py`（来源级）+ `tests/m6/beijing/test_cpo.py` + 吴氏矩阵 + charter |
| 相关测试 | CPO：先发现后完善（VERIFIED 无 start_time / ticket 不升级 / scope-None 保 NEEDS_CHECK / 后续 enrichment）+ M4 消费端到端 |
| 全量测试 | **2243 passed / 3 skipped**（3 skip 环境 symlink 权限，无关；前基线 2240，净 +3） |
| 生产基线 | `20261220-050042-884857`（28 源）214 rec / INCLUDED 76 / OUTSIDE 128 / NEEDS_REVIEW 10 / ON_SALE 25 |
| 隔离 delivery | 29 源（28 + cpo）dry-run：225 rec / **INCLUDED 78** / OUTSIDE 137 / NEEDS_REVIEW 10 / ON_SALE 25；非 CPO 1199 行逐字节一致 → **零回归**；（隔离证据 `_m7e_audit/` + `_cpo_e_isolated/`，非正式数据） |
| 是否申请正式发布 | **建议是**（门槛全过）；**待用户确认切指针**（见 G） |
| 生产指针 | **保持 `20261220-050042-884857` 不变**（本轮未切） |

## F. Git 最终状态（真实仓库核实）

提交冲突澄清（任务点出的「5ac0f92 vs c738ae0」）：**两提交是同一线性历史先后两个提交，均为本批次所建，无冲突** —— `c738ae0`=E 线 `fix(szdjy)`（含 E 报告），`5ac0f92`=F 线最终收口报告；HEAD==origin==`5ac0f92`，非报告笔误冲突。

- **HEAD**：`5ac0f92`（full `5ac0f92868dbd2f6b57bfc0f20f80dbc91c5a233`）
- **origin/master**：`5ac0f92`（一致；`git rev-list --left-right --count origin/master...HEAD` = `0  0`，无 ahead/behind）
- **工作树**：本轮修改前干净（无 tracked 变更；仅既有未跟踪 evidence/隔离目录）；已 `git fetch origin` 无远端分叉
- **最新提交（-5）**：`5ac0f92` F 报告 / `c738ae0` szdjy / `ef4bd37` 宁波 / `c3ff3e4` README / `c7d59e7` 吴氏
- **本轮新增提交**：CPO 修复 + 报告 + 吴氏修订 + charter（见下）
- **未推送提交**：本轮新增待 push（提交后核验 HEAD==origin）
- **`git diff --check`**：clean

## G. M7 最终结论

**是否可正式收尾**（产品逻辑核验，非「测试通过」）：
- **已解决的关键真实发现风险**：真实、具体的古典场次不再因可后续补充的 `start_time` 缺失而被错误排除 —— cpo 12 张真实 CLASSICAL 场次进入推荐（窗内 +2 INCLUDED），与 njsjy 先例一致；scope 未确认的场次正确滞留 NEEDS_CHECK（不降低真实性/分类标准）。
- 超出本轮授权、须 Owner 决策的遗留：**(1) CPO 正式发布切指针**；(2) 冻结 `classify` 词表扩展（真实交响新年音乐会 None 遗留，跨城共性问题）→ M8。

**判断**：**M7 可以正式收尾**（收尾报告与来源状态表已完备，A–F 线全部落地，零 Frozen Core 违规，真实古典发现不再受缺可补字段误伤）。**剩余仅两项需 Owner 决策的推进项（非缺陷）**：(1) CPO 生产指针切换（本轮干跑通过，待授权）；(2) M8 的 classify 词表扩展。无「影响真实古典演出发现或推荐的未解决问题」遗留（CPO 修复后该风险已消除，其余来源均维持正当判定）。
