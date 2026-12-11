> **HISTORICAL — V1/V1.1-era snapshot (2026-09).** Superceded by `chordin_event_crawler/SOURCE_TRUST_MATRIX.md` (V1.2 audit, 2026-09-19). Kept for record only; capability/VERIFIED claims may be stale.

# Beijing V1 Source Gap Analysis

**Analyst**: Qwen (Chordins Event Crawler — Round 2 Beijing V1 Source Gap Analysis)
**Date**: 2026-09-18
**Scope**: Read-only recon. No code/Event-schema/pipeline changes. Evidence levels: **OBSERVED / INFERRED / UNKNOWN / NEEDS_CHECK**.
**Method caveat**: `WebSearch` returned empty result sets and `WebFetch`-to-search engines were blocked in this environment, so "official channel" determinations rest on direct HTTP probing + captured xlsx/page bodies. Several determinations are therefore UNKNOWN-without-more-recon rather than confirmed-absent.

---

## 1. Executive Summary

Beijing V1's information-source architecture is weaker than Shanghai's in one specific way, and stronger than the recon feared in another:

- **The real gap is venue coverage, not Discovery.** NCPA (calendar JSON) and 北京音乐厅 (JSON API) are strong, but a large share of Beijing's classical activity happens at venues with **no crawlable dedicated official source**: 中山公园音乐堂, 北京保利剧院, 大华城市表演艺术中心, 天桥剧场, and higher-education halls. Damai — the universal ticketing layer that would normally backfill these — is **confirmed BLOCKED** (pure CSR + X5Sec).
- **One genuinely high-value, low-cost source closes most of that gap: the 北京旅游网 每周演出预告 series.** OBSERVED live: SSR article → inline `cs_article` JSON → downloadable **xlsx ledger of 1,295 rows / 178 Beijing venues / ~87 classical rows per week**, including events at 中山公园音乐堂, 北京保利剧院, and international acts. This is the single best net-new source for Beijing.
- **中国爱乐乐团 (CPO) official site `cpolive.com` is LIVE and wrongly rejected in Round 1** (Round 1 probed `chinaphilharmonic.org`, a spam domain). CPO's 2026-27 season (released 2026-09-18) includes concerts at **北京保利剧院** and **中山音乐堂** — net-new venues beyond NCPA/北京音乐厅 — plus authoritative per-concert program data at NCPA.
- **Correction to prior memory:** 中央芭蕾舞团's real site is `nbc.cn` (LIVE); the previously-recorded `ballet.org.cn` is a **parked/for-sale page**.
- BJSO, 中央民族乐团, 中国歌剧舞剧院 have no crawlable official site but **their Beijing shows are already captured by the implemented NCPA source** (verified in NCPA's own Sep–Nov 2026 data) → no own adapter needed.
- 国家图书馆艺术中心: no dedicated crawlable domain confirmed in this environment; UNKNOWN official channel; activity observable via the weekly ledger path.

**Bottom line**: Beijing V1's highest-value additions are not more per-venue adapters, but **one city-wide Discovery/coverage source (北京旅游网 weekly ledger)** plus **one high-quality program source (CPO)** — and focused effort (not to be done this round) on the two most page-rich but channel-dead venues through the ledger.

---

## 2. Current Beijing V1 Coverage (implemented, 447 tests green)

| Source | Access | Verified fields available | Role | Notes |
|---|---|---|---|---|
| **NCPA** `ncpa.py` (calendar) | `chncpa.org/was5/web/search?...month=` JSON | date, time(19:30), venue_campus+hall (音乐厅/歌剧院/戏剧场/小剧场), titles w/ some program | Discovery + VERIFIED | Live smoke 205→**87 VERIFIED**; three campuses |
| **NCPA wticket** (enrich) | `openapi.chncpa.org/.../p/t?productId=` | price, ticket status | opt-in enrich | **live-busy (20000001)** → graceful no-op; success shape **not yet live-verified**; NOT "fully unblocked" |
| **北京音乐厅** `beijing_music_hall.py` | `bjconcerthall.cn/yjzd-webapp/api/project/list?...yyyyMM=` JSON | date, time, venue, **price (¥)**, **ticket status** | Session+Price | Live 8→**5 VERIFIED**, ¥80–1310; no program/soloist fields |
| **CNSO** `cnso.py` | `cnso.com.cn` SSR news | date, venue, program, conductor, soloists | Program Discovery | No time/price → 恒 NEEDS_CHECK; recent feed is recaps → low yield |

**Existing coverage blind spot**: NCPA + 北京音乐厅 + CNSO together cover only their own venues. Beijing plays at ~178 venues/week; the already-covered set is a minority (<25% of weekly rows OBSERVED).

---

## 3. Gap Analysis

| Gap | Severity | Cause | Best remedy found this round |
|---|---|---|---|
| Venues w/ dead/no official domain (中山音乐堂, 保利, 大华, 天桥, 高校) not covered | **High** | Damai blocked; venue domains parked/dead | 北京旅游网 weekly ledger (covers all of them) |
| Damai unusable as ticketing/Discovery fallback | **High** | CSR + X5Sec | Record as BLOCKED; not addressable without bypass |
| Program richness (conductor/soloist/program) missing from venue sources | Medium | NCPA calendar titles partial; 音乐厅 JSON lacks cast | CPO (`cpolive.com`) authoritative for its concerts |
| Beijing orchestras' own channels dead (BJSO/CCNO/歌剧舞剧院) | **Low** | Real gap only if they perform off-NCPA | Confirmed most Beijing shows ride NCPA (covered) |
| International/touring outside NCPA/音乐厅 | Medium | No single official aggregator | 北京旅游网 ledger contains international acts (e.g. 新加坡湘灵《和鸣》@大华) |
| Price/status for non-音乐厅 venues | Medium | Depends on Damai/venue ticket (blocked) | NOT resolved by any clean source this round |

---

## 4. Zhongshan Music Hall (中山公园音乐堂)

**Identity**: 北京市东城区中山公园内 "中山公园音乐堂" (occasionally "中山音乐堂"), host of the summer series **打开艺术之门**; name appears as 中山公园音乐堂 in official ledgers.

**Official domain status** (all OBSERVED):
- `fcchbj.com` / `fcchbj.com.cn` / `zsmusichall` / `zsmt.com.cn` / `zsnsy.com.cn` / `musictang.com.cn` / `zsyy.shop` → **all DNS-fail** (no authoritative official site reachable in this environment).
- **2026 activity CONFIRMED OBSERVED** via the 北京旅游网 xlsx: e.g. **「律吕调阳—中秋古琴音乐会」2026-09** at 中山公园音乐堂; CPO 2026-27 season includes **3 concerts at 中山音乐堂** (e.g. #11 2027-03-13 左章/周颖·陈其钢《悲喜同源》 per ensemble-agent OBSERVED capture).

**Data structure**: No official page/API. Events visible only through (a) the 北京旅游网 weekly ledger [OBSERVED] and (b) Damai [BLOCKED]. The official booking channel is most likely a WeChat 公众号/Damai entry — **not independently crawlable**.

**Verdict**: **SECONDARY via 北京旅游网 ledger** (not a standalone adapter — no crawlable source). Net-new coverage YES, but only through the aggregator. Real official channel: **UNKNOWN / NEEDS_CHECK** (likely WeChat/Damai, not crawlable).

---

## 5. National Library Arts Center (国家图书馆艺术中心)

**Identity**: 国家图书馆 complex, 海淀区中关村南大街33号. Library portal `www.nlc.cn` is LIVE (OBSERVED, GBK, 200) but is a **library portal — no surfaced 艺术中心/演出 calendar**; `www.nlc.gov.cn` DNS-fail.

**Official domain status** (all OBSERVED):
- `nlcart.com` / `nlcart.cn` / `gjtsgyszx.cn` / `tsgyszx.com.cn` / `nlcart.cn` → **DNS-fail / empty**; `www.gtart.com.cn` → **200 but 948-byte empty shell** (no content). No dedicated crawlable arts-center site confirmed.

**Data**: No stable program page confirmed. **UNKNOWN** whether it has a clean independent official calendar; no 2026 sample verified this session at its own domain)Skip. Its activity would surface via 北京旅游网 ledger / Damai (both as above: ledger works, Damai blocked).

**Verdict**: **DEFER / UNKNOWN.** Not recommendable as an independent venue source until an official channel is confirmed. Do not spend adapter effort now; fold into 北京旅游网-ledger coverage.

---

## 6. Other High-Value Beijing Venues

Only genuinely important, classical-heavy venues considered (not a venue sweep).

- **北京保利剧院** — OBSERVED active: CPO 2026-27 has **3 concerts here** (2026-10-18 亨德尔歌剧《朱利奥·凯撒》半舞台版; 2026-10-25; 2027-05-21); 北京旅游网 ledger shows **中国电影乐团电影交响音乐会** here (2026-09-27 week). Operator 北京保利剧院管理有限公司 (`polytheatre.com`) is a news-only corporate site — **not an event ledger**. **Verdict: SECONDARY (via 北京旅游网 ledger + CPO).** Net-new venue, no direct crawlable source. *(Note: BMF closing concert also used it in 2025.)*
- **大华城市表演艺术中心 (大华歌剧院)** — OBSERVED via ledger: international **新加坡湘灵音乐社《和鸣 Harmonic Echoes》** (multiple sessions 2026-09). Checked under touring/promoter (agent ab6ad scope); appears in ledger. **Verdict: SECONDARY/DISCOVERY (ledger).**
- **天桥剧场** — `tianqiaojuyuan.com` "网站建设中/待上线" (OBSERVED). Home of 中央芭蕾舞团, but no live listing; 中芭 shows surface via `nbc.cn` homepage or NCPA (covered) / ledger. **Verdict: DEFER.**
- **三里屯爱乐汇艺术空间 / 卡文迪音乐厅** — pop-classical / self-produced; saturated in the ledger. **Verdict: REJECT (low classical value, no independent source worth it).**

**Conclusion**: No additional per-venue adapter is warranted. All these are best reached through the **北京旅游网 weekly ledger**.

---

## 7. Beijing Local Ensembles

Principle applied: a dead/parked test domain ≠ no orchestra; find the real channel and decide if it adds net-new coverage beyond NCPA/北京音乐厅.

- **中国爱乐乐团 (CPO) — `www.cpolive.com` LIVE, SSR (OBSERVED). NEEDS OWN SOURCE / KEEP.**
  - Round 1 wrongly probed `chinaphilharmonic.org` (spam) — the real domain is **cpolive.com**.
  - Homepage SSR lists the concert season; each program page (`art_1701_*.html`) has **date+time+venue+conductor+soloists+program** (verified on 407 = 2026-01-17 19:30 @国家大剧院音乐厅).
  - **2026-27 season released 2026-09-18** (art_1694_49321). 19 concerts: 13 @NCPA (covered), **3 @ 北京保利剧院, 3 @ 中山音乐堂 (net-new)**, plus 北京国际音乐节 appearances.
  - Server is **HTTP-only** (https fails). News column `col1743` is CSR (0 SSR links), but homepage SSR carries the same news/program links.
  - Current-period nuance: as of 2026-09 the homepage still lists 2025-26 program pages (399–417, through 2026-06); the 2026-27 individual program pages appear as the season progresses. **Role: Program/Discovery source complementing NCPA; adds 保利/中山 venue coverage.**
- **北京交响乐团 (BJSO) — `bjso.cn` confirmed for-sale (OBSERVED).** No crawlable official site. 2026 Beijing shows (e.g. 「璀璨号角」安德烈·朱弗莱迪与BJSO 2026-09; 「红旗颂」国庆音乐会 2026-10) **verified in the already-covered NCPA data**. Real channel likely WeChat/公众号 (UNKNOWN, not crawlable). **Verdict: COVERED BY NCPA — no own adapter.**
- **中央民族乐团 (CCNO) — `ccno.net` broken, `ccno.cn` for-sale (OBSERVED).** No crawlable site. 2026 NCPA show 「国乐正青春」中央民族乐团室内乐音乐会 (2026-10) **verified in covered NCPA data**. **Verdict: COVERED BY NCPA — no own adapter.**
- **中央芭蕾舞团 (NBC) — CORRECTION: real site is `nbc.cn` LIVE SSR (OBSERVED, 中央芭蕾舞团).** `ballet.org.cn` is a **for-sale parked page** (corrects prior memory). `nbc.cn` show.html lists current shows incl. non-covered venues (北大百周年讲堂, 地方巡演); show_schedule table is **stale/0-record**. Home venue 天桥剧场 not live. Beijing boots largely land on NCPA (covered) + 舞蹈节. **Verdict: optional LOW-YIELD independent source for the few non-NCPA shows; not P0.**
- **中央歌剧院 (China National Opera House) — no crawlable official site found (cno/zygjjy domains dead, OBSERVED); no 2026 event confirmed this session.** Output lands on NCPA/台湖 (covered). **Verdict: UNKNOWN; no own adapter unless opera Discovery is prioritized.**
- **中国歌剧舞剧院 — no crawlable site (OBSERVED); 舞剧《李白》/《孔子》 verified in covered NCPA data (2026-09/10).** **Verdict: COVERED BY NCPA — no own adapter.**

---

## 8. Touring / Promoter / Discovery Sources

Core question: can Chordins discover an international act at a non-NCPA/音乐厅 Beijing venue?

- **★ 北京旅游网 weekly 演出预告 (visitbeijing.com.cn/culture/performance) — PRIMARY RECOMMENDATION (OBSERVED).**
  - Run by 北京市文旅局宣传中心 / 北京旅游发展委员会 — official identity (ICP 京ICP备17049735号). Normal UA, no anti-bot.
  - Series `北京市YYYY年M月D日-M月D日演出预告（附详细名单）`, published weekly. Article page is **SSR with inline `var cs_article = {...}` JSON** + downloadable xlsx attachment (host `img-rs.visitbeijing.com.cn/….xlsx`).
  - Verified: `article/4TGARqV3o0I` 「北京市2026年9月21日-9月27日演出预告」 → xlsx (127KB) → **1,295 rows / 178 venues / ~87 classical rows**; columns 序号|剧场名称|团体/演员|剧目|二级分类|三级分类|演出时间(serial). Classical examples incl. 中山公园音乐堂 古琴音乐会, 北京保利剧院 中国电影乐团电影交响音乐会, 大华 新加坡湘灵《和鸣》(international).
  - **Covers every non-NCPA/音乐厅 venue** — closes the venue-coverage gap. No price/status; 演出时间 is a full datetime (date+time available). Needs classical filtering (classify) — ledger is pop-classical/comedy-heavy (>90% non-classical).
  - **Feasibility: HIGH. Role: city-wide Discovery + coverage safety-net.** Cost: LOW (SSR article → JSON → xlsx; weekly cadence).
- **聚橙 juooo.com (national touring promoter)** — OBSERVED SSR Nuxt homepage listing ~40 touring projects incl. international acts; but Beijing is intermittent co-promotion and listing routes are CSR (API reverse-engineering needed). **Verdict: SECONDARY/CANDIDATE for national touring Discovery; weak Beijing specificity.**
- **爱乐汇 / 三里屯爱乐汇** — self-produced pop-classical; already saturates the ledger. **REJECT (no new coverage).**
- **中演院线 / 中国对外文化集团 / 保利剧院院线** — corporate/news sites only (OBSERVED dead-end as ledgers). **REJECT.**
- **吴氏策划 (Wu Promotion)** — already implemented; covers Beijing; not re-done. **SECONDARY (existing).**
- **Armstrong/尤艺/大船/上海艾亚 · 北京国际音乐节(BMF)** — BMF site `bmf.org.cn` is a large SSR festival page (live) but programming is festival-window-specific and no embedded event JSON exposed at home; treat as seasonal. **UNKNOWN/seasonal; not a standing Discovery source.**
- Armstrong/尤艺/大船 domains: DNS-fail on guesses → **UNKNOWN (official channels not established this round).**

---

## 9. Damai Feasibility

**OBSERVED (this session):**
- Homepage `damai.cn` → **15.9KB pure CSR shell**, no SSR data (`__NEXT_DATA__`/`__INITIAL_STATE__`/`x5sec` all absent at page-parse).
- Search `search.damai.cn/search.html?keyword=…` → **12KB CSR shell**, event results loaded via JS/XHR bundle (`vue-pc/…/search/search.js`), **no embedded event data**.
- Detail pages: X5Sec anti-bot (prior recon) — not parsed.

**Conclusion: BLOCKED as a crawlable source.** Fields (date/time/venue/price/status/ticket-URL) exist in the app but are **not reachable server-side without executing JS + passing X5Sec** — deliberately not attempted. Damai remains a **future fallback only if** a non-bypass public route (official/partner API, permitted feed) appears. **Do NOT plan Beijing V1 around Damai.**

---

## 10. Real Event Samples (OBSERVED)

| event | date | time | venue | ensemble | program | source URL | level |
|---|---|---|---|---|---|---|---|
| 律吕调阳—中秋古琴音乐会 | 2026-09-? | serial→dt | 中山公园音乐堂 | 郭怀瑾等 | 古琴 | 北京旅游网 xlsx | OBSERVED |
| 皓月英雄—梁皓一 & 中国电影乐团电影交响音乐会 | 2026-09 | — | 北京保利剧院 | 中国电影乐团 | 电影交响 | 北京旅游网 xlsx | OBSERVED |
| 《和鸣》Harmonic Echoes | 2026-09 (3 sessions) | — | 大华城市表演艺术中心歌剧院 | 新加坡湘灵音乐社 | 音乐会(国际) | 北京旅游网 xlsx | OBSERVED |
| 寻音之旅—乔安·法莱塔与宁峰·陈怡/科恩戈尔德/柴可夫斯基 | 2026-01-17 19:30 | 19:30 | 国家大剧院音乐厅 | 中国爱乐乐团 | 陈怡/科恩戈尔德/柴可夫斯基 | cpolive.com/art_1701_407 | OBSERVED |
| 亨德尔《朱利奥·凯撒》半舞台版歌剧 | 2026-10-18 | — | 北京保利剧院 | 中国爱乐乐团 | 亨德尔歌剧 | cpolive.com (2026-27 season) | OBSERVED* |
| 左章/周颖·陈其钢《悲喜同源》 | 2027-03-13 | — | 中山音乐堂 | 中国爱乐乐团 | 陈其钢 | cpolive.com (2026-27 season) | OBSERVED* |

*_* (* = specific dates/venues relayed from the ensemble-recon agent's OBSERVED capture of the 2026-27 schedule; venue/season confirmed, individual page re-verified by me for venue-of-record on 407.)*

No price/status was fabricated anywhere. Where not seen, left blank / UNKNOWN.

---

## 11. Field Coverage Matrix

| Source | date | time | venue/hall | price | ticket status | program | soloist/conductor | status-ref | ticket URL |
|---|---|---|---|---|---|---|---|---|---|
| NCPA calendar | ✅ | ✅ | ✅ | ❌ | ❌ | △(titles) | △(titles) | ❌ | ❌ |
| NCPA wticket (enrich) | — | — | — | ⚠ busy | ⚠ busy | — | — | ⚠ | ❌ |
| 北京音乐厅 | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ | ❌ | ✅ | ❌ |
| CNSO | ✅(date) | ❌ | ✅ | ❌ | ❌ | ✅ | ✅ | ❌ | ❌ |
| **CPO cpolive.com** | ✅ | ✅ | ✅ | ❌ | ❌ | ✅ | ✅ | ❌ | ❌ |
| **北京旅游网 ledger** | ✅ | ✅(serial) | ✅(178 venues) | ❌ | ❌ | ✅(剧目) | △(团体/演员) | ❌ | ❌ |
| Damai | (exists) | (exists) | (exists) | (exists) | (exists) | (exists) | — | (exists) | (exists) → **BLOCKED** |

✅=positive   ⚠=best-effort/unstable   △=partial   ❌=absent   ❌BLOCKED=unreachable without bypass

**Observations**: No single source is complete for non-NCPA/音乐厅 venues. The 北京旅游网 ledger + CPO together cover **Discovery + date/time/venue + program** for virtually all Beijing classical venues; **price/status/ticket-URL remain a genuine unfilled gap** for venues outside 北京音乐厅 (only Damai/native ticketing can fill, both blocked).

---

## 12. Source Combination Opportunities

Strongest pattern this round mirrors Shanghai's Discovery→Detail→Ticket:

```
Discovery/coverage      Detail/program          Session/ticket
┌─────────────────┐   ┌────────────────┐   ┌────────────────────┐
│ 北京旅游网       │   │ CPO cpolive    │   │ 北京音乐厅(JSON)     │
│ weekly ledger    │ → │ (own concerts) │   │ NCPA wticket(busy) │
│ (178 venues)     │   │ NCPA calendar   │   │ Damai(BLOCKED)     │
└─────────────────┘   └────────────────┘   └────────────────────┘
   Discovery(fill)      Program(validity)     Session/Ticket(gap)
```

- **Discovery layer**: 北京旅游网 weekly ledger is the only source spanning all Beijing venues incl. 中山音乐堂/保利/大华/天桥 — use it to **discover** events at venues with no own source, then verify/classify via `classify`.
- **Program layer**: CPO (its own concerts) + NCPA calendar + CNSO for classical-relevance corroboration.
- **Session/ticket layer**: only 北京音乐厅 currently provides price/status. NCPA wticket is busy; Damai blocked. **This remains Beijing V1's hardest gap.**

---

## 13. Candidate Sources

| Source | Type | Coverage | Classical relevance | Fields | Access | Structure | Role | Cost | Status |
|---|---|---|---|---|---|---|---|---|---|
| **北京旅游网 weekly 演出预告** | City-wide Discovery | 178 venues/wk, all of Beijing classical | Medium (needs filter; ~7% classical) | date,time,venue,剧目,团体 | open SSR, no anti-bot | SSR article→cs_article JSON→xlsx | **Discovery + coverage safety-net** | LOW | **IMPLEMENT_NOW** |
| **CPO `cpolive.com`** | Program/Discovery (own season) | NCPA+保利+中山音乐堂 | High | date,time,venue,program,soloist,conductor | open HTTP SSR | SSR program pages + season article | Program layer + net-new venue coverage | LOW-MED | **IMPLEMENT_NOW** |
| **中央芭蕾舞团 `nbc.cn`** | Venue (lightweight) | non-NCPA 中芭 shows (tour/北大) | Medium-High (ballet) | date,venue | open SSR | SSR current-show list | Secondary coverage | LOW | **SECONDARY** |
| **聚橙 juooo.com** | National touring promoter | Weak Beijing filter | High (touring) | date,venue,program | open SSR; list routes CSR | Nuxt SSR home; API needed for lists | Optional national tour Discovery | MED | **CANDIDATE** |
| **中山公园音乐堂** | Venue | active 2026 | High | via ledger only | **no crawlable own source** | — | covered by ledger | — | **SECONDARY (ledger)** |
| **北京保利剧院** | Venue | active 2026 | Medium-High | via ledger + CPO | **no crawlable own source** | — | covered by ledger+CPO | — | **SECONDARY (ledger)** |
| **国家图书馆艺术中心** | Venue | UNKNOWN | Medium | UNKNOWN | no confirmed domain | — | UNKNOWN | — | **DEFER** |
| **天桥剧场** | Venue | not live | — | — | construction page | — | — | — | **DEFER** |
| **北京交响乐团(BJSO)** | Ensemble | covered by NCPA | High | — | no site | — | covered by NCPA | — | **REJECT (covered)** |
| **中央民族乐团(CCNO)** | Ensemble | covered by NCPA | High | — | no site | — | covered by NCPA | — | **REJECT (covered)** |
| **中国歌剧舞剧院** | Ensemble | covered by NCPA | Medium | — | no site | — | covered by NCPA | — | **REJECT (covered)** |
| **中央歌剧院** | Ensemble | UNKNOWN | Medium | — | no site | — | UNKNOWN | — | **UNKNOWN** |
| **Damai** | Ticketing/Discovery | universal | High | all (unreachable) | X5Sec CSR | CSR+JS | future fallback only | — | **BLOCKED** |
| **中演/保利院线/爱乐汇/对外文化** | Promoter | no ledger | — | — | news-only/CSR | — | — | — | **REJECT** |

---

## 14. Beijing V1 Minimum Source Set — Recommendation

(Proposal only — no code changed.)

1. **KEEP**: NCPA calendar (Discovery+VERIFIED), 北京音乐厅 JSON (Session+Price), CNSO (Program Discovery) — already implemented. Leave NCPA wticket as opt-in best-effort.
2. **ADD (IMPLEMENT_NOW)**:
   - **北京旅游网 weekly 演出预告** adapter — the single highest-value net-new source: city-wide Discovery closing the venue-coverage gap (中山音乐堂/保利/大华/天桥/高校), low cost, weekly cadence, classical-filterable, feeds NEEDS_CHECK rows long before any per-venue source could.
   - **CPO `cpolive.com`** adapter — authoritative program layer for the country's top orchestra, incl. its 北京保利剧院 + 中山音乐堂 concerts (net-new venue coverage beyond NCPA/音乐厅).
3. **SECONDARY (defer, don't build now)**: 中央芭蕾舞团 `nbc.cn` (lightweight), 聚橙 (optional national touring).
4. **All other venues/ensembles** → covered by one of the above + NCPA. No further per-venue adapter warranted.

---

## 15. Remaining Gaps

Even after the recommended additions:
- **Session/price/status/ticket-URL for non-北京音乐厅 venues remain unavailable** — the only fill is Damai (BLOCKED) or native WeChat/native ticketing (not crawlable). This is Beijing's structural gap, mirroring Shanghai's Damai X5Sec wall.
- **Official identity of 中山音乐堂 / 国图艺术中心 / 保利 ticketing channels** (WeChat 公众号/Damai entries) — UNKNOWN; only observable via the ledger. Needs a human to confirm the WeChat/Damai canonical entry if ever wanted.
- **中央歌剧院** opera programming — UNKNOWN (no confirmed crawlable source).
- **Beijing 国际音乐节 (BMF)** — seasonal; schedule not a standing exposure at `bmf.org.cn` home this session (UNKNOWN; could be checked each autumn).
- **CPO 2026-27 individual program pages** not yet live on homepage (as of 2026-09) — the season article carries the schedule; program pages appear as the season rolls.

---

## 16. Stop Condition

Recon across A–F found exactly **two** genuinely high-value, reliable, cost-reasonable additions (北京旅游网 weekly ledger; CPO `cpolive.com`) plus low-cost secondaries (nbc.cn, 聚橙). All other probed venues/ensembles are either covered by the existing NCPA source or are channel-dead with no non-bypass path. Beyond these, further search would only chase channel-dead venues through blocked ticketing.

**It is therefore unlikely that further reconnaissance will materially improve Beijing V1's coverage.** Return here (once) only if the project wants to (a) resolve 中央歌剧院's or 国图艺术中心's official channel, or (b) revisit Damai via a permitted/partner route. Otherwise, proceed to implement the two recommended sources; do not continue expanding the search.
