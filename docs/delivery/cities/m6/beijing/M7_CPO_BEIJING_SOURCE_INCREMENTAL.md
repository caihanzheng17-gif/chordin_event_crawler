# M7 CPO 北京来源增量建设报告

- 状态：完整（核实 + 最小接入 + 真实 Runtime 验证）
- 日期：2026-12-01
- 范围：`C:\Users\98593\Documents\Chordins\chordin_event_crawler\`
- 对象：中国爱乐乐团（CPO）官方来源；核心目标 = 2027-01-17「名剧笛中笛」
- 结论：**2027-01-17 已能可靠进入现有 Runtime**（最小接入 + 真实运行验证通过）；未发布正式交付。

---

## 0. 核心结论（完成标准）

**CPO 2027-01-17「名剧笛中笛」场次可以可靠进入现有 Runtime。**

- 官方证据存在且稳定：2026-27 乐季日程文章（`art_1694_49322.html`）内嵌第 08 场节目卡，含完整身份（日期/场馆/标题/指挥/独奏/曲目）。
- 既有 CPO Adapter **不能**发现该场（首页仅列出旧乐季 `art_1701` 节目页，且 2026-27 尚无逐场 `art_1701` 节目页），因此按"补充最小解析"路径实现。
- 新增：季节日程卡解析（`parse_season_schedule`）+ 最小 Runtime runner（`run_cpo.py`）。
- **真实运行验证 PASS**：真实采集产出 14 条未来北京场次 / 0 页面错误；01-17 以 `NEEDS_CHECK`/`CLASSICAL` 进入 Runtime，日期/场馆/名称/来源 URL 全部正确。
- 约束全合规：Frozen Core 零改动、不推断 UNKNOWN 票务态、不合并跨来源、不发布正式交付。

---

## 1. 官方场次证据及来源链接

| 项 | 说明 |
|---|---|
| 官方场次 | 2027-01-17「名剧笛中笛」— 陈琳携手帕胡德与李筱熹演绎双长笛歌剧幻想之夜音乐会 |
| 官方来源 URL | `http://www.cpolive.com/art/2026/9/18/art_1694_49322.html`（2026-27 音乐季日程文章，live 可访问） |
| 日期/场馆 | `2027 年 1 月 17 日 星期日 国家大剧院音乐厅` |
| 指挥 | 陈琳 |
| 独奏 | 长笛：埃曼纽・帕胡德；长笛：李筱熹 |
| 曲目 | 柴可夫斯基《罗密欧与朱丽叶》幻想序曲；莫扎特《魔笛》序曲 K.620；福布斯《魔笛》主题幻想曲；柴可夫斯基《哈姆雷特》幻想序曲 Op.67；博尔纳《卡门》幻想曲 等 |

证据在：live 季节页已抓取并保存为运行 fixture `chordin_event_crawler/fixtures/cpo/season_schedule_2026_27.html`（与 live 页字节一致）。

## 2. 2027-01-17 场次身份核实结果

阶段一核实（以当前 live 数据为准，未沿用旧统计）：

1. **是否确有此场**：是。live 官方 2026-27 乐季日程第 08 卡明确列出。
2. **日期/城市/场馆**：明确。`2027-01-17` / 北京 / `国家大剧院`（`split_venue` → venue=国家大剧院, hall=音乐厅）。
3. **是否古典相关**：是。曲目全为柴可夫斯基/莫扎特/福布斯/博尔纳等古典作品 → 分类器 `CLASSICAL`。
4. **是否已有其他来源同场**：**无**。01-17 是当前唯一明确的 CPO 独有未来场次（NCPA/北京音乐厅等未见同场记录）。
5. **现有 CPO Adapter 是否已能发现**：**否**。既有 `discover_program_links` 只读首页 `art_1701_*.html` 链接，而 live 首页仅列旧乐季程序页（ID 399–417，2025-09~2026-06）；实测探测 `art_1701_418..444` 均不存在，2026-27 无逐场程序页。01-17 只存在于季节日程文章的内嵌卡片，既有 adapter 不解析该页。

## 3. 与 NCPA 等来源的覆盖关系

- **12-12 征途的变幻**：NCPA 已覆盖（`b5a34b034fae42de`，国家大剧院 音乐厅，19:30，VERIFIED）。CPO 本次新增观察为其同场并行记录（`36e1ecfac9d0555a`，国家大剧院，无时间→NEEDS_CHECK）。**同场关系，非新增独占场次。**
- **12-20 双峰的协奏**：NCPA 已覆盖（`66152bbcc767067c`，19:30，VERIFIED）。CPO 并行记录 `c3d2a4653614a403`。**同场关系，非新增独占场次。**
- 差异说明：CPO 与 NCPA 的 event_id **不同**（`make_event_id` 含 event_name/start_time/source，二者名称/时间/来源均异）。这是跨来源应有的正常差别；**仅记录匹配关系，未修改/未合并跨来源 dedup**。
- 01-17 及 2027-02-28 之后诸场（02-28/03-07/03-13/04-11/05-08/05-16/05-21/05-25/06-05/06-11/06-26）为 **CPO 独占**（当前 NCPA/北京音乐厅等未见同场），是本轮真正增量。
- 12-12/12-20 的 NCPA 覆盖保持（见 §7）。

## 4. 实际代码改动文件及目的

<无 git，按文件改动清单报告>

**改（CPO 来源，新增最小解析，非重构）：** `chordin_event_crawler/sources/cpo.py`
- 新增 `SeasonCard` dataclass（季节节目卡，字段：title/event_date/venue/conductor/soloists/program/source_url）。
- 新增 `_SEASON_VENUES` / `_SEASON_TRACK_NO_RE` / `_SEASON_ROLE_RE` 常量。
- 新增 `parse_season_schedule(html, url)`：按"含中文日期+北京场馆"行锚定季节性卡片，回退至卡片前导编号 `\d{1,2}` 取标题（防止串到上一张卡的场次体），读指挥/独奏/曲目；不读取时钟（季节页无），不推断任何字段。
- 新增 `season_card_to_event(card, city, today)`：将卡映射为 `ProgramEvent`（start_time=None）复用**未改动**的 `program_to_event`，走既有 `build_event → classify → validate → lifecycle` 管道。
- 新增 `season_schedule_to_events(html, url, city, today)`：批量映射未来北京场次。
- 未改动任何既有 `program_page`/`discover_program_links` 逻辑。

**改（测试）：** `chordin_event_crawler/tests/m6/beijing/test_cpo.py`
- 新增 5 条针对性测试：① 解析出全部 19 卡；② 01-17 卡身份正确；③ 标题不会从上一张卡串入；④ `season_card_to_event` → NEEDS_CHECK/CLASSICAL；⑤ `season_schedule_to_events` 过滤过去+北京。

**新增（运行）：** `scripts/m6/beijing/run_cpo.py`
- 最小 Runtime runner（沿用 `run_cnso.py` 的 audit_log + sqlite_store 接缝）：抓季节页 → 解析卡 → 未来北京场次 → audit NDJSON + SQLite 投影；`--real/--today/--audit-dir/--out/--season-url` 参数；不发布。

**新增（fixture）：** `chordin_event_crawler/fixtures/cpo/season_schedule_2026_27.html`
- live 2026-27 季节页现场快照（离线测试基准，与 live 字节一致）。

## 5. 针对性测试与回归测试结果

```
PYTHONUTF8=1 python -m pytest chordin_event_crawler/tests/m6/beijing/test_cpo.py -q
20 passed                                   # 15 原有 + 5 新增

PYTHONUTF8=1 python -m pytest chordin_event_crawler/tests/ -q
1541 passed, 2 failed, 3 skipped            # 全量
```

- 全量相对改动前（CPO 未改时 1536 passed）新增 **5 passed**（新 CPO 测试）。
- 2 个失败均为**既有、范围外**（CPO 改动前即失败，与本任务无关）：
  - `test_m4_s4_s2_read_current.py::test_success_via_frozen_publisher`（冻结发布层）
  - `test_source_provenance.py::test_ncpa_carries_verified_concert_hall_url`（NCPA `source_url` 既有变更）
- 3 skip 为既有。

## 6. 真实 Runtime 验证结果（独立目录，未覆盖正式交付）

独立输出：`._m7_cpo_verify/`（offline + real 各自独立 audit NDJSON + SQLite），未触碰 `current_run.json`、未发布。以 `--today 2026-11-29` 门控（与仓库近期验证基线一致；01-17 在未来）。

**离线 fixture Runtime**
```
MODE: OFFLINE; cards_future_events=14; errors=0
REBUILD_STATUS=OK observations=14 events_projected=14
```

**真实 Runtime（验收）**
```
MODE: REAL; cards_future_events=14; errors=0
RUN_ID: 7c5d8ef19608441c8084d04f10e8678f
REBUILD_STATUS=OK observations=14 events_projected=14
```

**01-17 场次进入 Runtime，字段正确：**

| 字段 | 值 |
|---|---|
| event_id | `c065d7ad7e8fb4dd` |
| event_name | 名剧笛中笛 |
| event_date | 2027-01-17 |
| city / venue | 北京 / 国家大剧院（hall=音乐厅） |
| start_time | None（季节页未公布钟点 → 如实 NEEDS_CHECK） |
| music_scope / data_status | CLASSICAL / NEEDS_CHECK |
| conductor / soloists | 陈琳 / 长笛：埃曼纽・帕胡德；长笛：李筱熹 |
| source_url | http://www.cpolive.com/art/2026/9/18/art_1694_49322.html |
| ticket_status / price | UNKNOWN / None（未推断） |

**offline 与真实一致性**：两 run 同为 14 场、event_id 集合完全一致、无漂移（fixture 忠实反映 live）。

**14 场构成**：12-12、12-20（NCPA 同场）、01-17、02-28、03-07、03-13、04-11、05-08、05-16、05-21、05-25、06-05、06-11、06-26。（09-19/10-18/10-25/11-08/11-22 五场因 < today 被过去门正确滤除。）

## 7. 12-12、12-20 现有覆盖是否保持

**保持。**

- NCPA 对 12-12（`b5a34b034fae42de`）与 12-20（`66152bbcc767067c`）的正式覆盖在现有交付（`current_run.json` → `20261127-231338-240598`，NCPA-4825… ndjson 内）中原样存在，状态 VERIFIED（有 19:30 钟点）。
- 本轮未修改 NCPA、未触碰正式交付；CPO 运行只是为这两个同场次追加了并行的 CPO 观察（NEEDS_CHECK，因季节页无钟点）。
- **未把这两个同场重复记录误算成新增场次**：报告中明确其为 NCPA 已覆盖的同场关系。

## 8. 工程边界合规

| 边界 | 状态 |
|---|---|
| Frozen Core（`models/event.py`/`dedup.py`/`identity.py`/`event_diff.py`/`event_lifecycle.py`/`quality_flags.py`/`validate.py`） | **零改动**（mtimes 均早于本轮） |
| Event V1.1 / 身份规则 / dedup / 推荐规则 | 零改动 |
| 不推断 UNKNOWN 票务状态 | ticket_status=UNKNOWN、price=None，未推 |
| 不修改 CNSO / NCPA / 北京音乐厅等既有逻辑 | 未触碰（mtimes 早于本轮） |
| 不发布正式交付 / 不修改 current_run.json | 未发布；指针仍 `20261127-231338-240598` |
| 不为单一场次新建通用框架/复杂调度/额外数据层 | 仅季节卡解析 + 最小 runner，无新框架/数据层 |
| 不做无关重构、不重复已完成审计 | 只补最小解析与必要测试 |

## 9. 未解决的问题及后续建议

1. **季节页无逐场钟点** → 所有 CPO 场次均为 `NEEDS_CHECK`（非 recommendable）。当 2026-27 逐场 `art_1701` 程序页发布后（届时 01-17 等将获得 `19:30`），可自然升级为 `VERIFIED`；建议届时把入口切回逐场页。
2. **source_url 为季节页（页级）**：季节首文章页是当前唯一稳定来源，但 `source_url` 对所有卡相同。属如实反映（数据确实来自该页），非逐场 URL；逐场页出现后可替换。
3. **05-25 / 06-05 两场 `music_scope=None`**：`中国爱乐乐团成立27周年特别音乐会`（无曲目）、`古典正青春`（标题泛化）无明确古典证据 → 分类器如实 None（NEEDS_CHECK）。非缺陷，不需改分类器。
4. **跨来源去重观察**：CPO 与 NCPA 的 12-12/12-20 为同场并行记录（不同 event_id）。若未来需统一，属跨来源 dedup 立项范畴，本轮按边界仅记录关系、不合并。
5. **首页旧乐季程序页**：`discover_program_links` 仍指向 2025-26 乐季页；待官网首页切换为当前乐季后，该路径会自动生效，无需额外适配（但当前季节入口以 `run_cpo` 为准）。

---

## 10. M4 正式交付链路接入结论（追加）

> 本节针对 "CPO 独立 Runtime 的 14 场数据，是否已经能够被 M4 正式交付链路消费" 作专题核验。

### 10.1 正式入口与调用路径

M4 正式交付链路是**显式输入驱动**的，无代码级来源注册表：

```
run_cpo.py ──> audit NDJSON（run_header + event 行 + run_meta）
      │
      └── [--input cpo=REAL_RUNTIME=<ndjson>] ──> run_m4_s3_recommendations.run()
              │                                        │
              │ sqlite_store.rebuild(合并全部输入 NDJSON → SQLite 事件投影)
              │ read_recommendable_rows(仅 is_recommendable=1)
              │ recommendation_filter.filter_recommendations(→ 推荐 CSV + manifest)
              └─> publish_m4_s3_current.py（归档 inputs、gate rebuild==PASS、原子更新 current_run.json）
```

- 每个来源的 `run_*.py` 产出 NDJSON 后，是否进入正式交付取决于**发布时是否把它列入 `--input source=evidence_level=path`**（与现有 10 个来源完全相同）。没有任何代码层来源白名单/注册表会拦截新来源。
- `run_m4_s2_read_path.inspect_inputs` 只校验 NDJSON 可解析 + run_id 唯一 + 跨源 F-id（信息性），**无来源校验**。

### 10.2 CPO 是否已进入正式来源输入

**否（当前交付输入集）。** 当前正式交付 `20261127-231338-240598` 的 10 个输入为 SHOAC / meet-in-shanghai / anticket / 上海音乐厅 / 北京音乐厅 / NCPA / szbo / szso / szyyt×2，**不含 CPO（也不含 CNSO/Wu/KAJIMOTO）**；`current_run.json` 指针未改。

但**数据格式层面已完全可被正式链路消费**（见 10.3 验证）。CPO 进入未来正式交付只需在发布时加入 `--input cpo=REAL_RUNTIME=…`（操作步骤，非代码改动）。

### 10.3 独立验证结果（未发布、未破坏原来源）

在隔离目录（`._m7_cpo_m4combined/`）用 CPO 真实 NDJSON + 当前交付的 10 个输入 NDJSON 跑正式链路：

1. **CPO 单独作为输入**：`rebuild=PASS`、`observations=14`、`events_projected=14`、`recommendable_rows=0`。
2. **CPO + 现有 10 输入合并**：`rebuild=PASS`、`run_id_conflicts={}`、`observations=607（+14）`、`events_projected=570（原 556）`、`recommendable_rows=96`（**与原交付一致**，CPO 不新增推荐行）。
3. **合并投影含 CPO 01-17**：`cpo` 源，`2027-01-17 名剧笛中笛`（CLASSICAL / NEEDS_CHECK），同时 NCPA 12-12（`b5a34b034fae42de`）/12-20（`66152bbcc767067c`）仍 VERIFIED 存在 —— **CPO 数据被正式链路完整读取，未破坏任何既有来源**。
4. **推荐 CSV**：96 行，source 分布与现交付完全一致，**0 行来自 CPO**。

### 10.4 代码改动与测试

| 文件 | 改动 | 目的 |
|---|---|---|
| `chordin_event_crawler/tests/m6/beijing/test_cpo.py` | 新增 `test_run_cpo_output_consumed_by_m4_recommendation_entry`（含 import 增加） | 锁入"run_cpo 输出可被正式 M4 推荐入口消费"：离线跑 run_cpo → `rec_entry.run([(nd,cpo,OFLINE_FIXTURE)])` → 断言 rebuild PASS / 投影 14 场 / 01-17 在场 / recommendable_rows=0 |

- **未改动**任何正式链路文件（`run_m4_s3_recommendations.py`/`publish_m4_s3_current.py`/`sqlite_store.py`/`recommendation_filter.py`/`run_m4_s2_read_path.py`）与 Frozen Core —— 它们本已能消费 CPO 数据，无需改。
- 测试：`test_cpo.py` 21 passed（含新增）；全量 **1542 passed / 2 既有范围外失败 / 3 skip**（无新增失败）。

### 10.5 核心问题回答

**CPO 独立 Runtime 的 14 场数据，是否已经能够被 M4 正式交付链路消费？**

**是 —— 数据已被正式链路完整消费/投影。** 全部 14 场（含 01-17）可被 `run_m4_s3_recommendations.run()`/`sqlite_store.rebuild` 读取、合并、投影，无 run_id 冲突、无破坏。

**但有两个现实的"进入正式交付产物"前提未满足：**
1. **未列入当前交付输入集**：要进入某个未来正式交付的推荐 CSV，需在发布时把它加进 `--input`（操作动作，非代码）。
2. **不可推荐**：14 场全是 `NEEDS_CHECK`（季节页无钟点 → `is_recommendable=0`），故**即使列为输入也只会进入事件投影，而不会出现在推荐 CSV**（推荐需 VERIFIED）。当前 CPO 对正式推荐交付贡献为 0 行。

### 10.6 正式交付前阻塞项

- **非阻塞（架构/数据格式）**：无。CPO 已具备正式链路消费能力，本任务已完成最小"接入验证 + 回归测试"。
- **业务阻塞（要进推荐产物）**：CPO 场次当前无钟点 → 全部 NEEDS_CHECK → 不可推荐。**等 2026-27 逐场 `art_1701` 程序页（带 19:30）发布后即可升级 VERIFIED 并进入推荐。**
- **操作**：未来正式发布前在 `--input` 清单加入 `cpo=REAL_RUNTIME=…`（与其它来源一致）。
- 本轮**未发布正式交付**，`current_run.json` 指针保持 `20261127-231338-240598` 未变。
