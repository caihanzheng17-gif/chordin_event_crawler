# M7 广州大剧院 (Guangzhou Grand Theatre, `gzdjy.org`) Adapter Implementation Plan — DP-1 Read-Only

Date: 2026-12-02
Scope: READ-ONLY implementation plan. NO production code, NO adapter/tests/fixtures/scripts, NO Frozen Core / CITY_TZ / normalization / recommendation / classifier / current_run.json / archives / Notion changes. No formal publish. One report file only.
Evidence vocabulary: `VERIFIED` = observed via a real low-frequency live fetch this session; `UNCONFIRMED` = not (reliably) observed this session; `UNVERIFIED` = not checked this session.

---

## 1. Contract re-confirmation (live, low-frequency, `curl -sk`)

All fetches this session: `3w.gzdjy.org` / `www.gzdjy.org`, HTTP 200, no hit on shopping/booking flows, no login, no cookies. No `1125`-style business code and no throttling/anti-bot observed.

### 1.1 Discovery endpoint `POST /MService.asmx/searchV5`

Real request (as sent):
```
POST https://3w.gzdjy.org/MService.asmx/searchV5
Content-Type: application/x-www-form-urlencoded
body: jsondata=<urlencoded JSON string>
  {"OrgId":"86","SiteId":"36","IsHistory":0,"PageIndex":1,"PageSize":5,"Keyword":""}
```
- `jsondata` is REQUIRED. Omitting it → `System.InvalidOperationException: 缺少参数: jsondata。` (observed).
- Response is HTTP 200 wrapped in ASMX XML: `<?xml version="1.0"?><string xmlns="http://0368.com/">[ ...json... ]</string>`.
- Inner JSON: a one-element list containing the envelope list `[total, pages, currentPage, pageSize, code, rows[]]`.

Real observed envelope (PageSize=5): `["21","5","1","5","0", [...5 rows...]]`.
Real observed row (id 24234, URL-decoded; all string cells except numerics are URL-encoded in-transit):

| idx | value | semantic |
|---|---|---|
| [0] | `/piao/4/24234.html?v=1106150734` | detail URL (program id embedded) |
| [1] | `澳门精品剧目展演++戏剧农庄+音乐剧场《被讨厌的勇气》` | title (`+` as separator) |
| [2] | `2026年12月13日（周日）14:30, 19:30` | date/time range text; **may contain multiple sessions** |
| [3] | `广州大剧院+实验剧场` | venue+hall |
| [4] | `https://gdimg.gzdjy.org/Image/2026/11/6/64999t.jpg` | poster thumb |
| [5] | `惠民价：159（原价：180 280）` / `100 180 280 480 580 680` | price text (human-language, not clean numeric) |
| [6] | `False` / `True` | programme-level on-sale boolean |
| [7][8][9] | `1`,`0`,`0` | flags (not parsed) |
| [10] | `音乐会` | **category name string** (`音乐会`/`音乐剧`/`话剧`/`歌剧`/`舞蹈`/`演唱会`/`亲子儿童`/`艺意·居家`) |
| [11] | title (dup) | — |
| [12] | poster full URL | — |
| [13][14][15] | `1`,``,`` | flags |
| [16] | `24234` | **program id** (matches /piao/4/<id>) |
| [17][18] | `0`,`0` | flags |

Contract items status:

| Item | Status | Evidence |
|---|---|---|
| `jsondata` required; urlencoded form | VERIFIED | 200 + rows; missing param → `缺少参数: jsondata` |
| Response = ASMX XML-wrapped JSON envelope `[total,pages,cur,size,code,rows]` | VERIFIED | `["21","5","1","5","0",[…]]` |
| Row fields [0][1][2][3][4][5][6][10][16] | VERIFIED | decoded rows above |
| `total` field reliable? | **UNCONFIRMED / unreliable** | total claims 21 but dedup by id across pages = **16 unique**; page 4 returned 1 row, page 5 returned 0. Paginate until empty page. |
| Pagination (PageIndex/PageSize) | VERIFIED | page 1–4 returned rows, page 5 empty = terminal |
| `IsHistory` = 0/1 semantics | **UNCONFIRMED** | both 0 and 1 returned the identical future-dated rows (Dec 2026–Jan 2027). Past/future gating must be **client-side** (parse date field against today), mirroring SSO `discover(..., today)`. |
| Classification filter via params | **UNCONFIRMED / not working cleanly** | `TicketParentId=1607` → total 18 mixed cats; `1607&TicketChildId=291102` → total 1, 0 rows; `Category='音乐会'` and `Keyword='音乐会'` → ignored (total still 21). Reliable filter = **client-side category-name [10] == `音乐会`**, then run the existing CLASSIFIER. |
| Max PageSize | UNCONFIRMED | PageSize=50 → 0 rows; PageSize=5 works. Use a modest PageSize (e.g. 20) and paginate. |
| No historic archive | VERIFIED | endpoint only returns current on-sale/预售 catalogue (all rows Dec'26–Jan'27 at server date 2026-12-02); no past pages. |

### 1.2 Detail page `GET /piao/4/<id>.html`

`VERIFIED` for `https://www.gzdjy.org/piao/4/24246.html` (HTTP 200, `<title>广州大剧院官网</title>`, 34,212 bytes; also 200 on `3w.gzdjy.org`). Content (id 24246, a classical piano recital — 马里奥·阿隆索·爱列):
- Static header: `时间：2027年1月1日（周五）19:30`, `地点：广州大剧院 实验剧场`, `票价：120 220 280` (price is a **clean numeric list** here, unlike the discovery price text).
- Full `演出曲目Programme` block (VERIFIED, structured): 贝多芬 `E大调第三十号钢琴奏鸣曲，作品109号` / `Piano Sonata No.30 … Op.109` … 李斯特 `但丁幻想奏鸣曲，作品S.161，No.7` … 拉赫玛尼诺夫 `D小调第一钢琴奏鸣曲，作品28` … 法雅 `贝蒂卡幻想曲`; ends `*曲目以演出当日为准` / `The program is subject to change.` — this is **parseable programme (CN+EN)**.
- Artist bio prose in `<div>` paragraphs (performer name + biography present).
- Hidden fields: `HidTicketId` (=program id), `HidStateId` (`1`=预售/`2`=正售/`3`=停售 per `show.js`), `HidPriceInfoId` (`0` when not open), `HidName`.

| Item | Status | Evidence |
|---|---|---|
| Programme (曲目) structured on detail | **VERIFIED** (this changes the reserve-map "UNCONFIRMED" → resolved) | full Programme block with CN+EN work lines, id 24246 |
| Performers/artist prose on detail | VERIFIED (free prose; not a rigid field) | biography `<div>`s |
| Clean `票价` price list on detail | VERIFIED | `票价：120 220 280` |
| Per-scene 场次 times on static detail | partial | `时间：` shows the primary date/time; multi-session programmes carry ranges |
| source_url domain | VERIFIED | `https://www.gzdjy.org/piao/4/<id>.html` → 200 |

### 1.3 Per-session / ticket-state ASMX methods

`VERIFIED` contract surfaces; buy-state result this session limited:
- `POST /MService.asmx/GetStrPriceInfoByTicketId` body `{'ticketId':<id>}` (JSON) → `{"d":"[]\r\n"}` = **empty** for BOTH a 预售 concert (24246) and an on-sale-labelled item (24233). Per `show.js` the intended per-session array is `f[i]`: `[0]`=场次 id, `[1]`=display text, `[3]=="0"`→售罄, `[5]`=productid, `[6]==2`=flag, `[8]`=?. So the per-场次 structure is documented in `show.js` but **returned empty this session for all probed items** → per-scene buy state **UNCONFIRMED / unreliable this session**.
- `POST /MService.asmx/GetPricesByPriceInfoId` body `{'priceInfoId':<id>}` (param is `priceInfoId`, not `ccid` — observed error when `ccid`) → `{"d":"{...prices:[{id,type,pricedesc,issale,price,statusdesc,faceprice,tspricecodeid}],priceinfoid,...}"}`; sample tier `{pricedesc:"未开票",issale:"0",price:"0",statusdesc:"未开票",faceprice:"0"}`. Per-tier ticket/price contract **VERIFIED surface**; per-item availability limited by `HidPriceInfoId==0`.
- `POST /MService.asmx/GetNowTimeStamp` body `{}` → `{"d":"{\"curdate\":\"2026/12/2 13:37:01\"}"}` — **server clock VERIFIED**, useful as the `today` source for the past-date gate.

Ticket-state summary (honest modeling): the reliable per-programme signals are (a) discovery `[6]` onSale flag and (b) detail `HidStateId` (1=预售/2=正售/3=停售). Per-scene buy states via `GetStrPriceInfoByTicketId` are empty this session → **map 预售/未开票 → NOT_ON_SALE, ticket_status must never be faked ON_SALE**; when `HidStateId==2`/onSale and `HidPriceInfoId!=0` the per-scene layer may populate (UNCONFIRMED until observed on an actually-open item). No 1125-style gate code appeared; the "piaowutong shared-backend gate" risk is real but its observed form here is "per-scene ASMX empty / 未开票", not a business-code block.

---

## 2. Reuse analysis (SSO / SHOAC / Xinghai)

| Concern | Reuse as-is | gzdjy-specific |
|---|---|---|
| Discovery transport | — | gzdjy POSTs `jsondata` as urlencoded JSON string to `searchV5`, reads `[total,…,rows]` envelope, NOT SSO's `_post` thvendor `.xhtml`. New `_post_searchv5` + envelope/page-loop parsing. |
| Business-code handling | reuse **spirit** of `sso._code/_data` (`sso.py:64-86`) | gzdjy use ASMX XML wrapper; treat missing `jsondata`/empty rows as recoverable, not fatal. |
| Discovery past-date gate | reuse `sso.discover(…, today)` approach (`sso.py:89-112`) | gzdjy parses Chinese date strings (below); `IsHistory` unreliable → gate client-side. |
| Date parsing | reuse `pipeline.build_event._parse_cn_date_text` for `YYYY/MM/DD HH:MM` and `N月N日` | gzdjy dates are `2026年12月13日（周日）14:30`, ranges `18-20日`, multi-session `14:30, 19:30` / `2日…3日 14:30+19:30` → **must pre-normalize + session-split before `raw_date_text`**. `build_event` does NOT parse this format — confirmed. |
| Venue+hall split | `normalize.split_venue` (`normalize.py:123-138`) | does NOT split `广州大剧院 实验剧场` (实验剧场/歌剧厅 not in `KNOWN_NCPA_HALLS`) → gzdjy splits `广州大剧院` + space + hall itself; then override `event.venue/venue_hall` + regen `event_id` (SHOAC pattern, `shoac.py:329-335`). |
| Build Event chain | reuse `RawCandidate → build_event(candidate, city)` → `validate` → `make_event_id` → `apply_lifecycle` (SHOAC template `shoac.py:305-342`; `pipeline/build_event.py:51-88`) | feed gzdjy per-session date/hall/price/program. |
| Classification | reuse `classify(program_text, performer_text, title_text)` (`pipeline/classify.py:98`) | gzdjy can feed REAL programme + performer bio + title (better than SHOAC/SSO title-only) → more genuine CLASSICAL, less forced NEEDS_CHECK. |
| city | reuse `normalize.normalize_city` (`normalize.py:65-81`; `广州市→广州`) and emit literal `广州` | none — `recommendation_filter.CITY_TZ` (`recommendation_filter.py:52`) already has `广州: Asia/Shanghai`, so the recommendation read-path is live immediately (NO owner tz change). |
| source_url | reuse SHOAC non-empty source_url precedent | `https://www.gzdjy.org/piao/4/<id>.html` (VERIFIED 200) — non-empty, better than SSO/Anticket (`source_url==""` P1 gap). |
| Programme extraction | reuse SHOAC `extract_program` approach (`shoac.py:219-271`) | gzdjy Programme is a clear `演出曲目Programme` block → extract lines after heading, stop at `*…` / next prose heading. Performer = artist bio `HidName`/title + bio paragraph. |
| event_id / dedup | reuse `make_event_id` (F-id) — one concrete date+time session → one id | multi-session discovery strings must become separate concrete sessions. Cross-source overlap with GSO/星海/Wu (same touring events): chordins has NO auto-merge — record as same-event contribution only. |
| Run script | reuse `run_shoac.py` three-state (offline/real, ok_zero honesty, audit_log.start → append_event → finish/abort_close → sqlite_store.rebuild) | new `run_gzdjy.py` with gzdjy fetch seam + `--today` gate. |
| Registration | sources/`__init__.py` is empty (no central code registry); SOURCE_NAME constant + run script is the convention | add `SOURCE_NAME="gzdjy"`; add SOURCE_TRUST_MATRIX row is a manual doc step (out of scope here). |

---

## 3. Minimal implementation design

Proposed NEW files only (no existing file modified in phase 1):

| File | Responsibility |
|---|---|
| `chordin_event_crawler/sources/gzdjy.py` | SOURCE_NAME/BASE_URL; `searchV5` fetch (urlencoded `jsondata` → URL-decode rows); paginate-until-empty; `discover(payload, today)` past-gate; Chinese-date pre-normalize + multi-session split; venue/hall split; detail-page fetch `/piao/4/<id>.html`; Programme + performer extraction; price from detail `票价：` (clean) else discovery `[5]` regex; ticket-state from `[6]`/`HidStateId`; `RawCandidate → build_event` chain with venue override + event_id regen; `GetNowTimeStamp` for `today`. |
| `scripts/run_gzdjy.py` | Offline (fixture seam) / `--real` three-state terminal (mirror `run_shoac.py`); `--audit-dir`, `--out`, `--today`; audit_log + sqlite_store.rebuild; ok_zero honesty. |
| `chordin_event_crawler/tests/test_gzdjy_adapter.py` | off-line unit tests against pinned fixtures (no network). |
| `chordin_event_crawler/fixtures/gzdjy/` | pinned real responses (below). |

### Request → parse → build_event flow
1. POST `searchV5` (Pageless loop `PageIndex=1..n, PageSize≈20` until an empty page) → URL-decode rows → `DiscoveredProgram(id=row[16], title=row[1], date_text=row[2], venue_hall=row[3], price_text=row[5], on_sale=(row[6]=="True"), category=row[10], detail_url=row[0])`.
2. Client-side past gate on `date_text` against `today` (from `--today` or `GetNowTimeStamp`).
3. (Optional prefilter) keep only `category == "音乐会"`, then let the existing CLASSIFIER isolate genuine western classical.
4. Per program: GET `/piao/4/<id>.html` → parse `地点` (`广州大剧院` + hall), `票价` (clean), `演出曲目Programme` → `program`, artist bio / title → `performers`. `HidStateId` → ticket-state map.
5. Session-split: expand multi-session `date_text` (`14:30, 19:30`, `18-20日`, `2日…3日 19:30`) into one concrete `(event_date, start_time)` per session.
6. Build `RawCandidate(source="gzdjy", source_url="https://www.gzdjy.org/piao/4/<id>.html", raw_title, raw_date_text=per-session ISO, raw_venue_text, raw_program_text, raw_performer_text, raw_price_text, raw_ticket_status)` → `build_event(candidate, city="广州")` → override `venue/venue_hall` → regen `event_id` → `validate` → `apply_lifecycle` → append.

### Field-mapping table (gzdjy → Event)

| gzdjy field | Event field | Reliability |
|---|---|---|
| detail_url / `/piao/4/<id>.html` | `source_url` = `https://www.gzdjy.org/piao/4/<id>.html` | RELIABLE (VERIFIED 200) |
| row[1] title / HidName | `event_name` | RELIABLE |
| per-session date+time (split) | `event_date` + `start_time` | RELIABLE (needs CN parse+split) |
| literal `广州` | `city` | RELIABLE (canonical; CITY_TZ ✓) |
| `广州大剧院 实验剧场` | `venue`=`广州大剧院`, `venue_hall`=`实验剧场`/`歌剧厅` | RELIABLE (gzdjy split) |
| Programme block | `program` | RELIABLE for classical items (VERIFIED) |
| artist bio + title | `performers` (bio text); conductor/soloists stay None | performers RELIABLE-ish free text; conductor/soloists EMPTY (no rigid fields) |
| detail `票价：` / discovery `[5]` | `ticket_price` (¥min–¥max or ¥single) | RELIABLE when present (price text non-empty); else None |
| `[6]` onSale + `HidStateId`(1/2/3) | `ticket_status` | map: 正售(or onSale+priceinfoid≠0)→ON_SALE; 预售/未开票/HidStateId 1/3→NOT_ON_SALE; unchanged→UNKNOWN. **Never fake ON_SALE.** |
| — | `conductor`, `soloists` | EMPTY (not exposed) |
| — | `data_status` | left to `validate()` (6-core-fields + scope-in-ALL → VERIFIED; missing price/program → NEEDS_CHECK, honest) |

### Minimal fixture design (real captured responses to pin)
- `searchV5_page1.json` — one `PageSize≈5` page with concert+music+non-classical rows (id 24238/24246 in-bucket, 24234 音乐剧 out-of-bucket).
- `searchV5_all.json` — the concatenated paginated result (16 unique ids, full category mix) to test paginate-until-empty + category filter + past gate.
- `detail_24246.html` — classical piano recital: single session, clean `票价`, full Programme, artist bio (covers VERIFIED program/performer path and ticket 预售/未开票 → NOT_ON_SALE).
- `detail_24233.html` — multi-session (2日/3日, 19:30 + 14:30+19:30), on-sale-labelled (covers session-split + onSale mapping boundary).
- (optional) `detail_unknown_state.html` — item where per-scene ASMX empty → ticket_status UNKNOWN honesty.

### Necessary test list
1. discovery envelope + row decode (16 unique / paginate-until-empty).
2. past-date gate (client-side; feeds `today`).
3. category-name `音乐会` prefilter + CLASSIFIER isolating classical vs 音乐剧/歌剧/舞蹈.
4. Chinese-date pre-normalize (`2026年12月13日（周日）14:30` → ISO; `18-20日`; multi-session split `14:30, 19:30` / `2日…3日 19:30`).
5. venue/hall split `广州大剧院 实验剧场` → venue+hall, and event_id regen after override.
6. Programme extraction (heading + stop at `*`/next prose).
7. price parse (clean detail `票价` + human-language discovery `[5]`), price-range formatting.
8. ticket-state mapping (HidStateId 1/2/3, onSale, 未开票 → NOT_ON_SALE; no fake ON_SALE).
9. `event_id` canonical (F-id), one concrete session → one id, program NOT part of fingerprint.
10. build_event + validate data_status (VERIFIED vs NEEDS_CHECK) + apply_lifecycle HR-3 cancel-marker.
11. source_url non-empty.

**Does ONE adapter suffice for phase 1?** YES — the entire Guangzhou Grand Theatre programme catalogue flows through a single `searchV5` (all categories/halls in one endpoint) + per-program detail page; one `sources/gzdjy.py` + one `scripts/run_gzdjy.py` covers phase 1. Orchestra/opera/ballet all enumerate through the same ASMX — no second adapter needed.

---

## 4. Implementation boundary + risks (real blockers only)

Real blockers (observed / structural, not hypothetical):
1. **Per-scene ticket-state is empty this session** (`GetStrPriceInfoByTicketId` → `[]` for both 预售 and on-sale-labelled items; `HidPriceInfoId=0`). Consequence: concert events cannot deliver a verified per-scene buy state except the coarse programme-level (onSale + HidStateId 预售/正售/停售). Not a hard code blocker — map honestly to NOT_ON_SALE/UNKNOWN — but it is the piaowutong shared-backend gate manifestation and must be re-probed on an actually-open (正售) item before claiming per-scene ON_SALE. Marked a BLOCKER for per-scene ticket-state only.
2. **No historic archive** — discovery only returns the current on-sale/预售 catalogue; history requires self-persistence (same as other sources).

Risks (not blockers):
- `IsHistory` param semantics unreliable → past/future must be enforced client-side; a stale `total` (21 vs 16 actual) forces paginate-until-empty. Handle defensively.
- Programme/performers are present for classical items but are **free text, not rigid fields**; conductor/soloists are not separable → those Event fields stay EMPTY. Classifier may still misjudge a few noisy titles (音乐剧/歌剧 containing 音乐会) — mitigated by feeding Programme+performers to the CLASSIFIER.
- Cross-source overlap with existing GSO/星海/Wu (same touring events, e.g. 维也纳皇家爱乐新年音乐会 may also appear in GSO/星海). Chordins has NO auto-merge → record as same-event contribution (hint), not a defect.
- Price text is human-language on discovery (`惠民价：159（原价：180 280）`, membership bundles) — use clean detail `票价` when present, else regex-extract integer tiers; bundles/惠民价 should not inflate the price range falsely.
- Multi-session strings require careful split; a datum that cannot be split safely should drop its session rather than guess a date (honest, §17 no-guessing).

No rate-limit / anti-bot / 1125-style code observed this session (all low-frequency calls returned 200 clean JSON).

---

## 5. Final verdicts

(a) **Can 广州大剧院 enter formal Adapter development now?** YES — **READY_FOR_IMPLEMENTATION (with the per-scene ticket-state caveat)**. The discovery contract, detail page (incl. structured Programme + performer prose), price, venue/hall, category, and a non-empty HTTP-200 source_url are all VERIFIED this session; `广州` already in `recommendation_filter.CITY_TZ` → the recommendation read-path is live with NO owner extension. This is the only reserve candidate that is actionable immediately.

(b) **Minimal dev scope:** `sources/gzdjy.py` + `scripts/run_gzdjy.py` + `tests/test_gzdjy_adapter.py` + `fixtures/gzdjy/` (4 fixtures). One adapter covers phase 1; reuses the frozen `build_event / validate / make_event_id / apply_lifecycle / classify / normalize_city / audit_log / sqlite_store` unchanged. No Frozen Core / tz / normalization / recommendation edits.

(c) **Reliably obtainable fields:** `event_name`, `event_date`+`start_time` (per-session after split), `city=广州`, `venue=广州大剧院`, `venue_hall` (实验剧场/歌剧厅), `source_url`, `program` (classical Programme block), `performers` (bio free text), `ticket_price` (¥ range), `ticket_status` (coarse programme-level: 预售/正售/停售 → NOT_ON_SALE/ON_SALE/UNKNOWN), `data_status` per `validate`.

(d) **Must be EMPTY/UNKNOWN:** `conductor`, `soloists` (no rigid fields); `ticket_status` per-scene buy state → UNKNOWN/未开票 unless a 正售 item with live `GetStrPriceInfoByTicketId` data is observed (UNCONFIRMED this session); category non-classical items filtered out (not classical events).

(e) **Real blockers:** none blocking the DISCOVERY→detail→Event pipeline. The only genuine encumbrance is per-scene ticket-state being empty this session (shared piaowutong backend form, not a 1125 code) — treat as a **re-probe-on-正售-item** before claiming per-scene ON_SALE; meanwhile map honestly to NOT_ON_SALE/UNKNOWN so no fake ON_SALE is emitted.edit.

---
*Read-only plan; no repo file other than this report was created or modified during this investigation.*
