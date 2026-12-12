# M7 实施报告：Gerstein 巡演逐城核验（天津 / 上海 / 西安，复用现有 Adapter）

- 日期：2026-12-12
- 前置：P1–P6 已 CLOSED；`project_ownership` Claim 生产通道已上线；`30b0d23` 已通过 Owner Review 并**已推送**（`be94a1b..30b0d23` fast-forward，无分叉）。
- 性质：只读逐城核验。复用现有上海/天津/西安相关 Adapter 与其真实来源记录，**不开发新 Adapter**。
- 交付：提交核验脚本 + 报告 + `docs/README.md` 更新；**先提交，不推送**，等待 Owner Review。

---

## 一、前置 Git 检查（已履约）

- `git fetch origin`：无新提交、无错误。
- `git status`：`master...origin/master [ahead 3]`（`510dd4e` + `b5a51d2` + `30b0d23`），behind 0。
- `git rev-parse origin/master` == `be94a1b`（与本地 3 次提交的父指针一致）→ **无分叉、无非 fast-forward**。
- `git push --dry-run`：`be94a1b..30b0d23 master -> master`（干净 fast-forward）。
- 已推送验收的 `30b0d23`（`git push origin master` 成功）。未跟踪文件 `ARCHITECTURE_IMPLEMENTATION_PLAN_20261211.md` 全程保护，未触碰。

## 二、来源原始文本（news_1436，`http://wupromotion.com/en/news/1436`）

叙事句（直接点名 5 城 + 日期）：
> "Gerstein will start his recital tour in **Tianjin on the 18th**, followed by his tours in
> **Xi’an on the 20th**, **Shanghai on the 22nd**, **Guangzhou on the 24th**, and he will
> close his first China tour on the 26th in **Shenzhen**. Here’s the links to the tickets:"

票链段（另一段）：`天津大剧院 · snpac/6016 · 凯迪拉克•上海音乐厅 · 星海音乐厅 · 星辰与诗篇[szyyt]`。

**直接点名站**：天津 09-18、西安 09-20、上海 09-22、广州 09-24、深圳 09-26（均为该巡演一站）。

## 三、逐城核验（复用现有 Adapter 与真实来源存档）

> 演出日期均已过去（2026-09），以**可访问的现有官方历史页面/场馆档案/已有真实来源记录**为准；
> **不把"当前存档无结果"解释成"历史上没有演出"**——只如实记录"现有来源存档中无该场次的
> concrete event 佐证"。

| 城市 | 目标 | 现有来源 / 适配器 | 既有存档中的 Gerstein 场次 | venue/date/artist 直接支持 | 解析到现有真实 Event | 满足 direct-venue Claim 标准 |
|---|---|---|---|---|---|---|
| **天津** | 2026-09-18 | `tjyy8`（天津，`/show/detail/{id}`） | ❌ 无（list 36 项 + 2 detail 均为 12 月/新年季，无 格斯坦） | ① 叙事句直接点名 天津 18th；② 票链 天津大剧院（另一段，非同句）→ venue 非同句直接 | ❌ 无 | ❌ 不满足（无 event；venue 亦跨句推导） |
| **上海** | 2026-09-22 | `shanghai_music_hall`（凯迪拉克•上海音乐厅）+ `leyou_shanghai` | ❌ 无（音乐厅 fixture 为 格罗夫纳；LeYou 09-22 为 帕帕诺/哈德利希，非 Gerstein） | ① 叙事句直接点名 上海 22nd；② 票链 凯迪拉克•上海音乐厅（另一段，非同句）→ venue 非同句直接 | ❌ 无 | ❌ 不满足 |
| **西安** | 09-20（不预设日期） | **无西安 Adapter / fixture**（现有来源集不含西安） | ❌ 无（无任何西安官方来源存档） | 仅①叙事句直接点名 西安 20th；**无 venue、无 ticket link** | ❌ 无 | ❌ 不满足（无 event、无 venue） |
| 广州（对照） | 2026-09-24 | `xinghai`（星海 21920 真实 event） | ✅ 有（`cb77160564e33c1f`） | ①叙事句直接点名 广州 24th；venue 星海为跨句推导（已按 `30b0d23` 撤回） | ✅ 可解析到真实 event | ❌（venue 跨句推导，已撤回） |
| 深圳（对照） | 2026-09-26 | `szyyt`（星辰与诗篇） | event 有但**叙事句 venue=None** + 快照日期漂移 | ①叙事句直接点名 深圳 26th；②票链 星辰与诗篇（非同句） | 不精确 | ❌ |

### 结论（诚实）

- **没有任何城市获得 Formal Project–Event Link**（`created=0，formal=0`）。
- 天津 / 上海 / 西安：现有官方来源存档**无 Gerstein concrete event** 佐证，且 venue 为跨句推导或缺失 → 维持 Discovery/candidate，不制造 Claim、不强行 Formal Link。
- 广州：真实 event 存在，但 venue 为跨句推导（`30b0d23` 已正确撤回）；西安无任何来源存档。
- 这**不等于**断言各城历史无演出——仅如实反映"现有可访问来源存档中无对应 concrete event 佐证"。

## 四、运行与测试

- 新增只读核验脚本 `scripts/run_gerstein_per_city_reconciliation.py`（复用现有源解析，临时 SQLite，不触碰正式 DB/M4/current_run）。
- 针对性测试（仅本交付相关，**不重复全量审计**）：`test_ownership_claim_production.py` + `test_discovery_project_link_p6c.py` + `test_project_event_link_p4.py` → **32 passed**。
- 幂等/撤回语义已由既有测试覆盖（重复运行不新增 Claim；推导 venue Claim 撤回、P6-C 不维持正式）。

## 五、边界与合规确认

- 未开发新 Adapter；未新增架构层/数据库；未改 Frozen Core、Event/M4 主链、正式数据、`current_run`；未自动合并 Event。
- 未为增加 Formal Link 数量放宽证据标准（venue 仍须来源同句直接关联；无该标准或无可解析 event 一律拒绝）。
- 未把"当前存档无结果"解释为"历史无演出"。
- `git status` 仅本次范围文件 + 预存在未追踪 plan 文件（未触碰）。**未推送，等待 Owner Review。**
