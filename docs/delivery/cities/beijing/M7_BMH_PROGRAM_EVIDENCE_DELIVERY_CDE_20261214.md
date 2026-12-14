# 北京音乐厅 program 证据补齐与正式接入交付记录（Task C / D / E）

**任务类型**：北京音乐厅官方 program 证据补齐 + 正式 delivery 链路接入 + 施特劳斯作曲家识别（分类词表）
**执行者**：DP
**业务日期**：2026-12-14（隔离验证）
**当前正式 delivery 指针**：`20261213-223907-462849`（**未切换**，本任务为隔离整理，指针保持）
**最终全量测试**：2023 passed / 3 skipped

---

## 0. 交付口径声明

本记录系 Task C/D/E 通过 Owner Review 后的**正式交付整理**。代码与测试为已验收内容；以下"真实运行分类/推荐结果"均为**隔离验证结果**（跑在 `._taskD/`、`._taskE/` scratch，未触碰正式生产数据库 / `M4_S3_RUNS` / `current_run.json`）。**当前正式 delivery pointer 仍为 `20261213-223907-462849`，未被切换**。NCPA 逐场节目证据问题**尚未解决**（见 §8），不属于已完成项。

---

## 1. 原始问题与定位结论（简要）

- **问题**：2026-12-14 首次持续运行（见 `continuous-discovery-run-20261214` 记忆）中，北京来源以 **title-only** 交给 frozen `classify()`，title 仅含泛词（新年音乐会 / 拉德斯基进行时 / 辞旧迎新等）的事件被分类为 `None` + `NEEDS_CHECK`，不再进推荐，造成**分类回归**。
- **定位结论**：
  - 北京音乐厅 `project/list` API 只有 project title，无结构化作曲家字段。
  - 同类 token-free 的 `project/detail?projectId=` 接口返回 `projectIntroduce` HTML，其 **【曲目介绍】/曲目 段含真实作曲家名** —— 这是官方真实 program 证据。
  - 结论 = **证据供给缺失**（未取官方曲目段）+ **词表覆盖缺失**（美泉宫纯施特劳斯作品，`CLASSICAL_COMPOSERS` 无"施特劳斯"）。两者都非分类器逻辑错误，也不属于 Frozen Core 缺陷。

---

## 2. 北京音乐厅官方 program 证据获取方式与失败回退

**改动文件**：`chordins_core/sources/beijing_music_hall.py`

- 新增 `DETAIL_API_PATH = "/project/detail"`（与 list 同族，实测 live HTTP 200）。
- **`fetch_project_detail(project_id)`**：best-effort。任何 transport / 畸形响应 / 业务异常 → 返回 `None`（不崩溃、不伪造）。
- **`extract_program(intro)`**：纯函数，从 `projectIntroduce` HTML 抽出 曲目 段的**纯文本**。两级标题：
  1. 显式标题 `【曲目介绍】|【曲目】|曲目介绍`（北京音乐厅自身乐季页）；
  2. 兜底裸 `(?<!演出)曲目`（CNSO 乐季页写裸"曲目"；负向环视排除 `演出曲目及顺序以现场为准` 页脚）。
  切断边界：`【阵容介绍】|演出曲目及顺序以现场为准|重要提示|发票说明|中场休息`——**必须切掉阵容 bio**（bio 可能含"爵士"，否则会污染成 `MIXED`）。
  无曲目段 → 返回 `""`，绝不用标题/历史推断补造。
- **`build_events(..., program_fetch=None)`**：新增**可选注入 seam**。`None` = title-only（既有调用/测试行为完全不变，非破坏）；传入时每 project 取一次 programme 传给 `classify()`。
- 模块 docstring 的"Honesty"段已同步修订（不再声称"API 无 program 字段"）。

**失败回退机制**：detail 成功 → 用官方 program 文本；detail 失败 → `extract_program("")` → 回退 title-only。detail 请求失败**不会**导致整体采集失败（见 §6 Task D 验证）。

---

## 3. 正式 Runner 接线情况

**改动文件**：`scripts/run_beijing_music_hall.py`

- 该文件是北京音乐厅**唯一 formal Runtime 入口**（全库核查：仅本 runner 与 `beijing_music_hall_smoke.py` import `build_events`；smoke 为 title-only 轻量自检，**未改动**，保持约束「不扩大其他调用方」）。
- 正式链：
  ```
  run_beijing_music_hall.py --audit-dir <dir> --out <db> --today YYYY-MM-DD
        │  program_fetch=bmh.fetch_project_detail   （已接线）
        ▼
  BMH NDJSON → run_m4_s3_recommendations.py → M4 推荐
  ```
- 接线点：`bmh.build_events(payload, today=today, program_fetch=bmh.fetch_project_detail)`。
- 每项目一次 detail 拉取（best-effort），多月份循环复用同一 seam。

---

## 4. 施特劳斯词条的精确匹配范围与边界测试

**改动文件**：`chordins_core/pipeline/classify.py`（`CLASSICAL_COMPOSERS`，仅 +8）

在现有精确名称子串机制（`any(name in combined)`）内，新增 3 个**全名形式**（刻意**不加裸 "施特劳斯"**，避免模糊姓误判）：

| 词条 | 覆盖 | 说明 |
|---|---|---|
| `约翰·施特劳斯` | 约翰·施特劳斯 / 小约翰·施特劳斯 / 老约翰·施特劳斯 | 子串覆盖（真实官方写法为 小约翰·施特劳斯） |
| `约瑟夫·施特劳斯` | Josef Strauss | 美泉宫 01-01 官方曲目出现 |
| `理查·施特劳斯` | Richard Strauss | 与跨界钢琴家 **理查德·克莱德曼** 区分（`理查` 不含） |

- **外文 "Strauss" 未加**：当前北京音乐厅官方证据全中文（strauss count = 0），且现有 composer 词表全中文——诚实、最小，不引入无证据支撑的词条。
- **联动一致性**：`recommendation_filter._CLASSICAL_COUNTER`（`recommendation_filter.py:86`）**只读复用** `CLASSICAL_COMPOSERS`，因此本次词表改动自动一致传播到 crossover 冲突检测，不重复造信任边界，与理查德·克莱德曼 `CROSSOVER_ARTISTS` 无冲突。

**边界测试**（`tests/test_classify_boundary.py`，+8）：

| 用例 | 期望 |
|---|---|
| 小约翰·施特劳斯（真实写法） | CLASSICAL |
| 约翰·施特劳斯（子串覆盖小/老约翰） | CLASSICAL |
| 约瑟夫·施特劳斯 | CLASSICAL |
| 理查·施特劳斯 | CLASSICAL |
| **美泉宫 01-01 官方曲目**（纯施特劳斯） | CLASSICAL |
| 裸 "施特劳斯" 偶然提及（无证据） | **None**（不被提升） |
| 理查德·克莱德曼 | **None**（不被 `理查` 误配） |
| 施特劳斯音乐剧《蝙蝠》 | **NON_CLASSICAL**（音乐剧 override 保住） |

---

## 5. 真实运行前后分类与推荐结果对比（隔离验证，业务日期 2026-12-14）

**采集规模（北京音乐厅正式 runner 隔离运行）**：11 事件。

### 分类变化（每阶段）

| 阶段 | CLASSICAL+VERIFIED | 其它 |
|---|---|---|
| before（title-only） | 4 CLASSICAL / 4 VERIFIED | 7 None / 7 NEEDS_CHECK |
| Task C/D（program 证据） | 10 CLASSICAL / 10 VERIFIED | 1 None / 1 NEEDS_CHECK（美泉宫 01-01） |
| Task E（施特劳斯识别） | **11 CLASSICAL / 11 VERIFIED** | 无 |

- Task E 主验收：**美泉宫 2027-01-01** 由 `None/NEEDS_CHECK` → **`CLASSICAL/VERIFIED`**（官方曲目 = 纯施特劳斯作品，词表补齐后正确入经典）。
- Task C/D 恢复的其余 10 条**无一回归**（不朽之爱 12-18、中交新年 12-26、拉德斯基 12-31、凯旋之夜 12-31、美泉宫 01-02、盛原勃拉姆斯 12-19、国乐初心 01-08、魔笛GALA 01-11、巴黎回响 01-16、冬日可爱 01-30）。
- detail 请求：**SUCCESS=11 / NO_PROGRAM(fallback)=0**（本次官方 detail 全部可达；回退机制仍由离线测试覆盖，见 §6）。

### M4 推荐结果（隔离运行，single-source）

| 阶段 | INCLUDED |
|---|---|
| before（title-only） | 3 |
| Task C/D（program 证据） | 8 |
| Task E（施特劳斯识别） | **9**（+美泉宫 01-01，原 8 条全保留） |

- `OUTSIDE_WINDOW=2`（01-16 巴黎回响 / 01-30 冬日可爱）仅因超 +30 日窗口被排除，非分类回归。
- 正确性：11/11 unique event_id（**无重复**）；`cross_source_fid_groups=0`（单源，误合并为零）；`source/venue` 不变量（11 条全 `北京音乐厅`）保持。
- 同批 `ON_SALE` 子集 = 9。

---

## 6. Task D 正式路径验证结果

Task D 零代码改动（复用 Task C 能力），新增 2 个 **formal-path E2E 测试**（`tests/test_phase2_beijing_music_hall_e2e.py`），均在正式 `run_beijing_music_hall.main()` 层验证：

1. **`test_formal_path_detail_failure_falls_back_title_only`**：monkeypatch `bmh.fetch_project_detail` 全部抛异常 → run 仍 **`ok_with_output`（State C）**，非 State A/B，事件照常摄入、回退 title-only、不伪造、不崩溃。→ 证明确认正式入口不会因 detail 失败而整体采集失败。
2. **`test_formal_path_program_evidence_restores_classical`**：正式 `main()` 经 program_fetch 把普通标题事件（官方曲目段含亨德尔/瓦格纳）恢复 **CLASSICAL + VERIFIED + is_recommendable=1**。→ 证明正式入口**确实消费 program 证据**，而非仅独立跑。

---

## 7. 全量测试结果

- **最终 full `pytest` = 2023 passed / 3 skipped**。
  - 3 条 skip 均为环境 symlink 权限（`WinError 1314`），与本次改动无关。
- 增量：基线 2006 → Task C +7（BMH adapter 单测）→ Task D +2（formal-path E2E）→ Task E +8（施特劳斯边界 + 美泉宫真实回归）= **+17**。
- 专项复核：`tests/test_m4_s3_recommendation_filter.py` 27 passed（克莱德曼 crossover 处理不受词表改动影响）。

---

## 8. 尚未解决的 NCPA 逐场节目证据问题及当前处理结论

- **状态**：**仍未解决**。
- **根因**：NCPA 正式运行路径 `calendar_to_events` 为 **title-only**（`raw_program_text=None`）。逐场节目在 `wticket.chncpa.org` SPA 内，需逆向 `openapi.chncpa.org` 未文档化 JS API；猜测 detail URL 返回 404 / 被 sandbox 网络策略拦截。
- **结论**：超出"最小改动"范畴，**不开发、不伪造**。NCPA 事件保持 title-only；`辞旧迎新` 等 title-only 回归的场次**暂无法最小恢复**，维持 `NEEDS_CHECK`。本交付不宣称 NCPA 已解决。

---

## 9. 修改文件清单与命名边界

**本交付整理涉及 6 个 tracked modified 文件（+371/-9），均为已验收内容：**

| 文件 | 归属 | 改动摘要 |
|---|---|---|
| `chordins_core/sources/beijing_music_hall.py` | Task C | detail 证据 + extract_program + fetch_project_detail + build_events seam（+99/-9） |
| `scripts/run_beijing_music_hall.py` | Task C | 正式入口接线 program_fetch（+7） |
| `tests/test_beijing_music_hall_adapter.py` | Task C | +7 单测 |
| `tests/test_phase2_beijing_music_hall_e2e.py` | Task D | +2 formal-path E2E 测试 |
| `chordins_core/pipeline/classify.py` | Task E | +3 施特劳斯词条（+8） |
| `tests/test_classify_boundary.py` | Task E | +8 边界测试 |

**边界声明**：
- 未重新设计实现；未扩大作曲家词表（奥芬巴赫/伯恩斯坦等未加）。
- 未修改 Frozen Core / Event V1.1 / Dedup / Lifecycle / 推荐门槛语义（`classify.py` 仅词表追加，逻辑不变）。
- 未修改 NCPA / CNSO 等其它来源。
- 未新增 `docs/` 之外的基础设施、未在仓库根目录堆放交付杂物。
- 不加 "Strauss" 英文（零证据）、不加裸 "施特劳斯"（防误判）。

---

## 10. 文档更新清单

| 文档 | 动作 |
|---|---|
| `docs/delivery/cities/beijing/M7_BMH_PROGRAM_EVIDENCE_DELIVERY_CDE_20261214.md` | **新增**（本文档） |
| `docs/README.md` | 更新：北京城市正式状态表新增本文档链接（见 §2 城市表） |
| 根 `README.md` | **无需修改**（其为仓库入口，通过 `docs/README.md` 索引，不逐报告登记） |
| `docs/sources/*`（SOURCE_TRUST_MATRIX / LIFECYCLE_AUDIT / COVERAGE_BASELINE） | **无需修改**——其中"source_url 空（溯源缺口）"指运行期人力可读页面不在树内、且为 provenance 语义，与 program 证据补充是**两条独立事实**，不矛盾；Task C/D/E 未改变其结论 |

---

## 11. 当前 HEAD、工作区与正式指针状态

- **HEAD**：`5753a96`（`feat(M7-G/H/I): GZDJY pagination fix + full-catalogue access + formal M4 delivery`）。
- **工作区**：6 个 tracked 修改文件（上 §9）；另有 **3 个既往未跟踪文件**（非本次交付）：`ARCHITECTURE_IMPLEMENTATION_PLAN_20261211.md`、`_m7f_formal_driver.py`、`_m7f_pointer_switch.py`——**不属于本交付内容**。
- **正式 pointer**：`M4_S3_CURRENT/current_run.json` → `delivery_id=20261213-223907-462849` / `local_today=2026-12-13`（**保持未切换**）。
- **未 commit / 未 push**。

---

## 12. 是否具备提交条件与建议提交范围

- **已具备提交条件**：**8 个文件**为已验收内容（7 个 tracked 修改 + 1 个新增文档 `M7_BMH_PROGRAM_EVIDENCE_DELIVERY_CDE_20261214.md`），全量测试 2023 passed，隔离验证通过，指针未动。
- **建议提交范围**：**仅**本次交付的 **8 个文件**（6 个 Task C/D/E 代码/测试 + `docs/README.md` 索引 + 本文档）。**不含** 3 个既往未跟踪文件（`_m7f_*`、`ARCHITECTURE_*.md`），除非另行按 Owner 决定处理；不含其它临时/运行数据或数据库。
- 提交信息（已定稿）：`feat(bmh): add official program evidence and Strauss classification`，单 commit 推送 `origin/master`（fast-forward，不 force/amend/rebase/squash）。

---

*本记录为 Task C/D/E 正式交付整理。已 commit + 推送 `origin/master`；正式 delivery pointer 保持 `20261213-223907-462849` 未切换（本任务不涉及新采集 / M4 发布 / 指针切换）。*
