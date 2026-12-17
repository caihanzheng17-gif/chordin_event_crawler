# 西安 SnPAC OCR P2 接入设计 + 第二独立来源调查

- **日期**：2026-12-17
- **范围**：两个独立工作包（**只读调查与设计**，不实施生产接入）——A. SnPAC OCR 最小 P2 接入设计；B. 西安第二独立来源调查。
- **结论速览**：
  - **A（OCR→P2）**：可行且推荐——复用既有 P2 `EvidenceStore`（`evidence_claims.db`，只增不改），OCR 只产 **候选** Evidence Claim，`object_json.manual_confirmed=false` 为默认；候选**不**进入 P3 assessment 的 VERIFIED/CONFIRMED 路径；通过确定性 `claim_id` + 图片 `content_hash` 版本号实现幂等与"图片变化不混淆"；OCR 按需（装 `ocr` 组 + 显式 CLI）执行，零默认运行成本。不新增 DB、不改 Frozen Core / M4。
  - **B（第二来源）**：**未发现可行的第二运营类独立官方来源**。复核确认 XSO 独立站 `xsochina.com` 仍 DNS 不可解析；SNPAC 现场（2026-12-17 快照 32 条）已包含 **XSO 2027 音乐季全季** + 西安音乐厅/陕西大剧院/开元大剧院全部古典供给，本身即是官方主体（陕西大剧院·西安音乐厅集团/XSO）的权威票务通道；西安文旅局 `wlj.xa.gov.cn` 仅发布演出经纪机构**资质许可**公示（非具体场次排期）、无结构化演出日历；省级陕西文旅厅仍不可达。→ **西安维持单源 SnPAC**，补强方向是 OCR P2 曲目证据（而非第二源）。

---

## 一、OCR P2 最小接入设计（工作包 A）

### 1.1 OCR 如何形成 P2 候选 Evidence Claim

- **沿用既有 P2 `EvidenceStore`**（`chordins_core/pipeline/evidence_claim.py`，`evidence_claims.db`，append-only、确定性 `claim_id`、幂等）。**不新增证据数据库/基础设施**。
- 以**来源层 Claim 生产者**方式实现（对齐 `sources/ownership_claim.py` 的"source-layer producer + 严格不越界"模式），新增一个**旁路模块**（如 `chordins_core/sources/snpac_ocr.py`，仅 OCR 专属，不接 Event 主链）：
  - 输入：SnPAC 一档节目的 OCR 结构化输出（`_snpac_ocr_pilot/out/{pid}.json` 形状）。
  - 输出：每档节目、每个**候选字段**（如某作曲家中外文名、某曲目、某演出者）→ `EvidenceStore.add_claim(...)`。
- **候选语义词**：OCR 只形成"来源宣称存在该字段"的 **候选** Claim，`object_json.manual_confirmed=false` 恒为默认；**绝不**因 OCR 文本自动产生已确认/已验证事实。
- `subject_uri` 建议：`program:<snpac>:<programId>`（节目层主体，与 Event `event_id`、P1 `proj:`、discovery `disco:` 身份分离）。
- `predicate` 建议（OCR 专属，显式隔离，避免与 Event 层谓词混淆）：
  - `ocr_repertoire_zh` / `ocr_repertoire_en`（曲目/作曲家，中英分列或其组合）
  - `ocr_performer`（演出者/角色）
  - `ocr_conductor`（指挥）
  - `ocr_note`（正文性描述，供佐证）
- `independence`：默认 `INDEPENDENT`（OCR 是来源内独立语句的证据；若为同图多块派生的备注可标 `DERIVED`）。

### 1.2 保存原始 OCR 文本、置信度、图片 URL、页码与页面类型

`object_json` 标准化（最小必需字段）：

```json
{
  "kind": "ocr",
  "engine": "rapidocr-onnxruntime",
  "engine_version_short": "cpu-v1",        // 可选，便于复现
  "program_id": 6235,
  "page": 2,                               // 页码（图片 idx）
  "page_type": "program_sheet",            // program_sheet|intro_text|poster|role_card|decorative
  "raw_text": "《漫步街上》选自歌剧《艺术家的生涯》",
  "score": 0.89,                           // 该块置信度
  "evidence_img_url": "https://ticketimg.snpac.com/pic/theatre/<hash>.png",
  "image_content_hash": "<hex>",           // 该图内容指纹（防护"图变"）
  "cross_page": false,
  "manual_confirmed": false                // 恒默认 false
}
```

（`raw_text` 保留**原始**文本块，不做人工润色覆盖；`score` 留存供后续阈值评估，但**不作为充分条件**。）

### 1.3 区分页面类型

在 OCR 提取/后处理阶段对每图打标 `page_type`（启发式，基于版面特征，可叠加人释确认）：
- `program_sheet`（曲目单页）：出现"曲目单/曲目/乐章/作品编号 OP."等，多行条目，**核心曲目证据首选**。
- `intro_text`（纯文本简介正文）：长段落、高置信正文，**姓名/佐证次选**。
- `poster`（海报封面）：装饰性大标题/艺术字体，**降权**。
- `role_card`（角色卡/底纹）：姓名+角色的小字、常带底纹，**高误读风险、须跨页互证**。
- `decorative`（装饰叠字/极小字号）：如 `PROGRAMME` 叠压、角落小字，**排除**（不做证据字段）。

人工核验 (28b0cd9) 结论已证实：program_sheet/intro_text 效果好、poster/role_card/decorative 风险高 → 设计上**页面分级采信**。

### 1.4 关联同节目不同页面相同字段

- **不做简单多数投票**（人工核验结论明确禁止）。采用 **"跨页交叉 + 正文/权威兜底"** 优先：
  - 同一字段（如姓名 `王云鹏`）在 program_sheet/intro_text 多页正确 → 采用；
  - poster/role_card 的单处高置信误读（`王云鸭`0.69 / `薛皓琅`0.81）**不**覆盖正确页；
  - 可叠加**权威清单兜底**（SnPAC `getProgramById` 的 `cnName`/`smallCategory` 结构化字段）做最终校验。
- 实现上：候选 Claim 可带 `cross_page: true` + `cp_hits: N`（同字段跨页命中数）作为**待人工/规则复核**的元信息；但**cross_page 本身不把候选升级为已确认**。

### 1.5 保持 `manual_confirmed=false` 默认状态

- `add_claim` 路径中 **`object_json.manual_confirmed` 恒写 false**；抽取不进任何"已确认"视图。
- 人工核验 (28b0cd9) **只限定**到实际核验的 9 图/36 字段；**不**因抽样核验把整批标记为人工确认。
- 仅当后续有**明确、逐条**的人工/权威确认动作时，才按 P2 规则追加（而非改原 Claim）——P2 是 append-only，确认态建议以**新谓词/标记记录**表达，不原地改 `object_json`。

### 1.6 避免 OCR 候选自动生成 P3 VERIFIED / CLASSICAL

- **明确断路**：OCR 候选 Claim **不进入** `discovery_fact_claim.py` (P6-B) 的自动 Assessment 路径；也不调用 `FactAssessmentStore.assess` 生成 VERIFIED。
- OCR 只写 `evidence_claims.db` 的 **candidate** 实体；P3 侧**不**为 `ocr_*` 谓词配 `confirmation_rules` 自动确认门槛（或仅配"需人工"门槛，绝不给通过级）。
- **CLASSICAL 判定**仍只由冻结 `classify` 负责（以 title/program/performer 文本为来源），OCR 文本**不**作为 classify 的输入源、不参与推荐。

### 1.7 避免重复抓取、重复 Claim 与图片内容变化混淆

- **幂等**：`claim_id(source, discovery_id, version_no, predicate, subject_uri)` 确定性 → 同一 program/同一图版本重跑不重复建 Claim（`add_claim` 遇同 id 返回 `created=false`）。
- **重复抓取**：图片先按 `evidence_img_url` + `Last-Modified`/内容哈希判重，命中则复用本地缓存，不重复下载（`scripts/snpac_ocr_pilot.py` 已按 `{pid}_{idx}` 落盘复用）。
- **图片内容变化**：复用 P2 `record_discovery` 的 **`content_hash` 版本机制**——同一 `discovery_id`（program）下内容变 → 新 `version_no`；**新版本的新 Claim 建立在对应 version 上**，旧 version 的 Claim 保留不动 → 不混淆"图变前后"的证据。`object_json.image_content_hash` 记录该图指纹，进一步定位。
- **去重**：跨 program 若同一图片 URL 复用作证，按程序身份隔离 subject_uri，不跨节目串证。

### 1.8 控制 OCR 按需执行、不增默认运行成本

- **可选依赖**：`ocr` 组（pyproject 已有）仅按需 `pip install -e .[ocr]` 安装；**不在默认 `dependencies`**。
- **显式触发**：OCR 仅在**显式 CLI/脚本**（如 `scripts/snpac_ocr_pilot.py` 或其后继 runner）驱动时运行，带 `--with-ocr` 之类门；**不接入** `run_snpac.py` 默认路径、不进 Registry 默认调度。
- **资源**：按需 CPU 推理（单图 ~1.1–2.5s），每次调用按 program 白名单（如"曲目证据在结构化文本缺失的档期"）取图，**不批量加载全部图片**。
- 默认运行（无 OCR 意图）→ 零 `ocr` 依赖加载、零图片下载、零 Claim 写入。

### 1.9 涉及文件与测试建议（仅建议，本轮不实现）

- 建议新增：`chordins_core/sources/snpac_ocr.py`（候选 Claim 生产者，旁路）
- 建议新增：`scripts/snpac_ocr_claim.py`（按需 CLI：OCR→候选 Claim 落 `evidence_claims.db`）
- 建议测试：`tests/test_snpac_ocr_claim.py`
  - 页面类型启发式分类（program_sheet/intro/poster/role_card/decorative）
  - `manual_confirmed=false` 恒默认、候选不触发 P3
  - 幂等（重跑不重复建 Claim）、图片哈希变更→新版本→不混淆
  - 跨页 `cross_page` 元信息、不自动确认
  - 无 OCR 依赖时显式报错、默认路径零影响
- **不修改**：Frozen Core / `sources/snpac.py` / Runner / Registry / classify / M4 / 正式数据。

---

## 二、P2/P3 边界与数据流

```
SnPAC 在售清单 (getHotProgramList)
   ├─> Event 主链 build_event→classify→M4（现有，与本设计无关，OCR 不介入）
   └─(按需 OCR)─> snpac_ocr.py ─> EvidenceStore.add_claim (candidate)
                          subject_uri=program:<snpac>:<pid>
                          object_json.manual_confirmed=false
                          ├─ 不调用 FactAssessmentStore.assess
                          ├─ 不进入 discovery_fact_claim (P6-B)
                          ├─ 不影响 classify / 推荐 / M4
                          └─ rediscover/幂等/version-by-content-hash
```

**边界（必须遵守）**：
1. OCR 候选 Claim 仅存于 P2 `evidence_claims.db`，属 **Frozen-Core 之外**的只读旁路。
2. **OCR 永不生成 P3 VERIFIED/CONFIRMED，永不判 CLASSICAL**。
3. **`manual_confirmed=false` 恒默认**；抽样核验不整批确认；未核验字段不继承确认态。
4. **不修改** Adapter / Runner / Registry / Frozen Core / M4 / 正式数据 / current_run。
5. 不新增独立证据 DB / 基础设施（复用 `EvidenceStore`）。

---

## 三、西安第二独立来源调查（工作包 B）

### 3.1 调查方法与证据基线

- 复核 Round3 的 XSO DNS 结论；检查西安本地官方主体、场馆、审批/许可披露、票务聚合。
- 现场快照：SNPAC `getHotProgramList`（2026-12-17，`cmpappkey: SXtheatre`）→ **errcode 0000 / 32 条在售**。

### 3.2 候选-结论逐项

| 候选主体 | 官方身份 | 数据入口实测 | 可访问性/结构 | 判定 |
|---|---|---|---|---|
| **西安交响乐团 XSO 独立站 `xsochina.com`** | XSO 官方（若有） | DNS 探测 | `www`/裸域均 **无法解析**（复现 Round3） | ⚠️ 不可取；**非官方即时来源** |
| **SNPAC（陕西大剧院·西安音乐厅集团/XSO 官方票务）** | 官方主体 | `snpac.com` 200 + 票务 API | 结构化 JSON、**含 XSO 2027 全季**（见 3.3） | ✅ 当前**唯一权威运营源**（已接入） |
| **西安市文旅局 `wlj.xa.gov.cn`** | 市级官方 | 首页 200/通知公告 | **仅演出经纪机构资质许可公示** + 旅行社注销，**无具体场次排期** | ⚠️ 非演出日历，不接入 |
| **陕西省文旅厅 `wlt.shaanxi.gov.cn` / `whlyt.shaanxi.gov.cn`** | 省级官方 | DNS | 均**无法解析**（复现 Round3） | ⚠️ 不可取 |
| **西安市政府 `xa.gov.cn` / 省政府 `shaanxi.gov.cn`** | 官方 | 200 | 政务门户，**无演出排期出口** | ⚠️ 无关 |
| 演出集团/场馆域（xasysjt / xianyyjt / xadjy / xianch 等） | 未证实 | DNS | **均无法解析** | ❌ **猜测域名排除**（不当作官方） |
| **大麦 Damai `damai.cn`** | 聚合平台 | 200 | 第三方票务聚合、非官方结构、不默认全古典 | ⚠️ 低价值第二源，**不建空壳 Adapter** |
| **福建文旅厅月度演出表**（`wlt.fujian.gov.cn`，工作包外，Round3 发现） | 省级官方 | — | 仅福建区域、西安非停靠区 | 与西安无关，不计 |

### 3.3 关键证据：SNPAC 已覆盖西安全部古典供给（含 XSO 全季）

2026-12-17 现场快照（32 条在售）中，**XSO 西安交响乐团 2027 音乐季**完整在场（每条均 `西安音乐厅` + 具体场次 + 真实演出者/曲目标题）：

| 日期 | 事件（SNPAC 在售） |
|---|---|
| 2027-03-20 | 【XSO 2027 音乐季开幕】生命的回响 勃拉姆斯 … |
| 2027-04-11 | 张国勇、蔡珂宜与 XSO 演绎布鲁赫、肖斯塔科维奇 |
| 2027-04-24 | 戴恩·兰姆与 XSO：贝多芬第七与德沃夏克第八 |
| 2027-05-15 | 江非凡与 XSO：柴可夫斯基与拉赫玛尼诺夫 |
| 2027-06-04 | 张国勇、邓泰山与 XSO：肖邦、柴可夫斯基 |
| 2027-07-02 | 叶咏诗、李嘉龄、香港小交响乐团与 XSO：施特劳斯… |
| 2027-07-10 | 卡尔·圣克莱尔与 XSO：《达芙妮与克…》（拉威尔） |
| 2027-08-14 | 尤里·梅迪亚尼克与 XSO：俄式幻想/命运交响 |

另含 西安音乐厅 古典音乐会（美声的魅力 01-16、南捷克新年 12-31、XSO 新年 01-01）、陕西大剧院、开元大剧院 等。**说明 SNPAC 作为 XSO/场馆运营方官方票务，已是西安古典供给的权威且完整出口**。

### 3.4 来源独立性与潜在增量

- **独立性**：任何"第二源"若旨在补 XSO/西安古典——其内容与 SNPAC ~**高度重叠（XSO 全季、各场馆排期均同源 SNPAC 家族）**；独立增量≈0，且引入重复/去重/真实度负担。
- **潜在增量（非第二源、而是补强）**：
  - **OCR P2 曲目证据**（工作包 A）——为 SnPAC 中"标题/演出者可见、但曲目证据仅在图内"的档期补候选证据（如 2027-01-16 美声的魅力、01-01 新年等）。
  - 第三方正文/新闻核实（如 project news）**仅作佐证**，不作第二运营源。
- **不建议**：为 XSO 建独立空壳 Adapter（无独立可达数据入口）；为 Damai 等聚合建低价值 Adapter（纪律：不默认票务平台全古典）。

---

## 四、建议实施 / 继续观察 / 排除

| 对象 | 建议 | 理由 |
|---|---|---|
| **SnPAC OCR → P2 候选 Claim（工作包 A）** | **建议实施**（下阶段） | 无新增 DB/基础设施；复用 P2；补齐曲目证据；按需零默认成本 |
| **SNPAC 单源（西安）** | **维持** | 官方主体、结构化、覆盖全季；现有 adapter 工作正常 |
| **西安文旅局 `wlj.xa.gov.cn`** | **继续观察**（低优先） | 仅资质许可非演出日历；若未来出"演出活动审批明细"再评估 |
| **陕西文旅厅 / XSO 独立站** | **观察**（DNS 恢复再复核） | 现不可达；不投入开发 |
| **演出集团/场馆猜测域** | **排除** | DNS 不可解析且未证实官方身份；任务要求不把猜测当官方 |
| **Damai 等聚合** | **排除**（不做空壳） | 非官方结构、低价值 |
| **公众号爬虫** | **排除** | 任务明确不建设通用公众号爬虫 |

---

## 五、西安来源建设剩余工作及完成条件

**已完成**：
- SNPAC adapter（`sources/snpac.py`）+ Runner + Registry 能力登记 + 西安 city 支持（`076a936`）。
- SnPAC OCR 三场试点（`4762d47`）+ 人工核验归档（`28b0cd9`）。

**剩余（建议、待 Owner 决策）**：
1. **OCR → P2 候选 Claim 最小实现**（工作包 A 第 1.9 节涉及文件+测试）。完成条件：候选 Claim 落 `evidence_claims.db`、`manual_confirmed=false`、零默认运行成本、幂等、不触发 P3、全量测试通过。
2. （可选）`getProgramById` 结构化字段（`cnName`/`smallCategory`）→ P2 discovery 层候选 Claim（复用 P6-B 模式），完成条件：与现有 P2 一致、不越级。

**完成西安来源建设的验收口径**：
- 单一运营源 SNPAC 覆盖西安在售古典/室内乐供给（已达成）。
- 曲目/演出者证据可由 OCR 候选补充（工作包 A 达成后）。
- 无第二独立运营源为必要——**少而精优于多而虚**；不为低价值来源造空壳。

---

## 六、交付物与 Git 状态

- `docs/reports/XIAN_SOURCE_CLOSURE_NEXT_STEPS_20261217.md`（本报告）
- `docs/README.md`（登记本报告，更新/精确既有西安条目）
- 本工作包**只读调查与设计**：**零改动** Adapter / Runner / Registry / Frozen Core / M4 / 正式数据 / current_run；未建正式 Claim、未跑正式 M4、未批量加载图片、未全仓扫描；未覆盖其他 Agent 未提交文件。
- 调查证据：SNPAC 现场快照（32 条）、`wlj.xa.gov.cn` 通知公告/许可公示、DNS 复核均在本报告 3.x 记录。
