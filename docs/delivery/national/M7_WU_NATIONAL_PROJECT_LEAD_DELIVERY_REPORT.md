# DP — Wu Promotion 全国项目发现能力建设 · 交付报告

日期：2026-12-08
范围：仅推进 Wu Promotion 全国巡演、艺术家及早期项目发现能力建设（不重新开展全国来源审查）。

---

## 一、原有能力与实际缺口

### 原有能力（检查现状所得）
`sources/wu_promotion.py` 已是成熟的、多城市的 Wu 适配器：
- **Discovery 表面已覆盖全国**：`parse_homepage_windows` 从首页 "Tour Dates" slider 解析出 **24 个全国巡演项目窗口**（`Kirill Gerstein China Tour`、`Wiener Philharmoniker 2026 China Tour`、`The 12 Cellists…` 等，覆盖全国而非仅上海）；`parse_news_index` 从官方 `/en/news` 索引动态发现文章。
- **多城市场次提取已实现（V1.5-B4-S1）**：`build_events_from_article(..., cities=("上海","广州","深圳"))` 每个城市独立产出停靠点 Event（上海 strict + 广州/深圳 permissive）。
- `scripts/run_wu_promotion.py` 已把上述场次通过 `audit_log → NDJSON → sqlite_store` 送进 Event/M4 推荐链。

### 实际缺口（本次建设的目标）
现有**只有"场次 Event"一层**，**没有"全国巡演项目线索"层**：
1. 全国巡演项目本身（tour project，如某艺术家的一轮中国巡演）**不作为独立线索长期保存**——它只在场次存在时随 Event 短暂出现。
2. **项目线索与具体场次没有分离**：证据不足的城市停靠（如仅公告、无 venue/无 anchored day）会被静默丢弃，全国项目线索随之丢失；同一巡演跨城市的成熟度没有被独立跟踪。
3. 没有"牵头项目 → 按城市成熟度 → 具体场次确认"的生命周期建模。

这正是任务 §二.4 要求补上的四条：项目线索可长期保存 / 同一巡演按城市独立跟踪成熟度 / 线索不成可推荐 Event / 场次经真实证据确认后才进 Event。

---

## 二、实际实施的修改

新增 **3 个文件 + 1 行既有测试路径修复**（零生产代码改动、未触碰任何既有模块）：

| 文件 | 类型 | 说明 |
|---|---|---|
| `chordins_core/sources/wu_project_lead.py` | 新增 | 全国项目线索发现 + 按城市成熟度建模 + **独立** project-lead SQLite 存储 |
| `scripts/run_wu_project_lead.py` | 新增 | 独立 run 入口（离线/--real），产出项目线索 SQLite，**绝不经 Event/M4 推荐链** |
| `tests/test_wu_project_lead.py` | 新增 | 11 个定向测试（见 §四） |
| `tests/test_wu_news_index_discovery.py` | 修改 1 行 | 修复既有 `_SCRIPTS` 相对路径 bug（`..\\..\\scripts` → `..\\scripts`，详见 §五） |

### 核心设计（最小、不违反约束）
`wu_project_lead.py` 提供：
- **项目线索发现** `discover_project_feed(home_html, news_articles)`：
  - 主来源 = 首页 slider 全部 24 窗口 → 每个窗口 = 一个全国项目线索（artist + 巡演窗 + 首页来源）。
  - 补充 = `/en/news` 文章：能 `match_tour_window` 匹配到窗口的文章，**以窗口 group 为权威身份**归并到对应项目（同一巡演 = 一个项目，不重复），并按其真实确认的停靠城市写入 `STOP_CONFIRMED`；其余请求城市保持 `ANNOUNCED`。
  - 匹配不到窗口的公告文章（如 Shenzhen Verbier 2027 系列）作为独立"公告项目"记录，**不臆造日期窗口**。
- **按城市成熟度**：每项目 `city_maturity{城市: 阶段}`，阶段 ∈ `ANNOUNCED`（已公告、该城暂无确认停靠）/ `STOP_CONFIRMED`（该城已有经证据确认的停靠）。
- **场次确认复用 adapter 证据门** `confirmed_stops_for_article`：只调 adapter 的 `extract_stop_events`（它只在正面证据下产生候选——venue-anchored day 或 permissive GZ/SZ city+day），**只读城市确认信号，绝不构建 Event**。项目线索永不成为 Event。
- **独立持久化** `ProjectTrackerStore`：自有 `project_leads` 表（不改 core SQLite schema），按稳定 key upsert，重复运行 `first_seen` 保留、`last_seen` 推进 → 早期线索长期保存。
- **诚实守卫** `_window_iso`：跨月窗口（如 `2026.3.27 - 4.4`，adapter 的 `TourWindow.end_day` 仅含裸 day 无目标月）的 end 边界置 `None`，绝不自造错误月份。

离线真实 fixture 验证：发现 **27 个全国项目**，城市成熟度正确（Khatia→沪穗深、Gerstein→穗深、12 Cellists→沪穗、Budapest→沪；Verbier 2027 公告项目无窗口）。

---

## 三、全国项目发现与跨城市处理结果

离线（`fixtures/wu_promotion`，真实抓取页）：
- **发现 27 个全国巡演项目线索**并存库（含首页 slider 24 窗口 + Verbier 2027 系列等无窗口公告项目）。
- **同一巡演 = 一个项目**：窗口与文章流按窗口 group 归并，无重复 key。
- **按城市独立成熟度**：
  - `Khatia Buniatishvili`（2026-11-11..23）→ 沪/穗/深 STOP_CONFIRMED
  - `Kirill Gerstein`（2026-09-16..27）→ 穗/深 STOP_CONFIRMED，沪 ANNOUNCED（该城无停靠）
  - `The 12 Cellists`（2026-07-01..10）→ 沪/穗 STOP_CONFIRMED，深 ANNOUNCED
  - `Budapest Festival Orchestra`（2026-03-27..）→ 沪 STOP_CONFIRMED
  - 其余无场次文章的项目全部 ANNOUNCED（如 Yuja Wang、Jan Lisiecki 等，真实无停靠证据则不臆造）。
- **项目线索 ≠ Event**：全部只进独立 project-lead SQLite，程序显式注明"项目线索绝不成为 Event；具体场次 Events 继续由 run_wu_promotion.py 原路径处理"。

---

## 四、测试结果及未覆盖情形

```
tests/test_wu_project_lead.py            11 passed   (新增定向测试)
tests/test_wu_news_index_discovery.py    11 passed   (修复路径后全绿)
tests/test_wu_promotion_adapter.py        24 passed   (既有，无回归)
tests/test_wu_gzsz_adapter.py             -- passed
tests/test_wu_b2_real_dispatch.py         -- passed
tests/test_wu_real_tour_matching.py       -- passed
全量 pytest：1736 passed / 3 skipped / 3 failed
```

- 新增 11 个定向测试覆盖：线索不为 Event / slider 分离 ANNOUNCED 与 STOP_CONFIRMED / 按城成熟度独立 / 同巡演单项目不重复 / 多城市独立确认 / 无窗口公告不臆造日期 / 跨月窗口 end 诚实为 None / first_seen 长期保留 / 独立 schema 不触碰 core。
- 全量 **3 failed 均为 `test_v18_*` 既有失败**（GBK 环境下 CLI subprocess 输出解码，Windows 编码既定问题），已在干净基线（stash 本次全部改动后）复现确认，与本次改动无关。

**未覆盖/边界（如实说明）**：
1. 未跑 `--real` 真实网络采集（受网络/本机限制；离线 fixture 均为真实抓取页）。`run_wu_project_lead.py --real` 路径为既有 fetch 接缝，未在本次实网验证。
2. 项目线索层不建立跨源自动合并（约束禁止），Verbier 等跨源项目仍各自独立。
3. 首页 slider 无法声称 Discovery COMPLETE（单一页面，无分页终止信号），与既有 Wu runtime 一致采用 UNKNOWN。

---

## 五、Git 变更清单、提交状态

**变更清单**
```
 M tests/test_wu_news_index_discovery.py                (1 行：既有 _SCRIPTS 路径修复)
?? chordins_core/sources/wu_project_lead.py             (新增)
?? scripts/run_wu_project_lead.py                       (新增)
?? tests/test_wu_project_lead.py                        (新增)
```
说明：`git status` 中大量 `?? *.md` 为项目历史遗留未跟踪的交付报告，非本次创建；本次仅上述 3 新增 + 1 行修改。

**关于那 1 行既有测试修改**：`test_wu_news_index_discovery.py` 第 21 行 `_SCRIPTS` 用 `..\\..\\scripts` 自 `tests/` 向上走了两级，解析到 `Chordins/scripts`（错误）；正确应为 `..\\scripts`。此 bug 在 baseline 即存在（未加 `PYTHONPATH=scripts` 环境变量时该测试无法独立收集）。修复为正确的单级，不改变任何测试逻辑，仅让本来应工作的导入恢复。经基线 stash 验证不影响结果。

**提交状态**：**未提交**。改动已在工作树，待用户确认后再 commit（遵守"按需提交"原则，未擅自 commit）。若需提交，请告知。

---

## 六、本阶段目标达成情况与剩余真实阻塞

### 达成情况：✅ 达成（全国项目发现能力建设完成）
- Wu Promotion 已可稳定产出**全国巡演项目线索**（不止上海），每条线索可长期保存、按城市独立跟踪成熟度。
- **项目线索与具体场次完全分离**：线索只进独立 project SQLite，绝不直接成为可推荐 Event；具体场次仅在有真实证据确认时，仍走既有 `run_wu_promotion.py` 进 Event 流程。
- 全部约束满足：未开发新全国 Adapter / 未改 Frozen Core / 未改 Event·SQLite·推荐逻辑 / 无跨源自动合并 / 无架构重构 / 未迁移正式数据与历史证据 / 未更新 Notion。

### 剩余真实阻塞（非本阶段可消除）
1. **网络采集未实跑**：`--real` 实测受本机/网络限制未执行；离线验证均基于真实抓取 fixture，逻辑可信但实网带宽未实测。
2. **Wu 站点自身发现完整性不确定性**：首页 slider 为单一页面，无法证明其列全所有巡演（既有 Route-A UNKNOWN 诚实口径保留）。
3. **跨源市场合并属约束外**：项目线索层不跨源归并；若未来需要全国"同一艺术家分散多主办方"的项目合并，属另外的立项。
