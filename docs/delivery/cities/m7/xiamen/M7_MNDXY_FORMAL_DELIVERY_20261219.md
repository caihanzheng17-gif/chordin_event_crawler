# M7 厦门 MNDXY 闽南大戏院正式收尾交付（2026-12-19）

> 阶段：厦门来源建设最后一项收尾 —— 修复 `mndxy`（闽南大戏院）live 采集，
> 真实运行验证，正式纳入 M4 输入并切换 `current_run`。
> 基线：正式 HEAD=`9ca8121`（无锡正式发布）；正式 delivery=`20261219-052837-025877`（本阶段前的 22 源基线）。
> Owner 已授权：MNDXY 问题解决并通过发布前检查后,可正式发布并切换 current_run。

## 0. 结论

- **MNDXY live 采集已修复**：真实 `run_mndxy.py --real` 成功产出 **2 场真实场次**
  （克莱德曼 12-23、维也纳皇家交响 12-27），不再是 `RUN_SOURCE_BLOCKED`。
- **正式纳入 M4 并切换 pointer**：新 delivery `20261219-072603-148193`，
  `current_run` 已切换（23 源输入；22 源既有基线 + mndxy）。
- **厦门正式推荐增量 = 0 INCLUDED（如实报告）**：mndxy 克莱德曼 12-23 为
  CLASSICAL+VERIFIED+recommendable，但因**跨界**（艺人命中、无 program 证据）由 M4-S3
  冻结推荐过滤器判 **NEEDS_REVIEW**，**不自动 INCLUDED**；mndxy 维也纳皇家交响 12-27
  title-only 无作曲证据 → `music_scope=None`（诚实不强标），不进入推荐。
- **零回归**：旧 22 源基线 196 行逐字段保留（196/196），INCLUDED 保持 75，
  XMPO「俄罗斯的虹光」仍 INCLUDED，其他城市推荐完全不变。

## 1. 原始问题与根因

此前（2026-12-16 接入起）`run_mndxy.py --real` 一直 `RUN_SOURCE_BLOCKED`，MNDXY 从未进入正式 M4。
隔离验证只靠离线 fixture。本轮实测定位出**两个叠加根因**：

1. **HTTPS 边缘/源站强制关闭（WinError 10054）**
   - `https://www.mndxy.org/*`（首页/列表/`MService.asmx`）所有连接被源站强制关闭；
   - `http://www.mndxy.org/*` 返回 200 正常 → **mndxy.org 的 HTTPS 部署异常**（TLS 层断开），
     非本地防火墙对整域阻断（HTTP 明文可用证实）。**修复=searchV5 走 http 明文**。

2. **searchV5 参数不完整 + 分页 0-based**
   - 旧 adapter 只传 `OrgId/SiteId/IsHistory/PageIndex/PageSize/Keyword`，返回 `total=N 但 rows=[]`；
   - 前端真实契约（`js/list.js · GetWxDateTicketList` 实测）：需要
     `TicketParentId/TicketChildId/DateIndex/Key/PlaceId/DetailTime/SortBy/TicketStatusId`，
     `TicketParentId/ChildId/PlaceId/DateIndex` 为 **Int32**（空串会反序列化报错）；
   - `PageIndex` 为 **0-based**（前端首页传 0；=1 返回 rows=[]）。
   - **修复=补全 searchV5 契约参数（全部类型语义 0/0）+ 0-based 分页**。

详情页渠道不可靠：searchV5 返回的 `detail_url`(如 `/piao/4/23940.html`) 部分 404 或为
2017 年历史遗留页，无机器可读曲目证据 → 不作为 program/曲目来源。

## 2. 修改文件清单

| 文件 | 改动 |
|---|---|
| `chordins_core/sources/mndxy.py` | `SEARCH_BASE`/`DETAIL_BASE` 改 http 明文；补齐 `_DEFAULT_JSONDATA`（TicketParentId/TicketChildId/DateIndex/Key/PlaceId/DetailTime/SortBy/TicketStatusId）；`PageIndex` 0-based；`fetch_discovery` 0 基分页 |
| `tests/test_mndxy_adapter.py` | +4 测试（http base、完整契约、0-based 解析、12-19 live 全生命周期） |
| `chordins_core/fixtures/mndxy/searchV5_20261219.xml.txt` | 新增 12-19 真实 live 快照（total=2 rows=2），供回归 |
| `scripts/m7_mndxy_formal_publish_driver.py` | 新增：carry-forward 22 源 + mndxy → 正式 publish + pointer switch（仿 wuxi driver） |

Core 冻结、Event V1.1、classify、推荐门槛、P1–P6 语义**零改动**。

## 3. 官方数据入口及真实运行结果

- **入口**：`POST http://www.mndxy.org/MService.asmx/searchV5`（中演票务通白标，
  OrgId=87/SiteId=53），body 带 urlencoded `jsondata`（完整 searchV5 契约）。
- **真实运行（2026-12-19，`run_mndxy.py --real`）**：
  - `PROGRAMS=2`，`EVENTS_RECORDED=2`，NDJSON `mndxy-10c336d06c0746878140b2bd762c0a3b.ndjson`
  - obs=2 projected=2；`REBUILD=PASS`。

## 4. MNDXY 新发现的真实场次

| 场次 | 日期 | 钟点 | 场馆 | 类别 | scope | data_status | 票态 |
|---|---|---|---|---|---|---|---|
| 【租场】爱·永恒—理查德·克莱德曼+2027新年钢琴音乐会 | 2026-12-23 | 19:30 | 厦门闽南大戏院·大剧场 | 音乐会 | **CLASSICAL** | VERIFIED | UNKNOWN |
| 【租场】维也纳皇家交响乐团2027新年音乐会 | 2026-12-27 | 19:30 | 厦门闽南大戏院·大剧场 | 音乐会 | **None**(title-only) | NEEDS_CHECK | UNKNOWN |

（均为在售【租场】；source_url 真实 http 详情页。）

## 5. 分类与推荐结果

- **克莱德曼 12-23**：CLASSICAL + VERIFIED + `is_recommendable=1`，但命中 CROSSOVER_ARTISTS
  且 mndxy 无 program 证据 → M4-S3 冻结 `_evaluate_crossover` 判 **NEEDS_REVIEW**
  （reason=「艺人命中但节目缺失，待人工复核」），**不自动 INCLUDED**。
- **维也纳皇家交响 12-27**：真实交响乐团但 title-only 无作曲/曲目证据 → 冻结 classify
  判 `None`/NEEDS_CHECK，`is_recommendable=0`，不进入推荐（诚实不强标）。
- 票态全 `UNKNOWN`（不对销售平台推断）；城市/场馆归属正确（厦门/厦门闽南大戏院·大剧场）。

## 6. 测试

- 新增 4 项 mndxy 专项测试；`test_mndxy_adapter.py` 13 passed（+4），`test_xmpo_adapter.py` 11 passed。
- **全量 pytest：2166 passed / 3 skipped**（3 skipped 为既有 symlink 环境限制 WinError 1314）。
  相对上一正式基线 2162 passed 净增 4，**零回归、零失败**。

## 7. 正式 M4 delivery ID

- **`20261219-072603-148193`**
  - inputs：**23 个**（22 源 carry-forward + `mndxy-10c336d06c0746878140b2bd762c0a3b.ndjson`）
  - counts：runs_rebuilt=23 / observations=899 / events_projected=889 / recommendable=197
  - status：OUTSIDE_WINDOW=112 / NEEDS_REVIEW=10 / INCLUDED=75
  - `run_id_conflicts={}`；`cross_source_fid_groups=10`
  - CSV：`M4_S3_RUNS/20261219-072603-148193/m4_s3_recommendations.csv`

## 8. current_run 切换结果

- `M4_S3_CURRENT/current_run.json` → `delivery_id=20261219-072603-148193`
  （local_today=2026-12-19，window_days=30）。
- 旧 delivery `20261219-052837-025877` **完整保留**（inputs + manifest + CSV），可回滚。

## 9. 厦门正式推荐增量

- **厦门 recommendable 行数**：基线（仅 xmpo）=1 → 本轮 +mndxy 克莱德曼 =**2**
  （xmpo 俄罗斯的虹光 INCLUDED + mndxy 克莱德曼 NEEDS_REVIEW）。
- **新增 INCLUDED = 0（如实报告）**：厦门唯一新增可推荐场次（克莱德曼）跨界定为
  NEEDS_REVIEW；维也纳非古典 → 不新增 INCLUDED。
- 诚实说明：厦门来源建设至此闭环（xmpo + mndxy 均正式入链），但 mndxy 当前无新
  INCLUDED 增量；克莱德曼需人工复核曲目才可放行默认推荐（M4-S3 拒绝规则，非本阶段超范围）。

## 10. 其他城市回归结果

- 旧 22 源基线 196 行中与新 delivery 重叠的 **196/196 行逐字段一致**（无改动、无移除）。
- 新增行 = 仅 1 条 mndxy 克莱德曼（NEEDS_REVIEW）；移除行 = 0。
- **INCLUDED 集合完全一致（75）**，ON_SALE/OUTSIDE_WINDOW/NEEDS_REVIEW 除 +1 克莱德曼外不变。
- XMPO「俄罗斯的虹光」12-25 仍 INCLUDED（无损）。

## 11. Git commit 与 push 状态

- 提交内容：`chordins_core/sources/mndxy.py`、`tests/test_mndxy_adapter.py`、
  `chordins_core/fixtures/mndxy/searchV5_20261219.xml.txt`、
  `scripts/m7_mndxy_formal_publish_driver.py`、本报告、`docs/README.md`。
- 正式交付数据（`M4_S3_RUNS/20261219-072603-148193`、`current_run.json`、
  `_m7_mndxy_formal_20261219/audit/*.ndjson`）按项目约定 **gitignored，不入库**。
- `git diff --check` 通过；全量测试通过。
- push 状态：见最终交付报告（提交后 push 到 origin/master）。

## 12. 剩余真实风险

1. **连接受 HTTPS 源站 TLS 异常影响**：当前用 http 明文采集。若源站日后修复 HTTPS
   部署，可回归 https；HttpOnly 明文有中间人理论风险，但属该域运营方 TLS 配置问题，
   非本任务可改（不引入反爬规避）。
2. **MNDXY 在售目录薄**：当前全量仅 2 条【租场】，均不久后过期且为租场而非自产。
   searchV5 为「在售」语义；随季恢复情况需长期观察，不预设增量。
3. **克莱德曼跨界 NEEDS_REVIEW**：需人工复核曲目才可放行默认推荐，不代表存疑演出。
4. **详情页渠道不可靠**：detail_url 部分 404/历史遗留，未作为曲目证据来源；
   若要解锁 mndxy 场次的 CLASSICAL 复核，需另行接入节目单/曲目证据（超本任务范围）。
5. **全面回归范围**：本轮只跑 23 源合并 dry-run + 全量测试；未重跑全部城市独立源
   （任务范围明确「不为厦门发布重跑所有城市来源」）。
