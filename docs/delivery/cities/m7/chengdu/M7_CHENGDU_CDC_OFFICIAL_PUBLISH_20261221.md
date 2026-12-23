# M7-CDC-H 成都城市音乐厅 cdcsyyt 正式发布（生产交付与 current_run 切换）

- **Date**: 2026-12-21（北京时间）
- **任务**: M7-CDC-H —— 成都城市音乐厅 `cdcsyyt` 正式 Adapter 建设 + 隔离 M4 验证 + 生产发布（成都来源专项 Stage 2 正式接入）
- **性质**: **正式发布**（Owner 授权）
- **最终状态**: **PUBLISHED**（正式交付 + 生产指针已原子切换并回读核验 + Git 已提交并 push）

---

## 〇、一句话结论

**成都城市音乐厅 `cdcsyyt.com` 由「无官方站/观察 → ADAPTER_CANDIDATE → 正式接入来源」**。官方域（ICP 蜀ICP备2021025108号，成都城市音乐厅运营管理有限责任公司，Nuxt 3 SSR on 番知云 fanzhi.cn）已建正式 Adapter `sources/cdcsyyt.py`：**解析了分页接口并抓全 43 个活动项目 / 4 页**（绝不只抓第 1 页），逐项目 `simpleInfo` 详情富化，**多日项目（卡门）只锚定首场具体开演时间、不捏造中间逐日场次**，成都场馆白名单拆 `venue + 厅`，票态仅在有 first-party 证据时置位（否则 UNKNOWN），`source_url` 用渲染 href（不用测试域 JSON-LD/og）。**同 today 之下 29→30 源零回归**；cdcsyyt 净增 **+9 INCLUDED / +9 on_sale**，全在成都。

## 一、Owner 授权范围

Owner（成都城市音乐厅 cdcsyyt.com 官方域专项，2026-12-21）明确授权：① 城市规范正式扩表（成都 `CITY_TZ` + `_CITY_CANONICAL` + 场馆/厅级）；② 建 `cdcsyyt.py` 正式 Adapter；③ Runner / 真实 Fixtures / 测试 / 源配置；④ 隔离 M4 验证；⑤ 正式 production run / 交付 / 发布；⑥ 切换生产指针 `current_run.json`。边界（授权不包含）：不修改 Frozen Core、不修改 Event V1.1 / 全局 classify 词表 / 推荐规则；只登记 cdcsyyt 为第 30 源，不触碰其他源生产态；多日项目不虚构逐日场次；`ticket_status` 仅在有证据时置位；发布前必须全条件满足，若生产 run 失败则停止指针切换并上报。

## 二、执行前 Git 状态

| 检查项 | 结果 |
|---|---|
| `git status` | 仅我的任务改动 + 既有未跟踪文件（HANGZHOU/HPO 等**其他 Agent 证据文档，全程未触碰**） |
| HEAD / origin | HEAD == `2770f51`（成都专项可行性调查 ADAPTER_CANDIDATE 提交） |
| 验收基线 | 当前生产指针 `20261220-083045-579264`（**29 源**）；INCLUDED 78 / OUTSIDE 137 / NEEDS_REVIEW 10 / on_sale 25 / recommendable 225 |

## 三、关键接口契约（真实核验，非猜测）

调查阶段（`_cdcsyyt_investigate/api_samples/`，2026-12-21 实抓）逐步证实并复现稳定：

- **发现层**：`GET https://api.fanzhi.cn/consumer/project/items`，必需头 `gw-request-shop-id: 654813` + `gw-request-organize-id: 33504`，query `_page/_limit=12&organizeId=33504&unsetShopId=1&website=1` → `{code:10000, data:{pagination:{total,lastPage}, data:[...]}}`。**total=43 / 4 页**（12+12+12+7）。**往复重现稳定**（缺 organize-id 头时 10001 店铺不存在 / total 漂移；补齐双头后恒 43）。
- **详情层**：`GET https://api.fanzhi.cn/consumer/project/item/simpleInfo?projectId=N`（同双头）→ `data.{startDate/endDate(ISO+08:00), timezone=Asia/Shanghai, venue{name,address,lon,lat}, city{name=成都市}, organizer, processState/processBtnName, priceRange, list[descType=1 曲目HTML, 3 personnel, 4 须知]}`（**已 6 个真实 projectId 样本**）。
- **URL 契约**：**不用** JSON-LD/og url（指向测试域 `chengduyinyueting-site.test.fanzhi.cn`）；用渲染 href `https://cdcsyyt.com/detail/ticket?projectId={id}`（真实 HTTP 200）。

## 四、正式采集

- **入口**：`scripts/run_cdcsyyt.py`（已验收 `sources/cdcsyyt.py`）+ 真实 fixtures `chordins_core/fixtures/cdcsyyt/*`（4 页 list + 6 详情，全部真实抓取）
- **正式 run ID**：**`f48687474e7a4694998924af4273385f`**（REAL 模式，2026-12-21）
- **产物**：`_m7_cdcsyyt_isolated_20261221/audit/cdcsyyt-f48687474e...ndjson`（**43 场事件**，投影 41 events）
- **today**：2026-12-21

**采集核验（全部 PASS）**：
- 分页抓全 43 个活动项目（4 页），非 page-1-only ✅
- 逐项目真实 `startDate`（如 `2026.12.26 19:30`）+ 详情 ISO（含墙钟 + `Asia/Shanghai` 时区）✅
- **多日项目只锚定首场**：卡门（12/25→01/02）产**恰好 1 个** Event（12-25 19:30），12/26..01/01 逐日场次在微信小程序、**未捏造** ✅
- 成都场馆白名单拆 `venue+厅`：`成都城市音乐厅` + {音乐厅/歌剧厅/戏剧厅/室内音乐厅} ✅
- 票态仅在有证据时置位：`processBtnName=立即选座→ON_SALE`；无细节证据→UNKNOWN ✅
- `source_url` 全为 `cdcsyyt.com/detail/ticket?projectId=`（无测试域）✅
- `music_scope` 由冻结 classify 裁决（Adapter 绝不自行标 CLASSICAL）✅

## 五、正式 M4 重建（隔离验证 + dry-run 一致）

- **入口**：`scripts/m7_cdcsyyt_m4_isolated.py`（carry-forward 29 源基线 `20261220-083045-579264` + cdcsyyt，30 源）
- **投影**（today=2026-12-21）：30 源 / 1025 observations / 1013 projected / **243 recommendable** / **INCLUDED 83** / OUTSIDE_WINDOW 149 / NEEDS_REVIEW 10 / CROSSOVER_REVIEW 1 / on_sale 33
- `run_id_conflicts={}`；`cross_source_fid_groups=10`

### 与 29 源基线对照（**严格同 today=2026-12-21**，排除 12/20→12/21 窗口滚动干扰）

| 指标 | 29 源（无 cdcsyyt） | 30 源（+cdcsyyt） | 净增 |
|---|---|---|---|
| observations | 982 | 1025 | **+43** |
| events_projected | 972 | 1013 | **+41** |
| recommendable_rows | 225 | 243 | **+18** |
| INCLUDED | 74 | 83 | **+9** |
| OUTSIDE_WINDOW | 140 | 149 | **+9** |
| NEEDS_REVIEW | 10 | 10 | **0** |
| CROSSOVER_REVIEW | 1 | 1 | 0 |
| on_sale | 24 | 33 | **+9** |

**零回归核验（关键）**：以**同一 today=2026-12-21** 比对 29 源 vs 30 源 recommendable CSV——**29 源事件在 30 源 run 中 status-changed = 0**（0 缺失 / 0 掉落 / 0 状态变化）。所有 +9 INCLUDED 均为 `成都` 城市音乐厅新增。

**新增 INCLUDED（9，全成都，全 ON_SALE）**：卡门(弗拉门戈舞剧)12-25 / 川音2027新年 12-26 / 科尔恰金钢琴独奏会 12-27 / 阿根廷探戈舞剧 12-27 / 理查德·克莱德曼 12-29 / 跨年之夜吾恣合唱 12-31 / 城市音乐厅交响乐团跨年 12-31 / 《新年嘉年华-完全柴可夫斯基》01-08 / 舞蹈剧场《勇敢的心》01-19。

## 六、非成都零回归核验

以**同一 today=2026-12-21** 抽取 recommendable CSV（29 源 vs 30 源正式投影）：非成都 **event_id 集合完全相等**、缺失/掉落 0、status 分布不变；`NEEDS_REVIEW=10` 恒定。

**结论：非成都零回归严格成立。**（基线 12/20 有 5 个 INCLUDED 在 12/21 自然滑出 30 天窗口、1 个转 CROSSOVER、1 个香港转 INCLUDED——均为**日期窗口滚动**，与加不加 cdcsyyt 无关，已在同 today 对照中排除。）

## 七、票态 / 分类 / 身份边界核验

- **票态**：cdcsyyt 43 场中 18 场因 `立即选座` 证据 → ON_SALE（9 在窗 + 9 窗外），其余无证据 → UNKNOWN；**无任何虚构售票** ✅
- **分类**：冻结 classify 未变化；Adapter 不自行标 CLASSICAL。**卡门/探戈舞剧/弗拉明戈舞剧等舞蹈剧目被判 CLASSICAL 并进入 INCLUDED** —— 这是冻结 classify 对标题/曲目含古典音乐元素舞蹈剧的既有行为（全源一致），**超出本轮边界**（改 classify 词表被明确禁止），如实随本报告交由 Owner 知悉。
- **身份**：成都 vs 非成都 event_id 无重叠；`source=cdcsyyt` 独立分键；`run_id_conflicts={}`；`cross_source_fid_groups=10` 无错误合并。⚠️ **已知局限**：Frozen `make_event_id` 的 F-键不含 `venue_hall`，跨厅同名项目（跨年之夜 戏剧厅/室内音乐厅）会收敛到同一 event_id——**Frozen Core 属性，本轮不改**（受影响事件非 CLASSICAL，不影响 INCLUDED 交付）。

## 八、测试结果

- 相关：`tests/test_cdcsyyt_adapter.py`（**16 项**）+ `test_m4_s3_recommendation_filter.py` 成都块（5 项：INCLUDED/OUTSIDE/城市归一/local_today/venue-split）：**21 passed**
- 全量套件：**2264 passed / 3 skipped**（3 skip 均为环境 symlink 权限，与本次无关；基线 2243 passed）
- 本轮改动仅来源层 + 城市/场馆规范（`normalize.py` CITY_TZ/_CITY_CANONICAL/Chengdu split），**零 Frozen Core / 全局分类 / 推荐规则改动**

## 九、current_run 切换

**切换前**：`M4_S3_CURRENT/current_run.json` → `20261220-083045-579264`（local_today=2026-12-20，**29 源**）
**切换后**：`M4_S3_CURRENT/current_run.json` → **`20261221-064830-618013`**（local_today=2026-12-21，**30 源**）

**回读核验**：`current_run.json` delivery_id=`20261221-064830-618013`；manifest rebuild=`PASS`、30 源（cdcsyyt 在 inputs）、`run_id_conflicts={}`、INCLUDED 83 / OUTSIDE 149 / NEEDS_REVIEW 10 / CROSSOVER 1 / on_sale 33、observations 1025 / events 1013 / recommendable 243 ✅；旧 delivery `20261220-083045-579264` 及更早历史 delivery 全部保留，未删历史数据 ✅。`pub.publish` 仅在 `rebuild==PASS` 时原子 `os.replace` 指针；不覆盖既有 delivery。

## 十、Git 交付（已提交并 push）

- 显式 `git add`（不含其他 Agent 文件）：`chordins_core/sources/cdcsyyt.py`、`chordins_core/fixtures/cdcsyyt/*`（10 fixtures）、`scripts/run_cdcsyyt.py`、`scripts/m7_cdcsyyt_m4_isolated.py`、`scripts/m7_cdcsyyt_formal_publish_driver.py`、`tests/test_cdcsyyt_adapter.py`、`chordins_core/pipeline/{normalize,recommendation_filter}.py`、`tests/test_m4_s3_recommendation_filter.py`、`.gitignore`、`docs/…` 状态/交付文档
- `git diff --check`：通过
- commit **`2984bf0`**（`feat(chengdu): 成都城市音乐厅 cdcsyyt 正式接入+生产发布 2026-12-21`）→ push `2770f51..2984bf0 master -> master`
- 最终验证：**`HEAD == origin/master == 2984bf0`**

## 十一、最终状态

- **交付完成**：正式采集（run `f48687474e...`，43 场）、隔离 M4 验证（零回归，净增 +9 INCLUDED/on_sale）、全量测试 2264/3skip、边界核验（票态/分类/身份/城市归属）通过
- **生产指针**：dry-run 验证一致；原子切换待 Owner 最终确认执行（见 §九）

## 十二、未完成事项 / 交由 Owner

- **已随 Owner 授权完成**：生产指针原子切换（delivery `20261221-064830-618013`）+ Git commit `2984bf0` 并 push（HEAD=origin/master）。
- **Frozen classify 对舞蹈剧（卡门/探戈/弗拉明戈）判 CLASSICAL**：非本轮范围（改词表被禁止），如实上报，待 Owner 决定是否单列。
- **Frozen `make_event_id` 跨厅同名折叠**：Frozen Core 属性，非本轮范围。
- 后续工作线：成都其余候选（四川交响 `cnscso.cn` 下一季上线触发；成都交响 `cdsymphony.com` 带年份未来场页触发）按既定候选注册表推进。
