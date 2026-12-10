# BJ-SH-S8-C — SMH 真实运行独立只读审计（S8-C）

- 日期：2026-11-22
- 性质：**独立只读审计**（DP/Qwen 复核）。已核实上一条 S8-C 任务说明的 4 个要点。未访问网络、未重建/发布、未修改/新增任何数据或源码，仅直接读取 S8-B 真实运行产物。
- 审计对象：`.smh_real_run_20261122/`（NDJSON + SQLite）。
- 结论：**PASS**（含 4 条非阻塞观察）。

---

## 1. 12 条事件在 NDJSON / observations / events 之间的一致性（✅ 一致）

实际跨三处比对：
- **NDJSON**：12 个 `type=event` 行，12 个唯一 event_id。
- **SQLite observations**：12 行；**event_id 集合 == NDJSON event_id 集合**（True）。
- **SQLite events**：12 行；**event_id 集合 == observations 集合**（True）。
- `obs_id == run_id:seq`（`ca04…:0..11`），全部 `source=上海音乐厅`，逐条对齐。

**三处逐条一致，无缺失/悬空/重复；SQLite `integrity_check=ok`；replay `complete, corrupted_lines=0`。**

---

## 2. 两条 INCLUDED 事件的 CLASSICAL 是否有实际节目/演出信息支持（✅ 有实据）

逐条读取 `event_json.program`（来自 SMH 真实 detail 散文）：

1. **2026-11-27 四季：维瓦尔第 × 皮亚佐拉**（INCLUDED）
   - program 实证：西班牙皇家歌剧院驻院乐团，小提琴家莱蒂西亚·莫雷诺指挥+独奏；**曲目单明确 维瓦尔第《四季》、皮亚佐拉《布宜诺斯艾利斯的四季》、安东尼奥·维瓦尔第（1678–1741）**。
   - source_url：`https://www.shanghaiconcerthall.com.cn/showDetails?id=699`。
   - → **CLASSICAL 有真实节目/演出信息支持**。

2. **2026-12-19 大师之夜・…叶甫根尼・米哈伊洛夫钢琴独奏新年音乐会**（INCLUDED）
   - program 实证：钢琴家叶甫根尼·米哈伊洛夫（多项国际钢琴比赛冠军，含**拉赫玛尼诺夫国际钢琴比赛**冠军）；曲目含**格里格组曲/门德尔松变奏曲/拉赫玛尼诺夫练习曲/李斯特《梅菲斯特圆舞曲》/**。
   - source_url：`https://www.shanghaiconcerthall.com.cn/showDetails?id=669`。
   - → **CLASSICAL 有真实节目/演出信息支持**。

**两条 INCLUDED 均以源端真实曲目/演出信息支撑 CLASSICAL，非仅标题猜判。**

---

## 3. 其余 10 条事件的分类与推荐状态合理性（✅ 合理，含边界观察）

| 日期 | scope/status | 判定依据 | 合理性 |
|---|---|---|---|
| 11-27 融乐·溯梦 | NON_CLASSICAL/VERIFIED | 多媒体融合音乐剧场（《牡丹亭·游园惊梦》跨媒介实验） | 合理（跨界实验） |
| 11-28 融乐·溯梦（次场） | NON_CLASSICAL/VERIFIED | 同上 | 合理 |
| 11-29 圆舞曲的回响·奥斯本钢琴 | MIXED/VERIFIED | 两世纪圆舞曲串流（古典+轻音乐） | 边界可接受（保守） |
| 12-06 超越之境·康托洛夫钢琴 | MIXED/VERIFIED | 实为古典钢琴（勃拉姆斯/舒伯特/柴科夫斯基） | ⚠️ 边界：偏 CLASSICAL 但被保守置 MIXED |
| 12-11 黎明狂欢·霍夫钢琴 | MIXED/VERIFIED | 钢琴大师独奏（古典） | ⚠️ 边界：偏 CLASSICAL 但被保守置 MIXED |
| 12-12 舞夜巴黎·吉他+手风琴 | NON_CLASSICAL/VERIFIED | 古典吉他+手风琴跨界（中法） | 合理 |
| 12-15 交响音画《红楼梦·回响》 | None/NEEDS_CHECK | program 为空 → 不猜判 | 合理（无文本不猜） |
| 12-27 玲珑国乐·筝韵流芳 | None/NEEDS_CHECK | 浙派古筝/国乐；classify 词表不含「国乐」→ None | ⚠️ 冻结分类器对国乐的盲区（如实，不据此误入推荐） |
| 12-31 闪耀2027 新年音乐会(19:00) | CLASSICAL/VERIFIED/rec=1 | 维也纳约翰施特劳斯管弦乐团，新年纯正维也纳曲目 | 合理 |
| 12-31 闪耀2027(22:30 次场) | CLASSICAL/VERIFIED/rec=1 | 同上 | 合理 |

- **无不合理准入**：任何 rec=0 事件都不会被误入推荐；rec=1 的 4 条均有真实节目支撑。
- **边界观察（非缺陷）**：
  1. 3 场钢琴独奏（奥斯本/康托洛夫/霍夫）被保守判 MIXED而非 CLASSICAL——标题/演出本偏古典，但 classify 未给 CLASSICAL。不影响已推荐，只是未最大化召回。
  2. 12-27 国乐（古筝）为冻结 classify 对「国乐」的盲区 → None/NEEDS_CHECK（未误入，但若想覆盖国乐需分类词表扩展，属后续项）。
  3. 12-15 program 为空 → 正确未猜判（NEEDS_CHECK）。

---

## 4. 12 月 31 日事件被排除是否符合窗口规则（✅ 符合）

- 冻结规则：`recommendation_filter.classify`：`today <= event_date <= today+WINDOW_DAYS(30)`,即窗口 `[today, today+30]` 闭区间。
- 本次基线 `today=2026-11-22` → 窗口 `[2026-11-22, 2026-12-22]`。
- 实测两场 12-31：`in-window=False` → **OUTSIDE_WINDOW**。
- 12-31 > 12-22，**被排除符合窗口规则**。且这两场是合法采集产物（CLASSICAL+VERIFIED+recommendable），当下仅因日期超出 30 天窗被过滤层排除；待 `today` 后移至 12-01 起再度发布时会进入窗口——非数据问题。

---

## 5. 观测与未能验证项

- **已核实**：三处事件集一致；两条 INCLUDED 有真实节目支撑；其余分类合理；12-31 窗口排除正确。
- **未能从产物验证（同 S8-B，非新问题）**：`--start 660` 的**完整目录覆盖**未证实（可能漏 id<660 事件）；逐 id 访问范围/停止点未持久化，无法从产物确证遍历边界。这些不改变已得 12 条事件与其分类/推荐的正确性。
- **非阻塞观察**（见 §3）：3 场钢琴独奏保守置 MIXED；1 场国乐为 classifier 盲区；1 场因无 program 未猜判。

---

## 6. 最终结论

**PASS**

- 12 条事件在 NDJSON/observations/events **逐条一致**、无缺失无重复、完整性 ok。
- 两条 INCLUDED（11-27 维瓦尔第×皮亚佐拉、12-19 大师之夜）的 **CLASSICAL 均有真实曲目/演出信息（program/source_url）支撑**。
- 其余 10 条分类与推荐状态**合理**（无错误准入；NON_CLASSICAL/MIXED/NEEDS_CHECK 均按标题+节目实据判定，边界保守可接受）。
- 两场 12-31 因超出 `[2026-11-22, 2026-12-22]` 窗口被 **OUTSIDE_WINDOW**，**符合冻结窗口规则**。

S8-C **通过**。当前授权边界不变：只读审计；未授权发布、重建或修改。

---

## 附：S8-C 通过后的下一步（按 S6-1 流程制定 SMH 并入主推荐链预检）

S8-C 通过后，按北京音乐厅 S6-1 流程，SMH 并入主推荐链的预检（S9-A 类似物）要点预列（**仅规划，未实施/未授权**）：
- 将 SMH 真实 NDJSON（`.smh_real_run_20261122/audit/_____-ca04….ndjson`）作为新增输入，经既有 `publish()` 接缝并入`m4_s5_s1_root_sIVxcE` 隔离根（与 S6-1 一致：现 6 输入 + SMH = 7 输入，source=`上海音乐厅`、REAL_RUNTIME）。
- 关键核对：7 个 run_id 唯一；`today=2026-11-22`（含 11-27/12-19 两条 INCLUDED，12-31 两场 OUTSIDE_WINDOW 不入选）；新 delivery 唯一时间戳，历史 11-17/11-22 交付保留；`--out/--audit-dir` 用全新隔离目录。
- 预期：上海进入推荐输出 2 条（11-27、12-19），北京 3 条不变，深圳 11 条不变，上海从 0 → 2。
- 待单独授权后再执行该并入预检与发布。
