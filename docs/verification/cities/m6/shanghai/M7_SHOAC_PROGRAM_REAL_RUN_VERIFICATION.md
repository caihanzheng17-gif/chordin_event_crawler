# M7_SHOAC_PROGRAM_REAL_RUN_VERIFICATION — SHOAC Program 真实运行验证与候选监测

- 日期: 2026-12-02（当天实时目录，today=2026-12-02, Asia/Shanghai）
- 前置: M6_SHOAC_PROGRAM_BEHAVIOR_VERIFICATION.md（代码验收 + 逐字段 A/B 行为验证）、M6_SHOAC_PROGRAM_REAL_RUN_VERIFICATION.md
- 类型: 只读真实验证 + 单候选受控真实运行（网络低频，每个 project 详情恰好一次）
- 状态: **找到合格候选并完成受控真实验证**；**未发布正式交付**
- 结论: 非 NO_QUALIFYING_LIVE_SAMPLE — 命中 1 个全条件合格项目，已闭环验证 program→Event→M4→分类/推荐

## 1. 检查的真实项目

今日实时 Discovery（`shoac.fetch_discovery()`，1 次 POST）返回 **48 个在售项目**（含 音乐会/舞蹈·舞剧/戏剧/演唱会）。

对其中 **8 个高可能性古典乐音乐会候选**做受控筛选（每个 `show-detail` + `project-detail` 恰好各 1 次，共 16 次请求；不重复）：

| projectId | 标题 | 场次首日 | ticket=售票中 | projectDesp 曲目 |
|---|---|---|---|---|
| 1327252860344905728 | 指尖的哲思·葛灏钢琴独奏 | 2026-12-19 | ✔ | ✘ prog_len=0 |
| 1317466600015687680 | 贝多芬《命运交响曲》 | 2026-12-13 | ✔ | ✘ prog_len=0 |
| 1317443272496410624 | 《当巴赫遇见海顿》合唱与管弦乐 | 2026-12-06 | ✔ | ✘ prog_len=0 |
| 1296111751408668672 | 竖琴与萨克斯二重奏 | 2026-12-13 | ✔ | ✘ prog_len=0 |
| **1321484064917864448** | **拉赫玛尼诺夫之夜** | **2026-12-03** | **✔** | **✔ prog_len=329** |
| 1217826798790668288 | 巴赫×苏轼 匡俊宏吉他独奏 | 2026-12-05 | ✔ | ✘ prog_len=0 |
| 1309489906832551936 | 海上雅乐·岁末听弦 古琴二胡琵琶 | 2026-12-26 | ✔ | ✘ prog_len=0 |
| 1327590216075751424 | 黄蒙拉和朋友们冬季音乐会 | 2026-12-30 | ✔ | ✘ prog_len=0 |

7/8 的 `extract_program` 返回空（projectDesp 无 `演出曲目`/`曲目` 独立标题块，或曲目未结构化）→ 违反条件 4。

## 2. 合格候选

**`1321484064917864448` 拉赫玛尼诺夫之夜** — 五项条件全部满足：

1. **未来**：2026-12-03（today+1）✔
2. **明确具体 session/场次**：show-detail `showInfoDetailList` 1 条具体 19:30 场㝋（上海东方艺术中心/东方音乐厅）✔
3. **票态 ON_SALE**：`showStatusName=售票中`（既有映射→`ticket_status=ON_SALE`）✔
4. **projectDesp 含明确曲目**：329 字真实曲目（CN+EN）：
   - 拉赫玛尼诺夫：帕格尼尼主题狂想曲 Op.43
   - 拉赫玛尼诺夫：第三钢琴协奏曲 Op.30
   - 拉赫玛尼诺夫：第二钢琴协奏曲 Op.18
5. **详情可正常获取**：show-detail + project-detail 两接口均 HTTP 200 成功解析 ✔

未放宽任何条件（无 NEEDS_CHECK/UNKNOWN/无场次样本）。

## 3. 完整链路（受控真实运行）

用一次性驱动 `scripts/verify_shoac_program_real.py`（复用 `sources.shoac` + `pipeline.audit_log`/`sqlite_store` 冻结块，不改任何既有文件；每个端点恰好一次）执行：

```
fetch_show_detail(pid) + fetch_project_detail(pid, ONCE)
  -> extract_program -> parse_show_detail_to_events(program=…)
  -> audit_log.start(header-first) -> append -> finish
  -> sqlite_store.rebuild  +  M4(run_m4_s3_recommendations) 消费
```

### 3.1 受控真实运行（._m7_shoac_program_verify_real, RUN_ID 6a4dd34c）
```
PROGRAM       : present
EVENTS_RECORDED: 1
  2026-12-03 19:30 | 上海东方艺术中心/东方音乐厅 | scope=CLASSICAL status=VERIFIED ticket=ON_SALE program=True
REBUILD_STATUS=OK  runs_rebuilt=1 observations=1 events_projected=1
```
- NDJSON 完整性：`run_header(STARTED)` 先写 → event → `run_meta(ok_with_output)`（State C）。
- **program 真实进入 Event**：`e.program` 非空（329 字真实曲目）。
- **performers=None**（不抽取，符合边界）。
- **票态/分类规则未改**：ticket=ON_SALE（源端 售票中 如实）、scope=CLASSICAL（classifier 如实）、status=VERIFIED。

### 3.2 M4 消费（run_m4_s3_recommendations, ._m7_shoac_program_m4）
manifest：`rebuild=PASS, run_id_conflicts={}, cross_source_fid_groups=0, recommendable_rows=1, status_counts={"INCLUDED":1}, on_sale_subset_count=1`。

CSV 该行（event_id `feeda05873692f62`）：
```
source=SHOAC  evidence=REAL_RUNTIME  date=2026-12-03 19:30
venue=上海东方艺术中心 venue_hall=东方音乐厅
music_scope=CLASSICAL data_status=VERIFIED ticket_status=ON_SALE
program=<真实拉氏三首曲目，329字>  performers=<空>
recommendation_status=INCLUDED  ticket_label=来源报告可售  ticket_saleable=True
source_url=https://www.shoac.com.cn/detail?projectId=1321484064917864448  ticket_price=¥50-1088
```
→ **M4 完整消费**：program 进入 Recommendable 行、事件 INCLUDED（窗内）、且在**可购子集**（ON_SALE）。

## 4. 结论
- 找到满足全部条件的候选，**非 NO_QUALIFYING_LIVE_SAMPLE**。
- program 真实注入 Event 并被 M4 消费；分类=CLASSICAL、推荐=INCLUDED、可购=ON_SALE。与既有 behavior 验证（A/B）结论一致（program 提升 is_info_rich，不改变 F-id/推荐资格判定方向）。

## 5. 本轮改动
- **改代码**：无（未改 `sources/shoac.py`、Frozen Core、推荐、分类器、票态、identity、dedup）。
- **新增文件（验证用一次性驱动）**：`scripts/verify_shoac_program_real.py`（受控单候选真实运行的驱动；复用冻结块，不改既有文件）。
- **新增 fixture**：无。
- **正式交付 / current_run.json / 历史归档**：未动、未发布、未覆盖。
- 只读性质：未重复高频请求；每个相关 project 的详情恰好一次。

## 6. 下一次真实验证触发条件
- 当前一个合格样本已闭环。后续可再验证的触发条件：实时目录出现**新的 full 条件古典乐音乐会**（尤其曲目结构化进 projectDesp 的）时，可用同一驱动再做一次，观察 program 覆盖率与 INCLUDED 计数是否随目录变化。
- 若需量化整体 program 覆盖率，应在目录非空时段对全部 音乐会 类别做一次性全量 `run_shoac --real`（会请求全部项目，需一次性授权，非本次边界）；本次按“单候选受控验证”执行。
