# M4-S4-S2-S1 — 最小消费入口设计

**任务性质：** 设计阶段，不实施
**设计日期：** 2026-11-17
**依据：** M4-S4-S2-S0 只读消费调查（结论 READY_FOR_DESIGN）+ M4-S4-S1-R1/R2（已验收发布层）。
**目标：** 为 M4-S4-S1 发布的 `current_run.json`、manifest、CSV 设计一个**最小只读消费入口**，让调用方稳定读取“当前推荐”，不重建 SQLite、不重跑 `run()`、不重算推荐资格。

---

## 一、入口文件与命名确认

**建议新增：`scripts/read_m4_s3_current.py`**（工程根 `scripts/` 下，与 `publish_m4_s3_current.py` 同目录）。

命名与工程组织方式核对（实测）：
- 现有脚本全部位于工程根 `scripts/`（`run_m4_s3_recommendations.py`、`publish_m4_s3_current.py`、`run_m4_s2_read_path.py`、`view_review_history.py` 等）。
- 本项目已有 `run_*`（计算/读取）、`view_*`/`report_*`（只读展示）命名惯例；`read_m4_s3_current.py` 以 `read_` 前缀明确“只读消费”，与 `publish_m4_s3_current.py`（写入指针）形成对称——一个写、一个读。**符合现有组织方式，命名成立。**

`ROOT/PKG/SCRIPTS` 路径解析沿用发布脚本同款写法：
```
ROOT   = Path(__file__).resolve().parents[1]          # 工程根
PKG    = ROOT / "chordin_event_crawler"
SCRIPTS= ROOT / "scripts"
```
发布器在 `M4_S3_CURRENT/` 写指针、`M4_S3_RUNS/<delivery_id>/` 写归档，二者均相对工程根。消费入口以工程根为基准解析指针中的相对路径。

---

## 二、入口接口

**建议形态：一个可 import 的只读函数 + 一个薄 CLI，与发布器对称（复用 `publish()` 的 `root` 接缝模式）。**

```python
# scripts/read_m4_s3_current.py
def read_current(root: Path = None) -> dict:
    """
    只读消费：读取工程根下的 M4_S3_CURRENT/current_run.json，
    解析指针相对路径（限定在 M4_S3_RUNS/ 内），读取归档 manifest + CSV。

    输入:  root  工程根（默认模块 ROOT）。可覆盖以便测试定位 tmp 根。
    返回:  dict（见 §三 输出结构）。
    副作用: 无 —— 只读，不写任何文件，不调用 run()/rebuild/筛选，不重算资格。
    """
```

- `root` 默认 = 模块级 `ROOT`（工程根）；测试/调用方可显式传 tmp 根（复用 M4-S4-S1 的隔离接缝，隔离真实仓库）。
- 内部**不 import `run_m4_s3_recommendations`、不调用 `recommendation_filter`、不触 SQLite**——消费层纯读文件。
- CLI 入口：`python scripts/read_m4_s3_current.py [--root <dir>]`，打印结构化结果 JSON，按状态返回对应退出码（§五错误语义）。

---

## 三、输入、输出结构

### 输入
- 唯一输入：`root`（工程根，默认 ROOT）。
- 读取目标：`<root>/M4_S3_CURRENT/current_run.json`。

### 输出（结构化 dict）
```json
{
  "status": "OK",
  "root": "<工程根绝对路径>",
  "delivery_id": "<id>",
  "pointer": {
      "delivery_id": "...", "generated_at": "...", "local_today": "...",
      "window_days": 30,
      "csv_path": "M4_S3_RUNS/<id>/m4_s3_recommendations.csv",
      "manifest_path": "M4_S3_RUNS/<id>/m4_s3_manifest.json",
      "inputs_dir": "M4_S3_RUNS/<id>/inputs"
  },
  "manifest": { ...run() 原样输出的 manifest 字段... },
  "counts": {
      "rows": <CSV 行数>,
      "recommendable_rows": <manifest["counts"]["recommendable_rows"]>,
      "manifest_status_sum": <manifest["status_counts"] 求和>,
      "on_sale_observed": <CSV 中 recommendation_status=="INCLUDED" 且（严格解析后）ticket_saleable 为 true 的行数；口径与生产端 on_sale_subset_count 一致（R2 修正、R3 定稿）；仅在 §六 步骤0 字段一致性通过后计算>,
      "pipeline_on_sale": <manifest["on_sale_subset_count"]>
  },
  "rows": [ {19 列 CSV 行...}, ... ],
  "issues": []          // 提示：VERIFIED/UNKNOWN 分布、跨源同名等非阻断信息；但“ticket_saleable 值非法/与 ticket_status 矛盾”也记录于此（§6.1(c)），此时 status 必为 ERROR_INCONSISTENT，不返回正常 rows
}
```

- `status` 取值见 §五；仅 `status=="OK"` 时 `rows` 完整，其余状态给出明确错误字段。
- `pointer` 为原样指针；`manifest` 为指向归档的 manifest 原样；`rows` 为逐行解析的 CSV（19 列 dict 列表）。

---

## 四、路径安全规则（核心）

消费入口必须把读取范围**严格限定在 `<root>/M4_S3_RUNS/` 内**，防止损坏/恶意指针越界读取工程根之外或其他目录。

**0. 指针路径必须是相对路径（强约束）。** 发布器（M4-S4-S1-R2 验收）写入 `current_run.json` 的 `csv_path` / `manifest_path` / `inputs_dir` 一律为**相对工程根**的 `/` 分隔路径（由 `rel() = Path(*parts).as_posix()` 构造）。消费入口**只接受相对路径**；若指针中出现绝对路径（`/...` 或以盘符开头的 Windows 绝对路径），直接判 `ERROR_POINTER_ESCAPE`（或 `ERROR_POINTER_INVALID_JSON` 的缺字段类），**绝不把绝对路径当可信指针解析**。

1. **按字段的归档范围（分别写清）**：
   - `csv_path` 与 `manifest_path`：必须都解析落在 `<root>/M4_S3_RUNS/` 内，且**必须位于 `<root>/M4_S3_RUNS/<delivery_id>/` 这个具体归档目录内**（不能指向另一个 delivery_id 的归档）。消费入口**实际读取**这两个文件。
   - `inputs_dir`：仅做**存在性/范围校验**（应解析在 `<root>/M4_S3_RUNS/<delivery_id>/` 内），本入口**不读取**其内容，也不强制其中文件齐全。
2. **归一化 + 前缀/归属校验**：对每个待读路径做
   ```python
   allowed = (root / "M4_S3_RUNS" / pointer["delivery_id"]).resolve()  # 本 delivery 归档根
   scope   = (root / "M4_S3_RUNS").resolve()                            # 全局归档根
   target  = (root / pointer["csv_path"]).resolve()
   if not (target.is_relative_to(scope) and target.is_relative_to(allowed)):
       -> status=ERROR_POINTER_ESCAPE
   ```
   （`manifest_path` 同理；`target.is_relative_to(allowed)` 强制归属本 delivery 归档，杜绝跨归档引用。）
3. **不做 `chdir`/`..` 展开拼接**；一律基于 `root` resolve 后 `is_relative_to` 白名单判定。符号链接也会被 `resolve()` 归一化到真实路径再判——**即使归档内某文件是符号链接指向归档外，`resolve()` 后同样被判越界（`ERROR_POINTER_ESCAPE`）**。
4. **`delivery_id` 一致性（独立写清）**：`pointer["delivery_id"]` 必须与 `csv_path`、`manifest_path` 的第二段（`M4_S3_RUNS/<id>/...` 中的 `<id>`）全部一致。任一不一致 → `ERROR_POINTER_ESCAPE`。此规则防“指针声明 delivery_id=A 却引用 B 归档”的错引。
5. 若路径落在 `M4_S3_RUNS/<delivery_id>/` 内但文件实际不存在 → `ERROR_MANIFEST_MISSING` / `ERROR_CSV_MISSING`（见 §五），不是越界而是缺失，二者区分。

> 边界说明：发布器写入侧已保证相对路径且恒归属 `M4_S3_RUNS/<id>/`；此处**消费侧**校验是防御损坏/被改指针所需的必要白名单（含符号链接归一化），非多余防御层——S0 已确认这是真实风险点，M4-S4-S2 必须收敛。

---

## 五、状态与错误语义

消费入口返回单字母枚举式状态，逐层判定、先到先停（每条都不继续读取更后步骤，杜绝部分读取伪装成功）。

| 状态 | 触发条件 | 语义 / 退出码 |
|---|---|---|
| `OK` | 指针可读、路径在界内、manifest 存在且 `rebuild=="PASS"`、CSV 存在且与 manifest 一致 | 成功；`rows` 完整；退出码 0 |
| `ERROR_POINTER_MISSING` | `<root>/M4_S3_CURRENT/current_run.json` 不存在 | 无当前交付；退出码 2 |
| `ERROR_POINTER_INVALID_JSON` | 指针文件存在但 JSON 解析失败 / 非对象 / 缺关键字段（`delivery_id`/`csv_path`/`manifest_path`） | 损坏指针；退出码 3 |
| `ERROR_POINTER_ESCAPE` | 指针路径为**绝对路径**，或解析后的 `csv_path`/`manifest_path` 不在 `<root>/M4_S3_RUNS/` 内、**或不归属 `<root>/M4_S3_RUNS/<delivery_id>/`**、或 `delivery_id` 与路径第二段不一致、或归档内存在指向归档外的符号链接（`resolve()` 归一后越界） | 越界/改引用；拒绝读取；退出码 4 |
| `ERROR_MANIFEST_MISSING` | `manifest_path` 指向的文件不存在 | 归档不完整；退出码 5 |
| `ERROR_MANIFEST_NOT_PASS` | manifest 的 `rebuild != "PASS"`（含 `STOPPED_RUN_ID_CONFLICT`） | **明确拒绝消费**；退出码 6 |
| `ERROR_MANIFEST_INVALID` | manifest JSON 无法解析 / 缺 `rebuild`/`local_today`/`counts` 关键字段 | 损坏 manifest；退出码 7 |
| `ERROR_CSV_MISSING` | `csv_path` 指向的文件不存在 | 归档无 CSV；退出码 8 |
| `ERROR_CSV_INVALID` | CSV 无法按 UTF-8-sig 解析 / 空表头 / 缺 19 列中任一必需列 | 损坏 CSV；退出码 9 |
| `ERROR_INCONSISTENT` | ① `ticket_saleable` 值非法或与 `ticket_status` 矛盾（§六 步骤 0 / §6.1）；② CSV 行数 ≠ manifest `recommendable_rows`；③ **INCLUDED ∧ 可售**行数 ≠ manifest `on_sale_subset_count`（口径见 §六 步骤 2 / §6.3，R2 修正、R3 定稿） | 本 deliverable 内部不一致；退出码 10 |

- 各错误状态返回**非零退出码** + 结构化 `status`，调用方可据此分支处理。
- 错误顺序固定为上述表格顺序（例如指针缺失时不可能继续报 CSV 缺失）。
- **不抛未捕获异常掩盖根因**：文件读取/JSON 解析异常按其性质映射到上述状态，不外泄 traceback 作为唯一信息。

---

## 六、manifest / CSV 一致性规则

消费入口用**严格顺序的三步校验**确认“指针指向的 manifest 与本 CSV 是否同一次一致交付”，并保证两票务字段（`ticket_status` / `ticket_saleable`）语义无歧义（无需哈希/字节/行数核验）：

**步骤 0 — 字段一致性检查（先于一切统计对账，R3 定稿）**：逐行校验 `ticket_saleable == (ticket_status=="ON_SALE")` 且 `ticket_saleable` 值合法（见 §6.1 (a)(b)）。存在任一非法值或矛盾 → **直接 `ERROR_INCONSISTENT`**，不继续统计、不宣称对账通过。只有全部通过才进入步骤 1/2。

**步骤 1 — 行数一致性**：CSV 数据行数 === `manifest["counts"]["recommendable_rows"]`。

**步骤 2 — 可售子集一致性（口径与生产端完全相同）**：CSV 中 `recommendation_status == "INCLUDED"` **且**（严格解析后）`ticket_saleable` 为 `true` 的行数 === `manifest["on_sale_subset_count"]`。

> **口径依据（R2/R3 只读核实，非按字段名推断）**：生产代码 `scripts/run_m4_s3_recommendations.py` 中
> `on_sale_subset_count = len([r for r in enriched if r["recommendation_status"] == "INCLUDED" and r["ticket_saleable"]])`
> —— 即统计的是 **INCLUDED ∧ saleable 子集**，**不是全部 ON_SALE 行**。故消费端对账也必须按同一子集口径（INCLUDED 且可售）统计，**不能拿“CSV 全部可售行数”去比对**。
> 真实 S4 样本中“全部 ON_SALE=2”与“INCLUDED∧saleable=2”恰巧相等（因两条 ON_SALE 行都恰为 INCLUDED），仅为巧合，不改变上述口径定义。

- 步骤 0/1/2 全部成立 → 通过（`counts` 中如实呈现）。
- 任一步不成立 → `status = ERROR_INCONSISTENT`（退出码 10），**不返回半信任的 rows**。（S4 实测：recommendable_rows=32 = CSV 32 行；INCLUDED∧saleable=2 = on_sale_subset_count=2，两式同时成立；且两票务字段逐行一致。）
- 这三步不是“重算推荐资格”，而是把 manifest 明示的汇总与 CSV、以及 CSV 内两票务字段做**结构性对账/一致性校验**，用于发现“指针指向了不匹配的 CSV/manifest”或“CSV 内部字段被篡改/损坏”。推荐资格判定本身仍完全由冻结 `recommendation_filter` 产出，消费端不重判。

### 6.1 `ticket_saleable` 解析与两票务字段一致性规则（定稿）

CSV 是非类型化文本，`ticket_saleable` 列在 `run()` 写 CSV 时经 `csv.DictWriter` 字符串化（真实 S4 样本值为 `"True"`/`"False"`）。

**(a) 严格字符串 → 布尔解析（定稿，不用 `bool()`）**：

| CSV 原始值 | 解析结果 |
|---|---|
| `"True"` | `true` |
| `"False"` | `false` |
| 其他值（含空/缺失/大小写变体） | **非法值** |

- 禁止使用宽松的 Python `bool(string)` 转换（`bool("False")==True` 是错误）。
- **非法值不静默当作 `False`**：任何 `ticket_saleable` 列值不在 `{"True","False"}` 内，即判定为 **CSV 数据异常 → `ERROR_INCONSISTENT`**（不继续统计对账、不返回正常结果）。

**(b) 两票务字段的正常关系（定稿）**：正常数据下必须满足
`ticket_saleable == (ticket_status == "ON_SALE")`。
- `ticket_status` 是票务状态的语义来源；`ticket_saleable` 是生产端生成并写入 CSV 的可售布尔投影（冻结 `is_saleable`：`ticket_saleable = is_saleable(ticket_status)`，唯一规则 `ticket_status=="ON_SALE"`）。
- 消费端在统计对账**之前**逐行执行此一致性检查。

**(c) 矛盾处理（定稿，消除“记录却仍通过”的歧义）**：若任一行违反 (b)——如 `ticket_saleable` 为 `"True"` 但 `ticket_status != "ON_SALE"`，或反之——消费端：
- **不修改原始 CSV**、**不静默覆盖任一字段**、**不以任一方为准继续报成功**；
- 在 `issues` 中记录具体矛盾行（行号/`latest_obs_id`）；
- **直接返回 `ERROR_INCONSISTENT`**：该数据不被作为“统计一致”的正常结果返回，**不得一边记录字段矛盾、一边仍报告统计对账通过**。

> 依据（R2 只读核实）：`recommendation_filter.classify()` 里 `ticket_saleable = is_saleable(ticket_status)`，唯一规则 `ticket_status=="ON_SALE"`；写 CSV 字符串化为 `"True"`/`"False"`。二者同源，正常产出不会矛盾；若出现矛盾或非法值，是归档被篡改/错搭/损坏的信号 → 按 (c) 返回 `ERROR_INCONSISTENT`，不重算资格、不重筛。
>
> **口径已对账（R2/R3 定稿）**：由于 (b) 先保证 `ticket_saleable == (ticket_status=="ON_SALE")` 对每一行成立，因此对账统计用**严格解析后的 `ticket_saleable is True`** 与用 `ticket_status=="ON_SALE"` 判真**完全等价**，且与生产端 `on_sale_subset_count` 的 INCLUDED∧saleable 口径逐字一致（见 §6.3）。

### 6.2 manifest 关键字段位置与类型（对照真实 S4 manifest，已验证）

消费入口读取归档 manifest 时，以下字段**位置与类型**必须如此（S4 真实 manifest 实证）：

| 字段 | 位置（路径） | 类型 | S4 实值 |
|---|---|---|---|
| `rebuild` | 顶层 `manifest["rebuild"]` | string | `"PASS"`（冲突为 `"STOPPED_RUN_ID_CONFLICT"`） |
| `counts.recommendable_rows` | `manifest["counts"]["recommendable_rows"]` | int | `32` |
| `on_sale_subset_count` | 顶层 `manifest["on_sale_subset_count"]` | int | `2` |
| `status_counts` | 顶层 `manifest["status_counts"]` | dict[str, int] | `{"OUTSIDE_WINDOW": 22, "INCLUDED": 10}` |

- 判定以这些**确切路径/类型**为准；不存在时按 `ERROR_MANIFEST_INVALID` 处理。
- 一致性对账读这三处：`counts.recommendable_rows`（int，行数）、`on_sale_subset_count`（int，**INCLUDED∧可售子集数**，口径见 §六 步骤 2 / §6.3）、`status_counts`（dict，用于求和核对行数时可选）。

### 6.3 R2 核实结论（生产语义，非按字段名推断）

对 `scripts/run_m4_s3_recommendations.py`（只读）与真实 S4 CSV/manifest 的核实结果：

| 项 | 实际计算表达式（代码证据） | 语义 |
|---|---|---|
| `ticket_saleable` | `recommendation_filter.classify()` 内 `is_saleable(ticket_status)`；`is_saleable` 唯一规则 = `ticket_status=="ON_SALE"`（写入 CSV 前经 `csv.DictWriter` 字符串化为 `"True"`/`"False"`） | **当且仅当 `ticket_status=="ON_SALE"`** |
| `recommendation_status` | `rf.filter_recommendations(rows, today)` 逐行生成，写 CSV 原样透传 | 冻结 `recommendation_filter` 判定，消费端**不重算** |
| `on_sale_subset_count` | `len([r for r in enriched if r["recommendation_status"]=="INCLUDED" and r["ticket_saleable"]])`（L132-133、L138） | **INCLUDED ∧ 可售 子集数**（非全部 ON_SALE） |
| CSV `ticket_status` | `read_recommendable_rows()` 从 SQLite 投影原样 | 行级票务状态 |

真实 S4 实证：CSV 32 行；全部 `ticket_status=="ON_SALE"` 行数 = 2；`recommendation_status=="INCLUDED"` 且可售行数 = 2；`manifest.on_sale_subset_count` = 2。三者在此样本相等（两条 ON_SALE 都恰为 INCLUDED）仅属**巧合**，口径仍以代码定义为准（INCLUDED∧可售）。

**消费端对账口径（据此，最终统计表达式）**：统计 CSV 中 `recommendation_status=="INCLUDED"` **且 `ticket_saleable` 为 `true`**（严格解析后）的行数，与 `manifest.on_sale_subset_count` 比较。**步骤 0 已先行保证 `ticket_saleable == (ticket_status=="ON_SALE")` 对每一行成立**，故本统计表达式与生产端 `INCLUDED ∧ saleable` 口径逐字一致（也即与按 `ticket_status=="ON_SALE"` 判真等价，但不以另一套表达式表述）。绝不能把“全部 ON_SALE 行数”当作该字段的对账口径。此为本设计**唯一有效**的消费端统计表达式（不重算 `recommendation_status`、不重筛）。

> 注：R2 时代此处曾以“按 `ticket_status=="ON_SALE"` 判真”表述对账，且与“步骤 0 之后与 `ticket_saleable is True` 等价”相关；R4 统一定稿为上述单一表达式。历史见 §十二/§十三。

---

## 七、字段覆盖及限制（如实，不改生产端）

### 7.1 CSV 完整 19 列（对照真实 S4 表头，逐列）

真实 S4 CSV 表头（有序）共 **19 列**：

1. `source`
2. `evidence_level`
3. `event_id`
4. `event_date`
5. `event_time`
6. `city`
7. `venue`
8. `event_name`
9. `music_scope`
10. `data_status`
11. `ticket_status`
12. `program`
13. `performers`
14. `is_recommendable`
15. `latest_obs_id`
16. `recommendation_status`
17. `review_reason`
18. `ticket_label`
19. `ticket_saleable`

**当前文档此前只枚举了展示相关列，遗漏的 4 列为**：`evidence_level`、`event_id`、`is_recommendable`、`latest_obs_id`。这 4 列**不是展示字段，而是内部/审计字段**，说明如下：
- `evidence_level`：输入证据分级（如 `REAL_RUNTIME`），记录该行来源数据的证据等级，可用于审计/筛选，非展示文案。
- `event_id`：事件指纹（F-id），稳定标识，供关联/去重上下文，非展示文案。
- `is_recommendable`：布尔（M4-S2 的推荐资格标志，本项目所有 CSV 行恒为 `True`，因 `run()` 只投影 `is_recommendable=1` 行），用于下游断言，非展示文案。
- `latest_obs_id`：审计主键（`<run_id>:<seq>`），标识该事件采纳的最新 observation，**内部引用、非展示**。

消费入口应完整读入并**透传全部 19 列**（不丢弃这 4 列），由消费方决定哪些用于展示、哪些用于审计/关联。

### 7.2 CSV 生产代码与字段来源（修正文件名，不引用未确认文件）

CSV 投影实际由 **`scripts/run_m4_s3_recommendations.py`** 生成（**注意文件名是 `run_m4_s3_recommendations.py`，不是 `read_...`**）：

- **字段来源（两名来源拼接为 19 列）**：
  - **前 15 列**由 `run_m4_s3_recommendations.py` 内 `read_recommendable_rows(inputs, db)` 构建（从 SQLite `events` 投影按 `is_recommendable=1` 选出，取 `source, evidence_level, event_id, event_date, event_time, city, venue, event_name, music_scope, data_status, ticket_status, program, performers, is_recommendable, latest_obs_id`）。
  - **后 4 列**由冻结 `pipeline/recommendation_filter.py` 的 `classify()` 附加（`recommendation_status, review_reason, ticket_label, ticket_saleable`）。
  - `run()` 内 `write_csv` 以首行 dict 键集合写出表头（无行时回退模块常量 `_BASE_FIELDS`，该常量同为这 19 列）。
- **本消费入口字段来源**：只读**已产出的 CSV**（19 列原样），**不 import `run_m4_s3_recommendations` / `recommendation_filter` / 不触 SQLite**——不重算、不重新投影。

**当前缺失（仅记录证据，不擅自修改 CSV 生产端）**：`ticket_price / venue_hall / conductor / soloists / source_url / event_status` 六列不在 CSV，但均存在于底层 SQLite `events.event_json`（S0 实证为投影缺口，非数据缺失）。

**后续建议（写在本设计，不改任何生产代码）**：
- 若产品需展示票价/厅/指挥/独奏，属**扩展推荐 CSV 投影列**的决定（在 `scripts/run_m4_s3_recommendations.py` 的 `read_recommendable_rows` 输出键 / `_BASE_FIELDS` 层扩展，需负责人授权），**不在本消费入口内修补**。
- 本消费入口按“现有 19 列”原样输出，**不伪造/合成缺失字段**，不对缺失列给占位法保证。
- 消费方需自行决定是否展示 `data_status=NEEDS_CHECK` 行、`ticket_status=UNKNOWN` 行（S4 样本 30/32 为 UNKNOWN）——这是展示策略，非本入口职责。
- 存在同真实演出跨源两行（源作用域 F-id，CSV 不合并）；消费方不可擅自跨源去重/合并（涉及 Frozen Core identity，属独立立项）。

**不重算资格承诺**：本入口对每行 CSV **原样保留 `recommendation_status`**（INCLUDED/OUTSIDE_WINDOW/NEEDS_REVIEW/CROSSOVER_REVIEW），仅透传，不重新筛选/重判；主列表取哪些状态由消费方按 `recommendation_status` 自行决定。

---

## 八、最小测试范围（设计预期，覆盖“只读消费 + 安全 + 状态”）

只测新增消费入口，不重测已冻结的发布/rebuild/筛选（由 M4-S4-S1/M4-S3/S4 覆盖）：

1. **成功路径**：预置一个合法指针+归档（复用 `publish()` 在 tmp 根生成）→ `read_current(root)` 返回 `OK`，`rows` 19 列、与归档 CSV 一致，`counts` 对账通过。
2. **指针缺失**：无 `current_run.json` → `ERROR_POINTER_MISSING`。
3. **指针 JSON 无效 / 缺字段**：写一段非法 JSON，或合法 JSON 但缺 `delivery_id`/`csv_path`/`manifest_path` → `ERROR_POINTER_INVALID_JSON`。
4. **路径越界**：
   - 相对 `..`：构造 `csv_path="../../escape.csv"` 或落在 `M4_S3_RUNS` 之外 → `ERROR_POINTER_ESCAPE`，断言**未读取任何文件**。
   - **绝对路径**：`csv_path="/absolute/path.csv"`（或 Windows 盘符绝对路径）→ `ERROR_POINTER_ESCAPE`（指针路径只接受相对路径）。
   - **跨 delivery_id 引用**：`csv_path` 指向 **另一** delivery_id 归档（`M4_S3_RUNS/<other>/...`）→ 不归属本 `<delivery_id>/` → `ERROR_POINTER_ESCAPE`。
   - **符号链接越界（新增，点 6）**：在归档内放一个**符号链接指向归档外**的合法 CSV（`M4_S3_RUNS/<id>/m4_s3_recommendations.csv` → `symlink` 到 `<root>/outside.csv`），指针指向该路径。断言：`resolve()` 归一后落在 `M4_S3_RUNS` 之外 → `ERROR_POINTER_ESCAPE`，且**未读取外部目标内容**。（实现用 `Path.symlink_to`，仅 tmp 根，不影响真实仓库。）
5. **manifest 非 PASS**：`rebuild="STOPPED_RUN_ID_CONFLICT"` → `ERROR_MANIFEST_NOT_PASS`，`rows` 为空。
6. **manifest 缺失 / 无效（新增，点 6）**：
   - 删除 `m4_s3_manifest.json` → `ERROR_MANIFEST_MISSING`。
   - manifest 为非法 JSON，或合法 JSON 但缺 `rebuild` / `counts.recommendable_rows` / `on_sale_subset_count` / `status_counts` 关键字段（位置/类型不符）→ `ERROR_MANIFEST_INVALID`。
7. **CSV 缺失 / 无效 / 不一致（点 6 补无效）**：
   - 删除 CSV → `ERROR_CSV_MISSING`。
   - CSV 为非法编码/空表头/缺 19 列中任一必需列 → `ERROR_CSV_INVALID`。
   - 篡改 CSV 行数或 saleable 数（与 manifest 矛盾）→ `ERROR_INCONSISTENT`。
8. **UTF-8 BOM**：归档 CSV 由发布器生成（`utf-8-sig`），断言首列名解析正确、首行中文不乱码。

> 全部用 tmp 根 + synthetic NDJSON（无网络）；不触碰 `recommendation_filter` 及其测试。

---

## 九、明确不做事项（边界）

- 不修改任何代码/测试/配置/数据；不新增除 `read_m4_s3_current.py` 与其测试外的文件。
- 不修改 M4-S4-S1 发布器、`run_m4_s3_recommendations.py`、`recommendation_filter.py`、`sqlite_store.py`。
- 不修改 M4-S2、M4-S3、Event Schema V1.1、Frozen Core 7/7。
- 不建设 Web/API/UI、数据库、调度器。
- 不新增排序、个性化、跨来源合并。
- 不扩展 CSV 生产端（票价等缺失列只在设计层面记录，实现待独立授权）。
- 不增加通用校验框架（仅用标准库 `json`/`csv`/`pathlib`）、不重算推荐资格、不引入并发/锁。
- 不做哈希/字节/行数核验。

---

## 十、结论（是否具备实施条件）

**具备。** 依据 S0（READY_FOR_DESIGN）与发布器（M4-S4-S1-R2 验收）：
- 交付格式（19 列 CSV、manifest 结构、指针字段）已有充分证据；
- 消费入口为其核心交付，最小形态（只读函数 + 白名单路径校验 + 明确状态/退出码 + 结构性对账）已在本设计定型；
- 无冻结对象改动、无未解技术问题；
- 唯一待授权项：**票价等扩展字段是否扩列**（本设计不实施，仅记录，需负责人另行决定）。

**本阶段不实施**：设计已交付，等待独立审查与实施授权。

---

## 十一、M4-S4-S2-S1-R1 本轮具体修正内容

> **历史标记（R4）：** 本节为 R1 历史记录。R1 曾采用的“`ticket_saleable` 其他值视为 `False`”及旧对账规则（按 `ticket_status=="ON_SALE"` 判真对账，且冲突仅记录不阻断），**已由 R3 定稿替代**。当前有效规则以 **§6.1（严格解析，非法值=异常）、§六 步骤 0（字段一致→否则 `ERROR_INCONSISTENT`）与 §十三** 为准；最终统计表达式以 §6.3（`recommendation_status=="INCLUDED" and ticket_saleable is True`）为准。本节历史仅作追溯，不构成当前行为。

本修订仅改设计文档（`M4_S4_S2_S1_READ_CONSUMPTION_DESIGN.md`），未实施代码。对照 R1 审查点逐项如下：

1. **完整 19 列 + 解释遗漏的 4 列**（§7.1 新增）：
   - 新增“CSV 完整 19 列（对照真实 S4 表头，逐列）”小节，按序列出全部 19 列。
   - 明确此前文档只枚举了展示相关列，**遗漏的 4 列为 `evidence_level`、`event_id`、`is_recommendable`、`latest_obs_id`**，并逐列解释其内部/审计用途（非展示文案），且要求消费入口**透传全部 19 列、不丢弃**。
2. **`ticket_saleable` 最小解析规则**（§6.1 新增）：
   - 明确布尔判定的**唯一规范**：真值由 `ticket_status=="ON_SALE"` 判定（冻结 `is_saleable` 规则），不盲信 CSV 字符串。
   - 指定 CSV 字符串→bool 的严格映射 `{"True": True, "False": False}`（其余视为 `False`），规避 `bool("False")==True` 陷阱。
   - 明确对账口径以 `ticket_status=="ON_SALE"` 判真为准，与 manifest `on_sale_subset_count` 比较。
3. **manifest 字段位置与类型确认**（§6.2 新增）：
   - 新增表格对照真实 S4 manifest，明确 `rebuild` 顶层 string、`counts.recommendable_rows` 在 `manifest["counts"]["recommendable_rows"]` 为 int、`on_sale_subset_count` 顶层 int、`status_counts` 顶层 dict[str,int]，并附 S4 实值。
   - 明确以这些确切路径/类型为准，缺失按 `ERROR_MANIFEST_INVALID`。
4. **修正 CSV 投影代码文件名与字段来源**（§7.2）：
   - **修正了引用错误的文件名**：`read_m4_s3_recommendations.py`（不存在）→ **`scripts/run_m4_s3_recommendations.py`**（唯一真实文件，发布器依赖它）。
   - 明确字段来源为**两类拼接**：前 15 列由 `read_recommendable_rows()` 从 SQLite 投影、后 4 列由冻结 `recommendation_filter.classify()` 附加；`write_csv` 首行 dict 键写出、缺行回退 `_BASE_FIELDS`（同为 19 列，均已实测确认）。
   - 消费入口字段来源=只读已产出 CSV，不 import 生产端。
5. **路径相对性 + 按字段归档范围 + delivery_id 一致性分写**（§四 重写）：
   - 新增**强约束 0**：指针路径必须是相对路径，绝对路径直接判越界。
   - 新增**约束 1**：按字段分写归档范围——`csv_path`/`manifest_path` 须归属 `<root>/M4_S3_RUNS/<delivery_id>/` 且被实际读取；`inputs_dir` 仅做存在性/范围校验、不读取内容。
   - 更新校验伪码为**双白名单**（`scope` 全局 + `allowed` 本 delivery 归档根双重 `is_relative_to`），杜绝跨归档引用。
   - **独立写清** `delivery_id` 一致性规则（约束 4）：指针 `delivery_id` 必须与 `csv_path`/`manifest_path` 第二段全部一致，任一不符→越界。
   - §五 `ERROR_POINTER_ESCAPE` 行同步扩充（绝对路径、跨 delivery、符号链接越界）。
6. **补充 MANIFEST_INVALID / CSV_INVALID 测试 + 符号链接越界场景**（§八 扩展）：
   - 新增 manifest 缺失/无效用例（`ERROR_MANIFEST_MISSING` + `ERROR_MANIFEST_INVALID`，含缺关键字段/类型不符）。
   - 新增 CSV 无效用例（非法编码/空表头/缺必需列 → `ERROR_CSV_INVALID`）。
   - 路径越界测试扩展为四类：相对 `..`、**绝对路径**、**跨 delivery_id 引用**、**符号链接指向归档外**（`symlink_to`，断言 `resolve()` 归一后越界且未读取外部目标，仅 tmp 根）。

**边界核验（R1 未越界）**：仅修改本设计文档；未实施消费入口、未改任何代码/测试/配置/数据、未动 M4-S4-S1 冻结对象 / M4-S2 / M4-S3 / Event Schema V1.1 / Frozen Core、未扩展 CSV 生产端、未加哈希/字节/行数核验、未扩大任务范围。已完成并停止，等待独立验收。

---

## 十二、M4-S4-S2-S1-R2 本轮修正内容（on_sale_subset_count 统计口径核实）

> **历史标记（R4）：** 本节为 R2 历史记录。R2 曾采用的“字段矛盾仅记录 issues、不阻断（除非总量对不上）”规则，**已由 R3 定稿替代**；当前两票务字段一旦矛盾**必须返回 `ERROR_INCONSISTENT`**（§6.1(c)、§六 步骤 0、§十三），不再以任一方为准并继续报成功。本节历史仅作追溯，不构成当前行为。

**核实方式：** 只读核查 `scripts/run_m4_s3_recommendations.py` 代码 + 真实 S4 CSV/manifest 实证；未执行网络采集、未发布新归档、未改任何代码/测试/配置/数据。

**核实结论（代码证据）：**
- `ticket_saleable` 由冻结 `recommendation_filter.classify()` 生成 = `is_saleable(ticket_status)`，唯一规则 `ticket_status=="ON_SALE"`（写 CSV 时字符串化为 `"True"`/`"False"`）。
- `recommendation_status` 由 `rf.filter_recommendations(rows, today)` 逐行生成并原样写入 CSV。
- `on_sale_subset_count` = `len([r for r in enriched if r["recommendation_status"]=="INCLUDED" and r["ticket_saleable"]])`（L132-133、L138）——**统计的是 INCLUDED ∧ 可售子集，不是全部 ON_SALE 行**。
- 真实 S4 实证：CSV 32 行；全部 ON_SALE=2；INCLUDED∧可售=2；`manifest.on_sale_subset_count`=2。三者在此样本相等（两条 ON_SALE 恰都 INCLUDED）**仅为巧合**，口径以代码定义为准。

**据此对本设计文档的一致性规则所做的修正（仅文档，不实施代码）：**
1. **§六 检查 2（可售一致性）**：从“CSV 中 `ticket_saleable==True` 行数”改为“CSV 中 `recommendation_status=="INCLUDED"` **且** `ticket_saleable==True` 的行数”，与生产端 `on_sale_subset_count` 的 INCLUDED∧可售口径逐字一致；明确**不能**把“全部 ON_SALE 行数”当对账口径。
2. **§六 新增 6.3**：把 `ticket_saleable`、`recommendation_status`、`on_sale_subset_count`、`ticket_status` 的实际计算表达式/代码行号/语义整理成表，并将真实 S4 四项计数如实记录，注明“相等仅属巧合”。
3. **§6.1 对账口径+矛盾处理**：将 §6.1 对账口径修正为 INCLUDED∧可售子集；**新增矛盾处理规则**——若 `ticket_saleable` 字符串与 `ticket_status` 矛盾，以 `ticket_status` 为准（唯一真值来源），消费端不修改 CSV、仅在 `issues` 记录矛盾行（不阻断，除非总量对不上 → `ERROR_INCONSISTENT`）。
4. **§三 输出 `counts.on_sale_observed`**：由“CSV 中 `ticket_saleable==True` 的行数”改为“`INCLUDED` 且可售的行数（口径与 `on_sale_subset_count` 一致）”。
5. **§五 `ERROR_INCONSISTENT` 行**：触发条件同步改为“INCLUDED∧可售行数 ≠ manifest `on_sale_subset_count`”。
6. **保留的承诺**：仍保留 CSV 原始 `ticket_saleable` 字段透传（不删除/不覆盖）；字符串→布尔的严格解析规则（§6.1）不变；不重算 `recommendation_status`、不重新筛选推荐资格；不扩展 CSV 生产端。

**边界核验（R2 未越界）**：仅修改本设计文档（含新增 §6.3、§十二 与若干处口径修正）；未实施消费入口、未改任何代码/测试/配置/数据、未动冻结对象/生产端、未真实采集/发布、未加哈希/字节/行数核验。已完成并停止，等待独立验收。

---

## 十三、M4-S4-S2-S1-R3 本轮定稿内容（统计口径与矛盾字段处理规则定稿）

**性质：** 仅修订设计文档语义；未实现任何代码、未新增/修改测试、未动生产端与冻结对象。**本轮对 R2 文档语义做了三处定稿，其中一处显式接替 R2 的旧表述。**

**定稿 1 — `ticket_saleable` 严格解析；非法值不再静默当作 `False`（接替 R2 §6.1 表述）。**
- R2 曾写“其他值视为 `False`”；R3 定稿为：值仅允许 `{"True","False"}`，**其他值一律为非法值 → CSV 数据异常 → `ERROR_INCONSISTENT`**，不静默当 `False`、不进正常结果。（§6.1(a)）
- 明确禁止 `bool(string)` 宽松转换（`bool("False")==True` 是错误）。

**定稿 2 — 两票务字段矛盾 → 直接 `ERROR_INCONSISTENT`（接替 R2 §6.1“仅记录不阻断”表述）。**
- R2 曾写“以 `ticket_status` 为准、仅在 issues 记录、不阻断，除非总量对不上”；R3 定稿为：正常关系必须满足 `ticket_saleable == (ticket_status=="ON_SALE")`；**任一矛盾行即返回 `ERROR_INCONSISTENT`**；不修改 CSV、不静默覆盖任一字段、不以任一方为准继续报成功、不出现“记录矛盾却仍报对账通过”。（§6.1(c)）
- `ticket_status` 仍是票务状态的语义来源；但由于先做步骤 0 一致性门，对账用严格解析后的 `ticket_saleable is True` 与 `ticket_status=="ON_SALE"` 完全等价，且与生产端 INCLUDED∧saleable 口径逐字一致。

**定稿 3 — 校验执行顺序明确为“字段一致性 → 统计对账”。**
- §六 改为严格三步：**步骤 0**（逐行 `ticket_saleable == (ticket_status=="ON_SALE")` 且值合法，违者直接 `ERROR_INCONSISTENT`）→ **步骤 1**（行数 vs `recommendable_rows`）→ **步骤 2**（INCLUDED∧可售 vs `on_sale_subset_count`）。
- 明确：统计对账（步骤 1/2）**之前**必须先通过步骤 0；步骤 0 不通过则不宣称对账通过。（§六 引言、§6.1）

**同步检查（R3 §三 所列章节逐一对齐）：**
- **§三 `counts.on_sale_observed`**：口径为 INCLUDED∧（严格解析后 `ticket_saleable` 为 true），且注明“仅在 §六 步骤 0 通过后计算”。
- **§三 `issues` 字段**：注明“`ticket_saleable` 值非法/与 `ticket_status` 矛盾”也记录于此，但此时 `status` 必为 `ERROR_INCONSISTENT`、不返回正常 rows——消除“记录矛盾却仍通过”的歧义。
- **§五 `ERROR_INCONSISTENT`**：触发条件补全为三类——① 字段值非法/矛盾（步骤 0）；② 行数不符（步骤 1）；③ INCLUDED∧可售子集不符（步骤 2）。
- **§六 步骤 2 / §6.3**：统计表达式统一为 `recommendation_status=="INCLUDED" and ticket_saleable is True`，与生产端 `on_sale_subset_count` 逐字一致。
- **§6.3 真实 S4 证据**：继续注明 CSV 总行 32、全部 ON_SALE=2、INCLUDED∧ON_SALE=2、`on_sale_subset_count=2`，并明确“本次样本中两个行数相等只是数据分布巧合，不代表统计口径相同”。

**明确不做（R3 验收边界）**：未实现 `read_m4_s3_current.py`、未新增/修改测试、未修改 `run_m4_s3_recommendations.py`、未修改冻结 `recommendation_filter.py`、未触碰 M4-S3/M4-S2/Event Schema V1.1/Frozen Core 7/7、未真实采集/发布、未做 SHA/哈希/字节/行数核验、未增加额外防御层或扩大设计范围。

**边界核验（R3 未越界）**：仅修改 `M4_S4_S2_S1_READ_CONSUMPTION_DESIGN.md` 一个文件；未改任何代码/测试/配置/运行数据或其他文档。本设计定稿，等待独立验收；验收通过后再进入 M4-S4-S2-S2 消费入口实现与定向测试，届时才授权新增读取脚本与测试，本轮不自行开始实施。

---

## 十四、M4-S4-S2-S1-R4 本轮修订内容（最终统计表达式统一 + 历史规则标记）

**性质：** 仅修订设计文档两处，未引入新设计范围；未改代码/测试/配置/数据、未动生产端与冻结对象。

**修订 1 — §6.3 最终统计表达式统一：**
- 将 §6.3 末段“按 `ticket_status=="ON_SALE"` 判真的可售行数”表述，统一为最终表达式 `recommendation_status=="INCLUDED" and ticket_saleable is True`（严格解析后）。
- 补充：步骤 0 已先行保证 `ticket_saleable == (ticket_status=="ON_SALE")`，故该表达式与生产端 `INCLUDED ∧ saleable` 口径逐字一致；明示此为**唯一有效**消费端统计表达式，不重算 `recommendation_status`、不重筛。
- 加注说明 R2 时代旧表述已被本表达式统一（历史见 §十二/§十三）；未另起一套统计表达式。

**修订 2 — 历史 R1/R2 规则标记为已被替代（保留原历史文本，不删除、不伪造）：**
- §十一 开头加历史标记：R1 曾采用的“`ticket_saleable` 其他值视为 `False`”及旧对账规则已由 R3 定稿替代；当前以 §6.1、§六 步骤 0、§十三 为准。
- §十二 开头加历史标记：R2 曾采用的“字段矛盾仅记录 issues、不阻断”规则已由 R3 定稿替代；当前字段矛盾必须返回 `ERROR_INCONSISTENT`。

**验收对照：**
1. 当前有效统计表达式全文统一（§六 步骤 2、§6.3、§6.1 口径注均以 `ticket_saleable is True` 为操作表达式）✓
2. 历史 R1/R2 规则明确标记为已被替代、历史原文保留 ✓
3. R3 定稿内容保持不变，未引入新的设计范围/校验规则/防御层 ✓

**边界核验（R4 未越界）**：仅修改 `M4_S4_S2_S1_READ_CONSUMPTION_DESIGN.md`；未改任何代码/测试/配置/运行数据或其他文档；未做 SHA/哈希/字节/行数核验；未进行真实采集或发布；未增加防御层。设计阶段收尾，等待独立验收；验收通过后关闭 M4-S4-S2-S1，进入 M4-S4-S2-S2 实施授权。
