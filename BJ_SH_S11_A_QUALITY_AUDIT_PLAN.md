# BJ-SH-S11-A — 主推荐链运行质量与推荐结果只读审计方案（设计）

- 日期：2026-11-22
- 阶段：**仅制定方案**（S11-A）。**不执行实际审计**、不修改除方案文档外的任何文件、不启动 S11-B。
- 审计基线（S10 PASS 实际产物）：
  - delivery_id：`20261122-200653-154955`
  - local_today：`2026-11-22`
  - 输入来源：7 个 REAL_RUNTIME（szyyt×2/szso/meet-in-shanghai/szbo/北京音乐厅/上海音乐厅）
  - INCLUDED：16（北京 3 / 深圳 11 / 上海 2）
  - Recommendable：39（CLASSICAL=39, VERIFIED=39）

---

## 1. 审计目标与范围

只读评估最新主推荐链的（a）数据完整性、（b）古典适配性、（c）推荐资格、（d）来源质量四个方面。审计**只读、基于现有持久产物**（归档 CSV + manifest + 指针 + 既有输入 NDJSON/SQLite），复用现有数据与查询入口，不新增推荐/审计框架、不改代码。

**范围边界**：仅审计 `20261122-200653-154955` 交付及为其提供输入的 7 个来源数据。审计对象是**推荐结果正确性**与**来源数据质量**，不含发布一致性（S10 已 PASS，不重测）与采集网络行为（S8 已覆盖）。

---

## 2. 数据来源和读取入口

| 数据 | 路径 / 入口 |
|---|---|
| 当前交付 CSV | `m4_s5_s1_root_sIVxcE/M4_S3_RUNS/20261122-200653-154955/m4_s3_recommendations.csv`（39 行推荐行） |
| 当前 manifest | 同目录 `m4_s3_manifest.json`（inputs/counts/status_counts） |
| 发布指针 | `m4_s5_s1_root_sIVxcE/M4_S3_CURRENT/current_run.json` |
| 消费入口 | `scripts/read_m4_s3_current.py --root m4_s5_s1_root_sIVxcE`（现有只读入口，返回 status/delivery/counts；用于交叉核对） |
| 输入 NDJSON 拷贝 | 交付 `inputs/`（7 份源头拷贝，只读） |
| 源 SQLite（若需） | `.smh_real_run_20261122/shanghai_music_hall.sqlite` 等（只读；用于节目/票价实证） |
| 已知限制记录 | 本文档 §6 + 历次 recon/审计（szso 无票价/URL、BMH source_url 空、LeYou 0 可推荐等） |

**统计口径**：所有数字以实际读取 CSV/展示为准，不以预期代替实测。总推荐行 = CSV 39；INCLUDED = 16。

---

## 3. 具体检查项目

### 3.1 数据完整性
| # | 检查 | 落地方式（现有数据可验证） | 已知限制标注 |
|---|---|---|---|
| D1 | 39 行六字段（event_date/event_time/city/venue/event_name）+ music_scope/data_status 是否缺 | 对 CSV 逐字段 `非空` 计数 | 实测 0 缺 |
| D2 | ticket_price / ticket_status 缺失与异常 | 对 CSV 计数缺值；缺失需定位到 source | **已知：szso 6 条 price 缺 = 源端无票价（真实源限制）；szyyt/szso 30 条 ticket_status=UNKNOWN = 源端无售票状态** |
| D3 | source_url 有效性 & 来源对应 | 逐 source 统计 URL 有/无；抽查 INCLUDE 行的 URL 与 event_id/source 对应关系 | **已知：北京音乐厅 3 条 source_url 为空（V1.2/BJH 设计：不伪造 URL）；szso 有 URL 但为无票详情页** |
| D4 | 票价格式异常（如 `¥0`、负值、空区间、中文混入） | 对非空 ticket_price 做格式/区间扫描 | — |

### 3.2 古典音乐适配性
| # | 检查 | 落地方式 | 备注 |
|---|---|---|---|
| C1 | 39 行中是否混入 NON_CLASSICAL/MIXED 却仍被列为 recommendable | 交叉 `music_scope` vs `is_recommendable vs data_status` | 实测 39 全 CLASSICAL+VERIFIED（结构保证 rec），检查意在证伪 |
| C2 | 流行钢琴 / 通俗 / 跨界是否被误标 CLASSICAL 而入选 | 对 INCLUDED 16 条逐一读 event_name+program（NDJSON/CSV `program` 列）做人工/规则抽检 | 不因单一关键词定论：须结合 program/演出说明 |
| C3 | 是否存在偏 CLASSICAL 却被保守降级（MIXED/NEEDS_CHECK）导致未召回 | 读 OUTSIDE 之外的未推荐行 + SMH/BMH 非推荐行 scope | S8-C 已观察到 SMH 3 场钢琴独奏置 MIXED（边界，非缺陷），如实记录不放大 |

### 3.3 推荐资格
| # | 检查 | 落地方式 |
|---|---|---|
| R1 | INCLUDED 16 条是否全部满足 `VERIFIED AND CLASSICAL AND rec=1 AND 窗内` | 对 CSV 逐行断言；窗 `[2026-11-22, 2026-12-22]` 闭区间 |
| R2 | 是否存在「应排除却入选」：ticket_status 异常不可售、无票、program 为空仍推荐 | 对 INCLUDED 行检查 ticket_status/program/票价可用性 |
| R3 | 是否存在「符合条件却被排除」：VERIFIED+CLASSICAL+rec=1+窗内 却非 INCLUDED | 全 39 行 +（如需）39 之外非推荐行的资格反查 |
| R4 | OUTSIDE_WINDOW=23 是否全部 `窗外`（非误排） | 对 23 条断言 event_date 不在窗内 |

### 3.4 来源质量
| # | 检查 | 落地方式 |
|---|---|---|
| S1 | 7 来源各自可推荐行数 / INCLUDED 数 / 字段完整度 | 按 source 分组统计（见表 §5） |
| S2 | 各来源已知限制是否如实呈现（不虚标） | 对照历史 recon：该源没票价/没URL/没状态 是否体现在 CSV |
| S3 | 区分「真实数据缺失」与「采集能力不足」 | szso 无票价=真实源限制；SMH `--start 660` 覆盖未证实=采集边界（S8-B/S8-C 已记录，仅复述不新增） |

### 3.5 推荐漏选检查（本方案最小补充）

> 唯一补充目标：在既有检查（尤其 R3）之上，把**三个数据集合**显式分开核对，回答「是否有符合推荐资格、却未进入 INCLUDED 的演出」，且要求**排除必有可追溯原因**、错误排除/异常遗漏可被发现。不扩大检索面、不新增读取入口。

**三集合在既有 CSV 中的显式划分**（`recommendation_status` 与 `is_recommendable` 即天然分界，无需新数据）：

| 集合 | 定义（读自 `m4_s3_recommendations.csv`） | 本交付实测口径 |
|---|---|---|
| **A. 推荐候选** | 全部 `is_recommendable==1` 的可推荐行 | 39（全 `1`） |
| **B. 最终 INCLUDED** | `recommendation_status=='INCLUDED'` | 16 |
| **C. 被排除及其原因** | `recommendation_status!='INCLUDED'` 的非 INCLUDED 行 + 其 `review_reason` | 23（全 OUTSIDE_WINDOW；本交付非 INCLUDED 行为 `review_reason` 为空——其排除原因即 `recommendation_status` 本身 + 窗口边界断言，须如实记录，不强求补 reason） |

对 A/B/C 三集合的补漏核对（落地方式=现有数据可验证，均为**只读断言**）：

| # | 检查 | 落地方式 | 无法验证时 |
|---|---|---|---|
| M1 | C 集合（非 INCLUDED）逐行确认排除原因可追溯 | 按 `recommendation_status` 分组（OUTSIDE_WINDOW/NEEDS_REVIEW/CROSSOVER_REVIEW），读窗口/艺人命中证据做断言；`review_reason` 仅是本交付的辅助列，非唯一依据 | 标记 `无法验证`，不推测 |
| M2 | 是否存在符合推荐资格（`is_recommendable==1` 且窗内且非跨界暂缓）却未进入 B 的演出 | 对 39 行交叉 `recommendation_status` vs 窗口 `[2026-11-22, 2026-12-22]` 闭区间；窗内却非 INCLUDED 的 → 列为疑似漏选，逐条给 event_id 与依据 | 依据不足时明确 `无法验证` |
| M3 | 排除是否错误 / 是否异常遗漏 | 对 M2 疑似漏选行反查原始证据（INCLUDED 同类行作对照：同资格同源为何入选），判定 `错误排除` / `异常遗漏` / `合理排除` | 无法取证则标 `无法验证`，不臆断 |
| M4 | 跨来源补漏旁证（可选，仅交叉核对） | 对疑似漏选 event 用源 SQLite / `inputs/` NDJSON 核对 event_date/program/ticket 是否与 CSV 一致（只读）；区别于 R3 的同一批资格反查，M4 重点放在「漏选而非误排」 | NDJSON 未知 reason（Phase1 已知限制）→ 该项按 `incomplete` 如实标记 |

**边界（不扩大原范围）**：本补充**不**把「39 行之外未入候选的非推荐行」（`is_recommendable!=1`）纳入补漏对象——那属于 §3.2/C3 的召回保守观察与 §6 已知限制，已由既有检查覆盖；本补充只针对「已是推荐候选却未 INCLUDED」的漏选。同样**不**新增读取入口，全部复用 §2 的 CSV/manifest/SQLite/`read_m4_s3_current.py`。

---

## 4. 统计口径

- **总推荐行**（recommendable_rows）：`manifest.counts.recommendable_rows` == CSV 行数 == 39。
- **INCLUDED**：`manifest.status_counts.INCLUDED` == CSV `recommendation_status=='INCLUDED'` 计数 == 16。
- **字段完整度**：`(非空 + 有效 行数) / 该 source 总行数`。
- **来源构成**：`Counter(source)` 于 CSV（可推荐）/于 INCLUDED。
- **三集合（§3.5）**：候选=39（全 `is_recommendable==1`）；INCLUDED=`recommendation_status=='INCLUDED'`==16；被排除=39−16=23（本交付全 `OUTSIDE_WINDOW`）。三者派生自同一 CSV，`候选 ⊇ INCLUDED`，候选与 INCLUDED 之差即为补漏核查对象。
- **达标线**：审计报告须逐项给出实测数字 + 判定（达标 / 已知限制 / 异常），异常须给出具体 event_id 与失败场景；凡数据不足以证明的判断标记 `无法验证`，不得推测。

---

## 5. PASS / PASS_WITH_CONCERNS / FAIL 判定标准

**PASS**：四项检查全部达标（字段基本完整；INCLUDED 16 全满足资格；无错误准入；无错排窗外；来源差异全部可归因于**已确认的真实来源限制**，无新异常）；§3.5 补漏显示：候选(39)−INCLUDED(16) 的全部非 INCLUDED 行均有可追溯排除依据，**无遗漏**（M1-M4 全无未知漏选）。

**PASS_WITH_CONCERNS**：主体正确，但存在以下**非阻断、已记录**的观察，需如实列出、不自行修复：
- 已知限制的外化（szso 无票价/UNKNOWN、BMH 无 source_url、LeYou 0 可推荐、SMH 覆盖未证实、SMH 3 场钢琴独奏 MIXED 边界）。
- 标题/节目虽偏古典、被保守置 MIXED/NEEDS_CHECK 而至未最大化召回（不误入、仅召回保守）。
- 国乐（古筝）等 classifier 词表盲区 → None/NEEDS_CHECK（S8-C 已见）。
- §3.5 中因数据不足而**无法验证**但**不构成错误**的补漏项（如实标记，不臆断；不以「无法证明有漏选」反向声称「确定无漏选」）。

**FAIL**：出现**实际错误**——如 INCLUDED 含非 rec1/非窗内/非 CLASSICAL；错排窗外；重复 (source,event_id)；字段格式/数值异常且非已知源限制；来源虚标（声称有实无）；§3.5 确认存在「符合推荐资格却未 INCLUDED」且排除原因不可追溯 / 属错误排除 / 异常遗漏。

判定以**实测**为准；若出现 FAIL 类问题，任何情况下**只记录不修复**，报告并交 ChatGPT 定。

---

## 6. 已知限制（必须在审计中如实呈现，不得重复包装为新问题）

1. **szso（深圳交响乐团）**：无票价、无购票 URL→6 条 ticket_price 缺、ticket_status=UNKNOWN（真实源限制，recon 已确认）。
2. **szyyt（深圳音乐厅）**：ticket_status=UNKNOWN（24 条）——源端无售票状态暴露；price 有。
3. **北京音乐厅（BMH）**：source_url 为空（3 条）——设计上空 URL（不伪造来源），但 ON_SALE+票价真实。
4. **meet-in-shanghai（LeYou）**：实际 0 可推荐（真实结论，V1.2/LeYou DISCOVERY-only）。
5. **SMH**：`--start 660` 完整目录覆盖未证实（可能漏 id<660）；3 场钢琴独奏被保守置 MIXED；12-27 国乐为 classifier 盲区。
6. **12-31 两场 SMH**：窗内为 OUTSIDE_WINDOW（设计行为，非缺陷）。

以上均为**预先已确认的源限制/设计行为**，审计只做「如实反映」，不作为 FAIL 依据，不重复渲染成新问题。

---

## 7. 执行步骤（S11-B 实际执行时按此）

> 本阶段仅设计；以下步骤供获授权执行 S11-B 时使用。

1. **读取基线**：读 pointer + manifest，确认 delivery_id 仍为 `20261122-200653-154955`、INCLUDED=16、recommendable=39（与 §2 入口）。
2. **D 数据完整性**：对 39 行逐字段计数缺失；对 6 条无票价定位 source；对 16 INCLUDED 抽验 source_url 对应。
3. **C 古典适配性**：对 16 INCLUDED 逐一读 name+program，判定 CLASSICAL 实据；列出含流行/跨界/国乐等边界项并给出依据。
4. **R 推荐资格**：对 16 INCLUDED 断言 rec1+窗内；对 23 OUTSIDE 断言窗外；反查是否遗漏符合条件的行。
5. **M 推荐漏选（§3.5）**：把 39 行按 `recommendation_status` 划为候选/INCLUDED/被排除三集合；对候选−INCLUDED 的全部非 INCLUDED 行逐条核对其排除原因（M1）、有无窗内漏选（M2）、排除是否正确（M3）、必要时以源 SQLite/NDJSON 交叉旁证（M4）；证据不足一律标 `无法验证`。
6. **S 来源质量**：按 source 组表（可推荐/INCLUDED/字段完整度/已知限制），区分真实缺失 vs 采集能力。
7. **对照 §5 判定**，产出 `BJ_SH_S11_B_QUALITY_AUDIT_REPORT.md`（报告名/序号待授权确认），逐项实测。
8. 全程只读；发现异常只记录；完稿即停。

---

## 8. 明确禁止操作（本阶段与后续执行均适用）

- ❌ 不修改生产数据、不重建 SQLite、不再次发布、不改指针。
- ❌ 不修改 Frozen Core / Event Schema / dedup / identity / recommendation_filter / validate / classify。
- ❌ 不访问网络、不重新采集、不处理 SMH `--start 660` 覆盖问题。
- ❌ 不开发新的推荐系统 / 审计框架 / 新增查询接口。
- ❌ 不把已知限制（§6）包装成新问题，不扩大审计范围、不增加防御层。
- ❌ 本阶段不执行任何实际审计（等待授权 S11-B）。
- ❌ 不清理、不覆盖历史交付与产物。

---

## 9. 停止条件

本阶段（S11-A）仅交付方案 `BJ_SH_S11_A_QUALITY_AUDIT_PLAN.md`，即完成并停止。不得启动 S11-B 执行审计；等待 ChatGPT 审阅 + 用户授权后再进入执行阶段。
