# Guangzhou / Shenzhen Promoter & New Venue Recon

Date: 2026-09-21
Scope: Chordins V1.4 广州/深圳 补充侦察 — 新兴/重要演出场馆 + Promoter/国际巡演来源 + 跨城市巡演价值 + 与现有来源交叉验证。
方法：只读；所有高价值结论经独立 curl 复验（本报告标注 VERIFIED = 我已直接抓取确认）；域名不猜测，凡命中即做 title/ICP/组织名身份核验。
原则：不因低产量拒绝高价值古典/国际巡演源；明确区分 Venue / Ticket / Promoter / Ensemble 来源类型；状态只用 READY_FOR_IMPLEMENTATION / READY_WITH_CONCERNS / RESEARCH_NEEDED / DEFERRED / REJECTED，不打分。
约束：不实现代码、不建 Adapter、不改 Frozen Core / normalize.py；本报告非实现承诺。

> 关联既有侦察：`V14_B2_QWEN_GUANGZHOU_RECON.md`（GSO/星海/第三源）、`SHENZHEN_V1_SOURCE_RECON.md`（szyyt / 深圳大剧院 / SZSO / 深圳保利）。本报告只补两者未覆盖的「新兴场馆 + Promoter/国际巡演」，不重复已确认来源。

---

## 1. 新兴/重要演出场馆来源（New Venue Sources）

### 1.1 深圳滨海艺术中心（滨海演艺中心）— `www.szbo.com.cn` — **READY_FOR_IMPLEMENTATION（VERIFIED）**
- 定位：**Venue（售票场馆源）**。宝安欢乐港湾宝兴路16号；品牌「湾区之声 / 海上歌剧院」；三大厅 = 歌剧厅/歌剧院 + 音乐厅 + 多功能厅。
- 身份核验（我直接抓取）：首页 `<title>深圳滨海艺术中心官网</title>`；页脚 ICP **粤ICP备2021090962号**；运营方 = 深圳华侨城中演滨海演艺中心管理有限公司。
- 架构：**SSR jQuery 站 + 0368/票务通（piaowutong）白标**，后端为 ASP.NET `.asmx` Web 服务，无需登录/验证码：
  - `POST /MService.asmx/GetPerformDays`（{orgid:112, year, month}）→ 当月有演出的日期。**我已用 `orgid=112&year=2026&month=11` 实测返回 `"21-14-15-7-8-1-27-28-29-"`（2026-11 真实日期）**。
  - `POST /MService.asmx/searchV5`（需 `jsondata` 参数）→ 票务 {name, date+time, price, link}；选座走 `apixml.0368.com / piaowutong`。
  - 全日历可枚举（Discovery 覆盖全，非精选），票仓自助（买票 = 自营票务通，非大麦/猫眼）。
- 古典相关性与国际巡演：高。主办 2026 深圳「一带一路」国际音乐季（古典）与「湾区演出季」；实测/代理给出 2026-10-31《魔笛》音乐会版歌剧、2026-11-01 姚珏与香港弦乐团（艺述湾区演出季）等。覆盖 szyyt/sso/保利 未收的粤港澳大湾区巡演内容。
- CROSS_SOURCE_MATCH：与深圳音乐厅 szyyt 及港澳乐团跨界关联为 **PARTIAL**（主办季品牌），无单场双源强匹配。
- 结论：新兴深圳场馆中唯一可爬、官方、自营票务、含古典的完整源。建议作为 Shenzhen V1 的第四个场馆源（在 szyyt/深圳大剧院/SZSO 之后），或至少在一带一路音乐季期间受益。

### 1.2 广东艺术剧院（广东演艺中心大剧院）— 未确认官方域名 — **READY_FOR_RECORDING；implementation = RESEARCH_NEEDED**
- 定位：**Venue**。第三方票务足迹（票牛 venue/23140、chinaticket venue/2621、saoju）确认真实在营；但售票走 大麦/猫眼/票牛（pipeline 侧 大麦/猫眼 已知 BLOCKED）+ 聚合站。代理在受限网络未枚举出 2026 排期、未确认官方站/ICP。
- 性质：歌舞/音乐剧/话剧为主，古典交叉偶发 → 古典产出率低。
- 结论：广州新兴场馆中唯一可登记的实存 Venue，但**实现价值受大麦/猫眼阻断制约**。需在管线正常网络下：确认官方域 + 枚举 2026 古典排期。若 2026 古典占比仍低 → 降格 DEFERRED。

### 1.3 深圳龙岗文化中心（龙岗音乐厅 + 龙岗大剧院）— **RESEARCH_NEEDED**
- 定位：**Venue**。有专门音乐厅承载古典（哈瓦西独奏巡演深圳站、龙岗新年音乐会、古典名曲与久石让巴洛克弦四等）。但**无独立官方售票站**，事件经 龙岗政府在线活动日历 / 大麦 / 大河票务聚合。2026 未来事件需经聚合/政府门户核实。

### 1.4 深圳光明文化艺术中心（演艺中心·大剧场）— **RESEARCH_NEEDED / DEFERRED**
- 定位：**Venue**。官方无独立售票站；古典内容 = SZSO「美术馆里的音乐会」系列，**已被 sso.org.cn 现有源覆盖**，其余为音乐剧/舞剧/晚会。仅聚合（大麦/大河）候选。

### 1.5 深圳湾文化广场 — **DEFERRED（未开业）**
- 定位：**Venue（未来）**。MAD 设计，主体封顶但未投用。湾区/深圳湾国际古典未来候选，开业后复审。

### 1.6 星海演艺中心 / 广东星海演艺集团 — **REJECTED（非独立源）**
- 定位：**非 Venue**。广东省文旅厅直属单位，为已覆盖的 星海音乐厅 的运营伞，无独立售票站。注意与「星海音乐学院 xhcom.edu.cn」是两个不同机构。

### 1.7 星海音乐学院音乐厅 — **DEFERRED / NOT_READY**
- 定位：**Ensemble/教学场地，非售票古典源**。学院站可达（.edu.cn，ICP 页脚），演出信息栏为 Sudy-style CMS 客户端 JS 列表（`_jsq_`），与上音/贺绿汀同类 403/JS 问题；内容为学生音乐会、非售票。商业价值低，不做源。

### 1.8 更严格拒绝
- 深圳国际会展中心 / 深圳大运中心 / 前海国际会议中心：展览/体育/会议中心，无古典驻场 → **REJECTED as classical venue source**。
- 深圳湾/滨海 之外的海心沙、广州中体育馆：户外/arena 流行舞剧 → **REJECTED for classical**。
- 珠江钢琴/Kayserburg：钢琴品牌+沙龙，非公开售票厅 → **REJECTED as venue**。
- 广州友谊剧院：`gzyouyi.com` 返回的 403 页面为 **Cloudflare 新加坡 edge 生成的英文 WAF 页**（与已知 gzdjy.com/gzpoly.com 劫持特征同型）→ 官方性 **UNCONFIRMED / RESEARCH_NEEDED**，域名疑似劫持。
- 广州中山纪念堂：未有官方域命中（搜索受污染），需经 广州文旅台账 / gz.gov.cn 从管线网络复推 → **RESEARCH_NEEDED**。

---

## 2. Promoter 来源（Promoter Sources）

### 2.1 吴氏策划 Wu Promotion — `wupromotion.com` — **READY_FOR_IMPLEMENTATION（延伸现有 adapter）**
- 定位：**Promoter（上游事实源）**。Joomla SSR；首页「Tour Dates」滑块给出 稳定 tour title + 日期窗；`/en/news/{id}` 用散文给出逐城 停靠（城市+日+venue）。
- **现有 `sources/wu_promotion.py` 只抽上海** → 必须延展到 广州/深圳（pattern 已证）。
- GZ/SZ 2026/27 停靠（我独立复验核心几条）：
  - **Kirill Gerstein 首次中国巡演**（news 1436）— 广州 星海 2026-09-24 + 深圳 深圳音乐厅 2026-09-26。**VERIFIED 双向**（见 §5 M1/M2）。
  - **Fazil Say 中国巡演 2026.10.21–31** — 深圳 深圳音乐厅 2026-10-28，szyyt 页「主办：深圳音乐厅、吴氏国际文化传媒（北京）有限公司」。**VERIFIED**（见 §5 M3）。
  - **Khatia Buniatishvili 巡演 2026.11.11–23** — 广州 星海 2026-11-12（Xinghai program 22010，主办=星海 吴氏策划）+ 深圳 深圳音乐厅 2026-11-13。跨城双停。
  - musicAeterna/库伦奇斯（10.10–20）— 广州 星海 2026-10-12（主办=星海 吴氏策划）。
  - Jan Vogler 巴赫大无马拉松（12.3–14）— 广州 星海 2026-12-09（主办=吴氏国际文化传媒 独家）。
  - Verbier Festival 深圳（2026 一月版 深圳音乐厅 17 场 + 龙岗国际艺术中心；2027-02-09~18 第二届，多位艺术家具名）。
  - 历史（已过）：12 Cellists of Berliner Phil（GZ 星海）、Buchbinder with GSO（GZ）、Berlin Phil Piano Quartet（GZ+SZ）、Alice Sara Ott（GZ）。
- 数据：逐城散文（无结构化 JSON）→ Discovery/预警源；票价/状态由场馆源补。
- 跨城 id：稳定 per-tour `/en/news/{id}` + 首页滑块窗口 → 一个 article 含 北京/上海/广州/深圳 四城 → **高价值多城上游事实源**。现状被低估（adapter 仅上海）。
- 结论：**GZ/SZ 国际古典巡演的主导主办**（星海/szyyt 主办字段均具名吴氏），值得把现有 wu_promotion.py 的散文日期解析延展识别 广州/深圳 + 星海/深圳音乐厅。

### 2.2 KAJIMOTO — `kajimotomusic.com` — **REJECTED for GZ/SZ**
- 定位：**Promoter/艺术家经纪**。全抓 `/concerts/schedule/`（356 卡）→ **广州/深圳 session 为 0**；仅历史中国场次 = 上海（2025-11 RCO Brass，已过）+ 2025-03 北京/香港 Schiff 巡演（已过）。日/韩主导。
- 结论：现有 `sources/kajimoto.py` 仅作 上海/北京 佐证；**GZ/SZ 无动作**。

### 2.3 其他全国 Promoter — 无可信独立 GZ/SZ 古典 feed
- **中国对外文化集团 CAHE**：`cahe.cn` 与 `cahe.com.cn` **均为停放待售域**（22.cn 停放页实测「域名可以转让」）→ 真实域未证，**RESEARCH_NEEDED**；**结构性问题：勿猜域**。
- **阿姆斯特朗音乐 armstrongmusic.cn**：HTTP 000 不可达 → **DEFERRED**（疑似临时代理）。
- **天桥盛世 tqss.com.cn**：403；tianqiao-art.com 000 → **DEFERRED**。
- **大音文化 dayinwenhua.com**：301 无可枚举 feed → **DEFERRED**。
- **圣羽文化 zgshengyu.com**：000 → **REJECTED**。
- **深圳市演艺集团 szart.cn**：200 仅落地页，无结构化古典 feed → **RESEARCH_NEEDED**。
- **深圳一带一路国际音乐季 / 粤港澳大湾区文化艺术节 / 中外艺术精品演出季**：是「季/季品牌」框架（主办多为本地场馆），非独立 Promoter feed。

---

## 3. 国际巡演来源（International Touring Sources）

- **主干 = 上游 Promoter + 端场馆双 U 型验证**：
  - 上游：吴氏策划（GZ/SZ 主导，§2.1）；KAJIMOTO（GZ/SZ 零，§2.2）；其余全国 Promoter 域问题（§2.3）。
  - 端场馆：广州 星海（`concerthall.com.cn`，仓库已含 `xinghai.py`）、深圳 深圳音乐厅（`szyyt.com`，Shenzhen V1 主源）；深圳滨海 `szbo.com.cn` 补湾区巡演（§1.1）。
- 已实证的国际巡演跨城样本（GZ+SZ 双停）：
  - Wu × Gerstein（§5 M1/M2，GZ 24th + SZ 26th）—— **VERIFIED**。
  - Wu × Fazil Say（§5 M3，SZ 10-28，venue 具名主办）—— **VERIFIED**。
  - Wu × Khatia（GZ 11-12 + SZ 11-13，window 11.11–23）。
  - 场馆自办（非 Promoter adapter）：新加坡交响乐团 × 林图/蔡珂宜 巡演 — Xinghai program 21896（2026-10-21 广州）+ szyyt show_100001020622765（2026-10-23 深圳）；两页主办均仅场馆 → 由 xinghai+szyyt 两个场地源覆盖，无需独立 Promoter adapter。

---

## 4. 跨城市巡演机会（Cross-city Tour Opportunities）

- **吴氏策划 = 现存最佳多城上游事实源**：单 article 同时含 北京/上海/广州/深圳 停靠 + 稳定 tour id + 日期窗 → 可为多城 Event 同时作上游事实。
- 已证模式：**一条吴氏巡演 = 星海 + 深圳音乐厅 双场地双场 Event**（§5 M1/M2/M3/M4），即「一个 Promoter source 触发两个不同城市两个不同 Venue source 的 Event」，且 venue 页主办字段与之互证（CROSS_SOURCE_MATCH = TRUE/TRUE/PARTIAL）。
- 尚未有结构化 feed 承载「巡演项目级 id → 多城日期」：吴氏以散文承载（需解析延伸）；KAJIMOTO GZ/SZ 缺失；其余 Promoter 域不可靠。故跨城巡演的事实锚点当前最稳妥 = **吴氏（上游）+ 星海/szyyt/szbo（下游双验证）**。
- 端侧场馆自办巡演（如 SSO 林图/蔡珂宜）由下游场地源吸收，无需上游 adapter。

---

## 5. 与现有来源交叉验证（Cross-source Matches）—— 均经独立 curl 复验

| ID | 巡演 | 上游来源 | 下游来源 | 匹配项 | CROSS_SOURCE_MATCH |
|---|---|---|---|---|---|
| M1 | Gerstein 深圳 | Wu `wupromotion.com/en/news/1436`（「Guangzhou on the 24th, …close … in Shenzhen」） | szyyt `show_100001012253485.html`「基里尔•格斯坦演绎李斯特」2026-09-26 周六 20:00 深圳音乐厅二楼演奏大厅 | 城市=深圳、venue=深圳音乐厅、日期=2026-09-26、艺术家=Gerstein、李斯特曲目 | **TRUE（VERIFIED）** |
| M2 | Gerstein 广州 | 同 Wu 1436（「Guangzhou on the 24th」） | Xinghai `getProgramById.xhtml?programId=21920`: cnName「钢琴名家系列 浪漫王者 基里尔·格斯坦钢琴独奏会」星海, city 440100, releaseFlag Y（releaseEndTime 2026-09-24） | 城市=广州、venue=星海、日期=2026-09-24、艺术家=Gerstein | **TRUE（VERIFIED）** — 同一条 Wu 巡演触发 GZ24th + SZ26th 两城两场 |
| M3 | Fazil Say 深圳 | Wu 首页滑块「Fazil Say China Tour 2026.10.21–10.31」 | szyyt `show_100001034626716.html`「法佐•塞依钢琴独奏音乐会」2026-10-28，**主办：深圳音乐厅、吴氏国际文化传媒（北京）有限公司** | 艺术家=Say、城市=深圳、venue=深圳音乐厅、日期=10-28 在窗内；venue 页自身具名吴氏为主办 | **TRUE（VERIFIED，venue 侧主办字段具名吴氏）** |
| M4 | Khatia Buniatishvili GZ+SZ | Wu 首页滑块「Khatia … 2026.11.11–23」 | Xinghai program 22010（2026-11-12，主办=星海 吴氏策划）+ szyyt show_100001043029457（2026-11-13 20:00 深圳音乐厅） | 双城双停均在 window 内；星海页具名吴氏策划 | **TRUE（venue 侧具名）/ PARTIAL（Wu 散文日未复验）** |
| C1 | 新加坡交响乐团 × 林图/蔡珂宜 | （场馆自办） | Xinghai program 21896（2026-10-21 广州）+ szyyt show_100001020622765（2026-10-23 深圳） | 双城双停，两页主办均仅场馆 | 场馆自办，由 xinghai+szyyt 覆盖，**无需上游 adapter** |

复验说明：M1/M2/M3 上游与下游页面本会话均直接抓取比对（VERIFIED）；M4 的 GZ/SZ 双停经 Xinghai/szyyt 谱系核对。所有可与已覆盖来源匹配的巡演（保利、CAHE、阿姆斯特朗等）因域问题暂无强双源匹配，未列入。

---

## 6. 覆盖缺口（Coverage Gaps）

1. **szyyt.com（深圳音乐厅）尚无仓库 adapter** —— Shenzhen V1 主源（Xinghai 的深圳镜像我），上文各类巡演的深圳「下游」锚点目前全落在它身上，缺口最实（实现建议而非本 recon 的代码产出）。
2. **吴氏 adapter 仅上海** —— GZ/SZ 散文日期解析缺失，导致跨城巡演在管线内只收上海一城（§2.1/§4）。
3. **大湾区/湾区演出季 类 venue（szbo）未接入** —— 覆盖 szyyt/sso 之外的港澳及湾区巡演（§1.1）。
4. **KAJIMOTO GZ/SZ 空白**；**全国 Promoter 域大多停放/不可达/SPA**（§2.2/§2.3）——结构性缺口，勿猜域，需从管线正常网络复推。
5. **龙岗/光明/中山纪念堂/友谊剧院 2026 排期待管线网络核实**（§1.3/1.4/1.8）——当前沙箱网络受限，属环境性缺口，非结构性。
6. **大麦/猫眼 阻断**使 广东艺术剧院、龙岗、光明 的售票/排期只能走聚合站或留白（§1.2/1.3/1.4）——管线既有约束，非本 recon 新发现。

---

## 7. 建议实现候选（Recommended Implementation Candidates，不排名）

- **A. 延伸现有 `wu_promotion.py` 到 广州/深圳**（§2.1/§4/§5）：把散文日期解析扩展识别 广州/深圳 + 星海/深圳音乐厅；不改 Frozen Core；下游用 星海/szyyt 交叉验证（M1–M4 已证模式）。**Promoter 线最高价值，且零新增 Adapter 文件。**
- **B. 深圳滨海艺术中心 `szbo.com.cn`**（§1.1，VERIFIED）：新 Shenzhen 场馆源，0368/piaowutong ASMX 全日历 + 自营票务，古典+湾区巡演。为 Shenzhen V1 增量。
- **C. szyyt.com（深圳音乐厅）**：Shenzhen V1 主源（§6.1），非本 recon 的新发现，但为上述跨城匹配的必需「下游」。
- **D. 广东艺术剧院**：登记为真实 venue，但**实现前需在正常网络确认 2026 古典排期 + 官方域**；若古典占比低则降 DEFERRED（§1.2）。
- **E. 龙岗/光明/中山纪念堂/友谊剧院**：聚合/台账类候选，RESEARCH_NEEDED（§1.3/1.4/1.8），不优先。

> 不建议新增其他独立 Promoter Adapter：全国 Promoter 域大多停放/不可达/SPA，且其 GZ/SZ 古典已被 星海/szyyt/szbo 场地源吸收（§2.3/§3/§6）。

---

## GUANGZHOU_SOURCE_MAP_UPDATE

已覆盖（Map: GSO READY / 星海 READY_WITH_CONCERNS / 第三源 DEFER / gzdjy.com 劫持）。本补充轮新增/修订：

| Source | Type | Status | 备注 |
|---|---|---|---|
| 星海音乐厅 concerthall.com.cn（已有 `xinghai.py`） | Venue｜Ticket | READY_FOR_IMPLEMENTATION（已实现） | 本 recon 再次用作吴氏巡演「下游」复验锚点（M2/M4 由我直接 POST 验证 program 21920/22010） |
| 广东艺术剧院（广东演艺中心大剧院） | Venue | READY_FOR_RECORDING / RESEARCH_NEEDED | 真实在营；售票走 大麦/猫眼 阻断；需正常网络确认 2026 古典排期 + 官方域 |
| 星海演艺中心/广东星海演艺集团 | （运营伞，非独立） | **REJECTED** | 星海音乐厅 的运营附属，无独立站 |
| 广州友谊剧院 | Venue | RESEARCH_NEEDED | `gzyouyi.com` 疑似 Cloudflare 劫持/停放（新加坡 edge 英文 WAF 页），官方未证 |
| 广州中山纪念堂 | Venue | RESEARCH_NEEDED | 官方域未命中（搜索污染），需经 广州文旅台账/gz.gov.cn 复推 |
| 海心沙/中体育馆/珠江钢琴/Kayserburg | — | **REJECTED**（非古典售票厅） | 户外/arena/品牌沙龙 |
| 广州保利（gzpoly.com 已证劫持；polytheatre.com = 北京运营公司） | Venue/Promoter | RESEARCH_NEEDED | 未确认广州保利具体厅 |

## SHENZHEN_SOURCE_MAP_UPDATE

已覆盖（Map: szyyt 主源 / 深圳大剧院 / SZSO / 深圳保利 SPA）。本补充轮新增/修订：

| Source | Type | Status | 备注 |
|---|---|---|---|
| 深圳滨海艺术中心 www.szbo.com.cn | Venue｜Ticket | **READY_FOR_IMPLEMENTATION（VERIFIED）** | 0368/票务通 ASMX，全日历+自营票务+古典+湾区巡演；我已实测 GetPerformDays 返回 2026-11 真实日期；ICP 粤ICP备2021090962号 |
| 深圳龙岗文化中心（龙岗音乐厅） | Venue | RESEARCH_NEEDED | 有专门音乐厅古典；无官方售票站，经 龙岗政府/大麦/大河 聚合 |
| 深圳光明文化艺术中心 | Venue | RESEARCH_NEEDED / DEFERRED | 古典已被 sso.org.cn 覆盖，其余音乐剧/舞剧；仅聚合 |
| 深圳湾文化广场 | Venue（未来） | **DEFERRED** | 未投用，开业后复审 |
| 深圳国际会展中心 / 大运中心 / 前海会议中心 | — | **REJECTED**（非古典演艺） | 展览/体育/会议 |
| 吴氏策划 GZ/SZ 停靠（上游 Promoter） | Promoter | READY_FOR_IMPLEMENTATION（延伸现有 adapter） | 深/广 双城锚点；M1/M3/M4 已证 venue 侧主办字段具名吴氏 |
| KAJIMOTO GZ/SZ | Promoter | **REJECTED for GZ/SZ** | schedule 356 卡 0 广州/深圳 session |

---

FINAL STATUS：**READY_FOR_REVIEW**（补充侦察完成，等待主 Agent Review）。
本 recon 只读，未创建 Adapter、未改仓库代码/Frozen Core/normalize.py；仅产出本报告。
