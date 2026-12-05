# M4-S4-S2-S2 — 只读消费入口冻结记录

**冻结记录编号：** M4_S4_S2_S2_FREEZE_RECORD
**冻结日期：** 2026-11-17
**依据：**
- `M4_S4_S2_S1_READ_CONSUMPTION_DESIGN.md`（ACCEPTED 设计）
- `M4-S4-S2-S2-R1_INDEPENDENT_AUDIT.md`（独立验收，`ACCEPTED_WITH_CONCERNS`）
- 负责人冻结授权：**2026-11-17 对冻结请求明确回复「好的」，授权成立**（本记录据此补齐冻结留痕；此前仓库仅有验收记录、无独立 FREEZE_RECORD）

> 文件说明：仓库不存在独立的 `M4_S4_S2_S2_IMPLEMENTATION_REPORT.md`（Task 提示「如实际文件名不同，以仓库现有文件为准」）。S2-S2 交付物实为 `scripts/read_m4_s3_current.py` + `chordin_event_crawler/tests/test_m4_s4_s2_read_current.py` + R1 独立验收，本记录以这三者为证据依据。

---

## 一、冻结对象

| 对象 | 路径 | 类型 |
|---|---|---|
| 只读消费入口（代码） | `scripts/read_m4_s3_current.py` | 冻结代码 |
| 只读消费入口定向测试 | `chordin_event_crawler/tests/test_m4_s4_s2_read_current.py` | 冻结测试 |

**冻结范围以这两个对象为限，不扩大。**

---

## 二、独立验收结论

**`ACCEPTED_WITH_CONCERNS`（LOW，无阻断项）**

> ⚠️ 如实声明：R1 独立验收结论为 `ACCEPTED_WITH_CONCERNS`，**不是无关注项的 PASS**。本冻结记录不把 R1 结论改写为无关注项通过；F1/F2/F3 关注项以本记录「六、关注项与限制」条目完整保留。

核验要点（对照已验收设计 §五/§六/§四）：
- 十种状态及对应退出码（`OK=0` … `ERROR_INCONSISTENT=10`）全部正确实现。
- 路径白名单：绝对路径、`..` 解析出界、跨 delivery_id 引用均判 `ERROR_POINTER_ESCAPE`；`resolve()`+`is_relative_to` 双白名单。
- 三步一致性校验（步骤0 字段一致 → 步骤1 行数 → 步骤2 INCLUDED∧可售子集）严格顺序；步骤0 失败阻止步骤1/2。
- 统计表达式唯一采用 `recommendation_status=="INCLUDED" and ticket_saleable is True`，与生产端 `on_sale_subset_count` 口径逐字一致。
- 失败状态不返回正常完整 rows。
- 消费入口**只读**：不触 SQLite、不重算推荐资格、不修改发布归档。

---

## 三、定向测试结果

**执行：** `python -m pytest chordin_event_crawler/tests/test_m4_s4_s2_read_current.py -v`
**结果：** **23 passed / 1 skipped**（Python 3.14.6 / pytest 9.1.1）

覆盖：成功路径（真实 `publish()` 接缝）、指针缺失/非法 JSON/缺字段、相对 `..` 越界、绝对路径越界、跨 delivery_id 越界、manifest 缺失/非法 JSON/缺关键字段、`MANIFEST_NOT_PASS`、CSV 缺失/非法编码/空表头/缺必需列、行数不符、saleable 非法值、字段矛盾、步骤0 阻断步骤1、可售子集不符、UTF-8 BOM+中文、CLI 退出码。（逐函数映射见 `M4-S4-S2-S2-R1_INDEPENDENT_AUDIT.md` §三。）

---

## 四、Windows 符号链接测试跳过说明

`test_symlink_escape` 因 **WinError 1314（客户端不持有所需权限）** 被 `pytest.skip` 跳过。

- **不得描述为实际通过。** 跳过原因为环境权限限制（本机未启用符号链接创建特权），非实现缺陷。
- 关联旁证：`resolve()` + `is_relative_to` 的越界判定机制已由 `M4_S3_RUNS/d1/../../../outside.csv`（`..` 解析出界的等价场景）实证返回 `ERROR_POINTER_ESCAPE`，越界判定的核心逻辑有旁证覆盖；该符号链接具体形态的直测缺口记为测试覆盖缺口，非功能性缺陷。

---

## 五、冻结授权事实

- **授权事实：** 负责人于 **2026-11-17** 对 M4-S4-S2-S2 冻结请求回复「好的」，冻结授权成立。
- **本记录性质：** 依据该既有授权补齐仓库缺失的独立冻结记录；**不新增大冻结范围**。
- 冻结后约束：冻结对象 `read_m4_s3_current.py` 与其测试不再被随意改动；后续任何对冻结代码的修改需另行立项并获得负责人授权。

---

## 六、关注项与限制（F1/F2/F3，如实保留）

> 以下三项均记录于 `M4-S4-S2-S2-R1_INDEPENDENT_AUDIT.md` §六，本记录按要求纳入冻结限制条目。**三项均为 LOW/INFO，不升级为代码缺陷、不新增阻断条件、不作为需在冻结后立即修复的事项。**

### F1 — LOW（非阻断）：Manifest 错误状态优先级（NOT_PASS vs INVALID）
- 现象：当 manifest 为合法 JSON 但同时 `rebuild != "PASS"` **且**缺关键字段时，实现返回 `ERROR_MANIFEST_INVALID`（7），而设计 §五 表格顺序列 `ERROR_MANIFEST_NOT_PASS`（6）在前。
- 判据：评 NOT_PASS 必须先解析 JSON 并确认 `rebuild` 键存在；首判 JSON/键合法是唯一可行顺序。两态同为硬性拒绝（非零退出码、不消费 rows），从不伪装成功，无非正常数据风险。
- 处置：不改代码；如需消除歧义可在设计文档 §五 加注说明。

### F2 — LOW（非阻断）：`inputs_dir` 未执行存在性校验
- 现象：设计 §四 规则 1 表述「存在性/范围校验」，实现只做范围（越界）校验，未检查 `inputs_dir` 目录是否真实存在（且仅在其非空时校验）。
- 判据：设计 §五 无「inputs_dir 缺失」错误状态；成功测试（直写归档不建 `inputs/`）与「不读取其内容、不强制文件齐全」意图一致；范围校验已足够防御越界。
- 处置：不改代码；属措辞歧义，可在设计文档将「存在性/范围校验」明确为「范围校验（不读内容）」。

### F3 — INFO：读取顺序说明
- 现象：实现先解析 manifest JSON/键、再判 rebuild 门、再 CSV。
- 判据：因读取 `rebuild` 必须先解析 JSON，此为唯一可行顺序；符合设计「先到先停」意图，无缺陷。
- 处置：仅记录，不改代码。

---

## 七、冻结边界

本冻结记录不扩大冻结范围，明确冻结**不含**以下对象：
- `publish_m4_s3_current.py`（M4-S4-S1 发布器；S1 冻结另行授权）
- `run_m4_s3_recommendations.py`、`recommendation_filter.py`、`sqlite_store.py`
- Event Schema V1.1、Frozen Core 7/7
- M4-S2、M4-S3、adapters、来源 Runtime、SQLite
- 不包含 UI/API、排序、个性化、跨来源合并、购票/支付等扩展

冻结边界遵守（本次记录过程只读）：未修改任何业务代码/测试，未运行真实采集/发布/消费，未做 SHA/哈希/字节/行数核验，未修改 Notion。

---

## 八、冻结结论

M4-S4-S2-S2 冻结成立（`ACCEPTED_WITH_CONCERNS`，冻结范围 = `read_m4_s3_current.py` + 其定向测试），关注项与限制如实记录如上。本冻结不阻断 M4-S4-S2-S1 设计或 M4-S4-S1 发布层的既定状态；整体阶段是否 `CLOSED` 由负责人复核后决定。
