# M5-S1-S1 — 可行动字段最小实施报告

**任务性质：** 最小实施（已授权）
**实施日期：** 2026-11-21
**工程根：** `C:\Users\98593\Documents\Chordins\chordin_event_crawler`
**依据：** M5-S1-S0 设计确认（`READY_WITH_CONCERNS`）+ 任务书授权「唯一允许修改的生产代码文件 = `scripts/run_m4_s3_recommendations.py`」
**交付物：** 本报告（新增文件）+ `scripts/run_m4_s3_recommendations.py`（唯一生产代码改动）。

> **执行承诺：** 严格按任务书 §三 冻结边界执行；未新增 `buy_url`、未将 `source_url` 冒充购票链接；未修改 Event Schema / Frozen Core 7/7 / `recommendation_filter.py` / 冻结消费者 / 冻结渲染器 / 发布器 / SQLite / NDJSON / Runtime / Notion。未新增 SHA / 哈希 / 行数 / 字节数等审计指标。仅用既有五份真实 NDJSON 离线验证，未采集、未启 Runtime、未访问网络。

---

## 一、最终结论

**`PASS_WITH_CONCERNS`（生产改动功能正确；一处冻结测试契约冲突需负责人决策，见 §六）**

- **生产改动已验证功能正确**：22 列输出、三字段逐项可溯源、原有 19 列值/判定完全不变、冻结消费者与冻结渲染器（**未改动代码**）均正常读取/渲染。
- **CONCERN（不属代码缺陷，属任务边界问题）**：冻结测试 `test_m4_s4_s2_read_current.py:165` 用**精确集合相等**断言消费行键 == 19 列。19→22 扩列后该断言必然失败（多 3 键）。该测试是**冻结对象**（M4-S4-S2-S2 冻结记录 §一），任务 §三 禁止我修改冻结内容 → **按任务 §五「遇到设计报告未覆盖问题先停止并报告」处理**，未自行改冻结测试。

---

## 二、修改文件及具体修改内容

**唯一生产代码文件：`scripts/run_m4_s3_recommendations.py`（非冻结；M4-S4-S2-S2 冻结记录 §七 明示其不在冻结对象内），共 3 处：**

1. `read_recommendable_rows`：从 `event_json` 追加投影三个字段（置于原字段之后，保证原 19 列靠前）：
   ```python
   "source_url": ev.get("source_url"),
   "ticket_price": ev.get("ticket_price"),
   "venue_hall": ev.get("venue_hall"),
   ```
2. `_BASE_FIELDS` 末尾追加三列（19 → 22）：
   ```python
   "source_url", "ticket_price", "venue_hall",
   ```
3. `run()` 中 CSV 写入列序由 `list(enriched[0])` 改为 `_BASE_FIELDS`（必要性说明见下）。

> **为什么需要第 3 处**：CSV 实际列序由 `write_csv(..., list(enriched[0]))` 的 dict 插入序决定。而 `filter_recommendations`（冻结）会在行 dict 尾再追加 4 个派生列，导致若仅做第 1/2 处，3 个新列会落在 `latest_obs_id` 与派生列之间、**破坏「原有 19 列顺序连续放在最前」**（任务 §四.3 要求）。改用 `_BASE_FIELDS` 作列名（22 键每行齐全），使 CSV 列序 = 19 原列原序 + 3 新列在末，精确满足「19→22、新列在 `_BASE_FIELDS` 末尾追加」。属本文件的极小、仅在列序层面的改动，不改变任何值/判定。

---

## 三、三个字段的投影结果（真实数据，基线日期 2026-11-17）

CSV 输出 22 列，顺序：原 19 列（与参考逐字一致）+ `source_url / ticket_price / venue_hall`。

32 行推荐中三字段逐行追溯至 `latest_obs_id` 对应观测 `event_json`：
- **96 个单元格（32 行 × 3 字段）零真实不一致**：84 个非空值**逐字相等** + 12 个「CSV 空串 == event_json None/空」（正确「未知」序列化）。
- 非空值抽样（语义均符合设计）：

| 来源 | 示例 ticket_price | 示例 venue_hall | source_url 语义 |
|---|---|---|---|
| SZYYT (24行) | `380（VIP)、280、180、120元…` | `五楼小剧场` | 详情页 `szyyt.com/performance/show_*` |
| SZSO (6行) | `''`（未知，非免费） | `''`（未知） | 详情页 `sso.org.cn/infodetail.action` |
| SZBO (2行) | `680.00/480.00/380.00/280.00/180.00/50.01` | `歌剧厅`/`多功能厅` | 票通 `/piao/...html` 票档落地页 |
| 乐游 (0行) | — | — | 未进推荐（全 NEEDS_CHECK），如实 |

- **`source_url` 均以「来源详情/落地页」语义呈现，未标记为购票链接；`ticket_price` 缺失 = 空串（未知），绝不显示免费。**

---

## 四、CSV 19→22 列验证结果

- 列数 22；前 19 列与参考 CSV `m4_s3_recommendations.csv` **列序逐字相同**，末 3 列 = 新增字段。
- 32 行 / `INCLUDED=10` / `OUTSIDE_WINDOW=22` / `on_sale=2` 与基线完全一致（基线日期 2026-11-17）。
- 原有 19 列**值零差异**（逐行逐列 vs 参考 CSV）。

---

## 五、必要回归测试结果

**（均为既有冻结/既有代码，未修改；离线、用既有五份 NDJSON）**

1. **冻结消费者 `read_m4_s3_current.read_current`**（未改动）：对 22 列 CSV → `status=OK`、`rows=32`、`on_sale_observed=2`、`delivery_id=m5s1s1-test`（隔离 temp root，经冻结 `publish` 接缝产出 22 列归档）。**证明消费者多列容忍，扩列不破坏消费代码。**
2. **冻结渲染器 `render_m4_s3_current.render`**（未改动）：对 22 列归档 → `status=OK`、`rows=32`，Markdown 生成 `票价：` 与 `来源页面：` 丰富行（真实价格正确渲染）。**原展示行为不变并正确。**
3. **票务语义**：`ticket_status==UNKNOWN` 的 `ticket_saleable` 恒为 False；`ON_SALE` 恒为 True；`ticket_price` 无 `0`/`免费` 伪装值。**0 违规。**
4. **行数/判定**：32 行，INCLUDED/OUTSIDE_WINDOW 分布、on_sale=2、`cross_source_fid_groups=0` 均不变。

**定向测试套件**（`test_m4_s3_recommendation_filter / test_m4_s4_s1_publish / test_m4_s4_s2_read_current / test_render_m4_s3_current`）：**87 passed / 2 skipped / 1 failed（见 §六）**。

---

## 六、阻塞问题与处置（按任务 §五 停止并报告）

**唯一失败：`test_m4_s4_s2_read_current.py::test_success_via_frozen_publisher`（第 165 行）**

```python
assert set(res["rows"][0].keys()) == set(CSV_COLS)   # CSV_COLS = 冻结测试内的 19 列清单
```

- **成因（非本改动缺陷）**：该**冻结测试**对消费输出行键做**精确集合相等**断言，写死于 19 列契约。授权扩列 19→22 后，输出行键**必然**多 `source_url / venue_hall / ticket_price` 三键 → 断言必失败。这是「扩列」这一授权动作的**直接且不可避免**的结果。
- **为何不改**：该测试文件 `test_m4_s4_s2_read_current.py` 是**冻结对象**（`M4_S4_S2_S2_FREEZE_RECORD.md` §一 明确列之为「冻结测试」）；任务 §三 禁止修改冻结内容；任务 §五 明令「不得修改冻结记录，不得宣称未实际执行的测试通过…先停止并报告，不得自行扩大修改范围」。
- **设计报告未覆盖点**：M5-S1-S0 §7 只断言「消费者**代码**多列容忍、status=OK」（已证真），未预见到同一冻结测试文件内存在**精确列集相等**断言需同步扩为 22 列——这触碰冻结测试边界，超出本次授权。
- **建议处置（需负责人决定，不在本次授权内）**：
  - **路线 A（推荐）**：负责人明确授权更新冻结测试 `CSV_COLS` 为 22 列（追加三字段），使断言与新契约一致。改后该测试即可转绿。
  - **路线 B**：若暂不更新冻结测试，则扩列变更与既有冻结测试无法同时绿；需接受「生产功能正确 + 一项冻结测试待同步」的状态，或回退扩列。
  - 无论何者，**本次生产改动均已功能验证正确**，冻结消费者 / 冻结渲染器代码均未改且工作正常。

**当前状态如实声明：** 生产改动完成且功能验证通过；存在 1 项冻结测试契约冲突，**未**为掩盖失败而修改冻结测试、**未**宣称全绿通过。处置方案等待负责人授权。

---

## 七、结论

- 生产代码改动（`scripts/run_m4_s3_recommendations.py`，仅此文件）已完成，3 个可行动字段正确投影进 22 列 CSV，16 项功能验证（列数/列序/溯源/19 列守恒/票务语义/冻结消费者/冻结渲染器）全部通过。
- **`PASS_WITH_CONCERNS`**：功能正确，但冻结测试 `test_m4_s4_s2_read_current.py:165` 的精确列集断言需负责人授权更新（扩为 22 列）后方可全绿。若严格按「不得改冻结测试」，则此处为任务边界阻塞项，交由负责人决策。
