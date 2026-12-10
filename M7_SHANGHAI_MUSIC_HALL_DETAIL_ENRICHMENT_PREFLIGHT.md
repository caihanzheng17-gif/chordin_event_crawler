# M7 上海音乐厅逐场详情与 Program 补全可行性预检

- 调查日期：2026-12-02（项目时区）
- 性质：**只读调查 + 低频受控 live 探针**。未改任何 .py / 测试 / Frozen Core / 推荐规则 / Models / fixtures / 指针 / 归档 / Notion；未发布；未运行采集；临时取证文件用完即删（已删）。
- 对象：**仅上海音乐厅**（凯迪拉克·上海音乐厅 / SMH）。不重复 SHOAC、不重复上海来源整体审计。
- 核心问题：SMH 的**逐场详情**与 **program 补全**值不值得做？最小路径是什么？

---

## 0. 结论速览（明确回答）

> **上海音乐厅不值得新增逐场 detail enrichment 开发。** 与 SHOAC 不同，SMH 的 program / 逐场数据（price、ticket_status、venue_hall、date/time）**已在同一次 `/api/project/{id}/detail` 请求中带出**——不存在"需额外新增一次详情请求或新端点"的补全空间。program 对所有含文本的古典场次已填充；performers/conductor/soloists 来源只有自由散文（含历史/历任噪音），不可靠抽取，维持 None（与既有决策一致）。

- **无需新建运行时、无需额外请求、无需新端点**。现行 `run_shanghai_music_hall.py` 已完整消费该 detail。
- **值得做**的仅有可选项：把 program 从"整篇散文"收敛到"曲目单区段"（镜像 SHOAC `extract_program`），但这是**展示/保真度优化，不是数据补全**，且需修改正在被分类器消费的字段，低价值/有回归风险——建议**不做**（除非产品明确要求更短的 program）。
- **唯一真实缺口**：个别项目 `project.detail` 为**纯图片**（无文本、无 alt、无 enDetail），如 live 实测 id=707《红楼梦·回响》prog=0ch。这是**来源内容本身是图片**，不是采集/解析漏失，无法用程序补全（无文本源）——如实保留空。

---

## 1. 追踪当前数据路径（第 1 部分）

被调查 adapter：`chordin_event_crawler/sources/shanghai_music_hall.py`
被调查 runtime：`scripts/run_shanghai_music_hall.py`
被调查 smoke：`scripts/shanghai_music_hall_smoke.py`
被调查测试：`chordin_event_crawler/tests/test_shanghai_music_hall_adapter.py`、`tests/test_bj_sh_s1_run_shanghai_music_hall.py`
fixtures 目录：`chordin_event_crawler/fixtures/music_hall/`（4 个文件，见 §7）

### 1.1 发现 URL 与请求方式
- **URL**：`GET https://www.shanghaiconcerthall.com.cn/api/project/{id}/detail`（`BASE_URL` + `DETAIL_PATH`）。
- **方式**：GET，headers `User-Agent: Chordins-Event-Crawler/1.0`、`Accept: application/json`。**无 Cookie、无登录、无申请制、无 token、无反爬**（live 200，code 20000）。
- **发现策略 = id-walk**：`id_walk(start=…)` 沿连续 id 空间逐 id `GET`，连续 `ID_WALK_EMPTY_LIMIT=10` 个 `not _ok` 才停（无固定上界，动态尾）。能解析的 id（即便无未来场次）重置计数器。
- 注意：id-walk 是**全目录发现**设计，从 `--start` 起每次一个 id，网络足迹大；真实 run 可 `--start` 移到活跃尾收敛（见 §4 覆盖）。

### 1.2 当前解析到的字段（build_events → RawCandidate）
每个 `eventDTOS[]` 是**一次具体场次**，产生一个 RawCandidate → 一个 Event：

| 字段 | 来源 | 当前值 |
|---|---|---|
| event_name | `project.projectName`/`mainTitle` | 填充 |
| date / start_time | `eventDTO.startTime`（epoch-ms → Asia/Shanghai）| 填充 |
| venue | 常量 `上海音乐厅`（Batch 2A 归一）| 填充 |
| venue_hall | `project.venueName`（大厅/南厅/音乐立方-B2）| 填充 |
| price | 优先 `eventDTO.eventPrices[].price`，兜底 `projectMin/MaxPrice` | 填充（如 ¥80-480）|
| ticket_status | `eventDTO.eventSaleState`（仅==2→ON_SALE）、`canSales==0→NOT_ON_SALE`，其余 UNKNOWN | 填充 |
| **program** | `_clean_html_blocks(project.detail)` 整篇散文 | **已填充**（见 §2）|
| **performers / conductor / soloists** | 无结构化字段 | **恒 None**（不猜）|
| source_url | `/showDetails?id={id}`（官方详情路由）| 填充 |

### 1.3 逐场详情链接 / source_url 是否真实逐场
- `source_url = BASE_URL + /showDetails?id={project_id}`，是**真实、可导航的官方项目详情路由**（live 200，非死链、非 404）。
- **非逐场（session 级）链接**：它是**项目级**详情页（同一音乐会多场共用一页），不是逐场 URL。逐场信息（date/time/price/sale）在 JSON 的 `eventDTOS` 里，页面上通过 JS 渲染。
- **关键**：source_url 页面是 **Vue SPA 壳**（1198 字节，`<div id=app></div>`，无服务端渲染、无 JSON-LD、无内嵌 JSON）。内容完全来自 adapter 已在用的 `/api/project/{id}/detail`。→ **浏览器页不提供任何 adapter 未采集的新内容。**

### 1.4 是否已请求详情页 / 被忽略的内嵌 JSON
- **已请求**：adapter 的主下载就是详情接口 `/api/project/{id}/detail`，逐场 + program + price/ticket **同一个响应里全有**。
- **不存在被忽略的详情端点**：浏览器页是 SPA 壳，无第二内容端点；`project` 其余字段（`enDetail`=英文散文同源、`additionalInfo=''`、`baseData='-'` 空、`buyNotice`=HTML 购票须知、`organisers`=主办）**不提供 structured performers**。
- 结论：SMH **没有 SHOAC 那种"session 数据与内容分属两个端点、第二个没采"的情形**——它的内容已在带内。

---

## 2. 真实页面调查（第 2 部分）

低频受控 live 探针（约 55 次 GET，单次 0.25-0.3s 间隔；文档已知活跃区 660-715 + 动态尾 696-745，4 连空停），无反爬/证书问题，均 HTTP 200。取证：真实响应存临时文件读取（UTF-8），用毕已删。

### 2.1 真实逐场详情存在性
- 存在：`GET /api/project/{id}/detail`（adapter 已用）。live 样本 id=699 `code 20000`，`detail` 13304 字符。
- 浏览器页 `GET /showDetails?id=699` → HTTP 200，但 **1198 字节 Vue SPA 壳**，无逐场内容、无 JSON-LD、无 `__NEXT_DATA__`。→ **不可直连抓逐场内容，详情数据只在 JSON API。**

### 2.2 program / 曲目是否结构化
- **项目级 program 是 HTML 散文**，非结构化 JSON 字段。`project.detail` 含：
  - 曲目单区段（`曲目单` / `曲目单：` 单行标题起，作品清单，被 `*曲目以现场演出为准` 星号句或 `艺术家` 段截止）；
  - 艺术家区段（乐团/钢琴家+长篇个人简介，含**历史/历任指挥/音乐总监**等非当场阵容）。
- 现场实测三样本（id=699/688/689）均含 `曲目单` 标题与作品清单。
- **当前 program 已把整篇散文都填进去**（id=699 7687 字符，id=705 新年音乐会 4069 字符）。不存在"program 空"的文本型古典场次。

### 2.3 price / ticket_status 是否可拿
- 是，且**已拿**：`eventDTO.eventPrices[].price` + `eventSaleState`；`project.canSales` 兜底。live 样本 id=669 未来场 `ON_SALE`。

### 2.4 JSON-LD / 内嵌 JSON / 稳定接口
- 浏览器页**无 JSON-LD、无内嵌 JSON**（纯 SPA 壳）。
- 稳定接口 = 唯一的 `/api/project/{id}/detail`（已用）。
- 无第二结构化内容接口。`baseData` 实测为 `'-'`（空占位），`enDetail` 为同源英文散文（pros editor 输出，非结构化）。

### 2.5 额外请求与访问限制
- 无额外请求可做（已带内）。无限制：无登录/验证码/token/反爬；低频单 id 探测均 200。

---

## 3. 与 SHOAC 实现比较（第 3 部分，只列可复用技术点）

SHOAC 已实施 `sources/shoac.py::extract_program(project_detail)`（M6 补全），关键点与 SMH 对照：

| SHOAC 技术点 | SMH 现状 | 能否直接复用 |
|---|---|---|
| HTML→可读文本（`_ReadableSHOACHTML` / `_readable_html`）| SMH 已有同款 `_ReadableHTML` / `_clean_html_blocks`（逐块段落化）| **已复用**（SHOAC 即镜像自 SMH）|
| Program heading 识别（`_is_program_heading`：整行 `曲目`/`演出曲目` + 容忍尾冒号）| SMH 文案标题是 **`曲目单`/`曲目单：`**，`_is_program_heading` 的 `("曲目","演出曲目")` **不匹配 `曲目单`** | **不能直接复用**：需在集合中加 `曲目单` 变体才适用（若执行可选 program 裁剪）|
| 曲目区段边界（`_PROGRAM_SECTION_STOPS` 简介/须知/时长/主办方 + `*` 星号句停）| SMH 的 `艺术家` 段 + `*曲目以现场演出为准` 提供天然截止点 | **可复用**：边界词集合 + 星号停，且 SMH 额外有 `艺术家` 整行边界 |
| detail 请求去重（每 project ≤1 次）+ 异常隔离 | SMH `id_walk` 已每 id 一次、单次失败捕获为 empty | **已具备**；且 SMH 额外"同项目多场次共享一次 detail"（program per-project 正确）|
| 详情失败只丢 program 不丢场次 | SMH 详情与场次**同一请求**，无"只丢 program"问题 | 不适用（SMH 无分离请求）|
| fixture 设计（`detail_{id}.json` + `detail_enoent.json`）| SMH 已有同构 fixtures | **已复用**（见 §7）|

核心架构差异（决定结论）：
- **SHOAC**：session 数据（show-detail）与内容（project-detail）**分属两个端点** → 补 program 需 +1 请求/项目。
- **SMH**：逐场数据 + program 散文**同属一个 `/api/project/{id}/detail`** → 补全已带内，**零边际请求**。

---

## 4. 最小实施建议（第 4 部分）

### 4.1 是否值得做逐场 detail enrichment？
**不值得**（维持现状）。理由：
- program 已在（文本型古典场次全部非空）。
- 逐场 price/ticket/venue_hall 已带内。
- 无第二内容端点、浏览器页是 SPA 壳，无新增可采集字段。
- 唯一缺口（纯图片 detail 项目）无文本源，程序无法补全。

### 4.2 最有价值字段？
若未来产品硬要，可选项：把 `program` 收敛到**曲目单区段**（去掉乐团史/艺术家长篇简介），提升展示清晰度。但：
- 会改变分类器消费的字段（`classify`/`is_info_rich` 用 program）；
- 移除的是有用上下文，非噪音的固定价值存疑；
- 保真度回归需重跑分类断言。
→ **低优先级，不建议先行**。performers/指挥/独奏仍维持 None。

### 4.3 覆盖多少已知样本？
**live 实测（2026-12-02，探测 660-745 活跃尾）未来场清单**：

| id | 日期 | 名称 | music_scope | program 长度 |
|---|---|---|---|---|
| 669 | 2026-12-19 | 大师之夜·米哈伊洛夫钢琴独奏新年音乐会 | CLASSICAL | 2180 字 |
| 702 | 2026-12-06 | 超越之境·亚历山大·康托洛夫钢琴独奏 | MIXED | 3115 字 |
| 703 | 2026-12-11 | 黎明狂欢·斯蒂芬·霍夫钢琴独奏 | MIXED | 7360 字 |
| 704 | 2026-12-12 | 舞夜巴黎·苏萌与布吕吉他手风琴 | NON_CLASSICAL | 3987 字 |
| 705 | 2026-12-31 | 新年音乐会：维也纳施特劳斯管弦乐团 | CLASSICAL | 4069 字（2 场次）|
| 706 | 2026-12-27 | 玲珑国乐·筝韵流芳 | None | 3332 字 |
| 707 | 2026-12-15 | 交响音画《红楼梦·回响》 | None | **0 字（纯图片）** |

- **program 已覆盖：6/7 未来场**（含 2 个 CLASSICAL 推荐的 669/705）。
- **唯一 0 字 = id 707，来源 detail 为纯图片**（`<p><img…/></p>` × N，无 alt/无 enDetail）——非脚本漏失，无文本可补。
- 与真实 run 记录的覆盖一致（S8-B 真实 run：12 事件/4 recommendable CLASSICAL）；当前窗口内（约 30 天）未来古典推荐场次约 2-4 场，数量少但 program 已满。

### 4.4 能否沿用现有 Adapter，不新建运行时？
**完全能，且应如此。** 现行 `run_shanghai_music_hall.py` + `sources.shanghai_music_hall.py` 已完整消费 detail；**无需新增运行时、无需新端点、无需新请求**。任何改动都只是可选 program 裁剪（见 4.2/4.6），不改数据路径。

### 4.5 是否有可靠离线 fixture？
是：`chordin_event_crawler/fixtures/music_hall/`
- `detail_688.json`（1 场、富散文）、`detail_689.json`（已知 2026-10-03 国庆场）、`detail_multi.json`（2 场次合成）、`detail_enoent.json`（code 50000 空）。
- 被 `run_shanghai_music_hall.py::_OfflineFixtures` 的 `--offline` 接缝注入 `id_walk`，**离线零网络**验证 E2E（`test_bj_sh_s1_run_shanghai_music_hall.py`）。
- 若未来做 program 裁剪，可新增一个 `detail_707.json` 纯图片反例 + 一个 `曲目单` 裁剪样本，但**不新增不加**也不影响现有覆盖。

### 4.6 若执行可选 program 裁剪，建议最小代码 + 测试清单（不实际写，只列）
1. `sources/shanghai_music_hall.py`：新增 `extract_program(detail_html)`（复用 `_clean_html_blocks`），识别整行 `曲目单`/`曲目单：` 起，至 `艺术家` 或 `*` 星号句或 `_PROGRAM_SECTION_STOPS` 停；`曲目单` 需加入 heading 变体（SHOAC `_is_program_heading` 不含 `曲目单`，需扩）。
2. 让 `build_events`/`detail_payload_to_candidates` 用 `extract_program` 的输出作为 `raw_program_text`（可选开关，避免影响分类）。
3. 测试：`test_shanghai_music_hall_adapter.py` 增 `test_曲目单_block_extraction_699/688/689` + `test_image_only_detail_707_returns_None`；回归断言 `music_scope` 不变。
4. 不动 Frozen Core / 推荐规则 / identity / dedup（program 不参与 `make_event_id`，身份安全）。

### 4.7 哪些字段当前仍无法可靠获得？
- **performers / conductor / soloists**：来源只有自由散文（含历史/历任指挥、乐团史），无可靠结构化锚点 → **无法可靠获得**（维持 None，不猜）。
- **纯图片项目的 program（如 id 707）**：无文本源 → **无法可靠获得**。
- 其余（name/date/time/venue/hall/price/ticket/status/program）**均已可靠获得**。

---

## 5. 证据路径

- Adapter：`chordin_event_crawler/sources/shanghai_music_hall.py`（`_clean_html_blocks` L136-163、`build_events` L244-299 program 填充 / performers=None L279、`project_url` L347-349、`fetch_detail` L354-365、`id_walk` L368-429）
- Runtime：`scripts/run_shanghai_music_hall.py`（离线接缝 `_OfflineFixtures` L68-91、`--offline` 分支 L177-189）
- Smoke：`scripts/shanghai_music_hall_smoke.py`
- Tests：`chordin_event_crawler/tests/test_shanghai_music_hall_adapter.py`（39 项）、`tests/test_bj_sh_s1_run_shanghai_music_hall.py`
- Fixtures：`chordin_event_crawler/fixtures/music_hall/{detail_688,detail_689,detail_multi,detail_enoent}.json`
- SHOAC 对照：`chordin_event_crawler/sources/shoac.py::extract_program` L164-269（heading/边界/星号停/不猜 performers）
- 真实 run 佐证：`BJ_SH_S8_A_SMH_REAL_RUN_PREFLIGHT.md`、`BJ_SH_S8_B_SMH_REAL_RUN_REPORT.md`（12 事件 / 4 recommendable CLASSICAL）
- live 探针（临时文件，用毕已删）：`/api/project/{id}/detail`（id=699/669/707 等，均 200 code 20000）；`/showDetails?id=699`（200，1198 字节 SPA 壳，无 JSON-LD/内嵌 JSON）；676-745 尾枚举得未来场清单（§4.3）

## 6. 边界与局限

- 只读：未改代码/测试/fixtures/Frozen/推荐/指针/归档/Notion；未发布；未运行采集。取证临时文件已删。
- live 探针约 55 次低频单 id GET、0.25-0.3s 间隔，无网络风暴；全部 200，未遇反爬/证书问题。
- 未来场清单为探测到 id=745 处（716-718 连空即保守停），**未穷举全部更高 id**；但已覆盖文档已知活跃区与动态尾，足以支撑"program 几乎全满"结论。
- 结论仅基于有证据的字段；performers/纯图片 program 明确标注"无法可靠获得"。
