# 西安→厦门 两城综合运行报告（2026-12-16）

> 阶段：西安→厦门城市来源接入（Task Set 3）。西安单城见
> `XIAN_SNPAC_ACCESS_20261216.md`，厦门单城见 `XIAMEN_SOURCES_ACCESS_20261216.md`。
> 本报告 = 两城跨来源/城市综合验证 + 正式链路候选汇总。

## 0. 总体结论

- 完成 **西安 snpac** 官方票务源 与 **厦门 xmpo+mndxy** 两源接入（一共 3 个新源），
  覆盖 2 个新城市；原则：**复用现有架构、最小改动、先发现真实具体场次、再进入推荐 Event**。
- **真实场次**：西安 snpac 12 场 + 厦门 3 场 = **15 场**（均真实具体日期+钟点）。
- **古典分类诚实（不放宽标准）**：冻结 `classify` 判定 **CLASSICAL = 3**（西安 2 + 厦门 1），
  全 VERIFIED + is_recommendable；但其中厦门唯一 CLASSICAL（克莱德曼）因**跨界**转 M4-S3
  NEEDS_REVIEW；西安 2 场 CLASSICAL 均窗口外。
- **窗内可正式推荐（INCLUDED）新增 = 0**：本阶段两城**不产生**可安全加入 M4-S3 正式数据的
  窗内推荐 Event。如实记录，不做强制交付。
- **live 状态**：西安 snpac live RUNNING 正常（22 条稳定）；厦门 xmpo/mndxy live 现被反爬/边缘
  阻断（xmpo=403，mndxy=连接被强关）→ 如实 RUNNING-BLOCKED，用真实快照完成离线验证。
- **Core 零改动**；Event V1.1 不变；ticket_status=UNKNOWN 保留；不因票务平台默认全古典；
  无自动跨源 merge；ProjectLead 不直接推荐。

## 1. 两城跨来源与城市验证（Phase 3）

| 检查项 | 结果 |
|---|---|
| `CITY_TZ["西安"]` / `CITY_TZ["厦门"]` | ✅ 均 `Asia/Shanghai` |
| `_CITY_CANONICAL["西安市"]→西安` / `["厦门市"]→厦门` | ✅ |
| registry 覆盖 | ✅ `sources_for_city(西安)=['wu','snpac']`；`sources_for_city(厦门)=['xmpo','mndxy']` |
| 时区换算 | ✅ UTC+8（CITY_TZ 现有机制，无手工偏移） |
| Event 生命周期 | ✅ build_event→make_event_id→apply_lifecycle→sqlite_store（15 场均含 event_id/source） |
| 不完整信息不推断 | ✅ 无 start_time 的公告/区间不产 Event；ticket_status 全 UNKNOWN 不见证推断 ON_SALE |
| 无自动跨源 merge | ✅ 15 场 event_id 互异（snpac/西安 与 xmpo/mndxy/厦门 独立，不合并） |
| ProjectLead 不直接推荐 | ✅ 本阶段无 ProjectLead 事件进入 Event 候选 |
| ticket_status=UNKNOWN 保持 | ✅ |

## 2. 正式链路候选汇总（Phase 4）

状态：三个源均 **IMPLEMENTED → REGISTERED → RUNNING（西安 live OK / 厦门 offline OK）→
FORMAL_DELIVERY 候选统计就绪（未切指针）**。

> 纪律：**不得将 DiscoveryRecord、项目线索或未经验证的候选计为推荐 Event**。以下「推荐」均为
> VERIFIED + CLASSICAL（`is_recommendable`）。本阶段**不执行 M4-S3 current pointer switch**
> （需 Owner 另行授权）。

| 指标 | 西安 snpac | 厦门 xmpo | 厦门 mndxy | 两城合计 |
|---|---|---|---|---|
| 真实场次 | 12 | 1 | 2 | **15** |
| 古典音乐 CLASSICAL | 2 | 0 | 1 | **3** |
| VERIFIED | 4 | 0 | 1 | **5** |
| 推荐（CLASSICAL+VERIFIED） | 2 | 0 | 1 | **3** |
| 窗口内 [12-16..01-15] 全部 | 9 | 1 | 2 | **12** |
| 窗口内 CLASSICAL | 0 | 0 | 1 | **1** |
| **窗内可正式推荐（INCLUDED）** | **0** | **0** | **0** | **0** |

### 各窗内 CLASSICAL 候选的诚实处置

1. **厦门 mndxy 克莱德曼 12-23**（CLASSICAL+VERIFIED+is_recommendable）：艺人命中
   CROSSOVER_ARTISTS，且 mndxy 无 program 证据 → M4-S3 冻结过滤器判 **NEEDS_REVIEW**，
   **不自动 INCLUDED**（需人工复核曲目才放行）。
2. **西安 美声魅力 01-16 / 芭比 01-23**（CLASSICAL+VERIFIED）：均**窗口外**；随窗口滑动
   （进入 01-16/01-23）将自然进入推荐窗口。窗内 CLASSICAL=0。

## 3. 真实采集结果

| 源 | live 真实抓取 | 离线真实快照 |
|---|---|---|
| snpac（西安） | ✅ 稳定 22 条 → 12 场音乐会 | fixture hotprograms_20261216.json（22 条） |
| xmpo（厦门） | ⛔ 403（当前反爬） | fixture news_20261216.json（30 条 → 1 未来） |
| mndxy（厦门） | ⛔ 连接被强关 | fixture searchV5_20261216.xml.txt（2 条租场） |

## 4. 测试与回归

- 新增：`test_snpac_adapter.py`（9）+ `test_xmpo_adapter.py`（9）+ `test_mndxy_adapter.py`（8）。
- 全量 pytest：**2078 passed / 3 skipped / 3 failed**。
  - 3 failed：既有 `test_v18_*` GBK 子进程解码环境问题（杭州阶段已记录，非本次）。
  - 3 skipped：symlink 权限环境限制（WinError 1314），非逻辑跳过。
  - 相对上一正式基线 2046 passed，全量净增 32，**零回归**。

## 5. 提交记录与 Git 状态

- 西安提交（已 commit，待 push）：`076a936` —— `feat(xian): add SnPAC official ticketing
  source adapter + 西安 city support`（含 normalize/recommendation_filter 城市支持、snpac、
  registry、fixtures、tests、西安报告）。
- 厦门提交（本阶段，待 commit+push）：将含 `xmpo.py`/`mndxy.py`/`run_xmpo.py`/`run_mndxy.py`/
  `test_xmpo_adapter.py`/`test_mndxy_adapter.py`/`fixtures/xmpo/`/`fixtures/mndxy/`/
  `registry.py`（+xmpo/mndxy 能力）/厦门报告/两城综合报告。
- 分支 `master`；`origin/master`；西安提交仍 ahead 1（此前 GitHub 网络瞬时不稳）——
  按分城市提交，最终一并 push 西安+厦门。
- **Core 冻结文件零改动**；**正式生产指针未切**（`current_run` 仍 `20261216-112131-710371`）。

## 6. 未完事项及原因

1. **厦门 live 反爬/边缘阻断**（xmpo 403、mndxy 连接强关）：已用真实快照完成离线验证；
   待反爬窗口恢复后可 real-run 复核（厦门 source 已达 IMPLEMENTED，RUNNING 受 live 外因暂阻）。
2. **新年音乐会影响分类缺口**：西安 9 场窗内音乐会 + 厦门维也纳皇家，多为真实古典乐团，但
   **仅凭 title 冻结 classify 无法判 CLASSICAL**（无作曲/曲目证据）→ 保持 None/NEEDS_CHECK，
   不强标（与北京 title-only 回归同类）。若日后接入节目单/作曲证据可正确升 CLASSICAL。
3. **xmpo 俄罗斯的虹光** Content 载曲目（格林卡）但冻结 classify 仍 None —— 真实缺口，诚实记录。
4. **克莱德曼跨界 → NEEDS_REVIEW**：需人工复核曲目才可放行默认推荐（M4-S3 拒绝规则，非本阶段超范围）。
5. **重庆**：本阶段不开发推荐 Adapter（遵照 Owner）。
6. **正式 pointer switch**：已备 FORMAL_DELIVERY 候选统计，但本阶段**不执行**；窗内可推荐新增=0，
   实际即便授权也无新行可加（后续窗口滑动或曲目证据可解锁）。

## 7. 下一步建议

- 待 Owner 授权后，可将「窗口滑动到 01-16/01-23」后的西安 2 场 CLASSICAL 作为增量正式候选。
- 厦门 live 反爬恢复后 real-run 复核 xmpo（页后续场次）与 mndxy。
- 若要解锁更多窗内 CLASSICAL，最有效 = 为 snpac/mndxy/xmpo 接入**节目单/曲目证据**（目前无稳定
  可逆 detail API），或对 xmpo Content 曲目段做更深作曲映射（须在冻结 classify 之外、经 Owner 评审）。
