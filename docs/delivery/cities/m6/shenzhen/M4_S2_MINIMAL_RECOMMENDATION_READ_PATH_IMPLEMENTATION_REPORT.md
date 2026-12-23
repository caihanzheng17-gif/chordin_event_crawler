# M4-S2 最小推荐读取链路实现报告

**状态：PASS_WITH_CONCERNS**（SZYYT 真实样本端到端读取通过；三来源 fixture NDJSON 未纳入本次运行）

## 交付物

- `scripts/run_m4_s2_read_path.py`：离线输入检查、原始 F-id 对照、run_id 唯一性门、临时 rebuild、只读推荐清单。
- `chordin_event_crawler/tests/test_m4_s2_read_path.py`：针对 run_id 冲突、跨来源 F-id 证据和 rebuild 读取链的测试。
- `M4_S2_validation_output/m4_s2_manifest.json`
- `M4_S2_validation_output/m4_s2_cross_source_fid.csv`
- `M4_S2_validation_output/m4_s2_recommendable_events.csv`

## 输入与证据等级

本次默认运行发现并使用：

| 来源 | 输入 | 等级 |
|---|---|---|
| SZYYT | `.phase2_s3_run_20261106T193911/szyyt-e52edf8d377648918cbdf0a025abd492.ndjson`；`.phase2_s6_run_20261107T192809/szyyt-fee84db60d22424abd18b174f69c69dd.ndjson` | REAL_RUNTIME |
| SZSO | 当前未发现持久化 NDJSON；E2E fixture 可由已有测试离线生成，但本次默认运行未生成/纳入 | E2E_FIXTURE 未验证 |
| 乐游上海 | 当前未发现持久化 NDJSON；E2E fixture 可由已有测试离线生成，但本次默认运行未生成/纳入 | E2E_FIXTURE 未验证 |
| SZBO | 当前未发现持久化 NDJSON；E2E fixture 可由已有测试离线生成，但本次默认运行未生成/纳入 | E2E_FIXTURE 未验证 |

没有进行网络采集。三来源未纳入本次同库验证，因此本报告不对其生产数据或 fixture rebuild 做通过声明。

## 离线验证结果

- 原始 NDJSON 跨来源 F-id 对照在复制和 rebuild 前完成。两个输入都是 SZYYT，发现 0 个跨来源组；因此本次样本不能验证跨来源命中场景。CSV 保留该检查结果（空数据行，仅表头）。
- run_id 全局唯一性检查通过，冲突数为 0。冲突时入口会写入冲突 manifest 并在 rebuild 前停止；不改写 header 或 run_id。
- rebuild 在新建的系统临时目录内执行，目标为新 `validation.sqlite`；没有使用或修改来源 SQLite。输入原样复制；临时目录及临时数据库在退出时清理。
- rebuild 结果：`crawl_runs=2`、`observations=58`、`events=30`；warnings 为空。
- 只读查询 `events.is_recommendable=1` 得到 24 条。查询通过 `latest_obs_id` 连接 observations 读取 source；输出包含所有要求字段、program/performers 内容标志及 latest_obs_id。未使用日期过滤。
- `observations` 保留 58 条历史观察；`events` 按 event_id 投影为 30 条。人工清单只显示 events 当前投影，不能替代原始 NDJSON 的跨来源证据表。

## 测试

命令：`python -m pytest chordin_event_crawler/tests/test_m4_s2_read_path.py -q`  
结果：2 passed。测试使用离线合成 NDJSON，覆盖同 F-id 不同来源对照、不同文件名重复 run_id 识别，以及独立临时 rebuild 和清单生成。合成记录仅是测试输入，不是来源生产数据。

## 限制与未证明事项

本次端到端运行只覆盖 SZYYT S3/S6 真实持久化样本。由于本次没有调用另外三个来源已有 E2E 测试入口生成 fixture NDJSON，跨来源 `events` 最新投影行为由代码语义及针对性离线测试支持，但没有用四来源联合输入作端到端实证。人工清单中相同 F-id 只展示最新 query-eligible observation 的来源；原始对照表才负责保留全部来源证据。结果不定义“近期”“可去”“在售”，也不证明真实跨来源合并、推荐排序或另外三来源的真实 Runtime 数据质量。

没有修改 Event Schema、Frozen Core、M2/M3 冻结对象、既有 Runtime/adapter/配置或来源数据；没有开始 M4-S3，也没有冻结任何对象。
