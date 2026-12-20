# M7-NCW 收尾批次 E — 既有/未发布来源系统纠偏（审计 + szdjy 结构失效修复）

- **Date**: 2026-12-20（北京时间）
- **任务**: M7 收尾批次 **工作线 E** —— 系统纠偏：审计既有/未发布 Event 型来源，修复「真实事件因缺可补字段被静默丢弃」问题，评估可发布候选
- **性质**: **审计（只读）+ 一处核心修复（szdjy 结构失效显式告警）+ 交付报告**
- **最终状态**: **DONE**（szdjy 结构失效不再静默丢事件；其余结论如实 DEFER/结构性）

---

## 〇、一句话结论

**系统性审计全部 NOT-PUBLISHED Event 型来源后，本轮没有"修一行即可新增窗内古典 recommendable"的未发布 Event 源**（cpo、sso、szdjy 等均因源页/结构性限制而非可快速发布候选）。但审计**复现并修复了最高价值的具体 bug：深圳大剧院 szdjy 源页结构已改版，真实即将上演管弦乐会被静默丢弃为 `ok_zero`**——已改为显式抛错/Termination，杜绝源页变化无人知晓。其余为结构性 DEFER（如实）。

## 一、授权与边界

Owner（收尾批次授权）授权实施、隔离验证、Git commit push。本工作线做系统纠偏：审计只读 + 对有真实"静默丢弃"bug 的来源做最小修复 + 评估可发布候选。边界遵守：不改 Frozen Core/全局分类/票态规则；不擅自把结构性无法推荐的源强行发布。

## 二、审计方法

基线 = 生产 delivery `20261220-050042-884857`（28 源，214 推荐行，today 2026-12-20）。逐个审计 `chordins_core/sources/` 下所有 NOT-PUBLISHED 的 Event 型来源（cpo/szdjy/sso/上海音乐厅/北京音乐厅/hpo_discovery/meet-in-shanghai/beijingtourism 等），区分「少改可发布 / 需修复 / 结构性无法推荐 / DEFER」，并定位「真实事件静默丢弃」具体模式。证据落盘 `_m7e_audit/`（git 未跟踪）与 fixtures 副本。

**事实更正**：任务清单 3 个"NOT-PUBLISHED"实为已发布/非 Event 源——北京音乐厅=`bmh`（发布，INCLUDED 8）、上海音乐厅=`mh`（发布，INCLUDED 2）、meet-in-shanghai=`leyou`（发布）；`hpo`（发布源）≠`hpo_discovery.py`（未发布 Discovery 层）。

## 三、核心修复 —— szdjy 结构失效显式告警（E 优先级最高，本批唯一代码改动）

**问题（真实复现）**：`chordins_core/sources/szdjy.py` 的 `parse_list()`（第 154 行起）按 `<li>` + `hd3` + `a=show&catid=10&id=` 结构解析深圳大剧院乐团演出列表。live `https://www.szdjy.net/...catid=236` 页面**已被源站改版**为静态介绍 + 导航 `<li>`，不再含上述锚点 → `parse_list` 静默返回 `[]` → `run_szdjy.py` 把它记为 `ok_zero`（clean success, 无告警）→ **真实即将上演的深大爱乐音乐会（当年 id 622/607/608）全部静默消失**。

**修复**：`parse_list` 增加**结构断裂守卫**——当页面非平凡（≥1000 字节）且**不含任何功能承载锚点**（`hd3`/`a=show&catid=10&id=`/会话日期 `<span>`）时，显式 `raise SzdjyError`，runner 走 State A `full_failure`/`abort_close`（显式告警），**绝不静默 `ok_zero`**。真无数据（页短/空）与格式完备但不含未来场次（`ok_zero` 合理）不受影响。已验证：live 改版页（16190B，0 锚点）→ 抛错；真实 fixture（3 hd3 + 6 id）→ 正常解析。

**代码**：`chordins_core/sources/szdjy.py`（`_LIST_STRUCTURE_ANCHORS`/`_list_format_intact` + `parse_list` 守卫）+ `chordins_core/fixtures/szdjy/list_live_20261220_static.html` + 新增 4 测试（3 adapter + 1 E2E E9）。

## 四、其他审计结论（分类，如实）

| 来源 | 分类 | 结论/理由 |
|---|---|---|
| **szdjy**（深圳） | **修复**（见上）| live 源页结构失效 → 已改显式告警；后续是否接 `ticket.szdjy.net` SPA 重采 = 新工作，需 Owner 授权 |
| **cpo**（北京，中国爱乐） | 结构性 DEFER（非 bug）| `run_cpo.py` 只跑 2026-27 season-schedule 文章（`art_1694_49322`），19 张卡全解析到、全 CLASSICAL、program 全、职称=北京，但**官网无 per-concert `art_1701` 逐场页 → 全 `start_time=None` → 全 NEEDS_CHECK → 窗内 0 可推荐**。`cpo_smoke.py`（program-page 驱动，含 19:30 时钟→VERIFIED）修复路径已存在；**一旦 2026-27 逐场页上线，接 run 驱动即可窗内 +~2 INCLUDED 古典**（双峰的协奏/名剧笛中笛）。cpo `parse_season_schedule` 场地白名单 `_SEASON_VENUES` 只认国家大剧院系/保利/中山音乐堂——不在表内未来卡静默跳过（防御性风险，当前 19 卡全在表内未触发，低优先级）。 |
| **sso**（上海交响） | 结构性无法推荐 | `sso.py:302` price 运行时恒 None/1125 → 所有事件强制 NEEDS_CHECK（既有门禁设计 M6-B，非丢弃） |
| **hpo_discovery**（杭州） | Discovery 层 | `build_event_for` 无 start_time/venue → 恒 NEEDS_CHECK 不进 M4；需上游确认，非可发布 Event 源 |
| **beijingtourism** | Discovery 网 | 城市级，非 venue Event 源；DEFER |
| **anticket**（G1） | 已修复（历史）| `fetch_session_dates` 空返→1125 fallback 不可达→具体场次静默丢（含 4 CLASSICAL）此前已按 R4/R7/R8 修复；当前 44 事件正常产出 |
| **szso/szyyt**（已发布） | 无 bug | 缺日期保 NEEDS_CHECK、不 drop；无「真实事件静默丢弃」 |
| **审批类**（gd/cq_whly_approval/ownership_claim）、**项目线索层**（kajimoto/wupromotion/wu_project_lead/wu_project_announcement）、**english 类 verbier_festival**、**snpac_ocr（P2 Claim）** | 非 Event 源 | 不计可发布候选（按任务纪律） |

## 五、验证

- szdjy 4 新测试 + 全量套件 **2240 passed / 3 skipped**（3 skip 环境 symlink 权限，无关）
- 改动仅来源层（`szdjy.py` + 1 fixture + 测试），零 Frozen Core / 全局分类 / 推荐规则 / Event 改动；未发布正式数据、未切指针
- szdjy 当前生产不含 szdjy 源（深圳保利源已多轮 `ok_zero` 未发布）——本次修复不会改变 production M4 集合

## 六、后续建议（交由 Owner）

1. **szdjy**：源页改版修复后，live 恢复需重采/接 `ticket.szdjy.net` SPA——**新工作**，需 Owner 授权开发后单独评估发布。
2. **cpo**：观察 2026-27 per-concert `art_1701` 页上线信号（`cpo_smoke.py` 即只读探测）；一旦出现 `discover_program_links` 命中即可接 run 驱动转 VERIFIED + 窗内古典 INCLUDED（预计 +~2）。
3. cpo 场地白名单扩表（防御性，低优先）；sso/hpo_discovery/beijingtourism 维持结构 DEFER。
