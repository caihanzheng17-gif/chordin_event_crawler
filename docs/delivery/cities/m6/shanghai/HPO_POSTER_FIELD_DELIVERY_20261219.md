# HPO 海报核验字段接入 + 隔离 M4 验证 — 2026-12-19

> 承接五场 HPO 海报**独立 Codex 视觉核验**结果，把三场（detail_id 93/96/97）已确认的
> 开演时间与场馆接入既有 P1–P6 证据体系，并推进**隔离 M4 验证**。92、95 保持 UNKNOWN。
> 本报告为 DP 端交付，**未切换正式 current_run、未写正式数据、未发布**。

---

## 一、海报 URL 恢复结果

四场（93/95/96/97）`poster_url` 原为 null，已按 **detail_id ↔ 官网 plan HTML DOM 同一
列表项**（同项含 `detail_1/NN.html` + 标题 + 日期 + 海报图 URL）恢复；不靠文件名/UUID
猜测、未重新下载、未读海报图。全部已回填进 `HPO_POSTER_VISUAL_VERIFICATION_20261219.json`：

| detail_id | 场次 | 日期 | 恢复的海报 URL |
|---|---|---|---|
| 92 | 悲喜同源【大师】余隆的俄罗斯之夜 | 2027-03-27 | `4b95e531-...ba5.jpg`（JSON 原已含） |
| 93 | 杨洋×帕胡德：金笛之夜（贝多芬200周年Ⅰ） | 2027-01-15 | `fdeddc12-09ab-4328-9f04-e01b47ddf086.png` |
| 95 | 四季无界【大师】帕格尼尼金奖之夜 | 2027-04-11 | `f6aded3f-75ad-482c-a86d-790917b98c8e.png` |
| 96 | 极致弦音 宁峰莫扎特小协 I | 2027-01-23 | `009d7048-32a1-45fb-9372-4bf878d1259c.png` |
| 97 | 极致弦音 宁峰莫扎特小协 II | 2027-01-24 | `1f223ac0-15c5-4272-89f3-4744c1bcde02.png` |

五条 URL 均成功恢复，无需保留 null。

## 二、三场六字段 Evidence Claims / Fact Assessment 接入

复用既有 P1–P6 机制（P2 `EvidenceStore` + P3 `FactAssessmentStore`，同一 SQLite，
**未新建独立证据库、未旁路 P1–P6**）。新脚本 `scripts/m7/hangzhou/hpo_poster_claim.py`（显式
`--json --db --now`，隔离运行）：

- 谓词：`poster_start_time` / `poster_venue`（海报层字段谓词，显式隔离于 Event 层）。
- 主体：`hpo:<detail_id>:field:<predicate>`（字段级主体，对齐 `program:<scheme>:<pid>:field:` 语义）。
- 每字段 `object_json` 保留：原始 HPO 场次标题 / 官方演出日期 / detail_id / 海报原始
  URL / 原始字段文字 `evidence_text` / 图片位置 `image_location` / 状态 `CONFIRMED` /
  核验来源 `independent_codex_visual` / 核验日期 `2026-12-19`。
- **92、95 的 UNKNOWN 字段不产生任何 Claim / Assessment**（不推断、不公设）。

接入结果（隔离证据库，幂等：重跑 Claim 零新增、零误关）：

| detail_id | 字段 | 值 | Claim | Assessment 状态/等级 |
|---|---|---|---|---|
| 93 | start_time | 19:30 | ✅ | PROBABLE / level 1 |
| 93 | venue | 杭州大剧院·音乐厅 | ✅ | PROBABLE / level 1 |
| 96 | start_time | 19:30 | ✅ | PROBABLE / level 1 |
| 96 | venue | 杭州大剧院·音乐厅 | ✅ | PROBABLE / level 1 |
| 97 | start_time | 19:30 | ✅ | PROBABLE / level 1 |
| 97 | venue | 杭州大剧院·音乐厅 | ✅ | PROBABLE / level 1 |
| 92 / 95 | start_time + venue | — | 0 Claim | — |

> 说明：P3 `assess()` 依赖 `confirmation_rules` 配置 `min_independent` 才升到
> CONFIRMED 等级；本批未配置该谓词门槛（按"未决数值显式保留"、不静默默认），故单条
> INDEPENDENT Claim 落到 PROBABLE。核验的 `CONFIRMED` 状态本身已记录于
> `object_json.status`。是否提升 P3 门槛待 Owner 决策。

## 三、五场 Event 构建与状态对照（隔离 M4）

改动：`chordins_core/sources/hpo_discovery.py::build_event_for` 读取
`SeasonEvent.start_time/.venue`（经既有 `RawCandidate` 进冻结链；Frozen Core / Event
V1.1 / classify / validate 未改）；`scripts/m7/hangzhou/run_hpo.py` 增加 `--verify-json`，按官方
日期写入 CONFIRMED 字段。隔离运行 today=2026-12-19：

| 场次 | 日期 | start_time | venue | music_scope | data_status | is_recommendable |
|---|---|---|---|---|---|---|
| 金笛之夜（93） | 2027-01-15 | 19:30 | 杭州大剧院·音乐厅 | CLASSICAL | **VERIFIED** | 1 |
| 宁峰 I（96） | 2027-01-23 | 19:30 | 杭州大剧院·音乐厅 | CLASSICAL | **VERIFIED** | 1 |
| 宁峰 II（97） | 2027-01-24 | 19:30 | 杭州大剧院·音乐厅 | CLASSICAL | **VERIFIED** | 1 |
| 余隆之夜（92） | 2027-03-27 | None | None | None | NEEDS_CHECK | 0 |
| 帕格尼尼之夜（95） | 2027-04-11 | None | None | None | NEEDS_CHECK | 0 |

对比基线（无 verify）：5 场全 NEEDS_CHECK / recommendable=0。注入后 93/96/97 三场
**进入 VERIFIED + CLASSICAL + recommendable**；92/95 因 UNKNOWN 保持 NEEDS_CHECK
（**未按"杭州大剧院是常用场馆"公设**）。

> 注：`venue` 经 `split_venue` 把 "杭州大剧院·音乐厅" 拆成 venue="杭州大剧院·" +
> hall="音乐厅"（因"音乐厅"命中 NCPA hall 表），基名带尾 "·"。功能上 venue 非空、
> VERIFIED 判定不受影响；该展示表观非本任务范围，未改 Frozen Core。

## 四、VERIFIED / CLASSICAL / is_recommendable / INCLUDED 变化

- **VERIFIED**：0 → 3（金笛之夜/宁峰 I/宁峰 II）。
- **CLASSICAL**：3 → 3（三场本来就是 CLASSICAL；92/95 仍非 CLASSICAL）。
- **is_recommendable**：0 → 3。
- **M4 INCLUDED 增量**（today=2026-12-19，30 天窗 → 至 2027-01-18）：
  * 金笛之夜（01-15）→ **INCLUDED**（在窗 + VERIFIED + CLASSICAL）。
  * 宁峰 I（01-23）/ 宁峰 II（01-24）→ VERIFIED + recommendable，但**窗外** →
    `OUTSIDE_WINDOW`，不入 INCLUDED。
  * 92/95 → 仍 NEEDS_CHECK / 不可推荐。
- **预期核对**：✅ 三场已确认进入后续验证（VERIFIED/recommendable）；✅ 两场缺
  时间+场馆保持待核验（NEEDS_CHECK）；✅ **未放宽 VERIFIED + CLASSICAL 推荐规则**
  （93 能 INCLUDED 仅因命中既有窗口 + 既有 VERIFIED AND CLASSICAL 门槛）。

## 五、测试结果

新增 `tests/m7/hangzhou/test_hpo_poster_claim.py`（4 项）覆盖：六字段写入+UNKNOWN 跳过、幂等
零新增零误关、Event 注入 VERIFIED vs NEEDS_CHECK、M4 窗口 INCLUDED/OUTSIDE_WINDOW。

全量：**2167 passed / 3 skipped / 3 failed**（3 failed 为 v18 `test_v18_*` **GBK
子进程解码前置失败**，已在基线 `git stash` 验证与本次改动无关；其余新测试全部通过、
零回归）。

## 六、已确认边界（Frozen Core / 正式库 / current_run）

- **Frozen Core**：未修改（仅源适配层 `hpo_discovery.py` 与 runner `run_hpo.py` 扩展）。
- **Event V1.1 / M4 推荐门槛**：未修改；VERIFIED + CLASSICAL 规则未放宽。
- **正式数据库**：`evidence_claims.db` 未写入（Claim/Assessment 写入隔离库，正式写
  待 Owner 单独授权）；无跨源自动合并；未改其他城市数据。
- **current_run / 正式数据发布**：未切换、未发布；HPO M4 隔离验证临时库不入 Git。

## 七、Git commit / push

源码改动（`hpo_discovery.py`、`run_hpo.py`）、新脚本（`hpo_poster_claim.py`）、新测试
（`test_hpo_poster_claim.py`）、核验 JSON（`HPO_POSTER_VISUAL_VERIFICATION_20261219.json`）
与本报告一并提交并 push。海报原始图 `_hpo_poster_20261219/`（二进制源料）不纳入提交，
留在工作树。**未触碰任何正式交付数据。**
