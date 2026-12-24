# M8 官方营业性演出审批来源三地只读 Adapter 设计审查

核查基准：2026-12-24 官方来源验证样本；仓库只读审查日期：2026-12-24。
范围：广州、北京、武汉洪山；本文件是设计审查，不是实现或运行说明。

## 1. 执行摘要

### 建议

1. **下一阶段先做广州的隔离只读试点。** 现有证据证明其周清单可按相同字节重复读取，并给出许可编号、许可对象、许可事项、演出地址和日期。它最可能补出城市站点线索，但不是完整场次排期；本轮尚未确认任何项目级发现增量。
2. **北京值得作为第二个官方证据 adapter。** 列表→详情→决定书 PDF 路径明确，PDF 的许可文号、日期、场馆和场次质量最好；已知样本与 M7 北京研究重复，当前价值是补充/校验来源，不是已证明的提前发现源。
3. **洪山适合小范围验证“后续变更许可”处理。** 本轮确实把历史原许可和后来带“变更”的许可记录联系起来，但这种联系是按多字段形成的来源内候选关系，不是稳定父事件 ID，也不是完整增量同步契约。
4. 三套网页各自薄解析器，**不要做一个通用网页爬虫**；下游只共享 P5/P6 信封和 P2/P3 处理。现有 `m8_publication` 不承载审批记录：它的语义是手工核验的公开文章/项目线索，Source Registry 也只声明 `project` 能力。
5. 不新建数据库模型，不直接生成 Event。审批行可先成为独立来源的 city-stop Discovery 与字段级 Claims；只有另有证据支持项目归属时才关联 P1 ProjectLead。P4 项目归属不能由标题或日期相似自动推导。

### 来源优先级

| 来源 | 下一阶段优先级 | 目标 | 当前主要风险 |
|---|---|---|---|
| 广州 | **P0：先做隔离试点** | 周清单 Discovery；补充巡演城市候选 | “演出地址”可能是单位名；无单条详情；变更不带明确父许可键 |
| 北京 | **P1：第二个实现** | 高质量许可证据与 PDF 字段补充 | 深分页补采成本；详情/PDF 关联与变更父子关系需保守处理 |
| 洪山 | **P1：小范围变化处理试点** | 周公示 Discovery；保留原许可与变更许可 | 许可号不是父事件 ID；同名/改名容易误关联；无撤销语义 |

这里的 P0/P1 是**实现排序**，不是现有 P0–P6 流程阶段。

## 2. 证据范围和仓库状态

本次使用的官方响应及解析结果已归档在 [`tests/fixtures/m8_official_approval_validation/`](../../tests/fixtures/m8_official_approval_validation/)；核心材料为 `source_matrix.csv`、`records_sample.csv`、`change_comparison.csv`、`request_manifest.json`、`SHA256SUMS.txt` 和 `raw/`。原始验证报告为 [`M8_OFFICIAL_PERFORMANCE_APPROVAL_VALIDATION_20261224.md`](../sources/national/M8_OFFICIAL_PERFORMANCE_APPROVAL_VALIDATION_20261224.md)。

样本回核要点：

- **广州**：最新清单 2026-12-11 至 17 两次读取均为 36 行且 SHA-256 一致；索引和历史页可读取。没有逐记录详情/PDF。
- **北京**：当前 20 条列表重复读取一致；`curPage=100` 历史页可读；详情 HTML 与许可 PDF 均成功读取。PDF 内有 `编号` 和 `许可（备案）号`，应分别保存，不能把详情 URL ID 当许可号。
- **洪山**：当前 2026-12-14 至 18 周页重复读取一致；历史周页可读。旧许可 `420111512026000176` 与后续许可 `420111512026000228` 的标题、主办方、日期和地点对应，后者明确写“变更”。
- 2026-12-24 的 `source_matrix.csv` 状态分别为广州 `REPEATABLE_READ`、北京 `REPEATABLE_READ`、洪山 `INCREMENTAL_VERIFIED`。洪山状态只代表**识别到一条后来明确标记“变更”的记录并与旧记录作来源内关联**。
- 仓库内没有 `.db`、`.sqlite` 或 `.sqlite3` 文件。因此不能声称已查过当前 P1 ProjectLead 或 P2 Claims 持久数据，也不能因文档搜索没命中就断言数据库没有记录。广州样本的 P1/P2/实际 Event 对应情况在能访问数据库前都标 `UNKNOWN`。

## 3. 现有架构核对

### 3.1 `m8_publication` 入口的真实语义

- [`chordins_core/sources/publication_project.py`](../../chordins_core/sources/publication_project.py) 的 `PublicationProject` 接收 publisher、publication ref、project ref/name、公开 URL、发布时间和城市成熟度；`to_discovery_records()` 以 `(publisher_id, publication_ref)` 形成来源发现身份、按城市发出 P5 `project` 记录；`to_project_lead()` 生成 P1 `ProjectLead`。类注释明确这是维护者整理的 intake，不是平台 crawler。
- [`chordins_core/sources/registry.py`](../../chordins_core/sources/registry.py) 的 `default_registry()`（M8 行约 399–408）将 `m8_publication` 登记为 `Discovery`、`discovery_kinds=(project,)`、`curated/manual per observation window`，不声称城市覆盖。
- [`scripts/run_m8_publication_project_intake.py`](../../scripts/run_m8_publication_project_intake.py) 的 `load_publications()` 在打开 DB 前先校验完整 JSON；`to_inputs()` 生成 P6 `DiscoveryInput`；`main()` 要求维护者明确提供 P1 ProjectTracker、P6 DiscoveryIntegration、P2/P3 evidence 三个 DB 路径，并注入 ProjectLead handler 和 Discovery Fact Claim processor。
- 所以审批记录不能塞进 `PublicationProject`：许可号不是 publication ref；审批日不是文章发布时间；审批行可能是一个城市多个场次；`to_project_lead()` 会把每个“项目”写入 P1，造成许可身份与巡演项目身份混淆。

### 3.2 可直接复用的层

| 现有层 | 实际代码职责 | 对审批的复用方式/限制 |
|---|---|---|
| P5 | [`sources/registry.py`](../../chordins_core/sources/registry.py)：`DiscoveryRecord`、`SourceCapability`、`DiscoveryResultCollector`。Collector 是内存累计，不是原始网页存储。 | 每个来源保持独立 source slug；按许可记录发 city-stop Discovery；能力登记不等于覆盖。 |
| P6-A | [`pipeline/discovery_integration.py`](../../chordins_core/pipeline/discovery_integration.py)：`DiscoveryInput`、`DiscoveryIntegrationStore.upsert_result()`、`DiscoveryIntegrator.submit()`，稳定键为 `(source, discovery_identity, kind, city)`，记录窗口、处理状态和重试。 | 复用幂等发现登记和运行状态。不要为审批配置 Event 写入 handler。P6 的 `CONCRETE_EVENT` 类别只是分类/握手；`ConcreteEventRecorder.route()` 明确不写 Event。 |
| P1 | [`sources/wu_project_lead.py`](../../chordins_core/sources/wu_project_lead.py)：`ProjectLead`、`ProjectTrackerStore`，项目 key 和各城市 maturity。 | 只对有独立证据支持的全国巡演/项目使用。单个许可不自动成为 ProjectLead；不得将多个许可凭标题相似自动并成项目。 |
| P2 | [`pipeline/evidence_claim.py`](../../chordins_core/pipeline/evidence_claim.py)：`EvidenceStore.record_discovery()` 按内容 hash 建版本、每次追加 Observation；`add_claim()` 用确定性 claim id 去重；`claim_relations` 支持 `CORRECTS`/`SUPERSEDES`，withdrawals 追加且不删旧 Claim。 | 记录许可号、原始事项、申请主体、日期和原始地址等 discovery-level Claim。保留来源区分，不能写 Event-level 的 `event_date`/`venue` 结论。 |
| P3 | [`pipeline/fact_assessment.py`](../../chordins_core/pipeline/fact_assessment.py)：`FactAssessmentStore.assess()` 读取有效 P2 Claims；确认阈值配置缺失时显式 `UNKNOWN/undecided`。 | 复用字段评估；单条官方许可不自动形成跨来源确认。不要新增默认阈值或将许可视作实际履演事实。 |
| P4 | [`pipeline/project_event_link.py`](../../chordins_core/pipeline/project_event_link.py)：`add_candidate()` 保存未确认候选；`ensure_formal()` 只接受有效 `project_ownership` Claim。 | 相似标题/日期可留待人工审查；没有明确归属 Claim 不建正式项目—场次链接。审批许可通常只支持“获准活动”的字段，不证明它属于已登记巡演项目。 |

### 3.3 不应复用的层

- [`models/raw_candidate.py`](../../chordins_core/models/raw_candidate.py) 有 `raw_page_content` 字段，但只是 Event 页面解析前的内存数据类，不是通用审批存储，也没有许可号/文书关系。
- [`pipeline/source_tracker.py`](../../chordins_core/pipeline/source_tracker.py) 用 Event-like 字段并调用冻结的 `event_diff.diff_events`；它适合已有来源 Event/lead maturity，不适合把许可变更强行映射成 Event 字段 diff。其 `current` 保存 JSON 字段快照，也不是原始 HTTP/PDF 证据档案。
- [`pipeline/audit_log.py`](../../chordins_core/pipeline/audit_log.py) 保存已经构建的 Event 快照；审批候选不是 Event，不能写入这个 Event 审计流。
- P2/P3 的 DiscoveryFactClaimAssessor（[`pipeline/discovery_fact_claim.py`](../../chordins_core/pipeline/discovery_fact_claim.py)）当前只自动提取 `kind`、`city`、`date_range`、`source_url`、`discovery_identity` 五个 discovery 谓词，不会自动保留许可主体、许可号、名称或 raw address。不能假设把完整对象放进 P6 `payload` 就会被保存：P6 目前只为 `ProjectLead` 序列化结构化 payload，普通对象回放会退回 envelope。

### 3.4 Source Registry 的决策

现有 P5 `default_registry()` 登记了 `m8_publication`，但没有登记 `gd_whly_approval` 或 `cq_whly_approval`。后两者已有独立的审批候选解析/runner（见 [`sources/gd_whly_approval.py`](../../chordins_core/sources/gd_whly_approval.py)、[`sources/cq_whly_approval.py`](../../chordins_core/sources/cq_whly_approval.py)），其中 CQ runner（[`scripts/m7/chongqing/run_cq_whly_approval.py`](../../scripts/m7/chongqing/run_cq_whly_approval.py)）输出隔离 NDJSON/CSV、声明不产 Event。

下一轮若正式接到 P5/P6，**需要三个来源各自的 SourceCapability 声明**，而不是把它们写成一个 `m8_publication` source 或一个“全国审批”来源。能力登记可分别写“北京/广州/洪山，`concrete_stop` discovery”；它仅声明来源能力，不代表数据已覆盖，也不改变任何 Event 流。现在不改 Registry。

## 4. 最小统一数据流

```mermaid
flowchart LR
  A[广州周清单解析器] --> N[审批记录来源信封]
  B[北京列表/详情/PDF解析器] --> N
  C[洪山周公示解析器] --> N
  N --> P5[P5 DiscoveryRecord / SourceCapability]
  P5 --> P6[P6 DiscoveryIntegrationStore + observation window]
  P6 --> C1[P2 discovery-level Claims]
  C1 --> P3[P3 field Assessment]
  P1[P1 ProjectLead only when independently identified] -. optional, evidence gated .-> P4[P4 candidate/formal project link]
  P3 --> R[manual/existing source corroboration]
  R --> V[existing Event V1.1 verification]
  V --> G[VERIFIED + CLASSICAL recommendation gate]
```

建议最小实现拆成两件，不做“大一统审批系统”：

1. **三个薄 source parser/collector**：各自理解列表、分页、详情或附件，产出原始字段和来源身份；模式参考 `gd_whly_approval`/`cq_whly_approval` 的 `ApprovalCandidate` 与离线/真实读取分界。源结构差异较大，不共享 HTML selector，也不合并 source slug。
2. **一个很薄的 P5/P6 bridge**：把 parser 的一条许可记录映射到既有 `DiscoveryInput`；调用已有 `DiscoveryIntegrator` 和 P2/P3 公共接口。它须用隔离 DB 路径和明确 observation window，不复用当前 Event/P1 生产库。

`DiscoveryInput` 的 `discovery_identity` 用来源内许可记录键；`kind=concrete_stop` 仅表示这条发现是城市级具体活动候选，**不是 Event 已核实**。在审批 bridge 中不配置 `ConcreteEventRecorder` 或 Event handler；默认 P6 可登记/分类而不写 Event。确有跨城巡演且项目身份被独立证据确认时，再用 P1 ProjectLead；在此之前审批行保持城市级候选，不制造巡演 key。

当前通用 P6-B assessor 只生成五种通用 discovery Claims。为保存审批字段，下一阶段需在现有 P2 `EvidenceStore.add_claim()` 与 P3 `FactAssessmentStore.assess()` 上增加很薄的字段 Claim 处理逻辑（或让 bridge 显式调用这些现有接口），谓词均保持 `discovery_approval_*` 前缀，例如 `discovery_approval_no`、`discovery_approval_title`、`discovery_approval_applicant`、`discovery_approval_date`、`discovery_approved_performance_dates`、`discovery_venue_address_raw`、`discovery_record_type`。不扩展 P2/P3 schema，不把许可原文映射为已经核实的 Event predicates；门槛未配置时让 P3 保持 UNKNOWN。

## 5. 原始审批证据和字段处理约定

设计字段，不代表新增表：

- `source`、官方列表/详情/PDF URL、`observed_at`（本地读取时间）、HTTP 状态/Content-Type/响应字节数；
- 本地源记录 ID（网页 post/detail id）和许可文号分别保存；文号不能当 Event ID；
- 每个来源原始列/原始正文：许可事项、许可对象/申请人、审批日期、原始演出日期、原始演出地址、业务类型/决定类型；
- 原始页/PDF 证据文件及 SHA-256；解析状态、解析器版本；若无附件则明确记录；
- 规范化城市、场馆字段只有在证据足够时填写；原地址始终保留。

现有 P2 `record_discovery()` 会保存内容 hash、版本号和观察时间，但**不保存整份 HTML/PDF 字节**。P6 的 `DiscoveryIntegrationStore` 保存稳定发现结果/处理状态和有限 payload 回放缓存，也不是原始网页档案。最小做法是每次运行将原始响应放在隔离 run artifact 目录，由 P2 discovery version 保存规范化记录 hash、field Claims 保存对应值与 source URL；manifest 留下 URL、观察时间、status、Content-Type、SHA-256。不要将扫描 PDF 内容放入 Event 审计文件。

关键时间必须分离：

- 审批/许可日期来自决定文书或表格；
- 演出日期是未来活动日期/区间，未给开演时间时保持缺失；
- 页面显示的发文/文章日期是来源发布时间；
- `observed_at` 是 Chordins 实际请求时间。

审批日不等于来源首次可见日；请求日也不等于文章首次发布日。

## 6. 广州设计

### 读取和补采

入口：[广州市营业性演出许可索引](http://wglj.gz.gov.cn/zwgk/xyxxsgs/xzxk/index.html)。当前索引包含周文章和 `index_2.html` 等历史归档。首轮完整走索引页发现周文章，按文章 ID 去重后读取每期表；运行 manifest 明确哪些索引页/周页成功、失败、解析空或未请求。失败周不能被记为成功空结果。

定期读取不能只抓“最新一周”：先抓当前索引和最近已知周页，保留至少一段重叠窗口；周期性从第一页复核归档索引与所有历史周文章 ID，补齐之前失败的周。页面没有 `updated_since` 游标，无法证明只抓新索引就不会漏掉补发/回填记录。最大页数/最大文章数如设上限，输出标成 partial 而不是 complete。

### 许可记录和字段

- 业务唯一键：`(gz_approval, 许可编号)`；来源文章/post id 是周刊来源键，行号只作辅助定位。若同一周表内出现重复许可号，保留原始行并交人工判断，不按标题合并。
- 相同许可号、相同规范化内容：同记录重复 Observation，不新增 Claim；相同许可号内容变化：追加新 P2 版本和 Observation，不覆盖旧版本。
- 保留 `许可对象` 原文为申请/许可主体字段，不直接映射成主办单位或演出者；保留 `许可事项` 原文名称/完整描述；`业务类型` 单列，出现“变更”也不自动找父许可。
- `演出地址` 原值不规范化丢失。若值为运营单位或公司名而非明确场馆，`venue_normalized` 留空/待核，不能从地址列猜剧院。
- 日期保存源文本与解析出的单日/区间；没有具体开演钟点时不填 `start_time`。城市归属优先取明确地址，若只有市级审批范围/机构名，保留来源 jurisdiction 并将 city venue mapping 标为待确认。
- 一条许可含连续演出区间时是一条许可候选观察，不能把区间内每个日期当作独立 Event。若一条表行确实列多座城市，再按有证据的城市拆分 Discovery。

### 项目和变更

广州最适合作为城市站点候选池：例如国际团体/艺术家许可可能较早出现于场馆页，但审批清单无单条详情、节目/实际场次时间有限。只有独立来源证明相同巡演项目后，才把不同城市站点接入同一个 P1 ProjectLead。许可记录中的“非内地变更”是决定类型，不等同于与某一历史许可建立了父子关系。无明确引用许可号时保留两条独立许可观察和“可能变更”审查注记，不写 P2 `SUPERSEDES`。

## 7. 北京设计

### 读取和补采

入口：[北京市文旅局结果公示](https://banshi.whlyj.beijing.gov.cn/cms/web/whj/index.jsp)。按照列表上的分页状态读取当前页，按列表记录 id 读取详情，再跟随详情中真实链接下载 PDF；不要自行拼接 PDF 地址。首次回溯从当前页按分页逐步走历史页，保存各页记录 id 和内容 hash。`curPage=100` 本轮能读只证明该页可访问，不证明它是最早/最完整页。用明确页上限和停止条件；遇到连续空页/重复页可停，页上限到达必须标 partial。

每次常规轮询读取最新页及一段重叠页，周期性从首到末页审计历史索引；详情/PDF 失败按该记录重试，不把未取到 PDF 当作“无附件”或许可撤销。

### 身份、PDF 和变更

- 来源记录键优先网页 detail id；业务许可标识保存 PDF 中的 `许可（备案）号`；决定文书 `编号` 单独存。多号字段不可互换。
- HTML 用于索引标题、发文/页面元信息及附件链接；PDF 优先作为许可决定正文的官方证据。冲突时保留两边原值及 URL/哈希，形成 P2 不同 field Claim，标为冲突/待核，不覆盖。
- PDF 文书日期/批准日期、许可的演出日期、网页发布时间分别存。决定书有日期区间或多日期时原文保留，并按许可给出的 `共 N 场` 记录场次数；不能将许可日期误作演出日。
- 保存 detail HTML 与 PDF 的独立 SHA-256。PDF 下载/文字提取失败保留原始 HTTP 状态和解析错误；先人工复核该样本，不能根据 HTML 标题补造 PDF 内容。
- 许可号用于去重相同决定；detail id 保留作为原网页定位键。若后续“变更”有新 detail id/许可号，作为新决定版本/记录保存。只有文书明确引用原决定号，才能形成显式 P2 `CORRECTS`/`SUPERSEDES`；仅标题含“变更”而未注明父许可时不自动写关系。

### 来源价值

北京最明确的是官方许可决定书能支撑日期/地点/场次等 field Claims。2026-12-24 样本“琴韵流光——沈凡秀与朋友们的管风琴音乐会（变更）”已在 [`M7_BEIJING_PERFORMANCE_APPROVAL_DATA_VALIDATION.md`](../sources/cities/m6/beijing/M7_BEIJING_PERFORMANCE_APPROVAL_DATA_VALIDATION.md) 记录，不计新发现。字段完整不等于比国家大剧院/演出机构更早。

## 8. 武汉洪山设计

### 读取和补采

入口：[洪山区行政许可公示栏目](https://www.hongshan.gov.cn/xxgk/jbxxgk/xk/)。逐篇读取周公示及其历史归档，保留周标题、列表 URL、网页发布时间、发布部门与正文表格；已发现新旧路径并存，绝不能只按一条 URL 前缀拼接历史文章。按文章 URL/post id 去重页面，许可文书号去重记录。

第一次回溯按可见归档全量读取；周期运行读取当前周及上一期重叠窗口，并周期性扫描归档索引补漏。成功读取某一期但解析为零行与网络/结构失败必须分别表示；没有见到旧记录不能推断它已撤销。

### 原许可和变更许可

每个许可文书号是一个独立决定记录键。原许可 `420111512026000176` 和后续 `420111512026000228` 必须分别保留各自 HTML、许可号、许可日期、标题、申请人、演出日期和地点；不覆盖旧许可。

设计关联判据至少需：

1. 后续文书标题/许可事项明确包含“变更”等来源原文标记；
2. 行政相对人匹配；
3. 同一日期/地点/艺术家等至少一项强锚点，或文书明确引用原许可号；
4. 标题归一只去除表面差异，不把标题相似作为单独证据。

若强锚点冲突、缺失或多条候选，关联状态留 `UNKNOWN`/unlinked，分别保留两个 permit Discovery。此次 `#176`→`#228` 是通过申请人、日期、地点、标题主体及“变更”字样作来源内候选关联；没有稳定父 ID，不能当作官方 parent-child key，也不应自动创建 P2 `SUPERSEDES` 关系。

未来若网页明确发布撤销/取消许可决定，应新增该决定自己的观察/Claims；只有清楚说明目标许可号时才用 P2 关系/撤回语义。单纯从周清单消失、或后续周没有重复出现，不产生取消结论。

## 9. 广州跨城候选与仓库交叉核对

核对范围：M7 文档、现有 fixture 和仓库文本。`find .` 没有发现 P1/P2 SQLite 文件，因此数据库内的 ProjectLead、Claim 和 Event 是否存在均无法证明。`UNKNOWN` 不等于“没有”。

| 候选 | 官方审批 | 仓库既有对应 Event | 既有 Discovery/ProjectLead | 项目/城市站点关系 | 艺术家 | 主办/申请主体 | 节目/系列 | 现有来源首次记录 | 官方审批可见时间 | 增量结论与证据 |
|---|---|---|---|---|---|---|---|---|---|---|
| 广州《肖邦全集 I：溯源》——波罗乃兹舞曲，2027-01-16；许可 `440100522026002022`；许可对象上海思启文化传播有限公司，地址列广东省星海音乐厅 | **YES**，广州最新周清单 | 广州 Event：**UNKNOWN**（M7 文档未找到同城对应项，数据库不可读） | **UNKNOWN**（无 P1/P2 DB） | 与温州 2027-01-15 项目**UNKNOWN**；仅有相同系列/子标题且相邻日程，不能据此认定同一巡演 | 广州许可列波兰钢琴家 `SZCZEPANIK PIOTR TOMASZ`；温州 detail fixture 没有表演者字段，**UNKNOWN** | 广州许可对象明确；温州相关申请/主办主体在已核材料中**UNKNOWN** | 温州 fixture `productId=10177400`：`《肖邦全集I：溯源》——波罗乃兹舞曲`；节目标题**YES**，同一项目身份仍 UNKNOWN | Wenzhou M7 来源/交付记录在 2026-12-20；fixture 有温州 2027-01-15 19:30 场次 | **UNKNOWN**。可能补广州站，但跨城项目同一性和既有 DB 状态未知。广州许可日期 12-16、周清单索引显示 12-22 发布；本轮请求为 12-24，不能把许可日期当首见时间。证据：[`M7_WENZHOU_WZDJY_FORMAL_PUBLISH_20261220.md`](../delivery/cities/m7/wenzhou/M7_WENZHOU_WZDJY_FORMAL_PUBLISH_20261220.md)、`chordins_core/fixtures/wzdjy/shows_10177400.json`、广州 raw 周表 `post_11165675`。 |
| 广州《爱·永恒》理查德·克莱德曼钢琴音乐会 2027 冬季巡演—广州站，2027-01-03；许可 `440100522026002010` | **YES** | 广州 exact Event：文档检索未见；DB 不可读，故最终为 **UNKNOWN** | **UNKNOWN**（DB 不可读） | 与 Wuxi Dec-20、Chongqing 其他克莱德曼演出可能相关；广州明确称“冬季巡演—广州站”，但其他城活动的组织关系/项目 key 未证明，整体 **UNKNOWN** | 与 Wuxi/Chongqing 既有资料的艺人名均为克莱德曼，**YES** | 广州申请主体为广州畅享娱乐文化经纪有限公司；Wuxi 发布项无申请主体，Chongqing 材料主体不同/不可比，**UNKNOWN** | 广州标题含“爱·永恒”；Wuxi 是“爱·永恒—2027新年钢琴音乐会”，标题系列接近但不是节目单证明，**UNKNOWN** | Wuxi M7 研究 12-18、交付 12-19 记录 12-20 演出；Chongqing 文档另有 12-08 / 12-28 克莱德曼项目 | **UNKNOWN**。存在潜在新广州城市站，但不能靠相同艺术家或系列名认作同巡演。广州清单索引日 12-22；无首次可见时间/源端 P1/P2 状态。证据：[`M7_WUXI_CITYWIDE_CLASSICAL_SUPPLY_RECON_20261218.md`](../sources/cities/m7/wuxi/M7_WUXI_CITYWIDE_CLASSICAL_SUPPLY_RECON_20261218.md)、[`M7_WUXI_FORMAL_PUBLISH_20261219.md`](../delivery/cities/m7/wuxi/M7_WUXI_FORMAL_PUBLISH_20261219.md)、`wxdjy/floor_billboard.json` product `9786200`。 |
| 《最终幻想VII重生》交响音乐会，2027-05-29 至 30；许可 `440100522026001893` | **YES**，2026-11-24 至 30 周清单 | exact Event：M7 文档未搜到；数据库不可读，最终 **UNKNOWN** | **UNKNOWN**（DB 不可读） | 单广州审批样本，没有第二城市站证据，**UNKNOWN** | 许可事项列 ARNOLD WILLIAM ROTH 等 198 人；无法由名称确认 orchestra/artist identity | 许可对象为广东星之苑演出有限公司 | 标题含游戏作品和“交响音乐会”，无曲目/节目单 | M7 文档未找到 exact title；首次来源发现未知 | 许可日期 2026-11-25，周清单文章归档于 2026-11-24 至 30；具体首次公开时间未知 | **UNKNOWN** 是否为仓库新增；审批来源提供具体日期段/地址字符串。不能仅凭“交响音乐会”判 `CLASSICAL`；在取得曲目/演出形式证据前 scope=UNKNOWN、不得自动进入推荐。证据：归档广州历史周表 `post_11134280` 与许可 `440100522026001893`。 |

### 交叉核对结论

- **肖邦**：有强标题/系列匹配和一天相邻场次，支持进入人工项目匹配队列；温州详情缺艺术家字段、主办主体未对齐，不能确认同一巡演，也不能说广州审批带来确定增量。
- **克莱德曼**：广州“冬季巡演—广州站”是值得人工检查的潜在补城市线索。既有 Wuxi 与 Chongqing 项目证明仓库已有该艺人/同名演出，但没有相同 promoter/共同 project key。不能把相似标题自动匹配。
- **FFVII**：是具体许可记录候选，但既有 Event/P1/P2 状态在数据库不可读；游戏音乐交响节目不自动等于 Chordins 的 `CLASSICAL` scope。
- 没有可比较的可靠“官方第一次公开观察时刻”。来源给出的许可日期、列表刊发日期、Chordins 观察日是不同时间。**目前没有实证证明审批源早于既有渠道。**

## 10. 三来源细化成本/收益和实施门槛

| 维度 | 广州 | 北京 | 洪山 |
|---|---|---|---|
| 读取稳定性 | 周表重复 SHA 一致，历史 index 可达 | 当前列表重复一致，历史页/详情/PDF 可达 | 当前周页重复一致，多个历史 URL 可达 |
| 字段完整性 | 许可号/日期/对象/事项/地址/演出时间；无单条详情、演员和时刻少 | HTML + PDF 字段最完整，含决定编号、许可号、场馆、日期、场次 | 表格含相对人、统一信用代码、许可号、演出名、许可时间、演出时间、地点 |
| 维护成本 | 低–中：index/周页分页和补周；无附件解析 | 中：列表深分页、详情/PDF fetch、PDF 文本/附件断链 | 低–中：历史归档路径和周页；无详情附件 |
| 证据质量 | 官方周表，具体记录级详情缺失 | 决定 PDF 可作为直接原始文书证据 | 官方许可公示，具体字段可直接读取 |
| 发现价值 | 中高：潜在新城市站、国际项目 | 中：官方证据更强，提前发现尚未证明 | 中：本地项目/变更线索，跨市价值有限 |
| 变更能力 | 可识别 `业务类型=变更`，父关系未知 | 页面/文书可发现变更字样；父关系逐项核实 | 已有一次来源内候选关系实证，无父 ID/撤销语义 |
| 误判主要风险 | 把申请/许可对象当主办方；把“演出地址”当规范 venue；变更误连 | 把页面发布时间当许可日期；PDF/HTML 字段冲突；深页漏采 | 标题归一过强；许可号误作事件 ID；周公示缺席误作取消 |
| 最小接入复杂度 | 低 | 中 | 低–中 |
| 进入实现判断 | **值得先做隔离试点** | **值得实现为高质量 evidence source** | **值得小范围试跑变更保留** |

统一准入要求：有 fixture-driven parser tests；每次 run 写响应 manifest 和 raw hashes；扫描状态区分 complete/partial/failed；与现有场馆/票务来源只交叉核验、不自动合并；DB paths 必须显式传入隔离环境；没有证明安全前不能触发 M4 发布流程。

## 11. 最小实现清单（后续授权后，不属于本轮）

### 预计新增/修改位置

- 新增 3 个来源薄适配器：`chordins_core/sources/m8_guangzhou_approval.py`、`m8_beijing_approval.py`、`m8_hongshan_approval.py`（具体命名按现有 slug；此处仅建议）。
- 新增一条采集/桥接 CLI：可以沿用 `run_cq_whly_approval.py` 的 `--out`、partial scan 和 offline/real 边界，然后以显式 DB 参数复用 `DiscoveryIntegrator`。不把网络采集塞进 `run_m8_publication_project_intake.py`。
- 新增各 source parser tests/fixtures；需要 P5/P6 bridge 对审批字段生成 Claims 的窄扩展，不改数据库 schema，不改 Event/Frozen Core。
- 若启用 P5/P6，添加三个 source capability rows；不登记为 `m8_publication`，也不将 capability 声明作 coverage 证据。

### Source-specific exact dedupe/version identity

| 来源 | 行/记录 identity | 重复读取 | 变更处理 |
|---|---|---|---|
| 广州 | `(gz_approval, permit_no)`；另存 weekly post id + row number | 同 permit/hash：追加 observation，不增版本；内容 hash 变化：新 P2 version | 另有 permit number 或明确变更指示时保留新决定；无父键只留 candidate relation |
| 北京 | detail page id 为源记录定位键，PDF `许可号` 为业务许可标识；决定文书编号再单列 | 相同 detail id/permit/hash 幂等；PDF 字节变化保留新版本和两个 PDF 哈希 | 新 detail/PDF 决定单独记录；只有明确引用原号才建 `CORRECTS`/`SUPERSEDES` |
| 洪山 | `(wh_hongshan_approval, permit_doc_no)`；post id + table row 是定位信息 | 同 permit/hash 是 repeat observation；同 permit 文本变化追加 version | #176/#228 分离存；本轮匹配只作可追踪来源内候选，不覆盖原记录；缺父号时不建正式 P2 relation |

## 12. 未解决项

1. P1/P2 当前库不可读：没有 repo SQLite 数据文件。实施前须从受控环境以只读方式检查对应广州/P1 项目与 Claims；本轮不访问或修改外部 DB。
2. 广州单条样本的场馆标准化、是否有同一许可号跨周版本、附件深层链接缺失行为尚未全覆盖。
3. 北京历史页的准确终点/是否存在归档缝隙和全页回填成本未测完；一个 `curPage=100` 页可访问不证明完整。
4. 洪山“变更”与原决定关联当前没有父许可证号，如何将来源内 association 与 P2 的 `SUPERSEDES` 区分还需实施规则；撤销/取消样本未验证。
5. 广州肖邦/克莱德曼是否属于同一 tour，申请主体是否同一、艺术家是否一致，及 P1 ProjectLead/P2 Claims 中是否已有项目，均 UNKNOWN。
6. 审批许可能支撑许可事实，但平台/文书没有提供的演出时刻、曲目、开票状态、实际举行状态不能补造。推荐 gate 继续只看现有 Event `VERIFIED + CLASSICAL`；`ticket_status=UNKNOWN` 维持 UNKNOWN。

## 13. 最终决策

- **广州：GO to isolated adapter implementation design/fixture tests**，先做周索引和 36 行表格重复/补周处理；P1/P2 交叉核对后再决定是否进入产品化采集。
- **北京：GO to thin evidence adapter design**，用 PDF 作为补充证据源，分页与原/变更决定分离保留；不宣称提前发现。
- **洪山：GO to bounded change-tracking pilot**，目标只验证许可级新增、重复和明确变更记录留档；不要扩成取消/延期自动判定。
- 三者分别实现薄的来源读取层，共享 P5/P6/P2/P3 bridge；不共用一个“审批事件”平行模型，不直接创建 Event。P4 项目关联仍以项目归属 Claim 为门槛。

本设计审查未实现任何 Adapter、未修改 Source Registry、P1–P6、Event V1.1、Frozen Core、数据库或生产指针。
