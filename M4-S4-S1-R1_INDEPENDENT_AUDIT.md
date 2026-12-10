# M4-S4-S1-R1 — 发布层独立验收

**验收性质：** 只读独立审查，不实施修复、不自行宣布冻结。
**审查对象：**
- `scripts/publish_m4_s3_current.py`
- `chordin_event_crawler/tests/test_m4_s4_s1_publish.py`
- `M4_S4_S1_CURRENT_RECOMMENDATIONS_DELIVERY_DESIGN.md`（设计，R1/R2）
- `M4_S4_S1_IMPLEMENTATION_REPORT.md`（实施报告）

**验收日期：** 2026-11-17
**方法：** 代码只读核对 + 定向测试实跑（未新增/未修改测试、未真实采集/发布、未做哈希/字节/行数核验）。

---

## 一、总体结论

**`ACCEPTED_WITH_CONCERNS`**

实现忠实遵循已验收设计（M4-S4-S1-R1/R2），8 项核心行为全部正确实现并有测试覆盖；定向测试 **6 passed**。未发现会导致错误交付、覆盖历史归档或指针错位的缺陷。存在 3 项 LOW/INFO 非阻断观察（非同批次正常风险），建议保留在后续限制记录，不构成修改理由。

---

## 二、对照设计逐项核实（任务 B §1）

| # | 设计要求 | 实现行为 | 位置 / 测试 | 结论 |
|---|---|---|---|---|
| 1 | **只复用现有 `run_m4_s3_recommendations.run()`**，不复制 rebuild/筛选/判定逻辑 | `publish()` 直接调用 `rm.run(inputs, archive, today)`，仅作薄编排；未内部实现任何重建/筛选代码。`sys.path` 注入后 import 现有模块。`_default_today` 复用冻结 `rf.local_today("深圳")`（非复制窗口逻辑） | `publish_m4_s3_current.py:121`（调 `rm.run`）；`L52-53`（import `rm`/`rf`）；`L79-86`（`_default_today` 复用冻结） | ✅ 通过 |
| 2 | PASS 结果进入 `M4_S3_RUNS/<delivery_id>/` 不可变归档 | `archive = runs_dir / run_id`，`run()` 在其中一次性写 CSV+manifest；目录名与 `delivery_id` 成对 | `L108`、`L121`；`test_first_pass_publish_creates_archive_and_pointer` | ✅ 通过 |
| 3 | `M4_S3_CURRENT/current_run.json` 只作为当前指针 | 指针写入 `current_dir/POINTER_NAME`；CSV/manifest **从不**写入 CURRENT；测试断言 CURRENT 仅 `current_run.json` 一个文件 | `L164-172`；`test_first_pass_publish_creates_archive_and_pointer`（`iterdir()==["current_run.json"]`） | ✅ 通过 |
| 4 | 归档文件准备完成后才原子更新指针 | 指针先写 `current_run.json.tmp`（`write_text`），后 `os.replace` 到正式文件；此步位于 PASS 门、CSV 存在校验、`inputs/` 复制之后 | `L138-172`；`L165-170`（tmp+`os.replace` 原子替换） | ✅ 通过 |
| 5 | 已存在的 `delivery_id` 拒绝覆盖 | `archive.exists()` 守卫在调用 `run()` **之前**抛 `PublishError(code=3)`，拒绝复用/覆盖；返回成功前不触碰原归档 | `L110-117`；`test_existing_delivery_id_archive_is_refused_and_preserved`（`mock.patch.object(pub.rm,"run")` + `assert_not_called()`，断言 sentinel 不变、旧指针不变） | ✅ 通过（含 R2 修复） |
| 6 | 发布失败不改变旧指针 | 任一 `PublishError` 在 `os.replace` 前抛出即提前返回，正式指针不动；`main()` 返回非零退出码 | `L89-175`；`test_conflict_run_keeps_old_pointer`（seed 旧指针→冲突→断言 `delivery_id=="keep-me"` 不变） | ✅ 通过 |
| 7 | `rebuild` 非 PASS 拒绝发布 | `manifest.get("rebuild") != "PASS"` → `PublishError(code=5)`；不更新指针 | `L126-128`；`test_conflict_run_keeps_old_pointer`（`rebuild="STOPPED_RUN_ID_CONFLICT"` 场景） | ✅ 通过 |
| 8 | 单发布者、串行执行限制明确记录 | 模块 docstring 明示「requires a SINGLE publisher running SERIALLY… Multiple simultaneous NOT supported」「No concurrency control code」；实施报告 §七之二同述 | `publish_m4_s3_current.py:25-29`；`M4_S4_S1_IMPLEMENTATION_REPORT.md` §七之二 | ✅ 通过 |

---

## 三、测试覆盖核对（任务 B §2，定向 6 用例）

**执行：** `python -m pytest chordin_event_crawler/tests/test_m4_s4_s1_publish.py -v`
**结果：** `6 passed in 0.55s`（Python 3.14.6 / pytest 9.1.1）

| 设计预期（设计 §十二） | 测试函数 | 结果 |
|---|---|---|
| 首次 PASS 发布（归档+CSV+manifest+inputs+指针定位） | `test_first_pass_publish_creates_archive_and_pointer` | ✅ PASS |
| 冲突/失败运行不更新指针、旧可读 | `test_conflict_run_keeps_old_pointer` | ✅ PASS |
| 日期处理（显式/默认 today 记录） | `test_explicit_and_default_today_recorded` | ✅ PASS |
| 第二次 PASS 更新指针、保留旧归档 | `test_second_pass_publishes_new_pointer_keeps_old_archive` | ✅ PASS |
| 指针相对路径定位 CSV/manifest | `test_pointer_relative_paths_locate_csv_and_manifest` | ✅ PASS |
| （R2 新增）已存在 delivery_id 拒绝并保留 | `test_existing_delivery_id_archive_is_refused_and_preserved` | ✅ PASS |

**回归确认（实施报告 §四）：** 相关既有测试（M4-S2 读取 / M4-S3 筛选 / recommend）36 passed，零回归；本次验收仅针对发布层，未改动亦未重跑冻结模块测试以遵守边界。

---

## 四、冻结边界核对（任务 B §3）

**均未越界（只读核对）：**
- 发布脚本只 `import`（读取）`run_m4_s3_recommendations` / `recommendation_filter` / `sqlite_store`（经 `rm.run` / `rf`），**不写、不改**这些模块。✅
- 未改 Event Schema V1.1、Frozen Core 7/7、M4-S2、M4-S3、adapters、来源 Runtime、SQLite。✅
- 未新增除 `publish_m4_s3_current.py` 与其测试外的代码文件；`M4_S3_RUNS/`、`M4_S3_CURRENT/` 为运行期目录，非修改既有对象。✅
- 本次验收未新增测试、未修改测试、未真实发布、未做哈希/字节/行数核验。✅

---

## 五、发现的问题（问题只报告，不修复）

### C1 — LOW / 非阻断：`main()` 默认输出到工程根，真实运行会在仓库落产物
- **位置**：`publish_m4_s3_current.py:205`（`publish(inputs, ROOT, ...)`）。
- **现象**：CLI 的 `main()` 以模块 `ROOT`（工程根）为输出目标，直接运行会在仓库根创建真实 `M4_S3_RUNS/`、`M4_S3_CURRENT/` 与真实发布产物。
- **判据**：这是发布器 CLI 的**预期用途**（真实发布本就该写到工程根），非缺陷；`.m4_s3_s4_joint_validation_*` 等为 `run()` 验证输出、非本发布器产物。仅属「未加防护的运行前确认」的脚枪，测试经 `publish(root=tmp)` 接缝规避。
- **建议**：无需改代码；如需由运维在真实发布前人工确认目标，属发布流程约定而非代码缺陷。

### C2 — LOW / 非阻断：指针写失败时可能残留 `current_run.json.tmp`
- **位置**：`publish_m4_s3_current.py:167-170`。
- **现象**：若 `write_text(tmp)` 后 `os.replace` 失败（罕见 IO 错误），会残留 `.tmp`；正式指针不受影响。
- **判据**：`.tmp` 不被任何消费方引用；已在实施报告 §七 作为已知限制记录。属最小实现代价，未加清理逻辑符合「不防御性扩展」边界。
- **建议**：不改代码，保留为已知限制。

### C3 — INFO：`generated_at` 使用本机墙上时钟本地时间
- **位置**：`publish_m4_s3_current.py:156`（`datetime.now().astimezone().isoformat()`）。
- **判据**：仅作指针时间戳，非唯一性/安全依据（唯一性由 `delivery_id` 保证）；与设计 §六「generated_at = 发布层写入指针的时间」一致。无影响。

**无阻塞/无错误交付类缺陷。** 三项均为 LOW/INFO 记录性观察，不构成 `REJECTED`，亦不要求修改代码。

---

## 六、验收结论

**`ACCEPTED_WITH_CONCERNS`**

- 8 项设计核心行为全部实现并通过测试实证；6 定向用例全过。
- 冻结边界未越界；未触 SQLite/推荐筛选/Event Schema/Frozen Core/M4-S2/M4-S3/adapters/来源 Runtime。
- C1/C2/C3 为 LOW/INFO 非阻断观察，建议保留在后续 S1 限制记录中（若负责人决定冻结 S1，应将 C1/C2 一并纳入限制条目，不得描述为无关注项 PASS）。
- 结论区分说明：本结论为**独立验收结论**（ACCEPTED_WITH_CONCERNS），**不代表已冻结**。按 M4-S4-S3-R1 要求，本任务不自行宣布 S1 冻结；是否冻结与整体阶段是否 CLOSED 由负责人复核后决定。

---

按任务书停止条件：S1 仅形成独立验收结论，不自行冻结。完成，停止，等待负责人复核。
