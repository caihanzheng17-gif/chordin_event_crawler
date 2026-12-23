# M7-NCW 收尾批次 D — 宁波完整重调查报告（DEFER 维持，证据比上轮更强）

- **Date**: 2026-12-20（北京时间）
- **任务**: M7 收尾批次 **工作线 D** —— 宁波完整重调查（上轮 DEFER 必须重新审视，不局限于先前域名）
- **性质**: **只读侦察**（不实现 adapter、不改代码、不建正式数据、不碰指针）
- **最终状态**: **DEFER（维持）** —— 本轮系统性扩大搜索面后仍无可用逐场数据源，且新增决定性证据（保利后端不覆盖宁波大剧院）

---

## 〇、一句话结论

**宁波仍无可接入的结构化逐场演出来源 → DEFER（维持）。** 上轮三大理由（nbdjy WAF 000、nbso 暂停、文化广场大剧院无官方域）本轮**全部复验仍成立**，并新增决定性结论：**保利 platform-backend（解锁温州/无锡/武汉/重庆的同构体系）明确不覆盖宁波大剧院**——控制组 `wzdjy.polyt.cn` 200 通而宁波各 subdomain 全 404，证明请求格式有效、是**结构性缺失**而非临时网络问题。

## 一、授权与边界

Owner（收尾批次授权）授权只读调查。本工作线为只读侦察——不实现 adapter、不建正式数据、不碰 M4/指针、不改 Frozen/全局规则。上一轮宁波 DEFER，本轮**扩大搜索面**：覆盖保利统一后端 + 市/省两级文旅 + 四家票务平台 + 全部宁波场馆域。

## 二、候选出口与真实触达证据（每项真实抓取，证据落盘 `_phase4_cities/evidence_20261220/ningbo/`）

| # | 出口 | 状态 | 真实证据 |
|---|---|---|---|
| 1 | **保利 platform-backend**（wzdjy/wxdjy/whqt/cqdjy 同构） | **BLOCKED（决定性）** | 控制组 `https://wzdjy.polyt.cn/platform-backend/good/floor-bill-board`（Channel:theatre_pc + City-Code:330300）→ **HTTP 200**，19076 字节真实 JSON（10 温州大剧院产品）；宁波探测 `nbdjy/nbso/nbwht/nbyyt.polyt.cn` 全 `/platform-backend/good/floor-bill-board` → **nginx 404**（City-Code 330200/330201 均试）→ **宁波大剧院确凿不在保利/聚橙统一后端** |
| 2 | 宁波大剧院 nbdjy.com | BLOCKED（维持） | `https://` → 521（Phishing/托管）；`www.` 3 次 → timeout 000；nbdjy.com.cn/cn → DNS 不解析 |
| 3 | 宁波交响乐团 nbso.org.cn | BLOCKED（维持） | 200 但「站点已暂停」横幅（`ningbo_nbso_*html` 确认） |
| 4 | 宁波市文旅局 wglyj.ningbo.gov.cn | BLOCKED（非可用） | 可达；月度/季度「行政审批信息汇总」xls **真实下载解析**（`2026年各区县审批信息表11月份.xls` 73KB、`2026年第3季度...汇总.xls` 57KB）——但为**统计计数表**（按事项类别×区县/月份计数），**无任何单场演出标题/演出时间/演出地址/场次**；连 gd/cq 审批 Discovery 的「每批演出号+日期区间」门槛都不到；公告/公示栏目均为采购/人事/白名单等一般公示 |
| 5 | 浙江省文旅厅 ct.zj.gov.cn | BLOCKED（无 SSR 表） | 可达；行政许可栏目 JS 驱动无稳定 SSR 演出审批目录表；审批分流进「浙江政务服务网办件公开」事务型门户（JS 渲染） |
| 6 | 票务端 | BLOCKED（全不可用） | 大麦 WAF x5sec 验证码墙 + 宁波 city page timeout；**秀动 showstart totalCount=0（330200 空源，干净空）**；猫眼 ajax 301 |
| 7 | 宁波其他场馆域（文化广场大剧院/音乐厅/演艺集团等） | BLOCKED（全不可达） | nbwhgc.com/ningboyinyueting.com/nbyyt.cn/ningboyanyi.com/nbyyjt.com/nbcultureplaza.com → DNS 全不解析；nbctc.com → 200 但 114 字节 /lander 停放页 |

**无一出口 READY_FOR_ADAPTER；无一出口达到 DISCOVERY_ONLY 可提取门槛（宁波只有计数，连日期区间都没有）。**

## 三、保利体系结构性缺口（本轮关键发现）

温州/无锡/武汉/重庆能接入，是因为它们在**同一个保利 platform-backend** 上且有大剧院官方 subdomain（wzdjy/wxdjy/whqt/cqdjy.polyt.cn）。**宁波大剧院没有进保利体系**（nbdjy.polyt.cn → nginx 404），这是**结构性覆盖缺口**，不是临时网络问题——与浙江其他城市的根本差异。

## 四、结论与优先级

**DEFER（维持）**：本轮将「官方逐场源缺失」从三域名抽查升级为**覆盖保利统一后端 + 市/省两级文旅部门 + 四家票务平台 + 全部场馆域**的系统性证实。

1. **当前不做 adapter**（无推荐/发现导入价值）。
2. **唯一的后续松动点** = 宁波市政府「信息公开目录(政务服务办件结果公开)」的营业性演出许可办件（`www.ningbo.gov.cn/col/.../number=Y02` JS 事务门户）——需浏览器级 JS 执行/专门反代才可解析，成本高、收益仅 Discovery（演出许可批次，未必含钟点），**本轮不投入**。
3. 若宁波大剧院（或宁波交响乐团）接入保利平台或恢复官方逐场接口，需重新评估——建议后续批次作「保利体系扩城时主动复查宁波」观察项。

## 五、合规

只读：未实现 adapter、未建正式数据、未动 M4/指针、未改源码；证据 `_phase4_cities/evidence_20261220/ningbo/`（git 未跟踪）。
