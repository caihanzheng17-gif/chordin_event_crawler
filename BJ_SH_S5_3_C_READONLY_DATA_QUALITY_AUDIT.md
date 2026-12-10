# BJ-SH-S5-3-C 北京音乐厅真实运行产物独立只读数据质量审计

- 日期：2026-11-22
- 审计对象：`.beijing_music_hall_run_20261122/` 下 NDJSON + SQLite
- 性质：只读；未修改/新增任何文件，未运行网络采集，未重试/分页，未触碰 adapter/classify/recommendation_filter/Frozen Core/Event Schema/去重/推荐逻辑。未用哈希作验收依据。

---

## 1. 检查范围与实际读取的文件

| 对象 | 读取方式 |
|---|---|
| `.beijing_music_hall_run_20261122/_____-f8893688e4b8419f8efed614cb75a6cb.ndjson` | 逐行解析 9 行（run_header + 7 event + run_meta） |
| `.beijing_music_hall_run_20261122/beijing_music_hall.sqlite` | 3 表 + `PRAGMA integrity_check` + 外键/引用核对 |
| `pipeline/classify.py` | 只读，解释分类行为 |
| `pipeline/recommendation_filter.py` | 只读，并实证运行日期窗口过滤 |
| `pipeline/validate.py`、`pipeline/recommend.py`、`sources/beijing_music_hall.py` | 只读，解释 data_status / 推荐资格 / 截断行为 |

---

## 2. 7 条事件逐条核对结果

**NDJSON ↔ observation ↔ event 三方逐条一致（TRUE）。** 依据（非哈希）：
- NDJSON 7 个 `type=event` 行（seq 0–6）与 SQLite `observations`（`ORDER BY seq`，`UNIQUE(run_id,seq)`）**逐条按 seq 对齐**；
- 每条 `event_id`、`obs_id（== run_id:seq）`、`seq`、以及 `event_name/date/start_time/city/venue/music_scope/data_status/ticket_price/ticket_status/source/source_url` **字段值与 NDJSON 中 `event_json` 完全相等**；
- `events` 表 7 行 event_id 集合 == `observations` event_id 集合（子集关系成立，1:1）；
- `is_recommendable` 列（observations 与 events 一致）：3 条 =1，4 条 =0，与逐条事件对应。

| seq | event_id | date | 名称(截) | status | scope | is_rec |
|---|---|---|---|---|---|---|
| 0 | f0593a0a… | 11-22 | 张楚晗音画钢琴独奏会 | VERIFIED | CLASSICAL | 1 |
| 1 | 5afc121c… | 11-28 | 马魏家小提琴音乐会 | VERIFIED | CLASSICAL | 1 |
| 2 | 3cff4313… | 12-18 | CNSO“不朽之爱”——陈美安… | NEEDS_CHECK | None | 0 |
| 3 | ff6f2b12… | 12-19 | 盛原演绎勃拉姆斯…独奏音乐会 | VERIFIED | CLASSICAL | 1 |
| 4 | b02e98fc… | 12-26 | CNSO 2027新年音乐会 | NEEDS_CHECK | None | 0 |
| 5 | 81e69f3f… | 12-31 | 音乐嘉年华·拉德斯基进行时 | NEEDS_CHECK | None | 0 |
| 6 | 0657d77a… | 12-31 | 音乐嘉年华·迎钟声·凯旋之夜 | NEEDS_CHECK | None | 0 |

---

## 3. 3 条可推荐事件质量判断（VERIFIED + CLASSICAL + recommendable=True）

**分类合理，证据充分。** 用冻结 `classify.classify(program_text="", performer_text="", title_text=标题)`（即 BMH `build_events` 实际传入的输入）对 3 条标题逐条实证，均返回 CLASSICAL：

1. **打开音乐之门——“无声之声”张楚晗音画钢琴独奏会**：含「钢琴」(CLASSICAL_INSTRUMENTS) +「独奏音乐会」(CLASSICAL_FORM_WORDS) → CLASSICAL。字段齐备 date=2026-11-22, time=19:30, venue=北京音乐厅, price=¥99–399, ticket=ON_SALE。**合理。**
2. **打开音乐之门·“弦音漫游”马魏家小提琴音乐会**：含「小提琴」(CLASSICAL_INSTRUMENTS) → CLASSICAL。date/19:30/北京音乐厅/¥99–499/ON_SALE 齐备。**合理。**
3. **乐见古典·盛原演绎勃拉姆斯晚期钢琴作品独奏音乐会**：含「勃拉姆斯」(CLASSICAL_COMPOSERS) +「钢琴」+「独奏音乐会」→ CLASSICAL。date=12-19/19:30/北京音乐厅/¥99–499/ON_SALE 齐备。**合理。**

三场均为独奏音乐会（solo recital），CLASSICAL 判定与标题语义一致；`data_status=VERIFIED` 满足（6 字段齐备），`is_recommendable=1` 由观察列与冻结 `recommend.is_recommendable` 一致确认。**质量良好，可推荐。**

---

## 4. 4 条 NEEDS_CHECK 事件分类分析（区分事实与推测）

**已证实事实（实证）**：用冻结 `classify` 以 BMH 实际输入（纯标题、program/performers 为空）对 4 条标题运行，**均返回 None**：

- 「中国交响乐团2026/27音乐季 “不朽之爱”——陈美安与中国交响乐团音…」→ None
- 「中国交响乐团2026/27音乐季 中国交响乐团2027新年音乐会」→ None
- 「“音乐嘉年华”·《拉德斯基进行时》北京音乐厅新年音乐会」→ None
- 「“音乐嘉年华”·迎钟声·《凯旋之夜》北京音乐厅新年音乐会」→ None

**实证原因（可复现）**：`classify`（pipeline/classify.py）在 program/performers 为空、仅标题时，仅在标题含 `CLASSICAL_COMPOSERS` / `CLASSICAL_FORM_WORDS` / `CLASSICAL_INSTRUMENTS` 词才判定。这 4 条标题：
- CNSO 两场：含「音乐季」「交响乐团」「音乐会」，均为 `GENERIC_FORM_WORDS`（刻意**不是**古典信号，见 classify 注释 R1-E/R1-G）；标题未含任何列出的作曲家/形式/乐器词（如陈美安、黄、不朽之爱、拉德斯基均不在词表；音乐季栏位亦非节目单）。
- 新年/嘉年华两场：含「音乐会」「嘉年华」均为通用词，无作曲家/形式/乐器词（「拉德斯基进行时」并非作曲家在表，《凯旋之夜》无形式词）。
→ 触发了「不要猜」(spec §6) 精确优先路径，返回 None，`validate` 因此置 NEEDS_CHECK，`is_recommendable=0`。**这是冻结分类器的**既定高精度行为，非 adapter 缺陷；BMH 事件本身 program/performers 恒为 None（API 不提供结构化曲目/演员）。

**未证实（明确不推断）**：无法从当前产物断言这 4 场「必然属于 CLASSICAL」——因为源无 program/performers，仅凭标题无法证明曲目为古典。标题（CNSO 乐季、新年音乐会）看起来确为音乐会形式，属于**合理假设**，但在无节目单文本的情况下**不作必然判定**。<<按审计要求如实标注，不依据上一轮报告臆断>>

---

## 5. 推荐窗口过滤核验（Q4）

**月份级采集捕获窗口外 12-31 事件 = 符合设计；下游过滤会正确排除。**

- 采集层：harness 抓取与 `[today, today+WINDOW_DAYS]` 相交的整自然月（`["2026-11","2026-12"]`），`build_events` 只做过去日期门，**不做上界过滤** → 12-26 与两场 12-31（>today+30=12-22）被如实存入 NDJSON。属采集层正确职责。
- 过滤层（实证）：对 7 条事件跑 `recommendation_filter.classify(..., today=2026-11-22)`：
  - `CITY_TZ` 含 `北京` = True；
  - 3 条 `is_recommendable=1` 全部 → **INCLUDED**（11-22 / 11-28 / 12-19）；
  - 12-26、12-31×2 → **OUTSIDE_WINDOW**（`line 219: not (today <= event_date <= today+30)`）。
- 结论：**窗口外事件在推荐链被下游过滤排除，不会进入推荐**；12-31 捕获仅存于 NDJSON，无污染。

（注：filter 对 12-18 那条第 NEEDS_CHECK 也标 INCLUDED，因其日期/城市合法；但它 is_recommendable=0，在真实链路中不会作为推荐资格项进入，与 eligibility 上游判定一致，非异常。）

---

## 6. pageSize=50 截断风险判断（Q5）

**标记为「无法从运行产物确认」——不据最终事件数推断原始项目数。**

- `fetch_list(yyyyMM)` 固定 `page=1 & pageSize=50` 单页（adapter:261-267），无分页循环。
- 产物（NDJSON/sqlite）**只持久化已构建的 Event 行**，不记录每月原始的 `data.dataList` 项目总数或总页数。
- 因此**无法**从 `.beijing_music_hall_run_20261122/` 确知 2026-11、2026-12 各月接口实际返回了多少项目、是否恰有 ≥50 条被 pageSize 截断。
- 唯一可观察事实：最终事件数 7 远小于 50（这**不构成**「未截断」的证明，仅降低严重截断的直观概率）。
- **结论：截断风险「未验证」，待后续以不越界方式（另行核对原始列表/分页）确认；当前不据此判定数据必然完整。**

---

## 7. SQLite 完整性判断（Q6）

**无实际异常。** 证据：
- `PRAGMA integrity_check` = **ok**。
- crawl_runs 单行：run_id=f8893688…，source=北京音乐厅，outcome=ok_with_output，events_emitted=7，audit_status=complete，query_eligible=1。
- `events.latest_obs_id` 全部指向存在的 observations.obs_id（悬空 = 0）。
- 所有 observation 的 `obs_id == run_id:seq`（0 处不一致）。
- observations 的 run_id ⊆ crawl_runs.run_id。
- observations.source 全部 = 北京音乐厅（单一来源，无混源）。
- 推荐资格投影：observations.is_recommendable 列（3×1）与冻结 `recommend.is_recommendable`（3）一致，events 表同值——投影无失配。

---

## 8. 已确认问题与未验证事项

**已确认（无阻塞）**：
1. 4 场真实音乐会事件因标题-only 分类返回 None → NEEDS_CHECK 不可推荐（含真实票价 ¥80–2027）。这是冻结 classify 的既定高精度行为 + BMH 无节目单字段所致，非采集/投影缺陷；是否真古典**未证实**（见 §4）。
2. 月份级采集会保留窗口上界外（12-31 等）事件于 NDJSON，但下游过滤已实证会排除（OUTSIDE_WINDOW），无推荐污染。

**未验证 / 待确认**：
1. **每月原始项目总数与 pageSize=50 是否截断**——产物无法自证，标记为未验证（§6）。
2. 4 场 NEEDS_CHECK 事件的真实曲目/CLASSICAL 属性——源无节目单文本，不作判定（§4）。

---

## 9. 最终结论

**PASS_WITH_CONCERNS**

- **PASS 依据**：7 条事件 NDJSON↔observation↔event 三方逐条一致；3 条 VERIFIED+CLASSICAL+recommendable=True 事件字段/分类合理、可推荐；SQLite `integrity_check=ok`、外键/引用/投影/源单一均无异常；推荐窗口过滤对窗口外事件正确排除；无重复 event_id。
- **CONCERNS（均非本轮可修、不阻塞当前接入评估）**：
  1. 每月 pageSize=50 与原始项目数是否截断 **未验证**（产物不含原始计数）；
  2. 4 场 NEEDS_CHECK 事件实际 40% 观察量因标题-only 分类为 None 而不可推荐，若后续想覆盖需独立的 classify 词表/节目单接入项（**超出本任务范围，只报告不实施**）。

整体判断：真实数据成功走通全链，达到「单次真实采集验证」预期；未发现数据完整性或推荐资格投影的实际异常。
