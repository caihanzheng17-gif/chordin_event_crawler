# M6 — 北京、上海核心城市数据质量与推荐覆盖度评估（只读）

- 日期：2026-11-23
- 性质：**只读审查**。未修改任何代码/配置/测试/fixtures/数据库/正式 Runtime/current_run；未发起任何新网络请求；未重跑采集。基于正式交付 `20261122-200653-154955`、各来源真实运行（BMH/SMH/乐游/NCPA 隔离）、来源清单报告。
- 数据来源：正式交付 CSV/manifest + 各隔离 real-run SQLite（BMH、SMH、乐游、NCPA）+ 输入 NDJSON + 既有清单报告交叉核对。

---

## 0. 当前正式交付 `20261122-200653-154955` 概览

- `local_today=2026-11-22`，window 30 天 → [2026-11-22, 2026-12-22]。
- 重建：7 runs / 429 观测 / 401 事件 / **39 recommendable**；`status_counts: {INCLUDED:16, OUTSIDE_WINDOW:23}`；`on_sale_subset_count:7`。
- 推荐 CSV 39 行全部 `VERIFIED ∧ CLASSICAL ∧ recommendable=1`（分类器只放行 VERIFIED+CLASSICAL；NEEDS_CHECK 不泄入推荐）。

**注意**：正式交付与 NCPA 隔离数据为两套、不得相加 —— 下分两节。

---

## 1. 城市覆盖

### 1.1 正式交付（已接入 Runtime）

| 城市 | 原始观测 | 最终事件 | VERIFIED | CLASSICAL | recommendable | INCLUDED | OUTSIDE_WINDOW |
|---|---|---|---|---|---|---|---|
| 深圳 | 80（szyyt 58+szso 13+szbo 9） | ~72 | 32 | 32 | **32** | **11** | 21 |
| 北京 | 7（仅北京音乐厅） | 7 | 3 | 3 | **3** | **3** | 0 |
| 上海 | 342（乐游 330 + 上海音乐厅 12） | ~344* | 14 | ~8** | **4** | **2** | 2 |
| 合计 | 429 | 401 | — | — | 39 | 16 | 23 |

\* 乐游 330 条为 DISCOVERY 层全 NEEDS_CHECK，**0 条可推荐**；上海 recommendable 4 条全来自上海音乐厅。\*\* 乐游 344 事件中 music_scope 与 VERIFIED 未并入正式推荐。

**要点**：
- **北京面极窄**：正式推荐仅 3 条（北京音乐厅），且全部 `source_url=""`。NCPA 未入链。
- **上海可推荐少**：仅上海音乐厅 4 条（2 INCLUDED）；乐游 330 条在链但真实 0；SSO/SHOAC/Anticket 未入链。

### 1.2 NCPA 首次隔离真实运行（**隔离数据，非正式产出，不可相加**）

- 目录 `.m6_ncpa_real_run_20261123_212322`（RUN_ID=4825e694，replay complete/corrupt0/integrity ok）。
- 北京：raw 70 → events 68；VERIFIED **30**、CLASSICAL **30**、recommendable **29**。
- **29 条 recommendable 全部落在正式交付 30 天窗口 [11-22..12-22] 内（0 条窗外）** → 若正式接入，全部具备 INCLUDED 条件。
- Caveat：NCPA 70/70 `ticket_status=UNKNOWN`、`ticket_price=None`（按 M6 授权未调 wticket），与 BMH/SMH 的 ON_SALE+真实票价相比，票务字段为弱项。

---

## 2. 来源贡献（正式交付 + real-run 实证）

| 来源 | 城市 | raw | recommendable | INCLUDED | ON_SALE | 主要缺失字段 | 备注 |
|---|---|---|---|---|---|---|---|
| szyyt | 深圳 | 58 | 24 | 6 | 0 | performers 偶缺(1/24) | 字段最全；ticket 全 UNKNOWN |
| szso | 深圳 | 13 | 6 | 3 | 0 | **venue_hall 6/6、ticket_price 6/6** | ticket 全 UNKNOWN |
| szbo | 深圳 | 9 | 2 | 2 | **2** | 无 | 质量最佳（真实票价+ON_SALE+完整） |
| 上海音乐厅 | 上海 | 12 | 4 | 2 | **2** | **performers 4/4** | 真实票价+ON_SALE |
| 北京音乐厅 | 北京 | 7 | 3 | 3 | **3** | **source_url 3/3、program 3/3、performers 3/3、venue_hall 3/3** | 真实票价+ON_SALE |
| 乐游上海 | 上海 | 330 | **0** | 0 | 0 | date/time/program/performers 大面积缺失 | DISCOVERY-only，数据质量阻塞 |
| NCPA（隔离） | 北京 | 70 | 29（隔离口径） | 0（未入链） | 0 | ticket_price/status、program 全 None | 真实 29 可推荐、量最大；票务弱 |

**重复/重叠**：
- **跨来源同场重复展示（真问题）**：深圳 `szso ↔ szyyt` 的**海之交响（11-27）**与**布鲁克纳的浪漫（12-11）**，同一演出两源各出 1 行，且**都 INCLUDED**（event_id 不同，`d53fc68a/da601218`、`f517d741/7919650a`）。→ 用户端同一演出重复展示 2 条。
- 源内多场次（上海音乐厅 12-31 新年音乐会 19:00/22:30、szso 拉赫林 I/II/III）为**合法不同场次**（不同 event_time），非重复。
- 跨城市同名（张楚晗“无声之声”北京 11-22 与深圳 11-29）city+date 不同，属巡演非重复。

**字段质量问题**：
- szso、乐游无 venue_hall；BMH 无 program/performers/source_url（BMH source_url 恒空为源端/信任规则所致，非伪）。
- 全部非 szbo/SMH/BMH 来源 ticket=UNKNOWN（不为 UNKNOWN 伪造成 ON_SALE，处理正确）。

---

## 3. 推荐质量

- **分类准确性**：推荐输出只含 VERIFIED+CLASSICAL（39/39），NEEDS_CHECK/None 一律不泄入，诚实。NCPA 隔离中 40 条非纯古典/歌剧/舞剧/戏曲类为 NEEDS_CHECK，未误标 CLASSICAL ✓。
- **缺曲目/演奏者诚实降级**：BMH（无 program/performers）仍作 recommendable 但因字段缺失降级展示；乐游 330 条因字段缺失全降级为 NEEDS_CHECK 不推荐 ✓。
- **票务 UNKNOWN 处理**：INCLUDED 16 中 7 条 ON_SALE（szbo2/BMH3/SMH2）、9 条 UNKNOWN 显示“票务未知”，未伪造可售 ✓。
- **时间窗口**：INCLUDED 全部落在 [11-22..12-22]；OUTSIDE_WINDOW（11-06..2027-07-09）正确标记不参与当期 ✓；NCPA 29 全在窗内。
- **场馆**：深圳/BMH 建议输出含 venue_hall；szso/BMH 暂无 hall 字段（源端限制，非误报）。
- **跨来源同场重复展示存在**（见 §2 海之交响/布鲁克纳），为当前推荐输出的**明确正确性缺口**。
- **明显不符产品定位的演出**：当前 39 推荐全为古典音乐会/歌剧/独奏，未见非古典混入；舞剧/话剧已正确留在 NEEDS_CHECK。

---

## 4. 当前缺口（按证据分类）

| 缺口 | 证据 | 类别 |
|---|---|---|
| 北京面过窄：仅 BMH 3 条 INCLUDED，且 source_url 全空 | 交付 CSV；M6 清单 §2.4 | 来源覆盖不足 + 适配器未提取（BMH source_url 源端不供，非缺陷） |
| 上海可推荐来源少：仅 SMH 2 INCLUDED；乐游真实 0 | 交付 CSV；乐游 run 330 全 NEEDS_CHECK | 来源覆盖不足 + 数据源不提供字段（乐游） |
| 跨来源同场重复展示（海之交响/布鲁克纳各 2 行 INCLUDED） | 交付 CSV event_id 对 | 推荐逻辑问题（无合并/去重展示） |
| NCPA 29 条已证可推荐但未入链（隔离） | M6 NCPA run | 来源覆盖不足（接入未做）+ 票务字段弱（未调 wticket，授权限制非缺陷） |
| SSO 真实不可推荐（schedule 1125 busy→0 VERIFIED/rec） | M6_SSO_REAL_RUN_REPORT | 数据源端临时不可用（非代码缺陷）；DEFER 记录 |
| LeYou date/time/program/performers 大面积缺失→0 可推荐 | 乐游 run | 数据源不提供字段（DISCOVERY-only） |
| 乐游、szso 无 venue_hall；BMH 无 program/performers | 交付 CSV | 适配器未提取（BMH 源端不供） |
| 上海音乐厅 performers 缺失 | 交付 CSV | 适配器/源端未提供 |

暂无法验证：上海音乐厅 `--start 660` 覆盖完整性（既有 S8-B 遗留）；NCPA 票务字段真实值（未调 wticket）。

---

## 5. 是否达到进入 M7 API/App 阶段的条件

**尚未达到。** 理由（均有数据证据）：
1. **北京面过窄**：正式推荐仅 3 条（BMH），source_url 全空，无跳转能力；作为核心城市不清净、价值低。
2. **上海可推荐过少**：仅 2 条 INCLUDED（SMH）；乐游 330 条 0 可推荐；SSO 真实不可用。
3. **跨来源重复展示**未解决：海之交响/布鲁克纳在 INCLUDED 中重复 2 行，产品正确性缺口。
4. 票务 UNKNOWN 占比偏高（16 INCLUDED 中 9 条“票务未知”），与“可购票”类 App 场景相悖。

当前唯一“够看”城市是深圳（32 rec/11 INCLUDED），不含在本次北/上核心城市评估目标内。进入 M7 前需至少补齐北京/上海覆盖与重复展示两项之一。

---

## 6. 下一项最小且有实际价值的工作

**推荐：正式接入 NCPA（国家大剧院）作为北京第二来源。**
- 为什么是它：NCPA 是本次唯一**已实证真实可达、真实产量最高（隔离 29 条可推荐、全在窗内）**的未入链来源；北京面缺口（3 条）是当前最弱项；`run_ncpa_real.py` harness 已存在（M6 刚验证），接入链路与 SMH 的 `publish()` 接缝一致，成本集中于「正式发布一次 + 校验」。
- 价值：北京 recommendable 3 → ~32，覆盖量提升一个量级，且带来国家大剧院标志性演出（歌剧/交响/钢琴系列）。
- 最小范围：将 `.m6_ncpa_real_run_20261123_212322` 的 NDJSON 作为真实输入并入一次主链重建/发布（镜像 S9-B `publish()` 接缝 + 隔离根），验收 `run_id_conflicts={}`、无 `(source,event_id)` 重复、北京 INCLUDED 显著增加。**不做** wticket 扩展（票务弱项记为已知限制，与 BMH/SMH 的 ON_SALE 并存不冲突）。

**附（建议同步/后续，非本次主推）**：跨来源同场去重展示（对 INCLUDED 中 szso↔szyyt 海之交响/布鲁克纳做合并或同场提示）是当前推荐输出的正确性小修，可借助已存在的 M5-S2-S1 same-event hint 落地，价值高、成本低。

---

## 7. 边界声明

本次为只读评估：未改任何文件、未发网络请求、未重跑采集、未改正式交付/current_run/Frozen/Event Schema/推荐逻辑/Renderer。已完成并停止，等待审查。
