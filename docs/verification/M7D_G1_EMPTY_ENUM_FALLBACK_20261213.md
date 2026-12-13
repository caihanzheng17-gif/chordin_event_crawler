# M7-D 验证报告：G1 空枚举受控 fallback 最小修复

- 日期：2026-12-13
- 前置：M7-B（`456170c`）、M7-A/Eifman（`0e77b54`）、M7-C（`7d8f56e`）。
- 性质：**受控最小实施**（复用已批准 Anticket 上海大剧院/大歌剧院共享后端 + 1125 fallback）。Owner 已原则批准 G1 修复，本任务仅按授权做最小修改。
- 交付：本报告 + `docs/README.md` 索引 + 本次唯一代码改动（`scripts/run_anticket.py`）+ 新增回归测试。**未推送，待 Owner Review**。
- 保护：`0e77b54` / `456170c` / `7d8f56e` 独立提交保留；未跟踪 `ARCHITECTURE_IMPLEMENTATION_PLAN_20261211.md` 未动；正式数据与 `current_run` 未修改。

---

## 一、实施前修正（M7-C 统计口径）

按任务 §二就地修正 M7-C 报告（不另建重复报告）：

1. **R1-R3 满足数量＝G1 42 项**（原"46/46"含 G2 有失实）。达候选安全条件（R1 具体非占位 startTime、R2 干净空枚举、R3 显式返 1125）的**仅为 G1 42 项**。
2. **G2 四项不满足 R2**（22454/22794/22870/22869 均有真实 session 日期），**不计入 G1 fallback 触发条件**；其事件的产生路径为既有"按日枚举遇 1125"fallback。
3. **22826 当前可参加推荐增量重算**：22826 演出＝2026-12-12 19:30，实施时点（13 日）已晚于其开始 → **当前可参加推荐增量 = 0**，不得计为当前增量。
4. **区分首场事实 vs 多日逐场事实**：fallback 只保留 **Discovery 行自带的首场事实**（1 event @ Discovery startTime），**不枚举/不伪造多日逐场**；多日档期逐场只能经 ticket 接口枚举。

修正已写入 `docs/verification/M7C_CONCRETE_EVENT_CONFIRMATION_20261212.md` 与 `docs/README.md`（M7-C 条目）。

---

## 二、代码修改范围

**唯一允许修改的文件：`scripts/run_anticket.py`（`_collect_events_real`）**。

新增内容：
- `import re` + `_BUSINESS_CODE_RE`、`_anticket_business_code(exc)`：从 `AnticketError` 消息提取业务码（`sources.anticket._require_success` 以 `business code '<code>'` 形式嵌入；`AnticketError` 无结构化 code 属性，只读其唯一确定性消息形式）。传输错误的 `AnticketError` 不含业务码 → 返回 None → 永不误判 1125。
- `_discovery_start_datetime(value)`：解析 Discovery `startTime` 为具体 datetime，返回 None 当缺失/非法/**时间为 00:00:00 占位**（R7，G3 类 21356 即此）。
- `_collect_events_real` 内新增 G1 空枚举分支：
  - `dates` 非空 → **原按日路径不变**（含原按日 1125 fallback，保持兼容）。
  - `dates == []`（干净空枚举）→ 用 Discovery 具体 `startTime` 的日期显式重请求：
    - 先 `anticket.fetch_sessions(pid, date)`；**真实后端在 1125 时返回原始 1125 payload（不抛例）**，业务码检查发生在 `parse_sessions`——故再调用 `anticket.parse_sessions(payload)`（与按日路径遭遇 1125 的位置一致）。
    - **仅当**该调用抛出 `AnticketError` **且业务码==“1125”**，才调用现有 `anticket.discovered_show_fallback_events(detailed, metadata)`（R4）。
    - 正常空返 / 其它业务码 / 传输错误（无业务码）→ **均不产出 Event**（R8，不因空枚举单证生成）；其中传输错误为安静跳过，非硬网络失败。
    - `00:00:00` 占位 / 无 startTime → 直接跳过（R7，无伪造）。
    - fallback 只生成 **1 event @ Discovery startTime**、`ticket_status=UNKNOWN`。
  - 非 `AnticketError` 的重检异常向外传播 → 外层 `except Exception` 记录为程序失败（诚实）。

**未改**：`chordins_core/sources/anticket.py`、Frozen Core、Event V1.1、M4、推荐标准、其余 Adapter、正式数据结构、`current_run`。未新增数据库/架构层/基础设施。

---

## 三、新增回归测试及结果

新增 `tests/test_anticket_g1_empty_enum_fallback.py`（16 项，全部通过对真实 `_collect_events_real` 注入 fetch seam，无网络；镜像 `test_anticket_ticket_decoupling.py` 的既有模式）：

| 测试 | 验证点 |
|---|---|
| `test_g1_concrete_time_empty_enum_1125_keeps_one_event` | G1：具体时间 + 空枚举 + 显式 1125（例外抛）→ 保留 1 Event |
| `test_g1_payload1125_real_backend_contract_keeps_one_event` | **真实后端契约**：`fetch_sessions` 返 1125 原始 payload（非例外）→ 经 `parse_sessions` 业务码检查后仍触发 fallback → 1 Event |
| `test_g1_fallback_ticket_status_always_unknown` | ticket_status 恒 UNKNOWN、绝不升级 |
| `test_g1_empty_enum_normal_empty_return_zero_events` | 空枚举 + 显式正常空返 → 0 Event |
| `test_g1_empty_enum_other_business_code_zero_events` | 空枚举 + 其它业务码 → 0 Event |
| `test_g1_empty_enum_transport_error_zero_events` | 传输 AnticketError（无业务码）→ 0 Event、0 fallback（不误判 1125） |
| `test_g1_empty_enum_unexpected_fault_recorded_failure` | 非 AnticketError → 诚实记录失败、0 Event |
| `test_g1_placeholder_0000_time_zero_events` | 00:00:00 占位 → 0 Event（R7） |
| `test_g1_missing_start_time_zero_events` / `test_g1_blank_start_time_zero_events` | 缺具体时间 → 0 Event |
| `test_g1_only_one_event_no_multiday_duplicate` | 仅 1 event@startTime，不伪造/不生成多日重复 |
| `test_per_date_1125_fallback_unchanged` | 原按日 1125 fallback 保持兼容 |
| `test_g2_session_dates_path_unaffected` | G2（有真实 session 日期）路径不受影响 |
| `test_normal_session_path_unaffected` | 正常按日健康路径不受影响 |
| `test_anticket_business_code_extraction` / `test_discovery_start_datetime_placeholder_and_concrete` | 助手函数单元检查 |

**全量结果**：`1998 passed, 3 skipped`（基线 1982 passed + 16 新增；零回归、零改动既有推荐标准）。

---

## 四、真实受控运行结果（已批准共享后端）

后端 `getHotProgramList`/调度状态为**动态/间歇性**（M7-B §2.3 已述）。本次两次真实快照：

### 快照 1（`run_anticket --real`，Discovery 仅 8 program）
- 7 项（22454/22509/22782/22794/22795/22870/22869）返回真实 session 日期（G2 式）；重检各自 startTime 时 `fetch_sessions` 此刻返回 `ok_return`（有日期→按日路径，本快照 1125 未对它间歇施加），记录 6 条。
- 当前快照 1 无 program 展现"空枚举+重检1125"的 G1 组合；最初那批 42 G1 program 此时不在 in-sale 目录。

### 快照 2（再跑 `run_anticket --real`，Discovery 恢复约 50 program）
- **42 项 G1 空枚举 fallback 全部触发**：stderr 均打印 `session enum empty, explicit startTime <date> returned 1125, kept 1`，含 22826（12-12）、22626（01-30）、22828（02-10）、22837（02-11）、22803（Eifman）等 —— **G1 fallback 可达性问题解决**。
- **7 项按日 fallback 兼容不变**（`ticket interface unavailable`）：22454/22509/22782/22794/22795/22870/22869。
- **21356（G3 占位 00:00:00）= 0 fallback** → R7 占位守卫生效。

### 数据与增量核验（快照 2，`--today 2026-12-13` 过去日 gate 生效）

> **临时/正式区分**：下表所有计数均指**本次受控运行的临时采集输出**（写入 gitignored scratch 目录），**不代表正式发布**。**未写入正式生产数据库，未写入正式 `current_run` / M4 发布结果**。

| 指标 | 结果 |
|---|---|
| 触发 fallback 的 program | **49**（42 G1 + 7 按日） |
| 其中过去日被 `_drop_past_events` 丢弃 | **6**（G1：21973 2025-08-30 / 22803 12-09 / 22807 12-11 / 22772 12-12 / **22826 12-12**；按日：22454 09-29） |
| 实际保留在临时输出（observations/events） | **43** |
| 重复 Event（event_id / name+date+time 分组） | **0**（43 个不同 event_id） |
| 保留的 CLASSICAL（VE/CLASSICAL/ticket=UNKNOWN） | G1 未来窗口：22626、22828、22837；G2 未来窗口：22870；`is_recommendable=1` |
| **22826 是否生成 Event** | 生成了 → 但被既有过去日 gate 丢弃（12-12 < today 12-13），**不入临时输出、更不入正式生产输出** |
| ticket_status | 全部 **UNKNOWN**（无升级、无 ON_SALE/SOLD_OUT 猜测） |
| 现正式数据 / `current_run` / M4_S3 | **未修改**（仅写 gitignored scratch 目录 `._m7d_g1_real_run_20261213/`） |

### 结论
- **本次受控运行的临时输出中保留 43 条 Event**（由 fallback 保留的真实采集证据，仅写入 gitignored scratch 目录 `._m7d_g1_real_run_20261213/`）；其中含 G1 原缺口项的 CLASSICAL 未来场次（22626/22828/22837 等）。**未写入正式生产数据库，未写入正式 `current_run` / M4 发布结果**。
- **recommendable 当前可参加增量 = 0**：唯一当期 CLASSICAL 22826（12-12）已过演出开始（12-13 现在），被过去日 gate 正确排除——与 M7-C 修正口径一致。
- 多日期档期仅取 Discovery 首场；无 22826…等多日重复伪造。

---

## 五、Git 状态与保护

```
 M docs/verification/M7C_CONCRETE_EVENT_CONFIRMATION_20261212.md   (统计口径修正)
 M scripts/run_anticket.py                                        (唯一代码改动)
?? tests/test_anticket_g1_empty_enum_fallback.py                  (新增回归测试, 拟提交)
?? ARCHITECTURE_IMPLEMENTATION_PLAN_20261211.md                   (未跟踪, 受保护不提交)
```
- 本次提交内容＝上述两处修改 + 新增测试 + 本报告 + `docs/README.md` 索引。
- 未推送、未 amend、未 rebase、未 squash、未 force push；`0e77b54`/`456170c`/`7d8f56e` 独立提交保留。
- `._m7d_g1_real_run_20261213/`（scratch 证据）被 `/._*` gitignore 覆盖，不入库。
- **无任何超出授权范围的修改**（未动 Frozen Core / Event V1.1 / M4 / 推荐标准 / `sources/anticket.py` / 其余 Adapter / 正式数据 / current_run；未新增数据库或架构层）。

---

## 六、待 Owner Review 决策点

1. 采纳本 G1 fallback 可达实现（R1-R8 边界已落地 + 回归 + 真实 42/42 触发验证）；**当前可参加推荐增量=0；未来窗口 G1 +3 CLASSICAL（22626/22828/22837）+ G2 +1（22870）= 合计未来窗口 4**。
2. 快照完整性（G2 3 项 22454/22870/22869 未进正式 M4 输入）转正式采集/发布评估（非本层缺口）。
3. 后端 in-sale 目录动态性使"42 G1 项"仅在相应快照出现，为受控增量机会而非固定状态。
