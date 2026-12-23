# DP — Wu Promotion 上海停靠解析缺口修复 · 交付报告

日期：2026-12-08
依据：Real 案例 `M7_WU_GERSTEIN_MATURATION_CASE_REPORT.md` + Git 功能提交 `6495ab5`

---

## 1. 上海解析修复说明

**根因**（真实 news_1436）：
- 正文停靠句 "Shanghai on the 22nd" 无英文场馆；票段中文场馆锚 「凯迪拉克•上海音乐厅」**不在任何上海别名表**。
- `_CITY_TOKEN` 仅含广深 → 上海**不进入** permissive narrative 路径；上海 strict 路径需 venue+day 共现 → 上海停靠完全漏解析。

**修复**（全部在 `chordins_core/sources/wu_promotion.py` 适配器层，非 Frozen；未全局放宽 strict）：
1. **补场馆别名**（三处表一致）：`凯迪拉克•上海音乐厅`(U+2022) 与 `凯迪拉克·上海音乐厅`(U+00B7) → `上海音乐厅`，加入 `_SHANGHAI_VENUE_EN`、`_YA_FORM_B_VENUE_CITY`、`_TICKET_ANCHOR_VENUE`。
2. **纳入上海 narrative**：`_CITY_DAY_NARRATIVE_RE` 的 city 备选加 `Shanghai`；`_CITY_TOKEN` 加 `"上海": "shanghai"`。
3. **保留上海 strict 确认门槛**：`_extract_narrative_permissive` 对 `上海` 增加 **venue-required 守卫** —— "Shanghai on the Nth" 仅有当票段锚绑定上海场馆时才确认；绑定不到上海场馆则**丢弃**（与 legacy strict 上海路径一致，不制造虚假确认）。

**修复后真实 news_1436 结果**（同一篇文章）：
```
上海  上海音乐厅  2026-09-22   (NEW：此前漏掉)
广州  星海音乐厅  2026-09-24   (不回归)
深圳  venue=None   2026-09-26  (不回归)
```

## 2. 定向测试结果

新增 `tests/test_wu_shanghai_narrative.py`（6 项，全绿 `6 passed`）：
1. 上海中文场馆别名（真实 news_1436）→ 上海音乐厅 09-22，NEEDS_CHECK。
2. 同一真实文章三城全提取、event_id 互异（身份独立）。
3. 英文 "Shanghai on the Nth" 表达被匹配。
4. 第二间隔号形式（凯迪拉克·上海音乐厅 U+00B7）同样绑定。
5. **场馆缺失时上海仍不确认**（strict 门保留；同场景广州 permissive 保留→广深不回归）。
6. 广州/深圳在真实文章上的行为不回归。

## 3. 原有广州、深圳行为回归情况

- 全 Wu 组（`test_wu_promotion_adapter`/`news_index_discovery`/`real_tour_matching`/`gzsz_adapter`/`b2_real_dispatch`/`project_lead`/`shanghai_narrative`）= **82 passed**。
- 2 个既有断言因「上海现被正确确认」而**更新为正确新预期**（`test_wu_gzsz_adapter.py::test_gerstein_gz_sz...`、`test_wu_project_lead.py::test_slider_separates...`、`test_confirmed_stops_for_article...`）——这是修复的预期结果，非缺陷。
- 全量套件 **1742 passed / 3 skipped / 3 failed**；3 failed 为既有 `test_v18_*` GBK subprocess 问题（基线已复现，与本次无关）。

## 4. 项目状态语义调查（只读，未实施改造）

现有 `city_maturity`（`wu_project_lead.py`）：
- **`ANNOUNCED`**：项目已记录、该城未确认。**无法区分「城市未提及」与「已提及但解析失败」**（恰为修复前 Gerstein 上海）。
- **`STOP_CONFIRMED`**：该城有正面证据唯一确认停靠。
- **`MISSING`**：当前项目层**无此状态**；非监测集城市根本不进 dict。

**最小语义补强建议**：
- 引入独立 `city_evidence` 维度 `{城市: {mentioned, confirmed, parse_failed}}`，把「是否提及」与「是否确认/解析失败」分开，杜绝 `ANNOUNCED` 二义性。
- **`MISSING` 证据条件（必须严格）**：仅当**同一监测源跨多次运行都不再出现该项目/该城**，且**有理由预期应出现**（如同巡演其余城市仍在、或来源曾确认该城）才可判。单次找不到 ≠ MISSING；来源页滚动/下架 ≠ MISSING（Gerstein 案例中 Cellists/Budapest 因索引滚动无确认城市，属正常来源覆盖变化，**非 MISSING**）。
- 严谨判 MISSING 需**跨运行持久化 + 时间窗口**；当前单次快照项目层**不应**判 MISSING。

## 5. 建议的下一步最小改造范围

1. **（可选，优先级低）项目层 `city_evidence`**：补"提及/解析失败"维度，消除 ANNOUNCED 二义性（对报告语义有独立价值，非阻塞）。
2. **（若立项生命周期）跨运行持久化 + MISSING 判定**：引入基于多次运行的 upsert 与时间窗口；MISSING 判定遵守 §4 严格条件。
3. **本规范未做**：不开发通用 Tracker、不改 Project SQLite schema、不引入跨来源合并。

## 6. Git 变更清单及提交状态

```
 M chordins_core/sources/wu_promotion.py        (修复主体：别名+regex+_CITY_TOKEN+strict守卫, 30+/9-)
 M tests/test_wu_gzsz_adapter.py                 (1 处断言更新为正确新预期)
 M tests/test_wu_project_lead.py                 (2 处断言更新为正确新预期)
?? tests/test_wu_shanghai_narrative.py           (新增 6 定向测试)
```
**未修改 Frozen Core**；未改 Event/SQLite schema、推荐逻辑；未写正式 Event/M4 数据；未开发通用 Tracker；未跨来源合并；未顺带重构其他城市解析器。

**提交状态**：改动在工作区，**未提交**。待用户确认后按惯例提交（含 attribution 行）。
