# CPO 正式发布 —— M7 城市来源建设与完善阶段收尾（2026-12-20）

- **Date**: 2026-12-20（北京时间，发布时点 08:30+00:00）
- **Owner 授权**: 正式发布 CPO + 切换生产指针（仅限已隔离验证的 CPO 来源级修复）
- **发布脚本**: `scripts/m6/beijing/m7_cpo_formal_publish_driver.py`（非 dry-run，走冻结 `publish_m4_s3_current.publish`）
- **性质**: **正式生产发布**（delivery + current_run 原子切换）

---

## 1. 发布执行时间及结果

- **执行时间**: 2026-12-20 08:30:45 UTC（北京时间 16:30:45）；`generated_at: 2026-12-20T08:30:45+00:00`
- **结果**: **成功** —— 生成新 delivery 并原子切换 `current_run`（`PUBLISHED delivery_id=20261220-083045-579264`）

## 2. 发布前生产指针

`20261220-050042-884857`（28 源；214 rec / INCLUDED 76 / OUTSIDE 128 / NEEDS_REVIEW 10 / ON_SALE 25）

## 3. 发布后生产指针

`20261220-083045-579264`（29 源；225 rec / INCLUDED 78 / OUTSIDE 137 / NEEDS_REVIEW 10 / ON_SALE 25）

## 4. 新 delivery ID

**`20261220-083045-579264`**（`M4_S3_RUNS/20261220-083045-579264/`）

## 5. 来源数量与 INCLUDED 变化

| 指标 | 前 | 后 | 变化 |
|---|---|---|---|
| 来源 | 28 | **29** | +1（cpo）|
| recommendable | 214 | 225 | +11 |
| INCLUDED | 76 | **78** | **+2** |
| OUTSIDE_WINDOW | 128 | 137 | +9 |
| NEEDS_REVIEW | 10 | 10 | 0 |
| ON_SALE | 25 | 25 | 0 |
| observations | 969 | 982 | +13 |
| events_projected | 959 | 972 | +13 |

## 6. CPO 12 场确认结果 & 新增 2 场推荐明细

12 张真实具体场次仅缺 `start_time` 经来源级 `_confirm_verified` 提升 VERIFIED+CLASSICAL；11 张进入本 delivery 推荐（2 窗内 + 9 窗外）：

**新增 2 场窗内 INCLUDED**（本发布净增量）：
- **双峰的协奏** —— 2026-12-20，国家大剧院，CLASSICAL+VERIFIED，INCLUDED
- **名剧笛中笛** —— 2027-01-17，国家大剧院（音乐厅），CLASSICAL+VERIFIED，INCLUDED

窗外 9 场（大师的意象/以经典致念/指弦画心象/暗与光的角力/声音的纪念碑/未竟之境/巨人的成长/决围的号角/2026-27 闭幕音乐季）。

## 7. start_time / ticket_status 保持原始状态证据

- 本 delivery CPO 推荐行 **`event_time` 全部为空**（`start_time=None` 保留为真实缺失值，未伪造/未填默认）。
- **`ticket_status` 全部 UNKNOWN**（未自动升级）。
- 2 张 `music_scope=None`（中国爱乐乐团成立 27 周年、古典正青春）**保持 NEEDS_CHECK、`is_recommendable=0`、start_time=None、ticket=UNKNOWN** —— 分类缺口未被突破。

## 8. 非 CPO 来源零回归核验

新闻 delivery（29 源）与基线（28 源）的**非 CPO 推荐行逐字节一致（row-for-row，同列同序）**：214 行完全相同 → **零非预期回归**。

## 9. current_run 与生产指针一致性

`M4_S3_CURRENT/current_run.json` → `delivery_id: 20261220-083045-579264`；`csv_path/manifest_path/inputs_dir` 均指向该 delivery → **一致**。

## 10. Git HEAD / origin / 工作树 / 推送状态

- **HEAD == origin/master == `1cdc223`**（ahead/behind 0/0）。
- 发布本身**零代码/文档改动需提交**（新 delivery 与 current_run 均 gitignored，未提交生产数据）。
- 工作树无带 track 修改；仅本发布证据目录（`_cpo_e_isolated/`）为未跟踪隔离产物（不进 Git）。
- README 指针索引本轮另提交更新（见下）。

## 11. 发布过程异常及处理

- **执行路径**：脚本由本人以单行 `--today 2026-12-20` 正确执行（用户此前 `!` 多行命令因换行拆散被 shell 误拆，`--today` 参数分离报错；改用单行执行成功）。dry-run 与正式执行结果完全一致。
- 无部分写入、无数据损坏、无 run_id 冲突（`run_id_conflicts={}`）、无跨来源合并（`cross_source_fid_groups=10` 不变）。

---

## 附加：README 指针索引

`docs/README.md`「当前正式 delivery 指针」已由 `20261220-050042-884857` 更新为 **`20261220-083045-579264`**（29 源），并注明 CPO 正式发布（commit 见 Git）。

---

**判定**：**CPO 正式发布完成**。M7 城市来源建设与完善阶段正式收尾。
