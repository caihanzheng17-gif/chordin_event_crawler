# V1.4-B1 独立 Code Review — Qwen/独立评审

Date: 2026-09-20
Scope: B1-A KAJIMOTO 新 Adapter / B1-B SSO 恢复 / B1-C Wu 回归 / B1-D 跨源 Dedup
结论: **PASS_WITH_CONCERNS → READY_FOR_FREEZE_REVIEW**（不自封 FREEZE）。
测试: **728 passed / 0 failed / 0 skipped / 0 error**（基线 692 + 36 = 23 KAJIMOTO + 13 跨源 dedup）。

> 说明：`V1.4-B1_SOURCE_TECH_RECON.md` 在仓库中**实际不存在**（仅 `V1.4-B1_REPORT.md`）。已按报告 + 实际代码 + 现场在线验证完成 Review。仓库无 git；核心完整性用 V13 freeze manifest sha256 + mtime 交叉核验。

---

## 1. Verdict

```
PASS_WITH_CONCERNS
```

无 BLOCKER / 无 HIGH。较低风险点为：跨语言 title 不合并（设计边界）、`_SOLD_OUT_RE` 未用（LOW）、城市过滤对页面格式的结构性依赖（LOW）。均不构成返工。

## 2. Critical Findings

- **BLOCKER**: None
- **HIGH**: None
- **MEDIUM**: None
- **LOW**
  1. `sources/kajimoto.py:69` — `_SOLD_OUT_RE`（满員/満員/完売/SOLD OUT）被定义但从未使用；`_ticket_status()` 恒返回 `TicketStatus.UNKNOWN`。保守方向（不伪造），非行为错误；可视为待接入的 sold-out 提示或删除。
  2. 城市过滤强依赖当前 `concert_info_venue_name` 内 `城市／场馆` 的格式。若官网改变分隔符/去掉城市前缀，city 变 None → 中国场次将被静默过滤（**只少不误**，precision-safe）。属结构依赖，非当前缺陷。

## 3. KAJIMOTO

```
Source model:    Promoter（艺人经纪/演出策划）。无固定 venue；多城市巡演由 agency 呈现。
                 与 Venue Adapter（shanghai_music_hall / ncpa）正确区分。✓
Project/session: 1 session = 1 Event。schedule 逐 card、project 逐 <section class="concert_info -col">。
                 Project 绝不被压成 1 Event（Schiff 11 session 跨中日韩 → 仅北京 2 条 China 保留）。✓
City filtering:  ACCEPT。city 只取 venue-name 行「／」前缀精确成员 {上海,北京}；从不从 title/venue/URL 猜。
                 非 China（東京/京都/大阪/大邱/ソウル/神奈川/兵庫/広島/愛知/Edinburgh/Glasgow）全部过滤。
                 Precision-safe（只可能漏、不可能把海外场地误判为沪京）。LIVE 实测 356 card→3 China。✓
Venue normalization: 仅 source-level（_JA_VENUE_TO_CN + _canonical_venue），不污染全局 normalize.py。
                 映射后经同一 split_venue：上海音乐厅=(上海音乐厅,None)；国家大剧院音乐厅=(国家大剧院,音乐厅)，
                 与 Shanghai Music Hall / NCPA 逐字节一致（cross-source 测试锁定）。不影响 F-ID 正确性。✓
Field mapping:    price→ticket_price（页内提取 "480元/380元/280元/180元"，测试锁定）；
                 buy_url→source_url（Event 无 ticket_url 字段，KNOWN schema 映射）；ticket_status 恒 UNKNOWN（保守）。
                 无数据丢失：detail 页价格/购票 URL/program/organizer 均被真实提取。✓
Event ID:        event_id=make_event_id(city,date,time,venue,event_name)；schedule 与 detail 两路径产出一致 F-id（测试+现场核验）。✓
Fixture quality: 真实抓取结构（50KB/49KB/7KB），含真实「東京／」「上海／」「国家大剧」等；parser 走真实结构，非裁剪空壳。✓
Verdict:         ACCEPT
```

## 4. SSO

```
Endpoint:        /thvendor/ticket/listSchedule.xhtml（新）LIVE 有效：HTTP 200 + errcode 1125（param 空/业务繁忙），
                 旧路径确实失效。修复方向正确。
Online verification: 现场命中新路径 → 200/1125（可恢复 busy），与 adapter 既有 temporary_error→NEEDS_CHECK 语义一致。
Event ID stability: ID STABLE。event_id=make_event_id(city,date,time,venue,title,source="sso",source_url="")，
                 SCHEDULE_PATH 仅是传输路径（_post），绝不入 F-id。改 endpoint 不可能改 ID。
Regression:      SSO 14/14 过（含 canonical event_id 断言）；全量 728 过，无回归。
Verdict:         ACCEPT
```

## 5. Wu

```
Regression:      ACCEPT。Wu 代码零改动（mtime 未变）。24/24 测试为真实离线 fixture 解析测试
                 （tour_slider/news_1424/news_1432 真实抓取），非 trivial import；smoke 报告首页 24 窗口 + 两篇 news 正常。
Verdict:         ACCEPT
```

## 6. Cross-source Dedup

测试 `tests/test_dedup_cross_source_v14.py`（13 个）满足要求，且**只加测试、不改 dedup/normalize 引擎**：

- **positive**
  - KAJIMOTO↔Shanghai Music Hall 同场 → 合并 True
  - KAJIMOTO↔Wu 同场 → 合并 True
  - KAJIMOTO↔NCPA 同 venue-slot + 同 title → 合并 True；F-id 跨源一致
  - KAJIMOTO↔NCPA 模糊 title + program 佐证 → 合并 True
- **negative**
  - Case1 同城/同日/同时/同场地、不同 show → 不并
  - Case2 同 title/venue、不同日期 → 不并
  - Case3 同 title/date、不同城市（沪 vs 京巡演站）→ 不并
  - Case4 同日/同时/同地确实两场 → 不并
  - KAJIMOTO↔SSO 不同场馆（捷豹上海交响音乐厅 vs 上海音乐厅）→ 诚实不并
- **cross-language risk**: `KAJIMOTO(英文 title)↔NCPA(中文 title)` 无佐证时**不合并**（确定性引擎范围外，测试如实断言 False）。
  **NON-BLOCKING RISK**：需 performer/program 佐证或未来 quality/alias 层；当前 schema 无跨语言身份证明元数据，未观察到需阻断的真实重复。正确决定——不改 dedup 核心。

## 7. Frozen Core

```
Event Model:   UNCHANGED（sha256 与 V13 manifest 一致）
Identity:      UNCHANGED
Normalize:     UNCHANGED（无 kajimoto 引用）
Classify:      UNCHANGED
Validate:      UNCHANGED
Dedup:         UNCHANGED（跨源测试只调用不修改）
Lifecycle:     UNCHANGED
Pipeline:      UNCHANGED（build_event 无 kajimoto 引用）
```
未新增 BaseAdapter / GenericCrawler / Registry / Runner；仅有意义的生产改动为 `sources/sso.py:32` 一行 SCHEDULE_PATH + 新增 `sources/kajimoto.py`。

## 8. Required Changes

**None（必须修改项为空）。**

以下为可选/非必须（非 Required，仅记录）：
- （可选 LOW）接入已定义的 `_SOLD_OUT_RE` 或删除。
- （未来，非本阶段）跨语言 title 的 identity/alias 层。

## 9. Final Recommendation

```
READY_FOR_FREEZE_REVIEW
```

理由（摘要）：V1.4-B1 满足 Source Expansion 的正确性、数据真实性、source 边界、Event identity 稳定性、cross-source dedup 风险、regression、frozen core protection 七项要求；现场在线验证 KAJIMOTO（356/3/0 如实）+ SSO endpoint（200/1125）均成立；728/728 全绿；无 BLOCKER/HIGH/MEDIUM。剩余为 LOW 与设计边界，不构成返工。
最终 FREEZE 由主负责人决定。
