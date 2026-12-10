# V1.4-B3-S2 SZSO 深圳交响乐团 Adapter — 实现报告

Date: 2026-09-22
Adapter: `sources/szso.py` — 深圳交响乐团 (Shenzhen Symphony Orchestra)
Status: **READY_FOR_REVIEW** (NOT FROZEN — free SSH review expected; I do not declare FROZEN myself)

## 1. 结论概览

SZSO adapter 已按 V1.4-B3-S2 规格实现并验证：

- **Test suite: 861 passed / 0 failed** (baseline 826 + 35 new `test_szso_adapter.py`)
- **Frozen core 7/7 sha256 = V13_FREEZE_MANIFEST.md**（models/event.py、dedup、identity、event_diff、event_lifecycle、quality_flags、validate）
- **Forbidden-but-unmodified 伴生文件未改**: normalize.py / classify.py / lifecycle.py / session_split.py 均未触碰
- **Live smoke 真实抓取成功**（见 §9）
- **Discovery 标注 = PARTIAL**（pid=305 归档目录 + 每行一次 detail 抓取确认真实日期；非保证完备的全局索引）

## 2. 交付物

| 文件 | 说明 |
|---|---|
| `chordin_event_crawler/sources/szso.py` | adapter（~33KB） |
| `chordin_event_crawler/tests/test_szso_adapter.py` | 35 测试，全绿 |
| `chordin_event_crawler/fixtures/szso/` | 2 list + 9 detail 共 11 个 fixture |
| `scripts/szso_smoke.py` | 现场 smoke（本会话已实跑成功） |
| `V14_B3_S2_SZSO_IMPLEMENTATION_REPORT.md` | 本报告 |

## 3. 源技术与架构

- **HTTP-only Struts2 SSR 站点**，无 TLS：`BASE_URL="http://www.sso.org.cn"`
- Discovery：`/infolist.action?pid=305&curPage=N`（归档目录，分页），行为 `infodetail.action?id={id}&pid=305`
- 与 `sources/sso.py`（上海交响乐团）无命名冲突；`SOURCE_NAME="szso"`
- 每个归档行 → 一次 detail 抓取，解析真实日期/时间后才判 UPCOMING → **README 明确的 PARTIAL 合理性**（目录非完备 + 每行需详情确认）

## 4. Detail Parser — 真实模板支持（规格五）

Verified 3 detail templates across 9 live/lab fixtures:

| 模板 | 特征 | 代表 fixture |
|---|---|---|
| A | 散文式 演出时间/演出地点（文本流） | rakhlin |
| B | 时间：/地点： table / `：`行内 | xinshijie / turandot / bruckner / guangming |
| C | 票价/演出时间/演出时长/地址 card | continue_love / silu / xinxing |

全部 9 个详情 fixture 均解析出正确 date / venue+hall / cast / price / program。日期解析逻辑：
- `2027.01.09`、`2026年10月16日`、`10月27日`（年从正文确认）三类都支持
- **绝不猜年份**：无年份的 "N月N日" 仅在正文出现明确年份（如 "2026年10月27日"）时取年，否则 date=None → **NEEDS_CHECK**（honest，不臆造）

## 5. Event Fields 行为（规格六）

- **Venue pinning**：`split_venue('深圳音乐厅')` 会误拆为 ('深圳','音乐厅')（KNOWN_NCPA_HALLS 含 "音乐厅"，无 深圳音乐厅 保护）。Adapter 层在 `build_event` 之后重固定 venue=深圳音乐厅，保留 hall（二楼演奏大厅/五楼小剧场），**不改 normalize.py**（GSO / 上海音乐厅先例）
- **非规范场馆原样保留**：光明文化艺术中心·大剧场、龙岗国际艺术中心·歌剧厅、深圳万象天地剧场
- **Cast**：指挥/钢琴/小提琴/演奏 分派（turandot 空格分隔、B 模板 `：`行内均支持）；ensemble → performers 深圳交响乐团
- **Program**：有真实内容时**绝不置 None**（含节目单解析；无节目单时仅 prose 回退需含 `《|演出以|精选曲目`，避免抓到场馆散文）
- **Ticket**：仅显式 售罄/在售/未开售 词判定；**二维码/开票/购票按钮 ≠ ON_SALE**，一律 UNKNOWN；**不造假 buy_url**
- **分类诚实**：continue_love（张国荣纪念）→ 交给 classify.py，结果为 NON_CLASSICAL，**不强制 CLASSICAL**；Tango（炽夜）= 探戈亦非 CLASSICAL-强制

## 6. 多 Session 拆分（规格七 — 满载）

拉赫林的疯狂一日 2027-01-09 11:00/16:00/20:30 → **3 个独立 Event**（F-id 互异），`session_programs()` 按 ①/②/③ marker 在 visible lines 上切分，各 session 携带独立 program。Live smoke `MULTI_SESSION_DAYS=4`（多日期多场次日）。跨源拉赫林 session 映射在 dedup 测试中验证。

## 7. 跨源 Dedup（SZSO ↔ SZYHT）— 规格八

| 用例 | SZSO | SZYHT 反射 | 结果 |
|---|---|---|---|
| 新世界记忆 2026-10-16 20:00 | ensemble performers=深圳交响乐团 | 同翻转 ensemble | **True（positive）** |
| 拉赫林 11:00 | 2027-01-09 11:00 | H4 explicit-time | **True（positive）** |
| 拉赫林 16:00 / 20:30 | 同日其它 session | 11:00 事件 | **False（negative，session 区分正确）** |
| 其余非匹配日期 | — | — | **False（negative）** |

**已知 frozen-engine 限制（文档化，不改 Core）**：
- SZYHT 若发**全 cast 行**（"深圳交响乐团；指挥：林大叶；…"）而 SZSO 仅发 ensemble performers，performers sim ≈0.387 < 0.4 → `_aux_conflicts` 触发 → 不合并（False）。测试 `test_xinshijie_full_cast_performers_conflict_is_documented_limitation` 明确断言此行为。这要求 Core 层改进（不在本 adapter 范围）。

## 8. 约束合规

- ✅ 未改任一 frozen core 文件（7/7 哈希匹配）
- ✅ 未改 normalize/classify/lifecycle/session_split
- ✅ 未引入 BaseAdapter/GenericCrawler/Registry/Runner
- ✅ 未重构既有 adapter；未删改既有 fixture
- ✅ 未改 SZYHT 迁就 SZSO；未改 Core 迁就 dedup
- ✅ 不造假 buy_url；QR/开票 不判 ON_SALE
- ✅ Program 有内容绝不置 None
- ✅ 输出 READY_FOR_REVIEW（不自行 FROZEN）

## 9. Live Smoke（2026-09-22 真实抓取）

```
RAW_COUNT=117  (归档目录非 metadata 行)
DISCOVERY_STATUS=PARTIAL
UPCOMING_COUNT=64   EXCEPTION_COUNT=0
CITY_COUNT=64 (city=深圳)
VENUE_COUNT=9 distinct venue(+hall) slots
CLASSICAL_COUNT=51   MIXED_COUNT=3   NON_CLASSICAL_COUNT=2
NEEDS_CHECK_COUNT=59  (无年份行 honest 判迹)
MULTI_SESSION_DAYS=4  (拉赫林的疯狂一日 11:00/16:00/20:30 等)
TICKET_STATUS=UNKNOWN=64  PROGRAM_COVERAGE=62/64
```

## 10. 留给 SSH Review 的注意点

- NEEDS_CHECK 集中为**无年份归档行**（2024/2025、2025/2026 音乐季往年），属 honest 判迹；UPCOMING 64 含跨年（2026-10 ~ 2027-01）
- VENUE_COUNT 9 = 深圳音乐厅(+hall) + 光明/龙岗/万象天地 等非规范场馆的如实分布
- 跨源 dedup 的全 cast performers 冲突为 frozen-engine 限制，需 Core 侧改进才有解

---
End of report. Verdict: **READY_FOR_REVIEW**.
