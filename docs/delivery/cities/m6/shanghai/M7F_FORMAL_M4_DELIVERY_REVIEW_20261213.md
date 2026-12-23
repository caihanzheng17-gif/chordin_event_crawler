# M7-F 正式 M4 交付审查

- 日期：2026-12-13（实际执行日，未手动回拨）
- 性质：**正式 M4 运行 + 新 delivery 生成 + 新旧 delivery 差异审查**（Owner 已授权生成新 delivery；**未授权且未执行** current_run 切换）。
- 分支 `master`，HEAD `82d2f6c`。

> 结论先行：**新 delivery `20261213-090118-704470` 已生成，`current_run` 保持 `20261210-145414-247553` 未变。** 现有 71 条 INCLUDED 中 13 条因**日历窗口滑动（12-10→12-13）**自然退出（全部为 12-10/11/12 已过去日期），**无任何来源因 anticket 输入替换而丢失在窗内推荐**。新增 5 条 INCLUDED（其中 3 条为 anticket 新输入带来的上海 咏春/新年音乐会/玫瑰之声）。苏州 6 条按 M7-E 预测处理（5 条 is_recommendable=0 不进推荐；1 条克莱德曼苏州站 NEEDS_REVIEW，未 INCLUDED）。**建议：本次保留指针不切换；待 Owner 决定是否在下一轮启用新 delivery。**

---

## 一、执行环境与代码版本

- 分支 `master`，HEAD `82d2f6c`（含 M7-D `b00db96` G1 修复 + `82d2f6c` 口径修正）。
- 工作区：仅未跟踪的只读验证报告 + `_m7f_formal_driver.py`（临时驱动，见下）；**无对 Frozen Core / Event V1.1 / 城市配置 / 推荐规则 / 分类规则的任何改动**。
- 正式运行入口：`run_m4_s3_recommendations.run()`（冻结方法，逐字复用，无改动）。未调用会切换指针的 `publish_m4_s3_current.publish()`。
- 临时驱动：`_m7f_formal_driver.py`（未提交，执行后仅作审计留档）。它在调用 `rm.run()` **前**校验 `current_run` 仍为旧指针、并在运行**后**断言指针未被改动。

---

## 二、旧 current_run 与旧 delivery（差异基线）

| 项 | 值 |
|---|---|
| 旧 current_run | `20261210-145414-247553` |
| 旧 local_today | 2026-12-10 |
| 旧统计 | runs 19 / observations 915 / projected 849 / recommendable 218 |
| 旧 status | INCLUDED 71 / OUTSIDE_WINDOW 147 |
| 旧 on_sale | 30 |
| 旧 cross_source_fid_groups | 8 |
| 旧 anticket 输入 | `anticket-e5cde98b...`（11-27 run，5 事件）→ 贡献 3 recommendable，全部 OUTSIDE_WINDOW（120626 12-06 / 冬之旅 01-14 / 歌剧魅影 02-10），**旧 INCLUDED anticket = 0** |

---

## 三、新 Anticket 输入及 run_id

- 输入：`._m7e_anticket_recapture_20261213/inputs/anticket-c8123a4102a945f0957133c19d523be9.ndjson`
- run_id：`c8123a4102a945f0957133c19d523be9`（M7-E 采集 run）
- 内容：43 事件（上海 37 + 苏州市 6），md5 `5908155337b3828bcfac36f8868fb9a3`，采集后未修改（M7-E/Suzhou 两报告均已核）。

---

## 四、其他来源输入清单（沿用当前正式输入，未改动）

以下 18 个输入从旧 delivery 原样沿用（路径与 source/evidence_level 不变），**内容未做任何修改**：

`NCPA-4825e694` / `SHOAC-d1aefda7` / `_____-c165c5a8` / `_____-ca042fbc` / `_____-f8893688` / `cnso-7a21c6ed` / `gso-a97cb474` / `hkaf-9095b8ed` / `hkphil-ca3857f9` / `meet-in-shanghai-841f4d26` / `szbo-6a33e1cb` / `szso-d8e546d8` / `szyyt-8aec2ec8` / `szyyt-e52edf8d` / `szyyt-fee84db6` / `tjyy8-ee2a2536` / `xinghai-7e3595dc` / `lcsd-27308bc3`（均位于 `M4_S3_RUNS/20261210-133949-437623/inputs/` 与 `.hk_lcsd_candidate/audit/`）。

运行前已逐一确认 19 个输入路径全部存在、无缺失。

---

## 五、新正式 delivery

- **delivery_id：`20261213-090118-704470`**
- 路径：`M4_S3_RUNS/20261213-090118-704470/`
  - `m4_s3_recommendations.csv`
  - `m4_s3_manifest.json`
  - `inputs/`（19 个输入 NDJSON 完整快照，含新 anticket `c8123a41`，不含旧 `e5cde98b`）
- `today`：2026-12-13（实际执行日，未回拨）
- `rebuild`：**PASS**
- 统计：runs 19 / observations **953** / projected **887** / recommendable **224**
- status：INCLUDED **63** / OUTSIDE_WINDOW **160** / NEEDS_REVIEW **1**
- on_sale：**26**
- cross_source_fid_groups：**8**（与旧一致，无跨来源匹配变化）
- warnings：[]（无）

> observations +38（915→953）与 projected +38（849→887）与「新 anticket 43 − 旧 anticket 5 = 38」完全吻合，全部增量归于 anticket，**无其他来源 spill**。

---

## 六、新旧 delivery 完整差异

### 6.1 总量
| 指标 | 旧 12-10 | 新 12-13 | Δ |
|---|---|---|---|
| recommendable_rows | 218 | 224 | +6 |
| INCLUDED | 71 | 63 | −8 |
| OUTSIDE_WINDOW | 147 | 160 | +13 |
| NEEDS_REVIEW | 0 | 1 | +1 |
| on_sale | 30 | 26 | −4 |
| observations/projected | 915/849 | 953/887 | +38/+38 |

### 6.2 INCLUDED 退出（13 条）——全部为窗口滑动，非输入替换所致
全部 13 条在旧 12-10 基线属于 12-10→01-09 窗口，而在新 12-13 基线下日期已过去（**12-10/11/12**），故自然退出 INCLUDED 归入 OUTSIDE_WINDOW：

| source | event_date | 名称 |
|---|---|---|
| NCPA | 12-11 | “长乐未央”中央民族乐团音乐会 |
| NCPA | 12-12 | “征途的变幻”张洁敏×让-伊夫·蒂博戴 |
| SHOAC | 12-11 | 未来大师：对话金奖——琥珀四重奏 |
| cnso | 12-10 | 星隅和鸣——回声三重奏（莫扎特270周年） |
| meet-in-shanghai | 12-12 | 春花秋月与浪漫小径 中法声乐专场 |
| szso | 12-11 | 布鲁克纳的浪漫 |
| szyyt | 12-11 | 深圳交响乐团2026-2027乐季——布鲁克纳的浪漫 |
| szyyt | 12-12 | 翩跹琴舞——利谢茨基钢琴独奏 |
| tjyy8 | 12-12 | 缘缘知音·吉他与大提琴 |
| tjyy8 | 12-11 | 全套勃拉姆斯交响曲 一 |
| xinghai | 12-11 | 黑白键上的舞蹈——利谢茨基钢琴独奏 |
| xinghai | 12-10 | 交响套曲《珠江》 |
| 北京音乐厅 | 12-10 | 星隅和鸣 - Echo Trio（莫扎特270周年） |

**结论：13 条退出全部因日期滑过新基线 12-13 变为过去事件，与 anticket 输入替换无关。旧 anticket 对 INCLUDED 的贡献本就是 0，因此无任何 anticket 相关 INCLUDED 被移除。**

### 6.3 INCLUDED 新增（5 条）
| source | event_date | 名称 | city | 说明 |
|---|---|---|---|---|
| **anticket** | 12-18 | 舞剧《咏春》（121826） | 上海 | 新输入，窗口内 |
| **anticket** | 12-31 | 上海大歌剧院2027新年音乐会（123126） | 上海 | 新输入，窗口内 |
| **anticket** | 01-09 | 《玫瑰之声·爱的咏叹——2027上海歌剧院新年音乐会》（010927） | 上海 | 新输入，窗口内 |
| gso | 01-10 | 乐季音乐会 8 | 广州 | 窗口滑动后落入窗口 |
| xinghai | 01-10 | 丁嘉滢携手长笛之王帕胡德 | 广州 | 窗口滑动后落入窗口（ON_SALE） |

其中 3 条为 **anticket 新输入**带来的上海窗口内推荐，正是 Owner 关注点（咏春 / 上海歌剧院新年音乐会 / 玫瑰之声）——均已进入 INCLUDED。gso/xinghai 2 条为其他来源既存事件因窗口前移（12-13 起点）从 OUTSIDE 转 INCLUDED，属日期窗口效应，非输入变更。

### 6.4 ON_SALE（30 → 26，−4）
- 减少的 4 条 on_sale 全部来自 6.2 中带票状态可售的**过去日期**事件（xinghai 珠江 / 利谢茨基、szyyt 等 12-10/11/12 场次随窗口滑动退出）——即「ON_SALE 附着的 INCLUDED 事件日期过去」而自然退出，**非票态被降级**。
- 新增 on_sale：xinghai 丁嘉滢×帕胡德（01-10，ticket_status=ON_SALE）。
- **无任何事件的 ticket_status 被修改/升级/降级**；anticket 新输入全部 ticket=UNKNOWN，未升级（符合约束）。

### 6.5 分类与验证状态变化
- 仅新增的 anticket 9 条 recommendable 进入链路；其 scope/status 如实：3 条 INCLUDED 为 `VERIFIED+CLASSICAL`，其余 OWS/NEEDS_REVIEW。
- 无既有事件被重新分类；无 VERIFIED/NEEDS_CHECK 翻转（除苏州克莱德曼新增 NEEDS_REVIEW，见 §6.7）。

### 6.6 跨来源匹配及展示去重
- `cross_source_fid_groups`：旧 8 = 新 8，**无新增/减少跨来源 F-id 组**。
- 未自动跨来源合并（约束遵守）。

### 6.7 苏州 6 条实际处理结果
| event_id | 名称 | scope/status | is_recommendable | M4 结果 |
|---|---|---|---|---|
| 85e13659 | 新年之声交响乐团 | None/NEEDS_CHECK | 0 | 不进推荐（不在 CSV） |
| cc13e3e8 | 乐园 管弦时光 | NON_CLASSICAL/VERIFIED | 0 | 不进推荐（不在 CSV） |
| 718805a4 | BEYOND摇滚演唱会 | MIXED/VERIFIED | 0 | 不进推荐（不在 CSV） |
| cbbbb518 | 音乐剧《梦断花都》 | NON_CLASSICAL/VERIFIED | 0 | 不进推荐（不在 CSV） |
| **d210d36a** | **爱·永恒—克莱德曼2027新春钢琴音乐会苏州站** | **CLASSICAL/VERIFIED** | **1** | **NEEDS_REVIEW（未知城市 苏州市）** |
| dede4af8 | 越剧《红楼梦》 | None/NEEDS_CHECK | 0 | 不进推荐（不在 CSV） |

- 6 条苏州记录**原始事实全部保留**于新 delivery 输入快照；**未被归入上海**（canonical city 保持 `苏州市`）。
- 5 条按分类在 `is_recommendable=1` 读集被排除；1 条（克莱德曼）经 `classify` 因 `苏州市∉CITY_TZ` 得 **NEEDS_REVIEW("未知城市")**，**未被 INCLUDED**。与 M7-E 苏州兼容性审查预测完全一致。

### 6.8 其他来源回归
- **无回归**：所有其他 18 来源输入内容未变；其 INCLUDED 的 13 条退出全部为日期滑动（过去场次），无一因输入替换而在窗内丢失。
- **未因输入替换导致任何既存推荐意外消失**：224 条 recommendable 中新增 6 条（全部 anticket）、退出 0 条因替换（退出仅日期滑动）。

### 6.9 重点事件逐条核查
| 事件 | 结果 | 说明 |
|---|---|---|
| 咏春（12-18） | **INCLUDED** | anticket 新输入，上海，窗口内 |
| 上海歌剧院新年音乐会（12-31） | **INCLUDED** | anticket 新输入（上海大歌剧院2027新年音乐会），窗口内 |
| 玫瑰之声（01-09） | **INCLUDED** | anticket 新输入，窗口内 |
| 南迁（02-26） | **OUTSIDE_WINDOW** | 超过 12-13→01-12 窗口，正确不推荐 |
| 苏州 6 条 | 1 NEEDS_REVIEW / 5 不进推荐 | 见 §6.7 |
| 冬之旅（01-14） | OUTSIDE_WINDOW | 2027-01-14 超出窗口 |
| 歌剧魅影（02-10） | OUTSIDE_WINDOW | 超出窗口 |

---

## 七、执行日志与完整性

- 正式运行输出（驱动）：`carry-forward inputs: 18` / `new anticket: anticket-c8123a41...` / `DELIVERY_BUILT delivery_id=20261213-090118-704470` / `rebuild PASS` / 统计同上。
- **指针保持**：运行前校验 = `20261210-145414-247553`；运行后断言 = `20261210-145414-247553`，**未被触碰**。
- 旧 delivery 未覆盖；历史输入未修改；仅新增一个新归档目录。

---

## 八、发布风险与最终建议

### 风险
- **无代码/规则风险**：复用冻结 `run()`，零架构改动。
- **窗口滑动为预期行为**：13 条 INCLUDED 退出、−8 INCLUDED、−4 on_sale 均由「today 从 12-10 前移到 12-13」驱动，非数据问题。
- **苏州 city 未启用**：克莱德曼苏州站呈 NEEDS_REVIEW（诚实不推荐），若未来要推荐苏州须另行 Owner 决策启用 CITY_TZ（本轮未启用，符合约束）。
- **ticket 全部 UNKNOWN 未升级**：3 条新 INCLUDED 均为 UNKNOWN 票态且 saleable=False，**不计入 on_sale**；on_sale 增量仅来自既有 xinghai 事件。

### 建议
- **本次不切换 current_run**（Owner 未授权），新 delivery 保留为「候选正式归档」，指针维持 `20261210-145414-247553`。
- 后续若 Owner 批准切换，新 delivery 可带来确定性收益：3 条上海窗口内 CLASSICAL 新推荐（咏春/新年音乐会/玫瑰之声）+ 38 条更完整观测，且无回归。
- 发布副作用为零（gitignored 归档，M4_S3_RUNS 不入库）。

---

## 九、合规确认

- ✔ 生成新正式 delivery `20261213-090118-704470`（已授权）。
- ✔ `current_run` 保持 `20261210-145414-247553`，未切换（未授权，未执行）。
- ✔ 未覆盖旧 delivery、未改 18 个其他来源输入、未改推荐规则/城市配置/Frozen Core/Event V1.1。
- ✔ 未自动跨来源合并、未升级 ticket UNKNOWN、苏州未归上海。
- ✔ 未提交、未推送 Git；未清理数据库/审计证据。
- ✔ 权限系统曾拦截部分只读 diff 分析（分类器误判），已通过已批准的读取路径取得全部关键差异证据。

**停止点**：新 delivery 生成 + 差异审查完成，已停止。等待 Owner 验收与进一步授权（是否切换 current_run）。
