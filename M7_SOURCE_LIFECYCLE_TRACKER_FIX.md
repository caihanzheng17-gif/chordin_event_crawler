# M7_SOURCE_LIFECYCLE_TRACKER_FIX — Task C-Fix 最小修正

- 日期：2026-12-03
- 执行方：DP
- 前置：`M7_SOURCE_LIFECYCLE_TRACKER`（Task C），独立验收 = ACCEPT WITH NOTES
- 性质：定点代码修复（F3）+ CPO 成熟化身份关联验证 + 文档更正
- 状态：修正完成；**未发布正式交付，formal 指针未动**

---

## 一、修改文件及具体变更

| 文件 | 变更 |
|---|---|
| `pipeline/source_tracker.py` | **F3**：`mark_missing` 不再向 `probe_runs` 插入伪造的 `EMPTY("missing pass")` 探测行；改为通过 `store.last_probe(source)` 取得**真实的最近一次探测 probe_id**，把 MISSING 实体变化挂到该真实探测上。probe_runs 从此只记录真实探测。 |
| `tests/test_source_tracker.py` | 新增 4 个 F3 定向用例（见 §三）。 |

**文档更正（报告 `M7_SOURCE_LIFECYCLE_TRACKER.md`）：**
- **F1a**：CPO 实际真实运行触发数 `4 → 14`；全部为 `new_early_lead`，0 个 `new_concrete_session`。
- **F1b**：全量数字修正为 **1714 passed / 2 failed / 3 skipped**（`PYTHONUTF8=1` 独立复跑）；3 个 GBK 子进程失败在 `PYTHONUTF8=1` 下不复现，属环境差异；仅 2 个久基线失败。
- **F2**：GZDJY 探测周期核验统一为 **7 天**（`run_source_tracker.DEFAULT_CONFIG` 与 `source_probe_config.example.json` 均为 7，无 3 天残留）。
- **F4**：准确说明身份字段变化经 **CREATED+MISSING** 呈现；不宣称已实现 field 级「改期」识别。
- **F5**：docstring 明确为「**只读复用**」（`REUSES the frozen pieces read-only`）（已符合，复核确认）。

**未改动**：`identity.py` / `event_diff.py` / `event_lifecycle.py` / 推荐规则 / Event identity / dedup / `current_run.json` / M4 正式目录 / Qwen 的 `sources/gd_whly_approval.py`。

---

## 二、F3 修复前后行为对比

| 维度 | 修复前 | 修复后 |
|---|---|---|
| `probe_runs` 是否混入伪造 EMPTY("missing pass") | ❌ 是（mark_missing 每次缺失都 new_probe EMPTY） | ✅ 否（只记录真实探测） |
| `last_probe` | 被 missing pass 覆盖为 EMPTY → 节流被错误推迟 | **保持真实的最近一次探测结果**（如 RECORDS_PRESENT） |
| `due_sources` | 因 last_probe 时间被 push 空，可能跳过到期探测 | **不受 missing pass 影响** |
| MISSING 呈现 | entities 变化，但伪装成 EMPTY 探测 | **仅实体变化**（附到真实探测），绝不伪装 EMPTY 探测 |
| 真正空目录 | reconcile(outcome=EMPTY) 正常记 EMPTY | **仍正常记 EMPTY**（经 reconcile，非 missing pass） |
| MISSING | 绝不 CANCELLED | **绝不 CANCELLED**（不变） |

---

## 三、新增测试及运行结果

`tests/test_source_tracker.py` 新增 4 例（+原 19 = **23 passed**）：
1. `test_f3_missing_keeps_last_probe_as_real_outcome` — RECORDS_PRESENT 后 MISSING：`last_probe` 仍为 RECORDS_PRESENT；`probe_runs` 仅 1 条真实行。
2. `test_f3_missing_does_not_shift_due_sources` — missing pass 后 `last_probe.probe_id` 不变；`due_sources` 当天不 due、8 天后正常 due。
3. `test_f3_real_empty_directory_still_records_EMPTY` — 真实 EMPTY 探测正常记 EMPTY。
4. `test_f3_missing_never_projects_cancelled` — MISSING 不产生 CANCELLED。

**运行**：`PYTHONUTF8=1 pytest tests/test_source_tracker.py` → **23 passed**。

---

## 四、CPO 成熟化身份关联验证结果

用真实 CPO 乐季卡构造明确生命周期场景，实证（fixture `season_schedule_2026_27.html`）：
1. 早期线索：卡「征途的变幻」(2026-12-12 国家大剧院音乐厅) → `event_id=36e1ecfa`（P-key），`start_time=None`，`concrete=False`。
2. 后续同一线索补充 `start_time=19:30` → `event_id=bc2bbbf9`（F-key），`concrete=True`。
3. 再跑 Tracker（probe1=lead，probe2=lead 消失 + mature 出现）。

**核对结果：**
| 检查项 | 结果 |
|---|---|
| `event_id` 是否变化 | **是**（36e1ecfa → bc2bbbf9，P-key→F-key） |
| `source:event_id` 是否变化 | **是**（实体键变化） |
| 是否生成重复实体 | **是**（2 个实体：旧 lead + 新 concrete） |
| 旧实体是否被错误标记 MISSING | **是**（`CHANGE_MISSING` 出现） |
| 是否产生 MATURED_TO_CONCRETE | **否**（DB 无 `CHANGE_MATURED`；触发仅为 `new_concrete_session` + `not_in_feed_this_probe`） |
| 是否有稳定来源级标识支撑成熟化 | **否（当前机制下不存在）** |

**根因（如实，非绕过）：** `make_event_id`（冻结 identity）把 `start_time` 纳入身份指纹：无 time → `P-key`（`P|source|source_url|city|date|time|venue|name`），有 time → `F-key`（`F|city|date|time|venue|name`）。Tracker 实体键 = `source:event_id`，于是「同一逻辑卡补上时间」触发的是**身份键变化** = CREATED+MISSING，而非**同一身份的成熟化**。`MATURED_TO_CONCRETE` 只在同键内可达，因此对 CPO 时间补全**当前不可达**。

**最小可行修复建议（仅建议，未经总控不实施）：**
- 为 Tracker 增加**来源级稳定关联锚**，独立于 `event_id`：对 CPO 取 `(source, title, event_date, venue)`（在 lead 与 mature 中均存在且不变）。
- 成熟化判定改为按该锚：lead 记录带锚 A；后续某实体锚=A 且转 concrete → 判为「同 A 成熟化」→ 触发 `MATURED_TO_CONCRETE`/`promoted_to_concrete`，并把旧 lead 关联（而非 MISSING）。
- **不改 identity.py / 不放松 F-id / 不自动模糊合并**；锚仅在 Tracker 候选关联层用（只读、候选、不进入 Event 链）。

---

## 五、身份关联尚未解决的原因与后续建议

身份关联问题**在本次未修改**（符合硬约束：未经总控不实施身份体系重构）。原因即 §四 根因：身份指纹含 start_time 使「补时间」成为身份键变化。后续需总控确认后，再按 §四 的最小锚方案实施；在确认前，`MATURED_TO_CONCRETE` 对 CPO 时间补全保持「如实不可达」，本报告如实记录。

---

## 六、定向测试与必要回归结果

- `PYTHONUTF8=1` 定向：`test_source_tracker.py`(23) + `test_gd_whly_approval_runner.py`(6) + `test_gd_whly_approval.py`(13) + `test_cpo.py`(21) = **63 passed**。
- 全量：`PYTHONUTF8=1 python -m pytest` → **1714 passed / 2 failed / 3 skipped**。
  - 2 failed = 久基线（`test_success_via_frozen_publisher`、`test_ncpa_carries_verified_concert_hall_url`），先前报告已记录。
  - 3 skipped = 既有 skip。
  - 无新增失败；不修改无关测试 / Frozen Core 消除基线失败。

---

## 七、确认 Frozen Core、current_run、正式交付均未改变

- ✅ Frozen Core 7 文件 mtime 未变（2026-09）；未改 `identity.py`/`event_diff.py`/`event_lifecycle.py`。
- ✅ `current_run.json` 仍指向 `20261201-201121-900717`；M4_S3_RUNS 仅该交付；未发布正式交付；未接入 M4、未推广 Tracker。
- ✅ 未触碰 Qwen 开发的 `sources/gd_whly_approval.py`。

**完成即暂停，等待总控验收，不自行发布。**
