# M7-CQD-R 重庆大剧院 cqdjy 正式发布（生产交付与 current_run 切换）

- **Date**: 2026-12-20（北京时间）
- **任务**: M7-CQD-R —— 重庆大剧院 `cqdjy` 正式 M4 集成与生产发布（M7 第一优先级城市核心剧院复核之重庆）
- **性质**: **正式发布**（Owner 授权；生产指针已切换；Git 已交付）
- **最终状态**: **PUBLISHED**

---

## 〇、一句话结论

**历史调查（`docs/reports/CHONGQING_SOURCE_SURVEY.md`，2026-12-16）判「重庆大剧院 `cqdjy` 疑似停放页 / 无结构化独立站」→ 重庆整体暂缓——本轮实证证伪**。`cqdjy.polyt.cn` 是与无锡 `wxdjy`、武汉 `whqt` 完全同构的**正常运行保利 thpc-web 站点**；裸 HTML 是空 `#app` Vue 壳（历史误判根因），带公开 `Channel: theatre_pc` 头（官方公开 JS `app.e0613ec1.js` 明文常量，非签名非逆向）+ `City-Code: 500100` 即返回重庆大剧院真实在售逐场榜单与每场日期+开演钟点。已接入、隔离验证、正式发布。

## 一、Owner 授权范围

Owner（M7 连续任务授权）明确授权：正式发布重庆大剧院 `cqdjy` 来源，完成正式采集、M4 重建、生产验证、生产 `current_run` 指针切换、Git 提交与 push。授权**仅针对重庆大剧院 `cqdjy`**，不扩展为其他城市或全局规则修改。

## 二、执行前 Git 状态

| 检查项 | 结果 |
|---|---|
| `git status` | 仅我的任务改动 + 既有未跟踪文件（ARCHITECTURE_PLAN、_hpo_*、_hzph2、_m7f_*、_wxtmp、_isolated_*、CDCCM/CHENGDU/HANGZHOU/HPO 文档等，属其他 Agent），全程未触碰 |
| `git fetch origin` | 网络连接被重置（网络限制），本地 `origin/master` 远端跟踪引用 == HEAD == `f918ea9`，无分叉 |
| 验收基线 | HEAD == origin/master == **`f918ea9`**（M7-WH 武汉发布提交） |

其他 Agent 未提交文件已确认并**全程未触碰**（不覆盖、不清理、不 stash、不擅自纳入）。

## 三、历史结论复核（关键交付）

历史调查（2026-12-16）关键判断逐项复核：

| 历史判断 | 复核结果（2026-12-20 实测） |
|---|---|
| 「重庆大剧院排期走公众号 + 大麦」 | **部分正确但已过时**：公众号/大麦仍存在，但**存在官方结构化的保利 platform-backend 逐场接口**，可独立发现 |
| 「`cqdjy` 疑似停放页」 | **证伪**：`cqdjy.polyt.cn` 为正常保利 thpc-web 站点，返回 thpc-web SPA 壳（空 `#app`） |
| 「无结构化独立站」 | **证伪**：`/platform-backend` 公开 JSON 接口带 `Channel`+`City-Code` 头即返回真实逐场数据 |
| 头部出口 = 文旅委演出审批公示 | 仍成立（见后续阶段调查），但重庆大剧院自身即有更优逐场源 |

**误判根因**：历史调查发生于 2026-12-16，**早于** 2026-12-20 对武汉琴台确认 `Channel: theatre_pc` 公开头（whqt 复盘）——故重庆调查从未尝试该入口；只看到空 `#app` Vue 壳即判"停放页"，产生假阴性。

## 四、正式采集

- **入口**：`scripts/run_cqdjy.py --real`（已验收 `sources/cqdjy.py`）
- **正式 run ID**：**`48a1ab48dff840018c7f85d11f13e265`**
- **产物**：`_cqdjy_isolated_real/audit/cqdjy-48a1ab48...ndjson`（**21 场**）
- **today**：2026-12-20

**采集核验（全部 PASS）**：
- 能从重庆大剧院 Poly `floor-bill-board`（`City-Code: 500100`）发现真实项目 ✅
- 逐场 `good/shows/{pid}` 提供可靠日期 + 开演钟点（`2027.01.20 星期三 19:30`）✅
- 只取重庆大剧院（`placeCname` 含"重庆大剧院"，venueId=107），过滤鬼混剧场/初五实验/81黑匣子/雾都戏酒等重庆其他运营场馆 ✅
- 保留官方场次 URL（`https://cqdjy.polyt.cn/#/detail?productId=...`）、场馆（重庆大剧院）、城市（重庆）、分剧场（大/中/小剧场+户外广场）✅
- `ticket_status` 恒 `UNKNOWN`，未推测票态 ✅
- 缺日期/钟点的项目留发现层（本批所有在售项目均可得钟点）✅
- Adapter 未自行指定 CLASSICAL（music_scope 由冻结 classify 裁决）✅

**与隔离验证一致性**：正式 21 场 == fixtures 离线 21 场，event_id 集合逐项相等。

## 五、正式 M4 重建

- **入口**：`scripts/m7_cqdjy_formal_publish_driver.py`（carry-forward 26 源基线 `20261220-010631-408865` + 加 cqdjy，27 源真实输入）
- **正式 delivery ID**：**`20261220-020758-110836`**（local_today=2026-12-20，window 30）
- **projection**：27 源 / 958 observations / 948 projected / **213 recommendable** / **INCLUDED 75** / OUTSIDE_WINDOW 128 / NEEDS_REVIEW 10 / on_sale 25
- `run_id_conflicts` **空**；`cross_source_fid_groups` 10（与基线一致，无重庆跨源折叠）

### 与当前生产版本对照（同 today=2026-12-20 参照）

| 指标 | 26 源基线（无 cqdjy） | 27 源（+cqdjy） | 净增 |
|---|---|---|---|
| observations | 937 | 958 | **+21** |
| recommendable_rows | 211 | 213 | **+2** |
| INCLUDED | 74 | 75 | **+1** |
| OUTSIDE_WINDOW | 127 | 128 | +1 |
| NEEDS_REVIEW | 10 | 10 | 0 |
| on_sale | 25 | 25 | 0 |

**新增 INCLUDED**：克莱德曼《爱·永恒》钢琴音乐会-重庆站 12-28（重庆大剧院，`ticket=UNKNOWN`）。

**诚实说明**：唯一冻结判 `CLASSICAL+VERIFIED` 且在窗内的推荐行是**跨界钢琴家克莱德曼**——按冻结推荐规则 7（艺人单独命中只触发人工复核标记、内容未确认跨界则保留在古典列表）进入 INCLUDED 并带 `review_reason=艺人单独命中，待人工复核`。真正的维也纳之声（维也纳之声交响乐团访华 23 周年新年音乐会 01-01）因冻结 `classify` 判 `None`（"新年音乐会/交响乐团"为设计上裸泛词、`CLASSICAL_COMPOSERS` 仅 21 位）→ **如实 NEEDS_CHECK、不 recommendable**（Frozen Core 分类覆盖局限，改 classify 超本轮边界）。

## 六、非重庆零回归核验

以**同一 today=2026-12-20** 抽取 recommendable CSV（26 源基线 vs 27 源正式结果）：

- 非重庆 **event_id 集合完全相等**（211 == 211）
- 非重庆**缺失（missing）0 / 多余（dropped）0**
- 非重庆全部字段（event_id / recommendation_status / event_date / ticket_status / venue / program 等）**差异 0**
- 非重庆 status 分布：基线 `OUTSIDE 127 / NEEDS_REVIEW 10 / INCLUDED 74` == 正式 `OUTSIDE 127 / NEEDS_REVIEW 10 / INCLUDED 74` ✅（INCLUDED 75 的 +1 全为重庆克莱德曼）
- 重庆 2 行（克莱德曼 12-28 = INCLUDED、马克西姆 01-20 = OUTSIDE_WINDOW）为唯一新增推荐行

**结论：非重庆零回归严格成立。**

## 七、票态 / 分类 / 身份边界核验

- **票态**：重庆 2 行均 `ticket_status=UNKNOWN`；整体 delivery 既有源 ON_SALE / SOLD_OUT 分布不变，**重庆无任何自动升级** ✅
- **分类**：冻结 `classify` 未变化；维也纳之声等真实交响新年音乐会因冻结词表局限保持 `None`/`NEEDS_CHECK`——按 Owner 授权禁止事项，本次不处理该全局分类问题 ✅
- **身份**：重庆 vs 非重庆 event_id 无重叠；`source=cqdjy` 独立分键；`run_id_conflicts={}`；`cross_source_fid_groups=10` 无错误合并 ✅

## 八、测试结果

- 相关测试 `tests/test_cqdjy_adapter.py`（13 项）+ `test_m4_s3_recommendation_filter.py` 重庆块（4 项）：**53 passed**
- 全量套件：**2207 passed / 3 skipped**（3 skip 均为环境 symlink 权限，与本次无关；基线 2190 + 本轮 17 项）
- 本轮改动仅来源层（`cqdjy.py` + runner + fixtures + 测试 + CITY_TZ/_CITY_CANONICAL +1 行 + registry），零 Frozen Core / 全局分类 / 推荐规则改动

## 九、current_run 切换

**切换前**：`M4_S3_CURRENT/current_run.json` → `20261220-010631-408865`（local_today=2026-12-20，26 源）
**切换后**：`M4_S3_CURRENT/current_run.json` → **`20261220-020758-110836`**（local_today=2026-12-20，27 源）

**回读核验**：读取生产指针确认实际指向 `20261220-020758-110836`；新 delivery manifest 完整
（27 源、cqdjy 在 inputs、run_id_conflicts 空、local_today=2026-12-20）✅

**旧 delivery 保留**：`20261220-010631-408865` 及更早历史 delivery 全部保留，未删除历史数据 ✅

## 十、Git 交付

- 显式 `git add` 本次任务文件（不含其他 Agent 文件）：`chordins_core/sources/cqdjy.py`、`chordins_core/fixtures/cqdjy/*`、`scripts/run_cqdjy.py`、`scripts/m7_cqdjy_m4_isolated.py`、`scripts/m7_cqdjy_formal_publish_driver.py`、`tests/test_cqdjy_adapter.py`、`chordins_core/pipeline/{normalize,recommendation_filter}.py`、`chordins_core/sources/registry.py`、`tests/test_m4_s3_recommendation_filter.py`、本报告与复查报告
- `git diff --check`：通过
- commit → push 至 `origin/master`
- 最终验证 `HEAD == origin/master`

## 十一、Notion 同步

正式发布及 Git 交付完成后更新既有页面（仅更新既有页，不创建重复页；Notion 由 Owner/ChatGPT 后续同步，本报告不作已更新声明）：
1. **M7 阶段页**：记录重庆大剧院 `cqdjy` 正式发布结果（delivery `20261220-020758-110836`、+21 obs/+1 INCLUDED、27 源）与历史结论修正。
2. **来源覆盖与维护原则页**：更新重庆大剧院来源状态为 ACTIVE/已发布及维护信息，修正「cqdjy 停放页」历史误判。

## 十二、最终状态

- **`PUBLISHED`**：正式采集成功（run `48a1ab48...`）、正式 M4 发布（delivery `20261220-020758-110836`）、
  生产指针已原子切换并回读确认、非重庆零回归、票态/分类/身份边界符合规则、测试通过（全量 2207/3skip）、
  旧 delivery 保留、Git 提交并 push、`HEAD == origin/master`。

## 十三、未完成事项 / 交由 Owner

- 重庆真实交响新年音乐会（维也纳之声 01-01 等）被冻结分类器判 `None`（词表覆盖局限）——**非本轮范围**，待 Owner 单独决策是否扩展 `classify.py` 作曲词表（与武汉 whqt 同类遗留）。
- 重庆大剧院 `good/shows` 节目单 / 票价 / 演奏者等补充字段当前未在 adapter 提取（以 title 为节目文本）；如需可按"先发现后补充"后续完善（不作真实场次前置）。
- 后续阶段：重庆/武汉官方审批调查（第二阶段）、吴氏全国覆盖（第三阶段）、宁波/贵阳/温州新城市（第四阶段）尚未启动（遵守既定阶段顺序）。
