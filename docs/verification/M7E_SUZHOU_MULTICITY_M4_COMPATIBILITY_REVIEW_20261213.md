# M7-E 发布前核查：Anticket 多城市（上海+苏州）M4 兼容性审查

- 日期：2026-12-13
- 性质：**只读发布前核查**。不修改代码、不修改配置、不运行正式 M4、不生成正式 delivery、不切换 current_run。
- 候选输入：`._m7e_anticket_recapture_20261213/inputs/anticket-c8123a4102a945f0957133c19d523be9.ndjson`（含 上海 37 条 + 苏州市 6 条）。
- 结论先行：**现有 M4 流程能安全处理该多城市输入**；苏州市未被启用、按"未知城市"NEEDS_REVIEW 每事件诚实跳过，不影响上海 37 条。无需修改代码或配置。

> 证据标注约定：**【代码证实】**＝由源码路径直接支持；**【测试证实】**＝由既有测试断言支持；**【未验证/推断】**＝未执行正式 M4、据代码路径推断。

---

## 1. 检查范围与代码版本

- 分支 `master`；HEAD `82d2f6c`（含 M7-D G1 修复 `b00db96`）。工作区无代码/配置改动。
- 只读检视文件：
  - `chordins_core/pipeline/recommendation_filter.py`（`CITY_TZ`、`classify`、`local_today`）
  - `chordins_core/pipeline/sqlite_store.py`（rebuild / events 投影 / `is_recommendable` 派生）
  - `chordins_core/pipeline/recommend.py`（`is_recommendable`）
  - `chordins_core/pipeline/normalize.py`（`_CITY_CANONICAL` / `normalize_city`）
  - `scripts/run_m4_s3_recommendations.py`、`scripts/run_m4_s2_read_path.py`（M4 输入消费路径）
  - 相关测试：`tests/test_m4_s3_recommendation_filter.py`、`tests/test_prepare_shoac_publish.py`
- 未运行正式 M4；下述"运行结果"均为对 **候选输入内容 + 既有代码路径 + 既有测试**的静态推导，非真实发布；所有此类结论标注【推断】。

---

## 2. `CITY_TZ` / `_CITY_CANONICAL` 核查结果

### 2.1 CITY_TZ（recommendation_filter.py:50-59）
```python
CITY_TZ = {"深圳","广州","上海","北京","南京","天津","香港"}  # 均 Asia/Shanghai（香港 Asia/Hong_Kong）
```
- **苏州 / 苏州市 不在 CITY_TZ**。【代码证实】

### 2.2 _CITY_CANONICAL（normalize.py:57-58）
```python
_CITY_CANONICAL = {"上海市":"上海", ...}
```
- 仅 `上海市→上海` 有映射；**苏州市 无映射** → `normalize_city("苏州市")` 返回原值 `"苏州市"`。【代码证实】
- 因此 苏州事件 canonical city 为 `苏州市`，与 `上海` 不同；`event_id` 指纹（make_event_id 用 canonical city）不会与上海事件冲突。【代码证实】

### 2.3 城市规范化入口
- 入口为 `normalize_city`（`chordins_core/pipeline/normalize.py`），仅做 `_CITY_CANONICAL` 查找，未知值原样返回（"never invent data"）。【代码证实】

### 2.4 M4 输入验证与城市过滤逻辑
- M4 输入消费路径（`run_m4_s3_recommendations` → `sqlite_store.rebuild` + `read_recommendable_rows` + `recommendation_filter.classify`）中：
  - **rebuild**：`sqlite_store.py` 不含任何 `CITY_TZ` 引用，不按城市拒绝/过滤；所有 event 均重建。【代码证实】
  - **`is_recommendable` 派生**：`sqlite_store` 用 `recommend.is_recommendable`＝`data_status==VERIFIED ∧ music_scope==CLASSICAL`，**无城市依赖**。【代码证实】
  - **城市过滤唯一出现在 `classify`**：`if city not in CITY_TZ → NEEDS_REVIEW("未知城市")`，**逐条事件**，不抛异常。【代码证实】
- **结论**：苏州**未具备 CITY_TZ 城市配置**，但这不会使整个输入失败（见 §4/§5）。

---

## 3. 单一 Anticket NDJSON 多城市输入的实际处理路径【代码证实 + 推断】

沿候选输入（一次含上海 37 + 苏州市 6）走现有链路：

1. **sqlite_store.rebuild(入力目录, db)**：读 NDJSON，对所有 event 行建 observation + events 投影；无城市校验、无城市过滤、**不因苏州报错**；所有 43 条（含 6 苏州）进入事件投影。【代码证实】
2. **read_recommendable_rows**：`SELECT ... WHERE e.is_recommendable=1`——`is_recommendable` 由 `VERIFIED∧CLASSICAL` 派生（无城市判断）。苏州 6 条中仅 1 条（克莱德曼苏州站，CLASSICAL+VERIFIED）`is_recommendable=1` 进入此读集；其余 5 条（NON_CLASSICAL/None/MIXED）在其上就被排除（按分类，非按城市）。【代码证实 + 对候选输入的确定性结果】
3. **recommendation_filter.classify(row, today)**：对进入读集的每条逐条判定。苏州记录（`city="苏州市"`）**不在 CITY_TZ** → `recommendation_status="NEEDS_REVIEW"`、`review_reason="未知城市"`，**不抛异常、不是 INCLUDED**。【代码证实】既有测试 `test_unknown_city_needs_review`（`city="某地"` → NEEDS_REVIEW）印证同逻辑。【测试证实】

**多城市兼容性结论**：
- **允许单一来源输入含多城市**：是。【代码证实】
- **按每条 Event 的 city 独立处理**：是——`classify` 为纯逐条函数，`filter_recommendations` 对 rows 逐个 `classify`。【代码证实】
- **苏州是否会被错误归入上海**：否——canonical city 保持 `苏州市`，`event_id` 与上海不同，不冲突。【代码证实】
- **是否因苏州未启用导致整个输入失败**：否——rebuild/read/classify 均不因未知城市抛错（从未知城市→NEEDS_REVIEW 仅逐条）；`test_other_cities_unchanged_by_tianjin` 印证多城市互不干扰。【代码证实 + 测试证实】
- **是否影响上海 37 条**：否——上海在 CITY_TZ，`classify` 正常；苏州处理与上海相互独立。【代码证实】
- **是否存在静默丢弃或错误城市归属**：无静默丢弃（苏州逐条得 NEEDS_REVIEW，显式可审计）；无错误归属（未映射成上海）。【代码证实】

---

## 4. 六条苏州记录逐条核查

数据来源：候选 NDJSON（苏州 6 条，venue 均为 苏州狮山大剧院）。`is_recommendable` 为按 `VERIFIED∧CLASSICAL` 派生值。

| event_id | event_name | event_date | city | venue | scope | status | is_recommendable | M4 链路结果【推断】 |
|---|---|---|---|---|---|---|---|---|
| 85e13659 | [苏州站]奥地利维也纳新年之声交响乐团《新年音乐会》 | 2026-12-20 14:30 | 苏州市 | 苏州狮山大剧院 | None | NEEDS_CHECK | 0 | **B**（不进入推荐；重建/读集均通过，但 `is_recommendable=0` 不入推荐读出） |
| cc13e3e8 | [苏州站]乐园 管弦时光--新年音乐会 | 2026-12-31 22:30 | 苏州市 | 苏州狮山大剧院 | NON_CLASSICAL | VERIFIED | 0 | **B**（同上，NON_CLASSICAL） |
| 718805a4 | [苏州站]海阔天空·致敬传奇BEYOND摇滚演唱会 | 2027-01-02 19:30 | 苏州市 | 苏州狮山大剧院 | MIXED | VERIFIED | 0 | **B**（同上，MIXED） |
| cbbbb518 | [苏州站]音乐剧《梦断花都》 | 2027-01-12 19:30 | 苏州市 | 苏州狮山大剧院 | NON_CLASSICAL | VERIFIED | 0 | **B**（同上，NON_CLASSICAL） |
| d210d36a | [苏州站]爱·永恒—克莱德曼2027新春钢琴音乐会苏州站 | 2027-01-30 19:30 | 苏州市 | 苏州狮山大剧院 | CLASSICAL | VERIFIED | **1** | **C 的近似/本轮 A? 实为"进入后续但被城市配置按 NEEDS_REVIEW 过滤"** —— 见下 |
| dede4af8 | [苏州站]上海越剧院越剧《红楼梦》 | 2027-03-12 14:30 | 苏州市 | 苏州狮山大剧院 | None | NEEDS_CHECK | 0 | **B**（同上） |

**六条归类（对应任务 §二.3 的 A/B/C/D）**：
- **5 条（85e13659 / cc13e3e8 / 718805a4 / cbbbb518 / dede4af8）→ B**：在 `is_recommendable=1` 读集就被排除（按分类，非按城市），不进推荐；不影响上海。
- **1 条（d210d36a 克莱德曼苏州站，CLASSICAL+VERIFIED，is_recommendable=1）→ C 的"验证结果而非错误"**：进入 read_recommendable_rows，经 `classify` 因城市 `苏州市∉CITY_TZ` 得 `NEEDS_REVIEW("未知城市")`，**不生成 INCLUDED、不抛异常**。这是"因城市配置缺失而落到 NEEDS_REVIEW"的单条结果，**不会失败输入、不影响上海**。
- **无 A / 无真实"验证错误/崩溃"（C 的报错义）**。

**须明确**：以上"链路结果"是**基于代码路径与候选输入内容的静态推导【推断/代码证实】**，并非真实运行 M4 的输出；未运行正式 M4 前不会产生真实 CSV。

---

## 5. 上海 37 条是否受影响

- **否**。上海 ∈ CITY_TZ；rebuild 逐事件、`is_recommendable` 无城市依赖、`classify` 逐条且对外城记录不修改上海。苏州处理与上海完全独立。【代码证实】
- 候选输入内上海 37 条全部在今日之后、ticket 全 UNKNOWN；可推荐基线 9 条中上海相关（如 22870 南迁、咏春、玫瑰之声等）属 CITY_TZ 内城市，不因并存苏州而改变。

---

## 6. 输入级失败 / 静默丢弃 / 错误城市归属 核查

- **输入级失败**：不存在。`sqlite_store.rebuild` / `read_recommendable_rows` / `classify` 均无因苏州断言的失败路径；`inspect_inputs`（run_id/跨源 F-id 校验）亦无城市门。【代码证实】
- **静默丢弃**：不存在。苏州逐条落入 `NEEDS_REVIEW("未知城市")`（可审计）或被 `is_recommendable=0` 的门排除（该排除是分类门，非城市静默丢失；原始苏州记录仍保留在 NDJSON / events 投影）。【代码证实 + 推断】
- **错误城市归属**：不存在。`苏州市` 未经任何映射变为 `上海`（_CITY_CANONICAL 仅映射 上海市→上海）。【代码证实】

---

## 7. 最小处理建议

- **现有 M4 已能安全处理该多城市输入** → **建议保持现状，不改代码、不改配置**（满足"苏州未启用但能安全跳过"的最保守情形）。
- **本次保留 6 条苏州原始事实、不启用苏州**：苏州记录完整保留在候选 NDJSON（`苏州市` 原样），并按现有规则逐条 `NEEDS_REVIEW` 落到推荐之外；不被删除、不被误归上海。
- **无阻塞、无需修复**：不满足"导致整个输入失败或影响上海"的阻塞条件，因此**不提出修复方案、不扩大城市启用范围**。
- **明确不做的**：不因本次 Anticket 输入把 苏州/Jiangsu 加入 `CITY_TZ` 或 `_CITY_CANONICAL`（那属 Owner 决策，超出本只读核查）。

---

## 8. 是否满足进入正式 M4 运行的前置条件

- **满足**（就本核查范围）：新 Anticket 输入含上海+苏州时，现有流程——
  1. 重建不失败；
  2. 上海 37 条正常、苏州逐条按规则落到推荐外；
  3. 无输入级失败、无静默丢弃、无跨城市错误归属；
  4. 苏州未启用为"NEEDS_REVIEW"而非"错误/崩溃"。
- **前置条件内的决策点（供 Owner，非阻塞）**：
  - 苏州 6 条在正式 M4 中将以 `NEEDS_REVIEW("未知城市")`/`is_recommendable=0` 呈现，**不会进入推荐**——这是否符合预期需 Owner 确认（若未来要推荐苏州，需另行 Owner 决策启用 CITY_TZ，本轮不启用）。
  - 正式运行时 `today` 决定窗口与 INCLUDED 集（如 22870 南迁当前在窗外）。
- **未调用的结论标注**：以上为代码+测试证实 / 静态推断，**未执行正式 M4**；真实发布需另行授权。

---

## 9. 合规确认

- 未运行正式 M4、未生成正式 delivery、未修改 `current_run`（仍为 `20261210-145414-247553`）。
- 未修改 `CITY_TZ` / `_CITY_CANONICAL` / Event / M4 / 推荐逻辑 / Anticket 输入 / 候选 NDJSON。
- 未新增城市映射、未提交、未推送 Git、未清理历史文件/数据库。
- 未执行与本次核查无关的审计。

**停止点**：只读核查完成，已停止。报告为 `docs/verification/` 文档，未提交，等待 Owner Review 与进一步授权。
