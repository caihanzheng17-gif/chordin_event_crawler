# M6 — 北京、上海数据来源盘点报告

- 日期：2026-11-23
- 性质：**只读盘点**。未修改/新增任何代码、测试、配置、数据；未执行真实网络采集；未改变 Runtime；未触碰 Event Schema / Frozen Core / 推荐逻辑 / 冻结接口；未启动 API/App/S15；未使用 SHA-256/哈希/文件指纹。
- 结论文本：全部以仓库代码、测试、历史交付材料与最新 Runtime 交付为直接证据；无证据处显式标「待核实」，不推测。

---

## 1. 北京、上海来源现状表

依据（可直接核实来源）：`sources/*.py`、`scripts/run_*.py`、`scripts/*_smoke.py`、`chordin_event_crawler/tests/*`、`fixtures/*`、最新发布交付 `m4_s5_s1_root_sIVxcE/M4_S3_RUNS/20261122-200653-154955/m4_s3_manifest.json` 与该交付 `current_run.json` 指针、`BJ_SH_S4~S14` 系列报告、内存记录。

**Runtime 口径**：「已进入正式 Runtime」= 其 REAL_RUNTIME NDJSON 出现在当前主推荐链发布交付的 `manifest.inputs` 中（当前交付 = `20261122-200653-154955`，7 输入全 `REAL_RUNTIME`）。Adapters/fixtures/smoke/offline-only harness **不算**已接入。

### 1.1 北京

| 来源 | Adapter & 测试 | 可运行 harness | 真实运行产物 | 当前主链输入 | 现状分类 | 关键证据 / 备注 |
|---|---|---|---|---|---|---|
| **北京音乐厅 BMH** | ✅ `beijing_music_hall.py` + `test_beijing_music_hall_adapter.py` + `test_phase2_beijing_music_hall_e2e.py` + 3 fixtures | ✅ `run_beijing_music_hall.py` | ✅ `.beijing_music_hall_run_20261122/`（7 obs，3 VERIFIED+CLASSICAL+recommendable，带真实票价） | ✅ **在链**（3 INCLUDED） | **可直接接入（已接入）** | 唯一非深圳可推荐北京源；`source_url` 恒空、title-only classify 别名盲区（已知，非阻断） |
| **国家大剧院 NCPA** | ✅ `ncpa.py` + `test_ncpa_adapter.py`/`test_ncpa_calendar.py` + 3 fixtures | ⚠️ `run_ncpa_offline.py`（**offline-only，无网络路径**） | ❌ | ❌ | **需要重新评估** | 有 campus 过滤前处理（歌剧院/戏剧场/音乐厅/小剧场 vs 台湖/艺术中心）；真实数据可达性未实证 |
| **北京旅游网** | ✅ `beijing_tourism.py` + `test_beijing_tourism.py` + xlsx fixtures | ❌ 仅 `beijing_tourism_smoke.py` | ❌ | ❌ | **暂缓** | 字段最全（program/performers/source_url）；无票价、周台账粒度（周产出小）、需多文章分页 harness |
| **CNSO 国交** | ✅ `cnso.py` + `test_cnso_adapter.py` | ❌ 仅 `cnso_smoke.py` | ❌ | ❌ | **暂缓** | Programme Discovery；近期新闻流多回顾 → 实测 live 0 节目（非 bug） |
| **CPO 爱乐** | ✅ `cpo.py` + `test_cpo.py` | ❌ 仅 `cpo_smoke.py` | ❌ | ❌ | **暂缓** | 乐季节目 Discovery；无价格/票态 |

### 1.2 上海

| 来源 | Adapter & 测试 | 可运行 harness | 真实运行产物 | 当前主链输入 | 现状分类 | 关键证据 / 备注 |
|---|---|---|---|---|---|---|
| **上海音乐厅 SMH** | ✅ `shanghai_music_hall.py` + `test_shanghai_music_hall_adapter.py` + `test_bj_sh_s1_run_shanghai_music_hall.py` + 4 fixtures | ✅ `run_shanghai_music_hall.py`（**含 real 模式**，`id_walk(fetch=None)→真实HTTP`） | ✅ `.smh_real_run_20261122/`（12 obs，4 recommendable，窗内 2 INCLUDED） | ✅ **在链**（2 INCLUDED） | **可直接接入（已接入）** | 真实票价+ON_SALE；⚠️ `--start 660` 覆盖完整性未证实（S8-B 遗留） |
| **SSO 上海交响** | ✅ `sso.py` + `test_sso_adapter.py` + `test_bj_sh_s2_run_sso_offline.py` + fixtures | ✅ `run_sso_offline.py`（**offline-only，adapter 的 4 个网络 fetch 从不被调用**） | ❌ | ❌ | **需要修复** | 数据完整度最高（programId+date+price+ticket，fixture 21756 已证 VERIFIED+CLASSICAL+SOLD_OUT+¥80–580）；补 real 模式即可（镜像 SMH） |
| **LeYou 乐游（meet-in-shanghai）** | ✅ `leyou_shanghai.py` + adapter/detail/lifecycle/r2/e2e 多测试 | ✅ `run_leyou_shanghai.py` | ✅ `.m4_s3_s3_leyou_run_20261117/`（330 obs） | ✅ **在链**（但 0 可推荐） | **需要修复** | 真实运行 330 条全 NEEDS_CHECK（date 仅 31/330、time 0、program/performers 0）→ **数据质量阻塞**，非运行问题 |
| **KAJIMOTO** | ✅ `kajimoto.py` + `test_kajimoto_adapter.py` | ❌ 仅 `kajimoto_smoke.py` | ❌ | ❌ | **暂缓** | 中国区 promoter；历史记录 .com.cn 服务器不可达（BLOCKED） |
| **SHOAC 东方艺术中心** | ✅ `shoac.py` + `test_shoac_adapter.py` + 4 fixtures | ❌ 仅 `shoac_smoke.py` | ❌ | ❌ | **暂缓** | 无 run harness；无音乐元数据，标题-only 分类不可靠（芭蕾→CLASSICAL 误分、新年音乐会→None 漏判）；city=上海市 需 harness 归一 |
| **Anticket** | ✅ `anticket.py` + `test_anticket_adapter.py` + fixtures | ❌ 仅 `anticket_smoke.py` | ❌ | ❌ | **暂缓** | 可解析 program 元数据（加分）；多场馆 appkey 配置复杂、DISCOVERY=PARTIAL |

---

## 2. 当前主要覆盖缺口

依据：当前主链交付 `20261122-200653-154955` 的 `status_counts={'OUTSIDE_WINDOW':23,'INCLUDED':16}`、`counts.observations=429 / events_projected=401 / recommendable_rows=39`，及 S9-B/S10 已核验的 by-city INCLUDED 分布（北京 3 / 深圳 11 / 上海 2）。

1. **北京面极窄**：链内北京仅 1 源（北京音乐厅）3 条 INCLUDED，且全部 `source_url=""`（无来源/购票跳转）。NCPA、北京旅游网、CNSO、CPO 全部未入链。
2. **上海可推荐来源少**：链内上海仅 SMH（2 INCLUDED）真实可推荐；LeYou 已在链但真实 0；SSO/SHOAC/Anticket 未入链。
3. **LeYou 真实产出为 0**：`meet-in-shanghai` 作为输入但不贡献任何 INCLUDED 行——源端缺 date/time/program，属数据质量硬缺口（非运行动作可解）。
4. **跨来源重复/同场能力在北京/上海未得到真实覆盖**：当前跨源候选仅存在于深圳内部（szso↔szyyt）；北京/上海真实同源集上尚无实证（S6-0 §4）。
5. **来源/购票可行动字段在北京端缺失**：北京 INCLUDED 全无 `source_url`；上海 SMH 有 `source_url` 但票价区间是否含购票落地页未再核（M5-S1 层面已有落地页区分要求，非本轮范围）。

---

## 3. 来源优先级排序及理由

| 优先级 | 来源 | 理由（基于证据） |
|---|---|---|
| 1（已接入） | 北京音乐厅 | 真实 3 可推荐 + 真实票价 + 场馆级干净 + 已在链。无待办（除可选 source_url 补齐/classify 别名批次）。 |
| 2（已接入） | 上海音乐厅 | 真实 2 可推荐 + 真实票价 + ON_SALE + 已在链。遗留 `--start 660` 覆盖完整性「待核实」。 |
| **3（下一接入）** | **SSO 上海交响** | 非链内来源中**数据完整度最高**（program+date+price+ticket 全可达，fixture 已证可推荐）；已有 harness+adapter 网络函数，补 real 模式成本最低（镜像 SMH 已验证范式）；与 SMH 同城可铺真实跨源样本。 |
| 4 | NCPA 国家大剧院 | 北京最大场馆、北京面缺口最大的下一候选；但 harness **offline-only、无网络路径**，真实数据可达性未实证，需先补真实模式并验证真实产量「待核实」。 |
| 5 | 北京旅游网 | 字段最全（program/performers/url）但无票价、周台账小产出、多文章分页成本；价值/成本低于 SSO/NCPA。 |
| 6 | LeYou | 已在链但真实 0；提升需数据质量/bridge 改造专项（缺 date/program），非一次真实运行动作。 |
| 7 | SHOAC / Anticket / CNSO / CPO / KAJIMOTO | 缺 run harness（仅 smoke）或源端不可达/分类不可靠；暂缓。 |

**理由小结**：已接入的 BMH/SMH 是当前唯一已证真实可推荐的北/上来源。要扩大覆盖，最高性价比的下一步是给**数据最完整、成本最低**的 SSO 补 real 模式接入，其次是补北京面（NCPA 需先验证真实可达性）。

---

## 4. 建议下一步优先推进的一个来源

**SSO（上海交响乐团）**。

理由（对照第 3 节，逐条可证）：
1. **数据完整度在非链来源中最高**：adapter 已实现 `fetch_discovery/fetch_detail/fetch_price/fetch_schedule`（`_post` 网络路径，sso.py:304-337）与 `discover/build_events/parse_*` 纯函数；fixture（programId + startTime + venue + price + schedule）已实证能产出 `VERIFIED + CLASSICAL + SOLD_OUT + ¥80–580` 的可推荐事件（S7/BJ-SH-S2 测试用例）。
2. **接入成本在非链来源中最低**：已有 `run_sso_offline.py`（三态收尾 + audit_log + sqlite_store.rebuild 全链完整），缺的只是「real 模式」——补法可完全镜像 `run_shanghai_music_hall.py` 已验证成功的 real 模式（不带 `--offline` 即走真实 HTTP，S8-B/S9-B 已实证可行）。对比 NCPA（offline-only、无网络路径）与北京旅游网（需另写多文章分页 harness），SSO 是唯一「代码缺口最小、下游范式已证」的来源。
3. **价值补齐上海面且开启真实跨源**：SMH 单点之外，SSO 加入后可形成上海双源（SMH+SSO 同城），为后续真实跨来源同场识别（candidate_index/dedup）提供新的真实样本——这正是当前缺口 §2.4 缺失的能力。
4. 北京面仍有 BMH 兜底，且 NCPA 需先证明真实可达（风险更高）；按「价值/成本/确定性」SSO 最优。

---

## 5. 该来源的最小实施范围与验收标准（SSO）

### 5.1 最小实施范围（新增式，参照 SMH real 模式既有范式）

- **唯一改动的文件**：`scripts/run_sso_offline.py`（运行入口，非 Frozen Core / 非 Event Schema / 非推荐链；SMH real 模式同属此类入口改动，已证非越界）。
- **改动内容**：给该 harness 增加一个 **real 模式开关**（不带开关时保持离线/不回退；带开关时调用 `sources.sso` 的 4 个既有网络函数 `fetch_discovery → fetch_detail/fetch_price/fetch_schedule` 逐 program 组装 → `discover`/`build_events` → 既有三态收尾 `audit_log.start/append_event/finish` + `sqlite_store.rebuild`），产出隔离目录 REAL_RUNTIME NDJSON + SQLite。
- **不做**：不改 Event Schema / Frozen Core / 推荐链 / dedup / identity / 其他来源；不新建抽象层；不引入网络之外的采集开关副作用；不改 `sources/sso.py` 冻结 adapter（real 模式只调用其既有函数）。

### 5.2 验收标准（可判定的客观阈值）

1. **真实运行成功**：`offline=False` 模式跑通，exit 0；`audit_log` replay `complete`、`corrupted_lines=0`；SQLite `PRAGMA integrity_check=ok`。
2. **真实可推荐产出**：隔离目录中至少存在 ≥1 条 `VERIFIED AND music_scope=CLASSICAL AND is_recommendable=1` 的事件，且落在推荐窗口 `[today, today+30]` 内（用冻结 `recommendation_filter.classify` 判定，参考 S8-B §6）。
3. **字段完整**：产物含 event_date / start_time / city=上海 / venue / venue_hall / program / performers / ticket_price / ticket_status / source_url 中非空字段符合 SSO 真实数据（不臆造；programId 对齐）。
4. **入链消费**：将该 SSO NDJSON 作为真实输入并入一次主推荐重建/发布（镜像 S9-B 的 `publish()` 接缝 + 隔离根），新交付 CSV 中出现来自 SSO、city=上海 的 INCLUDED 行，且 `run_id_conflicts={}`、无 `(source,event_id)` 重复。
5. **不回归**：全量测试基线保持既有通过/跳过数不变；离线模式行为不变；BMH/SMH/深圳既有 INCLUDED 无丢失（对比 S10 §5 的稳定性方法）。

> 若真实运行后 SSO 真实可推荐为 0（可能因源端字段/窗口变化），则如实记录为**需要重新评估**而非强行接入——验收阈值不因目标而放宽。

---

## 附：证据不足 / 待核实项（不推测）

1. **NCPA 真实可达性**：harness offline-only、无网络路径，真实月度「古典可推荐」产量与在窗条数未实证。
2. **北京旅游网真实在窗产量**：1291 行/周为台账总量，真实「今天~+30 窗内 CLASSICAL」条数未在隔离环境复测。
3. **SMH `--start 660` 覆盖完整性**：可能漏 id<660 事件，逐 id 访问范围未持久化（S8-B 遗留）。
4. **SSO 真实运行**（本报告推荐项）尚未执行——所有 SSO 可推荐证据均为 fixture 级。
5. **KAJIMOTO 服务器当前可达性**：历史记录 .com.cn 不可达，现状未重新探测。

---

**结论**：北京、上海当前已各有一个真实入链来源（BMH 3 条、SMH 2 条 INCLUDED，含真实票价）。覆盖缺口在「北京面过窄、上海可推荐来源少、LeYou 真实 0、跨源能力无真实样本」四点。**下一步最优先来源 = SSO**（数据最完整、补 real 模式成本最低、下游范式已证、开启上海真实跨源）。

本报告仅只读盘点，未开始任何代码修改；完成后已停止，等待审查。
