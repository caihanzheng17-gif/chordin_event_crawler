# M6 上海官方演出详情字段补全可行性预检

- 调查基准：正式交付 `20261201-201121-900717`（`current_run.json` 指针未动）
- 调查日期：2026-12-02（项目时区）
- 对象：**SHOAC**、**上海音乐厅**（仅两源）
- 性质：只读调查 + 低频 live 探针；未改代码 / Adapter / Frozen Core / 推荐规则 / 身份规则 / dedup / 指针 / 归档 / Notion；未发布新交付；未扩展其他来源城市；未重复 NCPA。
- 核心问题：**上海来源的 program / performers 究竟是来源没有提供、采集未提取、还是已采集未进 Event？**

---

## 0. 结论速览（三选一）

| 来源 | program 结论 | performers 结论 | 下一步 |
|---|---|---|---|
| **SHOAC** | **值得进入针对性开发**（可选 2 中偏高） | 有潜在路径（从 `projectDesp`"艺术家简介"散文抽取，但保真度需自制样本验证） | program 可由项目详情接口 `projectDesp` 稳定补充（需 1 次/项目的新增请求）；performers 抽取精度未证实 |
| **上海音乐厅** | **已完成**（program 已从 `project.detail` 散文填充，交付中非空） | **来源无结构化字段，不建议投入**（performers 只能从自由散文低精度猜测抽取） | program 不变；performers 维持 None（"来源没有提供"，不伪造） |

---

## 1. 调查范围与样本选择

- 样本取自正式交付 `20261201-201121-900717` 中两个来源的 INCLUDED 记录（优先），辅以 OUTSIDE_WINDOW。
- **SHOAC 样本**：
  - 《星河旅馆》金承志与上海彩虹室内合唱团（`projectId=1324677180130902016`，2026-11-28/29，INCLUDED）
  - “探索俄罗斯”音乐节·柴科夫斯基之夜（`projectId=1317843831251361792`，2026-11-30，INCLUDED）
- **上海音乐厅 样本**：
  - 四季：维瓦尔第 × 皮亚佐拉（`id=699`，2026-11-27，INCLUDED）
  - 大师之夜·米哈伊洛夫钢琴独奏（`id=669`，2026-12-19，INCLUDED）
- 证据：交付 CSV、输入 NDJSON observation、来源 adapter 代码、live 只读 API/页面探针。

---

## 2. SHOAC 官方页面字段证据

### 2.1 官方逐场页面存在性
- 交付 source_url = `https://www.shoac.com.cn/detail?projectId={projectId}`（官方详情路由，live HTTS 200）。
- **live GET 该页（2026-12-02）：返回 3097 字节 Vue SPA 壳**（`<div id="app">` + `res.polyt.cn/dypc-web/js/*.js`），**无任何服务端渲染的节目/演出者内容**。详情数据由前端 JS 调用后端 API 动态加载。
- 结论：前端页面本身不含内容（SPA），内容在**后端 API**。

### 2.2 后端 API 内容字段（实测）
Adapter 已用 `POST /good/theater/dongyi-products`（Discovery）+ `GET /good/shows/old/{projectId}`（Show detail/session）。**Show-detail 响应无内容字段**（session 键全为票务/场次元数据：address/time/price/place/status，无 program/performers）。

**未采集的第二个接口 `GET /good/project/detail/old/{projectId}`（docstring 头备注"optional"，现未调用）live 返回 200，含关键内容字段：**
- `projectDesp`（HTML 散文，实测两个样本 **11552 / 15316 字符**）——内含：
  - **曲目**（`<strong>曲目</strong>` 段 + 作品名清单，如《星河旅馆》套曲序章…十三 星河；探索俄罗斯·柴科夫斯基之夜曲目）；
  - **作品简介**（作品背景散文）；
  - **艺术家简介**（`<strong>艺术家简介</strong>` 段，出现 "彩虹合唱团""金承志"；探索俄罗斯样本出现指挥/独奏等）。
- 其余字段 `brief=null`、`introduces=null`、`showDesc=null`、`projectAnnouncement=null`——**内容全部集中在 `projectDesp`**。

### 2.3 信息形态
- 曲目/艺术家内容位于 `projectDesp` **HTML 正文**（内联 `<p>/<span>/<strong>`，非 JSON-LD、非结构化字段）。
- **无结构化 `program`/`performers`/`conductor`/`soloists` JSON 字段**——只有散文 HTML。

### 2.4 访问稳定性
- 两次探测均 HTTP 200，无登录/验证码/反爬墙；与 adapter 现有 show-detail 调用同源同头，无额外限制。
- 说明：**SHOAC 的 program 属于"接口提供了内容（projectDesp），但当前 Adapter 未提取"**（采集链路只取了 show-detail，未取 project-detail）。

---

## 3. 上海音乐厅官方页面字段证据

### 3.1 官方逐场页面/API
- 交付 source_url = `https://www.shanghaiconcerthall.com.cn/showDetails?id={id}`；数据源 = `GET /api/project/{id}/detail`（adapter 已用，live 200）。
- sample `id=699` 实测：`project` 含 `detail`（HTML 散文，**13304 字符**）、`organisers`（主办：上海音乐厅）、`mainTitle/projectName/projectMinMaxPrice/buyNotice` 等。

### 3.2 字段内容
- **program**：由 `project.detail` 散文**已填充**（交付中非空，如 7687/2180/4069 字符）。
- **performers/演员**：`project` 键列表**无任何结构化 performers/artists/conductor/soloists 字段**（仅 `organisers`、`detail` 散文）。
- `detail` 散文正文中确实**出现**演出者（如"小提琴家莱蒂西亚·莫雷诺将同时担任指挥和小提琴演奏"、"艺术家"段列"西班牙皇家歌剧院乐团"及其历任指挥），但**全部嵌入自由散文**，且含大量"乐团历史/历任指挥"等**非当场演出阵容**的干扰文本。

### 3.3 信息形态与稳定性
- 内容为 HTML 散文（非结构化），API 无登录/反爬（live 200）。
- 说明：上海音乐厅 **program 来源有、已提取；performers 来源有散文提及、但无结构化字段，需从散文低精度抽取**。

---

## 4. 两源采集链路追踪

### 4.1 SHOAC 链路（program='' / performers=None 的根因）
```
官方API(dongyi-products 发现) → discover() → DiscoveredShow(project_id, product_id, title)
   → fetch_show_detail(project_id) → parse_show_detail_to_events()   ←【当前只走到这里】
         RawCandidate(
            source_url=…/detail?projectId=…,
            raw_performer_text=None,      ← shoac.py:193 硬编码
            raw_program_text=None,        ← shoac.py:194 硬编码
            raw_price_text=…, raw_ticket_status=…)
   → build_event → Event（program=''  performers=None）
   → 投影/CSV（program、performers 空）

未触达：/good/project/detail/old/{projectId}（返回 projectDesp，含曲目/艺术家）
```
- 根因：**采集只取 show-detail，未取 project-detail**；`raw_program_text/raw_performer_text` 在 `parse_show_detail_to_events` 中被硬编码为 `None`（shoac.py:193-194）。这是"**接口提供了字段（projectDesp）、采集未提取**"。
- 注意：当前交付的 observation/CSV 均无 `projectDesp` 原始内容（runtime 存的是规范化 Event，不是原始 API 响应）→ 补 program **必须新增一次 project-detail live 请求**（每项目 1 次，非纯映射修复）。

### 4.2 上海音乐厅链路（program 有 / performers=None 的根因）
```
GET /api/project/{id}/detail → parse → DiscoveredProject(detail_html=project.detail)
   → build_event:
        raw_program_text=_clean_html_blocks(project.detail_html)   ← program 填充（shanghai_music_hall.py:280）
        raw_performer_text=None    ← shanghai_music_hall.py:279 硬编码（"API has no structured cast field"）
   → Event（program 非空，performers=None）
```
- 根因：**program 来自 `project.detail` 散文，已正确填充；performers 因 API 无结构化字段、且 adapter 不从事务散文猜测，保持 None**。这是"**来源没有提供结构化字段**"+ 如实不猜的既有决策。

### 4.3 身份影响（关键安全性）
- `make_event_id` 指纹 = `city|date|start_time|venue|event_name|source|source_url`。**program / performers 不参与身份**（dedup.py 已验证）。
- 因此**为已有 Event 追加 program/performers 不改变 event_id / F-id / P-id**；不触发 dedup / 身份重算。
- `is_recommendable = VERIFIED × CLASSICAL`；SHOAC 记录均有 start_time，已 VERIFIED，补 program 只做信息丰富、不改变 INCLUDED 归属。上海音乐厅 record 同理。

---

## 5. 字段缺失的真实原因（汇总）

| 来源 | 字段 | 真实原因 | 分类 |
|---|---|---|---|
| SHOAC | program | 官方 `project-detail` 接口有 `projectDesp`（含曲目），但 Adapter 仅取 show-detail，未调用/未映射 | **接口提供、采集未提取** |
| SHOAC | performers | 同上接口 `projectDesp`"艺术家简介"散文含演出者，但无结构化字段；未提取 | 接口（散文）提供、采集未提取（需从散文抽取） |
| 上海音乐厅 | program | `project.detail` 散文 → 已填充 | **已完成** |
| 上海音乐厅 | performers | API 无结构化 performers 字段；仅自由散文澄清 | **来源没有提供结构化字段**（不猜） |

**结论：不存在"已采集但未进 Event"的情况；两源 program 都真实可得（SHOAC 需补一处接口调用），performers 都只有散文、无结构化可供可靠填充。**

---

## 6. 最小修复方案（仅在有明确证据处提出）

### SHOAC program 补全（有明确证据，可评估）
- **改动层**：来源 Adapter `sources/shoac.py` + `scripts/run_shoac.py` 的 fetch seam（不是 Frozen Core / 推荐链）。
- **最小改动**：
  1. 新增 `fetch_project_detail(project_id)`（调用已 `GET /good/project/detail/old/{projectId}`，与 `fetch_show_detail` 同头同源，live 已验证可达）。
  2. 在 `parse_show_detail_to_events`（或 run 层）追加对 `projectDesp` 的提取：剥离 HTML → 定位"曲目"段 → `raw_program_text`（可复用以 `build_event` 的 HTML/prose 规范化）。
  3. 离线 fixture 新增 `detail_<projectId>.json` 的 project-detail 样本（用当前 live 响应保存）以锁回归。
- **成本**：每项目 **+1 次 HTTP**（当前 16 条 SHOAC 推荐 ≈ +16 次 / 交付轮）；无新增数据层/框架。
- **不改变**：event_id / F-id / 推荐状态 / dedup / 分类器（program 只作信息丰富）。
- **覆盖**：16/16 SHOAC 推荐行 `source_url` 均含 projectId → 结构上全部可覆盖（已实测 2 个不同项目类型均返回 `projectDesp`；其余样本的剩余风险标注在 §8）。

### SHOAC performers 补全（潜在路径，证据不足）
- 需从 `projectDesp`"艺术家简介"散文按"**当场演出**"口径抽取演出者。风险：散文含"乐团历史/历任指挥"等非当场阵容（探索俄罗斯样本尤其明显），**无结构化锚点**，保真度无实证。
- **不建议现阶段开发通用抽取**；若产品确需，应先制作 ≥10 个样本的自制标注验证召回/精度，再做最小正则，否则易把非当场阵容误当 performers（违反"不降真实性"）。

### 上海音乐厅（不改）
- program 已填充，缺失非问题。
- performers：**来源无结构化字段**，不设计"从无输入来源补全"逻辑；在展示层保持"未提供"（属产品展示决策，非采集工作）。

---

## 7. 两源是否值得投入

### SHOAC —— **值得进入针对性开发（program）**
- **可补字段**：`program`（曲目，来自 `projectDesp`；真实一手内容）。
- **覆盖**：16/16 SHOAC 推荐行结构上可覆盖（含 13 INCLUDED）。
- **价值**：上海为三地区最可行动地区（15/21 INCLUDED 可行动），SHOAC 为其最大贡献源（13 INCLUDED）；补齐 program 让用户能判断**演出内容**，直接改善内容完整性，且不改变现有推荐/身份。开发成本低（+1 请求/项目 + 提取函数 + 测试）。
- **performers**：潜在但不建议先动（散文抽取精度未证实）。
- 结论：**program 值得进入针对性开发；performers 留观察**。

### 上海音乐厅 —— **不值得投入（维持现状）**
- program 已完成；performers 来源无结构化字段，只能低精度散文抽取，**不建议投入**（"来源没有提供"，如实保持 None）。

---

## 8. 无法确认的问题及其原因

1. **SHOAC `projectDesp` 是否覆盖全部 16 条**：已实测 2 个不同项目类型（合唱套曲 / 音乐节音乐会）均返回富含曲目的 `projectDesp`；但全部 16 条未逐一验证，极端情况下个别未上架/已下架项目可能为空。**更新前需在离线 fixture 阶段用批量项目 detail 快照验证覆盖率**。
2. **SHOAC performers 从散文抽取的精度**：无结构化锚点、含历史阵容干扰，未制作标注样本，**无法确认可行**（属观察项）。
3. **上海音乐厅 performers 是否可通过 `enDetail`（英文散文）或 `additionalInfo` 得到更结构化信号**：本次未深入拆解这两个字段；但主 `detail` 已确认无结构化演出字段，故 performers 结论不受影响。
4. **program 扩充后是否影响推荐排序/用户理解**：项目无排序/点击因果数据，UNKNOWN；但不影响推荐纳入（身份/状态不变）。
5. **SHOAC project-detail 接口长期稳定性**：当前无反爬墙（2 次探测 200），但属外部接口，长期稳定性无证据。

---

## 9. 边界与局限声明

本调查为**只读**：未改代码、未新增 fixture、未运行采集/发布、未触碰购票与任何写路径；live 探针仅 5 次（SHOAC 前端页 1、project-detail 2、上海音乐厅 detail 1、API 1）低频只读。所有"字段缺失原因"均以 adapter 代码 + fixture + live 响应三方证据定性；performers 抽取精度未导入新框架验证。

---

## 10. 证据路径

- 正式交付：`M4_S3_RUNS/20261201-201121-900717/m4_s3_recommendations.csv`、`inputs/SHOAC-d1aef….ndjson`、`inputs/_____-ca042….ndjson`（上海音乐厅）
- Adapter：`chordin_event_crawler/sources/shoac.py`（show-detail 硬编码 None：`parse_show_detail_to_events`、`fetch_show_detail`、docstring 头备注 project-detail optional）、`chordin_event_crawler/sources/shanghai_music_hall.py`（`raw_program_text`/`raw_performer_text` 处理）
- Runtime：`scripts/run_shoac.py`（fetch seam 仅 `detail_*.json` show-detail）
- 身份指纹：`chordin_event_crawler/pipeline/dedup.py::make_event_id`（不含 program/performers）
- 既有 fixture：`chordin_event_crawler/fixtures/shoac/detail_1291426021638946816.json`、`discovery.json`
- live 探针：SHOAC `/good/project/detail/old/{projectId}`（200，`projectDesp` 含曲目/艺术家）、上海音乐厅 `/api/project/{id}/detail`（200，`project.detail` 散文、无结构化演出字段）
