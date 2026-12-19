# M7 南京江苏大剧院（NJSJY）正式 M4 集成与生产发布（2026-12-19）

- **交付**：南京 `njsjy`（江苏大剧院官方发现层）正式接入 M4 推荐链
- **Owner 授权**：2026-12-19 明确授权南京 NJSJY 正式集成及生产发布（含 current_run 切换）
- **正式运行 ID（delivery）**：`20261219-232234-462537`
- **指针**：`M4_S3_CURRENT/current_run.json` 已切换至 `20261219-232234-462537`
- **发布前指针**：`20261219-123041-396730`（24 源基线，完整保留于 `M4_S3_RUNS/`）
- **today**：`2026-12-19`（`local_today=2026-12-19`，`window_days=30`）
- 承接：M7-P1-A（来源完善+技术阻塞分析）、M7-P1-A-R（推荐阻塞定位+源特定最小修正+隔离验证）。本次为其**正式生产集成**。

---

## 一、正式运行结果（NJSJY 来源 REAL run）

`python scripts/run_njsjy.py --real --audit-dir _m7_njsjy_formal_20261219/audit --out _m7_njsjy_formal_20261219/njsjy.sqlite --today 2026-12-19`

| 指标 | 值 |
|---|---|
| RUN_ID | `5deebc617ce742dbbb68c88166a49428` |
| Event（历史门后 today=2026-12-19）| **16** |
| 日期范围 | 2026-12-20 ~ 2027-03-27 |
| music_scope | CLASSICAL **9** / None **6** / MIXED **1** |
| data_status | VERIFIED **10**（9 CLASS + 1 MIXED）/ NEEDS_CHECK 6（None-scope）|
| **is_recommendable（VERIFIED AND CLASSICAL）** | **9** |
| ticket_status | 16 全 **UNKNOWN**（不升级）|
| start_time / performers | 16 全 None（缺失字段诚实保留，不伪造、不阻断真实场次）|

> 依据 M7-P1-A-R 源特定最小修正（`sources/njsjy.py` 的 `_confirm_verified()`）：真实单日音乐厅
> CLASSICAL 场次在 date/city/venue/name 全真且 scope∈ALL 时确认 VERIFIED，start_time 作为可后补
> 字段不作为真实性硬门；**未触碰任何 Frozen Core / 全局 VERIFIED 契约**。MIXED 与 None-scope
> 场次不伪造 CLASSICAL，ticket 恒 UNKNOWN。

---

## 二、正式 M4 输出（25 源合并, today=2026-12-19）

`scripts/m7_njsjy_formal_publish_driver.py` carry-forward 基线 24 源 + 新增 njsjy 1 源
（evidence_level=REAL_RUNTIME，header source=njsjy）。

```
rebuild                  : PASS
runs_rebuilt             : 25
observations             : 920            （基线 904 → +16 = NJSJY 16 obs）
events_projected         : 910            （基线 894 → +16 = NJSJY 16 events）
recommendable_rows       : 209            （基线 200 → +9  = NJSJY 9 recommendable）
status_counts            : INCLUDED=79  OUTSIDE_WINDOW=120  NEEDS_REVIEW=10
on_sale_subset_count     : 29             （不变，NJSJY 全 UNKNOWN）
run_id_conflicts         : {}（无）
cross_source_fid_groups  : 10             （既有跨源收敛，非本任务新增）
```

**南京进推荐链**：正式 CSV 中 `source=njsjy` 共 **9 条 recommendable**（3 INCLUDED + 6
OUTSIDE_WINDOW），全为 CLASSICAL + VERIFIED + ticket=UNKNOWN。

### INCLUDED 3 条（当前 30 天窗口内）

| source | 日期 | 事件 | 覆盖分类 |
|---|---|---|---|
| njsjy | 2026-12-31 | 江苏大剧院2027新年音乐会 “璀璨迎新” 莫扎特之夜——江苏大剧院室内乐跨年音乐会 | CLASSICAL / VERIFIED / INCLUDED |
| njsjy | 2027-01-10 | 周末音乐会—郭志恒弹谈：巴赫《英国组曲》 | CLASSICAL / VERIFIED / INCLUDED |
| njsjy | 2027-01-15 | “致敬贝多芬”系列音乐会（一）——谭利华、谭小棠与江苏交响乐团音乐会 | CLASSICAL / VERIFIED / INCLUDED |

### OUTSIDE_WINDOW 6 条（出窗，真实可推荐但不在窗口内）

| source | 日期 | 事件 |
|---|---|---|
| njsjy | 2027-01-23 | 2027江苏省演艺集团民族乐团音乐季—丝竹传音·南传独奏家国风乐团与江苏省演艺集团民族乐团专场音乐会 |
| njsjy | 2027-02-19 | “致敬贝多芬”系列音乐会（二）——李心草与江苏交响乐团音乐会 |
| njsjy | 2027-02-20 | “国乐闹元宵”——无锡民族乐团元宵节音乐会 |
| njsjy | 2027-02-26 | 不止肖邦——彼得·雅布隆斯基钢琴独奏音乐会 |
| njsjy | 2027-03-07 | “弦键芳华”——黄滨、史博阳小提琴钢琴奏鸣曲音乐会 |
| njsjy | 2027-03-27 | “乐圣的棱镜”——孔嘉宁钢琴独奏音乐会 |

### 未进入推荐的场次（7 条，正确处理）

- **6 条 None-scope**：音乐范围未确认 → NEEDS_CHECK → 不可推荐（不伪造 CLASSICAL）。
- **1 条 MIXED**（《一路“声”花》2027南京新年流行合唱音乐会，2027-01-01）：VERIFIED 但
  `music_scope=MIXED` → 符合 `VERIFIED + CLASSICAL` 门槛外，**不可推荐**（不自动升级为 CLASSICAL）。

> 与隔离验证基线（M7-P1-A-R）**完全一致**：3 INCLUDED + 6 OUTSIDE + 7 不可推荐（6 None +
> 1 MIXED）。正式运行结果未为匹配基线做任何人工修改。

---

## 三、其他城市回归（零异常）

以 **today=2026-12-19** 固定，逐行对比「基线 24 源」与「25 源（+NJSJY）」两次 rebuild 的非 NJSJY 行：

| 指标 | 24源 only | 25源（+NJSJY）| NJSJY 贡献 |
|---|---|---|---|
| 非 NJSJY recommendable 行 | 200 | 200 | 0（键集合完全一致）|
| INCLUDED（非NJSJY）| 76 | 76 | 0 |
| OUTSIDE_WINDOW（非NJSJY）| 114 | 114 | 0 |
| NEEDS_REVIEW | 10 | 10 | 0 |
| on_sale | 29 | 29 | 0（NJSJY 全 UNKNOWN）|

→ **非 NJSJY 的 200 行键完全相同、无任何字段差异（recommendation_status/is_recommendable/
music_scope/data_status/ticket_status 全一致）**。南京接入不改变任何既有城市推荐数据；
净增量 +3 INCLUDED / +6 OUTSIDE 全部来自 NJSJY。**其他城市零回归**。

---

## 四、身份去重 / 不可推荐保护 / 字段诚实

- **跨源身份**：`cross_source_fid_groups=10`（既有 25 源跨源重复收敛，非本任务新增）；NJSJY
  无跨源权威合并，未发生自动跨来源合并。
- **不可推荐保护**：7 条（6 None + 1 MIXED）未进入推荐行；MIXED 未因字段补全变 CLASSICAL。
- **字段诚实**：`start_time`/`performers` 保持 None；`program` 为发现层 title 回填（既有行为）；
  `ticket_status=UNKNOWN` 恒不升级、on_sale 计 0；未手工修改生产推荐结果。

---

## 五、验收对照

| 验收项 | 结果 |
|---|---|
| NJSJY 正式接入 M4 | ✅ 是（25 源含 njsjy，REAL run 可追溯 run_id `5dee…`）|
| 正式 run 产生可追溯南京事件 | ✅ 16 场；ndjson 证据已入 `M4_S3_RUNS/20261219-232234-462537/inputs/` |
| 事件身份/日期/城市/场馆/标题真实 | ✅ 江苏大剧院/音乐厅/南京，官方发现层第一方数据 |
| VERIFIED / CLASSICAL 分类 | ✅ 9 条 CLASSICAL+VERIFIED recommendable |
| INCLUDED / OUTSIDE_WINDOW / NEEDS_REVIEW | ✅ 3 / 6 / 0（NJSJY 无 NEEDS_REVIEW）|
| 缺失字段按规则保留 None | ✅ start_time/performers 全 None |
| ticket_status 仍为 UNKNOWN | ✅ 16/16 |
| 南京以外城市无非预期变化 | ✅ 非 NJSJY 200 行 0 差异 |
| 推荐符合 VERIFIED+CLASSICAL | ✅ MIXED/None 未入推荐 |
| current_run 已切换 | ✅ 指向 `20261219-232234-462537` |

---

## 六、测试与回归

- NJSJY 专项：`tests/test_njsjy_adapter.py` → **14 passed**。
- M4 相关：`tests/test_m4_s3_recommendation_filter.py` → **32 passed**。
- 全量：**2174 passed / 3 skipped**（3 个 skip 为既有 Windows symlink 权限，与本交付无关）。
- 本条代码改动仅新增正式发布 driver（`scripts/m7_njsjy_formal_publish_driver.py`，纯组装、
  调用冻结 publish 接缝），无业务逻辑改动，故既有测试数不变、零回归；NJSJY 源特定 VERIFIED
  判定与不可推荐场次处理已由 M7-P1-A-R 的 14 项测试覆盖。

---

## 七、数据写入与指针切换

- **发布前 current_run**：`20261219-123041-396730`（已于发布前记录）。
- **发布后 current_run**：`20261219-232234-462537`（`local_today=2026-12-19`,
  `window_days=30`）。
- **切换方式**：`publish_m4_s3_current.publish()` 冻结接缝，仅 PASS run 才原子
  （`os.replace`）更新指针；本次 `rebuild=PASS`（§二），指针已切换并再次读取验证（§五）。
- **旧 delivery 保留**：`M4_S3_RUNS/20261219-123041-396730/` 完整未删未覆盖，可按需回滚。
- **未覆盖/删除任何旧生产 run**。

---

## 八、Git 交付

- 本任务代码与文档作为单一发布提交（见交付日志），配合此前提交 `ce3cfff`/`6530a3e`
  （M7-P1-A-R 收尾）一并推送至 `origin/master`。
- 提交清单 / hash / 远端同步状态见最终交付记录（若网络恢复则已 push；如网络不可达则如实标注
  "本地提交完成、远端同步未完成"）。
- 隔离运行产物（`_m7_njsjy_formal_20261219/`、`M4_S3_RUNS/*`、`M4_S3_CURRENT/*`）为正式
  数据/运行产物，**不入 Git**。

---

## 九、回滚依据

- 旧指针 delivery `20261219-123041-396730` 完整保留于 `M4_S3_RUNS/`；如需回滚，将
  `M4_S3_CURRENT/current_run.json` 指回旧 delivery 即可（未删除、未覆盖任何历史归档）。
- 正式 delivery `20261219-232234-462537/inputs/` 含 25 个源 NDJSON 的不可变审计副本
  （含 `njsjy-5deebc…ndjson`）。
