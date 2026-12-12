# P6-C 实现报告：Project–Event 证据驱动关联

- 日期：2026-12-12
- 基线：P6-A `dd457d0`（已推送）+ P6-B `cb65d72`（已提交未推送），当前 master HEAD
- 范围：P6 最后一个阶段 C1（候选关联）/ C2（正式关联与 Ownership 校验）/ C3（接入编排）。**不推送 GitHub，不启动额外架构阶段。**

---

## 一、总览

在 P6-A/B 之上完成最终链路：

```
P5 Discovery -> P6 编排 -> P1 Project Lead -> P2 Claim -> P3 Assessment
             -> 现有 Event Pipeline 确认的具体 Event
             -> P6-C 候选识别（C1）-> P4 归属 Claim 校验（C2）-> 正式 Link（C3）
```

**新增** `chordins_core/pipeline/discovery_project_link.py`（P6-C 编排器）。**不新增数据库**（复用 P1 project 自有库承载 candidate_links + evidence 库承载 project_event_links，均由 P4 `ProjectEventLinkStore` 管理）；**不重复建设 P4**；不重实现 P2/P3/P4 业务规则；不写 Event / M4 / Frozen Core / 正式数据 / current_run。

## 二、C1：候选关联

- 用真实 P1 项目（key / group / window / city_maturity，读 `project_leads.current` JSON）与真实 Event（`EventRef` 信封：event_ref / city / date_iso / artists）做候选匹配。
- 匹配信号（只作候选，**永不自动升级**）：同城、日期落窗口内、艺术家与项目 group 名称片段重叠。任一命中 → P4 `add_candidate`（POSSIBLE）写入 project 自有库 candidate_links。
- 明确边界：城市确认场次（STOP_CONFIRMED）≠ 项目归属；仅凭城市/艺术家/标题/日期相似建立的是**候选**，不是正式关联（P4 §四、§五）。

## 三、C2：正式关联与 Ownership Claim 校验

- 对候选，在 P2 中查找语义精确的归属 Claim：谓词=`project_ownership`，`subject_uri==event_ref`，`object_json==project_key`。
- 逐条经 **P4 `validate_ownership_claim`** 校验（Claim 存在 / 未撤回 / 未被 CORRECTS/SUPERSEDES 替代 / 谓词语义正确 / 主体一致性），通过才经 **P4 `ensure_formal`** 建立正式 `CONFIRMED` Link。
- **P6 不新增、不伪造、不自动生成归属 Claim**：归属证据必须已存在于证据层（来源明确陈述）；缺失 → 仅保留候选，不建正式。

## 四、C3：接入 P6 编排

- `ProjectEventLinker` 以可注入模块复用 P4 `ProjectEventLinkStore`；`match_candidates`（C1）+ `link_event_to_project` / `link_candidates`（C2）+ 候选/正式计数。
- 幂等：P4 `add_candidate` / `ensure_formal` 均幂等（正式键 `(project_key, event_ref, evidence_claim_id)`），重复运行不重复 Link。

---

## 五、真实业务验证（真实 P1 项目 × 真实 Event Pipeline 事件）

真实数据：27 个真实 wu Project Lead（真实窗口/城市/URL，经 `discover_project_feed`）+ 85 个真实 Event（hkphil 83 + tjyy8 2，真实 event_ref / 城市 / 日期）。

### C1：真实候选数量 2（正式 0）——诚实结果

```
candidates: 2 | projects: 27 | events: 85
CAND wu:Kirill Gerstein@2026-09-16 | tjyy8:10767:96217 | city-only clue (candidate only)
CAND wu:Kirill Gerstein@2026-09-16 | tjyy8:10791:96493 | city-only clue (candidate only)
```

真实匹配只命中 2 条"**城市级线索**"候选：Gerstein 项目的天津=STOP_CONFIRMED，与真实 tjyy8 同日（12-11）天津事件同城；但事件日期落其窗口（09-16..09-27）之外 → 诚实降为 weak "city-only clue" 候选，**不**因同城建立正式。说明现有真实 fixture 中没有"同城+窗口+艺术家"三重吻合的事件，故真实候选少 —— 这正是 P6-C 保守语义的正确体现（不因相似就升正式）。**候选与正式严格分离：candidate=2, formal=0。**

### C2：有效归属 Claim -> 正式 Link（幂等）

对真实 Gerstein 项目 + 真实 hkphil event_ref，提供一条**语义精确的归属 Claim**（subject=event_ref，object=project_key，谓词=project_ownership，来源身份 starhai + 真实官方 URL + 独立证据），经 P4 校验通过：

```
link_result: {'formal': 1, 'valid_claims': 1, 'invalid_claims': 0, 'no_claim': False}  formal_count=1
re-run     : {'formal': 1, 'valid_claims': 1, ...}  formal_count=1（稳定，不重复）
formal row : project=wu:Kirill Gerstein@2026-09-16, event=swire-...#2026-12-17,
             relation=CONFIRMED, evidence_claim_id=e7bf14c8...
```

**归属证据链**：真实项目 key → 真实 event_ref → 真实来源归属 Claim → P4 校验 → 正式 CONFIRMED Link（ref_kind=event_id）。重复运行 formal_count 不变 → 幂等。

### 专项测试（8 项，真实数据 + 边界）

| 测试 | 覆盖业务验证项 |
|---|---|
| `test_c1_real_project_finds_event_candidate` | 真实项目→真实 Event 候选（§三.1） |
| `test_c2_valid_ownership_claim_creates_formal` | 有效归属→正式 Link（§三.2） |
| `test_c2_missing_ownership_candidate_only` | 缺归属→只保留候选（§三.3） |
| `test_c2_invalid_ownership_claim_rejected` | 普通谓词/主体不符→P4 拒绝 |
| `test_one_project_multiple_events` | 一项目→多 Event（§三.4） |
| `test_one_event_multiple_projects_independent` | 一 Event→多项目、各自独立有效证据（§三.5） |
| `test_idempotent_no_duplicate_links` | 重复运行不重复 Link（§三.6） |
| `test_candidate_never_auto_upgrades_isolation` | 候选绝不自动升级 + 不 import Event/M4 |

### 测试结果

```
tests/test_discovery_project_link_p6c.py   8 passed   (P6-C 专项)
tests/test_project_event_link_p4.py        13 passed  (P4 回归)
tests/test_discovery_integration_p6*.py    23 passed  (P6-A 回归)
tests/test_discovery_fact_claim_p6b.py     8 passed   (P6-B 回归)
全量：1971 passed, 3 skipped   (基线 1963 + P6-C 8 项)
```

## 六、修改文件

| 文件 | 说明 | 关键位置 |
|---|---|---|
| `chordins_core/pipeline/discovery_project_link.py`（**新增**） | P6-C 编排器 | `ProjectEventLinker`：`match_candidates`（C1）/ `link_event_to_project`、`link_candidates`（C2）/ `ownership_claim_ids`；`EventRef` 信封 |
| `tests/test_discovery_project_link_p6c.py`（**新增**） | 8 项专项测试 | 见 §五 |
| `docs/verification/P6C_PROJECT_EVENT_LINK_20261212.md`（**新增**） | 本报告 | — |
| `docs/README.md`（改） | 索引 | 三、新增 P6-C 条目 |

未改动：Frozen Core、P1–P5、Event Pipeline、P4 业务规则、M4、正式 DB、current_run。

## 七、Git 状态与提交

- 工作区：`discovery_project_link.py`、`test_discovery_project_link_p6c.py`、报告新增；`docs/README.md` 改；`ARCHITECTURE_IMPLEMENTATION_PLAN_20261211.md`（他人未追踪，未触碰）。
- 显式 `git add <file>`；`git diff --check` 通过。
- **未推送 GitHub**（任务要求不擅自推送）。提交 hash 见 Git 操作记录。

## 八、诚实边界与未决问题

- **正式链路的归属 Claim 供给**：现有 production Adapter 均不产出 `project_ownership` 归属 Claim（该谓词此前仅 P4 测试以 fixture 使用）。P6-C **正确地在 P2 中查找并使用既有归属 Claim**，但真实正式 Link 的多少取决于证据层是否有来源明确陈述"某场次属于某项目"。本报告以真实项目 key + 真实 event_ref + 语义精确归属 Claim 证明链路可用；**归属 Claim 的自动生产**不在本阶段范围（未来来源/主张机制）。
- **真实候选偏少**：现有真实 fixture 中无"同城+窗口+艺术家"三重吻合的 Event-Project 对，故真实候选多为城市级弱线索（诚实计数 2）。这不影响链路正确性，但真实网络的完整配对需 `--mode real` 抓取更多真实来源验证。
- **P4 幂等键**：正式 Link 以 `(project, event, evidence_claim_id)` 为键，同一关系由不同有效归属 Claim 支撑时各自独立成行（保留独立证据，符合 P4 设计）。
