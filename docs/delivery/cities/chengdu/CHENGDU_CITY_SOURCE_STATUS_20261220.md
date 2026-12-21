# 成都城市来源状态记录（candidate registry）

- 日期：2026-12-20（承接 2026-12-20 成都来源专项技术可行性调查）；**2026-12-21 更新成都城市音乐厅一行**（新发现官方域 `cdcsyyt.com`，见 `CHENGDU_CITY_CONCERT_HALL_OFFICIAL_SOURCE_TECHNICAL_FEASIBILITY_20261220.md`）。
- 性质：**只读登记**。本文件仅为成都城市来源的状态登记，不实现 Adapter、不修改生产代码 / 城市配置 / `CITY_TZ` / `_CITY_CANONICAL` / 生产数据 / 生产指针，不创建 M4 delivery。
- 依据：`docs/delivery/cities/chengdu/CD_CITY_OFFICIAL_SOURCE_TECHNICAL_FEASIBILITY_20261220.md`（+ 前序成都只读报告 + 2026-12-21 成都城市音乐厅专项，均归档于本目录）。

---

## 一、候选来源登记

| 来源 | 官方身份 | 建议类别 | 依据 / 触发条件 |
|---|---|---|---|
| **四川交响乐团 `cnscso.cn`**（→`www.cnscso.cn`） | 可靠（ICP 蜀ICP备11027404-3） | **正式 Adapter 候选（等待下一季发布）** | 官方 ASP.NET 站点真实可达、无反爬、结构化逐场详情 `musicshow.aspx?mid=93&id=N` 含年份日期/墙钟/地点/指挥/独奏/曲目，历史全保存（2017→2025）。**技术验证已完成**；当前 0 未来场次（最新 2025-07 乐季闭幕）。**触发**：26/27「声·纳」季或任一未来逐场在 `cnscso.cn` 上线后，直接进入 Adapter 建设（无需重复本轮网站结构调查）。 |
| **成都交响乐团 `cdsymphony.com`** | 可靠（ICP 蜀ICP备2022008591） | **观察（等待带年份的未来场次）** | 官方可靠、列表+详情可爬、真实开演钟点齐全；**详情日期 `M.DD` 无年份**（致命）+ 当前 0 未来逐场（2027 仅采购公告）+ 节目字段不可靠。**触发**：官网发布带年份锚定的未来逐场页。 |
| **成都城市音乐厅 `cdcsyyt.com`** | **可靠（ICP 蜀ICP备2021025108号；运营主体=成都城市音乐厅运营管理有限责任公司）** | **正式 Adapter 候选（ADAPTER_CANDIDATE）** | **2026-12-21 新发现官方域并独立核验**。SSR 服务端渲染官网：演出票务 `/container/ticket-list` 逐场列表（12 场/页×4 页）+ schema.org JSON-LD `Event`（name/startDate/url/Place±厅）+ 详情页 `/detail/ticket?projectId=N` 内嵌完整字段（年月日 ISO + 开演钟点 + 时区 Asia/Shanghai + venue+坐标 + hall + program + performers + 可观察票态）。当前 12 场未来项目 ≥3 场明确 CLASSICAL（科尔恰金/杨雪霏/川音新年）+1 MIXED，为现有全国来源**本地净新增**（未被 HK Phil/Wu/KAJIMOTO 等覆盖）。**触发**：Owner 决策成都 `CITY_TZ`+`_CITY_CANONICAL`+场馆/厅级规范后进入 Adapter 建设（见专项报告 §五/§8.3）。**前置不改**。 |
| **吴氏策划 Wu Promotion `wupromotion.com`** | — | **全国 Discovery 来源，不作为成都地方来源** | 公共新闻/巡演面 2026-12-20 抓取 0 个「成都」命中；其定位为全国性巡演策划 Discovery 源，成都巡演停靠（如有）经全国源逻辑捕获，**不建成都本地 Adapter**。 |
| **天府音乐厅** | 无可达独立站 | **DEFER** | 候选域全 000/占位；无独立发现增量可确认。任务已定暂不优先开发。 |

---

## 二、城市规范前置（未登记，需 Owner 决策）

- **成都当前不在 `CITY_TZ`，也不在 `_CITY_CANONICAL`**（`recommendation_filter.py` 成都未登记）。
- 后续正式接入任一成都来源前，**必须 Owner 决策**：
  1. `CITY_TZ` 加成都（复用 `Asia/Shanghai`，无需新时区代码）；
  2. `_CITY_CANONICAL` 加「成都市/成都」城市归一；
  3. 城市/场馆归一须区分三家独立场馆：**成都城市音乐厅**（武侯区）≠ **成都交响乐团音乐厅**（北星大道一段1500号附10号）≠ **四川交响音乐厅**（高新区梓州大道6601号）。
  4. **成都城市音乐厅内部**建议保留厅级（`cdcsyyt.com` 提供）：音乐厅 / 歌剧厅 / 戏剧厅 / 室内音乐厅（`venue.name` 含厅，如「成都城市音乐厅 室内音乐厅」，Adapter 拆 venue+hall）。
- 未扩表前，接入的成都场次会被投影为 NEEDS_REVIEW 而非 INCLUDED【码】。

---

## 三、技术验证状态

- **四川交响 `cnscso.cn` 的技术验证已完成且重复无需**：
  - 站点可达性（多轮 200、无反爬）✅
  - 详情字段结构（含年份日期/墙钟/地点/指挥/独奏/曲目）✅
  - 乐季分层与历史回溯能力（`musicshow.aspx?id`，2017→2025）✅
  - 无 SPA / 无登录 / 无签名 / 无付费墙 ✅
  - 下一季发布后**不需要重复本轮网站结构调查**，可直接投入 Adapter 实现（仅需 Owner 决策扩 `CITY_TZ` + 城市归一）。
- 字段映射要点（供 Adapter 复用）：正文 `时间：…年…月…日…星期…HH:MM` → `event_date + start_time`；`演出地点` → venue；`指挥/…独奏/…` → performers；`曲目：` → program；票态恒 UNKNOWN（电话购票）。演出时间须以正文 `时间：` 块解析，不盲用 `演出时间` 元信息字段。

---

## 四、后续触发条件汇总

| 来源 | 触发条件 |
|---|---|
| 四川交响 `cnscso.cn` | 26/27「声·纳」季或任一未来逐场上线 → 直接进入 Adapter 建设（技术已验证）。 |
| 成都交响 `cdsymphony.com` | 官网发布**带年份**的未来逐场页（如 2027 / 新年音乐会 2027-01）。 |
| 成都城市音乐厅 `cdcsyyt.com` | **官方域已核验（ICP 蜀ICP备2021025108号）、逐场发现稳定、含 CLASSICAL**。触发 = Owner 决策成都 `CITY_TZ`+`_CITY_CANONICAL`+场馆/厅级规范 → 进入 Adapter 建设（当前无需等待未来场次，已含未来逐场）。 |
| 吴氏策划 | 不适用（非成都地方来源）。 |
| 天府音乐厅 | 出现可达独立活动发布面（当前 DEFER）。 |

> 上述任一接入前，均需 Owner 决策 `CITY_TZ` + `_CITY_CANONICAL` 扩表（见 §二）。
