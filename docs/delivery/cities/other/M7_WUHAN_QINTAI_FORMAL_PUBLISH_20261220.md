# M7-WH-R 武汉琴台大剧院 whqt 正式发布（生产交付与 current_run 切换）

- **Date**: 2026-12-20（北京时间）
- **任务**: M7-WH-R —— 武汉琴台大剧院 `whqt` 正式 M4 集成与生产发布
- **性质**: **正式发布**（Owner 授权；生产指针已切换；Git 已交付）
- **最终状态**: **PUBLISHED**

---

## 一、Owner 授权范围

Owner 明确授权：正式发布武汉琴台大剧院 `whqt` 来源，完成正式采集、M4 重建、生产验证、生产
`current_run` 指针切换、Git 提交与 push。授权**仅针对武汉 `whqt`**，不扩展为其他城市或全局规则修改。

## 二、执行前 Git 状态

| 检查项 | 结果 |
|---|---|
| `git status --short --branch` | `master...origin/master`，仅其他 Agent 未跟踪文件（ARCHITECTURE_IMPLEMENTATION_PLAN、_hpo_*、_hzph2、_m7f_*、_wxtmp、_isolated_*、CDCCM/CHENGDU/HANGZHOU/HPO 文档），未改动/纳入 |
| `git fetch origin` | 首轮网络失败（github:443 无法连接），**重试成功**，无新远端提交 |
| 验收基线 | HEAD == origin/master == **`2d69aa0`**（M7-WH-R 隔离接入验收提交） |
| 关系确认 | HEAD/origin/master/验收基线完全一致，无分叉 |

其他 Agent 未提交文件已确认并**全程未触碰**（不覆盖、不清理、不 stash、不擅自纳入）。

## 三、正式采集

- **入口**：`scripts/run_whqt.py --real`（已验收 `sources/whqt.py`）
- **正式 run ID**：**`39cab83fab1b4b059b44b112f41205e7`**
- **产物**：`_m7_whqt_formal_20261220/audit/whqt-39cab83f...ndjson`（17 场）
- **today**：2026-12-20

**采集核验（全部 PASS）**：
- 能从琴台 Poly `floor-bill-board` 发现真实项目 ✅
- 逐场 `good/shows/{pid}` 提供可靠日期 + 开演钟点 ✅
- 保留官方场次 URL（`https://whqtdjy.polyt.cn/#/detail?productId=...`）、场馆（武汉琴台/武汉琴台大剧院）、城市（武汉）✅
- `ticket_status` 恒 `UNKNOWN`，未推测票态 ✅
- 缺日期/钟点的项目留发现层（本批所有在售项目均可得钟点）✅
- Adapter 未自行指定 CLASSICAL（music_scope 由冻结 classify 裁决）✅

**与隔离验证一致性**：正式 17 场 == 隔离 17 场，**event_id 集合逐项相等、关键字段（日期/钟点/城市/场馆/scope/status/ticket/source）差异 0**。

## 四、正式 M4 重建

- **入口**：`scripts/m7_whqt_formal_publish_driver.py`（carry-forward 25 源基线 `20261219-232234-462537` + 加 whqt，26 源真实输入）
- **正式 delivery ID**：**`20261220-010631-408865`**（local_today=2026-12-20，window 30）
- **projection**：26 源 / 937 observations / 927 projected / **211 recommendable** / **INCLUDED 74** / OUTSIDE_WINDOW 127 / NEEDS_REVIEW 10 / on_sale 25
- `run_id_conflicts` **空**；`cross_source_fid_groups` 10（无武汉跨源折叠）

### 与当前生产版本对照（同 today=2026-12-20 参照）

| 指标 | 25 源基线（无 whqt） | 26 源（+whqt） | 净增 |
|---|---|---|---|
| observations | 920 | 937 | **+17** |
| recommendable_rows | 209 | 211 | **+2** |
| INCLUDED | 72 | 74 | **+2** |
| OUTSIDE_WINDOW | 127 | 127 | 0 |
| NEEDS_REVIEW | 10 | 10 | 0 |
| on_sale | ~25 | 25 | 0 |

**差异解释**：生产指针 `20261219-232234-462537` 内置的 `local_today=2026-12-19`，其 INCLUDED=79 为 12-19 口径。正式发布以真实日期 2026-12-20 为 today，**窗口沿时间轴滚动 1 天**使 11-20~12-19 间事件滑出窗口成为 OUTSIDE_WINDOW（INCLUDED 79→72，属窗口滚动非回归）。**为排除此干扰，零回归核验以同一 today=2026-12-20 重建 25 源基线对照**（见 §五）。

### 隔离预测核对
隔离验证预期净增 **+17 observations / +2 recommendable / +2 INCLUDED**。正式结果与之**完全吻合**：
12-19 参照下基线 79→81（+2）；12-20 参照下基线 72→74（+2）——**均为 +2 INCLUDED 净增**，由武汉 2 场实现。

## 五、非武汉零回归核验

以**同一 today=2026-12-20** 重建 25 源基线（无 whqt）vs 26 源正式结果，抽取 recommendable CSV：

- 非武汉 **event_id 集合完全相等**（209 == 209）
- 非武汉**缺失（missing）0 / 多余（dropped）0**
- 非武汉关键字段（event_id / recommendation_status / event_date / ticket_status）**差异 0**
- 非武汉 status 分布：25 源基线 `OUTSIDE 127 / NEEDS_REVIEW 10 / INCLUDED 72` == 26 源 `OUTSIDE 127 / NEEDS_REVIEW 10 / INCLUDED 72` ✅
- 武汉 2 场（香港儿童合唱团 12-25、福星高照 01-16）为**唯一新增 INCLUDED**

**结论：非武汉零回归严格成立。**

## 六、票态 / 分类 / 身份边界核验

- **票态**：武汉 2 场 INCLUDED 均 `ticket_status=UNKNOWN`（label「票务未知」）；整体 delivery 含既有源 ON_SALE 51 / SOLD_OUT 1，但**武汉无任何自动升级** ✅
- **分类**：冻结 `classify` 未变化；8 场真实交响新年音乐会（柴可夫斯基/BBC威尔士/汉堡/格鲁吉亚/湖北新年/维也纳/梁祝）因冻结 `CLASSICAL_COMPOSERS` 仅 21 位不收录而保持 `None`/`NEEDS_CHECK`——**按 Owner 授权第 4 条禁止事项，本次不处理该全局分类问题** ✅
- **身份**：武汉 vs 非武汉 event_id 无重叠；`source=whqt` 独立分键；`run_id_conflicts={}`；`cross_source_fid_groups=10` 无错误合并 ✅

## 七、测试结果

- 相关测试 `tests/test_whqt_adapter.py` + `test_m4_s3_recommendation_filter.py`：**48 passed**
- 全量套件：**2190 passed / 3 skipped**（3 skip 均为环境 symlink 权限，与本次无关）
- 本轮为发布操作（driver 复用已验收 frozen seam），无 Frozen Core / Adapter / classify 改动

## 八、current_run 切换

**切换前**：`M4_S3_CURRENT/current_run.json` → `20261219-232234-462537`（local_today=2026-12-19，25 源）
**切换后**：`M4_S3_CURRENT/current_run.json` → **`20261220-010631-408865`**（local_today=2026-12-20，26 源）

**回读核验**：读取生产指针确认实际指向 `20261220-010631-408865`；新 delivery manifest 完整
（26 源、whqt 在 inputs、run_id_conflicts 空、local_today=2026-12-20）✅

**旧 delivery 保留**：`20261219-232234-462537`、`20261219-123041-396730`、`20261219-072603-148193`、
`20261219-052837-025877` 及更早历史 delivery 全部保留，未删除历史数据 ✅

## 九、Git 交付

- `git diff --check`：通过
- 显式 `git add` 本次任务文件（不含其他 Agent 文件）：`scripts/m7_whqt_formal_publish_driver.py`、`docs/README.md`、本报告
- 测试：相关 48 passed，全量 2190 passed / 3 skipped
- commit → push 至 `origin/master`
- 最终验证 `HEAD == origin/master`

## 十、Notion 同步

正式发布及 Git 交付完成后更新既有页面（仅更新既有页，不创建重复页）：
1. **M7 阶段页**：记录武汉 `whqt` 正式发布结果（delivery `20261220-010631-408865`、+2 INCLUDED、26 源）。
2. **来源覆盖与维护原则页**：更新武汉琴台大剧院来源状态为 ACTIVE/已发布及维护信息。

## 十一、最终状态

- **`PUBLISHED`**：正式采集成功（run `39cab83f...`）、正式 M4 发布（delivery `20261220-010631-408865`）、
  生产指针已原子切换并回读确认、非武汉零回归、票态/分类/身份边界符合规则、测试通过（全量 2190/3skip）、
  旧 delivery 保留、Git 提交并 push、`HEAD == origin/master`。

## 十二、未完成事项 / 交由 Owner

- 武汉 8 场真实交响新年音乐会被冻结分类器判 `None`（词表覆盖局限）——**非本轮范围**，待 Owner 单独决策是否扩展 `classify.py` 作曲词表。
- 琴台 `good/shows` 节目单 / 票价 / 演奏者等补充字段当前未在 adapter 提取（以 title 为节目文本）；如需可按"先发现后补充"后续完善（不作真实场次前置）。
- 其他城市来源任务、M8 全国渠道、Notion 重复页均未启动（遵守授权边界）。
