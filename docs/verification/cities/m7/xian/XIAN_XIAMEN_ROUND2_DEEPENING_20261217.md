# 西安 / 厦门 来源深化（第二轮）综合报告（2026-12-17）

> 阶段：西安→厦门城市来源深化 Round 2（不含新增基础架构）。
> 基线：正式 HEAD=`00f68e3`（厦门源）、`076a936`（西安源）已推送；正式 delivery=
> `20261216-112131-710371`（杭州收尾，**未切指针**）。
> 本轮 = 厦门 live 复核 + 西安/厦门节目单证据调查 + 技术方案评估 + 重庆轻量调查。
> **Core / 分类规则 / 正式 M4 数据零改动。** 证据标注：【实】= 本会话真实抓取/复算；【推】=推断。
>
> 触发背景（上一轮 12-16 联合运行结论）：厦门两源 live 被反爬/边缘阻断（xmpo=403、
> mndxy=连接强关）；西安/厦门新年音乐会因 title-only 无曲目证据，冻结 classify 不强标；
> 窗内可正式推荐 CLASSICAL=0。本轮沿其逐项复查。

---

## 0. 总体结论

- **厦门两源 live 仍未恢复**：xmpo 直连依旧 **403**【实】；mndxy 依旧**连接被强关**
  （WinError 10054）【实】。两源 real runner 均如实 `RUN_SOURCE_BLOCKED`（**不当作空集**），
  offline 用真实快照可复算、未改历史快照。
- **西安 snpac live 正常**：实时 22 条（与 12-16 快照**完全一致、无新增/无下架、单页全量无分页**）【实】。
- **新发现稳定官方详情接口**：snppac `getProgramById.xhtml`（表单 `programId=<id>`）
  返回逐节目 JSON【实】——但**节目正文 programInfo 全为图片，无机器可读曲目文本**。
- **节目单证据逐场分档**（见 §2）：只有 **xmpo 俄罗斯的虹光**载有真实曲目文本（格林卡 +
  歌剧《鲁斯兰与柳德米拉》序曲），但被冻结分类器的一个**伪教育上下文误伤**（见 §3.1 根因）
  而误判 None；其余（南捷克/XSO 新年、维也纳皇家、克莱德曼、卡农等）**均无可机读曲目证据**。
- **窗口滑动带来的唯一净新增推荐候选**：西安 **美声的魅力 01-16**（CLASSICAL+VERIFIED）随窗口
  [12-17..01-16] 滑入推荐窗口（上一轮 12-16 口径下其在 01-16 属窗后）→ 现为**窗内可正式推荐
  INCLUDED 候选 1 条**；但**正式指针未切、本报告不执行 pointer switch**（需 Owner 另行授权）。
- **重庆**：轻量复查文旅委审批出口仍稳定更新（2026-12-08 批次）【实】，施光南依旧 403；
  维持「暂缓/观望」结论，无新增基建。
- **技术方案**：本轮最重要的最小技术价值 = **修 xmpo「俄罗斯的虹光」被 performer 名
  『阿比赛尔』→『比赛』伪教育上下文误压**（把真实 CLASSICAL 误判为 None）——但这位于
  **冻结 classify 内，须 Owner 决策**，本轮**不擅改**；snppac 详情接口可复用但当前只提供
  图片节目，需 OCR 才可进文本分类链（非本轮范围）。

---

## 1. 厦门两源 live 状态复核（受控）

| 源 | 本轮受控 live（2026-12-17） | 结论 | real runner |
|---|---|---|---|
| **xmpo**（厦门爱乐） | `GET NewsList.ashx` → **HTTP 403**（anti-bot wtime/wtoken，289B）【实】 | ⛔ 未恢复，仍 BLOCKED | `RUN_SOURCE_BLOCKED`（非空集）✅ |
| **mndxy**（闽南大戏院） | `POST searchV5` → **HTTP 000 / curl-exit 35**（TLS 期间远程强关）【实】 | ⛔ 未恢复，仍 BLOCKED | `RUN_SOURCE_BLOCKED` ✅ |

- 全程**单次受控复核**、无循环重试、不把阻断当空集、不改变历史快照与运行记录。
- offline（真实快照，`--today 2026-12-17`）均可复算：xmpo=1 场、mndxy=2 场。

### offline 复算结果（today=2026-12-17，窗口 [12-17..01-16]）

| Event | scope | data_status | 窗内分类处置 |
|---|---|---|---|
| xmpo 俄罗斯的虹光 12-25 | **None（应为 CLASSICAL，被误压）** | NEEDS_CHECK | 不 INCLUDE（误压所致，见 §3.1） |
| mndxy 克莱德曼 12-23 | CLASSICAL | VERIFIED | 跨界 → M4-S3 **NEEDS_REVIEW**（无节目证据） |
| mndxy 维也纳皇家交响 12-27 | **None（title-only）** | NEEDS_CHECK | 不 INCLUDE（无曲目证据） |

> 厦门两源三点：**无新增可正式推荐 CLASSICAL**（克莱德曼跨界需人工复核、其余无曲目证据）。

---

## 2. 西安 / 厦门 节目单证据调查报告（逐场）

### 2.1 证据通道盘点

| 来源 | 官方稳定接口 | 是否机器可读曲目文本 | 结论 |
|---|---|---|---|
| snpac（西安） | `getHotProgramList.xhtml`（列表 22 条稳定）【实】+ **`getProgramById.xhtml`（详情 JSON，本轮新发现）**【实】 | ❌ 列表无曲目；**详情 programInfo 全为图片、无文本曲目**【实】 | 详情接口可用但**无机读曲目**，需 OCR |
| xmpo（厦门） | `NewsList.ashx`（live 403；快照 Content 为**截断预览**，长 253 字符）【实】 | ⚠️ **部分可读**：俄罗斯的虹光载「歌剧《鲁斯兰与柳德米拉》序曲 / 米哈伊尔·格林卡」【实】 | 有真实曲目文本，量少（预览截断） |
| mndxy（厦门） | `searchV5`（live 连接强关；detail `/piao/4/…` 亦 000 不可达）【实】 | ❌ 无节目字段，detail 页不可达【实】 | 仅 title + venue + price |

### 2.2 逐场分档（诚实）

| 场次 | 官方证据来源 | 曲目/作曲证据 | 分档 |
|---|---|---|---|
| **xmpo 俄罗斯的虹光 12-25** | 官方乐团 feed Content（预览）【实】 | ✅ 有：歌剧《鲁斯兰与柳德米拉》序曲 + 米哈伊尔·格林卡 | **有官方来源但被分类器误压**（非解析问题，见 §3.1） |
| snpac 美声的魅力 01-16 | snpac 详情【实】 | ❌ 详情 programInfo 为图片 | **有官方来源但无机读曲目**（来源侧 `smallCategory=古典音乐会` + title「声乐」已足判 CLASSICAL） |
| snpac 南捷克 12-31 | snpac 详情【实】 | ❌ 图片节目，无文本 | **有官方来源但仅来源侧标签**（`smallCategory=古典音乐会`），title-only 不判 |
| snpac XSO 2027新年 01-01 | snpac 详情【实】 | ❌ 图片节目，无文本 | 同上（XSO 官网域 `xso.co` 本环境不可达【实】） |
| snpac 跨年之夜 12-31 / 2027新年 12-26 / 开元 01-02 | snpac 列表【实】 | ❌ 无 | **仅标题/宣传文案** |
| snpac 飞天·命运 12-20 / 铃响次元夜 12-25 / 卡农 01-09 | snpac 列表【实】 | ❌ 无（卡农为影视串烧，Non_classical 倾向，window 内但 scope=None/None） | **仅标题**；卡农 01-09 title 未含作曲证据 → None |
| mndxy 维也纳皇家交响 12-27 | mndxy detail 不可达【实】 | ❌ 无 | **仅标题/宣传文案** |
| mndxy 克莱德曼 12-23 | mndxy detail 不可达【实】 | ⚠️ 艺人=克莱德曼（CROSSOVER）+ 标题含「钢琴」→ CLASSICAL，但跨界需人工复核曲目 | **有艺人身份证据但跨界，非可自动推荐** |

> **纪律遵守**：乐团身份（南捷克爱乐/XSO/维也纳皇家）、艺人身份（克莱德曼）、新年音乐会名称
> 均**不作为 CLASSICAL 证据**；仅冻结 `classify` 的作曲/曲目/形式词判定为准。

---

## 3. 技术方案评估（只评估，不修改冻结分类规则）

### 3.1 ★ 核心发现：xmpo「俄罗斯的虹光」被伪教育上下文误压（最高价值最小修复点）

复算【实】：

```
classify(program='歌剧《鲁斯兰与柳德米拉》序曲 米哈伊尔·格林卡…',
         performers='指挥 尤里…；钢琴 阿比赛尔·捷杰耶夫…',
         title='…俄罗斯的虹光')
  => None            # 被误压
classify(…, performers='', …) => CLASSICAL   # 去掉 performer 即正确
```

**根因**：表演者「**阿比赛尔**·捷杰耶夫」（Abisal Gergiev）的音译**内嵌子串「比赛」**，命中冻结
`classify` 的 `EDUCATION_CONTEXT_WORDS`（培训/比赛/…）→ 抑制 `歌剧` 这一古典形式词 → 误判 None。

- **影响范围**：仅该场（厦门 1 场）真实古典场次被挡在 CLASSICAL/推荐之外。无其他受影响场次。
- **最小修法（供 Owner 决策，不在本轮实施）**：
  1. 记忆点最稳妥：在冻结 `classify` 的 education-context 判断上，改为**仅在 program/title 文本
     中计入教育词（排除 performers 音译人名）**，或对「阿比赛尔」这类艺术家名做白名单豁免；
  2. 或把 education 扫描限定于 title/program，不把 performers 拼进 education 判定文本。
- **价值**：一改即恢复 1 个真实 CLASSICAL 真实场次（且窗口内 12-25）为 `is_recommendable`。
- **边界**：属**冻结分类器**逻辑，须 Owner Review 后决定；本轮**不改**。

### 3.2 snpac 官方详情接口：可复用但当前无文本曲目

- `getProgramById.xhtml`（表单 `programId=<id>`）稳定返回逐节目 JSON、含 `programInfo`/
  `showContent`/`smallCategory`/`category` 等【实】。是**稳定、官方、结构化、可追溯到具体场次**
  的详情接口 —— 技术上可复用进 adapter（比现有 source_url 更贴近逐场）。
- **但** `programInfo` 为**图片排版**、无文本曲目；`showContent` 为空【实】 → **当前不能喂文本分类链**。
- **价值**：可把 `smallCategory=古典音乐会`（来源侧标签）作为**旁证/线索**带进 Evidence Claim
  （P2 层，而非作为 freeze classify 输入），但按纪律不作为 CLASSICAL 判定证据。是否引入
  OCR 提取图片节目 → **需新基础设施（OCR），超出「不新增基建」边界**，本轮仅记录为备选。

### 3.3 是否需独立证据提取 / 新数据结构

- **不强需**：现有 P1–P6 架构已能承载「来源侧标签→P2 Claim→P3 Assessment」路径（与
  ownership_claim 同型）。**不新建 P7、不新增表结构**。
- 仅在接入 OCR 时需新增「图片节目」字段（届时再评估），本轮不引入。

---

## 4. 重庆下一步来源调查（轻量只读）

- **重庆文旅委演出许可公示**（`whlyw.cq.gov.cn`）：本轮复查 **HTTP 200，周更至 2026-12-08 批次**【实】——
  仍是重庆**唯一稳定/官方/结构化/周更**出口，但**只给日期区间、无开始钟点**，属「项目获批」而非「可售排期」。
- **施光南大剧院（sgndjy.com）**：本轮**仍旧 403**（nginx WAF/地域）【实】；是否对大陆 IP 开放待另行复核。
- 重庆交响乐团/市歌剧院（同一单位）、重庆大剧院（保利代管）、国泰艺术中心：排期均走**微信公众号**，
  无稳定公开 HTTP 逐场站 —— 结构上无真实具体场次接口。
- **结论**：与上一轮 `CHONGQING_SOURCE_SURVEY.md` 一致 —— 重庆**维持暂缓/观望**，无新增基建。
  可行动的增量上限 = 参照 `gd_whly_approval` 做**文旅委审批预警（项目线索层）**，但不足以支撑
  推荐 Event 主干。本轮**不开发 Adapter、不启用城市、不改变推荐范围**。

---

## 5. 建议的下一个阶段优先级

| 优先级 | 项 | 价值 | 前置 |
|---|---|---|---|
| **P0（最高）** | xmpo 俄罗斯的虹光：修冻结 `classify` 的「阿比赛尔→比赛」伪教育上下文误压 | 恢复 1 个真实窗内 CLASSICAL | **Owner 决策**（属冻结分类器） |
| P1 | snpac 窗口滑动增量：美声的魅力 01-16 已入窗 → 可作为下一次**正式 pointer switch** 的候选 | +1 窗内 INCLUDED（CLASSICAL+VERIFIED+INCLUDED） | Owner 授权 pointer switch |
| P2 | 厦门 live 反爬窗口观察：待恢复后 real-run 复核 xmpo 后续页（分页）与 mndxy detail | 暴露更多窗内场次 | 反爬窗口恢复 |
| P3 | snpac `getProgramById` 详情可复用：把 `smallCategory=古典音乐会` 作为 P2 旁证 Claim | 提高证据链条完整性 | 后续证据工程（非本轮） |
| P4 | 重庆 / 施光南（若对大陆 IP 开放）复评 | 触发储备地图重启条件①再评估 | 待大陆 IP 可达性核实 |

---

## 6. 验收对照（本任务完成标准）

- ✅ **明确哪些真实场次能通过官方证据得到可靠分类**：
  - 只有 **xmpo 俄罗斯的虹光**载有真实曲目文本（格林卡+歌剧序曲），但被**冻结分类器误压**（find上，非解析问题）→ 已精确定位根因与最小修法（§3.1）。
  - snpac 两类档案（新年音乐会系列、美声）有来源侧 `smallCategory=古典音乐会` 标签但**无机器可读曲目文本**（详情为图片）→ 强标须 OCR（超本轮边界）。
  - 克莱德曼跨界、维也纳皇家 title-only → 分类为 NEEDS_REVIEW / None，诚实记录。
- ✅ **厦门来源是否恢复**：**未恢复**（xmpo 403 / mndxy 连接强关），如实 BLOCKED、不循环、不当作空集。
- ✅ **下一步最值得投入的技术工作**：修 `classify` 伪教育上下文误压（P0，价值最高、改动最小、范围唯一），
  以及 snpac 窗口滑动解锁的 1 条窗内 INCLUDED 候选（P1）。
- ⚠️ **本报告不执行正式 pointer switch、不修改 Frozen Core / 分类规则 / 正式 M4 数据**。

---

## 7. Git / 提交 / 文件清单

- 本报告=独立文档提交（`docs/reports/XIAN_XIAMEN_ROUND2_DEEPENING_20261217.md`）+ `docs/README.md` 索引更新。
- **无业务代码改动**；Core / adapter / classify / fixtures / 正式数据**零改动**。
- 本轮 live 探针数据置于本地 scratch 目录（不进 Git）。
- 提交后将推送 GitHub master；最终 commit / push 状态见提交说明。

## 8. 测试与回归基线

- 全量 pytest 基线：**2078 passed / 3 skipped / 3 failed**（杭州阶段已记录；3 failed 为既有
  `test_v18_*` GBK 子进程解码环境问题，非本次；3 skipped 为 symlink 权限环境限制）。
- 本轮**零代码改动** → 无新增测试；回归以「未改动任何源文件」为据。
