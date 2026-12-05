# M7_ALL_SOURCE_LIFECYCLE_APPLICABILITY_AUDIT — 全来源生命周期适用性盘点（只读）

- 版本：v1.2（纯文字修订：统一 A/B/C/D 分类；修正历史归档表述；北京音乐厅 source_url 措辞；统一日期）
- 审计数据截止日期：2026-12-03（Asia/Shanghai；today=2026-12-03）
- v1.1 补充审计及首批文字修订日期：2026-12-04
- 报告交付日期：2026-12-04（v1.2 最新；v1/v1.1 均于前一日/当日迭代）
- 性质：**只读审计**。盘点 Chordins 当前**全部已登记来源**（按 `sources/` 目录、`run_*.py`、`SOURCE_TRUST_MATRIX.md`、历史报告、正式交付输入），确定每个来源需要哪种生命周期能力（Discovery→Concrete 成熟化 / 具体场次 UPDATED / 现有采集已足够 / 观察）。
- 目标不是让所有来源接入 Source Tracker，而是**据真实数据与历史行为**判定值得接入/开发与否。
- 边界：**零代码改动**。未创建 Probe、未改 Adapter/Tracker/测试、未动 Event 身份/推荐/M4/current_run/正式发布、未碰 Frozen Core；未为完成矩阵新增抽象。未重复已完成专项审计（CPO C-Fix2 / Wu Case E / CNSO / GSO / SZDJY / SZSO / 审批候选等），全部复用其结论并正确限定。
- 方式：来源清单以**仓库实际存在**为准（`Glob sources/*.py` 全量枚举），证据取自真实 fixture、历史报告、`._m7_source_tracker_demo/tracker.sqlite`、源码、SOURCE_TRUST_MATRIX。**未重新大规模访问网站。** 关键判断标注「已有真实证据 / 代码能力未真实触发 / 合理推测」。

**分类口径（v1.2 定稿，供全文引用；不再使用混合标签 B/C、D/B 等）**
- **A** = 需要**早期线索→具体场次**生命周期管理，且存在值得跟踪的 Discovery→Concrete **同源跨探测**演进路径。
- **B** = **有真实跨批次字段变化证据**（同一具体场次在多次采集间字段被补充/修改）。CNSO 暂列 B，注明**只有一个实证案例且无需 Tracker**。
- **C** = **同批 detail 补全**或现有 Runtime 已足够（每次全量重建即达一致，**无跨批次留存需求**），不需 Tracker。
- **D** = 证据不足 / 候选层 / 观察，不开发。
- 一条来源只给一个主分类标签；「同批 detail 补全」一律归 **C**（不因存在 UPDATED 就标 B——B 只保留给**跨批次**变化实证）。

---

## 0. 结论速览（A/B/C/D 分类）

| # | 来源（slug） | 层级/城市 | 主分类 | 理由（一句话） |
|---|---|---|---|---|
| 1 | CPO `cpo` | 北京·乐季 | **A** | 季节卡=真早期线索→逐场页，C-Fix2 已实现 `(source,event_date,venue)` 守卫成熟化（潜伏，未真实触发） |
| 2 | 上海音乐厅 `上海音乐厅` | 上海 | **C** | 具体 on-sale 日历，id-walk；字段补全=同批 detail；无跨批次变化证据 |
| 3 | Anticket `anticket` | 上海·大剧院 | **C** | 具体日历+1125-fallback；program/performers/ticket=同批 detail+sessions 补全；source_url 空（P1） |
| 4 | SHOAC `shoac` | 上海 | **C** | 具体日历；program 补全=同批 detail（latent，未真实触发）；source_url 空（P2） |
| 5 | SSO `sso` | 上海 | **C** | 具体日历；逐场票态补全=同批 detail；source_url 空（P1） |
| 6 | LeYou `meet-in-shanghai` | 上海·城市 | **C** | Discovery 为日期区间，detail bridge opt-in 补时间/票价=**同批** detail；无跨探测成熟化证据 |
| 7 | NCPA `ncpa` | 北京 | **C** | 具体日历；wticket 详情 opt-in 补全=同批 detail（adds，never withholds） |
| 8 | 北京音乐厅 `北京音乐厅` | 北京 | **C** | 具体 on-sale 日历；source_url 状态见 §2/§11.8；无早期线索；无跨批次证据 |
| 9 | 北京旅游网 `beijingtourism` | 北京·台账 | **C** | weekly ledger 安全网，ledger 级 URL（P3），MISSING 识别脆弱（轮换链接）；非 on-sale 主源；无跨批次字段证据 |
| 10 | CNSO `cnso` | 北京 | **B** | **唯一有跨批次字段变化实证**（12-18：program 从缺→有、classify/验证变）；仅 1 例且**无需 Tracker** |
| 11 | KAJIMOTO `kajimoto` | 全国(沪/京/港) | **D** | promoter schedule 稀疏，honest ok_zero；无生命周期案例；观察 |
| 12 | Wu `wu` | 全国 | **D** | 有早期公告+同文具体场次（1:N）+跨源 Verbier；**无跨探测同源成熟化证据**；观察 |
| 13 | Verbier `verbier_festival` | 深圳·音乐节 | **C** | 具体音乐节逐场节目页（27 场真实）；无早期线索面；无跨批次证据 |
| 14 | SZYYT `szyyt` | 深圳·音乐厅 | **C** | 具体日历（Discovery 面=推广位卡，非全目录）；详情补全=同批 detail |
| 15 | SZSO `szso` | 深圳·交响乐团 | **C** | 具体日历+详情；日期修复（SZSO F3）后可靠；无早期线索；无跨批次证据 |
| 16 | SZBO `szbo` | 深圳·保利 | **C** | 具体月历 Discovery COMPLETE；一session一Event；无跨批次证据 |
| 17 | SZDJY `szdjy` | 深圳·爱乐 | **D** | Discovery 乐团演出子区（PARTIAL）；当前列表近空（ok_zero）；观察 |
| 18 | 星海 `xinghai` | 广州·音乐厅 | **C** | 具体日历，ticket ON_SALE(allowBuy)；program/price 补全=同批 detail |
| 19 | GZSO `gso` | 广州·交响乐团 | **C** | 直接具体场次（URL=日期）；无早期线索面；program 刻意不落库 |
| 20 | GZDJY `gzdjy` | 广州·大剧院 | **C** | 具体 discovery 行（date+time+venue+city 全）；现目录近空（ok_zero）；已接 Tracker 探测 |
| 21 | 广东省文旅审批 `gd_whly_approval` | 广东(穗/深/佛/珠/中) | **D** | **审批 Candidate 非 Event**，绝不进推荐；成熟化不适用；观察 |
| — | 广州涉外演出审批周报 | 广州 | **未实现** | 仓库无此 Adapter/脚本（记忆里为 DEFER 预警候选，未开发）— 不在来源清单内，仅备注 |

**核心结论（v1.2 口径，单一标签）**：全仓 **21 个来源**分类——
- **A = 1**：CPO（早期线索→具体场次的同源成熟化，C-Fix2 已覆盖，唯一已证实需早期线索成熟化守卫）。
- **B = 1**：CNSO（**唯一有跨批次字段变化实证**：12-18 单一案例；**无需 Tracker**）。
- **C = 15**：其余具体场次源（字段补全=**同批 detail 一步到位**，event_id 稳定、逐次全量重建一致，**无跨批次留存需求**）——上海音乐厅/Anticket/SHOAC/SSO/LeYou/NCPA/北京音乐厅/北京旅游网/Verbier/SZYYT/SZSO/SZBO/星海/GZSO/GZDJY。
- **D = 4**：Wu / KAJIMOTO / SZDJY / gd_whly_approval（证据不足 / 候选层 / 观察）。
- 其中 **UPDATED 字段补全**=多源（同批 detail）＋CNSO（跨批次，唯一 B）；**MATURED**=仅 CPO；**MISSING 可靠识别**=无源满足（MISSING≠CANCELLED）；**CANCELLED**=全仓无证据。
- **没有任何来源需要新增 Tracker 探测器或新匹配键；没有任何来源需要跨采集保存字段变化历史。** 详见 §5/§6/§11。

---

## 1. 完整来源清单（据仓库实际存在，非仅任务名单）

来源清单由 `chordin_event_crawler/sources/*.py`（21 个适配器）+ `scripts/run_*.py` + SOURCE_TRUST_MATRIX 核对得出。`probes.py`/`related_sources.py` 是库（探测/派发库函数），非来源，不计入。

| 层级 | 城市 | 来源 | slug | run 入口 | 业务角色 |
|---|---|---|---|---|---|
| 全国 | 沪/京/穗/深/西/宁 | Wu Promotion | `wu` | `run_wu_promotion.py` | 国际艺术家巡演 promoter（Discovery/多城逐场，逐场依文章） |
| 全国 | 沪/京/港 | KAJIMOTO | `kajimoto` | `run_kajimoto.py` | 国际 promoter schedule（稀疏中国场） |
| 北京 | 北京 | NCPA | `ncpa` | `run_ncpa_offline.py` / `run_ncpa_real.py` | 国家大剧院 on-sale 日历+详情 |
| 北京 | 北京 | 北京音乐厅 | `北京音乐厅` | `run_beijing_music_hall.py` | 音乐厅 on-sale 日历 |
| 北京 | 北京 | 北京旅游网 | `beijingtourism` | `run_...`（safety net） | weekly ledger 安全网 |
| 北京 | 北京 | CPO | `cpo` | `run_cpo.py` | 中国爱乐乐季 programme Discovery（季节卡=早期线索） |
| 北京 | 北京 | CNSO | `cnso` | `run_cnso.py` | 中国交响乐团：日程卡（具体）+新闻散文（发现）双表面 |
| 上海 | 上海 | SHOAC | `shoac` | `run_shoac.py` | 东方艺术中心 on-sale 日历 |
| 上海 | 上海 | 上海音乐厅 | `上海音乐厅` | `run_shanghai_music_hall.py` | 音乐厅 on-sale 日历（id-walk） |
| 上海 | 上海 | SSO | `sso` | `run_sso_offline.py` | 上海交响 on-sale 日历 |
| 上海 | 上海 | Anticket | `anticket` | `run_anticket.py` | 上海大剧院 thvendor 共享后端 |
| 上海 | 上海·城市 | LeYou(乐游) | `meet-in-shanghai` | `run_leyou_shanghai.py` | 城市级 Discovery+opt-in detail bridge |
| 深圳 | 深圳 | SZYYT | `szyyt` | `run_szyyt.py` | 深圳音乐厅日历（卡片面） |
| 深圳 | 深圳 | SZSO | `szso` | `run_szso.py` | 深圳交响乐团日历+详情 |
| 深圳 | 深圳 | SZBO | `szbo` | `run_szbo.py` | 深圳保利剧院月历（Discovery COMPLETE） |
| 深圳 | 深圳 | SZDJY | `szdjy` | `run_szdjy.py` | 深圳爱乐乐团演出子区（PARTIAL） |
| 深圳 | 深圳·音乐节 | Verbier Festival Shenzhen | `verbier_festival` | `run_verbier_festival.py` | 音乐节逐场节目页（27 场） |
| 广州 | 广州 | 星海 | `xinghai` | `run_xinghai.py` | 星海音乐厅日历+详情+票态 |
| 广州 | 广州 | GZSO | `gso` | `run_gso.py` | 广交 season 系列页（URL=日期） |
| 广州 | 广州 | GZDJY | `gzdjy` | `run_gzdjy.py` | 广州大剧院 discovery+详情 |
| 广东 | 穗/深/佛/珠/中 | 广东省文旅审批 | `gd_whly_approval` | `run_gd_whly_approval.py` | 官方审批 Candidate（非 Event） |

> 备注：任务名单中的「广州市涉外演出审批周报」在仓库 **无对应 Adapter/脚本**（记忆 `M7 广州全国/官方来源接入`：为 DEFER 的预警候选），故**不在来源清单内**；本审计仅备注不纳入分类。

---

## 2. 逐来源生命周期能力矩阵

图例：`发现(Discovery)`=早期线索面；`Concrete`=直接可确认具体场次；`锚`=稳定身份锚（ID/URL）；`UPDATED`=跨时间详情补全证据；`MATURED`=早期线索→具体场次真实演进；`MISSING`=缺场识别可靠性；`取消`=官方取消/延期证据；`跨源`=跨来源佐证。

证据标注：**[实]**=真实数据/报告/运行；**[能]**=代码能力但未真实触发；**[推]**=合理推测无直接证据；`—`=不适用/无。

### 全国
| 维度 | Wu `wu` | KAJIMOTO `kajimoto` |
|---|---|---|
| Discovery 早期线索 | **[实]** 巡演 slider + 公告=日期区间+城市列表（Case E） | **[实]** 单 SSR schedule（稀疏中国场） |
| Concrete | **[实]** 同文逐场（12 Cellists 2 场/Gerstein 2 场/Khatia 3 场实测） | **[实]** 有中国场时建 Event；实操多 ok_zero |
| 锚 | ❌ 共享公告 URL `/en/news/{id}`（1 URL→多场）；F/P 键跨 time 变 | `kajimoto-{yyyymmdd}` 候选键；detail URL verified |
| UPDATED | **[能]** form-A→B 补 time 属键变；program 多来自正文 | program 补全（detail） |
| MATURED | ❌ **无跨探测同源成熟化证据**（公告与场次同文瞬时共存） | ❌ 无证据 |
| MISSING | **[能]** 弱；route-A discovery UNKNOWN | **[能]** 稀疏=正常缺场难辨 |
| 取消 | —（无官方取消面证据） | — |
| 跨源 | **[实]** Wu→Verbier（27 场，跨源） | —（可作 SHOAC/SSO 佐证者缺） |
| Tracker 需要 | ❌ 无需（无跨探测时序可追） | ❌ 无需 |

### 北京
| 维度 | CPO `cpo` | CNSO `cnso` | NCPA `ncpa` | 北京音乐厅 `北京音乐厅` | 北京旅游网 `beijingtourism` |
|---|---|---|---|---|---|
| Discovery 早期线索 | **[实]** 季节卡=无时间 lead（19→14 条追踪中） | **[实]** 新闻散文（日期+场馆，常无时间） | —（日历即具体） | — | ledger（周台账，粗日期） |
| Concrete | **[能]** art_1701 逐场页（2026-27 未发布） | **[实]** 日程卡 17 场（RUN 7a21c6ed） | **[实]** 日历 29 场 | **[实]** on-sale 日历 | — |
| 锚 | ✅ `(source,event_date,venue)` C-Fix2 实证唯一 | ❌ 双表面无共享锚 | ✅ 日历详情 URL/ycgp 链接 | ⚠️ id-walk；source_url 状态见 §11.8 | **[推]** ledger 级 URL（轮换） |
| UPDATED | —（逐场未发布） | **[实]** 12-18 详情补曲目→CLASSICAL/VERIFIED | **[实]** wticket 详情补全（adds） | **[实]** 详情/id | — |
| MATURED | ✅ **C-Fix2 守卫成熟化（潜伏，未真实触发）** | ❌ 非 MATURED（双面分离/字段补全） | ❌ | ❌ | ❌ |
| MISSING | **[能]** lead 成熟不再 MISSING（_matured_to） | **[能]** 弱（无逐场面可辨真下线） | **[能]** 常规 | **[能]** 常规 | ❌ 脆弱（XLSX 轮换会掉行） |
| 取消 | — | — | — | — | — |
| 跨源 | — | —（与 BMH 无重叠） | — | —（与 NCPA 无重叠） | — |
| Tracker 需要 | ✅ **已接线（探测+成熟化）** | ❌ 无需 | ❌ 无需 | ❌ 无需 | ❌ 无需（现有周台账已够） |

### 上海
| 维度 | SHOAC `shoac` | 上海音乐厅 `上海音乐厅` | SSO `sso` | Anticket `anticket` | LeYou `meet-in-shanghai` |
|---|---|---|---|---|---|
| Discovery 早期线索 | — | — | — | — | ⚠️ **[实]** Discovery 为**日期区间**（薄，类 lead） |
| Concrete | **[实]** 日历（18 事件等） | **[实]** on-sale日历，id-walk | **[实]** 日历（77 条基线） | **[实]** 日历+发现行含 time/venue/price | **[实]** 记录→candidate（经 detail 后具体） |
| 锚 | ⚠️ source_url 空（P2 文档化） | ✅ showDetails?id= verified | ⚠️ source_url 空（P1） | ⚠️ source_url 空（P1）；唯一 surce | ✅ detail URL verified |
| UPDATED | **[能]** program 补全（latent，未触发；验收通过可进真实） | **[实]** id-walk 详情 | **[实]** 1125 解除后逐场票态补全 | **[实]** 票价/状态补全（1125 fallback→UNKNOWN 如实） | **[实]** detail bridge 补时间+票价（opt-in） |
| MATURED | ❌ | ❌ | ❌ | ❌ | ❌ 无跨探测成熟化证据 |
| MISSING | **[能]** 常规 | **[能]** 常规 | **[能]** 常规 | **[能]** 常规 | **[能]** 弱 |
| 取消 | — | — | — | — | — |
| 跨源 | SPO 同场（柴科/拉赫，仅报告） | — | — | — | — |
| Tracker 需要 | ❌ 无需 | ❌ 无需 | ❌ 无需 | ❌ 无需 | ❌ 无需（detail bridge 已覆盖 UPDATED） |

### 深圳
| 维度 | SZYYT `szyyt` | SZSO `szso` | SZBO `szbo` | SZDJY `szdjy` | Verbier `verbier_festival` |
|---|---|---|---|---|---|
| Discovery 早期线索 | — | —（乐季页无单场日期） | — | — | — |
| Concrete | **[实]** 卡片日历 28 场 | **[实]** 日历+详情 | **[实]** 月历 COMPLETE，一session一Event | ⚠️ **[实]** 子区 Discovery（PARTIAL）；列表近空 ok_zero | **[实]** 逐场节目页 27 场 |
| 锚 | show_id 稳定 | 详情 URL/日期 | 日历+category | show 详情 | 节目页逐场 |
| UPDATED | **[实]** 详情补全/票态 | **[实]** F3 日期修复后可靠；详情 | **[实]** 票价/入场 body DEGRADED 守卫 | **[实]** 详情（若列表有场） | — |
| MATURED | ❌ | ❌ | ❌ | ❌ | ❌ |
| MISSING | **[能]** 面=推广位卡非全目录→MISSING 需谨慎 | **[能]** 常规 | **[能]** 常规（月历空=正常） | **[能]** 列表空=真空白（实） | **[能]** 常规 |
| 取消 | — | — | — | — | — |
| 跨源 | BBC 等跨源候选（Task G） | — | — | — | Wu/szyyt 潜在跨源（M7_WU_B2 §七） |
| Tracker 需要 | ❌ 无需 | ❌ 无需 | ❌ 无需 | ❌ 无需 | ❌ 无需 |

### 广州 / 广东
| 维度 | 星海 `xinghai` | GZSO `gso` | GZDJY `gzdjy` | 广东省文旅审批 `gd_whly_approval` |
|---|---|---|---|---|
| Discovery 早期线索 | — | ❌ 无早期线索面（系列页直接枚举具体场次） | — | ✅ **[实]** 审批候选（证号/项目/城市/日期/链接） |
| Concrete | **[实]** 日历 41 场（allowBuy 票态） | **[实]** 25 场（URL=日期） | ⚠️ discovery 行具体（date+time+venue+city 全），但现目录近空 | ❌ **不是 Event**（ApprovalCandidate，审批≠举办） |
| 锚 | programId/currentURL稳定 | ✅ `portfolio/concert-{date}/index.html`=强锚 | 详情页/ID | ✅ `approval_id`/post_id 稳定 |
| UPDATED | **[实]** program/price/票态补全 | program 刻意不落库（跨源考量） | **[实]** 详情提取修复（真实曲目/主创） | —（审批本身无逐场结构） |
| MATURED | ❌ | ❌ 无 lead 可成熟 | ❌ | ❌ 候选非 Event，成熟化不适用 |
| MISSING | **[能]** 常规 | **[能]** 常规 | **[实]** EMPTY 如实分类（非无长期价值） | **[能]** 审批过期/分页；页面移动难辨 |
| 取消 | — | — | — | — |
| 跨源 | GSO 同场佐证（买票互证） | 星海同场佐证（GSO↔星海） | — | SZYYT/SZSO/SZBO 候选关联（只读） |
| Tracker 需要 | ❌ 无需 | ❌ 无需 | ✅ **已接线（probe_gzdjy）但现 EMPTY** | ❌ 候选层不接受 Event Tracker；若做「审批→候选 alert」属新设计，非本盘点 |

---

## 3. 当前 Source Tracker 接入情况（真实现状）

- `_PROBE_REGISTRY`（`scripts/run_source_tracker.py:48-51`）= **仅 `gzdjy` + `cpo`**。
- `sources/probes.py` 仅 `probe_gzdjy` / `probe_cpo`。
- 隔离 store `._m7_source_tracker_demo/tracker.sqlite` 实测：仅 `cpo` 14 条 early-lead（0 concrete）+ `gzdjy` 1 次 EMPTY。
- **其余 19 个来源均未接线**（无 probe、无跟踪记录）。

⇒ 当前 Tracker 覆盖**真 A 源（CPO，正确）+ 一个 C 源（GZDJY，现目录近空故 EMPTY）**。**没有证据表明需要把其他来源接入 Tracker**（见 §6）。

---

## 4. A/B/C/D 分类依据（关键判断，逐一标注证据）

### A 类 —— 需早期线索生命周期管理且存在值得跟踪的 Discovery→Concrete 演进
- **CPO（唯一）**：季节卡（无 time lead）→ art_1701 逐场页（concrete），`(source,event_date,venue)` 实证唯一且对齐（两季 0 碰撞、17/17 配对），C-Fix2 已实现守卫成熟化（**潜伏**，2026-27 逐场页未发布故未真实触发）。理由：**同源、共享唯一锚、有真实两表面形态**。已覆盖，无需再开发。
- **明确不做 A**：**Wu**——有早期线索**但无跨探测同源成熟化证据**，任务规则「有早期线索≠已证明 MATURED」，故标 **D** 观察而非 A（见下 D 类）。

### B 类 —— 有真实跨批次字段变化证据（仅 CNSO）
按 v1.2 定稿，**B 只保留给「同一具体场次在多次采集间字段被补充/修改」的跨批次实证**：
- **CNSO（唯一 B）**：`2026-12-18` 一场，event_id 稳定 `2042…`；详情页 program 从缺→有，`music_scope` None→CLASSICAL、`data_status` NEEDS_CHECK→VERIFIED。**只有一个实证案例**，且**无需 Tracker**（现行 Runtime 每次取最新已正确，见 §11.3）。
- **其余源**：其 UPDATED 均为**同批 detail 补全**（见 §11.2 Anticket/星海/NCPA/LeYou 等），**不是跨批次变化**，故归 **C** 而非 B。
- **MISSING / CANCELLED 单独说明（不属于 B 的判据）**：
  - **MISSING 识别可靠性**：并非所有源都能可靠识别 MISSING。SZYYT（Discovery 面=推广位卡非全目录，M7_TASK_G）、北京旅游网（轮换 XLSX）、LeYou（Discovery 薄）、及所有 Route-A UNKNOWN 源（Wu/SSO/SHOAC 等），**「缺场」无法与「面截断/分页/临时故障/页面迁移」可靠区分**。因此**不能把任何源的 MISSING 当作可靠事件**，更不应据此接 Tracker（接入只会引入误报）。
  - **取消/延期（CANCELLED）**：全仓**无任何官方取消面证据**（源码/报告均未见 CANCELLED 信号）；`mark_missing` 明确 MISSING≠CANCELLED。**没有任何来源有取消/延期状态可追踪。**

### C 类 —— 同批 detail 补全或现有 Runtime 已足够，不需 Tracker
**多数具体日历源的「字段补全」其实是同一次 run 内 detail 一步到位，没有跨批次留存需求**，统一归 **C**：
- 上海音乐厅 / Anticket / SHOAC / SSO / LeYou / NCPA / 北京音乐厅 / 北京旅游网 / Verbier / SZYYT / SZSO / SZBO / 星海 / GZSO / GZDJY（15 个）：**具体场次直接发布、稳定锚、字段补全=同批 detail、event_id 稳定、逐次全量重建即达一致** → 无跨批次留存需求，接 Tracker 只会产生重复 CREATED/MISSING 噪声，无收益。**默认不接。**
- 例外：CNSO 有跨批次实证（B），但仍**不需要 Tracker**——原因见 §11.3/§11.5。

### D 类 —— 证据不足/候选层/观察，不开发
- **Wu**：有早期公告但**无跨探测同源成熟化证据**（公告与场次同文瞬时共存；具体场次共享公告 URL 非逐场锚；form-A→B 键变 MATURED 不可达）。标 **D** 观察（维持 Case E 低频观察点），不升 A。
- **KAJIMOTO**：promoter schedule 稀疏、honest ok_zero，无生命周期案例。观察。
- **SZDJY**：Discovery 子区 PARTIAL、列表近空 ok_zero；Runtime READY 现 0 候选。观察（取决于源端填充）。
- **gd_whly_approval**：**审批候选非 Event**，绝不进推荐；「审批→候选 alert」若做属新设计（记忆里已 DEFER 生产 Adapter）。成熟化不适用。观察。

### 关键边界核对（任务 §三注意项）
1. **A 不代表必须立即开发**：CPO 是 A 但仅需现有 C-Fix2（潜伏），不再开发。
2. **有早期线索≠证明 MATURED**：Wu/LeYou 有早期面（区间/公告）但无跨探测成熟化证据 → 均不标 A（LeYou 归 C、Wu 归 D）。
3. **详情补全≠MATURED**：CNSO 12-18、SHOAC program、xinghai price 全是 UPDATED（跨批次/同批 detail），非 MATURED。
4. **同文列早期计划与具体场次≠跨探测成熟化**：Wu 公告+场次同文（上一审计已证）。
5. **跨源匹配≠同源生命周期**：Wu→Verbier、GSO↔星海、CNSO↔BMH（无重叠）都是跨源佐证。
6. **审批记录≠实际 Event**：gd_whly_approval 是 Candidate，绝不成 Event（run_gd_whly_approval.py docstring 明证）。

---

## 5. 是否确有来源需要 Tracker（结论：A 类 CPO 已接，其余均不必接）

任务核心问题「Tracker 是否确实需要，还是现有采集与字段补全已够」。逐类回答（v1.2 定稿）：**现行 Runtime 提供的是每次采集的「当前最新状态」；它并不构成跨批次的字段变化/MISSING 历史系统**（见 §11.3 修订表述）：

- **UPDATED 字段补全（多数源=C 类，同批 detail）**：NCPA 详情 add、SHOAC program、xinghai 票态、SZSO 详情、Anticket program/performers/ticket——都是**同一次 run 内** detail fetch → build 直接产出，**不需要跨探测留存**，现行 Runtime 已覆盖。
- **UPDATED 字段补全（B 类 CNSO，跨批次单例）**：CNSO 12-18 是**跨采集批次**的详情页内容变化。现行 Runtime 每次重跑取**最新**值，同样出正确结果；**不需为它保存历史**。NDJSON 归档是历史证据/人工回溯材料，但**不等于完整、可查询、可订阅的字段变化历史系统**（见 §11.3）。
- **MISSING 识别**：Runtime **并未**「覆盖 MISSING」——它只反映**当下 feed 里有没有**该事件。**跨批次**「某事件从此消失」的判定（真下线 vs 面截断/分页/临时故障/页面迁移）现行 Runtime **不负责也不可靠**（Route-A UNKNOWN / SZYYT 非全目录 / 北京旅游网轮换）。因此**没有任何源适合接 Tracker 来补 MISSING 跟踪**，接入只会引入误报。
- **取消/延期**：全仓**无任何官方取消面证据**（源码/报告均未见 CANCELLED 信号）；Tracker 也明确「MISSING≠CANCELLED」（`mark_missing` 从不对 lifecycle 写 CANCELLED）。**没有来源需要取消跟踪。**
- **真 A 类（CPO）**：已接，正确（唯一需要早期线索成熟化守卫）。

⇒ **除了已经接线的 CPO（A）与 GZDJY（C，现 EMPTY）之外，没有任何来源需要接入 Tracker。** 这符合任务「不是让所有来源都接入」的目标。CPO 是**唯一**已证需要早期线索成熟化守卫的来源；这不代表其他来源不存在字段补全生命周期（它们是 UPDATED——C 类同批 detail、B 类 CNSO 跨批次单例——均非 MATURED，见 §11）。

---

## 6. 不同来源之间可复用与不可复用的能力边界

### 可复用（已实证）
- **`is_concrete_session` 成熟度闸门**（city+date+venue+concrete time）：适用一切源判定 lead vs concrete（CPO/GZDJY 已用；Wu/CNSO 若接线同适用）。
- **`event_diff.diff_events` 8 字段差异**：任何源的 UPDATED/enrichment 检测复用（冻结，只读）。
- **`(source,event_date,venue)` 精确键**：**仅限 CPO**（其 lead 与 concrete 是同源两表面且 (date,venue) 唯一）。任务明确「不可推广」——本审计确认推广到 Wu/CNSO/GZSO 均失败（上一审计 §4.3）。

### 不可复用（明确边界）
- **Wu 的「公告 lead」键** ≠ CPO 键：Wu lead 是公告（1 公告→N 场次，共享 URL），无单一日/单一场馆，层级不对齐。
- **CNSO 的双表面**：新闻散文与日程卡 URL/ID 全不同，无共享锚 → 不可用同一 `(source,event_date,venue)` 跨面关联。
- **GZSO**：无 lead 表面，键无意义。
- **审批候选层**：`gd_whly_approval` 的 `approval_id` 是候选键，非 Event 身份，**不可进入 Event Tracker**。

---

## 7. 建议的开发优先级（全部为「观察/维持」，无强制开发）

| 优先级 | 来源 | 动作 |
|---|---|---|
| **P0（无需开发，已就绪）** | CPO | 维持 C-Fix2 潜伏守卫；2026-27 逐场页发布时自动触发（外部条件） |
| **P0（无需开发，已就绪）** | GZDJY | 维持 EMPTY 分类探测；等实时目录非空时段复探看真实触发 |
| **P1（观察，可选项）** | Wu | 维持 Case E 低频观察点：Jan Vogler/Lisiecki/Eifman 文章一旦出现逐场锚，现有 extract_stop_events 自动成 Event（**零代码**） |
| **P1（观察）** | Wu→Verbier | 一旦 szyyt 官网挂出 2027 Verbier 场次→与 verbier_festival 成跨源同场候选，走既有跨源匹配（不合并） |
| **P2（观察）** | gd_whly_approval | 维持候选层；「审批→候选 alert」若产品需要，另立项（本盘点不开发） |
| **P2（观察）** | SZDJY / KAJIMOTO | 源端填充后复探；现 0 候选为如实 |
| **明确暂缓/不做** | 其余 C 类 15 源 + B 类 CNSO | **不接 Tracker**：C 类同批 detail 已够；CNSO 跨批次单例也无需历史表；MISSING 不可靠引入误报 |

---

## 8. 尚未解决的证据缺口

1. **CPO MATURED 未真实触发**：2026-27 art_1701 逐场页未发布，C-Fix2 成熟化是「代码能力但未真实触发」——需源端发布后才可实证。
2. **Wu 跨探测同源成熟化无证据**：当前所有成熟化证据要么「同文瞬时」（12 Cellists/Khatia），要么「跨源」（Verbier）。**是否有任何 Wu 文章从「仅区间+城市」在后续探测演进为「带逐场」尚未取证**（需对同 news_id 跨时间复探）。这是 Wu 能否升 A 的唯一缺口。
3. **CNSO 双表面是否有同一场配对**：无真实「散文 lead→日程卡 concrete 同一场」映射数据；是否值得跨面关联富余证据不足。
4. **SZYYT Discovery 面完整性**：推广位卡非全目录（M7_TASK_G），MISSING 判定可靠性未知上限。
5. **北京旅游网轮换链接**：drop 行为未量化为「缺场 vs 真下线」。
6. **官方取消/延期**：全仓无任何 CANCELLED 证据，无从评估。
7. **Source Tracker 的潜在接入声誉**：除 CPO/GZDJY 外，无源被证明需要跨探测留存——该能力在其余源上属「未使用」。
8. **跨批次字段补全证据广度（v1.1）**：跨批次 UPDATED 目前仅 CNSO 12-18 **单例**实证；其他源是否也有「同场次跨批次字段演进」未取证（§11.6.1）。这是「哪些源值得进 Event Enrichment Lifecycle」的关键未决点，但**不影响当前「不接 Tracker」结论**（即使有，也只需最新值，不需要历史表）。

---

## 9. 自审结论（对照任务 §七）

- ✅ **来源清单覆盖仓库实际存在**：由 `Glob sources/*.py` 全量枚举（21 源），非仅任务名单；任务提到的「广州涉外演出审批周报」已核实**无对应 Adapter** 并备注（不虚构计入）。
- ✅ **未把 UPDATED/MATURED/跨源佐证混为一谈**：§2 矩阵四列分开；CNSO 12-18 / SHOAC program / xinghai price 明确标 UPDATED；Wu→Verbier、GSO↔星海标跨源；唯一 MATURED=CPO。
- ✅ **未把 MISSING 当 CANCELLED**：明确记录「无官方取消面证据」；Tracker `mark_missing` 本就 MISSING≠CANCELLED。
- ✅ **未把代码能力当生产能力**：CPO MATURED、SHOAC program 补全均标 **[能]-未真实触发**；成熟化结论均来自真实 fixture/报告（[实]）。
- ✅ **每项 A/B/C 分类有真实证据（v1.2）**：A 仅 CPO（C-Fix2 两季实证）；**B 仅 CNSO**（跨批次字段补全 12-18 单例实证）；**C 为其余具体日历源**（同批 detail 补全，均有真实运行/详情证据）；D=证据不足/候选层。
- ✅ **未提出无必要的 Tracker 开发**：§7 明确「其余 C 类 15 源 + B 类 CNSO 不接 Tracker」「无源需新 Probe/新键」「无源需跨采集历史保存（§11.3）」。
- ✅ **只读**：未改代码/Adapter/Tracker/测试/Event/推荐/M4/current_run/正式发布/Frozen；未新增抽象；未重复已完成专项审计。

---

## 10. 总评：哪些值得进入后续设计 / 哪些维持现状

- **值得进入后续设计**：**仅 CPO 的成熟化验证**（等 2026-27 逐场页发布实证 C-Fix2 触发）。其余无源需要「进入生命周期设计」。
- **值得观察（不开发）**：Wu（跨探测成熟化缺口——见 §8.2）、gd_whly_approval（候选 alert 另一设计）、SZDJY / KAJIMOTO（源端填充）。
- **维持现状（C 类 15 源 + B 类 CNSO，不接 Tracker）**：C 类同批 detail 补全已足够；B 类 CNSO 跨批次单例也无需历史表（见 §11.3）——现有常规采集 + 字段补全已足够。

**最终一句话**：全仓只有 **CPO 是一条真实、完整、已被守卫的同源早期线索成熟化链路（A，已覆盖）**；其余来源为 **C（15 源，同批 detail 补全已够）**、**B（CNSO，跨批次单例也无需 Tracker）** 或 **D（4 源，证据不足/候选层/观察）**；**没有任何来源需要新增 Source Tracker 探索或新匹配键**。按「数据不足应报告而非强实现」，本盘点明确不做额外 Tracker 开发。

---

## 11. 补充：Event Enrichment Lifecycle（具体场次字段补全与变化审计）— v1.1

本补充回答：**除 CPO 的早期线索成熟化外，其他来源是否有「同一具体场次在多次采集间逐步补全字段」的情况？哪些值得纳入 Event Enrichment Lifecycle？**

### 11.1 四类语义的边界（任务强制区分，已贯穿全报告）

| 语义 | 定义 | 是否有真实案例 |
|---|---|---|
| **UPDATED / field enrichment** | 具体场次已存在，后续补充/修改字段 | ✅ 有多源（同批 detail，Anticket/星海/NCPA…）；**跨批次唯一实证=CNSO 12-18** |
| **MATURED** | 早期线索演变为可确认的具体场次（同源跨探测） | ✅ 仅 CPO（C-Fix2，潜伏未真实触发） |
| **Cross-source evidence** | 不同来源对同一场次的佐证 | ✅ Wu→Verbier、GSO↔星海、SHOAC↔SPO（仅报告不合并） |
| **CANCELLED** | 必须官方明确取消证据 | ❌ 全仓无任何官方取消证据；**绝不能从记录消失推断** |

### 11.2 已确认的真实字段补全案例（逐条，证据为真实 fixture/报告）

**（1）CNSO —— 跨批次（唯一实证）**
- 同一场次 `2026-12-18 不朽之爱——陈美安与中国交响乐团音乐会`，event_id 全程稳定 `2042…`。
- 初次采集（历史快照）：详情页**无结构化曲目**→ `music_scope=None`、`data_status=NEEDS_CHECK`（classify 缺证据如实回退）。
- 后续采集：详情页**更新出现曲目**（柴科夫斯基《罗密欧与朱丽叶》幻想序曲等）→ `music_scope=CLASSICAL`、`data_status=VERIFIED`、`is_recommendable=1`、`start_time=19:30` 齐全。
- 发生位置：**同一日程卡/详情页 URL，不同采集批次**（页面内容随时间补全）。
- 现有覆盖：`schedule_item_to_event` 每次 run 重抓 detail + `parse_schedule_detail` 补 program→build→classify→validate，**现行 Runtime 正确产出**；`event_diff.diff_events`（冻结）具备检测字段变化能力但**未接线到这些源的跨批次历史**。证据：M7_CNSO_SCHEDULE_RUNTIME_INTEGRATION §3。

**（2）LeYou —— 同批 detail bridge（非跨批次）**
- 初次（Discovery 层，`records_to_candidates`）：薄字段 = **日期区间、场馆、标题**；**常缺具体 clock time**，票价可能有。
- 后续（同一批内的 detail bridge，`enrich_detail`→`_enrich_candidate`）：从 SSR 详情页合并**逐日 clock time**（`time_map`）与**票价**（`DetailInfo.price`，仅当 Discovery 无价时优先）。
- 可确认同一场次：`candidate_id=slug`（详情 URL 稳定），city 从 record 显式带出。
- 变化发生在**同一 run 内不同页面（Discovery 列表 → 详情页）**，非跨采集批次。
- 现有覆盖：`run_leyou_shanghai.py --detail` 单路入链（9 VERIFIED 窗内 5 + 335 NEEDS_CHECK 保留，M6 记忆）。**不需要跨采集保存**。
- 证据：`leyou_shanghai.py::_enrich_candidate`、`records_to_events`（本审计读源码）；M6_LEYOU_DETAIL_BRIDGE_FORMAL_INTEGRATION。

**（3）Anticket —— 同批 detail+sessions（非跨批次）**
- 初次（Discovery `getHotProgramList`）：`program_id/title/venue/hall/city/start_time/min_price/max_price`——**无 program、无 performers、无 ticket_status**。
- 后续（同批 `parse_detail`/`parse_program_metadata` + `parse_sessions`+`map_ticket_status`）：从 detail 补 **program/programInfo/performers**；从 sessions 接口补**逐场 ticket_status**（allowBuy 等映射）。
- 可确认同一场次：`program_id` 稳定（`program_key` 亦保留），event_id 用稳定指纹。
- 变化发生在**同一 run 内不同接口/页面**（Discovery 行 → detail → sessions），非跨批次。
- 现有覆盖：`sessions_to_events` + `discovered_show_fallback_events`（1125 fallback 保 Discovery 行 1 场，ticket 如实 UNKNOWN）。**不需要跨采集保存**。
- 证据：`anticket.py`（本审计读源码：`parse_program_metadata`、`sessions_to_events`）；M7 记忆「Anticket 登记 Task 6 RUN」。

**（4）同模式延伸（同批 detail，不扩数、仅枚举，避免凑量）**
- **星海**：`getHotProgramList` Discovery（price/日期）→ `getProgramById` 补 programInfo/cast→ `listScheduleByDate` 补票态 allowBuy→ ON_SALE/UNKNOWN。同批 detail。M7_GSO_XINGHAI_RUNTIME_ACTIVATION。
- **NCPA**：日历（date/venue/title）→ wticket 详情 opt-in（adds price/ticket，busy→None 不阻塞）。同批 detail。SOURCE_TRUST_MATRIX §2、M6 NCPA。
- **SZYYT / SZSO / SZBO / 上海音乐厅 / SHOAC**：Discovery 卡 → 详情页补 program/performers/price/ticket——均为同批 detail 补全模式（各 run 内）。SHOAC program 补全**验收通过但交付 latent（未真实进入生产链）**（M7 记忆）。
- **SZSO 日期缺失修复（F3）**：属**代码修复**而非字段跨时间补全——同一条记录缺 date 时被 past-gate/drop，修复后不再猜、丢弃旧场；**不是 enrichment**，仅备注。

### 11.3 关键结论：需要/不需要跨采集保存来源记录及变化历史？

**先澄清「现有机制能提供什么 / 不能提供什么」（v1.2）**：
- **NDJSON 归档**（各轮 run 的 audit 产物，如 `._m7_cnso_schedule_runtime_*`）= **历史证据与人工回溯材料**——可逐轮翻看当时的字段值，但**不是**结构化、可查询、可订阅的字段变化历史。
- **Runtime**（每次全量重建）= 提供**当前最新状态**——正确反映当下 classify/validate/推荐，但**不回答**「某字段从何时起、由何值变为何值」。
- **两者合起来仍不等同于**一个「完整、可查询、可订阅的字段变化历史系统」。要成为那样的系统需要专门的历史存储 + 检索 + 订阅语义。
- **当前没有任何下游消费者需要「变化轨迹」**（无 UPDATED 订阅方、无跨批次 diff 消费方）。**因此暂不建设独立历史存储**——这是「不需要历史表」的准确依据，而非「现有机制已具备完整历史查询」。

分类回答：
- **同批 detail 类（C 源：Anticket/星海/NCPA/SZYYT/SZSO/LeYou 等）**：字段补全在**单次 run 内一步到位**，M4 投影取每次最新全量即可。**不需要跨采集保存变化历史**——没有任何「同源跨批次」需要回看。
- **跨批次类（B 源 CNSO 12-18）**：确实发生了「同一场次字段跨批补全」。但：
  - 现行 Runtime 每次全量重建**已正确产出最新值**（classify/validate 用当前 program），推荐/M4 消费的是正确结果；
  - 历史中间值（NEEDS_CHECK 快照）已**各自留在对应轮 run 的 audit NDJSON 归档**，供**人工回溯**，但**非查询语义**（见上澄清）；
  - 没有任何**下游依赖**需要「一条事件字段随时间的历史序列」。
  - ⇒ **不需要 Tracker/新历史系统**。若未来产品确实需要「某事件字段变化轨迹」的**可查询/可订阅**能力，才需新立项（非本盘点范围）。

### 11.4 值得持续追踪的来源及原因（v1.1 调整）

- **仅 CPO** 值得（且已）持续追踪**早期线索成熟化**（A）。已接线，正确。
- **CNSO**：跨批次字段补全已被现行 Runtime 覆盖，**无需 Tracker**；但若未来需要「详情页内容随 supply 演进」的观测（如 12-18 由 NEEDS_CHECK→VERIFIED 这类令推荐资格变化的事件），可把它列为一个**低频人工观察点**（非代码）——原因：它是唯一实证跨批次 UPDATED 影响推荐资格/验证资格的源，且 source_url（日程 detail URL）稳定可复核。
- **其余（Anticket/星海/NCPA/SZYYT/SZSO/LeYou 等）**：字段补全是同批 detail，**无需持续追踪**，现行 Runtime 已足够。

### 11.5 暂时不需要 Tracker 的来源及原因（汇总）

| 来源群 | 为什么不需要 Tracker |
|---|---|
| 同批 detail 日历源（Anticket/星海/NCPA/SZYYT/SZSO/SZBO/北京音乐厅/上海音乐厅/SHOAC/SSO/GSO/Verbier/LeYou） | 补全=单次 run 内 detail 一步到位；event_id 稳定、逐次全量重建一致；接 Tracker 产生 CREATED/MISSING 噪声 |
| CNSO（B，跨批次唯一实证） | Runtime 每次取最新已正确；历史在各轮 NDJSON 归档（仅人工回溯，非可查询历史系统）；无下游需变化轨迹 |
| Wu/KAJIMOTO/SZDJY（D 观察） | 无跨批次同源字段补全或成熟化证据；稀疏/近空 |
| gd_whly_approval（候选层） | 非 Event，成熟化/UPDATED 不适用；「审批→候选 alert」是另一设计 |

### 11.6 后续值得验证的具体场景（证据缺口，非开发承诺）

1. **CNSO 12-18 型**：是否有**其他 CNSO 场次**也经历「详情页缺曲目→补曲目」的跨批次演进（扩大跨批次 UPDATED 实证，当前仅 1 例）。
2. **SHOAC program 生产化**：验收判 A 但交付 latent（未进生产链）——将其 program 补全真正带入生产 Runtime 后再验证是否产生跨批次 UPDATED。
3. **Anticket/星海 同批补全的完整性**：确认 1125/fallback 时 Discovery 行 vs detail 行的字段差异是否会造成「同一场次在 fallback 下字段更少」的呈现不一致（属观察项，不改码）。
4. **无官方取消面**：若未来某源出现官方取消/延期通告，才需评估 CANCELLED 追踪（当前全仓无此信号）。

### 11.7 补充审计自审（v1.1 起，v1.2 复核）

- ✅ 未把 UPDATED/MATURED/跨源/CANCELLED 混淆（§11.1）。
- ✅ 未把 MISSING 当 CANCELLED（无官方取消证据）。
- ✅ 未把代码能力当生产能力：SHOAC program 补全标 **[能]-latent 未进生产链**；CPO MATURED 标 **[能]-潜伏**。
- ✅ 未扩大范围凑量：§11.2 仅 CNSO/LeYou/Anticket 三源详细 + 同模式延伸枚举（明确不新增）。
- ✅ 未提出无必要的 Tracker 开发：**无源需要跨采集历史保存（§11.3）**。
- ✅ 文字修订（v1.1/v1.2）：统一 A/B/C/D 单一标签（§0/§4/§5/§10）；修正「常规 Runtime 已覆盖 MISSING」过强表述（§4/§5）；区分 UPDATED、MISSING、CANCELLED（§4/§11.1）；明确 NDJSON=历史证据/人工回溯 ≠ 可查询历史系统（§11.3）；北京音乐厅 source_url 措辞分层（§11.8）；统一审计/补充/交付日期（头部）。

### 11.8 北京音乐厅 source_url 状态（v1.2 措辞分层）

下表按「**代码层修复 / 真实采集验证 / 正式交付数据补齐**」三层分开陈述，**不把尚未确认的正式交付状态写成已彻底修复**：

| 层面 | 状态 | 证据/限定 |
|---|---|---|
| **代码层修复** | ✅ Adapter 具备从真实逐场 `ycgpxq` 详情页派生 `source_url` 的能力 | 记忆 `m7-beijing-source-completion`：北京音乐厅 source_url 修复（真实逐场详情页，F-branch 身份不变）；**代码能力已实现** |
| **真实采集验证** | ⚠️ 修复后真实采集/回归已验证 | 记忆标注该工作包「全量 1551p / 2 既有失败…**未发布**」——**只在隔离/验证层跑过**，未确认进入正式采集基线 |
| **正式交付数据补齐** | ⚠️ **未确认已正式交付** | 本审计未复核正式交付输出中北京音乐厅 `source_url` 是否已逐场补齐；SOURCE_TRUST_MATRIX P1 仍把 北京音乐厅 列为 `source_url == ""`（API-only，无已验证人工页）基线。**本审计不把「代码已修」等同于「正式交付已改」** |

**结论与边界**：北京音乐厅 `source_url` 处于**「代码已具备派生能力 + 隔离层已验证，但正式交付数据补齐状态未确认」**。本审计**不声称已彻底修复**，也未干预 Qwen 正在跟进的专项（该专项照常进行，与本只读盘点无冲突）。

---


*交付物：`M7_ALL_SOURCE_LIFECYCLE_APPLICABILITY_AUDIT.md`（**v1.2**）。范围=全来源清单＋Event Enrichment 补充审计；证据索引=§2 矩阵标注 + §11 案例；纯文字修订=§0/§3/§4/§5/§10/§11.3/§11.5/§11.7/§11.8（v1.2 四项）；自审=§9/§11.7；未解决=§8/§11.6。交由总控（ChatGPT）验收；不安排其他模型重复全量审计/交叉复审。*
