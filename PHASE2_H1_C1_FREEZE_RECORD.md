# PHASE2_H1_C1_FREEZE_RECORD

**文档类型：** Phase 2 H1-C1 — A1 占位文本清理 + C1 已登记宣传文案清理 正式冻结记录
**日期：** 2026-11-11
**工程根目录（规范绝对路径）：** `<HOME>\Documents\Chordins\chordin_event_crawler`
**代码根目录（规范绝对路径）：** `<HOME>\Documents\Chordins\chordin_event_crawler\chordin_event_crawler`

> 本记录为新增冻结记录，位于工程根目录（与 `PHASE2_S5_SZSO_PROGRAM_FREEZE_RECORD.md` 等既有 Phase 2 记录同级）。

---

## 1. H1-C1 任务范围及明确排除项

**范围（仅两项，均已授权并验收）：**
- **A1**：节目单占位免责文本泛化清理——以「曲目」开头、以「为准」收尾的免责句（含 `现场` / `当日` / `与顺序` 措辞、`注：`前缀、尾随 `！`/`）`）全部剥离。
- **C1**：对**唯一已登记**的席夫宣传句做精确字符串替换（不含资金句——资金句由 S5 既有逻辑处理，本轮仅验证不重设）。

**明确排除（未授权、未实现）：**
- **A2′ 分段去重**：未授权、**未实现**。不做跨分段去重、不删除重复乐章、不合并节目单。
- **12-25 维也纳未登记宣传文案**（`荟萃奥地利交响乐团精英倾力组建 当华丽咏叹调遇上多瑙河畔的圆舞曲 共赴一场维也纳式的辞旧迎新`）：**未处理**，保留原样。
- **12-12 翩跹琴舞 / 其它双 Tab 重复节目块合并**：**未处理**，不发生任何非既有去重。
- **其他来源、Event schema、classify / recommend / 生命周期、SQLite、NDJSON、冻结模块**：未修改。
- **未新增通用清洗层，未重构 `_program`**：仅在既有节目单清理流程内落两处。

---

## 2. SHA-256 核验说明与调整

| 项 | SHA-256 |
|---|---|
| 修改前生产文件 `sources/szyyt.py` | `bf22b2e54a46311a1f5651a387cd726cd66665c2b3a4f982700a6db7fc262823` |
| 修改后生产文件 `sources/szyyt.py` | `eade58acbcbf6b636062bf73d5032be3eac2646e0c512c66b74c1ebff451c3a1` |
| 备份文件 `sources/szyyt.py.h1c1_backup_pre_fix` | `bf22b2e54a46311a1f5651a387cd726cd66665c2b3a4f982700a6db7fc262823` |

**关于本冻结记录（本文档）的 SHA：**
- 本文档修订前（上一版）的 SHA 为 `ab2b1616d6d553b0422eaba3238b0b23a8e2e6eccc8b569f1d4497c20e824ed9`。
- 本文档经本次最小文档修复后内容已变化，**其上版 SHA 不再适用，也不得作为修订后的预期值**。
- 修订后的本文档最终 SHA 在交付报告（对话外部）中另行给出，**不在本文档内自指**（本文档无法引用一个自身尚未确定的值）。

**核验口径：** 上述生产文件与备份文件的 SHA 均为对磁盘实际字节经 `sha256sum` / `hashlib.sha256` 逐字复核所得；生产文件修改前 SHA 与冻结基线一致，修改后 SHA 为 `eade58ac…`。备份 SHA 与修改前生产 SHA 完全一致（确认是修改前字节级副本）。

## 3. 备份文件

| 项 | 值 |
|---|---|
| 备份文件规范绝对路径 | `<HOME>\Documents\Chordins\chordin_event_crawler\chordin_event_crawler\sources\szyyt.py.h1c1_backup_pre_fix` |
| 备份文件 SHA-256 | `bf22b2e54a46311a1f5651a387cd726cd66665c2b3a4f982700a6db7fc262823` |

- 备份 SHA 与修改前生产 SHA **完全一致**（逐字核对通过），备份确为修改前字节级副本。
- 修改前生产文件（源文件，已被授权修改）与备份文件同处 `sources/` 下；备份保留修改前基线用于可回滚。

## 4. 生产文件与测试文件的规范绝对路径

| 文件 | 规范绝对路径 |
|---|---|
| 生产文件 `sources/szyyt.py` | `<HOME>\Documents\Chordins\chordin_event_crawler\chordin_event_crawler\sources\szyyt.py` |
| 测试文件 `tests/test_phase2_h1c1_program_cleanup.py` | `<HOME>\Documents\Chordins\chordin_event_crawler\chordin_event_crawler\tests\test_phase2_h1c1_program_cleanup.py` |

- 上述测试文件路径为本次以 `pathlib.Path('…').resolve()` **实测**所得；文件存在（`exists()==True`）。
- 生产、备份、测试三文件均位于代码根目录 `…\chordin_event_crawler\chordin_event_crawler\` 下；该代码根目录是工程根目录 `…\chordin_event_crawler` 的子目录，四者同属同一工程根目录。

## 5. A1 placeholder regex 最终实现（自生产代码逐字复制）

位于 `sources/szyyt.py`，`_program` 内 `157` 行，逐字如下：

```python
        text = re.sub(r"[（(]?\s*\*?\s*注?\s*[：:]?\s*曲目[^（(\n]*?为准\s*[）)!！]?", "", text)
```

- 完整 `re.sub` 调用（含目标变量与替换为空串）；pattern 为 `r"[（(]?\s*\*?\s*注?\s*[：:]?\s*曲目[^（(\n]*?为准\s*[）)!！]?"`，flags 未显式给定（无 `re.I`/`re.S`/`re.M`，Python 3 隐含 `re.UNICODE`），`re.sub` 做全局替换。
- 语义：以「曲目」开头、以「为准」收尾的免责句；容许前置 `（`/`(`、`*`、`注：`/`注:`，中间为不跨括号/换行的任意非贪婪字符（覆盖 `现场`/`当日`/`与顺序` 措辞），尾随可选 `）`/`)`/`！`/`!`。对不含该结构的真实曲目文本零命中。

## 6. C1 exact promotional phrase 最终实现（自生产代码逐字复制）

位于 `sources/szyyt.py`，`_program` 内 `164` 行（新增于资金句替换之后），逐字如下：

```python
        text = text.replace("享誉世界的钢琴家、指挥家、教育家和学术名家 携手世界上历史最悠久的交响乐团之一", "")
```

- 精确字符串替换，目标串为 `享誉世界的钢琴家、指挥家、教育家和学术名家 携手世界上历史最悠久的交响乐团之一`。
- 该目标串在「名家」与「携手」之间含**一个 ASCII 空格（`0x20`）**——与 S6 席夫 I/II 中实际登记的宣传句逐字符（`0x20`）一致。空格在目标串中占有独立字符位置，属验收采用版本。
- 精确替换，仅命中该唯一登记句；**不泛化**，不删除其他宣传/演出说明/作曲家介绍/作品标题。
- 说明：最初授权给出的目标字面量为无空格版；因其在 S6 实际数据中不存在（无法满足 D.3 清除要求），经负责人选择后采用带空格版。**带空格版属验收采用版本。**

## 7. A1 / C1 验收结论

**H1-C1 = FROZEN / PASS_WITH_CONCERNS**

- A1 全部观察占位变体（`曲目以现场演出为准`、`（曲目以现场演出为准）`、`曲目与顺序以当日演出为准`、`…！`、`注：…！`、`曲目以演出现场为准`、`*曲目以演出当日为准`）均被清除；真实曲目与作品编号（含 `作品21`）完整保留。
- C1 已登记席夫宣传句精确清除；12-25 未登记文案保留；真实曲目内容无损失；无空节目单、无仅标点分段。
- CONCERNS 内容（非阻断）：席夫 I/II 双 Tab 整段重复经既有字节级去重坍缩为单段后，非字节级重复的双 Tab（如 12-12 翩跹琴舞、12-25 维也纳）仍保留重复块，需 A2′（未授权）后续处理；12-25 存在未登记宣传文案，需负责人决定是否登记。以上均不属 A1/C1 责任，如实披露。

## 8. D.5 边界声明（含完整代码表达式）

**本次 H1-C1 未新增任何节目块去重逻辑，亦未修改既有去重逻辑。** 相关生产代码表达式（位于 `sources/szyyt.py`，`_program` 内，逐字）：

```python
        if text and text not in lines:      # 既有字节精确去重（未改动）
            lines.append(text)
    return "；".join(lines) or None
```

- 上述 `if text and text not in lines:` 为**冻结基线既有逻辑**，字节精确去重：仅当两段文本**逐字节完全相同**时才折叠为一段。本次 A1/C1 修改未触碰该行。
- **字节不同**的双 Tab 节目块（含一段是另一段的**真子串**的情形，如 `莫扎特：《费加罗的婚礼》序曲，K.492` ⊂ `…K.492 舒曼：d小调第四交响曲，Op.120`）**均被保留、不发生合并**——已由测试 `test_c1_dual_tab_substring_blocks_not_substring_deduped` 锁定（`count("费加罗的婚礼")==2`）。
- **字节完全相同**的节目块仍按既有 `text not in lines` 语义折叠为一段——已由测试 `test_c1_byte_identical_dual_tab_uses_preexisting_byte_exact_dedup` 锁定（`count("魔笛")==1`），此为既有行为，非本次引入、非 A2′。
- 结论：无 A2′（子串/包含去重）、无跨分段去重、无双 Tab 合并、无新的任一去重逻辑。`"；".join(lines)` 的分段数量由既有去重语义决定，未因 A1/C1 改变。

## 9. 测试结果（既有执行记录，非本次重跑）

以下为既有执行的测试记录，**本次修订任务未重新运行测试**：

| 套件 | 结果 |
|---|---|
| `tests/test_phase2_h1c1_program_cleanup.py` | **10 passed** |
| S5 程序 + szyyt adapter + Frozen E2E + szso adapter | **89 passed** |
| 全量 `pytest -q` | **1218 passed, 1 skipped, 0 failed** |

- 统计口径：1218 = 1208 既有 + **10 个新增 H1-C1 测试**（`test_phase2_h1c1_program_cleanup.py`，含在全量内）。
- 1 skipped：`tests\test_v17_candidate_export_cli.py:330`（symlink 创建在当前环境不允许），与本次无关。
- 其余相关既有测试（`test_szso_adapter.py` 程序/场地/场次/日期等）在既有记录中全部通过，无回归。

## 10. 未修改声明

本次最小文档修复（本冻结记录内容的修订）**未修改任何其它文件**：
- 未修改 `sources/szyyt.py`（SHA 复核不变：`eade58ac…`）、未修改测试、fixture、NDJSON、SQLite、S3/S5/S6 记录、其他冻结文件，亦未修改备份文件。
- 未重跑测试、未真实采集、未重建 SQLite、未改 NDJSON。
- 未实现 A2′、双 Tab 合并、节目块去重或任何其他清理规则；未顺手修复其他问题。
- 本冻结记录为新增文件；本次仅对其内容做最小文档修正，不覆盖/不修改既有记录。

**结论：H1-C1 = FROZEN / PASS_WITH_CONCERNS。** A2′ 未授权、未实现。等待独立验收。
