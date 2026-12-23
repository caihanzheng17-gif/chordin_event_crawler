# 西安 / 厦门 两场候选隔离 M4 验证报告（2026-12-17）

> 阶段：西安 / 厦门两场候选的**隔离 M4-S3 验证**。
> 基线：正式 HEAD=`b7090ec`（含 classify 教育上下文修复）；正式 delivery=`20261216-112131-710371`
>（杭州收尾，**未切指针**）。
> 本验证 = 用**当前 master 最新代码** + **隔离运行目录**，追踪两场在完整 M4-S3 推荐链中的实际处理结果，
> 并量化其当前正式推荐（总推荐 / INCLUDED / ON_SALE）的实际增量。
> **只读正式基线、不修改正式数据库；不改 Frozen Core / Adapter / 分类规则 / 测试；不执行正式 pointer switch；
> 不改变 ticket_status=UNKNOWN 等既有语义。** 证据标注：【实】= 本会话隔离复算。
>
> 前置：厦门 xmpo「俄罗斯的虹光」的 classify 误判已在 commit `b7090ec` 修复（教育上下文扫描限定
> title+program，performers 不再参与）。本报告在修复后的 master 上验证其恢复情况，并确认窗口滑动对
> 西安 snpac「美声的魅力 01-16」的影响。

---

## 0. 总体结论

- 两场在**当前正式推荐链路**（20 源隔离重建 + M4-S3 recommendation filter）下均判定为 **INCLUDED**
  （CLASSICAL + VERIFIED + is_recommendable=1，窗内）【实】：
  1. **厦门 xmpo「俄罗斯的虹光」（2026-12-25）**：修复后恢复 **CLASSICAL + VERIFIED + INCLUDED**。
  2. **西安 snpac「美声的魅力」（2027-01-16）**：**CLASSICAL + VERIFIED + INCLUDED**（随窗口滑入）。
- 对比修复前：xmpo 场 PRE-fix `classify=None`（被「阿比赛尔」→「比赛」伪教育上下文误压）→ 排除在推荐之外
  （NEEDS_CHECK）；POST-fix `classify=CLASSICAL` → 进入推荐（VERIFIED + INCLUDED）。【实】
- **实际推荐增量（vs 正式 baseline `20261216-112131-710371`）**：
  | 指标 | baseline(18源,@12-16) | 隔离验证(20源,@12-17) | 增量 |
  |---|---|---|---|
  | 推荐总量 recommendable | 187 | 190 | **+3** |
  | INCLUDED | 77 | 79 | **+2**（两目标场） |
  | OUTSIDE_WINDOW | 101 | 102 | +1（snpac 芭比 01-23 窗内 CLASSICAL，仍窗外） |
  | NEEDS_REVIEW | 9 | 9 | +0 |
  | **ON_SALE** | **31** | **31** | **+0**（两场 ticket_status=UNKNOWN，不虚增 ON_SALE） |
- **值得申请正式发布**：✅ 两场均满足正式推荐条件（CLASSICAL + VERIFIED + 窗内），无 ON_SALE 虚增、无回归。
  建议作为下一次**正式 pointer switch** 的增量候选（+2 INCLUDED）。是否执行 switch 仍由 Owner 另行授权。

---

## 1. 验证方法（隔离，不覆盖正式数据）

1. **基线输入**：只读复制正式 delivery `20261216-112131-710371/inputs/*.ndjson`（18 源）到隔离目录。
2. **新源输入**：用当前 master 的 `run_xmpo.py` / `run_snpac.py` **离线模式**（真实快照
   `fixtures/xmpo/news_20261216.json`、`fixtures/snpac/hotprograms_20261216.json`），
   `--today 2026-12-17` 生成的 NDJSON（xmpo=1 场、snpac=12 场）写入独立 audit 目录。
3. **隔离重建 + M4-S3**：在隔离目录把 20 源 NDJSON 并入，用 `run_m4_s3_recommendations.run(inputs, out, date(2026,12,17))`
   （共享 `sqlite_store.rebuild` + 冻结 `recommendation_filter`，纯只读）生成 recommendations CSV + manifest。
4. **对照组**：
   - **A**：18 源 @12-16 → **精确复现 baseline**（obs=856、events=846、rec=187、INCLUDED=77、ON_SALE=31）【实】，
     验证我的隔离输入链与正式交付逐字节一致。
   - **B**：20 源 @12-16（baseline 窗口）→ 隔离「源新增 + classify 修复」在基准窗口的效果。
   - **C**：20 源 @12-17（当前推荐窗口）→ 隔离「窗口滑动」效果。

> 隔离目录 `._m4_xa_xm_validation/` 不进 Git；正式 `M4_S3_RUNS` / `M4_S3_CURRENT / current_run.json` 零改动。

---

## 2. 两场完整处理链（逐环节）

### 2.1 厦门 xmpo「俄罗斯的虹光」（2026-12-25 19:30 厦门国际会议中心）

| 环节 | 结果【实】 |
|---|---|
| Adapter 输出 | `run_xmpo` offline → 1 event，performers=「指挥 尤里·杰米多维奇；钢琴 阿比赛尔·捷杰耶夫…」，program=「歌剧《鲁斯兰与柳德米拉》序曲 米哈伊尔·格林卡…」 |
| classify 结果 | `classify(program, performers, title)` = **CLASSICAL**（修复后，见 §3） |
| validate / data_status | **VERIFIED**（music_scope=CLASSICAL ∈ ALL + 必备字段齐） |
| is_recommendable | **1** |
| 推荐窗口过滤（@12-17，窗=[12-17..01-16]） | 12-25 **在窗内** → 进窗口检查 |
| 跨界判定 | 无跨界艺人命中 → **INCLUDED**，review_reason 空 |
| ticket | UNKNOWN → `票务未知`、`ticket_saleable=False`（不 ON_SALE） |
| event_id | `8742b30c151fbe66` |

### 2.2 西安 snpac「美声的魅力」（2027-01-16 西安音乐厅·交响大厅）

| 环节 | 结果【实】 |
|---|---|
| Adapter 输出 | `run_snpac` offline → 12 events；本场 title=「美声的魅力:张国勇、黄英、王云鹏与XSO声乐音乐会」，program/performers 均为空 |
| classify 结果 | `classify(program='', performers='', title='美声的魅力…声乐音乐会')`（title 含「声乐」+「音乐会」…）→ **CLASSICAL** |
| validate / data_status | **VERIFIED** |
| is_recommendable | **1** |
| 推荐窗口过滤（@12-17，窗=[12-17..01-16]） | 01-16 **恰在窗上界（inclusive）** → INCLUDED |
| 跨界判定 | 无跨界艺人 → **INCLUDED**，review_reason 空 |
| ticket | UNKNOWN → `票务未知`、`ticket_saleable=False`（不 ON_SALE） |
| event_id | `56100a05be6ebe82` |

> 注：xmpo 场在 `@12-16` 窗口本就在窗内（见 B）；snpac 美声在 `@12-16`（窗=[12-16..01-15]）为
> **OUTSIDE_WINDOW**，到 `@12-17`（窗=[12-17..01-16]）才**滑入** IN WINDOW —— 正是「随窗口滑动进入」。

---

## 3. 修复前后对比（xmpo 俄罗斯的虹光）

| 对比项 | PRE-fix | POST-fix（b7090ec） |
|---|---|---|
| education 扫描范围 | program+performer+title 并集 | **title + program 仅** |
| 「阿比赛尔」内嵌「比赛」 | 命中 → `in_education=True` | 不参与教育判断 |
| `classify(prog, '…阿比赛尔…', title)` | **None**（误压） | **CLASSICAL** |
| validate / data_status | NEEDS_CHECK | VERIFIED |
| 推荐链 | 排除在推荐之外（无行） | **INCLUDED** |
| 对推荐总量贡献 | 0 | +1 INCLUDED |

- 复算【实】：`classify(..., performers='指挥 尤里…；钢琴 阿比赛尔·捷杰耶夫…', ...)`
  POST-fix=`CLASSICAL`；逐行模拟 PRE-fix 逻辑（education 含 performers）得 `None`，且
  `'比赛' in performers` 为真 —— 精确复现原根因。

---

## 4. 实际推荐增量（隔离 20 源 vs 正式 baseline）

| 指标 | baseline `20261216-112131-710371`（18源,@12-16） | 隔离验证（20源,@12-17） | 增量 |
|---|---|---|---|
| sources | 18 | 20（+xmpo,+snpac） | +2 |
| observations | 856 | 869 | +13 |
| events_projected | 846 | 859 | +13 |
| recommendable_rows | 187 | 190 | **+3** |
| INCLUDED | 77 | 79 | **+2** |
| OUTSIDE_WINDOW | 101 | 102 | +1 |
| NEEDS_REVIEW | 9 | 9 | 0 |
| ON_SALE | 31 | 31 | **0** |

**新增 3 条 recommendable 行分解**（来自 xmpo/snpac 的 VERIFIED+CLASSICAL 场次）：
| 场次 | @12-16 窗口 | @12-17 窗口 | 备注 |
|---|---|---|---|
| xmpo 俄罗斯的虹光 12-25（厦门） | INCLUDED | INCLUDED | +1 INCLUDED（classify 修复恢复） |
| snpac 美声的魅力 01-16（西安） | OUTSIDE_WINDOW | **INCLUDED** | +1 INCLUDED（窗口滑入） |
| snpac 芭比系列 01-23（西安） | OUTSIDE_WINDOW | OUTSIDE_WINDOW | 仍窗外，非增量 |

**既有 18 源零语义改动**【实】：对 baseline 中已有 event_id，唯一差异是 6 条的
`recommendation_status` 由窗口滑动导致（3 条 12-16 场滑出窗外、3 条 01-16 场滑入窗内）；`music_scope`、
`data_status`、`is_recommendable`、`ticket_status` **均无变化**。⇒「修复范围之外的分类结果不发生变化」。

---

## 5. 是否值得申请正式发布

**✅ 值得**。理由：
1. 两场均为 **CLASSICAL + VERIFIED + 窗内**，独立通过冻结 `classify` / `validate` / `recommendation_filter`
   全链，非手工强标。
2. **INCLUDED +2**（77→79），**推荐总量 +3**（187→190），其中 2 条就是本任务两场。
3. **ON_SALE 不变（31）**：两场 ticket_status=UNKNOWN（票务未知、不可售），无 ON_SALE 虚增 —— 严守
   「不改变 ticket_status=UNKNOWN 等既有语义」约束。
4. **零回归**：18 源既有推荐内容不变，仅窗口边界状态随 `today` 自然滑动。

**发布建议**：可将「xmpo 俄罗斯的虹光 + snpac 美声的魅力」作为下一次**正式 pointer switch 的增量候选**
（+2 INCLUDED）。是否切换 `M4_S3_CURRENT/current_run.json` 指针、重建正式数据，属 **Owner 授权**范围，
本报告**不执行**。建议另注意：两场 ticket 均为 UNKNOWN，发布后展示为「票务未知」（非 ON_SALE），
所有权与票务语义不变。

---

## 6. 阻塞原因说明

当前**无阻塞**使两场无法满足正式推荐条件：
- 无缺失曲目／无跨界／无未知城市（西安、厦门均在 `CITY_TZ`）。
- 唯一"阻塞点"是**发布动作本身**（正式 pointer switch）未被执行——这是流程约束而非内容缺陷，需 Owner 授权。

> 若 Owner 决定暂不发布，唯一客观原因是：正式发布流程要求 `b7090ec`（classify 修复）与
> 西安/厦门源码（`076a936`/`00f68e3` 已推送）先合入后被重建的 delivery 才能纳入这两场 —— 当前正式
> delivery `20261216-112131-710371` 不含 xmpo/snpac 输入，因此正式数据中尚无这两场。故是否发布 = Owner 决策的
> **新一轮正式重建 + 指针切换**，而非数据不可用。

---

## 7. 边界遵守

- ✅ 只读正式 M4 基线；未修改正式数据库 / 正式 NDJSON / `M4_S3_CURRENT/current_run.json`。
- ✅ 未修改 Frozen Core / Adapter / 分类规则 / 测试。
- ✅ 未执行正式 pointer switch。
- ✅ 未改变 ticket_status=UNKNOWN 等既有语义。
- ✅ 未顺手处理其他来源 / 分类问题。
- ✅ 隔离运行目录可正常隔离（18 源 A 组精确复现 baseline），无覆盖正式运行目录风险。

## 8. 测试与回归

- 本轮**零代码改动**（仅隔离运行 + 报告）→ 无新增单元测试；以「未修改任何源文件」为回归依据。
- 隔离重建完整性由 A 组控制验证（18 源 @12-16 与 baseline 计数逐项一致）作为代理验收。

## 9. Git / 提交 / 文件清单

- 本报告 = 独立文档提交（`docs/reports/XIAN_XIAMEN_M4_VALIDATION_20261217.md`）+ `docs/README.md` 索引更新。
- **无业务代码改动**；Core / adapter / classify / fixtures / 正式数据零改动。
- 隔离运行 scratch 目录 `._m4_xa_xm_validation/` 及 `$CLAUDE_JOB_DIR/tmp` 不进 Git。
- commit / push 状态见最终提交说明（GitHub 网络间歇不可达时多重试）。
