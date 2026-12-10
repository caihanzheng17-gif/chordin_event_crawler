# M6-SSO — 上海交响乐团第一阶段真实运行接入报告

- 日期：2026-11-23
- 性质：**run_sso_offline.py 增加 real 模式 + 一次隔离真实运行验证**。未修改 `sources/sso.py`、Event Schema、Frozen Core、推荐逻辑、dedup、identity、其他来源或主链发布逻辑；未执行主链重建/发布；未改变 Runtime 与 current pointer；未启动 API/App/S15；未使用哈希/文件指纹。
- **结论：REAL 模式完成并成功运行（77 条真实事件），但因 SSO 服务器端 schedule 接口持续返回 1125「temporarily busy」，全部事件 data_status=NEEDS_CHECK、ticket_status=UNKNOWN → **0 条 VERIFIED+CLASSICAL+recommendable** → 验收标准 5 未满足。按任务 IV.7：**不将 SSO 标记为已接入，停止，如实报告**，不进入第二阶段主链接入。**

---

## 1. 修改文件清单

| 文件 | 改动 |
|---|---|
| `scripts/run_sso_offline.py` | **唯一修改文件**。新增 `--real` 模式入口 + `_collect_events_real()`；offline 默认行为不变。 |

未修改任何其他文件；当前指针 `M4_S3_CURRENT/current_run.json` 保持 `20261122-200653-154955`（只读核验一致）。输出全部写入全新隔离目录 `.m6_sso_real_run_20261123_115527/`，未覆盖任何历史产物。

---

## 2. 修改内容简述

1. **`--real` 标志**（默认关闭）：加在 `_args()`。不传 → 维持原 offline（fixture 注入、零网络）；传 → 走真实网络采集。
2. **`_collect_events_real(today)`**：按依赖顺序调用 SSO 既有网络函数
   - `sso.fetch_discovery()` → `sso.discover(payload, today)`（Discovery）
   - 逐 program：`sso.fetch_detail(pid)` → `sso.fetch_price(pid)` → Schedule（Detail/Price/Schedule）
   - `sso.build_events(...)` 重建事件（复用冻结 adapter）
   - 单 program 失败记入 `failures` 并跳过（服务于验收项 6 的「失败请求及原因」报告）；discovery 级失败向上抛 → State A 中止。
3. **Schedule 取原始 payload**（经 `sso._post(sso.SCHEDULE_PATH, query={"programId": pid})`）而非 `fetch_schedule` 的返回：因冻结 `build_events` 内部自行 `parse_schedule`，需要原始 dict 才能正确走通 adapter 的「1125 temporarily busy → NEEDS_CHECK」恢复路径；`fetch_schedule` 返回的 `ScheduleResult` 不兼容 `build_events`。此举不修改 adapter，仅调用其既有真实传输函数。
4. **共用既有三态收尾 + SQLite 重建**：`audit_log.start → append_event → finish`（State A/B/C）+ `sqlite_store.rebuild` 全程复用，未新增抽象层，无无关防御逻辑。
5. **失败报告**：REAL 模式下打印 `REAL_MODE` 与逐条 `REAL_FAIL`（program_id + reason）。

**offline 行为零改动**：`--real` 未传时，`_collect_events(seams, today)` 及全部原有逻辑原样执行。

---

## 3. 测试结果（offline 回归）

`test_bj_sh_s2_run_sso_offline.py`（含 `test_offline_never_calls_network`，断言 offline 绝不触网络）：

```
9 passed in 0.51s
```

offline 测试全绿、行为不变（验收标准 1 ✅）。`scripts/run_sso_offline.py` AST 解析通过。

---

## 4. 独立真实运行结果（隔离目录 `.m6_sso_real_run_20261123_115527`）

**执行命令**（real 模式，today=2026-11-23，全新空目录）：
```
PYTHONUTF8=1 python3 scripts/run_sso_offline.py --real \
  --audit-dir .m6_sso_real_run_20261123_115527/audit \
  --out .m6_sso_real_run_20261123_115527/sso.sqlite \
  --today 2026-11-23
```
运行前目录为空（无覆盖）。exit 0；`RUN_ID=30a6c6bb…`；`EVENTS_RECORDED=77`；`REBUILD_STATUS=OK`。

| 验收项 | 实测 | 结果 |
|---|---|---|
| 2. real 真实请求成功、正常退出 | exit 0，77 事件落盘，0 program 级网络/解析失败 | ✅ |
| 3. audit log replay complete, corrupted_lines=0 | `status=complete`, `corrupted_lines=0`, event_rows=77 | ✅ |
| 4. SQLite integrity_check = ok | `PRAGMA integrity_check` → `ok` | ✅ |
| 5. ≥1 条 VERIFIED+CLASSICAL+recommendable+窗内 | **0 条**（见下） | ❌ |

**产出数量与分布**（n=77）：
- music_scope：CLASSICAL **60** / MIXED 6 / NON_CLASSICAL 1 / None 10
- data_status：**全部 77 = NEEDS_CHECK**
- ticket_status：**全部 77 = UNKNOWN**
- is_recommendable：**0**
- CLASSICAL 且窗内 [2026-11-23, 2026-12-23]：**11 条**，但全部 NEEDS_CHECK → 不可推荐

**字段完整情况**（event_json 投影，n=77）：event_name/date/start_time/city/venue/venue_hall/program **77/77**；performers 52/77；conductor 20/77；ticket_price 65/77；soloists 0/77；`source_url` **0/77**（源端无 source_url，SSO adapter 本就不产出）。

**失败请求及原因**：0 program 级异常（无超时/HTTP/解析错误）。**阻塞点是确定性的业务状态，而非请求失败**：
- Discovery/Detail/Price 接口正常（errcode 0000）。
- **Schedule 接口 `/thvendor/ticket/listSchedule.xhtml` 对所有 program 持续返回 `errcode=1125`（"temporarily busy"）**（抽样 8 个不同 program 全部 1125；带 date/programKey 参数亦 1125）。
- 冻结 `build_events` 将 `schedule.temporary_error`（1125）→ 强制 `data_status=NEEDS_CHECK`；无 schedule session → ticket_status=UNKNOWN。
- 因此 **77 条全部 NEEDS_CHECK、0 VERIFIED → 0 recommendable**。这是**服务器端 schedule 接口当前不可用的确定结论**，非本次接入代码缺陷。

---

## 5. 验收结论

**REAL 模式实现本身完成且运行成功**（离线默认行为不变、真实链 Discovery→Detail→Price→Schedule→build→audit→sqlite 全程跑通、77 条真实事件字段几乎齐全、无请求失败）。

**但验收标准 5 未满足** → 按任务 IV.7：
- **SSO 不标记为已接入**。
- **停止，如实上报**：SSO 当前无法产出真实可推荐事件，阻塞原因是**源站 schedule 接口 1125（"temporarily busy"）**，非运行/代码问题。
- **不进入第二阶段主链接入**。

**遗留 / 后续建议（仅供审查，不实施）**：待 SSO `listSchedule.xhtml` 恢复（1125 消失）后重跑一次本 real 模式（命令不变），若出现 VERIFIED+CLASSICAL 且窗内可推荐，方可继续第二阶段主链接入评估。

**边界声明**：本轮仅新增 `run_sso_offline.py` 的 real 模式并做一次隔离真实运行；未改主链、未改 current pointer、未发布。已完成并停止，等待审查。
