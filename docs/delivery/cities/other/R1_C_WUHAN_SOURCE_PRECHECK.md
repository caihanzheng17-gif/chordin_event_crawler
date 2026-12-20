# R1-C 武汉第一方来源确认 — 只读预检与接入方案设计

Date: 2026-12-09
性质：**只读调查与方案设计，不实施 Adapter**。边界遵守：不修改 CITY_TZ / 城市归一表 / Wu 白名单；不运行正式采集/重建/发布；不改正式数据、current_run、Frozen Core、M4 或 schema；不逆向破解鉴权；不伪造场次/票态；不提交 Git / push / Notion；不扩大到天津、香港或其他城市。交付后由 owner 决定是否进入武汉 Adapter 实施。

---

## 0. 结论（先看这里）

1. **武汉唯一高价值第一方来源 = 琴台双场馆（Poly）**，但**当前无法提供可枚举的逐场演出饲料**：`/platform-backend/good/search-products` 与 `search-category-count` 均被**渠道鉴权门禁（code 1038 "未查询到分销渠道"）**挡住——这是**发现层本质阻塞**（不是"单次 venue 显示问题"），按任务"不逆向破解鉴权"，**无法在只读/非逆向前提下取得逐场演出与开演时间**。
2. **武汉爱乐乐团（whpo.cn / whpo.com.cn）不可达（HTTP 000）**，官方域未证实；其逐场演出实际经琴台/保利平台 → 不构成独立第一方源。
3. **武汉音乐学院（whcm.edu.cn）教育属性、商业值低**，不构成可售古典源。
4. **无公开静态爬取面**：无 sitemap/robots；SPA 购票挂阿里云/qcloud 滑块；CMS/calendar/coupon 端点虽 `code:200` 但**不含未来演出排期数据**。
5. **推荐读路径未通**：武汉不在 `CITY_TZ`（R1 仅加南京）→ 即使将来接入，需 owner 扩展 `CITY_TZ`+`_CITY_CANONICAL`。
6. **推荐状态**：当前**所有武汉候选均无法产出正式推荐**；阻塞根因 = 逐场演出数据需渠道鉴权（禁止逆向）。
7. **交付建议**：琴台标 **READY_WITH_CONCERNS（数据层可用但逐场需鉴权逆向，阻塞）**；爱乐 **RESEARCH_NEEDED**；武音 **REJECTED（教育/低值）**。**当前不建议实施武汉 Adapter**——在非逆向前提下无逐场数据可采，建了也无法产出真实事件（与 R1-B njsjy 情形类似但更彻底：连项目级公开列表都无法枚举）。

---

## 1. 调查范围与读入文档

- 已读：`R1_A_NANJING_WUHAN_PRECHECK.md`、`SOURCE_TRUST_MATRIX.md`、`SOURCE_PORTFOLIO_AND_DEFER_AUDIT.md` §2.5、`NEXT_REGIONS_DOMESTIC_CITY_RESERVE_MAP.md` §3.4（武汉）。
- 已做：对琴台双场馆与武汉爱乐做**只读低频真实探测**（GET/POST 公开端点 + 公开 JS 静态读取），未逆向任何鉴权/签名。

---

## 2. 琴台音乐厅 / 琴台大剧院（Poly，主源）— 逐项评估

### 2.1 官方身份及域名证据
- `qtconcerthall.polyt.cn`（音乐厅）、`whqtdjy.polyt.cn`（大剧院）：均 HTTP 200 可达，Vue SPA 壳（title 空、加载 `res.polyt.cn/thpc-web/js/app.e0613ec1.js` + Aliyun/qcloud captcha）。域=武汉琴台大剧院管理有限公司（保利 51%+天河影业 49%，盘点已证）→ **官方身份 VERIFIED**（域证实 + SPA 结构符合官方保利场馆模板）。
- 旧域 `qintai.com.cn` 已死（盘点结论，未复测）。

### 2.2 公开接口边界（**核心实测**）
后端 `/platform-backend` 真实可达，返回标准化信封 `{"code","data","errors","state","success"}`：

| 端点 | 方法 | 实测结果 | 结论 |
|---|---|---|---|
| `/good/search-products`（主演出搜索） | POST | `code:1038 "未查询到分销渠道"` | **渠道鉴权门禁**（两场馆同） |
| `/good/search-category-count` | POST | `code:1038` | 同门禁 |
| `/good/query-products` | POST | `code:200, data:null`（空参） | 开放但需渠道作用域参数才有数据 |
| `/good/getCalendar` | POST | `code:200, data:[]`（带日期也空） | 开放但**无日历演出数据** |
| `/good/bill-board` / `/theater-activity-coupons` | POST | `code:200`（优惠券等，非演出） | 非演出内容 |
| `/good/recommends` / `/good/channels` | GET | `method not supported` | 需其他方法/参数 |
| CMS 内容端点（banners/article/document/theater-logo） | — | 路由后 404 或需场馆上下文头 | 无逐场排期 |
| 站点 sitemap.xml / robots.txt | GET | 404 | **无静态爬取面** |

**关键判定**：演出发现/逐场/票价/票态全挂于渠道鉴权门禁（`headers:E()`/channel+venue 作用域，盘点 §3.4 已证）。该参数由运行时静态配置注入、不内联于公开 JS bundle（我在 `app.e0613ec1.js` 仅见 `/cms/*`、`/good/*`、`/dictionary/*`、`/member/*` 路径清单，无渠道密钥）。**→ 在"不逆向破解鉴权"前提下，无法取得逐场演出、开演时间、票价、票态。** 渠道鉴权问题 = 发现层本质阻塞（非"单次 venue 显示"）。

### 2.3 真实未来古典演出样本 / 能否枚举具体场次 / 开演时间
- 通过公开/非逆向渠道：**无法枚举具体场次**，无开演时间。真实未来供给（2026-2027 武汉爱乐乐季开季 09-12、琴台音乐节等）来自盘点文档的二手证据，**非本预检可编程取证的逐场数据**。
- 无滑块滑块场景改用 API 层即可的乐观判断——实测 API 层同样被 1038 门禁挡住，**不成立**。

### 2.4 字段完整度 / 独立增量 / 推荐状态
- 字段（若鉴权解除后）：Poly API 全字段（日期/时间/厅/票价/售态），但当前不可取。
- 独立增量：对 Chordins 为真实净增量（武汉零地区源）；但**增量不可兑现**（数据被门禁）。
- 推荐状态：**阻塞**——即便 CITY_TZ 加武汉，源侧无逐场数据 → 建 Adapter 也产 0 事件/无法 VERIFIED。阻塞根因 = 渠道鉴权（禁止逆向）。

---

## 3. 其他武汉候选 — 逐项评估

| 来源 | 官方域证据 | 未来古典样本 | 可枚举场次 | 开演时间 | 字段 | 接口边界 | 独立增量 | 推荐状态 | 阻塞 |
|---|---|---|---|---|---|---|---|---|---|
| **武汉爱乐乐团** | `whpo.cn`/`.com.cn` 均 HTTP 000（**不可达 ≠ 域名不存在**）；真实职业团存在但官方域未证实 | 经武汉/琴台来源见（二手）；本预检不可编程取证 | 否（无独立逐场站） | 否 | 未知 | 被 WAF/geo 拦（UNVERIFIED） | 无（演出经琴台/保利） | 阻塞/不可用 | 官方域不可达；数据经琴台（同样门禁） |
| **武汉音乐学院** | `whcm.edu.cn` VERIFIED | 学生/教学演出，商业值低 | 部分（非商业） | 部分 | 弱 | 教育 | 低（教学属性非可售古典） | 不适用（教育） | 教育/商业分离（前例：浙音） |
| **琴台大剧院** | `whqtdjy.polyt.cn` VERIFIED | 与音乐厅同源 | 否（同 1038 门禁） | 否 | — | 同渠道门禁 | 与音乐厅合并计 | 阻塞 | 同琴台门禁 |

> 补充候选（盘点 DROP / 低值，不单列）：武汉文旅/审批（行政=候选非 Event 源）、武汉演艺集团（歌舞杂项）、大麦/猫眼（票务聚合，H5/x5sec 反爬，非第一方）。

---

## 4. 候选分类（交付建议）

| 候选 | 分类 | 理由 |
|---|---|---|
| **琴台音乐厅 + 大剧院（Poly，主源）** | **READY_WITH_CONCERNS** | 官方身份 VERIFIED、数据层真实可达、Poly API 全字段潜力；**但逐场演出/开演时间/票价/票态全被渠道鉴权门禁（1038）挡住**，非逆向前提下无逐场数据可采。 |
| **武汉爱乐乐团** | **RESEARCH_NEEDED** | 真实职业团、乐季真实，但官方域不可达（HTTP 000 未证），不构成可编程独立源；其演出经琴台/保利平台。 |
| **武汉音乐学院** | **REJECTED（教育/低值）** | 教育属性、学生/教学演出为主、非稳定商业售票源（与浙音前例一致）。 |
| 武汉文旅/演艺集团/大麦/猫眼 | REJECTED / DEFER | 行政=候选非 Event 源 / 歌舞杂项 / 票务聚合反爬非第一方。 |

### 4.1 推荐的第一来源与备选
- **第一来源（推荐）**：琴台双场馆（Poly 一适配器）。
- **备选**：武汉爱乐（若官方域公网侧证实 + 经琴台数据源可接）。

### 4.2 最小 Adapter 实施范围（仅当 owner 决策允许时才会后续实施；本预检不实施）
> 当前**不宜实施**。以下仅为"若鉴权解除/产品立项逆向"时的最小范围记录，**不是本轮承诺**：
- 单文件 `sources/whqt.py`：确权后 POST `/good/search-products`（带渠道+venue 作用域参数）→ 逐场 JSON → `build_event(city="武汉")`；复用未改 frozen 构建块；ticket_status 由 Poly API 真实售态映射（有则真，无则 UNKNOWN）。
- `scripts/run_whqt.py`：offline/--real 两态 + audit_log + sqlite_store。
- 前置还须 owner 扩 `CITY_TZ += {"武汉":"Asia/Shanghai"}` + `_CITY_CANONICAL += {"武汉市":"武汉"}`。
- **硬性前提未满足前不推进**：①渠道鉴权一次性逆向获 owner 明确授权（超出本任务"不逆向"边界）；②CITY_TZ/归一 owner 扩展。

---

## 5. 边界遵守确认
- [x] 未修改 CITY_TZ / 城市归一表 / Wu 白名单（实测确认武汉不在 CITY_TZ，仅南京在）。
- [x] 未运行正式采集/重建/发布；未改正式数据、current_run（仍 `20261209-024558-808520`）、Frozen Core、M4 或 schema。
- [x] **未逆向破解渠道鉴权**；仅做低频只读 GET/POST 公开端点探测 + 公开 JS 静态读取（app.js 为公开托管资源）。
- [x] 未伪造场次/票态；未扩展天津/香港/其他城市。
- [x] 未提交 Git / push / Notion；未实施 Adapter。

---

## 6. 交付物与 next
- 本报告：`R1_C_WUHAN_SOURCE_PRECHECK.md`。
- **待 owner 决策**：
  1. 是否明确授权对 Poly 渠道鉴权（`headers:E()` 渠道/venue 作用域参数）做一次性逆向（以换取逐场演出数据）——此为武汉源落地的**唯一硬前提**；
  2. 是否扩 `CITY_TZ` 含武汉（推荐读路径前置）；
  3. 是否先保留武汉为 OBSERVE/DEFER（本报告建议在无授权逆向前提下**暂缓实施**，避免共建 0 增量源）。
- 在 owner 决策前，武汉维持 **READY_WITH_CONCERNS / 暂缓**，不进入 Adapter 实施。

---

## 7. 后续进展（M7-WH-R 2026-12-20 修正）

> 历史正文结论保留不改写；以下为 M7-WH-R 复核后的**判定修正**。完整过程见
> `M7_WUHAN_QINTAI_REASSESSMENT_20261220.md`。

**§2.2 "渠道鉴权门禁（code 1038）"判定需修正**。复测确认：`code 1038` 真实存在（空 POST 仍返），
但**根因是缺少必需 HTTP header ``Channel``**，而非"需逆向的渠道鉴权"。官方公开 JS bundle
`app.e0613ec1.js` **明文内联** `Channel:"theatre_pc"`（非签名非加密）。带上
`Channel: theatre_pc` + `Flagship-Store: true` + `City-Code: 420100` 后：

- `search-category-count` → `code 200`；`search-products` → `code 200`；
- 且**历史未测**的 `floor-bill-board` 直接返回武汉琴台真实在售榜单；
- 详情 `good/shows/{productId}` → `showTime` 给**完整日期+开演钟点**（如 `2026.12.26 星期六 19:30`）。

→ 武汉琴台与无锡保利 wxdjy 为同一 `platform-backend` 体系，逐场演出数据**可在非逆向前提下真实取得**。
本报告原"发现层本质阻塞 / 需渠道逆向 / READY_WITH_CONCERNS"结论**应修正为 READY**。
`M7-WH-R` 已实现 `sources/whqt.py`（复用 wxdjy 契约）并真实隔离验证（17 场逐场 / 隔离 M4 +2 INCLUDED
零回归，未切指针未发布）。前置 `CITY_TZ["武汉"]` / `_CITY_CANONICAL["武汉市"]` 本轮已加（最小修改+测试）。
