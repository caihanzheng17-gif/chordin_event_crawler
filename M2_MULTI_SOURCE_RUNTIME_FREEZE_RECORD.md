# M2_MULTI_SOURCE_RUNTIME_FREEZE_RECORD

**文档类型：** M2 Multi-source Runtime 最小统一设计 — 正式冻结记录
**日期：** 2026-11-13
**工程根目录（规范绝对路径）：** `<HOME>\Documents\Chordins\chordin_event_crawler`
**代码根目录（规范绝对路径）：** `<HOME>\Documents\Chordins\chordin_event_crawler\chordin_event_crawler`

> 本记录为新增冻结记录，位于工程根目录（与 `PHASE2_H1_C1_FREEZE_RECORD.md`、`PHASE2_S5_SZSO_PROGRAM_FREEZE_RECORD.md` 等既有 Phase 冻结记录同级）。
> 本记录冻结的是 **M2 设计基线**；它不代表 M3 已实现或已验收，也不代表任何来源已接入 Runtime。

---

## 1. 冻结对象与完整路径

| 项 | 值 |
|---|---|
| 冻结设计文档 | `M2_MULTI_SOURCE_RUNTIME_DESIGN.md` |
| 完整路径 | `<HOME>\Documents\Chordins\chordin_event_crawler\M2_MULTI_SOURCE_RUNTIME_DESIGN.md` |
| 设计文档 SHA-256 | `9e85c585372d0d6e405a2243f97b8a8f89c5308ea57699d66f151b0c3516a331` |
| 设计文档字节数 | 57152 字节 |
| 设计文档行数 | 446 行 |

## 2. 前置调查报告（M1）

| 项 | 值 |
|---|---|
| 前置调查报告 | `M1_MULTI_SOURCE_RUNTIME_ADAPTABILITY_READONLY.md` |
| 完整路径 | `<HOME>\Documents\Chordins\chordin_event_crawler\M1_MULTI_SOURCE_RUNTIME_ADAPTABILITY_READONLY.md` |
| M1 SHA-256 | `5fd158cb611cc0b457d52651c5a57777e9ea8c0cf375f0cec6362d309267e0ae` |

## 3. 冻结前审查与核验结论

- **M2-R3 内容审查（独立定点验收）：PASS。** C1（§6-6 拆为 §6-6a 非 FULL / §6-6b FULL 并修正 §9 #5/#6/#7 及 §6↔§9 对应引用）与 C2（§4.1 discovery 枚举补全 `UNKNOWN`）均正确实现；R2-1 至 R2-5 五项语义无回归。
- **M2-R4 文件身份核验（只读 SHA-256 最终核验）：PASS。** 设计文档与 M1 报告的磁盘实测算得 SHA 均与基准逐字符 MATCH，字节数/行数与交付记录一致，全程无写操作。
- **冻结基准复核（本记录撰写时再次只读核验）：**
  - 设计文档 SHA-256 = `9e85c585372d0d6e405a2243f97b8a8f89c5308ea57699d66f151b0c3516a331` ✓
  - 设计文档 57152 字节 / 446 行 ✓
  - M1 SHA-256 = `5fd158cb611cc0b457d52651c5a57777e9ea8c0cf375f0cec6362d309267e0ae` ✓

## 4. 冻结范围

冻结的是 **M2 Multi-source Runtime 最小统一设计基线**（设计文档及其全部语义：来源级状态位、`audit_log` 三状态映射、SZSO/leyou 离线输入约定、10 项离线 E2E 验收矩阵、R2-1～R2-5 语义、C1/C2 勘误）。

**明确排除（未授权、未冻结、未实现）：**
- **M3 及之后**：SZSO 单源离线 Runtime E2E 尚未实现、尚未验收；本冻结不代表任何 Runtime 已实现或已接入。
- **乐游 Runtime / GSO / 其他来源接入**：未授权、未实现。
- **生产代码 / 测试 / fixture / Runtime 数据**：本次冻结不覆盖、不修改任何 `.py`、测试、fixture、配置、数据库、NDJSON、SQLite。
- **Run 的实现**：`run_source()` 仍是设计层面流程约定，本轮不要求实现为公共函数/脚本（R2-4）；未实现 SZSO、乐游或任何通用 Runtime 脚本。
- **plugin registry / scheduler / config center / 通用 crawler framework**：未引入。
- **Event schema、Frozen Core 7 文件、已冻结的 V1.8 / Phase 1 / Phase 2 / H1-C1 / H1-V2 A2′ 交付物**：均未触碰。

## 5. 本冻结记录的 SHA 说明

本文档内容为该文件的当前版本。按既有冻结记录惯例（如 `PHASE2_H1_C1_FREEZE_RECORD.md`、`M2_MULTI_SOURCE_RUNTIME_DESIGN.md` §11），**本文档不在正文内自指自身 SHA**（无法引用一个自身尚未确定的值）；其最终 SHA-256、字节数、行数由交付报告（对话外部）另行实测给出。

## 6. 未修改声明

- 未修改冻结对象 `M2_MULTI_SOURCE_RUNTIME_DESIGN.md`（SHA 复核 `9e85c585…` 不变）。
- 未修改 `M1_MULTI_SOURCE_RUNTIME_ADAPTABILITY_READONLY.md`（SHA 复核 `5fd158cb…` 不变）。
- 未修改任何生产代码、测试、fixture、配置、数据库、NDJSON、SQLite、Event schema、Frozen Core、既有冻结记录。
- 未运行 pytest；未访问网络；未执行真实采集；未创建/覆盖 Runtime NDJSON/SQLite；未执行 M3 代码实现。
- 本冻结记录为**新增文件**，仅此一个文件被新建。

**结论：M2 Multi-source Runtime 设计 = FROZEN / PASS。** M3 尚未实现、尚未验收。等待负责人决定是否进入 M3 及下一步授权。
