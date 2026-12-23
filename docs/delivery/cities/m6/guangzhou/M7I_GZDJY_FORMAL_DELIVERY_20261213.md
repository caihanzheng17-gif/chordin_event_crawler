# M7-I：GZDJY 正式接入与 M4 正式 Delivery

- 日期：2026-12-13
- 授权：Owner 已授权 GZDJY 正式接入及正式 M4 delivery 准备（承 M7-H 通过 Owner Review）。
- 性质：**生成新的正式 delivery 产物并完成正式指针切换**（正式指针现为 `20261213-223907-462849`；切换记录见 §10-§11）。
- 原 M7-I 主阶段不允许项均已遵守（此时暂不切换 `current_run`）：不覆盖历史 delivery、不改 Frozen Core/Event V1.1/分类器/推荐逻辑、不升级 ticket、不自动跨源合并、不改 CPO/NJSJY 观察状态、不清理 M7-G/H 隔离产物、不 Git commit/push、不改 Notion。正式指针切换随后按独立授权执行（§10-§11）。

> 证据标注：【实】＝本阶段直接运行/读出；【码】＝从源码能力推断；【推】＝合理推断。

---

## 1. 正式输入新增情况【实】

- **新交付输入：20 份** = 原正式 19 份 + **GZDJY 完整目录 1 份**。
- GZDJY 输入以 M7-H 已验证的 `scripts/run_gzdjy.py --real --today 2026-12-13` 完整目录路径生成：
  - NDJSON：`gzdjy-08bc4757b80b4b84a067b53a67730aa6.ndjson`（独立来源标识 `gzdjy` + run_id）。
  - **34 事件 / 6 CLASSICAL+VERIFIED / 6 唯一 event_id / ticket 34 全 UNKNOWN**，与 M7-H 隔离基线**完全一致**（6 条推荐日期/曲目逐一比对 = 相同集合）。
- **未恢复"音乐会"栏目硬门**：完整目录（含歌剧/艺意·居家/戏剧等）均进入既有 build_event→frozen 分类器链路。
- **保留 Adapter 分页修复**：`_WORKING_PAGE_SIZE=5`、空页/无新唯一节目终止逻辑、`program_id` 去重、分页异常守卫（Adapter 未改，M7-G 已授权修复保留）。
- **原 19 份正式输入未修改**：对 `M4_S3_RUNS/20261213-090118-704470/inputs/*.ndjson` 做 md5 快照比对，运行前后**字节级一致**（diff 空）。

---

## 2. 新 delivery_id 与完整指标【实】

**新正式 delivery：`M4_S3_RUNS/20261213-223907-462849`**（rebuilt PASS，20 输入）

| 指标 | 原正式 `20261213-090118-704470` | 新正式 `20261213-223907-462849` | 差异 |
|---|---:|---:|---|
| 输入文件数 | 19 | **20** | +1 (gzdjy) |
| observations | 953 | **987** | +34 |
| events_projected | 887 | **921** | +34 |
| recommendable | 224 | **230** | **+6** |
| INCLUDED | 63 | **69** | +6 |
| OUTSIDE_WINDOW | 160 | 160 | 0 |
| NEEDS_REVIEW | 1 | 1 | 0 |
| on_sale | 26 | 26 | 0 |
| cross_source_fid_groups | 8 | 8 | 0 |
| run_id_conflicts | {} | {} | 0 |

**交付物**：`m4_s3_recommendations.csv`、`m4_s3_manifest.json`、`inputs/`（20 份 NDJSON 副本）。结构与历史 delivery 完全一致。

---

## 3. 与上一正式 delivery 的差异【实】

### A. 推荐增量
- 期望参考：224（原）+ 6（gzdjy 隔离新增）= **230**。
- 正式运行实际 = **230**，**精确命中**，无任何差异项需区分。
- +6 全部来自 `gzdjy`（下述明细）。其余来源 recommendable **0 移除、0 新增**。

### B. 原有来源稳定性
- 原 224 条 recommendable：**0 条丢失**（`oldrec - newrec = ∅`）。
- INCLUDED 63→69（新增 6 全为 gzdjy）；OUTSIDE_WINDOW 160 不变；NEEDS_REVIEW 1 不变。
- 推荐记录票态：ON_SALE 60→60 不变、SOLD_OUT 1→1 不变、UNKNOWN 163→169（+6 gzdjy）。**无任何来源票态被意外改变。**

### C. GZDJY 新增记录
- 6 条 CLASSICAL+VERIFIED 全部进入正式 M4，`is_recommendable=1`，均 INCLUDE 在 30 天窗口内。
- **重复记录：0**（与任一正式源 (event_id)/(日期,时间,场馆,厅) 均不冲突）。
- 9 条 NEEDS_CHECK（scope=None）：保持待确认，未被错误推荐（不在 rec CSV）。
- 19 条 NON_CLASSICAL/MIXED：**未被错误推荐**（不在 rec CSV）。
- 34 条 ticket：**全部保持 UNKNOWN**（无任何推断升级）。

### D. 跨来源关系
- 新 delivery `cross_source_fid_groups = 8`，与上一致；用 `m4s2.inspect_inputs` 复核 **0 个组涉及 gzdjy**。
- 广州三源 event_id 交集：**0**（gzdjy 与 gso/xinghai 无任何共享 event_id）。
- (日期,时间,场馆,厅) 交集：**空**；gzdjy 仅在**广州大剧院**，gso/xinghai 仅在**星海音乐厅**。
- **确认：GZDJY 未与 GSO/星海错误合并**；同名演出无自动合并；权威 Event 记录未改变；低置信仅候选关系（本阶段无跨源候选新增）。

---

## 4. GZDJY 新增推荐记录明细【实】

（6 条，均 CLASSICAL/VERIFIED，ticket=UNKNOWN，广州大剧院）

| 日期 | 时间 | 厅 | 演出 |
|---|---|---:|---|---|
| 2026-12-25 | 19:30 | 实验剧场 | 【艺生活-会员下午茶】乘着音乐游世界 原创歌剧《再别康桥》音乐会版 |
| 2026-12-31 | 19:30 | 歌剧厅 | 2027广州新年音乐会 布达佩斯协奏交响乐团音乐会 |
| 2026-12-31 | 22:30 | 歌剧厅 | 2027广州新年音乐会 布达佩斯协奏交响乐团音乐会 |
| 2026-12-31 | 19:30 | 实验剧场 | 沉浸式喜歌剧《丽塔》 |
| 2026-12-31 | 22:30 | 实验剧场 | 沉浸式喜歌剧《丽塔》 |
| 2027-01-01 | 19:30 | 实验剧场 | 贝音回响 马里奥·阿隆索·爱列钢琴音乐会 |

---

## 5. 分类、票态与跨来源关系审查【实】

- **分类未绕过**：frozen 分类器权威；gzdjy 34 事件 = 6 CLASSICAL / 9 无法判别(NEEDS_CHECK) / 17 NON_CLASSICAL / 2 MIXED；非古典如实不推荐。
- **票态未伪造**：34/34 UNKNOWN 维持，未据其他来源或栏目推断 ON_SALE。
- **跨来源未合并**：见 §3-D。

---

## 6. 测试与回归【实】

- **本阶段未修改任何代码**（runner 改动已在 M7-H 完成并验证；M7-I 仅用该验证路径生成正式输入 + 运行正式 M4）。按授权无需重复无意义全量回归。
- 仍执行的来源/完整性验证：
  - `tests/test_gzdjy_adapter.py`：**38 passed**。
  - 正式输入与正式 M4 产物完整性：20 份 NDJSON 齐备、manifest `rebuild=PASS`、CSV 存在、原 19 份 md5 未变。
- M7-H 全量基线（2006 passed / 3 skipped）仍有效（本轮零代码改动，无回归来源）。

---

## 7. 当前正式指针状态【实】（切换前记录，最终状态见 §11）

```
M4_S3_RUNS/20261213-223907-462849/   ← 本阶段生成的新正式 delivery
  m4_s3_manifest.json / m4_s3_recommendations.csv / inputs/ (20)
```

- 本阶段（M7-I 主体）先确定新 delivery，切换前的指针为 `20261213-090118-704470`；随后按 Owner 授权完成原子切换（§11）。

---

## 8. 工作区变更清单

**Tracked（未 commit）：**
| 文件 | 状态 | 说明 |
|---|---|---|
| `docs/verification/M7H_GZDJY_FULL_CATALOGUE_ACCESS_PREP_20261213.md` | **M** | 授权笔误修正：第八节 `35→15` → `4→15`（仅此一处） |
| `scripts/run_gzdjy.py` | M | M7-H 已授权完整目录接入（本阶段未改） |
| `chordins_core/sources/gzdjy.py` | M | M7-G 已授权分页修复（本阶段未改） |
| `tests/test_gzdjy_adapter.py` | M | M7-G 已授权测试（本阶段未改） |
| `docs/sources/SOURCE_TRUST_MATRIX.md` | M | M7-G 阶段收尾（本阶段未改） |

**新正式 delivery（已切换为当前指针）：**
- `M4_S3_RUNS/20261213-223907-462849/`（manifest + CSV + 20 inputs）—— `current_run` 现指向此归档

**Isolated scratch（untracked）：**
- `._m7i_gzdjy_input/`（本阶段 gzdjy 正式输入生成暂存，含 NDJSON 与 sqlite）
- `._m7h_*`、`._m7g_*`（M7-G/H 隔离产物，未清理）

**未改：** Frozen Core / Event V1.1 / 分类 / 推荐逻辑 / Adapter 语义 / 正式历史输入。`current_run` 指针已按授权原子切换（见 §11），历史归档未动。

---

## 9. 最终停止条件核对

| 完成标准 | 状态 |
|---|---|
| 新的正式 delivery 产物已生成 | ✅ `20261213-223907-462849` |
| 20 份输入及来源清单完整 | ✅ 19 正式 + gzdjy（独立来源标识 + run_id） |
| 差异审查完成 | ✅ +6 精确命中；原有 224 零丢失；非古典/NEEEDS_CHECK 未推荐；票态全 UNKNOWN |
| 关键指标和异常均有解释 | ✅ 230=224+6；无异常差异 |
| 历史 delivery 未被覆盖 | ✅ 原 10 归档不动，新归档为第 11 个 |
| 正式指针切换 | 切换前指向 `20261213-090118-704470`；按授权原子切换至 `20261213-223907-462849`（§11） |

---

## 10. 指标口径补遗：manifest `on_sale` vs 推荐记录票态分布【实】

本节为指针切换前按授权补充的指标口径说明（依代码与数据事实核实，非猜测）。

### 两个指标的统计定义

| 指标 | 数值 | 统计对象 | 字段来源 | 统计范围 |
|---|---|---|---|---|
| manifest `on_sale_subset_count` | **26** | **enriched 推荐记录行** | 派生布尔 `ticket_saleable`（`is_saleable(event.ticket_status)`，仅 `status==ON_SALE` 为 True；`recommendation_filter.py:9,112-117`） | **且限定 `recommendation_status==INCLUDED`** 的子集（`run_m4_s3_recommendations.py:143-144`） |
| 推荐记录票态分布 | **ON_SALE=60 / SOLD_OUT=1 / UNKNOWN=169**（合计 230） | **全部 recommendable_rows（230 条）** | 原始字段 `ticket_status`（source detail 逐场实测票态） | **不限定 recommendation_status**（含 INCLUDED 与 OUTSIDE_WINDOW） |

### 为何不矛盾（数据核实）

- `ON_SALE=60` 是"全部 230 条推荐记录中，来源实测报告 ON_SALE 的原始票态计数"；`on_sale=26` 是"其中落在 **INCLUDED（30 天窗口内被纳入）**、且派生布尔 `ticket_saleable=True` 的子集"。
- ON_SALE 的 60 条按 `recommendation_status` 分解 = **INCLUDED 26 + OUTSIDE_WINDOW 34**（60 = 26 + 34，未丢失）。
- INCLUDED 内 `ticket_status==ON_SALE` 恰为 **26 条**，与 `INCLUDED ∧ ticket_saleable=True` 同为 26 —— `ticket_saleable⟺ON_SALE` 成立。
- `UNKNOWN=169` 中虽有 43 条落在 INCLUDED 内，但它们 `ticket_saleable=False`（UNKNOWN 不算在售），故 INCLUDED 内可售票仅 26，这正是 manifest `on_sale=26` 的由来。
- 结论：两指标为**不同口径**（一个限定 INCLUDED 且用派生布尔，一个覆盖全部推荐记录用原始字段），**不矛盾**；经 CSV 逐行复算 26 与 60 均由同一 230 条数据集一致导出，无数据异常，无需重跑 M4。

---

## 11. 正式指针切换记录【实】

Owner 已明确授权切换正式指针。按项目原子指针切换方式（写 tmp → `os.replace`，镜像 `publish_m4_s3_current.py` step 8-9），已将：

```
M4_S3_CURRENT/current_run.json:
  delivery_id 20261213-090118-704470   →   20261213-223907-462849
```

- 切换后 `M4_S3_CURRENT/` 仅剩 `current_run.json`（无残留 `.tmp`，原子完成）。

### 切换后验收（全部通过【实】）
1. `current_run.json.delivery_id = 20261213-223907-462849` ✅
2. 读取的 csv/manifest/inputs 均指向新 delivery ✅
3. 新指标：inputs 20 / observations 987 / projected 921 / recommendable 230 / INCLUDED 69 / OUTSIDE_WINDOW 160 / NEEDS_REVIEW 1 / on_sale 26 / csfg 8 —— **逐一核对一致** ✅
4. 原正式 `20261213-090118-704470` 完整保留（manifest+CSV+19 inputs）✅
5. 历史 delivery 未删改（M4_S3_RUNS 共 11 个独立归档；原 manifest recommendable=224 未变）✅
6. 230 推荐 = 原 224 + gzdjy 6；再别康桥/布达佩斯×2/丽塔×2/马里奥 6 条完整；224 原始记录零丢失（`oldset ⊆ newrec`）✅

---

## 切换后状态

- **当前正式指针 = `20261213-223907-462849`**。
- `current_run` 已切换；未覆盖/删除任何历史 delivery。
- 未提交、未推送、未更新 Notion。
- 完成后停止，等待 Owner 下一步决定。
