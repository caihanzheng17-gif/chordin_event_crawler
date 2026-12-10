# SZSO (深圳交响乐团) V1.4-B3-S2 Recon

Date: 2026-09-22
Scope: 只读 Recon of `http://www.sso.org.cn` (SZSO 深圳交响乐团官网)
对应此前 Recon: `SHENZHEN_V1_SOURCE_RECON.md` (2026-09-21)

方法: 全部结论来自本次实际 HTTP 访问与真实响应解析, 不修改 repository, 不创建 adapter, 不改 Frozen Core。

---

## 0. 结论摘要

**IMPLEMENTATION_STATUS = READY_WITH_CONCERNS**

SZSO 是沈深交响乐团的权威一手来源, Discovery 索引**完整可枚举** (单向完整档案 2015→2027), Detail 字段最丰富 (时间/地点/指挥/独奏/双语曲目), 且有**真实跨源重叠** (拉赫林 2027-01-09 ↔ SZYHT)。

Concerns:
1. **无票价/无库存/无购票 URL** — Ticket 字段普遍不存在 (仅个别 润艺 合作场次有票价+扫码), 只能 UNKNOWN/缺省, 绝不臆造。
2. **多 session 单页** — 拉赫林一场 = 三个时段 (11:00/16:00/20:30) 同一详情页, 需 adapter 决定切分粒度 (与 SZYHT 的 I/II/III 三页粒度不同)。
3. **venue 需 adapter 层固定** — `split_venue('深圳音乐厅')` 会误分成 `('深圳','音乐厅')`, 因 normalize.py 已知 venue 列表无 深圳音乐厅; 需按 SZYHT/Xinghai/GSO 先例在 adapter 层 pin venue, **不改 normalize.py**。
4. **列表是混合档案** (元数据页 + 过去 + 未来), 非纯未来索引; adapter 需过滤日期 + 跳过非演出行。但索引本身**完整** (非 curated 子集)。

---

## A. Discovery

**DISCOVERY_STATUS = COMPLETE** (机制上完整, 但需 adapter 侧过滤)

证据:
- 列表入口确认仍为 `/infolist.action?pid=305&curPage=N`。
- 当前分页 **26/26 页**, 页脚显示 **`page:1/26 302 items`** (302 条 / 26 页; 与此前 Recon "约301/26页" 基本一致, 稳定)。
- 按页采样 (本次实际抓取): page1=2027-01-09…2026-09-04; page2=2026-06…2026-08; page5=2025-12…2026-03; page13=2022; page26=2015-05…2016-04。即**完整倒序档案 2015→2027**, 含全部未来演出。
- 未来集合当前 Published 到 **2027-01-09 (拉赫林)** 为止 — SZSO 尚未发布 SZYHT 已挂牌的 2027-03/04/05 乐季场次 (真实源同步差, 非 bug)。
- **无** sitemap (`/sitemap.xml` 404)、**无** robots (`/robots.txt` 404)、**无** RSS (`/rss.xml` 404)。
- season tid 子分类 (`tid=8a7d559d99f14214019a0050aa020007`=2025-26, `tid=8a7d559d9dfbf0f6019e3f23f124003e`=2026-27) 各自**仅含 1 条 season 总览页**, 不含单个音乐会 → 不该作为音乐会索引。
- 因此: **唯一完整音乐会索引 = 平铺 `pid=305` 档案**, 需 adapter 遍历 26 页(或前几页直到日期全过去), 并:
  - 按日期过滤 (date >= today),
  - 跳过非演出行 (购票指南 / 乐季总览等元数据页, 本 Recon 已确认 page1 中 3/12 为元数据行)。

---

## B. Detail Parsing

实抓 4 个真实详情页 (本次实际 HTTP):
- `新世界的“记忆”` (2026-10-16) — 交响音乐会
- `《图兰朵》首演100周年纪念音乐会` (2026-09-17) — **歌剧**
- `拉赫林的疯狂一日` (2027-01-09) — **多 session (3 时段) 独奏巡演**
- `继续宠爱·二十三年` (2026-10-27) — 润艺会员联办 (含票价)

| 字段 | 状态 | 证据 |
|---|---|---|
| event_name | FOUND | 正文标题 `新世界的“记忆”` (+ 英文 "New World Reminiscences") |
| date | FOUND | `时间：2026年10月16日 周五 20:00` |
| time | FOUND | `20:00` 内嵌时间行 |
| city | FOUND(稳定) | 深圳, 从 venue/地址 (footer 深圳市罗湖区) 稳定得到 |
| venue | FOUND | `地点：深圳音乐厅` / 英文 `Symphony Hall, Shenzhen Concert Hall`; 也见 `光明之声`(光明文化艺术中心系, 另一 venue) |
| hall | FOUND | `二楼演奏大厅` (地点行); 另一 parse 写 `深圳音乐厅 演奏大厅` 风格 |
| ensemble | INCONSISTENT | 正文提及 `深圳交响乐团`; 但 演出信息 块不统一给 ensemble 字段 |
| conductor | FOUND | `指挥：彼得·费拉内茨 / Peter FERANEC, conductor` (双语) |
| soloists | FOUND | `钢琴：克劳迪娅·杨 / Claudia YANG, piano`; 图兰朵为 歌剧制作团队 (指挥/艺术指导/合唱指挥) |
| program | FOUND | 最丰富: 作曲家+作品+Opus+中英双语 (德沃夏克 Op.33/Op.95 等) |
| ticket_price | INCONSISTENT | 多数页 **NOT_FOUND**; 仅 继续宠爱 `票价 120/180/280` (润艺联办) |
| ticket_status | NOT_FOUND | 无任何 售罄/库存 token |
| buy_url | NOT_FOUND | 无外部购票 URL; 仅二维码图 (深圳音乐厅购票小程序) + `扫码立即购票` |
| source_url | FOUND | `http://www.sso.org.cn/infodetail.action?id=<hex>&pid=305` |

---

## C. City / Venue

- **city=深圳**: 稳定, 从 venue/footer 得到, 非猜。
- venue 出现: **深圳音乐厅** (主)、**光明文化艺术中心** 系 (光明之声, 另一场馆)、以及历演场地 深圳大剧院 等。
- **关键风险**: `split_venue('深圳音乐厅')` 实测返回 **`('深圳', '音乐厅')`** — 因 normalize.py 的 `_SPLIT_BASES` 已知 venue 表无 深圳音乐厅, 落入通用 NCPA 切分, **误把机构名切成 city+hall**。
  - 对比 SZYHT adapter: 它自身定 `CANONICAL_VENUE='深圳音乐厅'`, 在 **adapter 层** pin, 不经 split_venue → 不受影响。
  - 结论: **不需改 normalize.py (frozen)**。SZSO adapter 必须**在 adapter 层 pin `venue=深圳音乐厅`** (先例: Xinghai/GSO/NCPA-canonical 均 adapter 层固定)。
  - `split_venue('光明文化艺术中心')` / `('深圳大剧院')` → (原串, None), 无误切。
- 无新增 venue normalization 需求 (现有 canonicalization 通过 adapter 层即可处理)。

---

## D. Program

- **真实且丰富**: 每曲 = `作曲家 / 作品全名 / Opus / 中英双语` 结构化排布 (新世界: 贝拉《节日序曲》、德沃夏克 g小调钢协 Op.33、e小调第九 Op.95; 拉赫林: 巴赫 BWV1042、莫扎特 K.219、门德尔松 Op.64、贝多芬 Op.61)。
- 含 **conductor / soloist** 双语 (指挥/钢琴/小提琴/大提琴 等)。
- **存在 disclaimer**: 拉赫林页有 `（曲目以演出当日为准）` → 该处曲目仍完整列出 (仅作 disclaimer, 非空), 不应丢弃 program。
- **同页多 session**: 拉赫林一场 = `2027.01.09 11:00/16:00/20:30` 三时段 + **三段曲目 (①11:00 ②16:00 ③20:30) 同页**。这是与 SZYHT (I/II/III 三页) 的**粒度差异**, 是 adapter 设计点。
- 结论: program 应尽量保留, 绝不因 dedup 而主动丢弃。

---

## E. Ticket

**本 Recon 重点:**

- 大量页**无票价/无库存/无购票 URL** (新世界/图兰朵/拉赫林 等均无)。
- 个别页 (继续宠爱, 润艺会员联办) 有 `票价 120/180/280` + `扫码立即购票` + 润艺会员优惠 — 说明 SZSO 页面 ticket 字段**不统一**, 不能假设恒定存在。
- 购票介质 = **微信小程序二维码图** (深圳音乐厅购票小程序) + 第三方统计/备案链接, **无 crawlerable ticket backend URL**。
- 跳转目标 = 关联 **szyyt.com** 票务 (深圳音乐厅), 但这是关联关系, **不得据此生成 buy_url**。
- 结论: `ticket_price / ticket_status / buy_url` 对 SZSO 大多 **NOT_FOUND**; 诚实映射 = `None/UNKNOWN`。绝不因"有购票按钮/扫码"而置 ON_SALE。若 adapter 想补票价, 只能走 SZYHT (另一 source)。

---

## F. Cross-source

**真实已确认 cross-source overlap (VERIFIED, 非编造):**

- **SZSO `拉赫林的疯狂一日` (2027-01-09, 深圳音乐厅, session①11:00, 深圳交响乐团/林大叶/朱利安·拉赫林, 巴赫 BWV1042…)**
- **SZYHT `拉赫林的疯狂一日I` (2027-01-09 11:00, 深圳音乐厅, 深圳交响乐团/林大叶/朱利安·拉赫林, 巴赫 BWV1042…)** (冻结 fixture)

用 frozen `is_probable_duplicate` 实测 (两事件均 adapter 层 pin venue=深圳音乐厅, date/time 对齐):
- **POSITIVE**: `is_probable_duplicate(SZSO拉赫林, SZYHT拉赫林I) = **True**` ✓
- **NEGATIVE**: `(SZSO新世界 2026-10-16, SZYHT拉赫林I) = **False**` ✓

结论: SZSO↔SZYHT 在 **adapter 层 venue pin + date/time 对齐** 下可正确 merge; 主要挑战是**粒度差异** (SZSO 1 页 3 session vs SZYHT 3 页)。无跨城/GSO/Xinghai 同场 (SZYHT 广州交响乐团 tour 已被 GSO pin 星海/广州, 见 SZYHT 报告 §7)。

---

## G. Risks / Concerns

1. **Ticket 字段普遍缺省** → 只能 UNKNOWN/abs; 需防"扫码即 ON_SALE" 误判。
2. **多 session 单页切分** → adapter 需定义: 是整页一场 (13: 三时段合并) 还是按 session 拆 (需拼时段+对应曲目段)。SZYHT 已有 I/II/III 三 Event, 若想 cross-source merge, adapter 宜拆成 3 Event 并在 adapter 层比对。属 adapter 设计决策, 不涉 Core。
3. **venue pin 必要性** → `split_venue` 会误切 深圳音乐厅; adapter 层固定 (不改 normalize)。
4. **混合档案索引** → 需日期过滤 + 跳过元数据行; 遍历 26 页或按日期提前止损。
5. **HTTP-only 站点** → 仅 `http://`, 无 TLS (此前 Recon 已记录); 抓取用 http, 不做全局关 TLS。
6. **歌剧/非纯古典** (图兰朵) → classify 应如实给 NON_CLASSICAL/MIXED, 不硬标 CLASSICAL。
7. **多个 venue** (深圳音乐厅 + 光明文化艺术中心 + 深圳大剧院) → 需按每场实际 venue, 不能都硬编码 深圳音乐厅。

---

## URLs 实际访问清单 (本次 Recon)

- http://www.sso.org.cn/szjxytIndex.action (home)
- http://www.sso.org.cn/infolist.action?pid=305 (列表 page1)
- http://www.sso.org.cn/infolist.action?pid=305&curPage=2
- http://www.sso.org.cn/infolist.action?pid=305&curPage=5
- http://www.sso.org.cn/infolist.action?pid=305&curPage=13
- http://www.sso.org.cn/infolist.action?pid=305&curPage=26
- http://www.sso.org.cn/infolist.action?pid=305&tid=8a7d559d99f14214019a0050aa020007 (2025-26)
- http://www.sso.org.cn/infolist.action?pid=305&tid=8a7d559d9dfbf0f6019e3f23f124003e (2026-27)
- http://www.sso.org.cn/infodetail.action?id=8a7d559d9eedeea001a013e794a600cd&pid=305 (新世界记忆)
- http://www.sso.org.cn/infodetail.action?id=8a7d559d9eedeea001a02e5fe88e00da&pid=305 (图兰朵)
- http://www.sso.org.cn/infodetail.action?id=8a7d559d9eedeea001a08a7f7ad800fb&pid=305 (拉赫林)
- http://www.sso.org.cn/infodetail.action?id=8a7d559d9eedeea001a0c2e19d170109&pid=305 (继续宠爱)
- http://www.sso.org.cn/sitemap.xml (404)
- http://www.sso.org.cn/robots.txt (404)
- http://www.sso.org.cn/rss.xml (404)

临时证据 (raw HTTP): `.recon_szso/` (home.html, list305.html, list_p2/html=list_p5, list_p26, list_2026_27, detail_*.html)
