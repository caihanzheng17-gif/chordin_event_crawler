# M4-S4-S1 — 当前推荐只读交付物实施报告

**任务性质：** 最小代码实施 + 定向测试
**设计依据：** M4-S4-S1-R1（已通过独立验收）
**实施日期：** 2026-11-17
**状态：** 完成，待独立验收

---

## 一、新增文件及用途

| 文件 | 用途 |
|---|---|
| `scripts/publish_m4_s3_current.py` | 薄发布 CLI：将一次 M4-S3 推荐运行发布为稳定只读交付物（不可变归档 + 单文件原子指针）。复用 `run_m4_s3_recommendations.run()`，不复制任何 rebuild/筛选/判定逻辑。 |
| `chordin_event_crawler/tests/test_m4_s4_s1_publish.py` | 最小定向测试，只覆盖发布层（5 用例），不重测冻结的 rebuild/筛选/跨来源验证，无网络。 |

**路径说明（一处与任务书字面的必要校验修正）：** 任务书写 `chordin_event_crawler/scripts/publish_m4_s3_current.py`，但实测工程中 `run_m4_s3_recommendations.py` 及全部脚本位于**工程根 `scripts/`**（`C:\Users\98593\Documents\Chordins\chordin_event_crawler\scripts\`），`chordin_event_crawler/scripts/` 目录并不存在。为使 `import run_m4_s3_recommendations` 正确解析，新文件放置于工作位置 `scripts/publish_m4_s3_current.py`（与依赖其的推荐脚本同目录）。这是唯一可运行的位置，未影响设计语义。

**修改现有代码文件：0 个。**（未动 `run_m4_s3_recommendations.py`、`recommendation_filter.py`、`sqlite_store.py`、Event V1.1、Frozen Core 7/7、M4-S2/M4-S3、任何 adapter / 来源 Runtime。）

---

## 二、发布流程实际行为（对应设计 §九 1–9 步）

发布核心函数 `publish(inputs, root, today=None, delivery_id=None)`（CLI `main()` 以工程根为 `root` 调用）：

1. **解析输入**：`--input source=evidence_level=path`（可重复），可选 `--today YYYY-MM-DD`。
2. **生成 `delivery_id`**：默认本地时间戳 `%Y%m%d-%H%M%S-%f`；亦可用 `--delivery-id` 显式覆盖（测试/人工重跑用保持确定性）。
3. **创建归档目录**：`<root>/M4_S3_RUNS/<delivery_id>/`（作为 `output_dir` 传给 `run()`，由 `run()` 创建）。
4. **调用现有入口**：`run_m4_s3_recommendations.run(inputs, archive, today)` —— 内部复用 M4-S2 `inspect_inputs` 闸门 + `sqlite_store.rebuild`（临时库）+ 冻结 `recommendation_filter`，全部零改动。
5. **门控 `rebuild=="PASS"`**：不满足则抛 `PublishError`，不更新指针。
6. **确认 CSV 存在**：`m4_s3_recommendations.csv` 与 `m4_s3_manifest.json` 均在归档内（二者同次同源）；缺任一则失败。
7. **复制输入 NDJSON**：复制到 `M4_S3_RUNS/<delivery_id>/inputs/`（文件名冲突时按 `run()` 同款规则加 source 前缀去重）。
8. **准备完整指针临时文件**：写 `M4_S3_CURRENT/current_run.json.tmp`。
9. **原子替换正式指针**：`os.replace(tmp, M4_S3_CURRENT/current_run.json)`。

**只有完整 PASS 运行才更新指针**；原子性由“归档内 CSV/manifest 一次性由 `run()` 生成 + `M4_S3_CURRENT/` 仅承载单个 `current_run.json` + `os.replace` 单文件替换”保证，不存在新旧文件混合。

---

## 三、指针结构示例（实测）

`M4_S3_CURRENT/current_run.json`（字段与设计 §六一致，路径为相对工程根的 `/` 分隔路径）：

```json
{
  "delivery_id": "smoke-0001",
  "generated_at": "2026-11-17T12:32:48+08:00",
  "local_today": "2026-11-17",
  "window_days": 30,
  "csv_path": "M4_S3_RUNS/smoke-0001/m4_s3_recommendations.csv",
  "manifest_path": "M4_S3_RUNS/smoke-0001/m4_s3_manifest.json",
  "inputs_dir": "M4_S3_RUNS/smoke-0001/inputs"
}
```

字段取值说明：
- `delivery_id` —— 与归档目录名一致（实测 `smoke-0001`）。
- `local_today` —— 取自本次实际返回的 manifest（显式 `--today` 或默认 `rf.local_today("深圳")` 均以其为准），内window 期基准确复现。
- `window_days` —— 读取冻结常量 `recommendation_filter.WINDOW_DAYS`（=30），不透传重复实现窗口逻辑。
- `csv_path` / `manifest_path` / `inputs_dir` —— 相对工程根的相对路径，消费方据此定位归档。

---

## 四、测试结果

`python -m pytest tests/test_m4_s4_s1_publish.py -q` → **5 passed**（Python 3.14.6 / pytest 9.1.1）。

覆盖任务要求的 5 项：

1. **首次 PASS 发布**：归档含 CSV+manifest+`inputs/` 副本；`M4_S3_CURRENT/` 仅 `current_run.json`；`local_today`/`window_days` 正确；指针相对路径可解析到 CSV 与 manifest，manifest `rebuild=="PASS"`。
2. **冲突/失败**：seed 一个旧指针，再以**同 run_id** 的两份输入触发 `rebuild=="STOPPED_RUN_ID_CONFLICT"` → 抛 `PublishError`，旧指针内容不变，失败归档不被发布。
3. **日期处理**：显式 `--today=2026-11-17` → `local_today=="2026-11-17"`；`today=None` → 采用 `rf.local_today("深圳")` 且为合法 ISO 日期（绝不出现 `"None"`）。
4. **第二次 PASS**：指针更新到新 `delivery_id`/新日期；第一次归档（`M4_S3_RUNS/first`）保留且 CSV 仍在，不被覆盖。
5. **指针读取**：按指针相对路径能定位 CSV 与 manifest，且 manifest `rebuild=="PASS"`。

**回归确认**：`tests/test_m4_s2_read_path.py`、`tests/test_m4_s3_recommendation_filter.py`、`tests/test_recommend.py` 共 **36 passed**，零回归。测试经 `publish(..., root=tmp)` 接缝全部落在临时目录，**未在网络、未触碰真实仓库**（已验证仓库无 `M4_S3_RUNS`/`M4_S3_CURRENT` 残留）。

---

## 五、失败场景验证

发布层在任何失败下**保留旧指针、保留全部历史归档、不发布失败结果、退出非零**：

- `rebuild != "PASS"`（含 run_id 冲突）：`PublishError(code=5)`，不写指针（测试 2 实证）。
- CSV / manifest 不在归档：`PublishError(code=6)`，不写指针。
- 输入副本复制失败：`PublishError(code=7)`，不写指针。
- 临时指针写入失败：`PublishError(code=9)`，`os.replace` 不执行，正式指针不动。
- 其他意外异常：`main()` 捕获返回退出码 1。

实现不引入重试、锁、队列或异常恢复框架；失败即提前返回，不执行第 9 步的 `os.replace`。

**端到端 CLI 冒烟（临时根隔离，仓库未动）：** `main(["--input","szso=REAL_RUNTIME=<tmp.ndjson>","--today","2026-11-17","--delivery-id","smoke-0001"])` → 退出码 0，指针按上述结构写出，相对路径解析成功，输入已复制进 `inputs/`。

---

## 六、是否严格遵守“零修改现有代码文件”

**是。** 本次仅新增 2 个文件：
- 新增代码：`scripts/publish_m4_s3_current.py`
- 新增测试：`chordin_event_crawler/tests/test_m4_s4_s1_publish.py`

修改现有代码/测试/配置/数据/SQLite/NDJSON：**0**。未触碰 `run_m4_s3_recommendations.py`、`recommendation_filter.py`、`sqlite_store.py`、Event V1.1、Frozen Core 7/7、M4-S2/M4-S3、任何 adapter/来源 Runtime。

---

## 七、已知限制（如实）

1. **`main()` 默认将输出写入工程根** `M4_S3_CURRENT/`、`M4_S3_RUNS/`（RDIR = 工程根）。这些目录仅在真实发布时创建；测试通过 `publish(root=tmp)` 接缝隔离，未在仓库留下产物。
2. **`delivery_id` 冲突保护（M4-S4-S1-R2 修复）**：`publish()` 在调用 `run()` **之前**检查 `M4_S3_RUNS/<delivery_id>` 是否已存在；存在则立即抛 `PublishError(code=3)`，**不调用 `run()`、不写入/覆盖归档、不更新指针**，保留已有归档与旧指针。默认微秒时间戳与显式 `--delivery-id` 均受此保护。（R1 时代因 `run()` 的 `exist_ok=True` + 覆盖写入，复用 `delivery_id` 会静默覆盖历史归档——该阻塞已在 R2 修复。）
3. **失败时可能残留 `current_run.json.tmp`**（临时指针写入异常时）：因 `os.replace` 不执行，正式指针不受影响；残留 `.tmp` 不被任何消费方引用。属最小实现代价，未加清理逻辑（避免防御性扩展）。
4. **`local_today` 默认值**依赖 `recommendation_filter.local_today("深圳")`（Asia/Shanghai）；与设计一致，不写死，不复制窗口逻辑。
5. **窗口 `window_days=30`** 为读取冻结常量 `rf.WINDOW_DAYS`；若未来窗口变更，指针字段自动跟随（不在此处硬编码）。

---

## 七之二、并发运行约束（M4-S4-S1-R2 明确写入）

**当前发布器要求单发布者、串行执行；不支持多个发布进程并发发布。**

原因：`M4_S3_CURRENT/current_run.json.tmp` 为固定文件名（`publisher.POINTER_TMP_NAME`），且最终指针由 `os.replace` 的**最后一个执行者**决定（last-writer-wins）。若两个发布进程并发，会互相覆盖临时文件，较早的运行可能覆盖较新的指针。**非单发布者场景不保证正确。**

按要求**不为此增加并发控制代码**（无锁/队列/信号量）；以上是明确的运行约束，由运维按单发布者、串行方式执行发布。该约束同样写入 `scripts/publish_m4_s3_current.py` 模块 docstring。

---

## 七之三、M4-S4-S1-R2 修复记录（不可变归档冲突保护）

**背景：** M4-S4-S1 独立验收发现一项阻塞——原 `publish()` 未在调用 `run()` 前检查 `M4_S3_RUNS/<delivery_id>`；且 `run()` 使用 `mkdir(exist_ok=True)` + 覆盖式写入，复用已存在的 `delivery_id` 会静默覆盖历史归档。

**修复（仅发布脚本 + 现有测试）：**
- `scripts/publish_m4_s3_current.py/publish()`：在 `archive = runs_dir / run_id` 之后、`rm.run(...)` 之前新增守卫——若 `archive.exists()` 则抛 `PublishError("...refusing to overwrite (immutable run)", code=3)`，不调用 `run()`、不写/不改归档、不更新指针。
- 测试 `tests/test_m4_s4_s1_publish.py`：新增 `test_existing_delivery_id_archive_is_refused_and_preserved`，断言：发布明确失败（`code=3`）、原归档文件内容不变、旧指针不变、底层 `run()` 未被调用（`mock.patch.object(pub.rm, "run")` + `assert_not_called()`）。

**测试结果：** 新增 1 用例 + 原 5 用例 = **6 passed**；相关既有测试（M4-S2 读取 / M4-S3 筛选 / recommend）36 passed，零回归。

**范围：** 仅改发布脚本与现有发布测试；未改推荐入口/筛选/SQLite/Event Schema/Frozen Core/M4-S2/M4-S3/adapter；未改指针结构、目录结构、发布流程与错误语义；未加锁/队列/重试/恢复。

---

## 八、边界遵守声明

- 未建设 UI / 前端 / Web / API / 数据库 / 调度器。
- 未新增第二个发布脚本、消费端助手或其他辅助模块。
- 未做跨来源实体合并、排序、个性化。
- 未修改推荐规则。
- 未做 SHA-256 / 哈希 / 字节数 / 行数核验。
- 未做与本次功能无关的重构或防御性扩展。
- 未覆盖任何既有历史归档。
- 未擅自冻结本阶段（本报告为交付报告，冻结与否留待独立验收后由负责人决定）。

**交付核验（含 M4-S4-S1-R2）：** 代码新增 1 文件（`scripts/publish_m4_s3_current.py`）+ 1 处 R2 守卫修改；测试新增 1 文件 + R2 新增 1 用例（共 6 用例）；现有代码/测试修改 0；是否启动实施：已按任务实施并完成 R2 修复，停止，等待独立验收。
