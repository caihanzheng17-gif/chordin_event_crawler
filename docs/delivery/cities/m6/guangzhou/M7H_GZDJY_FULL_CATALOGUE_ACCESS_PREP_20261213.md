# M7-H：GZDJY 完整目录接入准备与隔离 M4 候选验证

- 日期：2026-12-13
- 性质：**正式接入准备（非正式发布）**。唯一代码改动 = 生产 runner `scripts/run_gzdjy.py`（最小接入改动，Authorized for this stage）。不运行正式 M4、不修改正式输入/指针、不 Git commit、不 Notion、不清理 M7-G 产物。
- 正式指针：`20261213-090118-704470`（**未修改，已确认**）。
- 承接：GZDJY M7-G 分页修复 + 完整目录验证（15 节目/34 场/6 CLASSICAL+VERIFIED）为基线，本阶段让其进入既有 Event 构建/分类链路并形成隔离 M4 候选。CPO/NJSJY 维持观察，不重查。

> 证据标注：【实】＝当日真实抓取/运行直接读出；【码】＝从源码能力推断；【推】＝合理推断。

---

## 一、任务 1：生产调用路径与预筛选根因【实】

### 1.1 生产路径
```
scripts/run_gzdjy.py
  REAL:    gzdjy.fetch_discovery()                     # 完整目录（15 唯一节目，PageSize=5）
  OFFLINE: gzdjy.discover(fixture searchV5_all.json)   # 完整目录（16 唯一节目，历史快照）
    -> [旧] is_concert_category() 预筛选   (★★ 根因所在)
    -> gzdjy.fetch_detail_page() / fixture detail     # 逐节目 detail
    -> build_events_from_detail() / build_program_events()
         -> build_event() (frozen) -> validate() -> lifecycle -> make_event_id
    -> audit_log / sqlite_store.rebuild
```

### 1.2 "音乐会"栏目预筛选位置
- Adapter `gzdjy.py`：`discover()` / `fetch_discovery()` **已返回全部类别**（不在此筛选）。
- **预筛选在 runner `run_gzdjy.py`**：`_collect_events()` 第 100-102 行、`_collect_events_real()` 第 118-120 行调用 `if not gzdjy.is_concert_category(program): continue`。
- **哪个环节导致歌剧等被排除？** runner 在 **detail 抓取与 Event 构建之前** 用 `category == "音乐会"` 硬门拦截，`category ∈ {歌剧, 戏剧, 艺意·居家, 音乐剧, 亲子儿童, 舞蹈, ...}` 的节目被整体丢弃 → 其潜在古典场次（如歌剧/喜歌剧/室内乐）永远到不了 frozen 分类器。

### 1.3 根因判定
**来源预筛选提前承担了音乐类型分类职责**——用栏目名称"音乐会"当作是否古典的判据，是过度筛选。frozen 分类器（`pipeline.classify`）才是 CLASSICAL 权威。设计判断（任务 §一）：来源预筛选应"避免漏掉可能相关的节目"，而非预判 CLASSICAL。

### 1.4 最小改动可行性
**是**。Adapter 已完整；只需 runner 不再以"音乐会"作为唯一入口，让完整目录进入既有 build_event → frozen 分类器 → validate。**不新增抽象层/基础设施**（已在现有调用路径内完成）。

---

## 二、任务 2：最小接入改动清单【实】

| # | 文件 | 改动 | 效果 |
|---|---|---|---|
| 1 | `scripts/run_gzdjy.py` `_collect_events()` | 移除 `if not is_concert_category: continue` 门 | OFFLINE 完整目录进 Event 链路 |
| 2 | `scripts/run_gzdjy.py` `_collect_events_real()` | 同上 | REAL 完整目录进 Event 链路 |
| 3 | 模块 docstring Chain | "prefilter category==音乐会" → "FULL programme catalogue" | 文档同步 |
| 4 | argparse description | "concert prefilter" → "FULL catalogue" | 文档同步 |

**未改**（保留）：Adapter `gzdjy.py`（`_WORKING_PAGE_SIZE=5`、分页空信封守卫、program_id 去重、`is_concert_category` 帮助函数、票态保守 UNKNOWN 全保留）；`is_concert_category` 仍存在且测试仍在（作为分类无关的粗筛 helper 保留，但 runner 不再用它做 Event 硬门）；Frozen Core / Event V1.1 / 分类 / 推荐 零改动。

---

## 三、任务 3：真实数据隔离验证【实】

### 3.1 实时目录（`--real --today 2026-12-13`，隔离 scratch `._m7h_gzdjy_real/`）

| 指标 | M7-G 基线 | 本阶段实时结果 | 判定 |
|---|---:|---:|---|
| 唯一节目 | 15 | **15** | ✅ 一致 |
| 未来场次（Event 总数） | 34 | **34** | ✅ 一致 |
| CLASSICAL + VERIFIED | 6 | **6**（6 个唯一 event_id） | ✅ 一致 |
| ticket UNKNOWN | 保持 UNKNOWN | **34/34 UNKNOWN** | ✅ 一致 |
| cross-source 合并 | — | 与 GSO/星海 0 冲突 | ✅（Task 4 详） |

**6 条 CLASSICAL+VERIFIED**（实时）：
1. 2026-12-25 19:30 再别康桥音乐会版（实验剧场）
2. 2026-12-31 19:30+22:30 2027广州新年音乐会 布达佩斯协奏交响乐团（歌剧厅）
3. 2026-12-31 19:30+22:30 沉浸式喜歌剧《丽塔》（实验剧场）
4. 2027-01-01 19:30 贝音回响 马里奥·阿隆索钢琴音乐会（实验剧场）

其余 28 事件：17 NON_CLASSICAL+VERIFIED（音乐剧等）、2 MIXED+VERIFIED、9 NEEDS_CHECK（scope=None 标题无法判别，诚实 NEEDS_CHECK）。**分类器权威未绕过**：非古典节目如实落 NON_CLASSICAL，不因"官方第一方/场次真实"而强行 CLASSICAL。

### 3.2 旧路径 vs 新路径（同日同一实时目录差分）【实】

| 路径 | 构建节目数 | Event 总数 | CLASSICAL+VERIFIED |
|---|---:|---:|---|
| **旧**（音乐会预筛选） | 4（24204/24233/24244/24246） | 6 | **2**（再别康桥、马里奥·阿隆索） |
| **新**（完整目录） | 15 | 34 | **6** |

**被旧预筛选漏掉、现进入 Event 链的推荐场次（净增 4 条）：**
- **24248「2027广州新年音乐会 布达佩斯协奏交响乐团」**（栏目=艺意·居家）→ 2 场次 CLASSICAL+VERIFIED【实，分类器判 CLASSICAL】
- **24258「沉浸式喜歌剧《丽塔》」**（栏目=戏剧）→ 2 场次 CLASSICAL+VERIFIED【实，分类器判 CLASSICAL】

这**正是任务所指**：歌剧/戏剧等栏目下被旧"音乐会"预筛选排除的古典场次，现经完整目录进入既有 Event 链路。实时数据与 M7-G 基线一致（15/34/6），无代码行为差异。

---

## 四、任务 4：隔离 M4 候选输入与差异审查【实】

### 4.1 隔离候选输入（不触碰正式）
- 候选 NDJSON：`._m7h_gzdjy_m4/inputs/gzdjy-full-catalogue-real-20261213.ndjson`（34 事件，实时）
- 隔离 M4 消费：`run_m4_s3_recommendations.py --output-dir ._m7h_gzdjy_m4/out_*`
- **未覆盖正式输入、未改 manifest、未切 current_run**（已确认 gzdjy 不在正式输入目录；M4_S3_RUNS 仍 10 个 delivery）。

### 4.2 gzdjy-only 隔离 M4【实】
`out_gzdjy_only` manifest：34 obs / 34 projected / **recommendable 6**；status_counts `INCLUDED: 6`（全部在 30 天窗口内）、on_sale 0；cross_source_fid_groups 0（源内无合并）。

### 4.3 合并视图（正式 19 输入 + gzdjy 候选）【实】
`out_merged` manifest：20 输入 / 987 obs / 921 projected / **recommendable 230**（= 正式 224 + gzdjy 6）；`cross_source_fid_groups: 8`。

**交叉合并审查（关键结论）：**
- 用 `m4s2.inspect_inputs` 检验 8 个 cross-source F-id 组：**0 个涉及 gzdjy**【实】；8 组均来自既有正式输入（szyyt 多文件/北京音乐厅多文件等既有重复），与本候选无关。
- gzdjy 6 条全部 `source='gzdjy'`，event_id 唯一，**与 GSO（23）/星海（25）0 冲突**。
- GZDJY 全部在 **广州大剧院**（歌剧厅/实验剧场）；GSO/星海全部在 **星海音乐厅**；(日期,时间,场馆,厅) 交集 = **空**【实】。
- **确认：GZDJY 新增强势场次未与 GSO/星海错误合并**，符合"不自动跨源 merge / 低置信仅候选证据 / 展示去重与权威分离"。

### 4.4 34 条候选记录分类（新增/重复/无法分类/质量不足/ticket-UNKNOWN）【实】

| 类别 | 条数 | 明细 |
|---|---:|---|
| **新增（CLASSICAL+VERIFIED）** | 6 | 上述 6 条，全部现有来源未覆盖的广州大剧院场次 |
| **重复** | 0 | 与 GSO/星海/任一正式源 (日期,时间,场馆,厅) 零交集，event_id 不冲突 |
| **无法分类（NEEDS_CHECK, scope=None）** | 9 | 维也纳春之声/皇家爱乐、山海经、镜花缘、本草纲目、英歌、南柯梦等（标题 classifier 无法置信判 CLASSICAL，诚实 NEEDS_CHECK） |
| **非古典（NON_CLASSICAL+MIXED）** | 19 | 音乐剧/儿童剧/羊年音乐会等（非推荐，如实落 NON_CLASSICAL） |
| **ticket UNKNOWN** | 34 | 全部 UNKNOWN（per-scene 票态未验证，不伪造 ON_SALE） |

---

## 五、测试结果【实】

- `tests/test_gzdjy_adapter.py`：**38 passed**（Adapter 未改，`is_concert_category` 等测试保留）
- 全量：**2006 passed, 3 skipped**（3 skip 为既有 symlink 环境限制，与本次无关；无回归）

---

## 六、当前正式指针未改变确认【实】
```
M4_S3_CURRENT/current_run.json → delivery_id = 20261213-090118-704470（未变）
M4_S3_RUNS/ 仍为 10 个 delivery（未新增正式 M4）
正式输入目录 inputs/ 未含 gzdjy（候选隔离）
```

---

## 七、工作区变更清单

**Tracked（未 commit）：**
| 文件 | 状态 |
|---|---|
| `scripts/run_gzdjy.py` | **M（本次改动：完整目录接入，移除音乐会硬门）** |
| `chordins_core/sources/gzdjy.py` | M（M7-G Phase-3 已授权分页修复，本阶段未改） |
| `tests/test_gzdjy_adapter.py` | M（M7-G Phase-3 已授权测试，本阶段未改） |
| `docs/sources/SOURCE_TRUST_MATRIX.md` | M（M7-G 阶段收尾已改，本阶段未改） |

**Isolated scratch（untracked）：** `._m7h_gzdjy_offline/`、`._m7h_gzdjy_real/`、`._m7h_gzdjy_m4/`（候选输入 + 隔离 M4 输出，均不入链）。

**未改：** Frozen Core / Event V1.1 / 分类 / 推荐逻辑 / Adapter 语义 / 正式输入 / 正式指针。

---

## 八、完成标准核对

| 完成标准 | 状态 |
|---|---|
| 完整目录进入既有 Event 构建与分类链路 | ✅（4→15 节目全部过 build_event→frozen 分类器） |
| 不再因"音乐会"栏目预筛选漏掉其他可能古典场次 | ✅（旧 6 事件→新 34；恢复 24248/24258 共 4 条古典推荐） |
| 完整目录验证与 M7-G 基线一致 | ✅（15 节目/34 场/6 CLASSICAL+VERIFIED/6 唯一 id/ticket 全 UNKNOWN） |
| 既有分类/质量验证/推荐规则未被绕过 | ✅（frozen 分类器权威；非古典落 NON_CLASSICAL；票态 UNKNOWN；未改规则） |
| 隔离 M4 候选输入及差异审查完成 | ✅（gzdjy-only 6 INCLUDED；合并视图 gzdjy 6；与 GSO/星海 0 错误合并） |
| 正式 M4 输入和正式指针保持不变 | ✅（指针 `20261213-090118-704470`；gzdjy 未入正式输入） |

---

## 九、停止点

本阶段为正式接入**准备**：生产路径已让完整目录进入既有 Event 链路，隔离 M4 候选已验证与 GSO/星海零冲突、与 M7-G 基线一致。**未进入正式接入/发布**（未改正式输入、未切指针、未提交）。已完成并停止，等待 Owner Review。
