# DP — Wu Promotion 全国项目发现 · 实网运行验证报告

日期：2026-12-08
对象：功能提交 `6495ab512ed204919c5ece3904f6dc9feb075bf8`（`scripts/run_wu_project_lead.py --real`）

---

## 1. 运行命令与时间

```
cd chordin_event_crawler
.venv/Scripts/python.exe scripts/run_wu_project_lead.py --real \
    --out ._m7_wu_national_real/wu_national_project_leads.db
```
- 结果：`PROJECTS_DISCOVERED: 32 / PROJECTS_PERSISTED: 32`；`REAL_MODE: true (#0 per-tour failures)`
- 运行耗时：约 1 分 20 秒（real 1m19.781s）。
- 数据目录：`._m7_wu_national_real/`（`./._m7_*/` 已在 .gitignore 排除，**本机运行产物，不提交 Git**）。
- 入口默认 `--real` 无 `--news-ids`，走 `/en/news` 索引**动态发现**文章 id（非 fixture 硬编码）。

## 2. 首页及新闻页访问结果

- **首页 Tour slider**：真实抓取解析出 **20 个巡演窗口**（离线 fixture 为 24 个；来源内容已滚动，2026-11 前的 Khatia 等窗口已下架）。代表性：Gerstein(09-16..27)、Wiener Philharmoniker(10-15..23)、Staatskapelle Berlin(11-03..25)、Jan Lisiecki(12-04..13)、Eifman Ballet(12-01..19)、Jan Vogler(12-03..14)、12 Cellists(07-01..10)、Budapest(03-27..) 等。
- **`/en/news` 索引**：真实解析出 **18 篇文章**（id 983..1450，最新 1450/1449；旧的 1432 已滚动下架）。含大量纯公告文章（`Another Year for Eifman`、`Berliner Philharmoniker, Germany 2022-2026`、`Exclusive Travels`、`Staatsoper...Der Rosenkavalier`、`演出取消公告 卡蒂雅2026中国巡演取消` 等）。
- **抓取失败**：0 个 per-tour 网络/解析失败；无 UNKNOWN 报错。

## 3. 项目发现数量与代表性项目（32 个）

有窗口（20，来自真实 slider）｜无窗口（12，来自真实索引公告文章，匹配不到 slider → 诚实不臆造窗口）：
- 有窗口且有确认停靠：`Kirill Gerstein`（广州+深圳）
- 有窗口无文章确认（slider 有但索引文章已下架/未绑定）：`The 12 Cellists`、`Budapest Festival Orchestra`、`Wiener Philharmoniker`、`Staatskapelle Berlin`、`Eifman Ballet`、`Jan Lisiecki`、`Jan Vogler`、`Yuja Wang`、`Fazil Say`、`Martha Graham`、`Utopia`、`Gewandhausorchester`、`Orchestre de Paris`、`Mariinsky Ballet`、`Rudolf Buchbinder`、`Berlin Philharmonic Piano Quartet`、`Balletto Scala`、`The Grand Chinese New Year Concert`、`musicAeterna`
- 无窗口公告项目（12）：`Pianist Khatia…FIRST Recital Tour`、`Another Year for Eifman`、`Another Year for Teodor Currentzis`、`Another Year for Vienna Philharmonic`、`Berliner Philharmoniker…2022-2026`、`Exclusive Travels`、`Shenzhen Verbier Festival 2027...` ×2、`Staatsoper...Rosenkavalier`、`Teodor Currentzis and Utopia Orchestra`、`The Martha Graham...Centennial`、`Wiener Philharmoniker, Austria 2017-2027`

## 4. 各城市成熟度统计

- 城市成熟度阶段总分布：**94 × ANNOUNCED，2 × STOP_CONFIRMED**。
- 唯一 STOP_CONFIRMED：`Kirill Gerstein` → 广州、深圳。
- 无跨城市重复、无错误把信息不足城市标为已确认（Khatia/Cellists/Budapest 等因来源文章下架或无窗口，城市均保持 ANNOUNCED）。

## 5. SQLite 写入情况

- 写入独立文件 `wu_national_project_leads.db`（28KB）。
- 表结构：**仅 `project_leads`**（无 event/run_meta/observation 表）。
- 行数：32（与 PROJECTS_PERSISTED 一致），39 逐条 upsert 按稳定 key 持久化。

## 6. Event/M4 数据隔离检查结果 ✅

- `run_wu_project_lead.py` **不含** `audit_log`/`sqlite_store`/`current_run`/`delivery`/`recommend`/`run_meta`/`observation` 调用路径（仅注释/文档文字）。
- 唯一数据写入 = `ProjectTrackerStore(args.out)`。
- 本运行未创建任何新 `current_run`、`deliveries`、NDJSON、Event SQLite（git/工作区核对无此类新产物）。
- 项目线索**未进入推荐**（Score 门禁 = VERIFIED×CLASSICAL 不受本条影响；本层为独立旁路存储）。
- **信息不足城市未误标确认**（见 §4）。
- 未宣称 Discovery COMPLETE（Route A UNKNOWN 口径，run 脚本文档明确）。

## 7. 运行异常与未覆盖范围

- **程序缺陷归因说明**：初始真实结果（仅 Gerstein 有 confirmed）**并非程序缺陷**。单独抓取真实 news_1432（12 Cellists）经同一适配器函数 `extract_stop_events` 可正确解析出 上海(07-05)+广州(07-02) 两个确认停靠 → 解析逻辑正常。差异全部源于**来源内容滚动**：
  1. `_resolve_real_news_ids` 走 `/en/news` 动态索引，当前索引**已下架 news_1432** → Cellists/Budapest 等旧文章不在真实抓取集合，故无文章确认其城市。
  2. Khatia 文章(1437)在索引但真实 slider**已无 Khatia 窗口**（2026-11 巡演结束下架）→ 无法锚定窗口进入 confirm 分支，记为无窗口公告项目。
  - 结论：这是**来源覆盖限制**（索引/slider 单向滚动，已结束巡演不再展示逐场），程序按诚实原则不作臆造，行为正确。
- **未覆盖**：本次未验证 `--news-ids` 显式指定旧 id（如 1432）时的真实行为；从 §3 已单独证明该路径解析正常。跨来源合并属约束外，未测。

## 8. 最终判断：**实网验证通过** ✅

- 入口在真实网站环境正确运行：真实抓取首页 slider(20 窗) + `/en/news`(18 文) → 发现并归并 32 个项目 → 写入独立 Project SQLite，0 抓取失败。
- 项目身份归并无重复；窗口与日期如实解析；城市成熟度分布正确（ANNOUNCED vs STOP_CONFIRMED 无误标）。
- 数据隔离完整：只写独立项目 SQLite，无 Event/M4 写入，项目线索不进推荐，未宣称 Discovery COMPLETE。
- 真实结果与离线 fixture 的差异全部可归因于**来源内容滚动**（已结束巡演下架），程序诚实处理，**无程序缺陷**。

剩余真实阻塞（非本阶段）：来源索引单页滚动导致旧巡演的项目"无确认城市"属来源限制，程序无法（也不应）臆造。
