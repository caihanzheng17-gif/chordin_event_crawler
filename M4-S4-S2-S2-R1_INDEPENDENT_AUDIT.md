# M4-S4-S2-S2-R1 — 只读消费入口独立验收

**验收性质：** 只读独立审查，不实施修复。
**审查对象：**
- `scripts/read_m4_s3_current.py`
- `chordin_event_crawler/tests/test_m4_s4_s2_read_current.py`

**对照设计：** `M4_S4_S2_S1_READ_CONSUMPTION_DESIGN.md`（ACCEPTED）
**审查日期：** 2026-11-18

---

## 一、总体结论

**ACCEPTED_WITH_CONCERNS（LOW，无阻断项）**

履约对象与已验收设计一致，十种状态/退出码、路径白名单、三步一致性校验全部正确实现；定向测试 23 passed + 1 skipped（skip 为 Windows 环境权限限制，非实现缺陷）。未发现会导致错误数据产出或越界读取的缺陷。存在 2 项 LOW / 非阻断的语义歧义与 1 项测试覆盖（环境限制）说明，均不建议因之修改代码。

---

## 二、逐项代码审查结果

| # | 设计要求（§节） | 实现位置 | 结论 |
|---|---|---|---|
| 1 | `read_current(root=None)` 接口、结构化 dict、只读副作用 | `read_m4_s3_current.py:138-278` | ✅ 通过。`root` 默认模块 `ROOT`（L36 `parents[1]`，CWD 无关）；返回 dict 含 status/root/delivery_id/pointer/manifest/counts/rows/issues。文件访问仅 `read_text`/`open(r)`（L160/189/208），无任何写操作；未 `run()`/rebuild/筛选/触 SQLite（仅 stdlib import，L27-32） |
| 2 | 十种状态及对应退出码 | `L57-68`（状态→码表）、`L288-290`（main 返回） | ✅ 通过。OK=0, POINTER_MISSING=2, INVALID_JSON=3, ESCAPE=4, MANIFEST_MISSING=5, NOT_PASS=6, MANIFEST_INVALID=7, CSV_MISSING=8, CSV_INVALID=9, INCONSISTENT=10；与设计 §五 全表一致 |
| 3 | 路径白名单（绝对/`..`/跨 delivery/符号链接越界） | `L80-84 _is_absolute`、`L87-116 _arch_expect_segments` | ✅ 通过。绝对路径（POSIX `/` 与 Windows 盘符/UNC）经 `os.path.isabs` 拦截；段校验 `parts[0]=="M4_S3_RUNS"`、`parts[1]==delivery_id`；`resolve()` 归一 `..` 与符号链接后用 `is_relative_to(scope)`+`is_relative_to(allowed)` 双白名单判定。**实证**：`M4_S3_RUNS/d1/../../../outside.csv`（段外观合法、`..` 解析出界）返回 `ERROR_POINTER_ESCAPE` ✓ |
| 4 | `inputs_dir` 只校验存在性/范围，不读内容 | `L176-177` | ✅ 通过（含 LOW 说明，见 F2）。仅做范围校验，从不读取内容 |
| 5 | Manifest/CSV 读取顺序、异常映射、字段类型检查 | `L182-220`、`_check_manifest_keys L119-135` | ✅ 通过。Manifest 先于 CSV；JSON/编码/OS 异常映射到对应 INVALID；`_check_manifest_keys` 校验 `rebuild`/`local_today`/`counts`/`status_counts`/`on_sale_subset_count` 顶层键、`counts.recommendable_rows` 存在、`on_sale_subset_count`/`recommendable_rows` 为 `int`、`status_counts` 为 dict |
| 6 | CSV 完整 19 列、UTF-8 BOM | `L45-50 REQUIRED_COLUMNS`、`L208 utf-8-sig`、`L215-220` | ✅ 通过。`REQUIRED_COLUMNS` 与生产端 `_BASE_FIELDS`（已核实 `run_m4_s3_recommendations.py:148-152`）逐字一致；`utf-8-sig` 读入，BOM/中文正常（`test_utf8_bom_and_chinese`） |
| 7 | 步骤0/1/2 严格顺序 | `L222`（步骤0）→ `L251`（步骤1）→ `L257`（步骤2） | ✅ 通过 |
| 8 | 步骤0 失败阻止步骤1/2 | `L237-244` | ✅ 通过。步骤0 任一非法/矛盾即返回 `ERROR_INCONSISTENT`，`issues` 记录，不再统计（`test_step0_failure_blocks_step1` 实证：步骤0 矛盾 + manifest 行数不符 双缺陷时只报步骤0） |
| 9 | 统计表达式唯一采用 `INCLUDED and ticket_saleable is True` | `L246-248` | ✅ 通过。与生产端 `on_sale_subset_count`（`run_m4_s3_recommendations.py:131-133`）：`r["recommendation_status"]=="INCLUDED" and r["ticket_saleable"]` 逐字一致，符合设计 §6.3 唯一有效表达式 |
| 10 | 失败状态避免返回正常完整 rows | 所有错误路径经 `_fail`（无 rows 键）或步骤0 dict（无 rows 键） | ✅ 通过。仅 `status=="OK"` 含完整 rows；`test_ticket_saleable_invalid_value` 断言 `"rows" not in res` |
| 11 | CLI 退出码与结构化 status 一致 | `L288-290` | ✅ 通过。`_EXIT_CODES.get(result["status"], 1)`；`test_cli_exit_codes` 断言 OK→0、POINTER_MISSING→2 |
| 12 | 不违反冻结边界 / 不扩大范围 | 仅 stdlib import，无生产端/冻结对象改动 | ✅ 通过。实现与测试文件仅新增，未修改任何冻结对象 |

---

## 三、定向测试函数与结果映射

**执行：** `python -m pytest chordin_event_crawler/tests/test_m4_s4_s2_read_current.py -v`
**结果：** `23 passed, 1 skipped in 0.54s`（Python 3.14.6, pytest 9.1.1）

| 设计预期（§八） | 测试函数 | 结果 |
|---|---|---|
| 成功路径（真实 publish()） | `test_success_via_frozen_publisher` | ✅ PASS |
| 成功路径（直写归档） | `test_ok_direct` | ✅ PASS |
| 指针缺失 | `test_pointer_missing` | ✅ PASS |
| 指针非法 JSON | `test_pointer_invalid_json` | ✅ PASS |
| 指针缺字段 | `test_pointer_missing_field` | ✅ PASS |
| 相对 `..` 越界 | `test_pointer_relative_dotdot_escape` | ✅ PASS |
| 绝对路径越界 | `test_pointer_absolute_escape` | ✅ PASS |
| 跨 delivery_id 引用 | `test_cross_delivery_reference_escape` | ✅ PASS |
| 符号链接越界 | `test_symlink_escape` | ⚠️ **SKIPPED**（WinError 1314，环境限制，见 §四） |
| manifest 缺失 | `test_manifest_missing` | ✅ PASS |
| MANIFEST_INVALID：非法 JSON | `test_manifest_invalid_json` | ✅ PASS |
| MANIFEST_INVALID：缺关键字段 | `test_manifest_missing_key_field` | ✅ PASS |
| MANIFEST_NOT_PASS | `test_manifest_not_pass` | ✅ PASS |
| CSV 缺失 | `test_csv_missing` | ✅ PASS |
| CSV_INVALID：非法编码 | `test_csv_invalid_bad_encoding` | ✅ PASS |
| CSV_INVALID：空表头 | `test_csv_empty_header` | ✅ PASS |
| CSV_INVALID：缺必需列 | `test_csv_missing_required_column` | ✅ PASS |
| INCONSISTENT：行数不符 | `test_row_count_mismatch`（步骤1） | ✅ PASS |
| INCONSISTENT：saleable 非法值 | `test_ticket_saleable_invalid_value`（步骤0） | ✅ PASS |
| INCONSISTENT：字段矛盾 | `test_ticket_saleable_contradicts_status`（步骤0） | ✅ PASS |
| 步骤0 失败阻止步骤1 | `test_step0_failure_blocks_step1` | ✅ PASS |
| INCONSISTENT：可售子集不符 | `test_on_sale_subset_mismatch`（步骤2） | ✅ PASS |
| UTF-8 BOM + 中文 | `test_utf8_bom_and_chinese` | ✅ PASS |
| CLI 退出码 | `test_cli_exit_codes` | ✅ PASS |

---

## 四、符号链接测试跳过的影响判断

`test_symlink_escape` 被 `pytest.skip`（`test_m4_s4_s2_read_current.py:260`）跳过，skip 原因为 **WinError 1314：客户端不持有所需权限**（创建符号链接需特权，该环境未授权）。

- **正确性判断**：跳过处理正确（`try: os.symlink(...) except OSError → pytest.skip`），如实记录为环境限制，「不得报告为通过」的要求已满足。
- **覆盖影响**：走 `resolve()` 归一 + `is_relative_to` 判定的符号链接越界代码路径（`read_m4_s3_current.py:110-115`）**未由一条 PASS 测试直接命中**。但联动的 `resolve()` 越界判定同一机制已被**独立实证**：`M4_S3_RUNS/d1/../../../outside.csv`（`..` 解析出界的非符号链接等价场景）返回 `ERROR_POINTER_ESCAPE`。故越界判定的核心逻辑有旁证覆盖，功能上不构成正确性缺陷，仅属「该具体症状（symlink）未在此环境跑通」的覆盖缺口。
- **结论**：非阻断。不强求在无权限环境补跑；若后续在支持符号链接的环境（Linux/启用开发模式的 Windows）复验，应能直接命中越界分支。

---

## 五、冻结边界审查结论

**未越界。** 确认依据：
- `scripts/read_m4_s3_current.py` 仅 `import` 标准库（argparse/csv/json/os/sys/pathlib，L27-32），**不 import** `run_m4_s3_recommendations` / `recommendation_filter` / `sqlite_store`，不触 SQLite — 符合设计 §二「不重算资格、不重建、不重筛」。
- 测试文件仅加载 `read_m4_s3_current.py` 与 `publish_m4_s3_current.py`（L19-27，后者用于真实性成功路径），纯 tmp 根 synthetic 输入，无网络。
- 本阶段仅新增两个文件（脚本 + 测试），未修改 M4-S3 / M4-S4-S1 发布器 / recommendation_filter / sqlite_store / 7 冻结对象 / Event Schema V1.1。
- 审查为只读，未做 SHA/哈希/字节/行数核验，未真实采集或发布，未修改任何文件。

---

## 六、发现的问题及严重程度

### F1 — LOW / 非阻断：Manifest 错误状态优先级（NOT_PASS vs INVALID）
- **位置**：`read_m4_s3_current.py:187-200`（先 `_check_manifest_keys` 后 rebuild 门）。
- **现象**：当 manifest 为合法 JSON 但同时 `rebuild != "PASS"` **且**缺关键字段时，实现返回 `ERROR_MANIFEST_INVALID`（7）；设计 §五 表格顺序列 `ERROR_MANIFEST_NOT_PASS`（6）在前，按表格顺序应报 NOT_PASS。
- **判据**：评 NOT_PASS 必须先解析 JSON 并确认 `rebuild` 键存在；首判 JSON/键合法性是唯一可行顺序。此两态同为硬性拒绝（非零退出码、不消费 rows），**从不伪装成功**，无非正常数据风险。
- **建议**：无需改代码。如需消除歧义，可在设计文档 §五 加注「manifest 无法解析或关键字段缺失时按 INVALID 先于 NOT_PASS 判定」。

### F2 — LOW / 非阻断：`inputs_dir` 仅范围校验、未做存在性校验
- **位置**：`read_m4_s3_current.py:176-177`。
- **现象**：设计 §四 规则 1 表述为「仅做**存在性/范围**校验」，实现只做范围（越界）校验，不检查 `inputs_dir` 目录是否真实存在；且仅在 `pointer["inputs_dir"]` 非空时校验。
- **判据**：设计 §五 无「inputs_dir 缺失」错误状态；成功测试（直写归档不创建 `inputs/`）与真实性路径均把不存在 `inputs/` 视为合法 → 实现与「不读取其内容、不强制其中文件齐全」的意图一致，范围校验已足够防御越界。
- **建议**：无需改代码。属措辞歧义，可在设计文档将「存在性/范围校验」明确为「范围校验（不读内容）」。

### F3 — INFO：步骤读取顺序说明
- `read_m4_s3_current.py:187-200` 先解析 manifest JSON/键，再判 rebuild 门，再 CSV — 符合设计「先到先停」意图；因读取 `rebuild` 必须先解析 JSON，此为唯一可行顺序，无缺陷。仅记录。

---

## 七、收尾

验收完成，停止。**不实施修改、不声明冻结**，等待负责人决定：是否直接进入 M4-S4-S2-S2 冻结，或仅就 F1/F2 措辞是否需在设计文档补注作出授权。所有 F1/F2 均不构成阻断，不建议因之改动消费入口代码。
