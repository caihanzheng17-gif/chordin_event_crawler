# M4-S4-S1 — 发布层冻结记录

**冻结记录编号：** M4_S4_S1_FREEZE_RECORD
**冻结日期：** 2026-11-17
**冻结状态：** `FROZEN — PASS_WITH_CONCERNS`

## 一、负责人授权事实

- **授权日期：** 2026-11-17
- **授权事实：** 负责人于 2026-11-17 明确授权 M4-S4-S1 发布层正式冻结，状态为 `FROZEN — PASS_WITH_CONCERNS`。
- 本记录依据该既有授权补齐仓库缺失的 S1 冻结留痕（此前仓库仅有 S1 独立验收 `M4-S4-S1-R1_INDEPENDENT_AUDIT.md`，无独立冻结记录）。

## 二、冻结对象及范围

| 对象 | 路径 | 类型 |
|---|---|---|
| 薄发布层（代码） | `scripts/publish_m4_s3_current.py` | 冻结代码 |
| 发布层定向测试 | `chordin_event_crawler/tests/test_m4_s4_s1_publish.py` | 冻结测试 |
| 已独立验收的发布行为 | （上述代码实现的不可变归档 + 原子指针发布行为） | 冻结行为 |

**冻结范围以以上为限，不扩大。**

## 三、依据

- `M4-S4-S1-R1_INDEPENDENT_AUDIT.md`（独立验收，`ACCEPTED_WITH_CONCERNS`）
- `M4_S4_S1_IMPLEMENTATION_REPORT.md`（实施报告）
- 发布层设计文档（`M4_S4_S1_CURRENT_RECOMMENDATIONS_DELIVERY_DESIGN.md`）
- 本会话 2026-11-17 负责人明确授权

## 四、独立验收结论

**`ACCEPTED_WITH_CONCERNS`**

> ⚠️ 如实声明：独立验收结论为 `ACCEPTED_WITH_CONCERNS`，**不是无关注项的 PASS**。冻结状态 `PASS_WITH_CONCERNS` 与之对应。C1/C2/C3 关注项以本记录「七、关注项与限制」完整保留，不得在冻结后视为已解决或删除。

## 五、定向测试结果

**执行：** `python -m pytest chordin_event_crawler/tests/test_m4_s4_s1_publish.py -v`
**结果：** **6 passed**（Python 3.14.6 / pytest 9.1.1）

覆盖测试函数：
- `test_first_pass_publish_creates_archive_and_pointer`
- `test_conflict_run_keeps_old_pointer`
- `test_explicit_and_default_today_recorded`
- `test_second_pass_publishes_new_pointer_keeps_old_archive`
- `test_pointer_relative_paths_locate_csv_and_manifest`
- `test_existing_delivery_id_archive_is_refused_and_preserved`

## 六、八项核心设计行为验收结果

| # | 设计行为 | 验收结果 |
|---|---|---|
| 1 | 只复用现有 `run_m4_s3_recommendations.run()`，不复制 rebuild/筛选/判定逻辑 | ✅ 通过 |
| 2 | PASS 结果进入 `M4_S3_RUNS/<delivery_id>/` 不可变归档 | ✅ 通过 |
| 3 | `M4_S3_CURRENT/current_run.json` 只作为当前指针 | ✅ 通过 |
| 4 | 归档文件准备完成后才原子更新指针（tmp + `os.replace`） | ✅ 通过 |
| 5 | 已存在的 `delivery_id` 拒绝覆盖（`PublishError(code=3)`，调用 `run()` 前守卫） | ✅ 通过 |
| 6 | 发布失败不改变旧指针 | ✅ 通过 |
| 7 | `rebuild` 非 PASS 拒绝发布（`PublishError(code=5)`） | ✅ 通过 |
| 8 | 单发布者、串行执行限制有明确记录 | ✅ 通过 |

（逐项细节与代码位置见 `M4-S4-S1-R1_INDEPENDENT_AUDIT.md` §二。）

## 七、关注项与限制（C1/C2/C3 如实保留）

> 以下三项为 LOW/INFO 非阻断观察，均记录于 `M4-S4-S1-R1_INDEPENDENT_AUDIT.md`。冻结后不得将 LOW/INFO 观察升级为代码缺陷或新增阻断条件；不因消除观察项而增加防御代码。

### C1 — LOW（非阻断）：CLI 默认输出工程根
- **现象**：`main()` 以模块 `ROOT`（工程根）为输出目标，直接运行会在仓库根创建真实 `M4_S3_RUNS/`、`M4_S3_CURRENT/` 与真实发布产物。
- **判据**：这是发布器 CLI 的**预期用途**（真实发布本应写到工程根），非缺陷；测试经 `publish(root=tmp)` 接缝规避。
- **处置**：不改代码；真实发布前由运维按流程确认目标。

### C2 — LOW（非阻断）：指针更新失败可能残留 `current_run.json.tmp`
- **现象**：`write_text(tmp)` 后若 `os.replace` 失败（罕见 IO 错误），会残留 `.tmp`；正式指针不受影响。
- **判据**：`.tmp` 不被任何消费方引用；已在实施报告 §七 记录。属最小实现代价，未加清理逻辑符合「不防御性扩展」边界。
- **处置**：不改代码，保留为已知限制。

### C3 — INFO：`generated_at` 使用本机墙上时钟
- **现象**：`generated_at` 取 `datetime.now().astimezone().isoformat()`。
- **判据**：仅作指针时间戳，非唯一性/安全依据（唯一性由 `delivery_id` 保证）；与设计 §六「generated_at = 发布层写入指针的时间」一致。
- **处置**：仅记录，不改代码。

### 单发布者、串行执行限制（冻结保留）
- 发布器**要求单发布者、串行执行**，不支持多个发布进程并发（会竞争固定 `current_run.json.tmp`，指针 last-writer-wins）。
- 不增加并发控制代码（无锁/队列/信号量）；此为明确运行约束，已写入发布器 docstring 与实施报告 §七之二。**运维须按单发布者、串行方式执行发布。**

## 八、冻结边界及明确不包含的功能

**冻结边界遵守（只读）：** 未修改任何业务代码或测试，未重跑真实发布，未做 SHA/哈希/字节/行数核验，未修改 Notion。

**冻结不含以下对象/功能（不扩大冻结范围）：**
- `read_m4_s3_current.py` 及其测试（M4-S4-S2-S2 冻结对象，另行记录，**本记录不触碰 S2-S2 冻结记录**）
- `run_m4_s3_recommendations.py`、`recommendation_filter.py`、`sqlite_store.py`
- Event Schema V1.1、Frozen Core 7/7
- M4-S2、M4-S3、M4-S4-S2 各子阶段对象
- adapters、来源 Runtime、SQLite
- **不包含** UI/API、排序、个性化、跨来源合并、购票/支付、调度器、并发控制等扩展功能

## 九、冻结结论

M4-S4-S1 发布层冻结成立：状态 `FROZEN — PASS_WITH_CONCERNS`，冻结范围 = `publish_m4_s3_current.py` + 其定向测试 + 已独立验收的发布行为；关注项 C1/C2/C3 与单发布者串行限制如实保留。冻结后对上述冻结对象的任何修改需另行立项并获得负责人授权。

> 本记录仅补齐负责人既有授权对应的 S1 冻结留痕。**不自行宣布 M4-S4 整体关闭**；整体阶段是否 CLOSED 由负责人另行复核决定。
