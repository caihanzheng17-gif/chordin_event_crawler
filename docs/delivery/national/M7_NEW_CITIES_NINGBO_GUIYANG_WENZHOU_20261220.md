# M7 阶段 4：宁波、贵阳、温州新城市来源调查（只读）

- **Date**: 2026-12-20（北京时间）
- **性质**: 只读调查；未写/改代码、未建 Adapter、未正式发布（新城市实现不在本次授权内）
- **方法**: 真实 curl 抓取（2026-12-20 本会话）；证据存 `_phase4_cities/evidence/`（45 个 .html/.json，git 未跟踪）
- **结论排序**: **温州 `READY_FOR_ADAPTER` ≫ 宁波 `DEFER` = 贵阳 `DEFER`**

> 环境边界：本环境对大量 .cn 官方站被 WAF/JS 挑战/暂停/连接重置；WebSearch/WebFetch 被阻。所有结论以 curl 直抓实测为准，未验证域如实标记不臆断。

---

## 一、温州 — `READY_FOR_ADAPTER`（本轮唯一可据实推荐）

| 维度 | 结论 |
|---|---|
| 真实古典供给 | 有（温州大剧院 Season 制，循环国际巡演新年档） |
| 核心剧院 | **温州大剧院（保利运营）** |
| 主要官方来源 | `wzdjy.polyt.cn/platform-backend`（与已上线 wxdjy/whqt/cqdjy 同构，City-Code **330300**） |
| 未来真实场次 | ~17 逐场（2026-12-28..2027-02） |
| CLASSICAL 候选 | ~3-4（格鲁吉亚国家爱乐 01-02、维也纳皇家交响 12-28、肖邦全集I 01-15、奥斯卡金曲 01-16——**仅记录候选，须冻结 classify 裁决，不自标**） |
| 逐场发现能力 | **是**：`GET /good/floor-bill-board`（Channel:theatre_pc + City-Code:330300 → 12 个 cityName=温州 产品）+ `GET /good/shows/{pid}` 逐场 `showTime=2027.01.02 星期六 19:30`（含墙钟开演钟点） |
| 独立增量 | **全新城市净增量**（当前生产 27 源零温州条目，接入零回归） |
| Adapter 建设/维护成本 | 低（同构 wxdjy 产线，可直接复用蓝图） |
| 前置（owner 决策） | `CITY_TZ["温州"]=Asia/Shanghai` + `_CITY_CANONICAL["温州市"]="温州"`（否则恒 NEEDS_REVIEW） |
| 注意事项 | source_url=`wzdjy.polyt.cn/#/detail?productId={id}`；**按 cityName=温州 过滤**（榜单夹带杭州/宁波）；showStatusName「售票中」与 stopSale=True 矛盾 → 遵循 wxdjy 纪律：**ticket_status 一律 UNKNOWN**；不自标 CLASSICAL |
| ⚠️ 授权 | **新城市 Adapter 实现与正式发布不在本次授权内，须 owner 另授权** |

**下一步（推荐）**：owner 授权前置配置 + 实现 `sources/wzdjy.py`（按 wxdjy 蓝图）→ 隔离 M4 验证窗内 CLASSICAL 候选后再决定正式发布。

## 二、宁波 — `DEFER`

| 维度 | 结论 |
|---|---|
| 核心剧院 | 宁波大剧院（WAF 全 000）、宁波文化广场大剧院（无官方域） |
| 宁波交响乐团 `nbso.org.cn` | HTTP 200 但正文「站点已暂停」；其余域 NXDOMAIN/无关 |
| 宁波文旅局 `wglyj.ningbo.gov.cn` | 门户可达，但无营业性演出审批逐场栏目 |
| 真实古典供给 | 存在（有古典传统）但无任何可采集官方逐场源 |
| 独立增量 | 无 |
| 建议 | **DEFER**。重启条件：nbdjy CDN 撤墙/出 API、nbso.org.cn 恢复、或文化广场大剧院出现可达官方 outlet；可保留吴氏线索层被动观察 |

## 三、贵阳 — `DEFER`

| 维度 | 结论 |
|---|---|
| 贵阳交响 GYSO | **无功能性官网**（gyso.cn 404/503、gyso.net/com 停放页），唯一主渠道=微信公众号（无法结构化抓逐场） |
| 贵阳大剧院 | 无可达后端（已避坑：gzdjy 系=广州大剧院，与贵阳无关） |
| 贵州文化演艺/省歌舞剧院 | 全 000 或非目标 |
| 贵阳文旅审批 | 贵阳市/贵州省文旅厅门户可达，但无逐场演出审批公示 |
| 建议 | **DEFER**。重启条件：GYSO/贵阳大剧院出现可逐场官源；或产品同意立项「大麦/猫眼按城查询」泛用票务 DISCOVERY（非贵阳专属，须单独评估，仅可选观察） |

## 四、三城综合排序与下一步

**排序：温州 ≫ 宁波 = 贵阳**（后两者 DEFER，无实质差异，都不入近期接入）。
唯一满足 READY 前提（官方逐场源 + 详情页 + 开演钟点 + 可达）的只有温州；贵阳/宁波因官方逐场源缺失/不可达而诚实 DEFER，**不为「三城都有 Adapter」而降低门槛**。

**下一步**：
1. **温州**：owner 授权前置配置 + 实现 wzdjy → 隔离验证（推荐优先）。
2. **贵阳/宁波**：维持 DEFER，达到各自重启条件时复评。
3. **横向小观察**：保利 `platform-backend` 是多城混合 feed（温州榜单夹带杭州/宁波），未来某城出现可达 Poly 子域可低成本复用（宁波当前无可达 Poly 子域）。

## 五、合规

只读调查：未改仓库任何代码/文档/正式数据/环境；未 push；仅新建 git 未跟踪的 `_phase4_cities/evidence/`。三城均需 owner 决策 CITY_TZ/归一扩展方可进入推荐读路径。
