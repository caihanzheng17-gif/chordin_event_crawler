# M4-S5-S2 — 独立只读展示渲染脚本 冻结记录

**冻结记录编号：** M4_S5_S2_FREEZE_RECORD
**冻结日期：** 2026-11-19
**冻结对象：** M4-S5-S2 Read-only Display Renderer（`scripts/render_m4_s3_current.py` + 对应测试）
**前置审计：** `M4_S5_S2_FINAL_FREEZE_READINESS_AUDIT.md` — 结论 **`READY_TO_FREEZE`**（2026-11-19）
**既有阶段审计：** `M4_S5_S2_STAGE_CLOSEOUT_AUDIT.md` — `ACCEPTED_WITH_CONCERNS`（2026-11-19，未尽关切项已由前置冻结就绪审计补足）

> 本记录仅执行**正式冻结**，不重新开发、不重新审计、不扩大范围；不新增验证体系或防御性机制。

---

## 一、冻结对象

| 对象 | 路径 | 类型 |
|---|---|---|
| 独立只读渲染脚本 | `scripts/render_m4_s3_current.py` | 冻结代码 |
| 对应定向测试 | `chordin_event_crawler/tests/test_render_m4_s3_current.py` | 冻结测试 |

**冻结范围以这两个对象为限，不扩大。**

---

## 二、冻结授权/执行依据

依据 **`M4_S5_S2_FINAL_FREEZE_READINESS_AUDIT.md`**（2026-11-19，结论 `READY_TO_FREEZE`）执行本次正式冻结。该审计明确：
- 候选实现与测试文件已确认（renderer、test 与前置各记录一致）；
- 唯一此前未闭合的验证项 **R2-A** 已在 **VMware Ubuntu Linux**（文件系统 symlink 支持）环境下完成精确回归；
- 该审计**自身不创建** Freeze Record、不修改实现/测试/归档/报告、不启动 M4-S5-S3 —— 即正式冻结由本记录单独执行。

---

## 三、R1 / R2-A / R2-B / R3 状态

| 项 | 状态 | 证据 |
|---|---|---|
| R1（输出路径隔离 / Markdown 安全 / 票务收紧 / NDJSON 归一化） | **CLOSED** | `M4_S5_S2_IMPLEMENTATION_REPORT.md` §11 + 定向回归 |
| **R2-A**（输出文件符号链接绕过归档隔离） | **PASS**（精确回归已完成，**非 skip**） | 见第五节：精确文件 symlink 用例在 VMware Ubuntu Linux 下 `1 passed`，非 skip |
| R2-B（单行字段原始 HTML 注入） | **CLOSED** | `M4_S5_S2_IMPLEMENTATION_REPORT.md` §12 + 定向回归 |
| R3（manifest 元数据 HTML/Markdown 注入） | **CLOSED** | `M4_S5_S2_IMPLEMENTATION_REPORT.md` §13 + 4 项定向回归 |

> 如实声明：R2-A 的 PASS 证据来源为前置冻结就绪审计所记录的 **VMware Ubuntu Linux 外部执行结果**（`1 passed`，非 skip），并非本会话内 Windows 复跑所得；本会话 Windows 环境仍无文件 symlink 特权，其 windows 侧该用例原为环境性 SKIP，已由 Linux 精确回归覆盖闭合。

---

## 四、前置审计文件及其结论

| 前置文件（工程根） | 结论 |
|---|---|
| `M4_S5_S2_STAGE_CLOSEOUT_AUDIT.md` | `ACCEPTED_WITH_CONCERNS`（关切项：R2-A 精确复现待补 + 独立复审待签核） |
| `M4_S5_S2_FINAL_FREEZE_READINESS_AUDIT.md` | **`READY_TO_FREEZE`**（闭合 R2-A 精确回归证据，可执行正式冻结） |

冻结就绪审计已明确：此前仅适用于 Windows 的 `ENVIRONMENT_BLOCKED`（`WinError 1314` 无法创建文件 symlink）这一环境限制，已通过 VMware Ubuntu Linux 证据运行消除；R2-A 精确用例在 Linux 下以文件 symlink 指向归档内 `m4_s3_manifest.json`，验证渲染器拒绝写后归档 manifest 字节前后一致。

---

## 五、测试证据

- **R2-A 精确回归（本冻结的决定性新增证据）**：`test_block_output_file_symlink_byspasses_archive` 在 VMware Ubuntu Linux（Python 3.12.3 / pytest 7.4.4）下执行，结果 **`1 passed in 0.18s`，非 skip**。用例构造输出文件 symlink → 归档内 `m4_s3_manifest.json`，要求渲染器返回 `ERROR_ARCHIVE_INVALID`，并断言拒绝写后 manifest 字节逐字节不变。
- **阶段收口既有证据（Windows 复跑，无变化）**：渲染定向 `40 passed / 1 skipped`；全套件 `1358 passed / 3 skipped / 0 failed`（3 skip 均为无 symlink 特权同根因：2 既有无关 + 1 Windows 侧 R2-A）。本冻结**未重新运行**完整测试套件（冻结就绪审计亦只运行单个 pytest 节点）。

---

## 六、冻结边界

本冻结不扩大范围，明确冻结**不含**以下对象：
- M4-S5-S1 发布器/消费者、`M4_S5_S1_*` 任何内容；
- `run_m4_s3_recommendations.py`、`recommendation_filter.py`、`sqlite_store.py`；
- Event Schema、Frozen Core 7/7、V1.3 Frozen；
- M4-S2 / M4-S3 / adapters / 来源 Runtime / SQLite；
- 展示 UI/API、排序、个性化、跨来源合并、购票/支付等扩展。

后续任何对冻结对象（renderer 及对应测试）的修改需另行立项并获负责人授权。

---

## 七、冻结结论

**`FROZEN`**

M4-S5-S2（Read-only Display Renderer = `scripts/render_m4_s3_current.py` + 对应测试）已在依据 `M4_S5_S2_FINAL_FREEZE_READINESS_AUDIT.md`（`READY_TO_FREEZE`）的条件下正式冻结。R1 / R2-A / R2-B / R3 状态如实记录如上。本冻结不启动 M4-S5-S3，后续阶段待另行授权。
