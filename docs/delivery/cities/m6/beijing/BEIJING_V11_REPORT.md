> **HISTORICAL — V1/V1.1-era snapshot (2026-09).** Superceded by `chordin_event_crawler/SOURCE_TRUST_MATRIX.md` (V1.2 audit, 2026-09-19). Kept for record only; capability/VERIFIED claims may be stale.

# Beijing V1.1 — 实施总结报告 (CPO + 北京旅游网)

日期：2026-09
范围：在 Beijing V1 基础上，为北京补 2 个高价值来源 —— **中国爱乐 CPO（cpolive.com，Program Discovery）** 与 **北京旅游网（城市级周演出台账，Discovery 安全网）**。**Wu Promotion 北京增量经侦察判定不接入**（详见 §6）。

**硬约束遵守情况**：Event schema V1.1 未动（无新字段）；无 BaseAdapter / Generic Runner / SourceManager；管线保持 Discovery → normalize → session-split → classify → validate → lifecycle → dedup；缺失信息一律 `None/UNKNOWN/NEEDS_CHECK`；**未改动 classify/normalize/dedup/lifecycle/validate 来解决单个来源问题**；取消/延期一律走已有 lifecycle，从未伪造 `event_status=CANCELLED`；北京旅游网与 CPO 均走既有 `classify`（未被直接打 VERIFIED）。**严禁猜测时间/价格/票务状态** 均已遵守。

---

## 1. 交付文件清单

新增实现（均在 `chordin_event_crawler/sources/`）：
- `beijing_tourism.py` — 北京旅游网每周演出台账解析 + Discovery
- `cpo.py` — 中国爱乐 Program Discovery + 解析

新增测试：
- `chordin_event_crawler/tests/test_beijing_tourism.py`（19 用例）
- `chordin_event_crawler/tests/m6/beijing/test_cpo.py`（13 用例）

新增 smoke 脚本（`scripts/`）：
- `beijing_tourism_smoke.py`
- `cpo_smoke.py`

新增 fixtures：
- `chordin_event_crawler/fixtures/beijing_tourism/week_20260921-27_article.html` + `week_20260921-27.xlsx`（捕捉自线上，1291 行）
- `chordin_event_crawler/fixtures/cpo/program_art_1701_{407,410,417}.html` + `season_2026-27_announce.html`

报告/文档：
- `BEIJING_V1_REPORT.md`（更早的 V1 适配工作报告）
- 本文件（V1.1 实施总结）

---

## 2. 每个来源的实现说明

### 2.1 中国爱乐 CPO（`cpolive.com`）— Program Discovery + 补充场馆覆盖
- **发现**：`discover_program_links(homepage)` 从首页 SSR 提取 `art_1701_<id>.html` 乐季节目页（不依赖 CSR 新闻栏）。
- **解析**：`parse_program_page` 读取 SSR 模板标记（信息标题 / 演出时间 / 演出地点），并锚定行级正则抓 `指挥：X`、`小提琴：X` 独奏、以及 `作曲家：作品` 节目行。节目行以“前缀非乐器/指挥”为门（而非 `CLASSICAL_COMPOSERS` 成员），从而正确保留 `柴可夫斯基/陈怡/科恩戈尔德` 等分类器中未列别名，同时绝不把 `小提琴：宁峰` 误当节目。
- **管线**：`program_to_event` 构造 RawCandidate（`raw_date_text = "日期 时:分"`，`raw_program_text` 填入页面显式节目），走既有 `build_event`（classify + make_event_id + validate），再回填 conductor/soloists/program、复算指纹、apply_lifecycle、past-date 过滤。空缺一律 None，不猜。
- **现场验证**：以 fixture 为准，407/410/417 三条节目页全部解析为 **CLASSICAL VERIFIED**。

### 2.2 北京旅游网（`visitbeijing.com.cn`）— 城市级周演出台账 Discovery 安全网
- **结构**：每周一篇预告文章，内嵌 `.xlsx` 台账（7 列：`序号|剧场名称|团体名称或演员|演出剧目|演出二级分类|演出三级分类|演出时间`；时间列为 Excel 日期序列，小数=时刻）。
- **解析**：`parse_xlsx`（要求 sharedStrings.xml，跳过标题/表头行，保留数字序号行）→ `serial_to_datetime`（1899-12-30 基准；零小数→只有日期、时刻留 None，绝不自造时间）。
- **管线**：`rows_to_events` 仅保留 `music_scope ∈ {CLASSICAL, MIXED}` 行（绕过非古典/相声等），走既有 `build_event`（把“二级分类”作为 program-text 参与 classify、团体成为 performers），apply_lifecycle。**不因它是官方城市台账就给 VERIFIED** —— 全部经现有 classify。
- **现场验证**：本周实时台账 1291 行 → 48 事件（46 CLASSICAL / 2 MIXED），**48 VERIFIED**，21 个场馆。

---

## 3. Fixtures 数量
- 北京旅游网：2（article html + xlsx，xlsx 内 1291 行）
- CPO：4（407 / 410 / 417 节目页 + 2026-27 乐季公告页）

---

## 4. 测试数量
- 新增：北京旅游网 19 + CPO 13 = **32**
- 基线（V1）：**447**
- 全套：**479 passed**（447 + 32，`pytest -q` 全绿，无基线破坏）
- 说明：实施过程中先跑出 477（含 30 测试），修复 `fetch_xlsx` URL 规范化 bug 后补 2 个 `_resolve_xlsx_url` 用例升至 479。

重要用例类别（按 spec 要求）：
- 真实 fixture 离线解析 ✓
- 字段覆盖（日期+时间、场馆、主创、曲目）✓
- 缺失/负例（缺 marker→None；无 cs_article→None；Empty html→None；非数字序号行跳过）✓
- 生命周期（past-date 剔除、`event_status=NORMAL`）✓
- 负向：`小提琴：宁峰` 不被误读为节目 ✓；`rows_to_events` 缺标题/场馆行跳过 ✓
- smoke 脚本 ✓；无基线破坏 ✓

---

## 5. Smoke 结果（真实，已运行）

### 5.1 北京旅游网（线上，本周台账）
```
xlsx url: img-rs.visitbeijing.com.cn/1789714428_146_...xlsx
rows=1291  events(CLASSICAL|MIXED)=48
scope: {CLASSICAL: 46, MIXED: 2}
data_status: {VERIFIED: 48}
event_status: {NORMAL: 48}
distinct venues: 21
```
验收：48 事件全部 VERIFIED，场馆归一良好（国家大剧院/台湖、北京艺术中心、中山公园音乐堂、天坛南门剧场、小柯剧场…）。

**局限**：台账为**周级提前量**（当周与下一周），Discovery 安全网定性；不含票务状态/票价（按 schema 保持 None，不猜）。

### 5.2 CPO（线上，实时）
```
discovered program links: 19
events=0
```
**解释（关键）**：CPO 首页 SSR 当前仍列出 **2025-26 乐季**（19 场，日期 2025-09 ~ 2026-06），其中 17 场为 2026 年节目页，能正确解析出 CLASSICAL；但相对 `today`（2026-09-01）**全部已过**，被 past-date 门正确剔除 → 实时 0 事件。**2026-27 乐季节目页尚未上线**。这是**乐季翻页空窗**，非适配器缺陷 —— 用 fixture（当季页面）验证 407/410/417 均 CLASSICAL VERIFIED。等 2026-27 乐季在首页 SSR 出现后，同一逻辑即可恢复 Discovery。

### 5.3 现场发现并修复的真实 bug
- 北京旅游网 `fetch_xlsx` 对 **scheme-less 主机限定 URL**（`img-rs.visitbeijing.com.cn/...xlsx`，来自剥离 `//`）误判为相对路径、二次拼接 `XCEL_BASE/` → 线上 404。已修复：抽出纯函数 `_resolve_xlsx_url` 覆盖全形态（http(s)/`//`/`/path`/`host/path`/`path`），补 2 用例，并线上复验（200 + `PK\x03\x04`）。

---

## 6. Wu Promotion 北京增量 —— 侦察后决定：不接入
按任务规则“仅在真实、稳定北京项目被证实后才添加；数据不足则不要强行实现”，做了定向侦察：
- 首页 24 个巡演窗口（2026 全年各类 China Tour），**首页含北京场馆关键词 0 次**（国家大剧院/中山公园音乐堂/北京音乐厅/保利/Beijing 全为 0）。
- 抽查若干巡演新闻文章：Yuja Wang 文内有 “June 1st Beijing June 2nd Beijing June 4th Shanghai” —— 有北京**日期**，但**无任何北京场馆令牌**。现有 `_venue_anchored_day`（上海场馆锚定日）逻辑因缺北京场馆词而无法落地；**禁止猜测场馆** → 无法可靠恢复。
- 文章正文还夹带注入式 SEO 垃圾文本（payday-loan 广告段落），内容稳定性存疑。

**结论**：北京真实数据不足以支撑一个不靠猜测场馆的增量；按约束**不强行实现**，Wu Promotion 维持纯上海。此为诚实决定，不因“测试通过”而宣称覆盖北京。

---

## 7. VERIFIED / NEEDS_CHECK 分布
- 北京旅游网：**48 VERIFIED / 0 NEEDS_CHECK**（本周全是古典/混合可定）。
- CPO：fixture 下 407/410/417 **全 VERIFIED**；线上因乐季空窗为 0 事件（非数据质量问题）。线上 2025-26 旧乐季里部分标题（如“新年音乐会”“特别音乐会”，或含 `柴可夫斯基` 别名但无形式词）classify 返回 `None` → 按设计落 NEEDS_CHECK，**未因是专业乐团而跳过分类**（诚实）。
- 已知分类器别名盲区：`CLASSICAL_COMPOSERS` 收录 `柴科夫斯基`，而 CPO 标题常用 `柴可夫斯基`；`陈怡/科恩戈尔德` 亦不在列表。因**禁止改 classify**，这些事件按规则落 NEEDS_CHECK。**建议之未来最小修复**：在 classify 的 `CLASSICAL_COMPOSERS` 补充 `柴可夫斯基` 别名（跨源受益，非单源 hack）——本轮未做，予以记录。

---

## 8. 重复（dedup）检查
- fixture 交叉比对：CPO（2026-01~06）与北京旅游网（2026-09 周）**无 event_id / 元组重叠**（跨季度，天然不重叠）。
- 设计层面：`make_event_id` 指纹含 `(city, date, time, venue, event_name)` —— CPO 在国家大剧院/中山公园音乐堂演出的**自家节目**，与 NCPA/北京音乐厅/北京旅游网在同一日期+场馆+节目名出现时，F-ID 收敛为同一事件（正确去重，同一场演出）；否则以 P-ID 各自保留。北京旅游网为城市级安全网，会与场馆级来源重叠，交由既有 dedup 层收敛，**未改 ID 算法**。

---

## 9. 未解决问题 / 已知限制
1. **CPO 乐季空窗**：2025-26 乐季结束后 2026-27 尚未上线，实时 Discovery 暂时 0 事件；待新乐季 SSR 出现后自动恢复（夹具已证逻辑正确）。
2. **classify 作曲家别名盲区**（上面 §7）：`柴可夫斯基/陈怡/科恩戈尔德` → NEEDS_CHECK。建议未来在 classify 列表补别名（本轮禁止改动，记录在案）。
3. **北京旅游网无票价/票务状态**：按 schema 保持 None（台账只给节目表，不给售票信息；不猜）。
4. 北京旅游网附件 URL 有版本号/可能轮换，`_resolve_xlsx_url` 已覆盖主机限定形态；如 CDN 更新引用结构需复审。
5. CPO 线上部分旧乐季事件正文含 SEO 注入文本（来自站点自身），解析仅取显式标记，未受影响。

---

## 10. 冻结建议（Freeze Recommendation）
**有条件冻结**。核心达成：
- 两来源均走既有管线，schema 冻结未动，无对新方式的违规；
- 32 新测试 + 447 基线 = 479 全绿无破坏；
- 北京旅游网线上实时 48 VERIFIED（城市级安全网有价值）；
- CPO 逻辑经 fixture 验证为 VERIFIED，线上为空纯因乐季翻页。

建议：**保留北京旅游网为常驻 Discovery 安全网**；CPO 在 2026-27 乐季上线前可**保持接入但标注“乐季空窗期 0 事件”**，不建议回滚。Wu Promotion 明确不接入北京。**唯一理想后续项**（非本批次阻塞）为 classify 的 `柴可夫斯基` 别名补充，可在独立的 pipeline 批次中评估，不属本实现范围。
