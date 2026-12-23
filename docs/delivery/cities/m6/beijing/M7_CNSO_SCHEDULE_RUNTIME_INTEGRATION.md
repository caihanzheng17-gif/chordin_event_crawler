# M7 CNSO 演出日程 Runtime 接入收尾报告

- 状态：完整（含 Codex 原有成果 + 本轮修复/验证/追踪）
- 日期：2026-12-01
- 范围：`C:\Users\98593\Documents\Chordins\chordin_event_crawler\`
- 对象：中国交响乐团（CNSO）官方演出日程 → Event → audit NDJSON → SQLite Runtime
- 结论：**真实 Runtime 验证 PASS**（17 场 / 0 页面错误，performers 修复生效），未发布正式交付。

---

## 0. 任务背景与现场状态

接续 Codex 上一轮（DeepSeek 额度曾耗尽）未完成的工作。本地仓库**不是 git 仓库**（无 `.git`，工程以文件系统 + 目录快照管理，与既有 M1–M7 记录一致），因此"Git status / diff"以文件系统改动清单代替。

### 现场核查（第一阶段）

| 项 | 结果 |
|---|---|
| CNSO Adapter | `chordin_event_crawler/sources/cnso.py`（394 行，mtime 2026-11-29 21:07:10） |
| Runtime 脚本 | `scripts/m6/beijing/run_cnso.py`（189 行） |
| 针对性测试 | `chordin_event_crawler/tests/m6/beijing/test_cnso_schedule_runtime.py` + `test_cnso_adapter.py` |
| fixtures | `chordin_event_crawler/fixtures/cnso/`（含 schedule_page_1 / _8 + 4 个 detail 页） |
| `M7_CNSO_SCHEDULE_RUNTIME_INTEGRATION.md` | **不存在**（Codex 未产出；由本轮编写） |
| Codex 真实 Runtime 输出目录 | `._m7_cnso_schedule_runtime_check/`、`._m7_cnso_schedule_runtime_final/`（每目录含 offline-audit / real-audit / *.sqlite） |
| 12-10 performers 异常记录 | 见下节 |

### Codex 原有成果（保留，未 reset/checkout/clean/覆盖）

1. CNSO 官方演出日程（`/zgjxyt/ycrc/ycrc.shtml` + 分页 1–8）分页解析。
2. Runtime 接入：`scripts/m6/beijing/run_cnso.py` 扫描分页 → 抓详情 → `schedule_item_to_event` → audit_log + sqlite_store.rebuild。
3. 逐场权限已按其日历身份（date/title/venue/detail URL）构建 Event，详情页仅追加显式字段（time/program/cast）。
4. 官方 8 分页扫描、真实投影 17 条北京未来场次、零页面错误。
5. 2026-12-10 / 2027-01-23 / 2027-02-21 三条目标场次均已进入 Runtime。
6. 针对性测试 16 项通过（12 adapter + 4 schedule runtime）。
7. **performers 值捕获正则已收窄**：`cnso.py` 21:07 版本已将详情页角色行值域从 `[^。；]` 收紧为 `[^A-Za-z。；]`（排除 ASCII 字母，切断英文双语尾）。Codex 此改动**未加回归断言、未做真实复跑验证**，故本轮补上验证 + 回归测试。

> 说明：现有全部 Codex 输出（check/final × offline/real 四份 NDJSON/SQLite）均由**收紧前**的代码生成，12-10 performers 均带英文双语尾。收紧后的代码从未被真实运行复核。这正是本轮 Phase 3 重新真实运行的原因。

---

## 1. 12-10 performers 问题根因与修复边界（第二阶段）

### 根因
CNSO 详情页将每一位演出者写成**中英两行**：

```
回声三重奏：冯丹、姚亮、李成
Echo Trio: Feng Dan, Yao Liang, Li Cheng
特邀单簧管：尹波
Guest Clarinet: Yin Bo
特邀中提琴：马艳春
Guest Viola: Ma Yanchun
导赏：王纪宴
Lecturer: Wang Jiyan
```

`parse_schedule_detail`（`cnso.py`）中的角色行正则，值捕获类若不含 `A-Za-z` 排除（收紧前为 `([^。；]{1,30})`），会一路吞到英文翻译尾部：

- 收紧前：`回声三重奏：冯丹、姚亮、李成 Echo Trio: Feng Dan, Yao Liang, Li Chen；特邀单簧管：尹波 Guest Clarinet: Yin Bo ...`
- 收紧后：`回声三重奏：冯丹、姚亮、李成；特邀单簧管：尹波；特邀中提琴：马艳春`

### 收紧方式（满足任务边界）
- 值捕获类 `([^A-Za-z。；]{1,30})`：在第一个 ASCII 字母处截断，英文双语尾自然被剥离；`；`/中文标点续接多人名单。
- 仅保留明确角色标签行（`回声三重奏`、`特邀(单簧管|中提琴|小提琴|大提琴|钢琴|长笛|双簧管)`）；`导赏/Lecturer` 说明行不在标签白名单内，被排除。
- **不扩大**成通用人名识别框架（未新增任何角色标签、未新增通用分词）。
- **不改变 program**（`program` 提取块未动，仍如实保留中英曲目原文）。
- **不改变 Event identity**：`schedule_item_to_event` 只用 performers 填充 `raw_performer_text`，而事件 `event_id` 由 `make_event_id(city,date,start_time,venue,event_name)` 生成（见 `pipeline/build_event.py`）——performers 不参与身份，故 17 条事件 event_id 全保留（下文对照证实）。

### 本轮新增（回归守卫，最小补丁）
在 `chordin_event_crawler/tests/m6/beijing/test_cnso_schedule_runtime.py` 新增：

```python
def test_detail_performers_exclude_bilingual_and_lecturer_text():
    dec = cnso.parse_schedule_detail(_fixture("detail_20261210.html"))
    assert dec.performers is not None
    for name in ("冯丹", "姚亮", "李成", "尹波", "马艳春"):
        assert name in dec.performers, name
    for token in ("Echo", "Trio", "Feng", "Yao", "Li Chen", "Guest", "Clarinet",
                  "Viola", "Yin Bo", "Ma Yanchun", "Lecturer"):
        assert token not in dec.performers, token
    assert "导赏" not in dec.performers
    assert "王纪宴" not in dec.performers
```

> 该测试同时对我用"中英同串（无换行）"结构复现的真实失败形态做了断言验证（PASS），证明修复对分页结构与坍缩结构均稳健。

---

## 2. 验证（第三阶段）

### 2.1 performers 相关针对性测试
`test_cnso_schedule_runtime.py`（含新增回归测试）单独通过：

```
PYTHONUTF8=1 python -m pytest chordin_event_crawler/tests/m6/beijing/test_cnso_schedule_runtime.py -q
17 passed in 0.24s   # 4 ← 5（+1 回归）
```

### 2.2 CNSO 相关测试（adapter + schedule runtime）
```
PYTHONUTF8=1 python -m pytest chordin_event_crawler/tests/m6/beijing/test_cnso_adapter.py chordin_event_crawler/tests/m6/beijing/test_cnso_schedule_runtime.py -q
17 passed in 0.24s   # 12 + 5
```

### 2.3 全量套件基线
```
PYTHONUTF8=1 python -m pytest chordin_event_crawler/tests/ -q
2 failed, 1536 passed, 3 skipped
```
- 相对改动前（1535 passed）新增 1 passed = 新增回归测试。
- 2 个失败为**既有、范围外**（与本任务无关，改动前即失败）：
  1. `test_m4_s4_s2_read_current.py::test_success_via_frozen_publisher`（冻结发布层，见 M-memo 既有 frozen_publisher 失败）
  2. `test_source_provenance.py::test_ncpa_carries_verified_concert_hall_url`（NCPA source_url `ycxm/`→`ycgp_220/`，M6 已知变更所致）
- 3 skip 为既有。

### 2.4 修复后真实 Runtime（独立输出目录，未覆盖正式交付）
新目录：`._m7_cnso_schedule_runtime_verify/`（offline + real 各含独立 audit NDJSON + SQLite），与 Codex 的 `check`/`final` 目录完全分离；**未触碰 `current_run.json`、未发布正式交付**。以 `--today 2026-11-29` 复现 Codex 投影基线，保证同口径对照。

**离线 fixture Runtime**
```
MODE: OFFLINE; pages_scanned=8; events=4; page_errors=0
REBUILD_STATUS=OK observations=4 events_projected=4
```
12-10 performers：`回声三重奏：冯丹、姚亮、李成；特邀单簧管：尹波；特邀中提琴：马艳春`（清洁，无英文尾）。（离线仅含 fixture 收录的 4 场：12-10/12-18/01-23/02-21。）

**真实 Runtime（验收）**
```
MODE: REAL; pages_scanned=8; events=17; page_errors=0
RUN_ID: 7a21c6edb5c94f369fcdc28a058e3eee
```
- **17 场 / 0 页面错误**，与 Codex 基线完全一致。
- **12-10 performers 已清洁**：
  - 收紧前（Codex 21:06）：`回声三重奏：冯丹、姚亮、李成 Echo Trio: Feng Dan, Yao Liang, Li Chen；特邀单簧管：尹波 Guest Clarinet: Yin Bo ...`
  - 收紧后（本轮复跑）：`回声三重奏：冯丹、姚亮、李成；特邀单簧管：尹波；特邀中提琴：马艳春`
- `REBUILD_STATUS=OK observations=17 events_projected=17`；`crawl_runs.outcome=ok_with_output`。

### 2.5 17 条投影对照（真实，逐场）
与 Codex 真实基线（`._m7_cnso_schedule_runtime_final/real-audit/…e3a4….ndjson`）对照：

| 项 | 结果 |
|---|---|
| 事件数 | 双方均 17 |
| 丢失（Codex 有、本轮无） | **无**（`[]`） |
| 新增（本轮有、Codex 无） | **无**（`[]`） |
| event_id 差异 | **无**（17/17 全部保留 → 修复未改变 Event identity） |
| data_status 分布 | VERIFIED 3 / NEEDS_CHECK 14 |
| music_scope 分布 | CLASSICAL 10 / None 7 |

**三条目标场次状态（本轮真实 run）**

| 场次 | 状态 |
|---|---|
| 2026-12-10 星隅和鸣（回声三重奏×莫扎特） | `VERIFIED` / `CLASSICAL` / 19:30 / performers 已清洁 |
| 2027-01-23 弦续红楼 乐聆马勒 | `NEEDS_CHECK` / `CLASSICAL` / 时间未知（详情页无明确开场时间，如实） |
| 2027-02-21 柴科夫斯基经典作品 | `NEEDS_CHECK` / `CLASSICAL` / 时间未知 |

三条目标场次均存在且未被意外丢失；12-10 的 `start_time=19:30`、`music_scope=CLASSICAL`、`data_status=VERIFIED` 与 Codex 基线一致（projection 亦一致）。

---

## 3. 12-18「不朽之爱」分类问题代码路径结论（第四阶段）

### 目标
追踪 `2026-12-18 不朽之爱——陈美安与中国交响乐团音乐会` 曾出现的 `music_scope=None` / `data_status=NEEDS_CHECK` 发生在哪一层。

### 证据与代码路径
1. **原始 observation（CHECK 离线 run，早期 fixture 快照）**：12-18 为 `music_scope=None`、`data_status=NEEDS_CHECK`、event_id `7a25…`。该快照详情页**不含结构化曲目**（无作曲家人名/古典形式词），故落入 `classify` 的"不确定"分支。
2. **`pipeline/classify.py:132`**：`combined = program+performers+title`；标题「不朽之爱…陈美安与中国交响乐团音乐会」中 `乐团` 属 `GENERIC_FORM_WORDS`（非古典信号），无作曲家/形式词/乐器信号 → `has_classical=False`，亦无 `has_non_classical` → `return None`（spec §6 不确定不要猜）。**此为本层根因：数据证据缺失，非分类器缺陷**。
3. **`pipeline/validate.py:30-32`**：`music_scope not in MusicScope.ALL`（None）→ `data_status = DataStatus.NEEDS_CHECK`。**此为 NEEDS_CHECK 的直接赋值层**。
4. **后续真实/离线-final（supply 更新后的详情页）**：12-18 详情页现含曲目 `柴科夫斯基《罗密欧与朱丽叶》幻想序曲`（+瓦格纳《特里斯坦与伊索尔德》/里姆斯基-科萨科夫《天方夜谭》），`combined` 命中 `柴科夫斯基` ∈ `CLASSICAL_COMPOSERS` → `classify` → `CLASSICAL`；且 `start_time=19:30` 齐全 → `validate` → `VERIFIED`。event_id 稳定为 `2042…`（与 Codex 真实基线一致）。

### 结论
- `music_scope=None` / `NEEDS_CHECK` 的成因是**某快照缺结构化曲目证据**（分类证据不足 → 如实回退），发生在 `build_event → classify（返回 None）→ validate（强制 NEEDS_CHECK）` 链路，**不是** `classify`/`validate` 的缺陷，**不是**推荐规则或标题白名单问题。
- 现真实数据证据充分（曲目含柴科夫斯基），12-18 已如实解析为 `CLASSICAL` / `VERIFIED` / `is_recommendable=1`。**不存在需要保留为 NEEDS_CHECK 的遗留缺口**。
- 按任务约束：**未修改推荐规则、未增加标题白名单、未创建第二条 Event、未自动合并来源**。分类层零改动。

### 附注：12-18 `performers='CNSO'`（范围外观察）
12-18 详情页没有命中角色行正则（无 `回声三重奏`/`特邀XXX` 标签行）→ `detail.performers=None` → `schedule_item_to_event` 回退到日程卡片 `shou_b1` 单元格，官方卡片该格书写为字面 `CNSO`。此值：
- 来自**日程卡片层**，非 Phase 2 目标"详情页角色行"；
- `performers` 不在 `REQUIRED_FOR_VERIFIED`（`pipeline/validate.py`），**不影响 VERIFIED**；
- 属官方原始文本如实落库。

按"只收紧详情页角色行 + 最小补丁 + 不扩大"边界，**本轮不改动此卡片层取值**，仅如实记录。

---

## 4. 工程边界合规

| 边界 | 状态 |
|---|---|
| Frozen Core（`models/event.py`、`pipeline/dedup.py`、`identity.py`、`event_diff.py`、`event_lifecycle.py`、`quality_flags.py`、`validate.py`） | **零改动** |
| Event V1.1 / identity / dedup / 推荐规则 | 零改动 |
| 不扩展 CPO / Wu / KAJIMOTO | 未触碰 |
| 不发布正式交付 | 未发布（真实 run 用隔离目录 `._m7_cnso_schedule_runtime_verify/`，未触碰 `current_run.json`） |
| 不编辑 Notion | 未编辑 |
| 最小补丁，不做无关重构 | 仅 1 个测试文件新增 1 条回归测试 + 独立验证目录 |

---

## 5. 修改文件清单（最终 diff，无 git 以文件系统为准）

**本轮 AI 改动（仅测试文件）：**
- `chordin_event_crawler/tests/m6/beijing/test_cnso_schedule_runtime.py`
  - 新增 1 条测试 `test_detail_performers_exclude_bilingual_and_lecturer_text`（断言中英双语尾与 `导赏` 讲师行被剥离、五名演出者保留）。

**本轮新增验证产物（独立目录，不影响正式交付）：**
- `._m7_cnso_schedule_runtime_verify/offline-audit/cnso-*.ndjson`、`offline.sqlite`
- `._m7_cnso_schedule_runtime_verify/real-audit/cnso-7a21…e3ee.ndjson`、`real.sqlite`

**Codex 原已存在（本轮未改）的 CNSO 接入代码：**
- `chordin_event_crawler/sources/cnso.py`（含 21:07 的 performers 值域收窄修复）
- `scripts/m6/beijing/run_cnso.py`、`scripts/m6/beijing/cnso_smoke.py`
- `chordin_event_crawler/tests/m6/beijing/test_cnso_adapter.py`、其余 4 条 schedule runtime 测试
- `chordin_event_crawler/fixtures/cnso/`（schedule_page_1/_8 + detail_20261210/20261218/20270123/20270221）
- Codex 输出目录 `._m7_cnso_schedule_runtime_check/`、`._m7_cnso_schedule_runtime_final/`（保留不回退）

**本报告：**
- `M7_CNSO_SCHEDULE_RUNTIME_INTEGRATION.md`

---

## 6. 验收口径

- **真实 Runtime（非离线冒充）**：真实采集 2026-11-29，`MODE: REAL`，17 场 / 0 页面错误，`REBUILD STATUS=OK`。✔
- **12-10 performers 已清洁**（英文双语尾、讲师行均被剥离，演出者全保留）。✔
- **17 条投影无丢失、无新增、event_id 17/17 保留**，三条目标场次（12-10 / 01-23 / 02-21）均在。✔
- **真实与离线分开报告**（见 2.4）。✔
- **未覆盖正式交付目录 / current_run.json 指针**。✔
- 遗留：12-18 卡片层 `performers='CNSO'` 为范围外观察，未处理（如后续需清理，另行立项）。
