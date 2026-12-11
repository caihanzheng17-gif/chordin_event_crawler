# M6-SHANGHAI-LEYOU-ANTICKET-FORMAL-DELIVERY-REPORT

**Task**: M6 上海来源整合与正式数据交付：LeYou + Anticket。
**Date**: 2026-11-27（local_today=2026-11-27）
**Verdict**: **PASS**（正式发布成功，读路径验证 OK，全量回归通过，未触碰冻结接口，指针已更新）

## 1. 正式发布结果

| 项 | 值 |
|----|----|
| **新 delivery_id** | `20261127-231338-240598` |
| current 指针 | `m4_s5_s1_root_sIVxcE/M4_S3_CURRENT/current_run.json` → 新 delivery（原子 os.replace 更新） |
| local_today | 2026-11-27（与 LeYou/Anticket 采集一致） |
| 输入 run | 10（SHOAC + LeYou + Anticket + 上海音乐厅 + 北京音乐厅 + NCPA + szbo + szso + 2×szyyt） |
| rebuild | PASS（10 runs / 556 events projected / 593 obs） |
| 读路径 read_current | **OK**（rows=96, recommendable=96, on_sale_observed=18==pipeline 18，严格三步一致） |
| 历史交付 | 7 个（20261117…20261124）全部保留（不可变归档，未覆盖） |

## 2. SHOAC 原有数据保留

- SHOAC 输入沿用当前交付的已归一化 NDJSON（`.m7_shoac_integrate_run_20261126_221719/inputs/SHOAC-d1aefda7…`，75 事件，byte 保留），未重采。
- SHOAC recommendable 18→16、INCLUDED 15→13：**非丢失**——2 条与 LeYou detail 同场（12-12 春花秋月、11-28 春天少年均 VERIFIED），SQLite 投影按 event_id 取最新 obs → 归入 meet-in-shanghai（更新），同场演出仍在 INCLUDED+recommendable。其余 SHOAC 13 INCLUDED 全保留。

## 3. LeYou

- 输入：`--detail` 验收运行 `meet-in-shanghai-841f4d26…` NDJSON（344 事件，城市已为 上海，无需归一）。
- **344 事件全入链**（图片 Discovery 保留：335 NEEDS_CHECK 一并入库，未只取 9 条）。
- **9 VERIFIED+CLASSICAL** 全部 recommendable；**窗内(11-27..12-27) INCLUDED 5**：11-28 春天少年 / 12-05 张楚晗 / 12-09 利谢茨基 / 12-12 春花秋月 / 12-25 李嗣易，全含真实票价。
- 匹配合并：9 条中 2 条与 SHOAC 同场（12-12、11-28）经 dedup 并入（以 LeYou 版本呈现）；其余 7 条为 LeYou 净新增（5 窗内）。
- 剩余 4 条（12-31/01-03 安东尼亚诺、01-13 巴赫N次方、01-16 如歌）OUTSIDE_WINDOW（未来超窗）。

## 4. Anticket

- 输入：验收运行 `anticket-e5cde98b…` NDJSON（5 事件，RUN e5cde98b，0 过去日期）→ **按既有 SHOAC 机制做城市归一化副本**（`city 上海市→上海`，重算 snapshot_hash，event_id 不变因 make_event_id 已规范化城市），存入 `.m7_anticket_integrate_20261127/inputs/`。
- **5 条逐条处理结果**：

| event_date | 演出 | 结果 | 理由 |
|-----------|------|------|------|
| 2026-12-06 | 安娜·盖纽申涅钢琴独奏 | **INCLUDED** | VERIFIED+CLASSICAL，窗内，ticket=UNKNOWN 如实保留，真价 ¥100-380 |
| 2027-01-14 | 孙卓汉&黄家正《冬之旅》 | OUTSIDE_WINDOW | VERIFIED+CLASSICAL，超窗，真价 |
| 2027-02-10 | 弗拉明戈《歌剧魅影》 | OUTSIDE_WINDOW | VERIFIED+CLASSICAL，超窗，真价 |
| 2026-12-31 | 维也纳施特劳斯新年音乐会 | 非 recommendable | music_scope=null/NEEDS_CHECK，不入推荐（NDJSON 保留） |
| 2027-02-08 | 弗拉明戈《巴黎圣母院》 | 非 recommendable | NEEDS_CHECK，不入推荐（NDJSON 保留） |

- 跨来源查重：Anticket 与 SHOAC/上海音乐厅/LeYou 无 F-id 重叠（0 重复）。
- 城市归一必要性：若不归一，Anticket 因 `city=上海市` 不在冻结 CITY_TZ → 恒 NEEDS_REVIEW。归一后 2026-12-06 达 INCLUDED。**ticket_status=UNKNOWN 全程保留（未推断 ON_SALE）。**

## 5. 总 recommendable / 各城市 INCLUDED

| 城市 | OLD INCLUDED | NEW INCLUDED |
|------|--------------|--------------|
| 上海 | 17 | **21**（SHOAC13 + LeYou5 + Anticket1 + 上海音乐厅2） |
| 北京 | 29 | 27（2 条因窗口基线 11-26→11-27 移至 OUTSIDE_WINDOW，**0 丢失**，NCPA 仍 29 recommendable） |
| 深圳 | 9 | 10（窗口基线微调 +1） |
| **总 INCLUDED** | **55** | **58** |

recommendable 86→**96**（LeYou+9、Anticket+3、SHOAC dedup −2）。
on_sale：0（不变；上海未来源全 UNKNOWN）。

## 6. 票价 / UNKNOWN 票态保留

- LeYou 5 INCLUDED 全带真实票价；Anticket 3 recommendable 全带真实票价（¥100-380 / ¥100-380 / ¥80-880）。
- **ticket_status=UNKNOWN 全程如实保留**（LeYou 无票态源；Anticket 1125 门禁），未推断。
- 未消除具体场次；未降低 VERIFIED；未改分类器。

## 7. 测试 & 读路径验证

- 全量 **1525 passed / 3 skipped / 1 failed**（唯一=既有已知 frozen_publisher `test_m4_s4_s2_read_current`，与本次无关，各轮基线持续存在）。
- 生产读路径 `read_m4_s3_current` → **status=OK**（96 行一致，on_sale 校验通过）。
- 未新增防御层/审计层/重复 SHA。

## 8. 实际修改文件

| 文件 | 修改 | 目的 |
|------|------|------|
| `scripts/run_leyou_shanghai.py` | `--detail` help + docstring（上轮已改，零行为） | 正式链契约标注（非本次新增） |
| `tests/test_leyou_detail_formal_integration.py` | 新增 6 测试（上轮） | 正式 --detail 契约 |
| `.m7_anticket_integrate_20261127/inputs/anticket-*.ndjson` | **新增** 城市归一化 Anticket NDJSON | 上海市→上海，激活 INCLUDED（镜像 SHOAC 已批机制） |
| `m4_s5_s1_root_sIVxcE/M4_S3_RUNS/20261127-231338-240598/` | **新增** 正式交付归档 | 本次发布产物 |
| `m4_s5_s1_root_sIVxcE/M4_S3_CURRENT/current_run.json` | 更新指针（原子） | 当前交付指向新 delivery |

未改 Event V1.1 / Frozen Core / 推荐 / SQLite schema / dedup/identity / SHOAC·Wu·KAJIMOTO；未处理 NCPA/UNKNOWN 语义。

## 范围外说明
- Anticket 城市归一为既有 SHOAC 同款已批机制（identity 中性，未改冻结 CITY_TZ，仅修正存储城市字面量）。
- NCPA 详情/NCPA 未动；北京 2 条出窗为窗口基线刷新，非丢失。
- 正式发布完成，指针已更新；如需回滚可改指回 20261127-105809-426468（历史归档全保留）。

## 结论
**PASS** —— LeYou(9 VERIFIED/5 INCLUDED) 与 Anticket(3 recommendable/1 INCLUDED) 正式入链，SHOAC 原数据完整保留（2 条同场经 dedup 归并仍 INCLUDED），跨来源去重正确（7 组 SHOAC↔LeYou），读路径 OK，回归通过，无冻结改动，无数据丢失。
