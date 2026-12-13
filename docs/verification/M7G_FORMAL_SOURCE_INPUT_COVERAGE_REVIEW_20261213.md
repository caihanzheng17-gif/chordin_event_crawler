# M7-G 第一阶段：正式来源输入覆盖核对（只读）

- 日期：2026-12-13
- 性质：**只读调查与证据整理**。不实施任何代码/数据变更，不运行正式 M4，不生成新 delivery，不切换指针，不提交/推送 Git，不更新 Notion。
- 正式基准：`M4_S3_RUNS/20261213-090118-704470/`（当前 `current_run` 指向 `20261213-090118-704470`）。
- 所有数字均重新从实际文件（manifest / inputs/ / CSV / 源码 / 交付报告）读取，非引用历史总结。

> 证据标注约定：**【实】**＝从当前正式文件/实际运行结果直接读出；**【报告】**＝从既有交付/验收/审计报告引用；**【码】**＝从源码能力推断（未真实触发）；**【推】**＝合理推断无直接证据。

---

## 一、当前正式 19 个输入清单（A 项）

从 `current_run.json` → `20261213-090118-704470` → `m4_s3_manifest.json` 逐条读取。19 个输入文件 → **16 个不同来源 slug**（部分来源多文件：szyyt×3、北京音乐厅×2）。机构建 `counts` 与输入事件总数一致（obs=953）。

| # | 来源 slug | 输入文件名 | run_id | 事件数 | 城市 | evidence | 较上一正式(12-10)是否变化 |
|---|---|---|---|---|---|---|---|
| 1 | NCPA | NCPA-4825e694….ndjson | 4825e694 | 70 | 北京 | REAL_RUNTIME | 否（沿用） |
| 2 | SHOAC | SHOAC-d1aefda7….ndjson | d1aefda7 | 75 | 上海 | REAL_RUNTIME | 否 |
| 3 | 北京音乐厅 | _____-c165c5a8….ndjson | c165c5a8 | 9 | 北京 | REAL_RUNTIME | 否 |
| 4 | 北京音乐厅 | _____-f8893688….ndjson | f8893688 | 7 | 北京 | REAL_RUNTIME | 否 |
| 5 | 上海音乐厅 | _____-ca042fbc….ndjson | ca042fbc | 12 | 上海 | REAL_RUNTIME | 否 |
| 6 | cnso | cnso-7a21c6ed….ndjson | 7a21c6ed | 17 | 北京 | REAL_RUNTIME | 否 |
| 7 | gso | gso-a97cb474….ndjson | a97cb474 | 25 | 广州 | REAL_RUNTIME | 否 |
| 8 | hkaf | hkaf-9095b8ed….ndjson | 9095b8ed | 92 | 香港 | REAL_RUNTIME | 否 |
| 9 | hkphil | hkphil-ca3857f9….ndjson | ca3857f9 | 56 | 香港 | REAL_RUNTIME | 否 |
| 10 | lcsd | lcsd-27308bc3….ndjson | 27308bc3 | 14 | 香港 | REAL_RUNTIME | 否 |
| 11 | meet-in-shanghai | meet-in-shanghai-841f4d26….ndjson | 841f4d26 | 344 | 上海(+23空) | REAL_RUNTIME | 否 |
| 12 | szbo | szbo-6a33e1cb….ndjson | 6a33e1cb | 9 | 深圳 | REAL_RUNTIME | 否 |
| 13 | szso | szso-d8e546d8….ndjson | d8e546d8 | 13 | 深圳 | REAL_RUNTIME | 否 |
| 14 | szyyt | szyyt-8aec2ec8….ndjson | 8aec2ec8 | 28 | 深圳 | REAL_RUNTIME | 否 |
| 15 | szyyt | szyyt-e52edf8d….ndjson | e52edf8d | 30 | 深圳 | REAL_RUNTIME | 否 |
| 16 | szyyt | szyyt-fee84db6….ndjson | fee84db6 | 28 | 深圳 | REAL_RUNTIME | 否 |
| 17 | tjyy8 | tjyy8-ee2a2536….ndjson | ee2a2536 | 43 | 天津 | REAL_RUNTIME | 否 |
| 18 | xinghai | xinghai-7e3595dc….ndjson | 7e3595dc | 38 | 广州 | REAL_RUNTIME | 否 |
| 19 | anticket | anticket-c8123a41….ndjson | c8123a41 | 43 | 上海37+苏州6 | REAL_RUNTIME | **是**（新 c8123a41 换旧 e5cde98b） |

**一致性确认**【实】：19 文件事件总数 953 = manifest `counts.observations=953`；CSV recommendable 224 = manifest `recommendable_rows=224`；CSV per-status {OWS 160 / INCLUDED 63 / NEEDS_REVIEW 1} = manifest。16 个来源 label 在 CSV 中均有 ≥1 可推荐行，无来源为空。

**较上一正式交付的变化**：仅 anticket（M7-E 新捕获 `c8123a41`，43 事件，上海 37 + 苏州 6）替换旧 `e5cde98b`（11-27，5 事件）；其余 18 个文件及其 run_id 完全沿用未变。

---

## 二、已实现/真实验证来源 与 正式输入 对照（B、C 项）

**来源实现全集**＝`chordins_core/sources/*.py`（22 个模块；`registry/probes/related_sources/ownership_claim` 为库函数非来源，实测不计入）。

### 2.1 已在当前正式输入的 16 来源

来源 slug 均已「已实现 + 已真实运行验证 + 已产生 Event + 已在 M4 输入 + 已在当前正式 delivery + 已在当前指针」：

`NCPA`、`SHOAC`、`北京音乐厅`、`上海音乐厅`、`cnso`、`gso`、`hkaf`、`hkphil`、`lcsd`、`meet-in-shanghai`（乐游）、`szbo`、`szso`、`szyyt`、`tjyy8`、`xinghai`、`anticket`。

### 2.2 已实现但【未进入】当前正式输入的模块（及停在哪一层）

以下模块在 `chordins_core/sources/` 存在，但**从未出现在任何 M4_S3_RUNS manifest 输入**（比对 10 个历史+当前 delivery 的 manifest 全量核实，无 cpo/kajimoto/njsjy/gzdjy/szdjy/sso/verbier/beijing_tourism/wu/gd_whly_approval 作为输入出现）【实】：

| 模块 | 来源 | 城市 | 已实现 | 已真实运行 | 产生具体 Event | M4 输入 | 停在哪一层 | 证据 |
|---|---|---|---|---|---|---|---|---|
| `cpo.py` | CPO 中国爱乐 | 北京 | ✅ | ✅ | ⚠️ 仅 season 线索 | ❌ | 线索→无逐场页，14 全 NEEDS_CHECK | 【报告】M7_BEIJING_ENSEMBLE_PROMOTER_COVERAGE_REVIEW / M7_ALL_SOURCE_LIFECYCLE |
| `kajimoto.py` | KAJIMOTO | 沪/京/港 | ✅ | ✅(ok_zero) | ❌ 无未来中国场 | ❌ | 稀疏 honest ok_zero | 【报告】SOURCE_IMPLEMENTATION_ROADMAP §4 / SOURCE_TRUST_MATRIX |
| `njsjy.py` | 江苏大剧院 | 南京 | ✅ | ✅ | ✅(37 项) | ❌ | **0 可推荐行**（无 start_time→恒 NEEDS_CHECK） | 【报告】SOURCE_TRUST_MATRIX R1-B |
| `gzdjy.py` | 广州大剧院 | 广州 | ✅ | ✅(ok_zero) | ❌ 目录近空 0 事件 | ❌ | 真实 ok_zero；(提取锚点/票态两项未决) | 【报告】M7_CITY_SOURCE_COVERAGE_INCREMENTAL_REVIEW |
| `szdjy.py` | 深圳爱乐 | 深圳 | ✅ | ✅(ok_zero) | ❌ | ❌ | 列表近空 ok_zero | 【报告】LIFECYCLE_AUDIT §0 D 类 |
| `sso.py` | 上海交响 | 上海 | ✅ | ✅(1125 锁死) | ⚠️ 门禁 | ❌ | price None/1125；情形B可达但未入链 | 【报告】SOURCE_TRUST_MATRIX / M6 |
| `verbier_festival.py` | Verbier 深 | 深圳·音乐节 | ✅ | ✅(27 场) | ✅(27 场) | ❌ | 英文→恒 NEEDS_CHECK，0 可推荐 | 【报告】LIFECYCLE_AUDIT / M7_WU_B2 |
| `beijing_tourism.py` | 北京旅游网 | 北京 | ✅ | ✅(周台账) | ❌(台账非 Event) | ❌ | weekly ledger 安全网，非 on-sale 主源 | 【报告】SOURCE_TRUST_MATRIX |
| `wu_promotion.py`/`wu_project_lead.py` | Wu 吴氏 | 全国 | ✅ | ✅ | ⚠️ 巡演线条 | ❌ | **Project Lead 线索层，非 Event/M4 来源** | 【报告】P6 / M7_WU_NATIONAL / LIFECYCLE_AUDIT D 类 |
| `gd_whly_approval.py` | 广东文旅审批 | 穗/深/佛/珠/中 | ✅ | ✅(11 候选) | ❌ **Candidate 非 Event** | ❌ | 审批候选层，绝不进推荐 | 【报告】M7_GD_WHLY_APPROVAL / LIFECYCLE_AUDIT |

### 2.3 关键专项：TJYY8（B1）

- **已实现**：✅ `sources/tjyy8.py` + `scripts/run_tjyy8.py` + 18 测试 + 真实 fixture。【报告】R1_E
- **已真实运行验证**：✅ `--real` 采集 **43 场逐场**，CLASSICAL+VERIFIED=7 可推荐；ticket 仅映射实测「正在售票」→ON_SALE，未知恒 UNKNOWN；music_scope 由 frozen 分类器权威（裸「…音乐会」→NEEDS_CHECK 不强行 CLASSICAL）。【报告】R1_E / R1_F_A
- **是否进入当前 19 个正式输入**：**是** — `tjyy8-ee2a2536….ndjson`（43 事件，天津），且**自 2026-12-09 起一直进入正式 M4 delivery**（最早 `20261209-225954-000948`，R1-T1 正式发布）。【实】manifest 全量核对
- **当前正式交付中**：CSV tjyy8 recommendable=7（OUTSIDE_WINDOW 4 / INCLUDED 3）。【实】
- **结论**：TJYY8 **已在正式交付**，是正式来源之一；**不是缺口**。
- **文档不一致**：`SOURCE_TRUST_MATRIX.md` R1-E 登记仍写 tjyy8「**未进入任何正式交付 input、未发布**」——与当前正式交付事实（已在 12-09 起 5 次交付、含当前）**矛盾**，属**过期描述**（该条写于 R1-T1 正式发布前）。【实 vs 报告】

### 2.4 关键专项：HK Phil（B2）

- **已实现**：✅ `sources/hkphil.py` + `scripts/run_hkphil.py` + 17 测试 + 真实简体/英文版 fixture。【报告】R2
- **官方来源实现与真实运行**：✅ 官方简体 `/sc/concert` SSR；真实采集 **56 场**，CLASSICAL+VERIFIED=**42**、recommendable。【报告】R2 §0
- **`ca3857f9` 对应 56 条 post-gate events**：**核实一致**【实】当前正式输入 `hkphil-ca3857f9….ndjson` = 56 事件（全香港）；其中 scopes {CLASSICAL 42, MIXED 4, None 10}、status {VERIFIED 46, NEEDS_CHECK 10} → **CLASSICAL+VERIFIED=42、recommendable=42**。与 R2 报告完全吻合。
- **当前正式交付是否包含**：**是** — hkphil CSV 42 可推荐（INCLUDED 5 / OWS 37）。【实】
- **候选构建 vs 正式输入的差异**：无实质差异——HK Phil 已于 R2/R4（12-10）经 `20261210-111400`/`20261210-133949` 交付并入正式链，当前 12-13 供应的即其正式输入。**HK Phil 是正式 ACTIVE 来源，非候选未交付。**
- **Notion「正式运行来源」描述是否准确**：**准确**（HK Phil/HKAF/LCSD 均 ACTIVE 且正式入链）——`SOURCE_TRUST_MATRIX` §1b 口径与当前正式状态一致（除所引「最新正式 delivery=12-10-145414」现已落后于 M7-F 的 12-13-090118）。【实 vs 报告】
- 补充：`hkphil` 42 可推荐为当前 **16 源中最高单源可推荐量**，说明其增量价值高、已被正确激活。

---

## 三、Notion / 来源状态文档 与 正式输入的差异（C 项）— 待修正/待确认项

| 项 | Notion/状态文档表述 | 当前正式实际 | 类型 | 处置 |
|---|---|---|---|---|
| TJYY8 | 「未进入正式交付 input、未发布」 | **已在 12-09 起 5 次正式交付，含当前** | **过期/需修正** | 更新 SOURCE_TRUST_MATRIX R1-E 登记为「已正式交付」 |
| 最新正式 delivery | 「20261210-145414-247553」 | **20261213-090118-704470**（M7-F） | **过期** | 更新引用 |
| HK Phil | 「ACTIVE，正式入链」 | 一致 | 准确 | 无需改 |
| NJSJY/GZDJY/KAJIMOTO/SZDJY/SSO/Verbier/Wu/gd_whly | D/候选/观察/ok_zero | 一致（均未入正式） | 准确 | 无需改 |
| 北京音乐厅 source_url | P1 空（API-only） | **本核查触达**：`_____` 文件 source_url 状态**未复核** | **待确认**（本核查未逐行核 source_url，建议后续专项复核后再更新） | 不臆断 |

> 说明：本报告**未修改任何 Notion 页面或状态文档**（只读）。上述差异仅作记录供 Owner 决定是否同步修正文档。

---

## 四、有实际增量价值的正式输入缺口（D 项）

按「有未来具体场次 + 能补现有来源覆盖 + 非重复」逐条：

### 4.1 高价值但外部阻塞：CPO
- **未来具体场次**：✅ 2026-27 乐季官方明确含 `2027-01-17 名剧笛中笛（国家大剧院音乐厅）`；该场**官方已公布、当前 Runtime 未见、正式交付未见**【报告】。
- **是否补现有未覆盖**：**是** —— 1-17 及后续部分场次为 CPO 独有（NCPA/CN SO 无同场）。
- **非重复**：12-12/12-20 与 NCPA 重复，不计新增；1-17 属独有增量。
- **阻塞**：CPO 2026-27 **尚无逐场 art_1701 页**（季节卡无钟点）→ 14 线索全部 NEEDS_CHECK（0 可推荐）。逐场页发布后这些线索升级 VERIFIED+recommendable 的开关。
- **判断**：**值得纳入下一阶段考察**（CPO 乐季日程接入 Runtime + 1-17 增量验证），但**依赖源端发布逐场页（外部条件）**。属 A 类生命周期源，非「当前立即可入正式输入」。

### 4.2 中价值，写法受限：NJSJY（江苏大剧院，南京）
- 有 15 场真实发现 + 37 项目离线证据；但**发现层无逐场 start_time**（该时间在麦座白标/签名 HostChannel API，任务明确不逆向）→ **0 可推荐**（恒 NEEDS_CHECK）。
- 唯一推荐前置＝出现**非逆向可读的逐场时间源**（需 Owner 另立项）。
- 判断：**有发现层价值但当前不满足推荐前置**；保持「发现层/项目线索」，**不纳入正式 M4 输入**。

### 4.3 GZDJY（广州大剧院，CITY_TZ 已含广州、读路径已通）
- Adapter/Runtime 已建，**唯一阻塞**＝实时目录近空（real=ok_zero 0 事件）+ 提取锚点错位 + per-scene 票态恒空（可看不可购）。
- **只要一次非空真实采样 + 两个已知小修**，即是最快产出广州有效推荐的路径（P0 记录）。
- 判断：**值得下一阶段投入**（复采+修锚点），但需**真实目录非空**外部条件 + Owner 审批；本阶段不升级为正式输入。

### 4.4 无增量（维持观察/不投入）
- **KAJIMOTO / SZDJY**：ok_zero / 列表近空，无未来中国场——维持低频观察，不扩大来源范围。
- **Verbier**：27 场官方但**英文→恒 NEEDS_CHECK**（0 可推荐）；且与 szyyt 潜在跨源，非独立推荐来源——保持观察，不纳入正式输入。
- **SSO**：1125 门禁锁死（price None / 票态 1125）；情形 B 部分可达但未入链——维持观察。
- **beijing_tourism**：动态周台账安全网，非 on-sale 主源，不纳正式输入。
- **Wu（wu_promotion/wu_project_lead）**：**Project Lead 线索层**，非 Event/M4 来源（P6-C 已证 2 候选 0 正式），**绝不误算为 Event 来源**。
- **gd_whly_approval**：审批 Candidate 非 Event，绝不进推荐。

---

## 五、工程边界遵守确认

1. 全程只读——未修改任何代码/配置/测试/报告/Notion。✅
2. 未运行正式 M4、未生成新 delivery、未改 `current_run.json`（仍 `20261213-090118-704470`）。✅
3. 未提交/推送 Git、未清理工作区文件。✅
4. 未改 Frozen Core/Event V1.1/M4 推荐逻辑/城市配置。✅
5. 未重复执行 P1–P6/M7-F 已验收内容；仅做覆盖对照。✅
6. **未把 Project Lead 线索当 Event**；**未把 ok_zero/source-empty/候选误判为实现失败**；**未擅自升级候选源为正式源**。✅
7. 已区分「真实 ok_zero vs 访问失败 vs 未执行」（K AJIMOTO/SZDJY/GZDJY 为真实 ok_zero；SSO 为 1125 门禁；Verbier 为英文 NEEDS_CHECK）。✅

---

## 六、M7-G 总结

### 事实（确认）
1. 当前正式 19 输入 = 16 来源，多数多来源沿用、仅 anticket 为新捕获替换。
2. **TJYY8、HK Phil 均已在当前正式交付**（非缺口）；HK Phil 42 可推荐为最高单源，价值已被正确激活。
3. 已实现但未入正式输入的模块 = CPO/KAJIMOTO/NJSJY/GZDJY/SZDJY/SSO/Verbier/beijing_tourism/Wu/gd_whly，且各停在不同层次（见 §2.2），**均非「已就绪却漏配」**。
4. 全 10 个 M4 delivery 的输入来源集合恒定（16 源），从无 cpo/kajimoto/…作为正式输入。

### 判断（推断）
- 被 task 假设为「可能缺失」的 TJYY8/HK Phil **实际已入正式** —— 需修正 `SOURCE_TRUST_MATRIX` 的 tjyy8 过期登记。
- 真正「已实现且具未来增量价值但未入正式」的只有 **CPO**（外部阻塞：逐场页未发布）与 **GZDJY**（外部阻塞：目录近空）；**NJSJY** 价值在发现层但受推荐前置限制。

### 建议（下一步）
1. **P2（有条件）**：CPO 乐季日程接入 Runtime，以 2027-01-17 独有场次作增量验证——待 CPO 发布逐场页后触发。
2. **P1（有条件）**：GZDJY 实时目录非空时段复采 + 提取锚点修复 + per-scene 票态评估，作为广州有效推荐最快路径（需 Owner 授权）。
3. **文档修正（低风险）**：`SOURCE_TRUST_MATRIX` tjyy8 登记改为「已正式交付」、最新 delivery 引用更新到 `20261213-090118-704470`（由 Owner 决定执行方）。
4. **不投入/维持观察**：KAJIMOTO / SZDJY / SSO / Verbier / beijing_tourism / Wu / gd_whly（理由见 §4.4）。
5. **不擅自升级候选源为正式源**——所有输入变更须另行 Owner 授权。

---

## 七、停止条件

报告完成，已停止。未进入来源接入 / M4 正式交付 / 指针切换 / Notion 同步 / Git 推送阶段。等待 Owner Review。
