# M7 Task F — 真实持续运行与 M4-S3 正式交付记录

- 日期：2026-12-14（Asia/Shanghai）
- 基线代码：`afed30c88c793fcbd6d3754456843cf8fffef080`
- 正式 delivery：`20261214-150239-306383`
- 性质：基于现有正式来源的真实持续运行、全量 M4-S3 集成验证及正式发布。
- 范围：不修改业务代码、不改变 Frozen Core / Event V1.1 / 推荐规则；本次仅发布正式运行产物并切换 M4-S3 当前指针。

## 结论

Task F 已通过 Owner Review，并完成正式发布。基于当前 registry 的 20 个正式配置项，按既有持续运行规则去重后实际执行 17 个来源输入，全部为 `LIVE_OK`。隔离验证与正式发布产物的统计一致，正式指针已切换至本次 delivery。

## 运行与集成结果

| 指标 | 正式结果 |
|---|---:|
| Registry 配置项 | 20 |
| 去重后的实际来源输入 | 17 |
| 来源运行状态 | 17/17 LIVE_OK |
| Observations | 855 |
| SQLite rebuild | PASS |
| Projected Events | 845 |
| Recommendable | 186 |
| INCLUDED | 75 |
| OUTSIDE_WINDOW | 102 |
| NEEDS_REVIEW | 9 |
| INCLUDED 且 ON_SALE | 31 |
| Cross-source FID groups | 10 |
| run_id conflicts | 0 |
| 重复 event_id | 0（186/186 unique） |

注意：20 是 registry 原始配置项数量，17 是按持续运行规则去重后的实际来源输入数；二者口径不同。

## 与前一轮正式基线对照

前一正式 delivery：`20261213-223907-462849`。

- 旧基线 230 recommendable / 69 INCLUDED；本轮为 186 / 75。
- 旧基线中的 166 条推荐在本轮延续；新增 20 条；另有 64 条不再处于当前推荐集合，其中 59 条因演出日期已过自然滑出，5 条窗内疑似缺失已逐条归因。
- 新增 20 条的来源构成：北京音乐厅 7、上海东方艺术中心 5、天津 2；深圳交响乐团、深圳音乐厅、上海演出发现、CNSO、星海音乐厅、国家大剧院各 1。
- 非北京音乐厅来源的 INCLUDED 数量保持 66→66，无丢失；NEEDS_REVIEW 集合保持不变。
- 本轮没有新增回归。

## 北京音乐厅 Task C/D/E 在正式链路中的效果

Task C/D/E 已在代码提交 `afed30c` 中交付：正式 runner 接入官方项目详情页曲目证据；详情获取失败时保持 title-only 回退；分类词表仅增加约翰·施特劳斯、约瑟夫·施特劳斯、理查·施特劳斯三个精确全名，不使用模糊姓氏匹配。

Task F 正式运行确认：

- 北京音乐厅 11/11 条均为 CLASSICAL + VERIFIED。
- 其中 9 条 INCLUDED，2 条 OUTSIDE_WINDOW。
- 美泉宫新年音乐会（2027-01-01）为 CLASSICAL + VERIFIED + INCLUDED。
- Task C/D/E 带来 6 条新增 INCLUDED；Task E 后正式推荐集合再增加 1 条。
- 北京音乐厅详情证据接入与分类结果已通过正式 M4-S3 链路生效。

## 已知非阻塞项

- 国家大剧院「辞旧迎新」仍为 title-only / NEEDS_CHECK。
- 广州大剧院「再别康桥」存在快照波动导致的缺失。
- 上述均为已知问题，本轮未扩大修复范围，不影响 Task F 发布结论。

## 正式发布与指针

正式 delivery 目录：`M4_S3_RUNS/20261214-150239-306383/`

正式产物包括：

- `m4_s3_recommendations.csv`（186 行）
- `m4_s3_manifest.json`（17 个去重来源输入及运行统计）
- `inputs/` 下 17 份 per-source NDJSON 输入快照

正式指针 `M4_S3_CURRENT/current_run.json` 已由旧 delivery `20261213-223907-462849` 原子切换至 `20261214-150239-306383`，`local_today=2026-12-14`。旧 delivery 完整保留，未覆盖历史归档。

隔离验证先在 scratch root 重现相同统计后，才执行正式发布。正式发布未修改业务代码；本次 GitHub 文档同步不包含运行数据目录或本地 current_run 指针文件。

## 后续运行原则

- 本次正式 delivery 作为当前基线，不立即重复执行同一运行窗口。
- 按合理运行周期持续运行现有正式来源。
- 城市/来源扩张与核心来源持续运行并行推进。
- 全国 ProjectLead 与具体 Event 的关联仅在出现新的、足以直接支持 `project_ownership` 的官方证据时推进；不重复已完成的 Gerstein / Khatia 案例核验。
