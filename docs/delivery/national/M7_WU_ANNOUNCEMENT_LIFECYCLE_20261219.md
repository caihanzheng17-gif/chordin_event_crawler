# M7 Wu Promotion 公告识别与 ProjectLead 生命周期修复（2026-12-19）

## 背景

Wu Promotion 官方新闻 `news_1445`（2026-11-11 发布）为**卡蒂雅•布尼亚季什维莉（Khatia
Buniatishvili）2026 中国巡演取消公告**：整轮巡演（2026-11-12~22，广州、深圳、上海、北京、
西安、南京）因艺术家身体不适而取消。

既有 `wu_project_lead` 层的 `discover_project_feed` 只处理**逐场结构化信息**
（Form-B / narrative venue-day 锚），对**官方叙述性取消公告**（中文散文、无 Form-B / venue
锚）毫无处理能力：此类公告经 `extract_stop_events` 得 0 场候选，存量 `STOP_CONFIRMED`
不会因取消公告自动回退 → **已取消巡演在项目线索层仍显示已确认场次**（stale）。

本任务只修复 **Wu Promotion ProjectLead 层的公告识别和生命周期处理**，不扩大到其他来源。

## 实现范围（最小、边界明确）

### 新增文件
| 文件 | 作用 |
|---|---|
| `chordins_core/sources/wu_project_announcement.py` | 公告分类模块：解析 /en/news 公告、识别 6 类分类、匹配项目、通过 store 合法生命周期 API 应用 |
| `scripts/run_wu_announcements.py` | 公告扫描运行器：读取 /en/news 索引 → 预筛取消/延期标题 → 分类 → 应用生命周期 |
| `chordins_core/fixtures/wu_promotion/news_1445.html` | **真实抓取**的 news_1445 取消公告（16.5KB，官方页面），纳入回归 fixture |
| `tests/test_wu_project_announcement.py` | 16 项针对性单元 / 真实样本测试 |

### 修改文件
| 文件 | 改动 |
|---|---|
| `chordins_core/sources/wu_project_lead.py` | 新增 `CHANGE_POSTPONE` change_kind；`ProjectTrackerStore` 新增两个合法生命周期方法：`regress_city`（单城市取消：仅降该城 STOP_CONFIRMED→ANNOUNCED）与 `record_postponement`（延期：记录 POSTPONE 变更、绝不 CLOSED）。均 append-only、幂等 |

### 边界遵守（未触碰）
- 未修改任何 Frozen Core（`models/event.py`、`pipeline/dedup.py`、`identity.py`、
  `event_diff.py`、`event_lifecycle.py`、`quality_flags.py`、`validate.py`）。
- 未修改 Event V1.1、未改 M4 正式推荐逻辑、未改变 P1–P6 已确定语义。
- 未创建/修改任何正式 Event、未改 `M4_S3_CURRENT/current_run.json`、`M4_S3_RUNS/`、
  正式 SQLite / `wu_national_project_leads.db`。
- 未顺带重构 Wu Promotion Adapter（`wu_promotion.py` 零改动），未重做来源调查。

## 分类设计（保守，禁止关键词命中直接 CLOSED）

`AnnouncementKind` 六类：

| 分类 | 判定 | 生命周期动作 |
|---|---|---|
| `NORMAL_NEWS` | 无取消/延期信号 | 无 |
| `FULL_TOUR_CANCEL` | 明确取消 + 巡演范围（标题含巡演/多城市/多日区间）| 经 `mark_closed`（现有合法 API）关闭整个项目 |
| `CITY_CANCEL` | 取消仅涉**单一城市** | 仅 `regress_city` 该城，项目生命周期不动 |
| `EVENT_CANCEL` | 单场取消、范围不可整体归属 | 仅 regress 该城，不关巡演、不影响其他城 |
| `POSTPONE` | 延期/顺延/改期、**无**独立取消语义 | `record_postponement`，绝不 CLOSED |
| `AMBIGUOUS` | 艺术家身份无法恢复 / 范围无法守护 | `human_review=True`，**不做任何变更** |

**关键护栏**：
- 只有 `FULL_TOUR_CANCEL` **且**能通过英文艺术家 token-set **唯一匹配**到一个现有
  ProjectLead 时，才调用 `mark_closed`。
- 匹配不确定（英文名找不到项目 / 中文名无法可靠归属 → 无确定性匹配）→ 人工复核，不猜。
- 历史 Stop Claims **保留**：`mark_closed` 不改 `city_maturity`，取消只标记项目生命周期
  CLOSED，已确认场次作为历史证据原样保留。
- 幂等：`mark_closed` 对已 CLOSED 项目为 no-op；同一延期公告不重复堆叠 POSTPONE 记录；
  同一取消 news 不产生重复 CLOSED 变更。
- 严格 append-only：每次应用只 **INSERT** 观察/变更历史，绝不覆盖或删除历史 Claim。

## news_1445 真实样本验证（隔离 DB）

在**隔离 SQLite**（`ProjectTrackerStore` 临时库）中以真实 fixtures 完整演练：

**BEFORE（Khatia `wu:Khatia Buniatishvili@2026-11-11`）**：lifecycle=INACTIVE
（窗口 2026-11-11..23 已过），`STOP_CONFIRMED` = 上海/广州/深圳/北京/西安/南京（6 城）。

**news_1445 分类**：`kind=FULL_TOUR_CANCEL`；`cities=(上海,广州,深圳,北京,西安,南京)`；
`artist_en=Khatia Buniatishvili`；`review=False`。

**应用**：`apply_announcement` → `mark_closed` →
`lifecycle=CLOSED`，reason=`official whole-tour cancellation announcement (news_1445)`；
claims 6 城仍 `STOP_CONFIRMED`（历史保留）；27 项目仅 Khatia 被关闭，其余 0 误关。

**幂等**：重新应用同一公告，`CLOSED` change 数仍 = 1。

## 测试与全量结果

新增 `tests/test_wu_project_announcement.py`（16 项）覆盖：

- **news_1445 真实样本**：分类 FULL_TOUR_CANCEL / 匹配 Khatia / 经 `mark_closed`
  合法更新 / 历史 Stop Claims 保留 / 重复幂等 / 不相关项目不受影响。
- 单城市取消（只降该城、其他城与生命周期不动）
- 单场取消（只影响命名单城、不关巡演）
- 延期/改期（记录 POSTPONE、绝不 CLOSED、重复幂等）
- 普通新闻（无生命周期变更）
- 无法匹配艺术家 / 无法守护范围 → 人工复核、不变更
- 纯"取消"关键词命中不会自动 CLOSED
- `regress_city` / `record_postponement` 需显式 reason、幂等、未知名抛 KeyError

**全量测试**：`2162 passed, 3 skipped`（3 个 skip 为 Windows symlink 权限限制，属既有
环境性跳过，与本改动无关）。基线 2146 → +16 = 2162 ✅。

## 运行编排

正式使用分两步（顺序依赖）：

```bash
# 1) 建立/更新全国项目线索库（含各巡演项目）
.venv/Scripts/python.exe scripts/run_wu_project_lead.py --out <leads.db>   # 或 --real

# 2) 扫描官方取消/延期公告并应用生命周期
.venv/Scripts/python.exe scripts/run_wu_announcements.py --out <leads.db> [--real]
```

`run_wu_announcements.py` 直接从 `/en/news` 索引按标题预筛取消/延期候选（仅对命中的
候选抓正文做完整分类），既聚焦又避免整链抓取。

## 结论

`news_1445` 落库验证证明：**已取消的 Khatia 巡演不再 stale**——项目线索层经合法生命周期
API 正确 `CLOSED`，历史 Stop Claims 完整保留，重复/误关/人工复核护栏全部生效。实现严格
限制在 Wu ProjectLead 生命周期通道内，可随后进入任务二的无锡正式发布。
