# R4 — 香港艺术节（hkaf）正式发布报告

- **日期**：2026-12-10
- **操作**：正式发布香港艺术节官方来源（`hkaf`）至当前推荐链路
- **发布机制**：复用既有 `scripts/publish_m4_s3_current.py`（未自行修改/未绕过正式流程）
- **交付物**：`R4_HKAF_FORMAL_PUBLISH_REPORT.md`

---

## 1. 发布前基线与候选核对

**发布前核对全通过：**

| 项 | 核对 | 结果 |
|---|---|---|
| 当前 `current_run` | 仍指向 R2 正式基线 | ✅ `20261210-111400-007675` |
| 候选来源 | `hkaf` Adapter / Runner / fixture / 候选 M4 完整 | ✅ |
| 候选 manifest | `.r4_hkaf_candidate_m4/m4_s3_manifest.json` | ✅ rebuild PASS |
| 候选 inputs | 18（R2 正式 17 源 + hkaf `9095b8ed…`） | ✅ |
| 候选 CSV | 215 行，source 分布含 hkaf 11 + hkphil 42 | ✅ |
| rebuild | PASS，run_id_conflicts 空 | ✅ |
| 统计与 R4 报告一致 | 901 / 215 / 71 / 144 / 30 / today=2026-12-10 | ✅ |

候选与 `R4_HKAF_IMPLEMENTATION_REPORT.md` 完全一致。

---

## 2. 正式 delivery_id / run_id

- **正式 delivery_id：`20261210-133949-437623`**
- 各输入 run_id 不变（hkaf run_id `9095b8edfe3245378c6487d1474199a2`，与既有源无冲突）。
- 发布命令：`publish_m4_s3_current.py --input REAL_RUNTIME=REAL_RUNTIME=<17 基线各 NDJSON> --input REAL_RUNTIME=REAL_RUNTIME=<hkaf NDJSON> --today 2026-12-10`
- 发布脚本仅在 `rebuild == PASS` 且 CSV/manifest 存在后才原子切换指针（`os.replace`）。

---

## 3. 正式归档路径

```
M4_S3_RUNS/20261210-133949-437623/
├── m4_s3_manifest.json         (3,917 B)
├── m4_s3_recommendations.csv   (271,297 B)
└── inputs/                     (18 NDJSON，含 hkaf-9095b8ed….ndjson)
```

历史归档完整保留（`20261209-225954-000948`、`20261210-111400-007675`、`20261210-133949-437623` 并存），旧基线作回滚依据，未清理任何既有证据。

---

## 4. current_run 切换前后指针

- **切换前**：`delivery_id = "20261210-111400-007675"`（R2 HK Phil 基线）
- **切换后**：`delivery_id = "20261210-133949-437623"`，`local_today=2026-12-10`，指向新归档 csv/manifest/inputs。
- `scripts/read_m4_s3_current.py` 冒烟读回：**status OK**，delivery_id 正确指向新版本。

---

## 5. 正式统计

| 指标 | 预期 | 实际 | 一致 |
|---|---:|---:|---|
| observations | 901 | **901** | ✅ |
| recommendable_rows | 215 | **215** | ✅ |
| INCLUDED | 71 | **71** | ✅ |
| OUTSIDE_WINDOW | 144 | **144** | ✅ |
| on_sale | 30 | **30** | ✅ |
| hkaf observations | 92 | **92** | ✅ |
| hkaf CLASSICAL | 11 | **11** | ✅ |
| hkaf INCLUDED | 0 | **0** | ✅ |

正式统计与 R4 候选**逐项一致**，无发布机制引入的差异。

---

## 6. 六个城市的回归结果

同 today（2026-12-10）口径，新正式 vs 旧正式基线 INCLUDED 逐城市：

| 城市 | 旧 | 新 | 结果 |
|---|--:|--:|---|
| 北京 | 20 | 20 | ✅ 零回归 |
| 上海 | 14 | 14 | ✅ 零回归 |
| 深圳 | 14 | 14 | ✅ 零回归 |
| 广州 | 13 | 13 | ✅ 零回归 |
| 天津 | 5 | 5 | ✅ 零回归 |
| 香港（HK Phil） | 5 | 5 | ✅ 零回归 |

非 hkaf recommendable：旧 204 = 新 204；**旧集合 ⊆ 新集合 = True**（原有数据零移除、零意外修改）。

---

## 7. 香港艺术节数据核验

| 项 | 结果 |
|---|---|
| hkaf recommendable rows | 11 |
| 全部 city=香港 | ✅ |
| 非香港误标 | **0** |
| INCLUDED / OUTSIDE_WINDOW | 0 / 11 |
| NDJSON 事件 | 92 |
| music_scope | CLASSICAL 11 / NON_CLASSICAL 1 / None 80 |
| data_status | VERIFIED 12（11 CLASSICAL + 1 NON_CLASSICAL）/ NEEDS_CHECK 80 |
| ticket_status | **全 UNKNOWN（92）**——无 on-sale/sold-out token，不凭空推断 |
| 日期范围 | 2027-02-18 … 2027-03-27（全窗口外） |
| source_url | 全部存在 |

---

## 8. rebuild 和冲突检查

- **rebuild：PASS**
- **run_id_conflicts：`{}`（空）**
- **cross_source_fid_groups：8**（无 hkaf 参与，未新增跨源自动合并）
- **hkaf ∩ hkphil event_id 交集：0**（来源独立，无 Event 冲突/无合并）
- observations 901 = 18 源 NDJSON 事件合计（17 基线 809 + hkaf 92）

---

## 9. Git 状态及未提交文件说明

- 最新 commit 仍为既往 `b74c8a3`（Wu Promotion）——**本轮无任何新 commit**。
- 本任务仅产生**数据产物**（`M4_S3_RUNS/20261210-133949-437623/` 归档、`M4_S3_CURRENT/current_run.json` 指针），均属运行/交付数据，不属于源码提交对象。
- 本轮**未修改任何源码**：未触及 `publish_m4_s3_current.py`、`hkaf.py`、`run_hkaf.py`、HK Phil 或任何 Frozen Core / 分类器 / 推荐 / schema。
- 工作区既有未提交项（R2 已授权的 CITY_TZ 香港配置、M7 Wu 遗留等）为既往轮次所致，本轮保持不动。

---

## 10. 明确声明

- ✅ 已执行正式发布并切换 `current_run`（授权范围内）。
- ✅ **未执行 Git commit / push**。
- ✅ 未修改 Adapter / 源码 / Frozen Core / 分类器 / 推荐逻辑 / DB schema；未修改 HK Phil 输入。
- ✅ 未开发 LCSD 或其他香港来源；未更新 Notion。
- ✅ 未清理或删除 R2、R4 候选及任何历史证据（旧基线完整保留作回滚）。
- ✅ 未自行修改发布脚本，全程复用既有正式发布流程。

**正式发布完成。** 当前推荐链路：`delivery_id=20261210-133949-437623`（16 大陆源 + HK Phil + 香港艺术节），observations 901 / INCLUDED 71 / on_sale 30，六城及 HK Phil 零回归。香港艺术节 92 场已纳入但全在 2027-02/03 窗口外（远期覆盖，随窗口滑入成为可推荐增量）。
