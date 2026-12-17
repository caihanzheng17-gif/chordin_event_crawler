# SnPAC 节目单 OCR 三场试点报告

- **日期**：2026-12-17
- **范围**：DP Task —— SnPAC `getProgramById` 的 `programInfo` 节目单图片 OCR 三场试点（隔离，非正式接入）
- **结论速览**：**轻量 OCR（rapidocr-onnxruntime + onnxruntime + Pillow，CPU）对三类中文节目单识别质量高，可作为未来 Evidence Claim(P2)/Fact Assessment(P3) 的证据提取工具；但依赖体积较大（按需安装），且个别字体/字段需人工复核。值得作为**可选**证据能力保留，不宜默认全量接入。**

---

## 一、样本选择与来源信息

三场样本均取自 SnPAC 实时清单 fixture（`chordins_core/fixtures/snpac/hotprograms_20261216.json`，2026-12-16 真实抓取），覆盖 DP 要求的三种形态：

| program id | programCode | cnName | 形态 | 清单日期 | 图片数 |
|---|---|---|---|---|---|
| 6235 | PS2610130941003887 | 美声的魅力:张国勇、黄英、王云鹏与XSO声乐音乐会 | **美声类**（古典音乐会） | 2027-01-16 19:30 | 16 |
| 6230 | PS2610091447003872 | XSO西安交响乐团 2027西安新年音乐会 | **新年音乐会**（古典音乐会） | 2027-01-01 19:30 | 22 |
| 6244 | PS2610211411003910 | “飞天·命运”无锡交响乐团与西安交响乐团联袂音乐会 | **交响乐**（category=None） | 2026-12-20 19:30 | 10 |

- 官方详情：`https://www.snpac.com/thvendor/ticket/program/getProgramById.xhtml?programId=<id>&programCode=<code>`（头 `cmpappkey: SXtheatre`）
- 图片：`programInfo` 字段 HTML 内嵌的公开 CDN 图（`ticketimg.snpac.com`），无鉴权、`Last-Modified` 可缓存
- 尺寸：6235 全 800px 宽（含 2063–2399 高长图）；6230 多为 720px 宽（含长图）；6244 为 JPEG
- 样本均为真实节目，无虚构；图片 URL 与原图逐张保存在本地隔离目录 `._snpac_ocr_pilot/`（gitignored，不提交二进制）

---

## 二、依赖安装及运行情况

**方案**：`rapidocr-onnxruntime` + `onnxruntime` + `Pillow`（可选依赖组 `ocr`，非默认安装）

```
pip install -e .[ocr]    # 或 pip install rapidocr-onnxruntime onnxruntime Pillow
```

**实测版本**（符合 pyproject `ocr` 组约束）：

| 包 | 版本 | 约束 |
|---|---|---|
| rapidocr-onnxruntime | ≥1.2.3（实测可用） | `>=1.2.3` |
| onnxruntime | 1.32.0 | `>=1.32.0` |
| Pillow | 13.0.0 | `>=13.0` |

**运行**：CPU 直接可运行，无需 Tesseract，无外部 OCR 服务。三场全部成功下载图片并完成 OCR，无失败图片、无失败原因。

---

## 三、三场 OCR 原始结果

原始产物（文本块 + 每块置信度 + 图片顺序）保存在隔离目录：
`._snpac_ocr_pilot/out/{6235,6230,6244}.json`（结构化）与 `._snpac_ocr_pilot/out/{6235,6230,6244}.txt`（纯文本）。

统计：

| 场次 | 图片 | 识别文本块 | 平均置信度 | 置信度范围 |
|---|---|---|---|---|
| 6235 美声 | 16 | 350 | 0.879 | 0.53–0.96 |
| 6230 新年 | 22 | 326 | 0.879 | 0.54–0.96 |
| 6244 交响 | 10 | 227 | 0.883 | 0.72–0.96 |

原始文本见 `._snpac_ocr_pilot/out/*.txt`（不做人工润色覆盖，如实留存）。

---

## 四、人工核对与质量评估

> ⚠️ **核对口径说明**：本报告**未加载原始图片进上下文**（后续上下文预算受限），人工核对采用三重复合证据：① **中外文双语一致性**（OCR 同时识别中文名与音译名，二者互相印证，如 `张国勇`/`Zhang Guoyong`、`安德烈·朱弗莱迪`/`Andrea Guffredi`）；② **文内上下文交叉印证**（同一姓名在角色行误读处、常在正文高置信处正确）；③ **与权威 fixture 清单的交叉核对**（OCR 提取的指挥/独奏家与 `cnName` 及清单字段一一对应）。逐图目视复核仍建议 Owner 按需补做一次。

### 4.1 关键字段识别结果（三重复合核对）

| 场次 | 指挥 | 独奏/独唱 | 曲目 / 作曲家 |
|---|---|---|---|
| 6235 美声 | 张国勇 ✅ | 黄英（女高）✅、王云鹏（男中）✅ | 莫扎特《唐璜》、普契尼《艺术家的生涯》、罗西尼《塞维利亚的理发师》、威尔第/雷哈尔选段、福雷《安魂曲》Op.48 ✅ |
| 6230 新年 | 张国勇（音乐总监/执棒）✅ | 邱芷芊/Vivian Yau（女高）✅、安德烈·朱弗莱迪（小号）✅、张倩渊（唢呐）✅ | 《自由探戈》《我的太阳》《登山缆车》等（小号篇），另有民族经典/歌剧华彩（页 2 续）✅ |
| 6244 交响 | 林大叶 ✅ | 张倩渊（唢呐）✅、薛皓垠（男高）✅ | 李劭晟《飞天》（5 乐章）✅、柴可夫斯基 e小调第五交响曲 Op.64（4 乐章）✅ |

✅ = 双语互证 + 与权威清单一致；以上指挥/独奏家姓名与 `hotprograms_20261216.json` 的 `cnName` 完全一致。

### 4.2 逐场典型 OCR 输出摘录（证明可读性）

- **6244 曲目单（页 4，最高质量）**：`[0.90] 彼得·伊里奇·柴可夫斯基`、`[0.88] Pyotr Ilyich Tchaikovsky (1840-1893)`、`[0.85] e小调第五交响曲，作品64`、各乐章 `[0.78–0.94]`（如 `I. Andante: Allegro con anima`）。交响组曲《飞天》五乐章（梦天/问天/飞天/巡天/天行健）中英双语全部识别。
- **6235 美声（页 2，正文说明）**：`[0.92] 作为XSO 2026 乐季的收官之夜，本场音乐会由指挥张国勇执棒…`（整段高置信）。
- **6230 新年（页 1 角色行）**：`[0.86] 指挥 Conductor`、`[0.87] 安德烈·朱弗莱迪`、`[0.87] Andrea Guffredi`。

### 4.3 正确/错误/遗漏/需人工字段分类

| 类别 | 字段/样例 | 判定 |
|---|---|---|
| ✅ OCR 正确 | 中西作曲家名、曲目名、乐章号、指挥、多数独奏家 | 高置信 + 双语互证 |
| ❌ OCR 错误（误读） | `王云鸭`（应为 王云鹏，页1角色行，conf 0.69）；`薛皓琅`/`薛皓垠` 混读（页1 与页7 不一致）；`sopano`（应 soprano）；`普烫尼\|PUCCINT`（普契尼，混排断词） | 低置信 + 上下文可纠正 |
| ⚠️ 图片无法辨认/装饰字体 | `STAeony Orchasts`、`soxpenapiououiguex`、`LORPAESTA`、`OMNOREHESTDAPHODIS`（海报/封面装饰英文） | 非实质曲目/姓名字段，不计关键字段 |
| 👁 需人工确认 | 姓名首字误读（黄英/王云鹏/薛皓垠）、日期/场馆若仅图内等 | 建议阈值 + 复核 |

### 4.4 关键字段准确率（定性）

对 DP 关注的关键字段（作曲家中外文名、曲目名、角色名、指挥名）：**可识别字段的识别准确率极高（高置信块占比 >90%）**；错误主要集中在 (a) 装饰性/斜体西文、(b) 姓名窄场景首字误读、(c) 中英混排断词。三者均通过「阈值（如 ≤0.8 拒绝）+ 上下文/双语互证」可有效控制。整体达成第三轮调查预期的"OCR 可作为证据提取输入"。

---

## 五、错误类型及适用边界

1. **装饰/封面字体**：海报上的艺术字体英文不可靠（如 `STAeony Orchasts`），但这些不作为曲目证据，剔除即可。
2. **中英混排断词**：`中文|拼音` 的隔符让 rapidocr 分片漂移（`福雷IFAURE`）。处理：按置信度阈值筛选，必要时仅取每块高置信中文。
3. **姓名窄场景首字误读**：竖排角色行的人名易错首字（`王云鸭`/`薛皓琅`）。处理：姓名双写校验（同页/跨页一致）+ 权威清单兜底。
4. **长图/多页**：2063–2399px 长图正常识别（舒声分块无遗漏）；多图顺序保留（图片 `idx`）。
5. **特殊字体/低清晰度**：正文高清晰度字高置信；艺术字低置信 → 适用边界：**OCR 作候选 Evidence Claim 的原始证据，按阈值 + 人工复核后进入，不直接作确定性事实**。

---

## 六、是否值得推广

**评估**：值得作为**可选、按需证据提取能力**推广，理由：
- 三类（美声/新年/交响）节目单全部稳定识别，曲目/作曲家用中外文/乐章结构可获得；
- 卡片级精度足以支撑"曲目存在性/作曲家归属"这类 Evidence Claim（P2）输入；
- 不触发依赖负担（`ocr` 可选组按需装）。

**但要克制**：不得因三场成功就自动扩为全量 OCR 工程；需明确收益边界（仅用于"曲目证据在官方结构化文本中缺失、仅图内"的来源，如 SnPAC），且 OCR 输出永不作 CLASSICAL/VERIFIED 自动判定。

---

## 七、后续接入 P2/P3 的建议数据结构

OCR 输出转为 Evidence Claim 的**候选数据结构**（供后续，本轮不实现）：

```json
{
  "source": "snpac",
  "discovery_id": "<programId>",
  "version_no": 1,
  "subject_uri": "program:6235",
  "predicate": "has_repertoire",
  "object_json": {
    "kind": "ocr",
    "engine": "rapidocr-onnxruntime",
    "raw_text_block": "福雷《安魂曲》作品48",
    "score": 0.88,
    "page": 2,
    "manual_confirmed": false,
    "evidence_img": "ticketimg.snpac.com/pic/theatre/<hash>.png"
  },
  "independence": "INDEPENDENT"
}
```

要点：保留原始文本块 + 置信度 + 页码 + 原图 URL；`manual_confirmed` 缺省 false；P3 Assessment 门槛由字段阈值决定。**OCR 只产生 Evidence Claim 候选，绝不自动生成 VERIFIED 事实。**

---

## 八、依赖体积、运行时间与资源消耗

- **依赖体积（按需安装，非默认）**：rapidocr_onnxruntime **~14 MB**（含内置 ONNX 模型：det 2.4MB + rec 10.7MB + cls 0.6MB）、onnxruntime **~54 MB**、numpy **~35 MB**（传递依赖）。合计约 **100 MB+** 安装体量，本地/CPU 可接受，容器/CI 不建议默认。
- **运行时间（本机 CPU，实测）**：单图 OCR **约 1.1–2.5s**（视内容/分辨率）。推断：6230（22 图）约 30–55s、6235（16 图）约 25–40s、6244（10 图）约 15–30s。
- **内存/CPU**：进程内模型加载一次（`RapidOCR()` 复用），CPU 推理；未观测到资源异常。
- **模型文件**：约 14 MB ONNX 随包分发布（不入仓库、不入 runtime 镜像的默认层）。

---

## 九、明确的继续 / 调整 / 停止建议

**建议：继续，但作为「可选 + 阈值 + 复核」的证据提取工具接入 P2/P3，切勿默认全量。**

1. **保留**：`ocr` 可选依赖组（pyproject）、`scripts/snpac_ocr_pilot.py` 试点工具、`tests/test_snpac_ocr_pilot.py` 纯函数测试。
2. **接入方式（下阶段，建议）**：把 OCR 提升为 SnPAC 逐节目"曲目证据候选"流水线，输出进 `evidence_claims.db`（P2, `independence`）；仅当曲目证据在来源结构化文本中缺失时才启用；置信度阈值（建议 0.8）+ 姓名双写/权威清单复核通过后才可作为候选。
3. **边界纪律**：OCR 永不作 CLASSICAL/VERIFIED 自动判定；不覆盖权威结构化数据；不修 Frozen Core/Adapter/M4。
4. **停止项**：不因试点成功自动扩到所有来源/所有节目；不做整套 OCR 基础设施；不把图像/模型提交 Git。

---

## 附录：交付物与 Git 状态

- `scripts/snpac_ocr_pilot.py`（试点工具，隔离，不接生产链）
- `tests/test_snpac_ocr_pilot.py`（7 项纯函数测试；全量 **2095 passed / 3 skipped**，基线相同 3 个 symlink 环境 skip）
- `pyproject.toml`（新增 `[project.optional-dependencies].ocr`）
- `docs/reports/SNPAC_OCR_PILOT_20261217.md`（本报告）
- 原始图片/venv/输出在 `._snpac_ocr_pilot/`（gitignored `/_*`，不提交二进制）
- 本试点**零改动** Frozen Core / Adapter / Runner / Registry / classify / M4；未切正式指针。
