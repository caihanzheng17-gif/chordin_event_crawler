# Shenzhen V1 — 来源侦察报告（SZSO + 剩余来源）

Date: 2026-09-21
Scope: 深圳交响乐团（SZSO）独立来源价值评测 + Shenzhen V1 剩余古典音乐来源侦察
方法：只读侦察；域名经 AliDNS 223.5.5.5 验证；页面均实地 curl 抓取；不猜测、只记录实证

---

## 0. 结论摘要（FINAL STATUS = READY_WITH_CONCERNS）

Shenzhen V1 建议构成三源：**深圳音乐厅 szyyt.com（主源，补票价/状态/购票）+ 深圳大剧院 szdjy.net（新增，易爬、有价+购票）+ 深圳交响乐团 sso.org.cn（补最全曲目并覆盖音乐厅外场地,已侦察 DONE）**。深圳保利为 SPA，延后。

---

## 1. 深圳交响乐团 SZSO — RECON DONE（READY_WITH_CONCERNS）

### 1.1 官方域名与权威性证明
- **官方域名：`http://www.sso.org.cn`**（SZSO = Shenzhen Symphony Orchestra，官方自用缩写 SSO）。
- 页面实证：`<title>深圳交响乐团</title>`；页脚「深圳交响乐团 Copyright © 深圳交响乐团」+ **ICP备案 粤ICP备2021157233号**（链接 beian.miit.gov.cn）；地址 深圳市罗湖区黄贝路2025号；电话 0755-25405183。
- DNS：A=202.96.164.51（广东电信深圳段），NS via dns1/dns2.hichina.com（阿里万网）——符合国内备案机构站特征。
- 独立交叉验证：搜狗搜索对同一 `.action` URL 的摘要即写「官方网站 Website : www.sso.org.cn」，联系电话 2552 8394 与 szyyt「艺术管家专线」一致。
- ⚠️ 站点**仅 HTTP 可访问**，HTTPS 返回 000/连接失败。请用 `http://` 访问。
- 其他所有猜测域名均非官方：`szso.org.cn`/`szso.com.cn`/`szsymphony.com`/`szsymphony.cn`/`shenzhenso.com`/`shenzhenso.net` = NXDOMAIN（Status 3）；`szso.cn` = 持续 SERVFAIL；`szso.net`（斯洛文尼亚童军）、`szso.org`（停放页）、`szsymphony.net`（403 停放）为无关国外站。

### 1.2 架构
- **纯 SSR Java/Struts2 CMS**，非 SPA/CSR，无 React/Vue/前端框架，无 JSON API。
- 端点（精确路径）：
  - 首页 `/szjxytIndex.action`
  - 列表 `/infolist.action?pid=305&tid=<乐季>&curPage=<N>`（分页用 curPage）
  - 详情 `/infodetail.action?id=<hex>&pid=305`
  - 静态/上传 `/pic_upload/`、`/images/`、`/css/`、`/js/jquery.min.js`、`/szjxytAdmin/upload/kindeditor/image/`（kindeditor）
- 栏目：pid305=音乐会及门票（含乐季子栏目），pid306=乐团，pid307=新闻，pid308=支持与合作，pid309/354=资料库(音乐家)，pid402=历年演出，pid312=联系我们。
- 乐季子栏目：`tid=8a7d559d99f14214019a0050aa020007`=2025-26音乐季；**`tid=8a7d559d9dfbf0f6019e3f23f124003e`=2026-27音乐季**。

### 1.3 乐季与未来场次
- 有 **2026-27音乐季「潮起·共鸣」**；`/infolist.action?pid=305` 为倒序日期日历（301 条 / 26 页）。
- 实证未来场次（标题 + 日期 + 时间）：
  - 布鲁克纳的苍穹（乐季开幕）— 2026-09-04（指挥 林大叶，深圳音乐厅）
  - 《图兰朵》首演100周年纪念音乐会 — 2026-09-17
  - 新世界的"记忆"（SZSO 2026–2027 SEASON）— 2026-10-16 周五 20:00（深圳音乐厅二楼演奏大厅）
- 音乐总监 = **林大叶**（音乐总监兼首席指挥），已在乐团页（id=208）验证。

### 1.4 事件粒度
- **一行 = 一场**（标题 + 单一日期 + 时间）；多日期演出各自单独成条，页面不做多 session 分组。

### 1.5 字段完整度（采样：新世界的记忆 2026-10-16 / 开幕场 2026-09-04）
| 字段 | 状态 | 说明 |
|---|---|---|
| event_name | CONFIRMED | 标题 + 概要 |
| date | CONFIRMED | 如「2026年10月16日 周五 20:00」 |
| time | CONFIRMED | 20:00 内嵌日期 |
| city | PARTIAL | 页面未明示，按深圳推断（页脚 深圳市罗湖区） |
| venue | CONFIRMED | 深圳音乐厅二楼演奏大厅 / Symphony Hall, Shenzhen Concert Hall |
| hall | CONFIRMED | 二楼演奏大厅 |
| ensemble | CONFIRMED | 深圳交响乐团（含合唱团/室内乐子团页） |
| conductor | CONFIRMED | 指挥 + 中英双语 + 完整艺术家简介 |
| soloists | CONFIRMED | 钢琴/大提琴等 + 乐器 + 简介 |
| program | CONFIRMED | **最丰富**：作曲家+作品+作品号+乐章，中英双语（优于 szyyt） |
| ticket_price | **ABSENT** | 采样详情页均无票价档位 |
| ticket_status | **ABSENT** | 无 |
| buy_url | PARTIAL | 仅内嵌 深圳音乐厅购票小程序 与 深交票务微信 二维码图，无直接 URL |

### 1.6 购票
- SZSO 页面只给二维码图（深圳音乐厅购票小程序 + 深交票务微信）；真实购票在**深圳音乐厅 szyyt.com**（票价 880/680/518/280/180/80，立即购票→`tickets.szyyt.com/...#/ticket/detail/<id>`），并有深交「音悦圈」会员折扣。

### 1.7 独立价值：有，值得单独做 adapter
- 节目/指挥/独奏信息最全（权威一手源，作品号级双语）；
- 场次涵盖 szyyt 没有的场地：光明文化艺术中心「美术馆里的音乐会 x 深圳交响乐团」系列 2026-08-29、《潮起山海间》等——不在 szyyt.com 上；
- 缺口：票价/状态/购票链接 SZSO 官网没有 → 需留空或按日期/标题向 szyyt 交叉补全（遵循管线不造假 source_url 的规范）。

### 1.8 风险
- 仅 HTTP（无 TLS），转发保持礼貌（26 页列表）；
- hex id 不透明（无 id-walk），需按分页列表枚举而非猜 id；
- 部分正文为纯图（购票指南/乐季横幅）需小心解析；日期文本形如「YYYY年M月D日 周X HH:MM」。

---

## 2. Shenzhen V1 剩余来源（本次新增侦察）

### 2.1 深圳音乐厅 szyyt.com — 主源（当前仓库无 adapter，需实现）
- 官方：`<title>深圳音乐厅>`，vancher CMS（华为云 124.71.77.170）。
- 已是 SZSO 乐季票价/购票的唯一归属：票价 880/680/518/280/180/80，立即购票→`tickets.szyyt.com/szconcerthall/index.html#/ticket/detail/<id>` + 小程序。
- 架构：SSR（`/performance/show_*.html`、`/vancheerfile/`）；购票为 SPA 子域 `tickets.szyyt.com`。

### 2.2 深圳大剧院 szdjy.net — 新增，READY_FOR_IMPLEMENTATION（价值最高）
- 官方：`<title>深圳大剧院`，**ICP备15022260号**，腾讯云（111.230.87.17）。`szdjy.com`（hugedomains 停放）、`szdjy.com.cn`（404）非官方。
- 架构：**PHP phpcms SSR**，易爬——列表 `index.php?m=content&c=index&a=lists&catid=236`（乐团演出/驻场爱乐乐团）、`catid=10`（演出信息/艺术季）、详情 `...a=show&catid=10&id=<n>`；购票 SPA `ticket.szdjy.net`。
- 未来场次（标题 + 日期 + 价格）实证：
  - 爱乐乐团中秋音乐会 — 2026-09-25 15:00，120/80元
  - 爱乐乐团十五周年音乐会 — 2026-10-30，100/50元
  - 爱乐乐团2026音乐会「维也纳之声」 — 2026-11-13，100/50元
  - 爱乐乐团2026音乐会「维也纳之声」 — 2026-12-11，100/50元
- 字段：date/time/venue（深圳大剧院音乐厅）/指挥/演奏家/票价/buy(ticket.szdjy.net) 均存在——**比 SZSO 更全（有票价 + 购票链接）**。
- 注意：综合剧院（也有粤剧/舞剧），古典子集 = 爱乐乐团/音乐会栏目。

### 2.3 深圳保利剧院 polytheatresz.polyt.cn — RESEARCH_NEEDED（SPA）
- 官方：`polytheatresz.polyt.cn`（保利剧院管理 polyt.cn 网络子域；搜狗「深圳保利剧院官网」首条）。
- 架构：**CSR SPA**（thpc-web 包，页面提示需启用 JS），需 JS 拆包定位 XHR 接口（与 xinghai/NCPA 同类 SPA）。综合商业剧院，非纯古典。

---

## 3. 建议与独立价值
1. **szyyt.com（深圳音乐厅）**——Shenzhen V1 主源（提供 SZSO 乐季全套票价/状态/购票）。
2. **szdjy.net（深圳大剧院）**——其次：易爬、有驻场爱乐乐团 + 有票价 + 有购票。
3. **sso.org.cn（SZSO）**——补最全曲目 + 非音乐厅场地（已 DONE，READY_WITH_CONCERNS）。
4. **polytheatresz.polyt.cn（深圳保利）**——延后 / 需 JS 拆包。

**独立价值结论**：SZSO 虽驻场深圳音乐厅，但未被其完全吸收——提供作品号级曲目、艺术家详情，并覆盖 深圳音乐厅 之外的场地。深圳大剧院是独立、易解析的古典补充。

## 4. FINAL STATUS：READY_WITH_CONCERNS
一句话证据：szyyt + 深圳大剧院 + SZSO 三源均可实现（SZSO 已侦察为 READY_WITH_CONCERNS，缺口仅票价/状态/购票需向 szyyt 补全），深圳保利为 SPA 需进一步拆包定位接口。
