# HK-LCSD — 正式发布报告

- **日期**：2026-12-10
- **操作**：将已验证的 LCSD（康文署）发现来源正式纳入 M4 推荐链路
- **发布机制**：复用既有 `scripts/publish_m4_s3_current.py`（原子 os.replace 切指针，rebuild PASS 才切），未自行修改 / 未绕过正式流程
- **授权**：项目负责人正式授权
- **交付物**：`HK_LCSD_FORMAL_PUBLISH_REPORT.md`

---

## 1. 发布前基线与输入

**发布前 current_run 核对：仍指向 `20261210-133949-437623`** ✅（未变化，未覆盖新基线，可发布）。

**发布输入（19 个 REAL_RUNTIME NDJSON = 18 基线 + LCSD）**：

- 18 基线源来自 `M4_S3_RUNS/20261210-133949-437623/inputs/`（NCPA/SHOAC/anticket/cnso/gso/hkaf/hkphil/meet-in-shanghai/szbo/szso/szyyt×3/tjyy8/xinghai + 3 匿名声源）
- LCSD：`.hk_lcsd_candidate/audit/lcsd-27308bc38a1d49719e633dd5c5a3ef9f.ndjson`（真实采集 run_id `27308bc3…`，6 线索 + 14 确认场次）
- 固定对比口径：`--today 2026-12-10`

已有实施报告 `HK_LCSD_IMPLEMENTATION_REPORT.md` 作为验收前置，未改动。

---

## 2. 正式 delivery_id

- **正式 delivery_id：`20261210-145414-247553`**
- 发布命令：`publish_m4_s3_current.py --input REAL_RUNTIME=REAL_RUNTIME=<18 基线各 NDJSON> --input REAL_RUNTIME=REAL_RUNTIME=<lcsd NDJSON> --today 2026-12-10`
- 发布脚本仅在 rebuild PASS 且 CSV/manifest 存在后才原子切换指针（`os.replace`）。

---

## 3. 发布前后核心统计

| 指标 | 发布前（基线） | 发布后（正式） | 一致 |
|---|---:|---:|---|
| observations | 901 | **915** | ✅（+14） |
| recommendable_rows | 215 | **218** | ✅（+3） |
| INCLUDED | 71 | **71** | ✅（+0） |
| OUTSIDE_WINDOW | 144 | **147** | ✅（+3） |
| on_sale | 30 | **30** | ✅（+0） |
| cross_source_fid_groups | 8 | **8** | ✅（+0，无新增合并） |
| local_today | 2026-12-10 | 2026-12-10 | ✅ |

发布后统计与发布前预期（915/218/71/147/8/30）**逐项一致**。

---

## 4. LCSD 新增事件及推荐状态

**来源观测**：LCSD 真实采集 14 场（NDJSON 事件），分类 3 CLASSICAL / 11 None，
data_status 3 VERIFIED / 11 NEEDS_CHECK，ticket 全 UNKNOWN，14 场馆全为正香港信号。

**新增 recommendable 3 条**（全部 CLASSICAL / VERIFIED / UNKNOWN，城市=香港）：

| event_id | 日期 | 城市 | 分类 | 状态 | 票务 | 场馆 |
|---|---|---|---|---|---|---|
| `3f7167b5489b00e8` | 2027-01-13 | 香港 | CLASSICAL | VERIFIED | UNKNOWN | 香港太空館演講廳 |
| `545bfecedf2ca038` | 2027-01-20 | 香港 | CLASSICAL | VERIFIED | UNKNOWN | 香港太空館演講廳 |
| `73086e572091f637` | 2027-01-27 | 香港 | CLASSICAL | VERIFIED | UNKNOWN | 香港太空館演講廳 |

3 条对应「無伴奏合唱示範講座系列」三场，均在 2027-01（today+30 窗口外）→
`recommendation_status=OUTSIDE_WINDOW`（符合预期，随窗口滑入成为短期可推荐增量）。

> 注：核对时 `is_recommendable` 字段值在 CSV 中为整数 `1`（非字符串 `"True"`），
> 早期核对脚本误用字符串判据导致一度显示 0；改用真值判据后确认 **3 条 LCSD recommendable** 无误。

---

## 5. 六城 INCLUDED 零回归

同 today（2026-12-10）口径，正式发布 vs 旧基线 INCLUDED 逐城市：

| 城市 | 旧 | 新 | 结果 |
|---|--:|--:|---|
| 北京 | 20 | 20 | ✅ 零回归 |
| 上海 | 14 | 14 | ✅ 零回归 |
| 深圳 | 14 | 14 | ✅ 零回归 |
| 广州 | 13 | 13 | ✅ 零回归 |
| 天津 | 5 | 5 | ✅ 零回归 |
| 香港（HK Phil） | 5 | 5 | ✅ 零回归 |

**六城 INCLUDED 集合完全相等 = True。**

---

## 6. 非 LCSD 推荐集合 / 跨源合并核对

- 非 LCSD recommendable：**旧 215 == 新 215 = True**，且 **旧 ⊆ 新 = True** →
  既有 recommendable 无一丢失、无一被修改。
- 新增 recommendable 恰好 **= 3（全部为 lcsd）**。
- **cross_source_fid_groups = 8（与基线一致）** → LCSD 未参与任何跨源自动合并；
  LCSD ∩ 既有源 event_id 无冲突（`run_id_conflicts={}` 空）。

---

## 7. rebuild 与指针冒烟

**rebuild：PASS**（`runs_rebuilt=19`，`run_id_conflicts={}` 空）。

**正式指针读取冒烟（`read_m4_s3_current.py`）**：

```
status     : OK
delivery_id: 20261210-145414-247553
local_today: 2026-12-10
csv_path   : M4_S3_RUNS/20261210-145414-247553/m4_s3_recommendations.csv
```

manifest 可正常读取，新指针与数据一致。

---

## 8. 归档路径及 current_run 切换

**正式归档** `M4_S3_RUNS/20261210-145414-247553/`：
```
├── m4_s3_manifest.json         (rebuild PASS / 19 输入 / cross_source 8)
├── m4_s3_recommendations.csv   (218 行 / 含 LCSD 3)
└── inputs/                     (19 NDJSON，含 lcsd-27308bc3….ndjson)
```

**current_run 切换**：`20261210-133949-437623` → `20261210-145414-247553`（本次发布已切换）。

历史归档完整保留（`20261209-225954-000948`、`20261210-111400-007675`、
`20261210-133949-437623`、`20261210-145414-247553` 四版并存），旧基线作回滚依据，
**未清理**任何既有运行数据、候选证据或归档。

---

## 9. 未执行事项

授权范围内**未执行**：

- ❌ 修改 Frozen Core / Event schema / 推荐逻辑
- ❌ 修改 HK Phil / HKAF 既有实现
- ❌ 跨源自动合并（cross_source=8 与基线一致，LCSD 未参与）
- ❌ 清理历史运行数据、候选证据（`.hk_lcsd_candidate/` 完整保留）或既有归档
- ❌ 扩大为其他香港来源开发（HKSL/HKCO/WestKowloon 等仍未动）
- ❌ Git commit / push
- ❌ 更新 Notion

---

## 10. 验收结论

| 验收项 | 预期 | 实际 | 一致 |
|---|---:|---:|---|
| observations | 915 | **915** | ✅ |
| recommendable_rows | 218 | **218** | ✅ |
| INCLUDED | 71 | **71** | ✅ |
| OUTSIDE_WINDOW | 147 | **147** | ✅ |
| cross_source_fid_groups | 8 | **8** | ✅ |
| on_sale | 30 | **30** | ✅ |
| rebuild | PASS | **PASS** | ✅ |
| run_id_conflicts | 空 | **空** | ✅ |
| 六城 INCLUDED 零回归 | 是 | **是** | ✅ |
| LCSD recommendable | 3 × VERIFIED+CLASSICAL+UNKNOWN+香港 | **3** | ✅ |
| 非 LCSD 集合无丢失 | 是 | **是** | ✅ |
| LCSD 未跨源合并 | 是 | **是** | ✅ |
| 指针冒烟 | OK | **OK** | ✅ |

**正式发布完成。** 当前推荐链路：`delivery_id=20261210-145414-247553`（19 源含 LCSD），
observations 915 / INCLUDED 71 / on_sale 30，六城及 HK Phil 零回归，LCSD 3 场远期 CLASSICAL 已纳入（随窗口滑入成短期增量）。
