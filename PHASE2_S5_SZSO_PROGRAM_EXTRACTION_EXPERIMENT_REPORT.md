# PHASE2_S5_SZSO_PROGRAM_EXTRACTION_EXPERIMENT_REPORT

**文档类型：** Phase 2 S5 — SZSO 节目单提取 离线最小修复实验
**日期：** 2026-11-07
**工程根：** `C:\Users\98593\Documents\Chordins\chordin_event_crawler\`（代码实际位于子目录 `chordin_event_crawler\chordin_event_crawler\`）
**范围模式：** 仅修改 `sources/szyyt.py` 的 `_program` 提取逻辑 + 新增一个定向测试文件；**离线**，无联网、无重采、无重建 SQLite/NDJSON、无新增依赖、无抽象层、未进入正式冻结。
**最终状态：** **EXPERIMENT_PASS_PENDING_INDEPENDENT_REVIEW**（带一项未修复的已知模板限制，见 §10）

---

## 1. 修改前基线（§2 前置检查）

| 项 | 值 |
|---|---|
| 目标文件 | `chordin_event_crawler\sources\szyyt.py` |
| 修改前 SHA-256 | `40802067316d9ed06a5aaa1cfed62edbf22893ddac04a4dc7ff301a607eb9293` |
| 修改前大小 | 13,470 B |
| 修改前 mtime | 2026-10-11 22:37:57 (+0800) |
| 备份文件路径 | `chordin_event_crawler\sources\szyyt.py.s5_backup_pre_fix`（SHA 与原文件逐字节一致 `40802067…`，未覆盖既有文件） |
| 现有 fixture 路径 | `chordin_event_crawler\fixtures\szyyt\`（`show_*.html` 10 个真实页 + `homepage.html` + 合成页 `show_sold_out.html`） |
| 相关测试 | `tests\test_szyyt_adapter.py`（既有，非冻结）、`tests\test_phase2_szyyt_e2e.py`（**冻结**，未改） |
| 基线测试 | szyyt adapter + e2e = **24 passed**；classify 相关 = **73 passed**；recommend/validate = **19 passed** |
| 联网操作 | 无（全部离线 fixture） |

**版本确认：** 修改前的 `szyyt.py` 为正则 `演出曲目</strong>(.*?)(?=<strong>|</div>)` 的版本，即 S4 报告 §5.3 所描述的、被 Qwen 独立复审否定的"仅冒号兼容不充分"的版本。基线一致，已就位修改。

## 2. 修改后状态

| 项 | 值 |
|---|---|
| 修改后 SHA-256 | `bf22b2e54a46311a1f5651a387cd726cd66665c2b3a4f982700a6db7fc262823` |
| 修改后大小 | 14,427 B |
| 修改后 mtime | 2026-11-07 14:28:36 (+0800) |

## 3. 精确修改文件清单

| 文件 | 操作 | 说明 |
|---|---|---|
| `chordin_event_crawler/sources/szyyt.py` | 修改 | 仅 `_program()` 一处（替换段 140 行起）。 |
| `chordin_event_crawler/sources/szyyt.py.s5_backup_pre_fix` | 新增 | 修改前备份，SHA=`40802067…`。 |
| `chordin_event_crawler/tests/test_phase2_s5_szso_program.py` | 新增 | 定向测试 14 项（本次实验新增）。 |

未修改：`test_phase2_szyyt_e2e.py`（冻结）、`test_szyyt_adapter.py`、`models/event.py`、`pipeline/*`（classify/recommend/dedup/lifecycle/validate/identity/event_diff/quality_flags）——后 8 个受保护文件 SHA 与冻结记录逐字节一致、零漂移（§6 实测）。未重建 `.phase2_s3_run_20261106T193911/*`（mtime 仍为 11-06 19:40）。未修改 S4 报告（SHA 仍为 `722fc70d…`）。

## 4. 核心 diff（`sources/szyyt.py` 唯一改动）

```diff
 def _program(html: str) -> Optional[str]:
+    # SZSO season pages use a full-width colon variant (`演出曲目：`) and wrap
+    # every program line in <strong>...</strong>.  The old look-ahead
+    # `(?=<strong>|</div>)` stopped at the first *internal* <strong> and
+    # truncated the program; allowing only the no-colon form also missed the
+    # colon variant entirely.  Match both colon forms and bound the block at
+    # </div> so capture spans internal <strong> tags (multi-<strong> program).
     chunks = re.findall(
-        r"演出曲目</strong>(.*?)(?=<strong>|</div>)", html, re.S | re.I
+        r"演出曲目[：:]?</strong>(.*?)(?=</div>)", html, re.S | re.I
     )
     lines: List[str] = []
     for chunk in chunks:
         text = _clean(chunk)
-        text = re.sub(r"曲目以演出现场为准", "", text).strip(" ;；")
-        text = re.sub(r"[（(]\s*[）)]", "", text).strip()
+        # Drop the standard "program subject to change" placeholder in any of
+        # its observed variants (现场 / 当日 / with a leading `*`, optionally
+        # wrapped in （）); it must never be kept as if it were a program item.
+        text = re.sub(r"[（(]?\s*\*?\s*曲目以演出.+?为准\s*[）)]?", "", text)
+        # SZSO pages append a venue funding-attribution sentence after the
+        # program inside the same block; it is not a program item.
+        text = text.replace("本项目由深圳市宣传文化事业发展专项基金资助", "")
+        text = re.sub(r"[（(]\s*[）)]", "", text).strip(" *；;")
         if text and text not in lines:
             lines.append(text)
     return "；".join(lines) or None
```

改动要点（对应 S5 目标）：
1. **冒号方差**：`演出曲目</strong>` → `演出曲目[：:]?</strong>`（兼容全角冒号）。
2. **捕获边界**：前瞻 `(?=<strong>|</div>)` → `(?=</div>)`，使捕获跨越内部 `<strong>` 标签（多 `<strong>` 节目块的核心修复）。
3. **占位文本清洗**：占位符变体统一剥离（`现场`/`当日`/带前导 `*`/可带括号），不把占位误当节目单（修复既有"当日占位头泄漏"）。
4. **资金来源句剥离**：SZSO 页节目块末尾追加的"本项目由深圳市宣传文化事业发展专项基金资助"非曲目，清洗剔除。
5. 未改 `_clean`、`classify`、Event schema 或任何其他模块。

## 5. 每个 fixture 的修复前后结果（§4、§8-6）

> 说明：`pre-fix` 为备份版本 `_program` 输出；`post-fix` 为当前版本 `_program` 输出。`len` 为清洗后 program 字符数。**不以固定字符数为成功标准**，仅作篇幅参考。

| fixture | 对应场景 | pre-fix | post-fix 清洗后 program（节选） |
|---|---|---|---|
| `show_100000988433573.html`（海之交响，SZSO 乐季页） | ①全程冒号 + 多 `<strong>` | **None** | 146 字符：`艾尔玛·兰普森：《海之交响 I 》——为大型管弦乐团而作 艾尔玛·兰普森：《海之交响Ⅱ》——为大型管弦乐团而作 ----中场休息---- 艾尔玛·兰普森：《海之交响Ⅲ》——为大型管弦乐团而作（世界首演） 克洛德·德彪西：《大海》 Ⅰ.在海上——黎明到正午 Ⅱ.浪的嬉戏 Ⅲ.风与海的对话`（无占位、无资金来源句） |
| `show_100001048611151.html`（威尔第声乐晚会） | 无冒号 + 多 `<strong>` | **None** | 903 字符：`朱塞佩・威尔第：“静谧安宁的夜色”，选自《游吟诗人》 （女高音：安娜・奈瑞贝科） …（完整 Verdi 曲目表）` |
| `show_100001012253485.html`（格斯坦/李斯特个人页） | 正常个人页回归 | 157 字符 | 157 字符（**逐字节一致**，无回归） |
| `show_100001034626716.html`（法佐·塞依） | 个人页，内含 `<strong>中场休息</strong>` | 95 字符（**被内部 `<strong>` 截断**） | 243 字符（完整第二半恢复） |
| `show_100001041637612.html`（广州交响乐团） | 个人/团体页，含内部 `<strong>` | 86 字符（截断） | 118 字符（第二半恢复） |
| `show_100001043029457.html`（卡蒂雅） | 个人页，含内部 `<strong>` | 29 字符（截断） | 295 字符（完整恢复） |
| `show_100001026229427.html` | 个人页（`当日`占位） | 133 字符（含泄漏的 `（曲目以演出当日为准）`） | 121 字符（占位已剥离，曲目不变） |
| `show_100001027669173.html` | 个人页（`当日`占位） | 98 字符（含泄漏占位） | 86 字符（占位已剥离） |
| `show_100001029737768.html` | 个人页（`当日`占位） | 84 字符（含泄漏占位） | 72 字符（占位已剥离） |
| `show_100001015027551.html` | 节目在**分离兄弟 div**（无冒号，头部 div 即刻 `</div>`） | **None** | **None**（**未修复——已知限制**，见 §10） |
| `show_sold_out.html` | 无节目单 | None | None（正确保持） |

### 逐场景符合性（§4）
1. **海之交响无冒号形式**：当前 fixture 中**不存在**无冒号形式（仅全角冒号 `演出曲目：`，实测 2 处）。无冒号 + 多 `<strong>` 分支由合成 HTML 块经定向测试验证（`test_nocolon_multi_strong_extracted`）。**请独立复审留意：真实 fixture 无该变体，故"无冒号"分支仅经合成块证明分支可读，未经真实页实证。**
2. **海之交响全角冒号形式**：✅ 真实 fixture 修复（None → 完整节目单）。
3. **多 `<strong>` 跨越**：✅ 海之交响、威尔第页、法佐页、卡蒂雅、广州交响均跨越内部 `<strong>` 完整捕获。
4. **正常个人页回归**：✅ 格斯坦页 post-fix 与原输出逐字节一致；其余个人页曲目内容不变。
5. **无节目单页面**：✅ `show_sold_out.html` 保持 None。
6. **占位不误判**：✅ 占位变体均被剥离；纯占位块 `_program` 返回 None（不产生"空占位节目单"）。`当日`/`现场` 两种变体均剥离（修复了既有 `当日` 泄漏）。

## 6. 清洗后的 program 内容（§8-7 精选）

- **海之交响（SZSO）最终 program（146 字符）**：
  `艾尔玛·兰普森：《海之交响 I 》——为大型管弦乐团而作 艾尔玛·兰普森：《海之交响Ⅱ》——为大型管弦乐团而作 ----中场休息---- 艾尔玛·兰普森：《海之交响Ⅲ》——为大型管弦乐团而作（世界首演） 克洛德·德彪西：《大海》 Ⅰ. 在海上——黎明到正午 Ⅱ. 浪的嬉戏 Ⅲ. 风与海的对话`
  - 含节目单四条 + 中场休息 + 德彪西《大海》及三个乐章；不含 `*曲目以演出当日为准`、不含"本项目由…专项基金资助"。
- **格斯坦（李斯特）**：`弗朗茨•李斯特：彼得拉克十四行诗三首，S. 158 弗朗茨•李斯特：但丁幻想奏鸣曲…`（与原一致）。

## 7. classify()/下游结果（§8-8，§5）

| fixture | program | music_scope | data_status | event_status |
|---|---|---|---|---|
| 海之交响（真实 program） | 146 字符 | **CLASSICAL** | VERIFIED | NORMAL |
| 海之交响（强制 program=None） | None | **None**（保守规则不变） | VERIFIED | NORMAL |
| 格斯坦（回归） | 李斯特 | CLASSICAL | VERIFIED | NORMAL |
| 卡蒂雅（回归） | 舒伯特 | CLASSICAL | VERIFIED | NORMAL |
| 法佐（回归） | 含中场休息 | CLASSICAL | VERIFIED | NORMAL |

- **空 program → None、真实 program → CLASSICAL**，与 S4 §4 counterfactual 完全一致；`classify.py` **未修改**。海之交响（SZSO）由"曲目未知/被排除推荐"恢复为可判 CLASSICAL 的真实曲目，印证 S4 预判。

## 8. 测试结果（§8-9，§6 顺序）

| 步骤 | 范围 | 结果 |
|---|---|---|
| 1 | 新增定向测试 `test_phase2_s5_szso_program.py`（14 项） | **14 passed** |
| 2 | szyyt 相关 adapter：`test_szyyt_adapter.py` + 冻结 `test_phase2_szyyt_e2e.py` | **24 passed** |
| 3 | 相关 pipeline：classify/recommend/validate/dedup/build_event 等 | **140 passed** |
| 4 | 全量测试套件 | **1193 passed / 3 failed / 1 skipped** |

**全量失败详查（诚实记录，非新引入）：**
- 3 个失败均为 **v18 decision/review CLI 子进程的 GBK 编码读取失败**（`UnicodeDecodeError: 'gbk' codec can't decode…`，Windows 环境子进程 stdout 解码），与 szyyt 无关：
  - `test_v18_decision_report.py::test_cli_subprocess_is_read_only`
  - `test_v18_review_history_view.py::test_script_entrypoint_runs_as_read_only_cli`
  - `test_v18_review_summary.py::test_cli_subprocess_is_read_only`
- **实证为既有失败**：将备份（pre-fix）`szyyt.py` 换回后，仅运行这 3 个文件仍得 `3 failed, 38 passed`（同一 3 个失败）；且这 3 个文件**均不 `import szyyt`**（grep 证实）。后端全量套件在 pre-fix 基线为 1179 passed（=1193 − 本次新增 14 项），与本仓库 Phase 2 S2 记录"1179 pass / 3 既有 GBK 失败"一致。**即：全量通过数增加 14（全部来自新增 S5 定向测试），既有 3 个 GBK 失败不变。**

> 备注：验证"3 失败是否既有"时，曾将备份换回再还原；还原操作曾误把备份复制回原位，随后已**重新套用相同修复**，并核对 `sources/szyyt.py` SHA 恢复为修复值 `bf22b2e5…`（见 §2），`_program` 内容与本节 diff 完全一致，最终状态无误。

## 9. 停止条件与最终状态（§9）

- 实验目标已达成；按授权范围**立即停止**。
- **未**自动冻结、**未**扩大修复范围到其他 adapter/模块、**未**新增依赖/抽象层、**未**重新采集、**未**重建 SQLite/NDJSON。
- 最终状态：**EXPERIMENT_PASS_PENDING_INDEPENDENT_REVIEW**

## 10. 残余风险与尚未验证的页面模板（§8-10，诚实列出）

1. **`show_100001015027551.html`（节目在分离兄弟 div）未修复**：该页 `演出曲目</strong>` 后的 div 即刻 `</div>`，真实节目单位于**其后 3 层 div 的兄弟 div**中；`(?=</div>)` 边界无法跨 div 抓取，故 pre/post 均为 None。**这是另一页模板（非 SZSO 乐季页），不在本次 SZSO 最小修复范围内**；且其 pre-fix 即为 None，**非回归**。后续如需覆盖该模板，须另立针对"兄弟 div 节目块"的识别。
2. **"无冒号"分支仅经合成块实证**：真实 SZSO fixture 只有全角冒号形式，无冒号分支的正则能力经合成 HTML 测试证明可匹配，但未经真实无冒号页面实证（当前 fixture 集无此变体）。
3. **非 SZSO 页面的"恢复截断"属附带修复**：法佐、卡蒂雅、广州交响等页因内含 `<strong>`/`<strong>中场休息</strong>` 曾被旧前瞻截断，本次一并恢复完整节目。属同一根因的修复，但**不在 S4/S5 原描述的目标清单中**，建议插队/单独回归确认这些页的 program 变更可接受（本实验已确认无测试回归，且曲目文本与源页一致）。
4. **清洗规则的边界**：占位剥离/资金来源句剥离为**目标字符串**替换，若未来源站这些文案措辞变动（如资金来源句改写、占位句改为其他措辞），可能不再剥离，需在 H1 正式实施或回归时复核。
5. **2026-11-06 当日 SZSO 页未复核**（只读约束禁止联网）：本实验基于 2026-09-22 fixture 验证修复可行性；真实当日页若有其他模板差异，仍需受控采集后验证（另行授权）。

## 11. 是否满足实验目标（§8-11）

| S5 目标 | 达成 |
|---|---|
| 修复 SZSO 页面节目单提取（冒号 + 多 `<strong>` 双条件） | ✅ 海之交响 program：None → 完整 146 字符节目单 |
| 捕获跨越内部 `<strong>`（不再被首 `<strong>` 截断） | ✅ 海之交响/威尔第/法佐/卡蒂雅/广州交响均证 |
| 兼容全角冒号 | ✅ `演出曲目[：:]?` （真 fixture 实证） |
| 原正常个人页不回归 | ✅ 格斯坦页逐字节一致；其余曲目不变 |
| 无节目单页面 | ✅ `show_sold_out` 保持 None |
| 占位不误判（且 `当日`/`现场` 变体均剥离，修既有泄漏） | ✅ |
| 下游 program → Event → classify() | ✅ 海之交响 → CLASSICAL；空 program → None（`classify.py` 未改） |
| 不扩大范围 / 不加依赖 / 不改冻结 | ✅ 仅 `_program` + 新增测试 + 备份；8 个受保护文件零漂移 |
| 全量无新失败 | ✅ 既有 3 个 GBK 失败不变，通过数 +14 全部来自新增测试 |
| 诚实标注残余/未验证模板 | ✅ §10 |

**总体判定：EXPERIMENT_PASS_PENDING_INDEPENDENT_REVIEW。** 修复在目标 fixture（SZSO 海之交响）上有效、个人页无回归、下游分类正确、无新失败；已知限制（分离 div 模板）如实保留并等待独立只读复审。

## 12. 文件变更清单（证明仅下列文件变化）

| 文件 | 变更前 SHA | 变更后 SHA | 说明 |
|---|---|---|---|
| `chordin_event_crawler/sources/szyyt.py` | `40802067316d9ed06a5aaa1cfed62edbf22893ddac04a4dc7ff301a607eb9293` | `bf22b2e54a46311a1f5651a387cd726cd66665c2b3a4f982700a6db7fc262823` | 仅 `_program` |
| `chordin_event_crawler/sources/szyyt.py.s5_backup_pre_fix` | — | `40802067…`（=pre-fix） | 备份（新增） |
| `chordin_event_crawler/tests/test_phase2_s5_szso_program.py` | — | — | 定向测试（新增） |
| `PHASE2_S5_SZSO_PROGRAM_EXTRACTION_EXPERIMENT_REPORT.md` | — | — | 本报告（新增） |

受保护/冻结文件逐字节一致（未改）：`models/event.py`=`3bed8d32…`、`pipeline/dedup.py`=`2b822973…`、`pipeline/identity.py`=`8eee5de1…`、`pipeline/event_diff.py`=`9bd59123…`、`pipeline/event_lifecycle.py`=`a80e6f15…`、`pipeline/quality_flags.py`=`1a8fe124…`、`pipeline/validate.py`=`a9c77b1e…`、`tests/test_phase2_szyyt_e2e.py`=`da979454…`；外层 `scripts/run_szyyt.py`=`68f156ff…`；S4 报告=`722fc70d…`。`.phase2_s3_run_20261106T193911/*` mtime 与 S3 一致（未重建）。

—— 停止。待负责人安排 Qwen 独立只读复审；不自行宣布 S5 生效/冻结。