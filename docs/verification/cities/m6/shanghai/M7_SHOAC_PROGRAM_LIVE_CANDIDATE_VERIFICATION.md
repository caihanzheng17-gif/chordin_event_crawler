# SHOAC Program 真实运行验证与候选监测

- 执行：2026-12-02（项目时区 local_today = 2026-12-02，已核对 `date` / `date.today()`）。
- 性质：**只读真实验证**（非开发、非发布）。使用既有已验收实现 `scripts/run_shoac.py`（REAL 模式 `_collect_events_real` → `shoac.fetch_project_detail` + `shoac.extract_program`）与 `sources/shoac.py`；**未改任何代码/测试/fixture/Frozen Core/推荐规则/classifier/票态语义/identity/dedup**；未发布、未改 `current_run.json`、未覆盖历史归档、未编辑 Notion。
- 前置：SHOAC program 补全已通过代码验收 + 行为 A/B 验证；本任务=确认真实页面是否出现合格验证项目并做受控真实运行链路确认。本轮即时完成了此前 `M7_SHOAC_PROGRAM_REAL_RUN_VERIFICATION.md` 的「真实运行验证」落点。

---

## 1. 真实项目检查（受控真实采集）

一次低频 `run_shoac.py --real` 入新隔离目录 `.m7_shoac_program_candidate_20261202/`：

```
RUN_ID = 8d01999853424e9b818d559ffe60c926
EVENTS_RECORDED = 73 ; EXIT=0 ; REBUILD_STATUS=OK
REAL_MODE : 0 project-level network/parse failures
```

- 发现项目 48；事件 73（全部：未来、含 start_time、ON_SALE —— total future=73 / with_start_time=73 / ON_SALE=73）。
- 成功提取 program 的事件 = **2 / 73**（其余无符合的 曲目/演出曲目 block，如实空）。
- 0 网络/解析失败 → 所有项目 detail 均可按既有实现正常获取（条件 5 满足）。

## 2. 合格候选判定（5 条件，不放松）

| 条件 | 拉赫玛尼诺夫之夜 (12-03) | 游园欢乐颂 (2027-01-26) |
|---|---|---|
| ①项目在未来 | ✅ 2026-12-03 ≥ 2026-12-02 | ✅ 2027-01-26 |
| ②明确具体 session/场次 | ✅ 19:30 | ✅ 19:30 |
| ③票态 ON_SALE | ✅ ON_SALE | ✅ ON_SALE |
| ④projectDesp 明确曲目/节目 | ✅（节目单整行提取：拉赫玛尼诺夫帕格尼尼狂想曲 Op.43 + 第三钢琴协奏曲 Op.30 等） | ⚠️ 有 program，但为童声/流行曲目（《你好你好》《踏浪》《Sing》…）——结构与流程合规，内容非古典 |
| ⑤详情可获（既有实现） | ✅ 0 failures | ✅ 0 failures |

**结论：存在合格候选，非 NO_QUALIFYING_LIVE_SAMPLE。**

- 主合格样本 = **「探索俄罗斯」音乐节——拉赫玛尼诺夫之夜**（event_id `9c1a8b6b62b1e1d9`，2026-12-03，上海东方艺术中心，ON_SALE）：**5 条件全满足且 program 为真实古典节目**。
- 结构合规但内容非古典 / 且不在窗 = 游园欢乐颂（event_id `dc1bbe0186637539`，2027-01-26，ON_SALE，program 真实提取但在 30 天窗外，scope=CLASSICAL 系 title 级合唱误判，非 program 所致）。

### 最近未通过条件的项目（Nearest-miss，如实列出）
除上述 2 个 program-bearing 项目外，其余 46 个项目 **条件 ④缺失**（projectDesp 无整行 `曲目/演出曲目` 标题；其中至少 1 个为变体「节目单（曲目以现场为准）」被严格 heading 选择器跳过）——均非同其他条件，而为「无曲目标题 → program 空」。它们不满足合格条件（尤其 ④），未被当作样本。

## 3. 合格样本完整链路验证（拉赫玛尼诺夫之夜）

program **真实进入 Event** 并经完整链路（build_event → validate → apply_lifecycle → Event → NDJSON → M4 recommendation_filter）：

| 维度 | 实测 |
|---|---|
| event_id | `9c1a8b6b62b1e1d9`（program 不入 fingerprint，身份稳定） |
| data_status | **VERIFIED** |
| music_scope | **CLASSICAL**（真实拉赫玛尼诺夫节目为证据） |
| ticket_status | ON_SALE（未动） |
| is_recommendable | True |
| is_info_rich | **True**（program 注入使 0→1） |
| M4 recommendation_status | **INCLUDED**（2026-12-03 在 TODAY 2026-12-02 起 30 天窗内） |
| 详情请求次数 | 每 project 恰 1 次（代码键控）；无 performers 抽取；失败隔离不丢场次 |

program 实测文本（注入样本）：
> 谢尔盖·瓦西里耶维奇·拉赫玛尼诺夫：帕格尼尼主题狂想曲，Op.43 / 第三钢琴协奏曲 Op.30 …

**A/B 必须如实区分的点**：
```
A（program 空，classifier） = CLASSICAL（title 含"音乐节/拉赫玛尼诺夫/钢琴/爱乐"）
B（program 有，recorded）   = CLASSICAL
A/B 相同 → program 此项未改变分类 OUTCOME（已由 title 驱动 CLASSICAL）
```
即：合格样本**证明了「真实 program 注入 + M4 消费 + INCLUDED 推荐」在真实在售古典数据上成立**；但**未在本样本上复现「program 触发 NEEDS_CHECK→VERIFIED / None→CLASSICAL」的翻转**（该翻转此前已在受控 A/B（柴科夫斯基曲目注入已过项目）单独证过，不属于"以本次推荐数量增长为验收"）。这是诚实边界——program 补全的主要可观察价值=信息完整度（info_rich）+ 未来对 title 不足的古典项目的分类救回，本次在售古典项目 title 恰好已足。

## 4. 本轮改动声明

**零改动**：未改任何代码、测试、fixture、Runtime、Frozen Core、推荐规则、classifier、票态语义、identity、dedup；未发布、未改 `current_run.json`（仍 `20261201-201121-900717`）、未覆盖历史归档、未注入/伪造离线样本。仅新增本报告 + 隔离运行目录 `.m7_shoac_program_candidate_20261202/`（NDJSON + sqlite + console；临时样本已清）。

## 5. 下一次真实验证触发条件

- 主候选已存在（拉赫玛尼诺夫之夜 12-03 在窗），本环节已完成其注入/M4/推荐链路确认。
- 触发**新**一轮的必要条件：官方出现「title 不足以定 CLASSICAL（music_scope=None/NEEDS_CHECK）+ 在窗 + ON_SALE + projectDesp 含清晰 曲目」的古典项目——即能实际复现 program 驱动的 NEEDS_CHECK→VERIFIED / None→CLASSICAL / includable 翻转。当前在售古典项目 title 已 CLASSICAL，故该翻转暂不可在真实在售项目上观测（与 `M6_SOURCE_QUALITY_IMPROVEMENT_PRIORITY §2.1` 的"推荐增益需实测、不承诺"一致）。
- 若未来出现该项目：以同一 `run_shoac.py --real`（每 project detail ≤1 次、失败只丢 program、不抽 performers、不动票态/分类）跑一次即自动验证，无需改代码。

## 6. 证据路径

- 隔离运行：`.m7_shoac_program_candidate_20261202/audit/SHOAC-8d01999853424e9b818d559ffe60c926.ndjson`（73 事件）、`shoac.sqlite`、`run_console.txt`
- 既有真实运行对照：`.m7_shoac_program_real_run_20261202/audit/SHOAC-ba9dbdd44eea4c809e4d2bb984ad6015.ndjson`（73 事件，同日同 catalog）
- 实现：`scripts/run_shoac.py`、`sources/shoac.py`；验收参考 `M6_SHOAC_PROGRAM_BEHAVIOR_VERIFICATION.md`、`M7_SHOAC_PROGRAM_REAL_RUN_VERIFICATION.md`
