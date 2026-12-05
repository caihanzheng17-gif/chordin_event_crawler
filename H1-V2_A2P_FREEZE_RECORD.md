# H1-V2_A2P_FREEZE_RECORD

**文档类型：** Phase 2 H1-V2 A2′ — 节目单块归一化相等去重 正式冻结记录（FROZEN）
**日期：** 2026-11-12
**工程根目录（规范绝对路径）：** `<HOME>\Documents\Chordins\chordin_event_crawler`
**代码根目录（规范绝对路径）：** `<HOME>\Documents\Chordins\chordin_event_crawler\chordin_event_crawler`

> 本记录为新增冻结记录，位于工程根目录（与 `PHASE2_H1_C1_FREEZE_RECORD.md`、`PHASE2_S5_SZSO_PROGRAM_FREEZE_RECORD.md` 等既有 Phase 2 记录同级）。

---

## 1. 冻结对象、范围与完整 SHA-256

**冻结对象（唯一生产文件）：**

| 项 | 值 |
|---|---|
| 生产文件 | `sources/szyyt.py` |
| 规范绝对路径 | `<HOME>\Documents\Chordins\chordin_event_crawler\chordin_event_crawler\sources\szyyt.py` |
| **冻结 SHA-256** | `6695ab9751631e8f5f5dce5fd8cbb626b68698ac806a9856cccf408c1a3f1370` |

**冻结范围（A2′）——仅以下四处，全部在 `sources/szyyt.py` 内：**
- **`_BULLET`**：统一指定项目符号字符映射——将 `•`(U+2022)、`・`(U+30FB)、`∙`(U+2219) 全部映射为规范中点 `·`(U+00B7)；无其他字符映射。
- **`_norm()`**：候选 B 空白归一化 + 项目符号归一化——连续空白折叠为单个普通空格并去除首尾空白，**不删除**空白；再经 `_BULLET` 做中点字形映射。
- **`_norm_eq()`**：完整节目单块的归一化相等比较（`_norm(a) == _norm(b)`）。
- **`_program()`**：去重判定改为 `if text and not any(_norm_eq(text, line) for line in lines)`——**仅在完整归一化文本相等时折叠重复块**；保留第一次出现的原始展示文本（追加的是原始 `text`，归一化仅用于比较，永不写回）。

**冻结排除（明确禁止、未包含于本冻结实现）：**
- 子串/包含去重、模糊匹配、曲目顺序无关匹配、事件级去重、或其他任何通用去重策略——**均不存在于冻结实现**。
- 不改变 A1/C1 行为、不改变 `_clean`、HTML chunk 捕获正则、`；` 分隔符与 `"；".join(lines) or None` 收尾逻辑。

---

## 2. A2′ 设计与实现摘要

**设计定位：** 解决真实 S6 数据 `翩跹琴舞` 双 Tab 节目单因中点字形差异（`·` vs `•`）导致既有一字字节精确去重失效的已证明问题，同时从规则层面消除「保留最短代表」子串去重可能误删独有曲目的风险（V1 B-8 对抗场景）。

**去重规则（安全性质）：** 仅折叠「归一化后完全相等」的完整段落。被丢弃段与保留段内容等价（Mod 空白/中点项目符号），**构造上不可能携带保留段没有的独有真实曲目** → 规则级保证不丢独有曲目。不含任何子串/包含/顺序无关逻辑。

**候选 B 空白归一化选择理由：** 输入在去重边界处已经 `_clean` 折叠为单空格；候选 B（折叠为单空格）对已折叠输入近似恒等，保留「有/无空格」这一真实区分信号，避免候选 A（删除全部空白）造成的 `柴可夫斯基 天鹅湖` vs `柴可夫斯基天鹅湖`、`K. 492` vs `K.492`、演奏者信息空格差异等**过合并风险**。最小改动、只解决已证明问题。

**实现清单（冻结内容逐字，来自 `sources/szyyt.py`）：**
```python
_BULLET = {ord("•"): "·", ord("・"): "·", ord("∙"): "·"}

def _norm(s: str) -> str:
    """Fold consecutive whitespace to a single ordinary space, strip, then map
    the observed middle-dot glyph variants (• U+2022 / ・ U+30FB / ∙ U+2219) to
    a single canonical dot (· U+00B7). ..."""
    return re.sub(r"\s+", " ", s).strip().translate(_BULLET)

def _norm_eq(a: str, b: str) -> bool:
    return _norm(a) == _norm(b)

# _program() 内：
    if text and not any(_norm_eq(text, line) for line in lines):
        lines.append(text)
```

---

## 3. 离线验证结果

| 项 | 结果 |
|---|---|
| A2′ 专项测试 `tests/test_phase2_a2p_program_dedup.py` | **16 passed** |
| 相关 adapter / Frozen E2E（A2′＋H1-C1＋S5＋szyyt E2E＋szso/szyyt adapter＋V1 verification） | **127 passed** |
| 全量 `pytest -q` | **1234 passed / 1 skipped / 0 failed**（基线 1218/1/0，净 +16 为新增 A2′；1 skip 为既有 symlink 环境跳过，与本次无关） |
| 独立只读代码核验 | **PASS**（生产代码、测试断言、修改范围、SHA 四项核验全部通过；唯一提示：题目所称 `_BULLET_EQ` 在生产中的实际命名为 `_BULLET`/`_norm_eq`） |

---

## 4. 真实 HTML 验收结果

### 目标页：翩跹琴舞（2026-12-12）
| 判据 | 结果 |
|---|---|
| 真实 HTML 存在两个节目单块 | ✅ 2 块（`演出曲目：</strong>`×2） |
| 两块经生产 `_norm()` 归一化后相等 | ✅ `_norm_eq == True` |
| 生产 `_program()` 折叠为一份 | ✅ 输出 `；`=0，单段 |
| 15 首作品无独有曲目丢失 | ✅ 15 首 + `《人生短暂》《西班牙组曲》` 全集保留 |
| 保留第一块原始展示文本 | ✅ 输出字节 == BLOCK0 原展示文本，且非 `_norm` 改写 |

### 对照页：维也纳圆舞曲乐团（2026-12-25）
| 判据 | 结果 |
|---|---|
| 两块经 `_norm()` 归一化后不相等 | ✅ `_norm_eq == False` |
| 生产 `_program()` 保留两段 | ✅ 输出 2 段（`；`=1），未错误合并 |
| 未登记宣传文案未被误清理 | ✅ `荟萃奥地利交响乐团精英倾力组建 … 共赴一场维也纳式的辞旧迎新` 原样保留在输出中 |

---

## 5. 真实 HTML fixture（路径、字节数、SHA-256）

| fixture | 相对路径 | 字节数 | SHA-256 |
|---|---|---|---|
| 翩跹琴舞 | `chordin_event_crawler/fixtures/szyyt/show_100001057073492.html` | 39,526 | `da0e99fd159aa06c9a9398d6cf09aa6d61db6fb63b5ebf8df09a14590ea01ec1` |
| 维也纳 | `chordin_event_crawler/fixtures/szyyt/show_100001023488935.html` | 45,911 | `51a8569c3b7e2ae2b481bb37fa751500f72fbaa7bbb59a352b12e5e2213e2307` |

磁盘实测 SHA 与记录一致（写入后 fixture 哈希已核实）。

---

## 6. 写入前 SHA 的证据载体限制（如实记录）

**必须如实：** 上述两个真实 HTML fixture 的**写入前 SHA-256** 来自上一轮真实 HTML 验收的**会话执行记录**（`curl -o` 暂存后 `sha256sum` 所得临时哈希，翩跹琴舞 `da0e99fd…`、维也纳 `51a8569c…`），**未独立持久化为本地归档文件证据**。

- 当前磁盘（写入后 fixture）实测 SHA 与记录值逐字节相等，写入前 == 写入后值一致；
- 但「写入前哈希」的载体为会话记录而非本地可复查文件，**不得声称已通过本地归档文件复核**。此项为证据载体提示（非阻断）：建议后续将真实 HTML 验收及写入前哈希固化为独立归档报告。

---

## 7. 冻结边界与明确禁止修改的模块

**本冻结仅覆盖 `sources/szyyt.py` 的 A2′ 四处实现。明确禁止修改 / 未纳入冻结：**
- **V1.3 Frozen Core**、Event schema、identity、classify、recommend、lifecycle —— 未修改、不冻结，禁止改动。
- 其他 adapter（szso / xinghai / gso / kajimoto / 上海 / 北京等）、`pipeline` 其余模块 —— 未修改，禁止改动。
- A1/C1 行为、`_clean`、`_credits`、`_label_value`、HTML chunk 捕获正则、`；` 分隔符与 join 逻辑 —— 未修改，禁止改动。
- **12-25 维也纳未登记宣传文案** —— 未处理，保留原样，禁止顺手清理。
- **Schiff I/II 双 Tab** —— 未处理，禁止另行处理。
- 既有测试与既有 fixture —— 禁止修改；真实 HTML 两个新增 fixture 为本冻结配套验收产物，冻结 SHA 如上。
- NDJSON、SQLite、S3/S4/S5/S6/H1-C1 冻结记录 —— 禁止重建或改动。

**冻结记录规则：** 本记录（本文档）为新增文件；其自身 SHA 不在此处自指（待交付报告在对话外部给出）。冻结对象 SHA 以 §1 为唯一权威值。

---

## 8. 冻结结论和日期

- **冻结对象：** `sources/szyyt.py`，A2′ 节目单块归一化相等去重实现。
- **冻结 SHA-256：** `6695ab9751631e8f5f5dce5fd8cbb626b68698ac806a9856cccf408c1a3f1370`
- **冻结日期：** 2026-11-12
- **状态：** **FROZEN**
- **依据：** 离线验证（16 / 127 / 1234-pass）＋独立只读代码核验 PASS＋真实 HTML 验收（目标页翩跹琴舞折叠、对照页维也纳不误合并）全部通过；真实 HTML fixture SHA 已核实。写入前 SHA 载体为会话记录的限制如实记录于 §6（非阻断提示）。

**结论：H1-V2 A2′ = FROZEN。** 本记录仅新增，未改动生产实现、测试、fixture、NDJSON、SQLite 或任何冻结模块。
