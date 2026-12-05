# M4-S5-S1 — 真实发布与消费验证设计

**任务性质：** 只读设计（DESIGN_ONLY），不执行真实发布、不执行真实消费、不访问网络。
**设计日期：** 2026-11-17
**工程根：** `<HOME>\Documents\Chordins\chordin_event_crawler`
**设计依据：** M4-S4 关闭时保留的 `NOT_RUN / UNVERIFIED` 后续真实运行验证项（`M4_S4_FINAL_CLOSEOUT_REPORT.md` §五），及 `M4_S5_S0_NEXT_PHASE_INVESTIGATION.md` 候选 A 的授权路径（L166/L167「需先有一个真实发布归档（负责人另行授权）」，状态可升级验证）。
**验证方式：** 只读。本阶段未修改任何代码/测试/配置/数据库/业务数据，未运行真实采集/发布/消费，未做 SHA/哈希/字节/行数核验（遵守「不做哈希核验」限制），未修改冻结记录，未修改 Notion。

---

## 〇、结论（本设计交付结论，供负责人审批）

**结论：`READY_FOR_EXECUTION`**

- 依据已有冻结代码与真实输入，一次受控真实「发布 → 消费」验证**可安全执行**，且**可用独立临时工程根隔离，不污染正式工程根**。
- 唯一且确凿的接口约束：**发布器 CLI 无法通过其既有参数指定独立根目录**（`main()` 硬编码模块 `ROOT`，无 `--root` 参数），因此真实发布**必须经由冻结代码暴露的 `publish(inputs, root=<isolated>)` 函数接缝驱动**，而非 CLI。该接缝已被 M4-S4-S1 冻结设计与 C1 关注项明确认可为隔离执行的正规途径（`publish(root=tmp)`），不修改任何冻结代码。
- 消费侧 CLI `read_m4_s3_current.py` **自带 `--root`**，可直接对隔离根消费。
- 前提条件（全部已在本报告核实，执行时按 §三/§四 复核一次）：
  1. 5 份输入 NDJSON 存在且为真实 REAL_RUNTIME 产物（`run_id` 无冲突）；
  2. 隔离根中不存在 `M4_S3_RUNS/<delivery_id>` 归档（冲突守卫 `PublishError code=3` 前置拒绝）；
  3. 以**单发布者、串行**方式执行（冻结约束）。

> 与任务书停止条件一致：本阶段只设计、不执行。设计完成后停止，等待负责人授权真实运行。

---

## 一、目标（对应任务书 §一）

针对 M4-S4 关闭时保留的 `NOT_RUN / UNVERIFIED` 项，设计一次**最小真实发布→消费验证**，将发布与消费链路从「仅 tmp/synthetic 验证」升级为「对真实输入的真实端到端」验证。本阶段只设计，不执行。

设计目标映射到任务书 §四 验收标准：
| 验收标准 | 本设计对应步骤 |
|---|---|
| 真实发布归档成功生成 | `publish()`（见可执行方案）在隔离根生成 `M4_S3_RUNS/<delivery_id>/` 归档 |
| 当前指针正确指向该归档 | 核对 `M4_S3_CURRENT/current_run.json` 字段与真实归档匹配 |
| 消费器返回 OK | `read_current(isolated_root)` 返回 `status == "OK"`，退出码 0 |
| CSV 行数与 manifest 对账一致 | 消费器自带的三步一致性检查（row count vs `recommendable_rows`、INCLUDED&saleable vs `on_sale_subset_count`）通过 |
| 不修改任何冻结代码 | 仅调用冻结函数/CLI，不改 `publish_m4_s3_current.py` / `read_m4_s3_current.py` / `run_m4_s3_recommendations.py` / `recommendation_filter` / `sqlite_store` |
| 不覆盖任何既有归档 | 隔离根全新；既有真实 `run()` 产物在 `.m4_s3_s4_joint_validation_20261117/` 不动；正式工程根 `M4_S3_RUNS/`/`M4_S3_CURRENT/` 现不存在 |
| 不触发未授权的真实采集或数据库重建 | `run()` 只从既存 NDJSON 重建临时库（详见 §二 Q1/Q2），不触网、不覆盖正式 SQLite |

---

## 二、必须先核实的关键问题（依据实际代码与既有证据）

以下全部基于对 `scripts/publish_m4_s3_current.py`、`scripts/run_m4_s3_recommendations.py`、`scripts/read_m4_s3_current.py`、`scripts/run_m4_s2_read_path.py`、`chordin_event_crawler/pipeline/sqlite_store.py`、`chordin_event_crawler/pipeline/recommendation_filter.py` 的**代码实读**，以及对 `.m4_s3_s4_joint_validation_20261117/` 真实产物与输入 NDJSON 的**实读**，非按函数名称推断。

### Q1 — `publish_m4_s3_current.py` 调用 `run_m4_s3_recommendations.run()` 是否会触发真实网络采集？

**不会。** 证据链：
1. **发布器不含任何采集代码。** `publish_m4_s3_current.py` 仅 import `run_m4_s3_recommendations as rm` 与 `recommendation_filter`；它不做 HTTP、不调 adapter、不发起 crawl。全部写盘操作限于 `root/M4_S3_RUNS/...` 与 `root/M4_S3_CURRENT/...`。
2. **`run()` 的输入全部来自磁盘 NDJSON。** `run_m4_s3_recommendations.run(inputs, output_dir, today)` 把 `inputs`（`list[(ndjson_path, source, evidence_level)]`）逐个 `shutil.copyfile` 到 `tempfile.mkdtemp()` 下的临时目录，再调用 `sqlite_store.rebuild(audit_dir=临时目录, out_db_path=临时DB)`（`run_m4_s3_recommendations.py:105-119`）。
3. **`sqlite_store.rebuild` 纯本地读 NDJSON。** `rebuild()` 只 `audit_dir.glob("*.ndjson")` + `audit_log.replay(f)` 解析（`sqlite_store.py:334-356`）；`replay()` 是既有冻结解析器，读文件、不触网。源码无 `requests`/`urlopen`/`http` 调用。
4. **`inspect_inputs` 亦只读文件。** `run_m4_s2_read_path.inspect_inputs`（`run_m4_s2_read_path.py:17-41`）逐行 `json.loads` 已存在 NDJSON，用于 run_id 唯一性闸门与跨源 F-id 证据表，纯本地。

> 结论：`publish → run() → rebuild` 全链为**离线本地重放**。所谓「真实运行」的真实性指**输入 NDJSON 来自真实采集产物**，而非本次运行触发新采集。

### Q2 — `run()` 的实际数据输入是什么？是否会重建或覆盖 SQLite？

- **实际输入**：调用方显式传入的 `list[(ndjson_absolute_path, source, evidence_level)]`。发布器 CLI 由 `--input source=evidence_level=path` 声明（可重复）。
- **不会覆盖正式 SQLite**：
  - `run()` 把输入 NDJSON 复制进 `tempfile.mkdtemp(prefix="chordins-m4-s3-")` 下的 `input/`，并在**同一临时目录**内建 `temp/recommendations.sqlite`（全新文件），`rebuild()` 在此临时库上完成三表重建，随后 `sqlite3.connect(uri="?mode=ro")` **只读**读取 `events`（`run_m4_s3_recommendations.py:105-121`），最后 `finally: shutil.rmtree(temp)` 删除临时目录。
  - `run()` 对正式工程根的唯一写操作 = **写到 `output_dir`**（即归档 `M4_S3_RUNS/<delivery_id>/` 下的 `m4_s3_recommendations.csv` + `m4_s3_manifest.json`）。正式工程根的 `.phase2_*.sqlite`、`.m4_s3_s3_*.sqlite`、`.m4_s3_s4_*_joint_validation.sqlite` 均不被打开写入；它们仅作为 NDJSON 的**来源引用**出现在 manifest `inputs` 中，不被修改。
  - `recommendation_filter` 为**纯读取层**（`recommendation_filter.py:12-19` 明示无 write-back；源码无 DB 连接/写）。

> 结论：本验证**不会**重建或覆盖任何既有/正式 SQLite，不触发未授权数据库重建。

### Q3 — 发布器默认输出目录是什么？如何确保不会覆盖现有归档或指针？

- **发布器写目录**（`publish()`，`publish_m4_s3_current.py:100-102`）：
  - 归档：`<root>/M4_S3_RUNS/<delivery_id>/`（`run()` 内部 `mkdir(parents=True, exist_ok=True)`）。
  - 指针：`<root>/M4_S3_CURRENT/current_run.json`。
  - **`root` 默认 = 模块 `ROOT = Path(__file__).resolve().parents[1]` = 正式工程根**（`publish_m4_s3_current.py:45`）；CLI `main()` **无 `--root` 参数**，硬编码传 `ROOT`（`:205`）。
- **防覆盖机制（既有冻结行为）**：
  1. **不可变归档冲突守卫**：`archive = runs_dir / run_id; if archive.exists(): raise PublishError(code=3)`——**在调用 `run()` 之前**拒绝（`:110-117`）。已存在的 `delivery_id` 归档绝不重进/覆盖。
  2. **唯一 delivery_id**：默认 `YYYYMMDD-HHMMSS-ffffff`（微秒粒度）保证按次唯一（`:69-76`）；亦可用 `--delivery-id` 显式指定（测试/手动重跑用）。
  3. **原子指针**：CSV+manifest 就绪并 `rebuild=="PASS"` 且 CSV 存在后，才写临时指针 `current_run.json.tmp` → `os.replace` 原子覆盖正式指针（`:164-172`）。**唯一可能被覆盖的文件**就是 `M4_S3_CURRENT/current_run.json`（这是指针的正当用途）；历史归档与旧指针内容保留。
  4. **现状**：正式工程根当前**不存在** `M4_S3_RUNS/` 或 `M4_S3_CURRENT/`（实测 `ls` 无此二目录，全仓无 `current_run.json`），故即便误用 CLI 也不会有既有指针/归档被覆盖；但仍按任务书要求**优先隔离根**，见 §三。

### Q4 — 现有 `.m4_s3_s4_joint_validation_20261117/` 的真实运行产物能否作为本次验证输入？如果不能，原因是什么？

**分两层回答（务必区分）：**

**(a) 其 `input/*.ndjson` 可作为「发布输入」——可以。**
- 该目录含 5 份 NDJSON：`szyyt-e52edf…`（`.phase2_s3_run_20261106T193911`）、`szyyt-fee84d…`（`.phase2_s6_run_20261107T192809`）、`szso-d8e546…`（`.m4_s3_s3_szso_run_20261117`）、`meet-in-shanghai-89e0a5…`（`.m4_s3_s3_leyou_run_20261117`）、`szbo-6a33e1…`（`.m4_s3_s3_szbo_run_20261117`）。
- 实测：5 份源路径仍存在；`input/` 副本与源路径**逐字节一致**（`cmp` 全 IDENTICAL）。
- 其对应真实 `run()` 的 manifest 显示 `run_id_conflicts: {}`（无冲突）、`rebuild: PASS`——即**同一组输入传给发布器必过 run_id 唯一性闸门**，可安全产生一颗真实 PASS 归档。
- 因此：把这 5 份 NDJSON 作为 `--input`/`inputs` 传入，是「真实输入」的最佳既有来源（证据等级 `REAL_RUNTIME`，均由真实采集生成）。

**(b) 其 `recommendations/m4_s3_recommendations.csv` + `m4_s3_manifest.json` 能否直接作为「已发布归档」被消费——不能。** 原因：
- 消费器 `read_m4_s3_current` 的入口是 `M4_S3_CURRENT/current_run.json`（`read_m4_s3_current.py:150-171`），并要求指针指向的路径形如 `M4_S3_RUNS/<delivery_id>/...`（`_arch_expect_segments` 白名单，`:87-116`）。
- 该联合验证产物位于 `.m4_s3_s4_joint_validation_20261117/recommendations/`，**不是** `M4_S3_RUNS/<delivery_id>/`；且**没有** `M4_S3_CURRENT/current_run.json` 指针指向它。
- 故这些 CSV+manifest 是「一次真实 `run()` 的结果」，**不是**「一次已发布的交付」——二者不可混淆（M4-S4-S0 §二-D、M4_S4_FINAL_CLOSEOUT §四 均已明示「真实 `run()` 产物 ≠ 真实发布产物」）。
- 结论：能用它的 **NDJSON** 作为发布输入；不能用它的 **CSV+manifest** 当作已发布归档直接消费。正确的验证路径 = 用这些 NDJSON **重新跑一次发布**（生成真实 `M4_S3_RUNS/<id>/` + `current_run.json`），再消费那颗真实归档。

### Q5 — 发布失败、消费失败时会留下哪些运行期文件？是否影响已有数据？

依据既有冻结代码的失败分支（`publish_m4_s3_current.py:114-172`、`run_m4_s3_recommendations.py:99-145`）：

| 失败点 | 留下的运行期文件 | 是否影响已有数据 |
|---|---|---|
| 归档已存在（code=3，`run()` 前守卫） | 无新文件 | 不影响（既有归档与指针原样） |
| `run()` 内 run_id 冲突（`rebuild=STOPPED_RUN_ID_CONFLICT`） | 归档内仅 `m4_s3_manifest.json`（无 CSV） | 不影响；指针不更新 |
| `run()`/rebuild/filter 异常（code=4） | 归档可能部分文件（CSV 未写全时）；临时 DB 由 `finally` 清理 | 不影响正式库/旧指针 |
| `rebuild != "PASS"` 或 CSV 缺失（code=5/6） | 冲突/残缺归档留在 `M4_S3_RUNS/<id>/` | 不影响；指针不更新 |
| 输入 NDJSON 复制失败（code=7） | 归档内 `inputs/` 可能不完整 | 不影响；指针不更新 |
| 指针写失败（code=9，`os.replace` 前） | 可能残留 `M4_S3_CURRENT/current_run.json.tmp`（C2 关注项） | 正式指针不更新；`.tmp` 不被消费方引用 |
| 消费失败（`read_current` 各类 ERROR_*） | **零文件**（消费器纯只读，`:22-23` 明示不写文件） | 不影响任何数据 |

> 统一规律：**任何失败都不会覆盖旧指针、不会删除/覆盖历史归档、不会触碰正式 SQLite/NDJSON**。留在 `M4_S3_RUNS/<id>/` 的失败/冲突归档只是「未被指针指向的残缺物」，明文不会冒充成功交付。
> 本验证现状：正式工程根无既有 `M4_S3_RUNS/`/`M4_S3_CURRENT/`，故失败最多留下隔离根内的新残缺归档 + 可能的 `.tmp`，对既有数据零影响。

---

## 三、最小验证方案（可执行设计，待授权运行）

### 3.1 输入来源（明确）

复用 `.m4_s3_s4_joint_validation_20261117/input/` 的 5 份真实 NDJSON（或等价的 5 份源路径），按 manifest 既有声明给出 source/evidence_level：

| NDJSON | source | evidence_level |
|---|---|---|
| `szyyt-e52edf8d377648918cbdf0a025abd492.ndjson` | szyyt | REAL_RUNTIME |
| `szyyt-fee84db60d22424abd18b174f69c69dd.ndjson` | szyyt | REAL_RUNTIME |
| `szso-d8e546d89f7d4b60891698c2a156d9f8.ndjson` | szso | REAL_RUNTIME |
| `meet-in-shanghai-89e0a5d9453a49e4a754eb2fbae8fb55.ndjson` | meet-in-shanghai | REAL_RUNTIME |
| `szbo-6a33e1cb2c43423c8ba0888d10b24ceb.ndjson` | szbo | REAL_RUNTIME |

> 这两份 szyyt 既有源分别位于 `.phase2_s3_run_20261106T193911/` 与 `.phase2_s6_run_20261107T192809/`，与联合验证 `input/` 副本逐字节一致；可直接用 `input/` 副本作输入（路径最简），亦可用源路径。

### 3.2 目标目录（发布 + 消费用同一独立临时工程根）

**核心决策：使用独立临时工程根 `TMP_ROOT`（如 `$(mktemp -d)` / `%TEMP%\m4_s5_s1_root_<ts>`），避免污染正式工程根。**

- 在 `TMP_ROOT` 下，发布器写入 `M4_S3_RUNS/<delivery_id>/`（归档）与 `M4_S3_CURRENT/current_run.json`（指针）。
- 消费器 `--root TMP_ROOT` 读取同一结构。
- 验证后对 `TMP_ROOT` 的清理由执行者决定（不属本设计强制修改范围；隔离根本身不污染正式工程根）。

### 3.3 发布前的目标检查（前置）

1. 若用 CLI，先确认无 `--root`；**改用函数接缝**（见 3.4）。
2. 确认隔离根 `TMP_ROOT/M4_S3_RUNS/` 不存在，或至少其中没有与本次 `delivery_id` 同名的归档（`delivery_id` 用带时间戳的全新值，默认微秒生成即可避开）。
3. 确认 5 份输入 NDJSON 存在（§3.1）。
4. 确认 `run_id_conflicts` 为空（联合验证 manifest 已证 `{}`；执行时以 `inspect_inputs` 返回为准）。

### 3.4 执行一次冻结发布（关键：函数接缝，非 CLI）

> **为什么不用 CLI：** `publish_m4_s3_current.py` 的 `main()` 硬编码把输出写到正式工程根 `ROOT`，**没有 `--root`/`--output-dir` 参数**。按任务书「如果现有发布器无法通过其既有接口安全指定独立根目录，明确报告，不修改发布器」——此处报告：**CLI 无法指定独立根**。
> **为什么函数接缝合规：** 冻结代码 `publish(inputs, root, today, delivery_id)` 的 `root` 本就是参数（`publish_m4_s3_current.py:89-99`），M4-S4-S1 冻结设计与 C1 关注项明确把 `publish(root=tmp)` 列为隔离执行的既有途径（C1：「测试经 `publish(root=tmp)` 接缝规避」）。调用它**不修改任何冻结代码**，仅以既有接口的独立根执行。

**执行方式（一次性只读驱动，新增一个临时脚本或 python -c，不落正式业务代码）：**

```python
import sys, tempfile
from pathlib import Path
sys.path.insert(0, r"<HOME>\Documents\Chordins\chordin_event_crawler\scripts")
import publish_m4_s3_current as pub
from datetime import date

TMP = Path(tempfile.mkdtemp(prefix="m4_s5_s1_root_"))   # 独立临时工程根
inputs = [
    (Path(r"...\.m4_s3_s4_joint_validation_20261117\input\szyyt-e52edf8d377648918cbdf0a025abd492.ndjson"), "szyyt", "REAL_RUNTIME"),
    (Path(r"...\.m4_s3_s4_joint_validation_20261117\input\szyyt-fee84db60d22424abd18b174f69c69dd.ndjson"), "szyyt", "REAL_RUNTIME"),
    (Path(r"...\.m4_s3_s4_joint_validation_20261117\input\szso-d8e546d89f7d4b60891698c2a156d9f8.ndjson"), "szso", "REAL_RUNTIME"),
    (Path(r"...\.m4_s3_s4_joint_validation_20261117\input\meet-in-shanghai-89e0a5d9453a49e4a754eb2fbae8fb55.ndjson"), "meet-in-shanghai", "REAL_RUNTIME"),
    (Path(r"...\.m4_s3_s4_joint_validation_20261117\input\szbo-6a33e1cb2c43423c8ba0888d10b24ceb.ndjson"), "szbo", "REAL_RUNTIME"),
]
ptr = pub.publish(inputs, root=TMP, today=date(2026, 11, 17))  # today 也可不传，用默认
print("TMP_ROOT =", TMP)
print("delivery_id =", ptr["delivery_id"])
print(ptr)
```

**预期成功产物（`TMP_ROOT` 下）：**
```
M4_S3_RUNS/<delivery_id>/
  m4_s3_recommendations.csv     # 19 列，UTF-8 BOM，行数 = recommendable_rows
  m4_s3_manifest.json           # rebuild=PASS, counts, status_counts, on_sale_subset_count
  inputs/                       # 5 份 NDJSON 审计副本
M4_S3_CURRENT/current_run.json  # 指向 <delivery_id> 的相对路径
```

### 3.5 发布后核对（指针 / manifest / CSV）

1. `TMP_ROOT/M4_S3_CURRENT/current_run.json` 存在，且 `delivery_id`、`csv_path`、`manifest_path`、`inputs_dir` 都指向 `M4_S3_RUNS/<delivery_id>/`（相对路径）。
2. `.manifest.json`：`rebuild == "PASS"`。
3. `.csv` 存在，表头含消费器 `REQUIRED_COLUMNS`（19 列：`source,evidence_level,event_id,event_date,event_time,city,venue,event_name,music_scope,data_status,ticket_status,program,performers,is_recommendable,latest_obs_id,recommendation_status,review_reason,ticket_label,ticket_saleable`）。
4. 归档 `inputs/` 含 5 份 NDJSON 副本。

> 不做 SHA/哈希/字节/行数核验（遵守边界）。「同次性」由构造成立：CSV+manifest 由 `run()` 在同一次调用、同一 `delivery_id` 目录内生成；指针只在 PASS 且 CSV 存在后才原子指向该目录。

### 3.6 执行一次冻结消费

用消费器 CLI 对同一隔离根读取（**消费器自带 `--root`，可直接用 CLI**）：

```
python scripts/read_m4_s3_current.py --root <TMP_ROOT>
```

**成功判据**：输出 JSON `status == "OK"`，退出码 `0`。

### 3.7 核对消费器返回的一致性

消费器内置三步一致性（`read_m4_s3_current.py:222-260`）即完成「CSV 与 manifest 对账」：
- **Step 0（字段一致性）**：每行 `ticket_saleable` 必须为 `"True"/"False"` 且与 `ticket_status=="ON_SALE"` 严格对应——失败即 `ERROR_INCONSISTENT`；
- **Step 1（行数）**：`len(rows) == manifest.counts.recommendable_rows`（本输入应为 32）；
- **Step 2（子集）**：`INCLUDED & saleable` 行数 `== manifest.on_sale_subset_count`（本输入应为 2）。

> 预期：由于 CSV 与 manifest 同次同源由 `run()` 生成，三者必然一致，消费器返回 OK。若返回任何 `ERROR_*`，按 §3.8 停止。

### 3.8 成功条件与失败停止条件

**成功条件（全部满足即验证 PASS）：**
- `TMP_ROOT/M4_S3_RUNS/<delivery_id>/` 归档生成（含 CSV + manifest + inputs/）；
- `TMP_ROOT/M4_S3_CURRENT/current_run.json` 正确指向该归档；
- `read_m4_s3_current --root TMP_ROOT` 返回 `status=="OK"`、退出码 0；
- 消费器三步对账全部通过（rows == 32，INCLUDED&saleable == 2）；
- 隔离根外（正式工程根）无任何新增 `M4_S3_RUNS/`/`M4_S3_CURRENT/` 产物；
- 未修改任何冻结代码/测试/数据库/冻结记录。

**失败停止条件（任一命中即停止，如实记录，不自作主张重试或修代码）：**
- 发布抛 `PublishError`（code 3/4/5/6/7/9）或意外异常；
- `manifest.rebuild != "PASS"`；
- 归档缺 CSV 或 manifest；
- 指针未生成或路径不指向本 `delivery_id`；
- 消费器返回任何 `ERROR_*`（尤其 `ERROR_INCONSISTENT`，说明 CSV 与 manifest 对账不符）；
- 误发现隔离根之外被写入、或既有归档被覆盖（应立即停止并报告，不清理）。

> 已知数据质量限制（UNKNOWN 票务主导、票价/厅稀疏、跨源重复不合并）在本次验证中**如实呈现、不视为失败**——本验证只校验「发布→消费链路与对账」，不校验推荐质量。

---

## 四、验收标准逐条落实（对应任务书 §四）

| 标准 | 落实方式 |
|---|---|
| 真实发布归档成功生成 | §3.4 发布 → §3.5 核对归档存在 |
| 当前指针正确指向该归档 | §3.5.1 核对 `current_run.json` 相对路径指向 `M4_S3_RUNS/<delivery_id>/` |
| 消费器返回 OK | §3.6 消费返回 `status=="OK"` 退出码 0 |
| CSV 行数与 manifest 对账一致 | §3.7 消费器 Step 1/2 通过（rows==32、on_sale==2） |
| 不修改任何冻结代码 | 仅调用冻结 `publish()`/`read_current`/CLI；新增的仅是一次性只读驱动（临时脚本或 python -c），不落正式业务代码 |
| 不覆盖任何既有归档 | 隔离根全新；既有 `.m4_s3_s4_joint_validation_20261117/` 及正式工程根不改动 |
| 不触发未授权真实采集或数据库重建 | §二 Q1/Q2 已证：全链离线重放、临时库用后即删、正式 SQLite 不被打开写入 |

---

## 五、边界遵守（对应任务书 §五）

- **不执行真实发布或消费**：本设计仅交付方案；执行须待负责人授权。✅
- **不访问网络**：设计全程无网络步骤；执行链路亦离线重放。✅
- **不修改业务代码、测试、数据库或冻结记录**：只新增一个一次性只读驱动片段（非业务代码，执行时由执行者以临时脚本/`python -c` 运行并置于隔离根或 tmp，不落正式 `scripts/`）。✅
- **不修改 Event Schema、Frozen Core**：未触碰。✅
- **不扩展 CSV 字段**：沿用既有 19 列（注意：M4-S4-S1 设计文档 §五 文字写「20 列」为笔误，实际代码 `_BASE_FIELDS` 与消费器 `REQUIRED_COLUMNS` 均为 **19 列**；本设计以代码为准，不扩列、不改列）。✅
- **不创建 M4-S5-S2**：本设计不创建后续任务。✅
- **不修改 Notion**：未触碰。✅

---

## 六、待负责人审批的运行内容（明确列出，供一次授权）

授权后一次执行（本设计不执行）：
1. 创建独立临时工程根 `TMP_ROOT`；
2. 前置检查（3.1 输入存在、3.3 隔离根干净）；
3. 以 `publish(inputs, root=TMP_ROOT, today=<真实日>)` 生成本次真实发布归档 + 指针；
4. 核对归档/指针/manifest/CSV（3.5）；
5. `read_m4_s3_current --root TMP_ROOT` 消费（3.6），核对三步对账（3.7）；
6. 输出验证结果（成功/失败逐条），如实记录，不清理正式工程根。

> 授权范围仅限上述隔离根的发布+消费。确需写入正式工程根（CLI 默认行为）属**另一项**授权决定，本设计不主张、不预设。

---

## 七、接口约束报告（任务书 §三 强制项）

**现有发布器无法通过其既有接口安全指定独立根目录，特此明确报告：**

- 发布器 `publish_m4_s3_current.py` **CLI**（`main`/`_args`）仅暴露 `--input`、`--today`、`--delivery-id`，**无 `--root`/`--output-dir`**；其输出目标硬编码为模块 `ROOT`（正式工程根）。
- **不改发布器**（冻结对象，M4-S4-S1 FROZEN）。
- **可行替代**：发布器**函数** `publish(inputs, root=...)` 的 `root` 为既有参数（测试接缝）：以此驱动到隔离根，不写正式工程根。此为冻结设计认可的正规隔离途径。
- 消费器 `read_m4_s3_current.py` **CLI 自带 `--root`**，可直接指向隔离根，无此限制。

因此本次验证采用「发布=函数接缝 + 独立根、消费=CLI `--root` + 同一独立根」的隔离执行方式，**不污染正式工程根**。

---

## 八、证据与风险登记

**风险（非阻断，均已有解）：**
| 风险 | 处置 |
|---|---|
| 发布器 CLI 无法指定独立根 | 用冻结 `publish(root=...)` 函数接缝（§3.4），不改代码 |
| 真实输入若含意外 run_id 冲突 | 联合验证已证无冲突；执行时以 `inspect_inputs` 实测为准，若冲突则按失败停止条件（§3.8）如实记录 |
| 消费返回非 OK | 按失败停止条件停止上报，不清理、不自作主张修冻结代码 |
| 隔离根残留 | 属预期（验证可审计留痕），执行者决定是否清理；不污染正式工程根 |
| 既有数据质量限制（UNKNOWN/稀疏/重复） | 如实呈现，不视为验证失败（§3.8 明示） |

**关键代码/证据定位（供复核）：**
- `publish_m4_s3_current.py`: `ROOT`(45)、`publish(..., root=...)`(89-99)、归档冲突守卫(110-117)、PASS 门(126-128)、原子指针(164-172)、CLI 无 `--root`(`_args` 178-194, main 205)。
- `run_m4_s3_recommendations.py`: `run()` 临时库重建+只读(105-121)、`finally: rmtree`(141-142)。
- `sqlite_store.py`: `rebuild()` 纯本地 `glob("*.ndjson")`+`replay()`(334-356)。
- `run_m4_s2_read_path.py`: `inspect_inputs` 纯读 NDJSON(17-41)。
- `read_m4_s3_current.py`: 只读(22-23)、`--root` CLI(281-290)、三步对账(222-260)、`REQUIRED_COLUMNS` 19 列(45-50)。
- 联合验证 manifest(真实值)：`run_id_conflicts:{}`、`rebuild:PASS`、`recommendable_rows:32`、`on_sale_subset_count:2`、`local_today:"2026-11-17"`、5 输入。
- 冻结留痕：`M4_S4_S1_FREEZE_RECORD.md`（FROZEN — PASS_WITH_CONCERNS，C1 认可 `publish(root=tmp)` 接缝）、`M4_S4_S2_S2_FREEZE_RECORD.md`（FROZEN）。
- 现状：正式工程根无 `M4_S3_RUNS/`、`M4_S3_CURRENT/`、无 `current_run.json`（实测）。

---

## 九、交付结论（限定取值）

**`READY_FOR_EXECUTION`**

- 一次受控真实「发布→消费」验证**可安全执行**，且可用独立临时工程根隔离、不污染正式工程根。
- 已核实（§二 Q1–Q5）：不会触发网络采集、不会重建/覆盖正式 SQLite、不会覆盖既有归档/指针、失败不影响既有数据；联合验证 NDJSON 可作为真实输入（其 CSV/manifest 不可直接当已发布归档消费，需重跑发布）。
- 唯一接口限制（§七）已明确报告且不阻塞：发布走冻结 `publish(root=...)` 函数接缝到独立根，消费走 `--root` CLI 到同一根；不改发布器。
- 设计完成后停止，等待负责人审批真实运行。

> 结论由本设计证据支撑，未执行任何真实发布/消费/采集，未修改任何冻结对象/数据/记录。按任务书停止条件：报告完成，立即停止。
