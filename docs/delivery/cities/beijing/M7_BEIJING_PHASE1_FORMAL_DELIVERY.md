# M7 北京第一阶段正式交付：CNSO 纳入 M4 正式链路

- 日期：2026-12-01
- 性质：**正式交付准备与发布**（非来源建设审计、非架构设计）
- 机制：沿用现有 `publish_m4_s3_current.py` 标准流程，将 CNSO REAL NDJSON 显式增加为第 11 个正式输入；无非平行发布流程、无代码改动。

---

## 1. 结论

**北京第一阶段正式交付完成，当前正式指针已经从 `20261127-231338-240598` 切换到 `20261201-201121-900717`。**

- CNSO 新增 **3 条可推荐记录**（2026-12-10 / 12-18 / 12-26，均 VERIFIED + CLASSICAL，19:30，INCLUDED）正式进入交付 CSV。
- CNSO 其余 **14 条 NEEDS_CHECK 未进入推荐**。
- 上海、北京既有、深圳推荐数据与上一正式交付逐条一致，**无非预期变化**。
- 所有 Task 4 发布条件满足，指针已原子切换，历史交付全部保留。

---

## 2. 本次正式交付 Run ID

- **delivery_id：`20261201-201121-900717`**
- 归档目录：`M4_S3_RUNS/20261201-201121-900717/`
- `current_run.json` 已更新（原子 `os.replace`）指向该交付。

## 3. 是否更新 current_run.json

**是。** 四项发布条件全部满足后切换：
- 正式 rebuild = PASS
- CNSO 3 条推荐记录确认
- 上海/北京既有/深圳无疑似无序变化
- manifest / CSV / observation 一致
- 交付读取路径验证通过

切换前指针 `20261127-231338-240598` 及其历史归档均保留、未覆盖、未删除。

## 4. 正式输入清单及 CNSO 输入路径

共 **11 个**输入，全部 `evidence_level=REAL_RUNTIME`：
| # | source | 输入路径 |
|---|---|---|
| 1 | SHOAC | `.m7_shoac_integrate_run_20261126_221719/inputs/SHOAC-d1aefda7f15d4d4bb3a4088bbf496f58.ndjson` |
| 2 | meet-in-shanghai | `.m6_leyou_detail_formal_20261127/audit/meet-in-shanghai-841f4d269da24eac94ee8963071258a7.ndjson` |
| 3 | anticket | `.m7_anticket_integrate_20261127/inputs/anticket-e5cde98b0c8640289a4c9ce79d211d6a.ndjson` |
| 4 | 上海音乐厅 | `…/20261124-113544-948074/inputs/_____-ca042fbce7bd45889e2bd77a10afd00e.ndjson` |
| 5 | 北京音乐厅 | `…/20261124-113544-948074/inputs/_____-f8893688e4b8419f8efed614cb75a6cb.ndjson` |
| 6 | NCPA | `…/20261124-113544-948074/inputs/NCPA-4825e694b8d54bed827e82fc448a9230.ndjson` |
| 7 | szbo | `…/20261124-113544-948074/inputs/szbo-6a33e1cb2c43423c8ba0888d10b24ceb.ndjson` |
| 8 | szso | `…/20261124-113544-948074/inputs/szso-d8e546d89f7d4b60891698c2a156d9f8.ndjson` |
| 9 | szyyt | `…/20261124-113544-948074/inputs/szyyt-e52edf8d377648918cbdf0a025abd492.ndjson` |
| 10 | szyyt | `…/20261124-113544-948074/inputs/szyyt-fee84db60d22424abd18b174f69c69dd.ndjson` |
| **11** | **cnso** | `._m7_cnso_schedule_runtime_verify/real-audit/cnso-7a21c6edb5c94f369fcdc28a058e3eee.ndjson` |

CNSO 输入确认：
- run_id=`7a21c6edb5c94f369fcdc28a058e3eee`，source=`cnso`，17 events，3 VERIFIED —— 与此前独立验证的文件一致。
- 已作为第 11 个输入复制进 `M4_S3_RUNS/20261201-201121-900717/inputs/cnso-7a21c6edb5c94f369fcdc28a058e3eee.ndjson`。

## 5. rebuild 结果

```
rebuild               = PASS
run_id_conflicts      = {}          （无 run_id 冲突）
cross_source_fid_groups = 7         （与上交付一致，无新增错误分组）
warnings              = []
```

## 6. observations / projected / recommendable

| 指标 | 上交付(20261127) | 合并验证(此前) | **本次正式交付(20261201)** |
|---|---|---|---|
| inputs | 10 | 11 | **11** |
| observations | 593 | 610 (+17) | **610 (+17)** |
| projected events | 556 | 573 (+17) | **573 (+17)** |
| recommendable rows | 96 | 99 (+3) | **99 (+3)** |
| INCLUDED | 58 | – | **61 (+3)** |
| OUTSIDE_WINDOW | – | – | 38 |

CNSO 投影：**17** 场（3 VERIFIED + 14 NEEDS_CHECK），recommendable=3。

## 7. CNSO 3 条新增推荐记录核验

正式 CSV 中 `source=cnso` 共 **3 行**，全部 INCLUDED / CLASSICAL / VERIFIED，均在 `2026-11-27` 基线 30 天窗口内：
| 日期 | 时间 | 场次 | 推荐状态 | source_url |
|---|---|---|---|---|
| 2026-12-10 | 19:30 | 星隅和鸣——回声三重奏演绎莫扎特钢琴三重奏 | INCLUDED | `https://www.cnso.com.cn/…` |
| 2026-12-18 | 19:30 | “不朽之爱”陈美安与中国交响乐团音乐会 | INCLUDED | `https://www.cnso.com.cn/…` |
| 2026-12-26 | 19:30 | 2027 新年音乐会 | INCLUDED | `https://www.cnso.com.cn/…` |

- source、source_url、event identity 字段正确（CN SO 官方详情 URL，source=cnso）。
- 3 条记录 event_id 唯一，未与其他来源发生身份冲突/合并。

## 8. CNSO 14 条 NEEDS_CHECK 排除结果

- 正式 CSV 全库 **0 条** `data_status=NEEDS_CHECK`。
- CNSO 14 条 NEEDS_CHECK（无钟点 / 无 music_scope 如实 None）仅进入事件投影（projected 573 含之），**未进入推荐 CSV**。
- 未将任何 NEEDS_CHECK 转为 VERIFIED，未改推荐规则。

## 9. 上海 / 北京 / 深圳跨地区回归对比

按 INCLUDED 口径（基于 manifest + CSV + observation，非仅汇总）：

### 9.1 按地区 INCLUDED
| 地区 | 上交付(20261127) | 本次(20261201) | Δ |
|---|---|---|---|
| 上海 | 21 | 21 | 0 |
| 北京（既有） | 27 | 27 | 0 |
| 北京（CNSO 新增） | 0 | **3** | **+3** |
| 深圳 | 10 | 10 | 0 |
| **合计** | **58** | **61** | **+3** |

### 9.2 按来源 INCLUDED（逐条一致，仅 CNSO 增量）
| source | 上交付 | 本次 | Δ |
|---|---|---|---|
| NCPA | 25 | 25 | 0 |
| SHOAC | 13 | 13 | 0 |
| anticket | 1 | 1 | 0 |
| meet-in-shanghai | 5 | 5 | 0 |
| szbo | 1 | 1 | 0 |
| szso | 2 | 2 | 0 |
| szyyt | 7 | 7 | 0 |
| 上海音乐厅 | 2 | 2 | 0 |
| 北京音乐厅 | 2 | 2 | 0 |
| **cnso** | **0** | **3** | **+3** |

### 9.3 按来源 recommendable 行（CSV 总行数）
| source | 上交付 | 本次 | Δ |
|---|---|---|---|
| NCPA 29 / SHOAC 16 / anticket 3 / meet-in-shanghai 9 / szbo 2 / szso 6 / szyyt 24 / 上海音乐厅 4 / 北京音乐厅 3 | 随上交付 | 与上交付完全一致 | 0 |
| **cnso** | 0 | **3** | **+3** |

**结论**：上海、北京既有、深圳既有推荐记录逐条无变化，唯一增量是 CNSO 的 3 条，符合预期。

## 10. cross-source F-id 核验

- `cross_source_fid_groups = 7`，与上交付一致。
- 事件投影全量 **573 场**，**重复 event_id = 0**。
- **0 个事件被多个来源共享 event_id**（无错误跨源合并/身份塌缩/重复推荐）。
- CNSO 17 场均独立，无一条与其它来源错误共享。

## 11. 测试结果

- M4 交付相关测试 + CNSO 测试：`test_m4_s4_s1_publish.py` / `test_m4_s3_recommendation_filter.py` / `test_m4_s2_read_path.py` / `test_render_m4_s3_current.py` / `test_cnso_schedule_runtime.py` → **74 passed, 1 skipped**。
- 失败分类：本任务为纯发布操作，**零代码改动**（Frozen Core / 来源 adapter / 正式链路全未改），无本次引入失败；全量既有 2 个范围外失败（`frozen_publisher`、NCPA 旧 ycxm 路径断言）与本任务无关。
- 交付读取路径验证通过：指针 → CSV 99 行 / manifest PASS 可正常读取。

## 12. 是否达到北京第一阶段发布条件

**是。北京可以定义为「第一阶段发布就绪，来源建设进入持续完善阶段」。**

保留边界（口径）：
- **NCPA**：已有正式交付场次，部分 program / performers / price 等详情受官方页面/API 限制，保持真实缺失状态（不伪造）。
- **北京音乐厅**：source_url 修复已完成（此前工作包）。
- **CNSO**：本次正式纳入 3 条可推荐记录。
- **CPO**：14 条 NEEDS_CHECK，不进入推荐。
- **Wu Promotion / KAJIMOTO**：全国来源，不归类为北京地区来源；其发现的北京演出可按具体场次进入北京数据。

明确：**「北京第一阶段发布就绪」≠「北京所有来源建设完成」**。

## 13. 遗留事项

仅列真实阻塞或后续持续完善事项：
1. **NCPA program / performers / price / ticket_status 详情补全**：受官方限制（无产品→详情映射；wticket 接口繁忙持 UNKNOWN），触发条件=官方暴露逐场详情 URL/映射或接口恢复后由既有接缝填充。
2. **CNSO 未来纳入**：本次已入链；后续真实采集窗口滚动后可用新的 REAL NDJSON 重复本流程。
3. 既有 2 个范围外测试失败（frozen_publisher、NCPA 旧 ycxm 断言）如需全绿应在独立立项处理，不属本交付。
4. 北京可持续建设来源完善（如 NCPA 详情、CPO 逐场页发布后升级）。

---

*本任务为正式交付，非审计/设计；零代码改动；已按标准流程发布并切换指针。*
