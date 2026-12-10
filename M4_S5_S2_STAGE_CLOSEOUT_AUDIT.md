# M4-S5-S2 — 阶段收口与冻结审查报告（STAGE_CLOSEOUT_AUDIT）

**审查类型：** 只读阶段收口审查
**审查日期：** 2026-11-19
**工程根：** `C:\Users\98593\Documents\Chordins\chordin_event_crawler\`
**审查对象：** M4-S5-S2 独立只读 Markdown renderer 及其测试
**审查性质：** 基于实际工程文件 + 本次实际复跑证据；未修改任何代码/归档/测试

---

## 1. 审查对象与实际文件路径

| 对象 | 路径 |
|---|---|
| 渲染脚本 | `scripts/render_m4_s3_current.py` |
| 对应测试 | `chordin_event_crawler/tests/test_render_m4_s3_current.py` |
| 设计文档 | `M4_S5_S2_S1_READ_ONLY_RENDERER_DESIGN.md` |
| 展示调查 | `M4_S5_S2_S0_READ_ONLY_DISPLAY_INVESTIGATION.md` |
| 实现报告（含 R1/R2/R3 记录） | `M4_S5_S2_IMPLEMENTATION_REPORT.md` |
| 真实归档（只读验证对象） | `m4_s5_s1_root_sIVxcE/M4_S3_RUNS/20261117-203108-778093/` |
| 渲染产物（归档外） | `M4_S5_S2_rendered/20261117-203108-778093/recommendations.md` |

## 2. 实际 SHA-256（本次实测）

| 文件 | SHA-256 |
|---|---|
| `scripts/render_m4_s3_current.py` | `7bdef9437efcf182a17b86c9ff28bcd32cbf5ea213d079af32049a0fae992e32` |
| `chordin_event_crawler/tests/test_render_m4_s3_current.py` | `b29fca5519bb85052a884f6df23316e901c2ca0bfb4ab966bf016f0ecf39a88c` |
| `M4_S5_S2_IMPLEMENTATION_REPORT.md` | `4daa8691ef0b64d8471ada29c6f1521cb62b0b861abd9529b53d93390297834d` |
| `M4_S5_S2_S1_READ_ONLY_RENDERER_DESIGN.md` | `e7b156cf2fb50530f78f6c841f90c1e5733f0dda43d2b026c59793458e913b93` |

## 3. 设计符合性核查

| 核查项 | 结果 | 证据 |
|---|---|---|
| 实现符合 S2 已批准设计 | ✅ | 方案 A 落地：仅读归档内 manifest+CSV+inputs NDJSON；latest_obs_id 定位观测并校验 event_id（`match_row`）；两级错误（阻塞/降级）均实现 |
| 数据源限定为归档自包含 | ✅ | 渲染脚本 import 仅 `argparse/csv/json/sys/pathlib/typing`（标准库）；无 sqlite/pipeline/frozen 引用（代码中仅注释/文档串提及"不做什么"） |
| 不依赖外部 SQLite/非设计源 | ✅ | 无任何 sqlite 引用；不做 latest 推断/回退历史库 |
| 只读消费、不改归档 | ✅ | 所有归档读取均为 `open("r",...)`；唯一写操作 `out_file.write_text` 指向 `M4_S5_S2_rendered/<delivery_id>/`（归档外） |
| delivery_id 绑定 | ✅ | manifest 顶层**无** `delivery_id` 字段（实测 keys 不含），渲染器按 §10.3 以目录名为准、不补写契约字段；若未来出现该字段则校验一致（代码含 `ERROR_MANIFEST_DELIVERY_MISMATCH`） |

## 4. 业务语义核查（基于真实归档只读渲染）

| 核查项 | 结果 | 证据 |
|---|---|---|
| 保留 source、不跨源自动合并 | ✅ | 清单 32 行逐一对应 CSV 32 行（event_name 顺序一致）；来源 szbo/szso/szyyt 三源分别保留；跨源同题（如布鲁克纳的浪漫 11-27/12-11）两行各自 source、不合并 |
| `UNKNOWN` 不显示为可购 | ✅ | UNKNOWN=30 行 → 全部显示「票务未知」，无可售措辞 |
| 只有 `ON_SALE` 表达可售 | ✅ | ON_SALE=2 行 → 「来源报告可售」×2；全文「可售」计数 ==「来源报告可售」计数（无可售外泄） |
| `source_url` 仅作来源页面展示 | ✅ | 32 行全部标「来源页面」×32；全文**无「购票」**字样 |
| `performers`/`soloists` 不混同 | ✅ | `演出者` 取 CSV performers、`独奏者` 取 event_json soloists；真实 performers 空行（`888374f15d13d577`：CSV performers=''，底层 soloists='李嘉龄'）输出 演出者=未提供、独奏者=李嘉龄 |

## 5. 安全与输出隔离核查

| 核查项 | 结果 | 证据 |
|---|---|---|
| 输出目录与归档隔离 | ✅ | 目录层 `resolved_out` 守卫：`--out` 指向归档子目录实测被阻断（`ERROR_ARCHIVE_INVALID`，exit 2，无写入） |
| 路径解析与符号链接边界 | ✅ | 目录层 + 文件层双 `resolve()` 守卫（R1/R2）；文件层 `resolved_file` 守卫拒绝覆盖归档文件（R2 问题 A） |
| Markdown/HTML 转义覆盖用户可控字段 | ✅ | `_markdown_escape()` 折叠换行 + 转义 MD 控制符 + HTML 实体（`&amp;`/`&lt;`/`&gt;`/`&quot;`，R2 问题 B）；多行节目用围栏代码块（R1） |
| manifest 元数据转义 | ✅ | `local_today` 与 `status_counts` 的 key/value 均经 `_markdown_escape()`（R3） |
| R2-B 关闭 | ✅ | 单行字段 HTML 实体化（`&amp;`/`&lt;`/`&gt;`/`&quot;`）测试通过 |
| R2-A（部分） | ⚠️ | **代码修复已实现**：`resolved_file`/`refusing to overwrite` 输出文件路径守卫在代码中。**但精确回归验证未完成**：精确用例 `test_block_output_file_symlink_byspasses_archive`（文件 symlink→manifest.json）因 Windows `WinError 1314` 无法创建文件 symlink，实际结果为 **SKIPPED**，尚未验证完成。junction 变体测试（目标=归档目录）通过，但**不能替代/等价**该精确文件 symlink 用例（见 §7 附注）。 |
| R3 关闭 | ✅ | 新增 4 项 manifest 元数据转义测试全部通过 |

## 6. 测试及真实归档验证证据（本次实际复跑）

- **渲染定向（本次复跑）**：`40 passed, 1 skipped`（40 = 27 初版 + 7 R1 + 2 R2 + 4 R3）。
- **全套件（本次复跑）**：`1358 passed, 3 skipped, 0 failed`。
- **3 个跳过同一根因**：环境不支持创建 filesystem symlink（`[WinError 1314]`）：`test_m4_s4_s2_read_current.py:260`、`test_v17_candidate_export_cli.py:330`（既有，无关）+ `test_render_m4_s3_current.py:769`（R2 问题 A 精确复现：文件 symlink→manifest.json）。
- **测试不计网络/冻结依赖**：无 requests/socket/sqlite/frozen 模块 import；`http://` 均为 fixture 的 source_url 字符串值。
- **真实归档只读渲染（本次执行）**：32 行、清单⇄CSV 32/32 顺序一致、票务分布与 source 保留如上；产物 62,102 字节；**归档 7 文件 mtime 保持 2026-11-17 20:31:08 未变，无写入**。

## 7. R1/R2/R3 问题关闭情况

| 轮次 | 问题 | 状态 |
|---|---|---|
| R1-① | 输出路径隔离（目录层） | ✅ 关闭（`resolved_out` 守卫 + 定向测试） |
| R1-② | Markdown 安全展示（换行/结构注入） | ✅ 关闭（`_markdown_escape` + 围栏代码块 + 定向测试） |
| R1-③ | 票务显示收紧（仅 ON_SALE 可售） | ✅ 关闭（`_ticket_display` + 定向测试） |
| R1-④ | NDJSON 读取异常归一化 | ✅ 关闭（OSError/UnicodeError→`ERROR_NDJSON_UNREADABLE` + 定向测试） |
| R2-A | 输出文件符号链接绕过归档隔离 | ⚠️ **代码修复已实现，精确回归验证未完成**：`resolved_file` 路径守卫已实现；但精确用例 `test_block_output_file_symlink_byspasses_archive`（文件 symlink→manifest.json）因 Windows `WinError 1314` 无法创建文件 symlink 而 **SKIPPED**，尚未在具备 symlink 权限的环境验证完成 |
| R2-B | 单行字段原始 HTML 注入 | ✅ 已关闭（HTML 实体化 + 定向测试） |
| R3 | manifest 元数据 HTML/Markdown 注入 | ✅ 已关闭（`local_today`/`status_counts` 逐项转义 + 4 项定向测试） |

> **R2-A 证据边界（重要）**：`test_block_output_file_link_lands_on_archive_dir`（junction 变体）验证的是链接目标指向**归档目录本身**；精确文件 symlink 测试 `test_block_output_file_symlink_byspasses_archive` 验证的是链接目标指向**归档内的具体文件（`manifest.json`）**。两者触发的路径判断分支不同，**junction 测试不能替代文件 symlink 测试，也不能据此宣称 R2-A 精确用例已通过**。R2-A 的精确回归验证需在具备文件 symlink 权限的环境中补跑后方可关闭。

## 8. 未解决问题及证据缺口

1. **R2-A：代码修复已实现，但精确回归验证未完成**：`resolved_file` 输出文件路径守卫已在代码中实现；精确用例 `test_block_output_file_symlink_byspasses_archive`（文件 symlink→归档内 manifest.json）需 OS 文件 symlink 特权（本机 `[WinError 1314]`），故实际结果为 **SKIPPED**，**尚未验证完成**。junction 变体 `test_block_output_file_link_lands_on_archive_dir`（目标=归档目录本身）已通过，但二者触发的路径判断分支不同，junction 测试**不能**视为该精确文件 symlink 用例的等价验证。该精确用例需在具备文件 symlink 权限的环境中实际执行并取得非 skip 结果后方可关闭。→ 非阻塞实现缺陷，属待补的环境证据缺口。
2. **独立第三方复审尚未签核**：本报告为自审 + 真实复跑证据。按本阶段一贯流程，是否冻结仍应以**独立复审**签核为准。
3. **全仓未逐文件核对**：本审计抽查了关键禁止对象（Event/recommendation_filter/sqlite_store/Frozen Core 7/publisher/consumer/run 脚本）均保持原始 mtime；未对全仓逐文件做字节级 diff（无 git 基线佐证），仅按 mtime + 修改范围断言。

## 9. 最终结论

**`ACCEPTED_WITH_CONCERNS`**

- 设计符合、业务语义、安全与输出隔离、测试与真实归档证据**均充分且本次实际复跑通过**；**R1、R2-B、R3 已关闭**；**R2-A 为「代码修复已实现，精确回归验证未完成」**（见 §5/§7/§8）。
- 未发现**阻塞性**实现缺陷；真实归档只读渲染成功、32/32 对应、归档零写入、冻结对象零修改。
- 关切点（非阻塞）：①R2-A 精确回归验证**尚未完成**——精确文件 symlink 用例因 Windows `WinError 1314` 为 SKIPPED，junction 变体不能等价代替，需在具备 symlink 权限的环境补跑；②独立第三方复审尚未最终签核。

**冻结处理：不提交 `M4_S5_S2_FREEZE_RECORD.md`。** 基于 §8 证据缺口（尤其独立复审签核未完成、R2-A 精确复现在本机无法执行），本报告认定证据尚不足以进入无条件冻结；不启动 M4-S5-S3 或任何后续阶段。待独立复审完成后，据其结论再决定是否冻结。

---

*本审计为只读执行；未修改任何代码、测试、归档、冻结对象或既有运行证据。*
