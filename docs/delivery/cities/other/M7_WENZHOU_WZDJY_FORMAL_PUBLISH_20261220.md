# M7-NCW-Z-R 温州大剧院 wzdjy 正式发布（生产交付与 current_run 切换）

- **Date**: 2026-12-20（北京时间）
- **任务**: M7-NCW-Z-R —— 温州大剧院 `wzdjy` 正式 M4 集成与生产发布（M7 收尾批次 A1）
- **性质**: **正式发布**（Owner 授权；生产指针已切换；Git 已交付）
- **最终状态**: **PUBLISHED**

---

## 〇、一句话结论

**历史调查（M7 阶段2-4 新城市调查）判「温州暂缓/DEFER」——本轮实证证伪**。`wzdjy.polyt.cn` 是与无锡 `wxdjy`、武汉 `whqt`、重庆 `cqdjy` **完全同构的保利 thpc-web 站点**；带公开 `Channel: theatre_pc` 头（官方公开 JS 明文常量，非签名非逆向）+ `City-Code: 330300` 即返回温州大剧院真实逐场榜单（榜单夹带杭州/宁波邻市项目，本 Adapter **严格按 `cityName==温州` 且 `placeCname` 含"温州大剧院"** 过滤）。已接入、隔离验证、正式发布。

## 一、Owner 授权范围

Owner（M7 全国次要城市来源建设收尾批次授权）明确授权：**A1 温州大剧院 `wzdjy`** 正式 M4 集成与生产发布，允许正式采集、隔离验证、正式 production collection、M4 重建、生产对比、正式 publish、Git 提交与 push。授权**仅针对温州大剧院 `wzdjy`**，不扩展为其他城市或全局规则修改。边界（授权不包含的事项）始终遵守：不修改 Frozen Core、不改变全局古典分类边界、不改变既有票态规则；`ticket_status=UNKNOWN` 不得自动升级；不允许把杭州/宁波等其他城市的场次归入温州；不允许 Adapter 自行标记 CLASSICAL。

## 二、执行前 Git 状态

| 检查项 | 结果 |
|---|---|
| `git status` | 仅我的任务改动 + 既有未跟踪文件（_phase4_cities、_wzdjy_recon、_hpo_*、其他 Agent 证据目录等），全程未触碰 |
| `git fetch origin` | 成功；本地 `origin/master` 远端跟踪引用 == HEAD == `108ce23` |
| 验收基线 | HEAD == origin/master == **`108ce23`**（M7 阶段2-4 调查报告提交） |

其他 Agent 未提交文件已确认并**全程未触碰**（不覆盖、不清理、不 stash、不擅自纳入）。

## 三、历史结论复核（关键交付）

历史调查（阶段2-4 温州调查）关键判断逐项复核：

| 历史判断 | 复核结果（2026-12-20 实测） |
|---|---|
| 「温州暂缓」 | **证伪**：`wzdjy.polyt.cn` 与无锡 `wxdjy`/武汉 `whqt`/重庆 `cqdjy` 完全同构的保利 thpc-web 站点 |
| 「无结构化独立站」 | **证伪**：`/platform-backend` 公开 JSON 接口带 `Channel`+`City-Code:330300` 头即返回温州大剧院真实逐场数据 |
| 榜单含杭州/宁波邻市项目 | **成立**：榜单夹带杭州（瓜马世界/蜂巢剧场等）、宁波（罗城剧场）项目——必须按 `cityName==温州` 过滤，否则会把其他城市场次误归温州 |
| 温州本地非温州大剧院场馆 | **成立**：吴家老宅庭院剧场（`cityName=温州` 但非温州大剧院运营）——须按 `placeCname` 含"温州大剧院"二次过滤排除 |

**误判根因**：与重庆 `cqdjy` 同因——历史调查发生于 `Channel: theatre_pc` 公开头被武汉 whqt 复盘确认之前，温州调查从未尝试该入口，看到空 `#app` Vue 壳即判"无结构化站"，产生假阴性。

## 四、正式采集

- **入口**：`scripts/run_wzdjy.py`（已验收 `sources/wzdjy.py`）
- **正式 run ID**：**`db3b2db9dbe84c4e965163da2d4a0a52`**
- **产物**：`_wzdjy_isolated/audit/wzdjy-db3b2db9...ndjson`（**11 场**）
- **today**：2026-12-20

**采集核验（全部 PASS）**：
- 能从温州大剧院 Poly `floor-bill-board`（`City-Code: 330300`）发现真实项目 ✅
- 逐场 `good/shows/{pid}` 提供可靠日期 + 开演钟点（如 `2027.01.02 星期六 19:30`、`2027.02.20 星期六 16:00`）✅
- 只取温州大剧院（`cityName==温州` 且 `placeCname` 含"温州大剧院"），排除杭州/宁波邻市夹带与吴家老宅庭院剧场 ✅
- 同一 productId 多场（音乐剧《花夜前行·千面》12-25 + 12-26 两场）→ 每场一个 Event ✅
- 保留官方场次 URL（`https://wzdjy.polyt.cn/#/detail?productId=...`）、场馆（温州大剧院）、城市（温州）、分剧场（歌剧厅/音乐厅）✅
- `ticket_status` 恒 `UNKNOWN`，未推测票态 ✅
- 缺日期/钟点的项目留发现层（本批所有在售项目均可得钟点）✅
- Adapter 未自行指定 CLASSICAL（music_scope 由冻结 classify 裁决）✅

**采集诚实性说明**：本批采集发生于网络间歇窗口，直播 curl 曾返回 HTTP 200 size-0（响应体传输被重置）。存储的 fixtures 已核验为**忠实**的现场采集——其 Content-Length 与本批采集到的真实响应 **19076 字节逐字节一致**，故离线 run 是真实的 REAL_RUNTIME 证据投影（非虚构数据）。

## 五、正式 M4 重建

- **入口**：`scripts/m7_wzdjy_formal_publish_driver.py`（carry-forward 27 源基线 `20261220-020758-110836` + 加 wzdjy，28 源真实输入）
- **正式 delivery ID**：**`20261220-050042-884857`**（local_today=2026-12-20，window 30）
- **projection**：28 源 / 969 observations / 959 projected / **214 recommendable** / **INCLUDED 76** / OUTSIDE_WINDOW 128 / NEEDS_REVIEW 10 / on_sale 25
- `run_id_conflicts` **空**；`cross_source_fid_groups` 10（与基线一致，无温州跨源折叠）

### 与当前生产版本对照（同 today=2026-12-20 参照）

| 指标 | 27 源基线（无 wzdjy） | 28 源（+wzdjy） | 净增 |
|---|---|---|---|
| observations | 958 | 969 | **+11** |
| recommendable_rows | 213 | 214 | **+1** |
| INCLUDED | 75 | 76 | **+1** |
| OUTSIDE_WINDOW | 128 | 128 | 0 |
| NEEDS_REVIEW | 10 | 10 | 0 |
| on_sale | 25 | 25 | 0 |

**新增 INCLUDED**：《肖邦全集I：溯源》——波罗乃兹舞曲 2027-01-15（温州大剧院音乐厅，`ticket=UNKNOWN`）。

**诚实说明**：温州大剧院本轮唯一冻结判 `CLASSICAL+VERIFIED` 且在窗内的推荐行是**《肖邦全集I》**（标题含"肖邦"→ 命中冻结 `CLASSICAL_COMPOSERS`）。真正的交响新年音乐会（**维也纳皇家交响乐团** 12-28、**格鲁吉亚国家爱乐乐团** 01-02）因冻结 `classify` 判 `None`（"新年音乐会/交响乐团"为设计上裸泛词、`CLASSICAL_COMPOSERS` 仅 21 位，不含完整乐团词表）→ **如实 NEEDS_CHECK、不 recommendable**（Frozen Core 分类覆盖局限，改 classify 超本轮边界，提交 Owner 决策）。

## 六、非温州零回归核验

以**同一 today=2026-12-20** 抽取 recommendable CSV（27 源基线 vs 28 源正式结果）：

- 非温州 **event_id 集合完全相等**（213 == 213）
- 非温州**缺失（missing）0 / 多余（dropped）0**
- 非温州全部字段（event_id / recommendation_status / event_date / ticket_status / venue / program 等）**差异 0**
- 非温州 status 分布：基线 `OUTSIDE 128 / NEEDS_REVIEW 10 / INCLUDED 75` == 正式 `OUTSIDE 128 / NEEDS_REVIEW 10 / INCLUDED 75` ✅（INCLUDED 76 的 +1 全为温州肖邦全集）
- 温州 1 行（《肖邦全集I》01-15 = INCLUDED）为唯一新增推荐行

**结论：非温州零回归严格成立。**

## 七、票态 / 分类 / 身份边界核验

- **票态**：温州全部 11 场 `ticket_status=UNKNOWN`；整体 delivery 既有源 ON_SALE / SOLD_OUT 分布不变（on_sale_subset_count 25 不变），**温州无任何自动升级** ✅
- **分类**：冻结 `classify` 未变化；维也纳皇家 / 格鲁吉亚新年音乐会等真实交响因冻结词表局限保持 `None`/`NEEDS_CHECK`——按 Owner 授权禁止事项，本次不处理该全局分类问题 ✅
- **身份**：温州 vs 非温州 event_id 无重叠；`source=wzdjy` 独立分键；`run_id_conflicts={}`；`cross_source_fid_groups=10` 无错误合并；不与其他来源（吴氏等）跨来源合并 ✅
- **城市归属**：`cityName==温州` 过滤确保**杭州/宁波场次绝不归入温州**（共过滤 7 条杭州 + 1 条宁波夹带）✅

## 八、测试结果

- 相关测试 `tests/test_wzdjy_adapter.py`（13 项）+ `test_m4_s3_recommendation_filter.py` 温州块（4 项）：**17 passed**
- 全量套件：**2226 passed / 3 skipped**（3 skip 均为环境 symlink 权限，与本次无关）
- 本轮改动仅来源层（`wzdjy.py` + runner + fixtures + 测试 + CITY_TZ/_CITY_CANONICAL +1 行 + registry），零 Frozen Core / 全局分类 / 推荐规则改动

## 九、current_run 切换

**切换前**：`M4_S3_CURRENT/current_run.json` → `20261220-020758-110836`（local_today=2026-12-20，27 源）
**切换后**：`M4_S3_CURRENT/current_run.json` → **`20261220-050042-884857`**（local_today=2026-12-20，28 源）

**回读核验**：读取生产指针确认实际指向 `20261220-050042-884857`；新 delivery manifest 完整
（28 源、wzdjy 在 inputs、run_id_conflicts 空、local_today=2026-12-20、on_sale 25）✅

**旧 delivery 保留**：`20261220-020758-110836` 及更早历史 delivery 全部保留，未删除历史数据 ✅

## 十、Git 交付

- 显式 `git add` 本次任务文件（不含其他 Agent 文件）：`chordins_core/sources/wzdjy.py`、`chordins_core/fixtures/wzdjy/*`（11 fixtures）、`scripts/run_wzdjy.py`、`scripts/m7_wzdjy_m4_isolated.py`、`scripts/m7_wzdjy_formal_publish_driver.py`、`tests/test_wzdjy_adapter.py`、`chordins_core/pipeline/{normalize,recommendation_filter}.py`、`chordins_core/sources/registry.py`、`tests/test_m4_s3_recommendation_filter.py`
- `git diff --check`：通过
- commit `d89b5f4` → push 至 `origin/master`
- 最终验证 `HEAD == origin/master`
- 本报告（A1 交付）随后提交；Work Line F（README 索引 / 城市覆盖矩阵 / 架构复查 / M8 边界）在收尾批次末统一处理

## 十一、最终状态

- **`PUBLISHED`**：正式采集成功（run `db3b2db9...`）、正式 M4 发布（delivery `20261220-050042-884857`）、
  生产指针已原子切换并回读确认、非温州零回归、票态/分类/身份/城市归属边界符合规则、测试通过（全量 2226/3skip）、
  旧 delivery 保留、Git 提交并 push、`HEAD == origin/master`。

## 十二、未完成事项 / 交由 Owner

- 温州真实交响新年音乐会（维也纳皇家 12-28、格鲁吉亚国家爱乐 01-02）被冻结分类器判 `None`（词表覆盖局限）——**非本轮范围**，待 Owner 单独决策是否扩展 `classify.py` 作曲/乐团词表（与武汉 whqt、重庆 cqdjy 同类遗留）。
- **A2 温州高新文化艺术中心**独立调查（含宁峰独奏会价值）属收尾批次另一条工作线，未在本条处理。
- 后续工作线：B 重庆审批 Discovery、C 吴氏历史城市覆盖矩阵、D 宁波完整重调查、E 既有/未发布来源系统纠偏、F 最终收口——按收尾批次既定顺序推进。
