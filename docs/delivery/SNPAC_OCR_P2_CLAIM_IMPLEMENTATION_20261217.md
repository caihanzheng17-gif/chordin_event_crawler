# SnPAC OCR → P2 候选 Evidence Claim 最小实现

- **日期**：2026-12-17
- **范围**：实现 SnPAC OCR 结构化结果到既有 P2 `EvidenceStore` 的**最小候选 Claim 生产能力**。只打通 `已有 OCR 结构化结果 → OCR 候选字段 → EvidenceStore.add_claim()`，不重新实现 OCR、不接入 Event 主链、不自动事实确认。
- **commit**：见 Git 交付；**推送状态**：master。

---

## 一、交付内容

| 文件 | 性质 | 说明 |
|---|---|---|
| `chordins_core/sources/snpac_ocr.py` | 新增（核心生产者） | OCR 结构化结果 → P2 候选 Claim；页面分级、页面级身份、幂等、版本隔离、P2/P3 断路 |
| `scripts/snpac_ocr_claim.py` | 新增（CLI） | 显式按需触发入口（`importer --program/--json/--db/--dry-run`） |
| `tests/test_snpac_ocr_claim.py` | 新增（测试） | 17 项专项测试，覆盖 DP 任务五的 12 项要求 |
| `docs/reports/SNPAC_OCR_P2_CLAIM_IMPLEMENTATION_20261217.md` | 新增（本报告） | — |
| `docs/README.md` | 更新 | 登记本报告 + OCR P2 能力说明 |

**未修改**：`sources/snpac.py`、SnPAC Runner / Registry、`classify.py`、Frozen Core、P3 自动 Assessment、Event 模型/推荐逻辑、M4 / 正式 delivery / `current_run`。

---

## 二、Claim 身份与页面级幂等

### 2.1 沿用既有 P2 确定性机制（不改 P2 全局语义）

P2 的 `claim_id = sha1(source | discovery_id | version_no | predicate | subject_uri)`（`evidence_claim.claim_id`）。它**不含 `object_json` 内容**。为满足"同页面同字段幂等 + 跨页独立 + 同页多值独立 + 图片变化版本隔离"，本实现按下表分配五个身份槽，**不修改 `claim_id` / `record_discovery` / `EvidenceStore` 任何接口**：

| 身份槽 | 取值 | 承载 |
|---|---|---|
| `source` | `"snpac_ocr"` | 本模块来源标记 |
| `discovery_id` | `f"snpac-ocr:<program_id>:page:<page_idx>"` | **页面身份** |
| `version_no` | `record_discovery` 按页内容（`image_content_hash` + 该页原始 OCR 块）指纹得到 | **图片/OCR 版本** |
| `predicate` | `ocr_repertoire_zh` / `ocr_repertoire_en` / `ocr_performer` / `ocr_conductor` / `ocr_note` | **字段类型** |
| `subject_uri` | `f"program:snpac:<program_id>:field:<predicate>:<sha1(entry_key)>"` | **字段内容身份**（entry_key=该块原文） |

### 2.2 幂等性推导

- **同页面同字段重复执行** → 同 `discovery_id` + 同 `version_no` + 同 `predicate` + 同 `subject_uri` → 同 `claim_id` → `add_claim` 返回 `created=False`（跳过）。实测：6235 二次运行 `created=0 / skipped=176`，总 Claim 不变（173）。
- **同页多个相同谓词的不同内容**（如同一页两个演出者）→ 不同 `entry_key` → 不同 `subject_uri` → 不同 `claim_id` → **不互相覆盖**。
- **同字段在不同页面** → 不同 `discovery_id`（page:1 vs page:2）→ 不同 `claim_id` → **独立保留**（count_claims 递增，不合并）。

### 2.3 对象 JSON（`object_json`）保留页面级出处与候选标记

```json
{
  "kind": "ocr",
  "engine": "rapidocr-onnxruntime",
  "program_id": 6235,
  "page": 12,
  "page_type": "program_sheet",
  "raw_text": "福雷《安魂曲》作品48",
  "score": 0.88,
  "evidence_img_url": "https://ticketimg.snpac.com/pic/theatre/<hash>.png",
  "image_content_hash": "<sha1>",
  "cross_page": true,
  "cross_page_pages": [3],
  "manual_confirmed": false
}
```

OCR 专属元数据全部放 `object_json`，**未扩大 P2 公共数据模型**。

---

## 三、图片变化与版本隔离

- **页级 discovery 内容** = `image_content_hash` + 该页全部原始 OCR 块（文本+置信度）的指纹串（`snpac_ocr.page_content`）。
- **图片/OCR 内容变化** → `record_discovery` 判定内容指纹不同 → **新版本号（max+1）** → 新版本上的 Claim 独立；**旧版本 Claim 原样保留**（append-only，不覆盖）。
- **`image_content_hash` 解析顺序**：输入 JSON 自带的 `images[].content_hash` → 本地图片字节（`--img-dir`，如 `._snpac_ocr_pilot/img`）→ 稳定 URL 哈希兜底。任何缺漏都不改 P2 语义。
- 实测：同一页、两条不同 `image_content_hash`（HASH_A / HASH_B）→ claims 2 条、`version_no` 1 与 2 并存。

---

## 四、P2/P3 断路实现说明

- 生产者只调用 `EvidenceStore.record_discovery` + `add_claim(+add_claim_batch)`；**从不 import / 调用 `FactAssessmentStore` / `assess` / `discovery_fact_claim`**。
- 候选 `object_json.manual_confirmed=false` **恒默认**；抽样人工核验（28b0cd9）不改变整批默认。
- 不参与 `classify`（不判 CLASSICAL）；OCR 文本不入 Event 主链；不改推荐/M4/current_run。
- 测试断言：写库后 `evidence_claims` 存在、但 **无 `fact_assessments` / `confirmation_rules` 表**，且无 VERIFIED/CONFIRMED 值。

---

## 五、页面分级（沿用人工核验结论）

| `page_type` | 处理 | 说明 |
|---|---|---|
| `program_sheet` | **曲目证据优先**（产候选） | 含曲目/乐章/作品标记 + 中文充分 |
| `intro_text` | **正文证据优先**（产候选） | 长文本、中文占比高、块数少 |
| `poster` | 保留候选（低采信），`manual_confirmed=false` | 短块多、低置信块多 |
| `role_card` | 保留候选（高风险），不自动确认 | 含角色/指挥标识的短块 |
| `decorative` | **排除**，不生成字段 Claim | 块太少/乱码/低置信 |

- 启发式 `snpac_ocr.page_type_for_blocks` 确定性、可测；可被输入 `page_type` 覆盖。
- **不使用简单多数投票**；跨页仅经 `cross_page_pages` 记录**其它页**出现情况（交叉核验元信息），**不合并 / 不覆盖**原始 Claim。

---

## 六、CLI 使用方式与数据库路径约束

```bash
# 显式指定节目 + 输入 JSON + EvidenceStore 数据库路径
python -m scripts.m7.xian.snpac_ocr_claim importer \
    --program 6235 --json ._snpac_ocr_pilot/out/6235.json \
    --db /path/to/evidence_claims.db \
    --img-dir ._snpac_ocr_pilot/img --now 2026-12-17T09:00:00

# 只校验/统计，不写库
python -m scripts.m7.xian.snpac_ocr_claim importer --program 6235 \
    --json ._snpac_ocr_pilot/out/6235.json --db /tmp/ev.db --dry-run
```

约束：
- `--program` + `--json` + `--db` 均为**必填**；无参数/无子命令执行报错，**不自动扫描或写入正式数据库**。
- `--db` 路径显式指定；**本阶段不执行正式批量 Claim 写入**——正式运行（写正式 `evidence_claims.db`）写入文档等待后续单独授权，测试只写临时库。
- 缺 OCR 可选依赖不影响本 CLI（本 CLI 只消费**已有** OCR 结构化结果，不加载 rapidocr）；OCR 试点本身缺依赖时由 `snpac_ocr_pilot._require_ocr` 显式报错（已有测试）。
- 输出：`created / idempotent_skipped / excluded / errors` 计数与错误明细。

---

## 七、专项测试与全量测试

**专项 17 项**（`tests/test_snpac_ocr_claim.py`，无网络、临时库）覆盖 DP 任务五 12 项要求：
合法输入产候选 / `manual_confirmed=false` 恒默认 / decorative 排除（含自动识别）/ poster+role_card 不自动确认 / 同页同字段幂等 / 同字段跨页独立 / 图片变化版本隔离 / 跨页不合并 / 不调用 P3 / 无 VERIFIED / 无 OCR 依赖不加载 / 默认路径零影响 + CLI dry-run 与必填参数。

**全量**：`2112 passed, 3 skipped`（基线 2095 + 本模块 17；3 个 skip 为环境 symlink 限制，与基线一致，无回归）。

---

## 八、Git 交付 & 未执行确认

- **commit**：见 Git 交付；**push**：master 已推送（首轮若遇 GitHub 间歇不可达则重试，见代码库内存原则）。
- **变更文件清单**：见第一节表。
- **明确未执行**：
  - 未执行正式批量 OCR（未批量加载图片、未批量 OCR）。
  - 未向正式 `evidence_claims.db` 批量写入 Claim（仅临时/测试库验证）。
  - 未改变 M4 数据 / 正式 delivery / `current_run`。
  - 未修改 Frozen Core / `sources/snpac.py` / Runner / Registry / classify / P3 规则 / Event 模型。

---

## 九、验收对照

OCR 结果可以**安全、可追溯、幂等**地进入 P2 候选 Claim 存储，但**不越过 P2/P3 边界**：
- ✅ 页面级出处（discovery_id=page）+ 字段级身份（subject_uri 含 entry hash）→ 幂等且互相独立。
- ✅ 图片内容变化 → 新版本并存（版本隔离），旧证据保留。
- ✅ `manual_confirmed=false` 恒默认、候选不触发 P3 / VERIFIED / CLASSICAL。
- ✅ 不影响现有 Event 与推荐主链。
