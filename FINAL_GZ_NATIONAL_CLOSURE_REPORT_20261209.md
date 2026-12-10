# 全国来源与广州来源最终完善 — 统一交付报告

Date: 2026-12-09
版本：**Task 4-A 补充修订版**（在 Task 4 原报告基础上补全 N-01..N-13 逐项、G-04..G-07 逐项、恢复 R-01..R-09 历史编号、更正 sidecar 16 match/14 折叠关系、明确 sidecar 后补入时间属性；**只读核对，未重新联网调查已核验站点**）。
执行模式：DP（单行执行器）；不提交 Git、不 push、不更新 Notion、不切换正式运行指针（本轮交付已含于既有正式 delivery）、不修改 Frozen Core / M4 / 正式 schema；本补充任务未重复核验 Task 4 已核验网站。
结论性边界遵守：不把 HTTP 000 写成域名不存在；不绕过访问限制；不自动跨源合并；不擅自清理/移动正式运行数据；缺证事项如实保留"未决/证据不足"，不推测补齐。

正式交付指针（沿用 Task 3，本轮未移动）：`M4_S3_CURRENT/current_run.json` → **delivery 20261209-024558-808520**。

---

## A. 广州已实现来源验收（G-01..G-08）

### A.1 正式交付状态（已发布，指针 20261209-024558-808520）

| 指标 | 既有（12-04） | 本轮（12-09） | 变化 |
|---|---|---|---|
| recommendable_rows | 107 | **155** | +48 广州 |
| INCLUDED | 57 | 57 | 无回退 |
| inclusive_include_verified_classical | 54 | 57 | +3（广州） |
| ON_SALE subset | 17 | **25** | +8 星海真实可购 |
| observations | 673 | **710** | +37 |
| events_projected | 613 | **644** | +31 |
| runs_rebuilt / cross_fid_groups | — | 15 / **8** | +1 |

新增真实运行入链（REAL_RUNTIME）：
- **GSO**（广州交响乐团）：run_id `a97cb4742b7f4d3da5dbef8b97775eac`，25 场未来广州。
- **星海**（星海音乐厅）：run_id `7e3595dcfaef469999364b31056cf808`，38 场未来广州。

### A.2 G-01 消费端重复验收（GSO×星海）— 16 条 match / 14 组折叠关系

**前提（sidecar 实况核对，证据 = 归档 `cross_source_matches.json`）**：
- sidecar 共 **16 条 match 记录**（`match_count=16`），**不是 16 个合并组**。实际构成：**15 条 `POSSIBLE_MATCH` + 1 条 `SAME_EVENT`**（`cs:gso:9edb496e07b6646c:xinghai:9edb496e07b6646c`，两事件 event_id 同指纹 9edb496e…）。
- **注意**：旧报告/代码文档中"14 条 SAME_EVENT"的说法**不准确**——sidecar 里实际只有 1 条 `SAME_EVENT`。本报告据此更正。

**16 条 → 14 组折叠的中间环节**：
- 消费端 `fold()`（`scripts/fold_m4_s3_cross_source_display.py:232-256`）对每条 match 做 join：**仅当左、右两端点都落在推荐 CSV（m4_s3_recommendations.csv）且两端 `event_id` 不同**时，才建立展示合并边（`used_matches++`）。
- 实际运行 `read_current_display()` 结果：`applied=true, rows_before=**155**, rows_after=**141**, merge_groups=**14**, merged_duplicates=**14**, used_matches=**14**, rule_version=1.1.0-provisional`。
- 即 **16 条 match 中只有 14 条参与折叠**，形成 **14 个展示合并组**，155 → 141（每组合并 2 行 → 合并掉 14 行重复）。

**未参与折叠的 2 条（均已确认原因，非猜测）**：
| match_id | match_status | 跳过原因（端点不在推荐 CSV） |
|---|---|---|
| `cs:gso:9edb496e07b6646c:xinghai:9edb496e07b6646c` | SAME_EVENT | LEFT 端 gso:…:2（2027 广州新年音乐会，`data_status=NEEDS_CHECK, music_scope=None`）非 recommendable，不在 CSV → 该条两端无法同时 join，保守跳过 |
| `cs:gso:dea85afb9e9d0112:xinghai:1e20f082ff85b4a5` | POSSIBLE_MATCH | RIGHT 端 xinghai:…:27（黄屹携手卡瓦科斯，`music_scope=MIXED`）非 CLASSICAL → 不在 CSV → 跳过 |

> 说明：这 2 条"未折叠"是正确行为——重复对象本身不代表荐行，展示层不为非推荐行建边，既不重复计数也不虚增资格。

**验收结论**：14 组合并全部 venue/date 一致，无跨源误合并；display-dedup 集成正确、折叠可复现。
**系统侧处理（非自动合并，设计使然）**：展示层 `read_m4_s3_cross_source_current` 消费归档内 `cross_source_matches.json` sidecar（rule_version `1.1.0-provisional`），155 → **141**，保留各源自身证据 + 代表行择优（VERIFIED > NEEDS_CHECK，ON_SALE > UNKNOWN）。
**契约**：展示层 ≠ 权威层；推荐事件行、event_id、来源原始证据**全部不变**，仅在展示折叠。

### A.3 G-02 GSO 25→23 差异说明

GSO 真实 run 采 25 场，入推荐 **23** 行。差异 = **2 场 `scope=None`（NEEDS_CHECK）**，不满足 `is_recommendable = VERIFIED + CLASSICAL` 之 VERIFIED 维度，故不计入 recommendation。诚实保留，非丢失。

### A.4 G-03 GZDJY 观察闭环

- 实时目录源端确认仍空：`searchV5` 所有参数组合 total=18 但 rows=0（HTTP 200 + envelope 合法，非抓取/解析失败）；官方 3w `list.html`"即将上演"无条目；首页无 `/piao/\d+` 节目链接。
- 离线 fixture runner 正常产出 9 事件（实现完好）→ 仅缺源端在线数据。
- **处置**：保留观察（`run_source_tracker` 探测循环机制），**不交付**；待源端目录重新非空（searchV5 rows 非空）即重跑真实并交付。30 测试通过。符合记忆 [[gz-formal-delivery-2026-12-09]] 与 [[m7-gzdjy-adapter-implementation]] 判定。

### A.5 G-04..07 广州候选场馆调查（逐项收口）

> 结论 = 依据既有调查/盘点证据的**状态收口**，本任务未重新联网核验这些站点（任务边界：不重复核验 Task 4 已核验站点）。状态采用仓库正式词汇：`ACTIVE / OBSERVE / RESEARCH_NEEDED / DEFER / REJECTED`。证据缺口如实标注，不升级不降级。

| G# | 候选 | 官方身份确认 | 官方排期/售票入口 | 未来古典场次 & 独立增量 | 状态 | 主因 | 重新启动条件 |
|---|---|---|---|---|---|---|---|
| G-04 | **广东艺术剧院 / 广东演艺中心大剧院** | **未确认**（多轮猜域 000/502 或身份不符；`www.gdysjy.com` 命中无关教育公司，印证"勿猜域"。见 M7_GUANGDONG_ARTS_THEATRE_ADAPTER_IMPLEMENTATION_REPORT 12-03） | 售票仅经 大麦/猫眼/票牛（聚合器，管道内 BLOCKED）；无稳定首方事件列表 | **未证实**；第三方票务足迹证实实存（票牛 venue/23140 等），但古典占比低（歌舞/音乐剧/话剧为主） | **RESEARCH_NEEDED**（曾尝试开发 Adapter，因无官方稳定结构化事件源而**停止**——来源侧可用性阻塞，非代码可绕） | `ACCESS_BLOCKED`（官方域未确认 + 聚合器被阻断） | 在可出网/公网环境下确认官方域 + 稳定可枚举古典排期；否则维持不实施 |
| G-05 | **广州友谊剧院** | **未确认**（`gzyouyi.com` 返回 Cloudflare 新加坡 edge 英文 WAF 页，与已知 gzdjy.com/gzpoly.com 劫持特征同型 → 官方域疑劫持/停放） | 无已证首方节目入口 | 无已证实排期（售票/排期需经被阻断聚合器） | **RESEARCH_NEEDED** | `ACCESS_BLOCKED`（Cloudflare/WAF 疑似劫持） | 官方域可用/确认后复推 |
| G-06 | **广州中山纪念堂** | **权威机构身份存在但官方域未命中**（搜索受污染，需经广州文旅台账/gz.gov.cn 从管线网络复推） | 无已证首方节目入口 | 无已证实未来古典排期 | **RESEARCH_NEEDED** | `INSUFFICIENT_EVIDENCE`（官方域未命中） | 官方权威节目入口确认后复推 |
| G-07 | **蓓蕾剧院 / 图乐等审批线索场馆** | 官方身份存在，但**审批样本 ≠ 实际举办确认**（广州市文广旅局 营业性演出审批周报=涉外审批候选，非全名录） | 无稳定首方官方节目入口（售票多经聚合器） | 审批周报仅"候选预警/低频观察"线索（如蓓蕾 2026-12-31 新年音乐会、图乐 2027-01 独奏 Caliumi/Ovsiiannikov），**非已确认古典场次** | **OBSERVE（候选预警，非 Event 源）** | `SCOPE_MISMATCH`（涉外-only 非全名录）+ `INSUFFICIENT_EVIDENCE`（审批≠确认） | 审批→举办/变更/取消 状态闭环可用 + 覆盖全名录 + 结构化场馆键/节目/票价 + 产品立项"审批候选"实体 |

**段落结论**：
- 本轮**没有新增任何广州生产 Adapter**；G-04..G-07 全部维持既有状态（RESEARCH_NEEDED / OBSERVE），无升级。
- **广州市文广旅局行政许可(营业性演出)周报 + 广东省审批来源** 继续作为**候选预警 / 低频观察**入口，**不直接创建 Event**（审批 ≠ 确认举办）。
- 广州已实现源（GSO/星海 ACTIVE、GZDJY OBSERVE）为权威逐场来源；G-04..G-07 仅为未来增量候选。
- 证据缺口明确：G-04/G-05/G-06 官方域均未确认（本环境网络受限），须国内/公网侧复核后方可判定是否值得开发——**在缺口未填前不得自行升级或降级**。

### A.6 G-08 广州行政候选边界

行政审批类来源（广州文旅审批周报等）保持 `DEFER`（不接生产 Adapter，仅作候选预警信号）；审批 ≠ 实际举办，不作事件成立依据。广州已实现源（GSO/星海/GZDJY）为权威逐场来源。

**广州小节**：GSO + 星海正式入推荐链，+48 广州、INCLUDED 无回退、ON_SALE +8 真实可购；GSO×星海交叉重复由展示层 display-dedup 折叠（16 条 match → 14 组合并 155→141；非自动跨源合并，event_id/权威行不变）；GZDJY 维持观察不交付。

---

## B. 全国来源候选池收口（N-01..N-13 逐项状态表）

> 依据：`SOURCE_PORTFOLIO_AND_DEFER_AUDIT.md`（修订版）§3 全国候选池 + §5/§6 状态校正与重启条件 + 2026-12-08 真实网络核验记忆 [[source-batch-real-verification-2026-12]]。
> **定位术语与运行状态严格区分**：`NATIONAL / REGIONAL / SUPPLEMENTARY` 是**来源定位**；`已登记·主链 / 已登记·低优先级 / DEFER / OBSERVE / REJECTED / RESEARCH_NEEDED` 是**运行状态**。二者不可混写。

| N# | 来源 | 定位 | 当前状态 | 已有核验证据 / 历史判断 | 本轮是否实施 | 重新启动条件 |
|---|---|---|---|---|---|---|
| N-01 | **Wu Promotion（吴氏策划）** | **NATIONAL**（全国跨城巡演，Discovery/佐证·早期线索层） | **已完成（维持），不重开** | 官方正文含"on Nth at VENUE"时自动升 Event（12 Cellists 先例，已实现，无代码改动）；全国项目发现 + 跨城停靠线索；**不把 Project Lead 当作 Event** | 否（不重开） | 无（维持）；低频观察 Vogler/Lisiecki/Eifman；官方给出逐场锚点时自动升 Event |
| N-02 | **KAJIMOTO** | **NATIONAL**（沪/京/港，CHINA_CITY_SET 仅此三城有数据） | **已登记·低优先级观察（非 DEFER）** | 国际艺术家中国档期（program/price）佐证 上海音乐厅/NCPA 类；真实 run 曾 `ok_zero`（无未来中国会话）如实 | 否 | **无需复活条件**；未来出现可验证中国项目或独立真实增量时再评估 |
| N-03 | **Anticket** | **REGIONAL（环上海共享票务后端 + 覆盖场馆对象；非全国）** | **已登记·主链（SH-local）** | 共享 thvendor 后端（BASE_URL=www.shgtheatre.com，appkey `grandtheatrepc`）；覆盖大剧院/大歌剧院/西岸/美术馆/YOUNG 剧场；发现面跨苏州=跨区域证据≠全国覆盖 | 否 | `--real` after 1125 恢复 + owner 批准 `CITY_TZ` 扩表（当前未授权） |
| N-04 | **HarrisonParrott** | **NATIONAL 候选**（Discovery/佐证层） | **当前不接入（保留项目发现价值）** | 2026-12-08 多轮真实验证：harrisonparrott.com HTTP 200 可达、225 位国际艺术家；但**无结构化未来中国逐场日程**（/jsonapi 404、tours 页仅历史 China 新闻、采样 12 艺术家 0 未来日期结构）→ 当前**没有逐场接入条件**，但其**潜在项目发现价值**（跨城巡演上游线索）仍存在，两者分别表述 | 否（未建 Adapter） | 官网出现可枚举/结构化中国场次或日程时再评估 |
| N-05 | **阿姆斯特朗音乐艺术（Armstrong）** | **NATIONAL 候选** | **DEFER（证据状态 UNKNOWN）** | `armstrongmusic.cn` HTTP 000（**不可达 ≠ 域名不存在**）；armstrongmusic.com 为美国无关公司 | 否 | 官方可用域 + 身份证实后复推 |
| N-06 | **美杰音乐（Meijie）** | **NATIONAL 候选** | **DEFER / NO EVIDENCE** | meijie-music.com / meijiearts.com HTTP 000，官方域名与身份**尚未证实** | 否 | 先界定官方身份与证据，域可用后复推 |
| N-07 | **CAEG / CAHE（中国对外文化集团 / 中演院线）** | **NATIONAL 候选（Evidence 弱）** | **REJECT（能力：RESEARCH_NEEDED）** | **实体关系（有据）**：CAEG=中国对外文化集团（caeg.cn HTTP 200 企业新闻站，无演出场次数据）；CAHE（cahe.cn/cahe.com.cn）为**停放域**。依据盘点 §3 判定，二者指向**同一运营实体（集团）**，但**不把集团新闻站当作逐场数据源**；企业新闻 only → 无结构化演出 feed | 否（未建 Adapter） | 从管线正常网络复推官方域后重评；出现可枚举演出 feed |
| N-08 | **保利文化·演出（全国司层面）** | **NATIONAL 候选（暂缓）** | **DEFER（作为全国 promoter 无证据）** | poly.cn/performance 000；polytheatre.com=北京运营公司（非全国演出数据）；**集团企业站不是全国逐场 feed**；具体运营的各地场馆按其落地城市计入**地区 Venue**（非 national source） | 否 | 先界定层级；保利各地场馆按地区馆处理，非全国源 |
| N-09 | **天桥盛世** | NATIONAL 候选 | **DEFER** | tqss.com.cn 403 / tianqiao-art.com 000（`ACCESS_BLOCKED`，**不可达 ≠ 域名不存在**）；历史结论=访问受限/入口不可验证 | 否 | 官方域恢复可爬时 |
| N-10 | **大音文化** | NATIONAL 候选 | **DEFER** | dayinwenhua.com 301 → `NO_STRUCTURED_DATA`（301 后无可枚举逐场 feed）；已有入口未发现可枚举 feed | 否 | 结构化 feed 出现 |
| N-11 | **圣羽文化** | NATIONAL 候选 | **REJECTED（维持历史判断）** | zgshengyu.com 000（`ACCESS_BLOCKED`，域不可达）；**沿用历史 REJECTED，不重新猜测域名** | 否 | —（域可达性恢复前不作新判断） |
| N-12 | **深圳市演艺集团** | **REGIONAL（深圳地区机构观察）** | **RESEARCH_NEEDED（深圳地区候选，非全国来源）** | 官方站仅落地页，缺可枚举结构化古典 feed（`INSUFFICIENT_EVIDENCE`）；**归入深圳地区，不放全国池** | 否 | 结构化演出 feed 出现 |
| N-13 | **中国演出行业协会** | NATIONAL 候选 | **NO EVIDENCE / 不建逐场 Adapter** | 仓库无该来源结构化逐场数据入口证据；**不建逐场 Adapter** | 否 | 需先界定身份与证据来源；出现可靠具体场次数据入口 |

**全国源候选池收口结论**：
1. **唯一已登记且可用的全国跨城来源 = Wu Promotion + KAJIMOTO**（promoter / Discovery / 佐证层）；**不得因某城市单次 0 session / 0 event 就把它列为全国 DEFER**（单城空白=巡演排期/源端粒度问题，非来源失效）。→ 故 N-01、N-02 不与 N-04..N-13 统一写成"不接入"。
2. **Anticket（N-03）是上海地区来源，不属于 NATIONAL**；不得扩成全国。
3. **全国 vs 地区分离**：Wu/KAJIMOTO=全国跨城巡演；保利运营的各地场馆=该市地区 Venue；深圳市演艺集团=深圳地区机构（N-12）。
4. 本轮（N-01..N-13）**无一新建 Adapter、未改任何生产代码**；除已登记源（N-01/02/03）外，其余候选均保持 DEFER / REJECTED / RESEARCH_NEEDED / NO EVIDENCE，无状态升级。

**重新启动判据（下一轮，非本轮执行）**：N-04 官网出现结构化中国场次；N-05/N-06 官方域恢复+身份证实；N-07 出现可枚举演出 feed；N-09/N-10/N-11 官方入口恢复/结构化 feed 出现；N-03 需 1125 恢复 + owner 批准 CITY_TZ 扩表；N-12 结构化 feed 出现；N-13 可靠场次数据入口出现。

---

## C. 本轮改动与测试（C）

### C.1 本轮改动

| 文件 | 改动 |
|---|---|
| `M4_S3_RUNS/20261209-024558-808520/cross_source_matches.json` | **Task 4 补入**该正式归档目录的 display-dedup sidecar（GSO×星海 **16 条 match**：15 POSSIBLE_MATCH + 1 SAME_EVENT）；消费端读取后**其中 14 条**参与展示折叠（两端均在推荐 CSV 且 event_id 不同）→ 155→141（14 组合并） |
| —（G-02/G-03/G-08/N/R/R） | 只读核验 + 本报告修订，零生产代码改动 |

> **sidecar 归档时间属性（重要，保持历史可追溯）**：正式 delivery `20261209-024558-808520` 由 **Task 3 完成并正式发布**（指针已切）。`cross_source_matches.json` 是 **Task 4 后续补入**该归档目录的**展示层 sidecar**，不是原始正式发布时就存在的内容。本次补入**没有重新生成正式 Event、没有切换正式指针、没有修改任何正式 input/CSV/manifest**；展示消费端（`read_m4_s3_cross_source_current`）读取该 sidecar 后仅在**展示层**得到 155→141 的结果。权威层（m4_s3_recommendations.csv、manifest、current_run.json）逐字未动。

> Task 1（Wu 档位 A）已于前段完成：`chordins_core/sources/wu_project_lead.py` 新增 `_stop_scope()` 限定场馆搜索范围，`tests/test_wu_project_lead.py` +3 反例测试；回归 news_1436/1437/1447/四城/12 Cellists 不变，全量 **1763 pass**。

### C.2 测试状态

| 套件 | 结果 |
|---|---|
| 全量测试 | **1763 passed**（Task 1 后基线，含 wu_project_lead 23 例） |
| gzdjy | 30 passed（离线 fixture 9 事件正常） |
| display-dedup 读取 | 155→141 折叠验证 PASS |

---

## D. 最终状态汇总

### D.1 地区来源储备（R-01..R-09）— 恢复历史原编号（只读状态表）

> **编号恢复依据**：本表 R-01..R-09 采用历史 `NEXT_REGIONS_DOMESTIC_CITY_RESERVE_MAP.md` / `NEXT_REGIONS_SOURCE_RESERVE_INVESTIGATION.md` / 盘点 §2.5 的**原地区储备编号**；广州**不属于本储备表**（已正式交付），单独列为「已交付地区：广州」。编号一经确定保持稳定，不因广州已交付而重排。
> **统一前置（CITY_TZ 门禁，保留现状，本任务不修改城市配置、不启动地区扩展)**：`recommendation_filter.CITY_TZ = {深圳,广州,上海,北京}`（:50）+ `_CITY_CANONICAL`（normalize.py:57，仅含 沪/京/穗/深）—— 所有非广州新城需 owner 扩展 `CITY_TZ` + 城市归一行后方可行动近窗推荐。大陆新城只需 `Asia/Shanghai`（无需新时区代码）；香港为 `Asia/Hong_Kong` 独立市场。

| R# | 地区候选 | 最高价值来源 | 既有定位（接入状态） | 证据状态 | 关键备注 | 前置门槛 |
|---|---|---|---|---|---|---|
| R-01 | **天津** | 天津演艺网 tjyy8.com | **READY_FOR_IMPLEMENTATION** | VERIFIED | 服务端 HTML，日期/时间/双价/票态全，一个 Adapter 覆盖市属场馆矩阵 | CITY_TZ 前置 |
| R-02 | **南京** | 江苏大剧院 jsartcentre.org | **READY_WITH_CONCERNS** | VERIFIED | unauth `guide/newOperasDetail` JSON 发现层；逐场票态需麦座 iframe/签名 API 逆向（可能恒 NEEDS_CHECK） | CITY_TZ 前置 |
| R-03 | **武汉** | 琴台音乐厅 + 大剧院（Poly） | **READY_WITH_CONCERNS** | VERIFIED | 共享 `/platform-backend` JSON；需 1 次渠道鉴权参数逆向；同主体双场馆可一适配器 | CITY_TZ 前置 |
| R-04 | **香港** | HK Phil hkphil.org | **READY_FOR_IMPLEMENTATION（需独立市场策略）** | VERIFIED | 独立市场：bilingual EN↔繁中去重 + URBTIX 票务/反爬 + `Asia/Hong_Kong` 时区 + 海外连通代理；**不需新建爬虫运行时** | Asia/Hong_Kong + 独立策略 |
| R-05 | **成都** | 成都交响乐团 cdsymphony.com | **READY_FOR_IMPLEMENTATION（单源，字段存在不足）** | VERIFIED（单源） | 静态 HTML 可爬；但详情日期无年份 + 无结构化票价/票态 → 字段不足；无第二强源交叉 | CITY_TZ 前置 |
| R-06 | **无锡** | 无锡交响乐团 wuxisymphony.com | **技术 READY / 低频观察（增量薄）** | VERIFIED | REST JSON（chanId=37）可采，但 8-16 场/年轻团、30 天窗内约 2 场 → 持续观察 | CITY_TZ 前置 |
| R-07 | **西安** | 西安音乐厅 / 陕西大剧院 xianch.com | **UNVERIFIED / DEFERRED（环境）** | UNVERIFIED（环境网络阻塞） | 供给方向明确（XSO 乐季+大剧院+国大联制），但主入口 xianch.com 本环境 502/TLS 失败（中国侧 WAF）→ 须国内网络探针 | CITY_TZ 前置 |
| R-08 | **杭州** | 浙江音乐学院演出日历 zjcm.edu.cn | **暂缓（RESEARCH_NEEDED）** | VERIFIED 站 | 教育日历高噪声；HQPO/浙交不可达、杭州大剧院为 Vue SPA → 暂缓继续观察 | CITY_TZ 前置 |
| R-09 | **重庆** | 重庆市级 / 大剧院入口 | **DEFER / 观察（预留槽位）** | UNVERIFIED（无官方逐场源） | 核心场馆/乐团无官方可采集逐场站；唯一现实路径=大麦 headless（x5secdata 反爬）→ 低频非结构化 | CITY_TZ 前置 |

**需区分情形（沿用盘点）**：城市市场价值高+官方入口差=西安；技术易+古典供给不足=无锡；来源质量高+单源覆盖有限=成都；多源互补成城级覆盖=南京/武汉/天津/广州（广州已交付）。

**已交付地区：广州（单独列示，不属于 R 储备表）**
| 来源 | 定位 | 当前状态 | 说明 |
|---|---|---|---|
| **GSO（广州交响乐团）** | REGIONAL（广州） | **ACTIVE（已正式交付）** | 真实 run 25 场，入推荐 23 行；票态恒 UNKNOWN（诚实） |
| **星海音乐厅** | REGIONAL（广州） | **ACTIVE（已正式交付）** | 真实 run 38 场，入推荐 25 行；ON_SALE 真实（allowBuy=Y） |
| **GZDJY（广州大剧院）** | REGIONAL（广州） | **OBSERVE** | Adapter/Runtime/离线 fixture 完好（9 事件）；源端在线目录为空 → 等待恢复后复验再交付 |

### D.2 全国 vs 地区来源分离

Wu Promotion / KAJIMOTO / HarrisonParrott 等为 **NATIONAL**（跨城巡演停靠），绝不归入任一城市地区来源；保利运营的各地场馆按其落地城市计入地区 Venue，非 national source。

---

## 交付物清单

1. **正式交付**：delivery `20261209-024558-808520`（GSO+星海入链，广州 +48，指针已切，Task 3 已完成并授权）。
2. **display-dedup sidecar**：`M4_S3_RUNS/20261209-024558-808520/cross_source_matches.json`（rule_version 1.1.0-provisional；**Task 4 补入归档的展示层 sidecar**；含 16 条 match [15 POSSIBLE_MATCH + 1 SAME_EVENT]，其中 14 条参与展示折叠 155→141；不改变权威 Event/event_id）。
3. **本报告**：`FINAL_GZ_NATIONAL_CLOSURE_REPORT_20261209.md`。
4. **储备地图（既有权威）**：`NEXT_REGIONS_DOMESTIC_CITY_RESERVE_MAP.md`。
5. **记忆更新**：[[gz-formal-delivery-2026-12-09]]、[[source-batch-real-verification-2026-12]]（Task 4 已写）；Task 4-A 为文档补充，未新增记忆文件（结论均锚定既有记忆/盘点）。

---

## 附：本任务（Task 4-A）残留未决事项与证据缺口

以下事项现有资料不足以确认，**未写为确定结论**，留待后续：
1. **G-04 广东艺术剧院 / G-05 友谊剧院 / G-06 中山纪念堂 官方域**：均未确认（多为本环境网络受限/搜索污染 + 疑劫持/停放），须在可出网/公网侧复核对应官方域与稳定逐场列表后方可升级判定。在缺口未填前 A.5 全部维持 RESEARCH_NEEDED。
2. **N-04 HarrisonParrott 项目发现价值 vs 逐场接入条件**：目前明确的是"无结构化中国逐场日程、不接入"；其**潜在项目发现价值**仅作为未来可能的 Discovery/佐证方向保留，未建候选接入。此项留待官网出现结构化场次后复评。
3. **N-05/N-06/N-09/N-10/N-11 域名通达性**：当前均为 HTTP 000/301/403 等**不可达**状态，**未写成"域名不存在"**；是否恢复须官方侧/网络侧复核。
4. **N-13 中国演出行业协会**：仓库无结构化逐场数据入口证据，维持 NO EVIDENCE；无新入口资料，不补证。
5. **R-05 成都 / R-06 无锡 的字段完整度与窗口内可推荐数**：盘点已给出"无价/无票态"与"量薄"等判断，但未做精确窗内计数；本任务只读不重查，保留"评估值">而非实测数。

> 以上均为**后续地区/全国接入立项时**需补充核验的项，本任务不开启新的来源开发。

## 推荐的下一步（非本轮执行）

- 广州：等待 GZDJY 源端目录恢复后重跑真实并正式交付。
- 全国：按 D/B 重启判据复测（HarrisonParrott 结构化中国场次、阿姆斯特朗/美杰域恢复）。
- 地区：如需接入南京/武汉/天津，须 owner 先扩展 `CITY_TZ` + `_CITY_CANONICAL` 城市归一行（立项前置）。
