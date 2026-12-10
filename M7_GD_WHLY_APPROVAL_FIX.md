# M7_GD_WHLY_APPROVAL_FIX — 广东省文旅厅审批来源最小修正（Task D-Fix）

- 日期：2026-12-03
- 执行方：Qwen
- 前置：`M7_GD_WHLY_APPROVAL_IMPLEMENTATION`（Task D）
- 性质：小范围状态语义修正 + 测试复核
- 状态：修正完成；**未发布正式交付，formal 指针未动**

---

## 一、修改文件和具体变更

**仅 1 个文件 + 1 个新增测试文件：**

| 文件 | 变更 |
|---|---|
| `scripts/run_gd_whly_approval.py` | ① `_collect_candidates` 增加 `max_pages` 参数，把「到达分页上限」从「抛异常→计入失败」改为**扫描边界**：循环在 `scanned >= max_pages` 时干净终止，返回 `scan ∈ {"complete","limited"}`；上限退出**绝不进入 failures**。② 移除 real 模式里靠 `raise RuntimeError("max_pages reached")` 强制截断的 closure，改为直接把 `args.max_pages` 传入 `_collect_candidates`。③ 输出新增 `SCAN=<complete|limited>` + `SCAN_NOTE`（说明受限扫描，非失败）。 |
| `tests/test_gd_whly_approval_runner.py`（新增） | 6 个定向用例（单页+max_pages=1 / 有下一页但达上限 / 真实网络失败 / 详情空 / 详情解析异常 / 无上限扫完） |

**未改动**：`sources/gd_whly_approval.py`（解析层不变）、Frozen Core、`current_run.json`、M4 正式目录、正式交付指针。

---

## 二、扫描上限与真实失败的状态对照

| 情形 | 修正前 | 修正后 |
|---|---|---|
| 正常到达 `--max-pages`（有真实下一页） | 抛 `RuntimeError` → 计入 `FAILURES=1` | `SCAN=limited`，`SCAN_NOTE` 说明受限，**FAILURES=0** |
| 单页无下一页 + max_pages=1 | — | `SCAN=complete`，`FAILURES=0` |
| 真实网络/请求失败（如 index 503） | 计入 `FAILURES` | **仍计入 `FAILURES`**（如实，不吞） |
| 详情抓取为空 / 详情解析异常 | 计入 `FAILURES` | **仍计入 `FAILURES`**（如实，绝不伪装成功） |

关键点：**上限是「受限/部分完成」，失败是「真实采集失败」，二者不再混淆；未为消除 FAILURE 而放宽错误处理或吞异常。**

实测修正后真实运行（`--real --max-pages 1`，隔离 `._m7_gd_whly_fix`）：
```
MODE=REAL  SCAN=limited  CANDIDATES=11  FAILURES=0
SCAN_NOTE=stopped at --max-pages=1 with a real next page pending (constrained/partial, not a failure)
CITY={'深圳': 7, '佛山': 2, '珠海': 1, '中山': 1}  CLASSICAL_HINT=2
```
（对比修正前同参数 = `CANDIDATES=11 FAILURES=1`，那 1 条伪造失败现已消除。）

---

## 三、新增测试结果

`tests/test_gd_whly_approval_runner.py` → **6 passed**：
1. `test_single_page_max_pages1_clean_termination` — 单页+max_pages=1：`complete`、`FAILURES=0`、1 candidate 正确。
2. `test_next_page_exists_but_cap_reached_is_limited_not_failure` — 有真实下一页+达上限：`limited`、`FAILURES=0`、未拉第 2 页。
3. `test_real_network_failure_is_reported` — 真实 index 请求失败：**仍报 FAILURE**（`index fetch … HTTP 503`），不因上限掩盖。
4. `test_detail_failure_is_reported_not_faked` — 详情抓取为空：**仍报 FAILURE**，`candidates==[]` 不伪造。
5. `test_detail_parse_exception_is_reported` — 详情解析异常：**仍报 FAILURE**，不伪装成功。
6. `test_no_max_pages_scan_to_completion` — 不设上限扫到无下一页：`complete`、`FAILURES=0`。

---

## 四、`PYTHONUTF8=1` 全量测试结果及基线差异

仓库根 `PYTHONUTF8=1 python -m pytest` → **1714 passed / 2 failed / 3 skipped**。

| 对比（此前后续数据） | passed | failed | skipped | 说明 |
|---|---|---|---|---|
| 此前（无 PYTHONUTF8，Task D 报告全量） | 1694 | 5 | 3 | 含 3 个 GBK 子进程失败（环境性） |
| **本轮 PYTHONUTF8=1** | **1714** | **2** | **3** | 3 个 GBK 子进程失败在 UTF8 下**不复现**，属环境差异 |

- **2 个既有基线失败**（与本次/改变无关）：`test_success_via_frozen_publisher`、`test_ncpa_carries_verified_concert_hall_url`（久基线，先前报告已记录）。
- **无新增失败**；本轮新增 D-Fix 测试 6 条（+ 前序 Task C/D 的 tracker/gd_whly 测试）全部计入 passed。
- **未修改任何基线失败测试 / Frozen Core 来消除失败。**

---

## 五、确认正式交付、Frozen Core、current_run 均未改变

- ✅ `current_run.json` 仍指向 `20261201-201121-900717`；M4_S3_RUNS 仅该交付；无新增交付。
- ✅ Frozen Core 7 文件（models/event.py、pipeline/dedup.py、identity.py、event_diff.py、event_lifecycle.py、quality_flags.py、validate.py）mtime 未变（2026-09）。
- ✅ 未改第一方 Adapter；未改 `sources/gd_whly_approval.py`（解析层）；未发布正式交付。

**完成即暂停，等待总控验收，不自行发布。**
