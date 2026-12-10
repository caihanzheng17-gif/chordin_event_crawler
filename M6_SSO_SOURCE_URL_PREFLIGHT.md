# M6 — SSO 官方来源链接可行性预检（Official Source URL Feasibility Preflight）

- 日期：2026-11-25
- 性质：**只读预检 + 极低频官方域名公开探测**。未修改任何代码/测试/配置/数据/Adapter/Event Schema/Frozen Core/质量规则/推荐规则/测试；未发布、未改 current pointer；未请求任何 1125 接口；对官方域名的探测为少量单次公开 GET（非 API、非购票后端、非登录取号）；未绕过登录/验证码/访问控制/反爬/签名/Token；未购票/下单；临时探测文件已清理；未遗留任何文件残留。
- **结论（判定先行）：`DEFER`** —— **不存在可接受的官方来源链接**。SSO 官网是纯客户端渲染的 Vue SPA：唯一可直达的官方 HTML 是 1495B 的空壳页（仅渲染首页），其全部客户端路由（含 CONCERTS 栏目页与节目详情页）在直接请求时均被 nginx 返回 **404 Not Found**，无法作为可被用户跳转、又满足 V1.2 反伪造规则的 `source_url`。**结论是 DEFER，不拼接任何 URL。**详见 §6。

---

## 0. 结论提要（判定先行）

| 问题 | 判定 |
|---|---|
| 是否存在有效的**逐场详情链接**（用户可直接打开该场演出页）？ | **否** — 官方站点没有服务端渲染的逐场详情页；详情是客户端路由（`/pc/musicale-detail`），直接请求返回 **404**，且需 JS 执行 + 未知查询参数（`programKey`/`sessionKey`，非我们持有的 `programId`）才能渲染 |
| 是否存在**可接受的栏目级链接**（用户可进入官方演出列表）？ | **否** — CONCERTS 栏目路由 `/pc/musicale` 直接请求同样返回 **404**（nginx 无 history-mode 回退），不像 NCPA 的 `/ycgp_220/` 那样可达成 200 直达 |
| 能否通过 **programId** 稳定关联到官方页面？ | **否** — 无服务端页面可关联；客户端详情路由需要的参数是 `programKey`/`sessionKey`，且该路由本身不可直达（404），关联无落地目标 |
| URL 实际访问验证结果 | 官方域实测：`/`、`/symphonypc/index.html` → **200**（1495B SPA 壳，零服务端内容）；`/pc`、`/pc/musicale`、`/pc/musicale-detail`、`/symphonypc/pc*` 全部 **404**（nginx）；`/shstatic/` **403**（静态资源目录） |
| 最终结论 | **DEFER** — 无官方入口可验证；**不为完成任务拼接 URL**（含不把 API 地址、SPA 壳指向具体演出、猜测的详情 URL 冒充 source_url） |

---

## 1. 检查范围与方法

按任务 1–5 项逐一：

1. **官方演出日历/列表/节目详情页面** → 实测官方域公开路径（§2）。
2. **Discovery / Detail API 是否含可稳定关联的官方页面地址** → 检查冻结 `sources/sso.py` 字段来源 + 前端路由（§3）。
3. **是否存在公开可访问的栏目级入口** → 实测 `/pc/musicale`（CONCERTS 栏目）等（§2）。
4. **能否通过现有 programId 建立可靠映射** → 检查前端路由参数契约（§3/§4）。
5. **若只能提供栏目级链接，能否让用户进入官方演出列表并定位具体演出** → 实测栏目路由可直达性（§2）+ 结论（§6）。

验证要求遵守：只验证官方域名（`www.shsymphony.cn`）；必要时低频访问；记录实际 HTTP 状态与页面特征；**不**将 API 地址/猜测 URL/购票后端地址冒充 source_url；**不**伪造逐场 URL；不修改任何文件。

---

## 2. 官方域名实际访问验证（本轮实测，低频单次公开 GET）

| # | 官方 URL 路径 | HTTP | 内容/特征 | 判定 |
|---|---|---|---|---|
| 1 | `/` | **200** | 1495B SPA 壳（`<div id="app"></div>` + JS bundles），零服务端内容 | 唯一可直达的官方 HTML |
| 2 | `/symphonypc/index.html` | **200** | 同上（同一 1495B 壳） | 同上 |
| 3 | `/symphonypc/` | **403**（nginx） | — | 目录不可列表 |
| 4 | `/pc` | **404**（nginx） | — | SPA 客户端路由无服务端回退 |
| 5 | `/pc/musicale`（CONCERTS 栏目） | **404**（nginx） | — | **栏目级链接不可直达** |
| 6 | `/pc/musicale-detail`（节目详情） | **404**（nginx） | — | **逐场详情不可直达** |
| 7 | `/symphonypc/pc`、`/symphonypc/musicale`、`/symphonypc/pc/musicale` | **404**（nginx） | — | 加前缀亦不可达 |
| 8 | `/shstatic/`、`/shstatic/pc/` | **403**（nginx） | 静态资源目录 | 仅字体/资源，非演出列表 |

> 另：前端主包 `app.1bc4bbc3.js`（180,805 B，与 B2 报告同一版本）离线检索路由器定义，确认上述路径确为客户端路由（`musicale`/`musicale-detail`/`sitesearch`/`news-detail/:type/:id` 等），但**服务端对它们一律 404**（无 history-mode fallback 到 index.html）。

---

## 3. 官方 SPA 路由结构与参数契约（前端包只读分析）

官方前端 `symphonypc/static/js/app.1bc4bbc3.js`（Vue Router，HTML5 history 模式，**无 hash 路由**）的路由表要点：

- 根路由 `/` → `redirect:"/pc"`；`/pc` 为 PC 分支父路由。
- **CONCERTS 栏目**：`path:"musicale"`（全路径 `/pc/musicale`）→ 音乐季演出列表页。
- **节目详情**：`path:"musicale-detail"`（全路径 `/pc/musicale-detail`）→ 逐节目详情页。
- 其它：`sitesearch`、`news-detail/:type/:id`、`about-detail`、`presale`（预售，`auth:!1` 但属购票流程）等。

重点：**详情/栏目的节目定位不是 `programId`**。代码中出现的查询参数键为 **`programKey`** 与 **`sessionKey`**（`.query.programKey` / `.query.sessionKey`），而非我们 adapter 持有的 `programId`。即：

- 即使要构造一个逐场详情 URL，所需 ID 语义（programKey/sessionKey）与现有数据（programId）**不一致**，映射未经验证。
- 且该路由直接请求已实测 **404**（§2），即便参数正确，用户点开后拿到的是 nginx 404 而非演出页——不是可用跳转。

结论：**无「programId → 官方页面」的稳定映射**，因为根本没有可请求返回演出内容的官方页面。

---

## 4. source_url 三种候选的判定（对照 V1.2 反伪造规则）

规则（既有立场，V1.2 Source Trust & Provenance / M5-S1 可行动字段设计）：`source_url` 必须是**真实、可达、诚实**的链接；**不得**将 API 请求地址、猜测的详情 URL、购票后端地址冒充 source_url；**不得**伪造逐场 URL。

| 候选 | 描述 | 判定 | 理由 |
|---|---|---|---|
| A. 逐场详情页 | `/pc/musicale-detail?…` | **否（排除）** | ①直接请求 404；②需 JS 执行，服务端零内容；③参数契约（programKey/sessionKey）与持有数据（programId）不一致、未验证 → 属「猜测详情 URL」，违反反伪造 |
| B. 栏目级入口 | `/pc/musicale`（CONCERTS） | **否（排除）** | 直接请求 **404**（非 200），用户点击即 404，不是可达栏目页；与 NCPA `/ycgp_220/`（200 可达列栏目）形成对照 |
| C. SPA 壳本身 | `/`、`/symphonypc/index.html` | **否（排除）** | 仅渲染首页，不指向任何演出；对一个具体 Event 填它是无意义的、非定位性链接，不可接受 |

> 注：`/pc/musicale-detail`、`/pc/musicale` 是**客户端路由**，只能在浏览器从 `/` 进入后、由应用内 JS 导航渲染；它们**不是**可直接被 HTTP 请求返回内容的 URL（服务端 404），因此既非服务端页面、也不能作为可验证的跳转链接。

---

## 5. 对既有 0/77 现状的印证

- 冻结 `sources/sso.py` 中 `source_url` 恒 `""`（`build_events` 两处 `source_url=""`，`sso.py:270,289`），且真正的 `source_url` 在 SSO 路径上**从不被写入**（无任何页面 URL 源）。
- B3 报告已如实记录 `source_url | 0/77 | 源端策略置空（既有已知，非伪造）`。
- 本轮预检从官网侧**正向确认了这个"空"是结构性的、不可避免的**：官网没有可直连的官方演出页，故不存在可填入的诚实 URL，`0/77` 是如实状态而非缺陷、更不是可通过"放宽质量规则"来抹掉的。

---

## 6. 最终结论与后续建议

### 6.1 结论：`DEFER`

**SSO 官方来源链接不可行。** 具体：

1. **不存在有效的逐场详情链接**：无服务端渲染详情页；客户端详情路由直接请求 404，且参数契约与现有 programId 不一致（含"猜测"性质，违反反伪造规则）。
2. **不存在可接受的栏目级链接**：CONCERTS 栏目路由 `/pc/musicale` 直接请求同样 404，无法让用户进入官方演出列表（对照 NCPA 栏目级 200 的可行方案，SSO 无此等价物）。
3. **无法通过 programId 稳定关联**：因无任何可请求返回演出内容的官方页面可作为映射目标。
4. **URL 实测**：`.cn` 主页/壳 200（但无内容），全部客户端路由 404，静态目录 403。

因此当前 SSO 的 `source_url` 只能继续**如实置空**。**不为完成任务拼接 URL** — 尤其不把 API 地址、SPA 壳当作逐场链接、不猜详情 URL、不用购票后端地址冒充。

### 6.2 后续建议（仅建议，不实施）

1. **维持 `source_url` 置空 / 0/77 现状**，不伪造、不降级质量规则；B3 已达成的 VERIFIED 判级与推荐不受影响（source_url 不在 `validate` 六字段/推荐门槛中）。
2. **用户跳转缺口独立立项**（产品/工程）：若未来确需 SSO 逐场落地跳转，方向是官方侧若能提供可直连的服务端页面（如历史模式回退、或官方向外部提供的演出页），再重做本预检；当前无此页面。
3. **重复历史对照**：NCPA 曾以「栏目级 200 链接替换 404 死链」降低伤害（`M6_NCPA_SOURCE_URL_FIX_PUBLISH_REPORT`），但 SSO 连栏目级都不可直连，无法复用该方案。

---

## 附：遵从性声明

- ✅ 只读预检；**仅新增本报告一个文件**，未修改代码/测试/配置/数据/Adapter/Schema/Frozen/质量规则/推荐规则。
- ✅ 未发布、未改 current pointer。
- ✅ 官方域探测为**低频单次公开 GET**（主页壳 2 次 + 客户端路由/pc、/pc/musicale、/pc/musicale-detail 及 `/symphonypc/` 前缀 + 静态目录），未触发任何 1125、未用 API、未碰购票后端。
- ✅ 未绕过登录/验证码/访问控制/反爬/签名/Token；未购票下单。
- ✅ 临时探测文件（`_m6_sso_url_probe_app.js`）已清理，无残留。
- ✅ 不伪造 URL、不猜详情 URL、不把 API/壳/后端地址冒充 source_url；结论为 `DEFER`，不强行凑链接。

**DEFER。已完成并停止，等待独立审查。**
