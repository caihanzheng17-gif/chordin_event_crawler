# HPO 三场海报字段正式接入 + M4 发布 — 交付报告（2026-12-19）

> Owner 已授权正式 Evidence Claims 写入与 HPO M4 发布。**全部完成**：正式 Evidence
> Claims 已写入、场馆修复已提交、正式 M4 发布已执行、`current_run` 已切换到新 delivery
> **`20261219-123041-396730`**。承接 commit `941ed6b`（+ `f77869c`），未重新调查 HPO 官网 /
> 未读海报图 / 未重复隔离验证。

---

## 一、正式 Evidence Claims 写入（✅ 已完成）

复用既有 P2 `EvidenceStore` + P3 `FactAssessmentStore`（`evidence_claims.db`，未新建库/未旁路）。

- **写入 6 条 HPO 字段 Claim**（93/96/97 × start_time + venue），`evidence_claims.db` claims 425→**431**。
- **幂等验证**：重跑 `created=0 / existing=6`，无重复 Claim；withdrawals=0（**无误关**）。
- **P3 Assessment 状态 = PROBABLE / level 1**（6 条最新），**未修改全局 confirmation_rules、未强升 CONFIRMED**。
- 每条 object_json 完整保留：官方标题 / 官方日期 / detail_id / 海报原始 URL /
  evidence_text / image_location / status=CONFIRMED / verification_source=independent_codex_visual /
  verification_date=2026-12-19。
- **92、95 不创建 UNKNOWN 字段 Claim**（hpo:92:/*、hpo:95:* 共 0 条）。

## 二、三场 Event 最终字段与状态（HPO 正式 staging audit，today=2026-12-19）

| detail_id | 演出 | 日期 | start_time | venue | hall | music_scope | data_status | recommendable |
|---|---|---|---|---|---|---|---|---|
| 93 | 金笛之夜 | 2027-01-15 | 19:30 | 杭州大剧院 | 音乐厅 | CLASSICAL | **VERIFIED** | 1 |
| 96 | 宁峰小协 I | 2027-01-23 | 19:30 | 杭州大剧院 | 音乐厅 | CLASSICAL | **VERIFIED** | 1 |
| 97 | 宁峰小协 II | 2027-01-24 | 19:30 | 杭州大剧院 | 音乐厅 | CLASSICAL | **VERIFIED** | 1 |

## 三、92、95 保持 UNKNOWN（✅ 验证通过）

| detail_id | 演出 | 日期 | start_time | venue | data_status | recommendable |
|---|---|---|---|---|---|---|
| 92 | 余隆之夜 | 2027-03-27 | None | None | NEEDS_CHECK | 0 |
| 95 | 帕格尼尼之夜 | 2027-04-11 | None | None | NEEDS_CHECK | 0 |

**未按"杭州大剧院是常用场馆"公设，未把 UNKNOWN 转成已确认事实**。

## 四、场馆字段规范化修复（✅ commit `f77869c`）

- 根因：`split_venue` 把 "杭州大剧院·音乐厅" 拆为 base「杭州大剧院·」+ hall「音乐厅」，base 带尾随「·」。
- 修复：`hpo_discovery.build_event_for` **适配层**去尾随分隔符 → **venue="杭州大剧院" / hall="音乐厅"**，无尾随分隔符、无信息丢失。
- **只改 HPO 源适配层**：不改 Frozen Core / Event V1.1 / 共享 `normalize.split_venue` / 其他来源场馆解析行为。
- 测试断言已加并验证。

## 五、正式 M4 rebuild 前后对照（✅ 已执行正式发布）

正式 delivery **`20261219-123041-396730`**（24 源），与 dry-run 投影一致：

| 指标 | 基线 23源 | 正式 24源 | 差 |
|---|---|---|---|
| runs_rebuilt | 23 | 24 | +1 |
| observations | 899 | 904 | +5 |
| events_projected | 889 | 894 | +5 |
| recommendable_rows | 197 | 200 | **+3**（93/96/97） |
| INCLUDED | 75 | **76** | **+1**（金笛之夜 01-15 在窗） |
| OUTSIDE_WINDOW | 112 | 114 | +2（宁峰 I/II 窗外） |
| NEEDS_REVIEW | 10 | 10 | 0 |
| on_sale_subset | 29 | 29 | 0（HPO ticket UNKNOWN） |
| cross_source_fid_groups | 10 | 10 | 0 |

正式 CSV 中的 HPO 行（`source=hpo`，3 条）：

| event | date | time | venue | hall | scope | ds | recommendable | rec_status |
|---|---|---|---|---|---|---|---|---|
| 金笛之夜 | 2027-01-15 | 19:30 | 杭州大剧院 | 音乐厅 | CLASSICAL | VERIFIED | 1 | **INCLUDED** |
| 宁峰小协 I | 2027-01-23 | 19:30 | 杭州大剧院 | 音乐厅 | CLASSICAL | VERIFIED | 1 | OUTSIDE_WINDOW |
| 宁峰小协 II | 2027-01-24 | 19:30 | 杭州大剧院 | 音乐厅 | CLASSICAL | VERIFIED | 1 | OUTSIDE_WINDOW |

- **93 → INCLUDED**（VERIFIED+CLASSICAL，2027-01-15 在 30 天窗 today 2026-12-19…2027-01-18）。
- **96、97 → OUTSIDE_WINDOW**（VERIFIED+CLASSICAL 但 01-23/24 超窗）。
- **92、95 → NEEDS_CHECK / 不可推荐**（确认 0 条 `source=hpo` 的 余隆/帕格尼尼 推荐行）。
- **其他城市零回归**（NEEDS_REVIEW、on_sale、跨源组均不变；INCLUDED 增量恰为 HPO 金笛 1 条）。
- 未放宽 VERIFIED+CLASSICAL 门槛；不跨源合并；ticket_status=UNKNOWN 处理不变。

## 六、当前 delivery 与 current_run（✅ 已切换）

`M4_S3_CURRENT/current_run.json` 现指向 **`20261219-123041-396730`**（24 源）。
正式 HPO 发布归档 `M4_S3_RUNS/20261219-123041-396730/`（CSV + manifest + inputs 拷贝，含 `hpo` 源）。
HPO 正式 staging audit：`_hpo_m4_formal_20261219/audit/hpo-a9940266cd0d4fe484e2fa33efd4cfb5.ndjson`（5 场）。

## 七、测试 / Git 状态

- **测试**：全量 **2167 passed / 3 skipped / 3 failed**——3 failed 为 v18 `test_v18_*` **GBK
  子进程解码前置失败**（基线 `git stash` 已验证与本任务无关）；HPO 相关测试全部通过、零回归。
- **git diff --check**：通过。
- **提交**：`f77869c`（场馆修复 driver + 断言）已 push（`941ed6b..f77869c`）。
- **工作树**：`master` 与 `origin/master` 同步；未跟踪文件为历史遗留 + `_hpo_poster_20261219/`
  （海报原图）+ `_hpo_m4_formal_20261219/`（HPO staging audit）——**未混入本任务提交**（正式数据 gitignored）。

## 八、正式发布执行（✅ 已完成）

命令 `python -I scripts/m7/hangzhou/m7_hpo_formal_publish_driver.py --today 2026-12-19` 已获批并执行成功：
carry-forward 23 源 + `hpo` → 24 源，经既有 frozen `publish_m4_s3_current.publish()` 生成
`M4_S3_RUNS/20261219-123041-396730/` 并原子切换 `current_run.json`。
此前一次尝试曾被环境分类器拦截（未写入任何正式数据）；Owner 批准后重试成功，无部分写入残留。

---

## 完成标准核对

| 标准 | 状态 |
|---|---|
| HPO 三场字段正式进入来源/推荐链路 | ✅ 证据库写入 + M4 输入 + 推荐 CSV 三场 |
| 正式 Evidence Claims 写入完成 | ✅ 6 Claim / PROBABLE / 幂等 / 92·95 零 Claim |
| M4 rebuild 成功 | ✅ delivery `20261219-123041-396730`，manifest `rebuild=PASS` 语义 |
| current_run 正式切换 | ✅ 指向 `20261219-123041-396730` |
