# HPO 三场海报字段正式接入与 M4 发布（2026-12-19）

**状态：正式发布完成。** 本交付承接代码提交 `941ed6b`、`f77869c`；正式 M4 delivery 为 `20261219-123041-396730`，`M4_S3_CURRENT/current_run.json` 已原子切换至该 delivery。

## 一、正式证据写入

复用现有 P2 EvidenceStore 与 P3 FactAssessmentStore，正式写入 `evidence_claims.db`：

- Claims：425 → 431，新增 6 条（detail_id 93/96/97 × start_time/venue）。
- 幂等复跑：created=0；withdrawals=0，无重复写入或误关闭。
- 六条 P3 Assessment 均为 `PROBABLE / level 1`；未修改全局 `confirmation_rules`，未强制升级 CONFIRMED。
- 原始核验元数据完整保留：标题、日期、detail_id、poster URL、evidence_text、image_location、`status=CONFIRMED`、`verification_source=independent_codex_visual`、核验日期 2026-12-19。
- detail_id 92、95 的未知时间/场馆不创建 Claim。

## 二、正式 Event 结果

| detail_id | 演出 | 日期 | 时间 | venue | hall | scope | data_status | recommendable | M4 |
|---|---|---|---|---|---|---|---|---:|---|
| 93 | 金笛之夜 | 2027-01-15 | 19:30 | 杭州大剧院 | 音乐厅 | CLASSICAL | VERIFIED | 1 | INCLUDED |
| 96 | 宁峰莫扎特小协 I | 2027-01-23 | 19:30 | 杭州大剧院 | 音乐厅 | CLASSICAL | VERIFIED | 1 | OUTSIDE_WINDOW |
| 97 | 宁峰莫扎特小协 II | 2027-01-24 | 19:30 | 杭州大剧院 | 音乐厅 | CLASSICAL | VERIFIED | 1 | OUTSIDE_WINDOW |

detail_id 92（余隆，2027-03-27）与 95（帕格尼尼，2027-04-11）继续保持 `start_time=None`、`venue=None`、`NEEDS_CHECK`、不可推荐；未按常用场馆推断。

场馆拆分问题由 commit `f77869c` 在 HPO 适配层修复：最终 `venue=杭州大剧院`、`hall=音乐厅`，未修改共享 `normalize.split_venue`、Frozen Core 或其他来源行为。

## 三、正式 M4 增量

正式 delivery：`20261219-123041-396730`，24 个来源输入。

| 指标 | 23 源基线 | 24 源正式 | 增量 |
|---|---:|---:|---:|
| observations | 899 | 904 | +5 |
| events_projected | 889 | 894 | +5 |
| recommendable_rows | 197 | 200 | +3 |
| INCLUDED | 75 | 76 | +1 |
| OUTSIDE_WINDOW | 112 | 114 | +2 |
| NEEDS_REVIEW | 10 | 10 | 0 |
| on_sale_subset | 29 | 29 | 0 |
| cross_source_fid_groups | 10 | 10 | 0 |

HPO 新增 3 条 recommendable：金笛之夜进入 INCLUDED，宁峰 I/II 在窗口外进入 OUTSIDE_WINDOW。其他城市零回归；票务状态仍为 UNKNOWN；未放宽 `VERIFIED + CLASSICAL` 推荐规则，未进行跨源自动合并。

## 四、发布与质量边界

- `current_run.json` 已原子切换至 `20261219-123041-396730`；旧 delivery `20261219-072603-148193` 保留。
- Frozen Core、Event V1.1、M4 推荐门槛及全局 P3 确认规则未修改。
- HPO 正式 staging audit 保留在本地 gitignored 运行目录；正式运行数据（M4 runs、current_run、evidence_claims.db）不提交到 Git。
- 全量测试：2167 passed / 3 skipped / 3 failed。3 项为既有 v18 GBK 子进程解码前置失败，基线已复现；HPO 专项测试通过，`git diff --check` 通过。
- 代码提交 `941ed6b`、`f77869c` 均已推送 master。

本报告记录正式发布状态；隔离阶段的详细字段恢复、Claim 设计与验证过程见 [HPO_POSTER_FIELD_DELIVERY_20261219.md](https://github.com/caihanzheng17-gif/chordin_event_crawler/blob/master/docs/verification/HPO_POSTER_FIELD_DELIVERY_20261219.md)。
