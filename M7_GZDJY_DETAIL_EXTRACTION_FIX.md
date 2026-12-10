# M7_GZDJY_DETAIL_EXTRACTION_FIX — 真实详情提取缺陷最小修复

- 日期: 2026-12-02
- 前置: `M7_GZDJY_ADAPTER_IMPLEMENTATION_REPORT.md`、`M7_GZDJY_REAL_RUN_VERIFICATION.md`
- 对象: 真实详情页 `GET /piao/4/24244.html`（原创歌剧《再别康桥》音乐会版）
- 状态: 修复完成 + 定向/全量回归 PASS；**未发布，未重复全量真实采集**

## 1. 缺陷根因

真实页 24244 的 DOM 结构与既有 fixture 24246 不同，暴露两处提取缺陷：

| # | 缺陷 | 根因 |
|---|---|---|
| 1 | `_extract_programme` 提取错位 | 只凭字面“演出曲目”定位。24244 真实曲目单标题是 **`演出节目单`**；字面“演出曲目”仅出现在**强制页脚**“*以上演出曲目及顺序以现场实际为准”。原逻辑先命中页脚 → 把其后 活动支持/温馨提示/整段 inline JS 当 program 落库（错过真实 22 首）。24246 用的是 `演出曲目Programme` 作真标题，故此前 24246 正常、24244 错。 |
| 2 | `_extract_performer_intro` 返 None | 靠 `re.findall(r"<div[^>]*>(.*?)</div>")` 匹配成对 `<div>...</div>`。24244 的 `page-text` 是**单个巨型未闭合 `<div>`**（区域 1 个 `<div>`、0 个 `</div>`）→ 正则匹配 0 个 div → 返回 None。（24246 有 20 个完整体 `<div>` 对，故正常。） |

实测根因证据（区域计数）：24244 `page-text` 区 `<div`=1、`</div>`=0；24246 成对 div=20。

## 2. 修复内容（sources/gzdjy.py，最小改动）

1. `_extract_programme`：
   - 优先锚点 **`演出节目单`**（真实曲目单标题），无则回退 `演出曲目`（兼容 24246 的 `演出曲目Programme`）。
   - 终止标记集 `_PROGRAMME_FOOTER_MARKERS` 新增 `演出曲目及顺序以现场实际为准` 与 `活动支持`（保留原 曲目以演出当日为准/subject to change/作品简介/艺术家简介）。
   - 清除可能残留的页脚头 `*以上` 片段。
2. `_extract_performer_intro`：
   - 先走原有成对 `<div>` 路径（24246-style 不变）。
   - 若未命中（24244 单未闭合 `<div>`），回退到 `_extract_personnel_names`：按稳定语义锚点抽取 **主创主演介绍**（角色词 `总导演/导演/指挥/钢琴艺术指导/艺术指导/音乐总监/编剧/作曲…` + `饰演者`）→ 紧凑 `名字（角色）`列表；否则取段落前 400 字。
   - 新增 `_extract_personnel_names` 帮助函数。

未动 classifier、推荐规则、票态、identity、dedup、CITY_TZ、Frozen，未重构 Adapter 架构。

## 3. 修复前后提取结果

| 事件 | 字段 | 修复前 | 修复后 |
|---|---|---|---|
| 24244 | programme | 垃圾：页脚+活动支持+温馨提示+JS（几KB） | 真实 22 首编号曲目（404 字）`1、《序曲》…22、《再别康桥》（…四重唱）。` |
| 24244 | performers | `None` | `孙越（徐志摩饰演者）｜…｜张海庆（总导演）｜黄敬一（指挥）｜符瀛（钢琴艺术指导）`（15 人：9 演员+6 主创/艺术指导） |
| 24246（回归）| programme | `演出曲目Programme 贝多芬…`（321 字） | **不变**（同 321 字贝多芬/李斯特/拉赫钢琴作品） |
| 24246（回归）| performers | 阿隆索 bio | **不变** |

## 4. 22 首曲目验证证据

`d.program` 正则 `(\d{1,2})、` 抽取编号序列 `1..22` 全齐；含《序曲》《再别康桥》《白日飞升》等，结尾 `22、《再别康桥》（林徽因、陆小曼、徐志摩、梁思成四重唱）。`。REAL 详情页（fixture detail_24244.html）逐号一致。

## 5. performers 提取结果

24244 event 落库：
```
孙越（徐志摩饰演者） | 常子豪（徐志摩饰演者） | 王艺诺（林徽因饰演者） | 张懿榜（梁思成饰演者） |
黄政裕（梁思成饰演者） | 孙紫滢（陆小曼饰演者） | 陈润梓（金岳霖、泰戈尔、胡适、颂者饰演者） |
兰楠（小林徽因饰演者） | 邓远航（小徐志摩饰演者） | 张海庆（总导演） | 郎奥博（副导演） |
杨本超（副导演） | 原嫄（副导演） | 黄敬一（指挥） | 符瀛（钢琴艺术指导）
```

## 6. 负例测试

`test_24244_programme_excludes_page_footer_and_boilerplate` 断言以下均**不**进入 program：
`温馨提示`、`活动支持`、`演出曲目及顺序以现场实际为准`、`演出门票是观众进入剧场观演`（温馨提示正文）、`function empty`（inline JS 特征）、`选座购买`。20246 同样断言无 温馨提示/活动支持。

## 7. 测试结果

- **新增测试 5 个**（`tests/test_gzdjy_adapter.py`，30 总）：
  1. `test_24244_programme_extracts_all_22_pieces`
  2. `test_24244_programme_excludes_page_footer_and_boilerplate`
  3. `test_24244_performers_captures_cast_and_artistic_direction`
  4. `test_24246_programme_and_performers_unchanged_by_extraction_fix`（回归保护）
  5. `test_discovery_only_event_still_recommendable_without_detail`
- **定向**: `tests/test_gzdjy_adapter.py` → **30 passed**。
- **全量**: **1595 passed / 2 failed / 3 skipped**。2 failed 均为既有、与本次无关（`test_success_via_frozen_publisher`、`test_ncpa_carries_verified_concert_hall_url` 陈旧 `ycxm/` 断言）。基准 1590 → 1595（+5 新测），零新增失败。
- **离线 Runtime**: `._m7_gzdjy_offline_extraction`（RUN_ID 28abd1ac）EVENTS_RECORDED=9 / REBUILD_STATUS=OK / observations=events_projected=9；24244 event 现带真实 22 首 program + 完整 performers，音乐 scope CLASSSICAL / status VERIFIED / ticket UNKNOWN 不变。

## 8. 是否可以等待下一次非空实时目录验证

**可（且建议）**。本次以真实 24244 详情页固化 fixture（`fixtures/gzdjy/detail_24244.html`）并在离线链路验证；**未重复全量真实采集**（上次真实验证当日目录近空——仅 1 舞蹈节目）。下一次非空实时目录时，真实 run 会自动走 `fetch_discovery→fetch_detail_page`，经同一条 `parse_detail` 链提取 22 首+演员/艺术指导；届时以真实响应复核即可闭合。本任务保持“信息完整度修复”，不追求改变推荐数量；离线 fixture 的 9 条事件不是真实运行结果。

## 9. 边界遵守

未改 Frozen Core / classifier / 推荐规则 / identity / dedup / CITY_TZ / 票态推断 / 其他源 Adapter；未运行正式发布、未改 current_run.json、未重复全量真实采集；保持现有 Adapter 架构与文件组织，仅做两缺陷的最小修改。
