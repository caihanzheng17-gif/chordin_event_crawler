# M7-G 第三阶段：GZDJY 最小分页修复与隔离真实采集验证

- 日期：2026-12-13
- 性质：Owner 已授权的最小 Adapter 分页修复 + 隔离真实采集验证。**未修改 Frozen Core / Event V1.1 / 分类 / 推荐逻辑 / M4 / 城市配置**；未执行正式 M4；未生成正式 delivery；未切换 current_run；未 commit/push；未清理工作区；未更新 Notion。
- 隔离产物目录：`._m7g_gzdjy_fix/`（`fixed_catalogue_snapshot.json`、`fixed_build_summary.json`、`live*/audit/*.ndjson`）。

> 证据标注：【实】＝2026-12-13 实时请求/运行结果；【码】＝代码路径；【推】＝推断；【报】＝历史/报告。

---

## 一、上游报告与本阶段任务关系

- 第一阶段 `M7G_FORMAL_SOURCE_INPUT_COVERAGE_REVIEW_20261213.md`：把 GZDJY 识别为「值得关注但当时目录近空、未形成有效正式输入」的来源。
- 第二阶段 `M7G_GZDJY_REAL_EVENT_INCREMENTAL_VALUE_REVIEW_20261213.md`：修正第一阶段判断——官方目录**并非近空**；根因是 `PageSize>=20` 后端返回退化空信封，而 Adapter 默认 `PageSize=20`；以 `PageSize=5` 分页得到 **15 节目 / 34 场次 / 6 CLASSICAL+VERIFIED**。
- 第三阶段（本阶段）：不是重新寻找 GZDJY，而是**修复已定位的 Adapter 分页缺陷**，用真实采集证明「该来源能稳定提供真实具体场次」，并诚实回溯修正第一阶段判断。

连续理解：三阶段是同一来源的「发现→根因→修复验证」闭环，非孤立执行。

---

## 二、原始根因与最小代码改动

### 2.1 根因（第二阶段确认，本阶段复核）
- `searchV5` 后端：**`PageSize>=20` → 退化空信封 `rows=0, pages=0`**（仍声称 total=20）；`PageSize<=19` → 有真实数据【实】。
- Adapter `_DEFAULT_JSONDATA["PageSize"]=20` → 真实采集第一页即空 → runner 判 `ok_zero` 0 事件 →「目录近空」假象。

### 2.2 本阶段新增的重要发现：PageSize=10 也会漏数据
修复过程中用「PS=10 全扫 vs PS=5 全扫」交叉核对，发现**第二个分页缺陷**【实】：
- PS=5 → 3 页满 + 第 4 页空 = **15 唯一节目**（完整）。
- PS=10 → 第 1 页 10 条、**第 2 页退化空（pages=0）** 虽 total=20 → **仅 10 节目，漏 5 个**（24207/24243/24244/24248/24258）。
- ⇒ **可靠完整枚举只在 `PageSize=5`**。若只把 20 改成 10 会**静默遗漏**，绝不满足「不因分页异常遗漏节目」要求。

### 2.3 最小代码改动（`chordins_core/sources/gzdjy.py`）
1. 新增 `_WORKING_PAGE_SIZE = 5`（附实证注释），并作为默认页大小。
2. 新增 `_SearchPage` 数据类：`_parse_envelope` 除返回 rows 外携带 `total/pages/page_index/page_size` 元数据。
3. `_post_search` 返回 `_SearchPage`（沿用请求的 page/size）。
4. `fetch_discovery`：
   - 分页用 `_WORKING_PAGE_SIZE=5`；
   - **按「空页 or 无新唯一节目」终止，不依赖 total/pages**（§三-3）；
   - **第 1 页空而 total>0 ⇒ 抛 `GZDJYError`（诚实识读异常，非 ok_zero）**（§三-8）；
   - 按 `program_id` 去重，重复页/重复节目不产生重复 Event（§三-5/6/7）；
   - 新增 `fetcher` 注入缝（fixture/测试用，不影响在线路径）。
5. `build_*`/`discover`/`is_concert_category` 等 Event 语义**未改**。

---

## 三、分页协议及终止条件（修复后）

```
fetch_discovery():
  page = 1
  while True:
    result = POST searchV5(PageIndex=page, PageSize=5)
    rows = result.rows
    if page == 1 and not rows AND total>0:  RAISE GZDJYError (degenerate/anomaly)
    if not rows:           break            # clean empty terminal page
    for program in discover(rows):
        if program_id seen: skip           # dedup
        else: add; new++
    if new == 0:           break            # no new unique -> stop
    page += 1
```

- 终止条件：**干净空页** 或 **无新唯一节目**；**不依赖 `total`/`pages`**。
- 异常处理：HTTP 非 200 / 无 `<string>` 信封 / 内层 JSON 解析失败 / 信封结构异常 → 抛 `GZDJYError`（`_parse_envelope`）；第 1 页空+total>0 → 抛（退化解）。**均不误报 ok_zero**【码】。
- 去重层次：**在 Discovery 层**按 `program_id`（发现身份）去重，与下游 event_id/快照分离；不靠下游重复掩盖【码】。

---

## 四、测试覆盖与测试结果

新增 11 个分页测试到 `tests/test_gzdjy_adapter.py`（原有 27 个保留），覆盖：

| 覆盖点 | 测试 |
|---|---|
| 多页正常返回 + 最后一页不足 PageSize | `test_pagination_multi_page_and_last_page_short` |
| 空页终止 | 同上（page3=[] → 干净终止） |
| total/pages 与实际不一致（total=999） | `test_pagination_stops_when_total_pages_inconsistent` |
| 重复节目/重复页去重 | `test_pagination_dedup_repeated_programmes_and_repeat_page` |
| 干净空目录（total=0）→ 空返回无异常 | `test_pagination_clean_empty_catalogue_ok` |
| **退化空信封（第1页空+total>0）→ 抛非 ok_zero** | `test_degenerate_empty_envelope_on_page1_raises_not_ok_zero` |
| HTTP 异常 → 抛非 ok_zero | `test_http_error_raises_not_ok_zero` |
| 畸形信封解析异常 → 抛非 ok_zero | `test_malformed_envelope_raises_not_ok_zero` |
| 信封元数据（total/pages）正确上抛 | `test_parser_flags_degenerate_empty_envelope_metadata` |
| 分页用页大小 = 5 | 断言 `fetcher.calls` 全部 size=5 |

**结果**：
- `tests/test_gzdjy_adapter.py`：**38 passed**【实】。
- 全量回归：**2006 passed, 3 skipped**（3 个 skip 为 symlink 权限环境问题，与本次改动无关）【实】。

测试验证的是**完整分页结果**与**异常=异常**，不只是请求参数。

---

## 五、隔离真实采集结果

用修复后 Adapter 对官方接口做隔离真实采集（独立 audit 目录 + 独立 SQLite，未写正式）：

- 运行（runner，`--real --today 2026-12-13`）：`run_gzdjy` 不再 ok_zero，**记录 6 事件**（音乐会预滤后的 6 条：再别康桥 12-25 / 马里奥 01-01 / 音乐剧明星×3 / 维也纳皇家爱乐 01-10）。
- 其中 **2 条 recommendable**（再别康桥 12-25 + 马里奥 01-01，CLASSICAL+VERIFIED）。
- ticket 全部 **UNKNOWN**【实】。

> 注：runner 的「音乐会」分类预滤只取 `音乐会` bucket 节目，故只捕获该子集的 2 条可推荐；完整目录的可推荐集见 §六（6 条），两者不冲突——预滤是采集范围决策，非推荐资格上限。

`fetch_discovery`（修复后）在线完整枚举：**15 唯一节目**【实】，与第二阶段基线一致。

---

## 六、与第二阶段基线（15/34/6）对照

用修复后 Adapter 对全目录（不预滤）构建 Event：

| 指标 | 第二阶段基线 | 第三阶段实测 | 一致性 |
|---|---|---|---|
| 唯一节目 | 15 | **15** | ✅ 一致 |
| 未来具体场次 | 34 | **34** | ✅ 一致 |
| CLASSICAL+VERIFIED | 6 | **6** | ✅ 一致 |
| 唯一可推荐 event_id | — | **6** | ✅ 无重复 |

**6 个增量场次逐一复核（全部成立，均为 广州大剧院，GSO/星海零覆盖）**【实】：
| 事件 | 日期时间 | venue/hall |
|---|---|---|
| 【艺生活】乘着音乐游世界…音乐会版 | 2026-12-25 19:30 | 广州大剧院/实验剧场 |
| 2027广州新年音乐会·布达佩斯协奏交响乐团 | 2026-12-31 19:30 | 广州大剧院/歌剧厅 |
| 2027广州新年音乐会·布达佩斯协奏交响乐团 | 2026-12-31 22:30 | 广州大剧院/歌剧厅 |
| 沉浸式喜歌剧《丽塔》 | 2026-12-31 19:30 | 广州大剧院/实验剧场 |
| 沉浸式喜歌剧《丽塔》 | 2026-12-31 22:30 | 广州大剧院/实验剧场 |
| 贝音回响 马里奥·阿隆索·爱列钢琴音乐会 | 2027-01-01 19:30 | 广州大剧院/实验剧场 |

**ticket 状态保持 UNKNOWN**（全部），未升级、未捏造 ON_SALE【实】。

**遗漏/重复**：无遗漏（15 齐全）；无重复 Event（6 个唯一 event_id）【实】。

**分类变化**：无——与第二阶段一致（24244/24246/24248/24258 → CLASSICAL，其余如实）。**未硬编码、未过滤、未改分类**；数字来自真实运行产物【实】。

---

## 七、对第一阶段 GZDJY 来源状态判断的修正

1. **第一阶段为何认为未形成有效正式输入**：当时（及历史真实运行）用默认 `PageSize=20` 采集 → 后端退化空信封 → `ok_zero` 0 事件 → 判定「目录近空、无有效供给」——**该判断基于读取缺陷，非官方真实状态**（【推】+ 第二阶段/本阶段实证）。
2. **真正根因**：**Adapter 分页参数缺陷**（默认页大小触发后端 `PageSize>=20` 退化空信封；进一步实证 `PageSize=10` 也会漏），**非官方目录无数据**【实】。
3. **修复后技术状态**（明确分层，不越级）：

| 状态层 | GZDJY |
|---|---|
| 官方来源已发现 | ✅ |
| Adapter 已实现 | ✅（既有） |
| Adapter 已修复（分页缺陷） | ✅（本阶段） |
| 真实采集验证通过 | ✅（隔离，15/34/6） |
| **已进入正式 M4 输入** | ❌ **未进入** |
| **已进入正式交付** | ❌ **未进入** |

4. **不得因本阶段修复成功而声称 GZDJY 已入正式 M4/交付**：正式 M4 输入准备 / 执行 / delivery / 指针切换均**未授权、未执行**，属下一阶段 Owner 决定。
5. **第一阶段其他来源结论保持不变**（TJYY8 / HK Phil 已正式，CPO/NJSJY 等判断不重新审计）。

---

## 八、对正式来源输入的增量价值结论

- **修复后 GZDJY 可稳定提供真实具体场次**：15 节目 / 34 场次 / 6 CLASSICAL+VERIFIED（全为广州大剧院，GSO/星海零覆盖）→ **真实增量、不重复**【实】。
- **若正式接入**：6 条可推荐在今日（12-13→01-12）窗口内全部可 INCLUDED；ticket 全 UNKNOWN（不计 on_sale）。属「广州大剧院」venue 的净新增覆盖。
- **建议**：**值得进入正式来源接入评估**，但须经 Owner 单独授权正式 M4 输入准备（非本阶段职责）。本阶段修复是其前置技术条件，已满足。

---

## 九、未解决问题及风险

1. **后端分页不稳定风险**：`PageSize>=10` 会退化漏数据，`total` 恒报 20（与实际 15 不符）。本阶段以 PS=5 规避并实测完整；但对后端**任何分页参数变化仍敏感**。建议正式接入时以 PS=5 且保留「空页+total>0 异常」守卫；未来若需更高并发/更少请求，需另验证后端稳定性。
2. **runner 分类预滤范围**：生产 runner 只取「音乐会」bucket → 捕获 2 条可推荐，而完整目录可推荐 6 条（另 4 条在 艺意·居家/歌剧 等 bucket）。当前 runner 行为属**既有范围决策**，是否调整 prefilter 以纳入 `歌剧/艺意·居家` 中可推荐项，属未来设计决策（本阶段不改语义）。
3. **ticket 恒 UNKNOWN**：per-scene `GetStrPriceInfoByTicketId` 仍空，ON_SALE 无法获得（保持如实 UNKNOWN）。
4. **C 类古典场次（24207/24204）**：详情无曲目块→NEEDS_CHECK，取决于官方补曲目。
5. **夹具漂移**：`searchV5_all.json`（16 条）与当前实时 15 条节目集不同——离线 fixture 反映 2026-12-02 快照，实时以本阶段 15/34/6 为准；测试不做硬编码比对实时集。

---

## 十、明确声明

**未执行**：正式 M4（`run_m4_s3_recommendations` / `publish`）；正式 delivery 生成；`current_run`/任何正式指针切换；Git commit / push / rebase / amend / reset；Notion 同步；清理既有工作区/历史产物。
**已执行**：GZDJY Adapter 最小分页修复（`chordins_core/sources/gzdjy.py`）+ 新增分页测试 + 全量回归（2006 pass）+ 隔离真实采集（15/34/6）+ 证据存档（`._m7g_gzdjy_fix/`）。
**未改动 Frozen Core / Event V1.1 / 分类规则 / 推荐逻辑 / M4 / 城市配置**。

---

## 十一、停止条件

报告完成，已停止。等待 Owner Review。正式 M4 输入准备 / 执行 / delivery / 指针切换 / Git / Notion 均待验收通过后另行决定。
