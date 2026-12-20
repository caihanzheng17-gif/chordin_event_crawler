# M7 全国次要城市来源建设收尾批次 —— 最终收口报告（工作线 F）

- **Date**: 2026-12-20（北京时间）
- **任务**: M7 收尾批次（A1/A2/B/C/D/E/F 六条工作线）**最终收口 F**
- **性质**: **最终交付汇总 + 来源状态表 + 城市覆盖矩阵 + 架构复查 + M8 边界**
- **生产指针**: `M4_S3_CURRENT/current_run.json` → **`20261220-050042-884857`**（28 源，local_today=2026-12-20）

---

## 〇、批次总览（A–F 全部完成）

| 工作线 | 内容 | 结果 | 关键交付 |
|---|---|---|---|
| **A1** 温州大剧院 wzdjy | Adapter 实现 + 隔离 + **正式发布** | ✅ **PUBLISHED** | delivery `20261220-050042-884857`（28 源）/+1 INCLUDED（肖邦全集I）/零回归 |
| **A2** 温州高新文化艺术中心 | 独立只读调查 | ✅ **DEFER** | 运营官网内部门户、不在保利体系、宁峰数据在 app 墙内 |
| **B** 重庆官方演出审批 | Discovery 层实现（DISCOVERY_ONLY） | ✅ **IMPLEMENTED** | `cq_whly_approval.py`+run+10 测试；国泰两场交响独立增量 |
| **C** 吴氏历史城市覆盖矩阵 | 只读分析 + 报告 | ✅ **DONE** | 武汉=已过期线索、重庆=零提及；无需开发 |
| **D** 宁波完整重调查 | 扩面只读侦察 | ✅ **DEFER（证据更强）** | 保利后端不覆盖宁波（决定性）、市/省审批无逐场 |
| **E** 既有/未发布来源纠偏 | 审计 + szdjy 修复 | ✅ **DONE** | szdjy 结构失效改显式失败；cpo 结构 DEFER |
| **F** 最终收口 | 汇总+状态表+覆盖矩阵+架构+M8 边界 | ✅ **DONE** | 本报告 |

**本批次代码/正式数据变更**：正式发布 1 个新城市源（wzdjy，18→28 源链新增温州）；实现 1 个审批 Discovery 层（cq_whly_approval，不产 Event）；修复 1 个真实"静默丢弃"bug（szdjy）。**零 Frozen Core / 全局分类边界 / 票态规则改动**。

## 一、来源状态表（Event + Discovery 全量盘点）

### 1.1 生产 M4 正式 28 源（当前 delivery `20261220-050042-884857`）

| 城市 | 生产源 | 逐场/发现 | 备注 |
|---|---|---|---|
| 北京 | bmh / cnso / ncpa / tjyy8 | 逐场 + 发现 | BMH 北京音乐厅、CNSO 中国交响、NCPA 国家大剧院、TJYY8 |
| 上海 | leyou / mh / shoac | 逐场 + 发现 | LeYou 乐游、Mh 上海音乐厅、SHOAC 东艺 |
| 广州 | gso / gzdjy / xinghai | 逐场 | 广州交响、广东大剧院、星海 |
| 深圳 | szbo / szso / szyyt | 逐场 | 深圳交响、深圳大剧院(票台)、深圳音乐厅 |
| 香港 | hkaf / hkphil / lcsd | 逐场 + 发现 | 香港艺术节、香港管弦、康文署 |
| 杭州 | zjso / hpo | 逐场 | 浙江交响、杭州爱乐 |
| 西安 | snpac | 逐场 | 陕西大剧院/西安音乐厅票台 |
| 厦门 | xmpo / mndxy | 逐场 | 厦门爱乐、闽南大戏院 |
| 无锡 | wxdjy / wuxisymphony | 逐场 | 保利平台、无锡交响 |
| 武汉 | whqt | 逐场 | 琴台大剧院/音乐厅（2026-12-20）|
| 重庆 | cqdjy | 逐场 | 重庆大剧院（2026-12-20）|
| **温州** | **wzdjy** | 逐场 | **温州大剧院（2026-12-20，本批次 A1 新增）** |
| 全国 | anticket / gzdjy(票) | 发现 | 多品类票台、覆盖盘 |

### 1.2 已实现但未发布 / Discovery / 候选 / 线索层（本批次处置）

| 源 | 城市 | 性质 | 本批次处置 |
|---|---|---|---|
| **cq_whly_approval** | 重庆 | 审批 Discovery（新实现）| **新增**（DISCOVERY_ONLY，不产 Event）|
| gd_whly_approval | 广东 | 审批 Discovery | 既有（不产 Event）|
| cpo | 北京 | Event 源 | 结构 DEFER（2026-27 逐场页上线后可发布）|
| szdjy | 深圳 | Event 源 | **修复**（结构失效显式告警）+ DEFER 待重采 |
| sso | 上海 | Event 源 | 结构无法推荐（price 门禁 NEEDS_CHECK）|
| hpo_discovery / beijingtourism | 杭州/北京 | Discovery 网 | 非 Event 源 |
| snpac_ocr | 西安 | P2 Claim 层 | 候选证据，非 Event |
| kajimoto / wupromotion / wu_project_lead / wu_project_announcement | 全国 | 项目线索层 | 非 Event 源，维持 |
| verbier_festival | 全国 | 英文场 | 恒 NEEDS_CHECK（跨语言）|

## 二、城市覆盖矩阵（本批次新增覆盖 ✅）

| 城市 | 生产来源覆盖 | 本批次状态 | 增量 |
|---|---|---|---|
| 北京/上海/广州/深圳/香港/杭州/西安/厦门/无锡/武汉/重庆 | 已覆盖（既有）| 维持 | — |
| **温州** | **wzdjy（温州大剧院）+ DEFER（高新中心）** | **✅ 新覆盖** | +11 obs / +1 窗内古典 INCLUDED |
| 宁波 | —（无可用逐场源）| **DEFER（维持，证据更强）** | 保利不覆盖/审批仅计数 |
| 贵阳 | — | 维持 DEFER（上阶段）| 无逐场源 |
| 澳门/台北/高雄 | — | 不在大陆接入路线 | 吴氏历史覆盖但无首方源 |

**本批次城市净增量**：全国城市覆盖 11 → **12**（温州）。

## 三、架构复查（本批次零 Frozen Core 冲击）

- **Frozen 复用**：本批次所有改动仅经 **不变的** `build_event / validate / classify / make_event_id / normalize / recommend` 冻结链。无任何 Frozen Core / 推荐筛选规则 / 票态规则改动。
- **CITY_TZ / _CITY_CANONICAL**：本批次新增 `"温州": "Asia/Shanghai"`（recommendation_filter）+ `"温州市": "温州"`（normalize）——与既往每城接入一致的合规扩展，非规则改版。
- **Registry**：新增 `wzdjy`（保利体系）与（cq_whly_approval 为独立 Discovery 模块未入 registry，与 gd 同惯例）登记，只读能力登记。
- **一致性**：wzdjy 与既有 wxdjy/whqt/cqdjy 共用同一保利 platform-backend 契约；`cross_source_fid_groups` 保持 10（无跨源误合并）；ticket_status 恒 UNKNOWN（不虚构在售态）。
- **测试基线**：全量 **2240 passed / 3 skipped**（3 skip 环境 symlink 权限，与批次无关）。

## 四、M8 边界（本批次结束 → 下一里程碑建议）

本批次（M7 收尾）结束后，以下为**明确不属于 M7 收尾、建议归入 M8** 的待办（均需 Owner 决策）：

1. **冻结 `classify.py` 作曲/乐团词表扩展**：温州（维也纳皇家/格鲁吉亚）、重庆（维也纳之声）、武汉（8 场交响）、此前多城——真实交响新年音乐会因裸泛词"新年音乐会/乐团"判 None/NEEDS_CHECK，不 recommendable。**改 classify=Frozen Core 超本批次边界**，M8 需 Owner 授权扩展 `CLASSICAL_COMPOSERS`（含 柴可夫斯基/施特劳斯/维也纳之声/格鲁吉亚爱乐等别名）。
2. **szdjy 重采样/接 `ticket.szdjy.net` SPA**：深圳保利源页改版后恢复（M7 批次仅修「静默丢弃」告警，未重采）。
3. **cpo 2026-27 逐场页接入发布**：等待官网 per-concert `art_1701` 页上线后，接 run 驱动转 VERIFIED（预计窗内 +~2 INCLUDED）。
4. **宁波跟踪项**：当保利体系扩城覆盖宁波大剧院时主动复查。
5. **温州高新中心**：若 Owner 变更边界（授权小程序/抖音侧抓取）再议（当前不建议，成本收益不成比例）。

## 五、README 索引

`docs/README.md` 已更新：当前交付指针 → `20261220-050042-884857`（28 源）；新增温州行（wzdjy 发布 + 高新中心 DEFER）；重庆行补充审批 Discovery 实现。

## 六、合规与 Git

- 本批次所有代码/报告/测试已显式 `git add` 并提交、push；`HEAD == origin/master == c738ae0`（2026-12-20 收口时点）。
- 正式数据（M4_S3_RUNS/current_run）gitignored；fixtures/证据目录 git 未跟踪或按任务显式纳入。
- 无 `git add .`/`-A`、无 force-push/amend/rebase/squash；无其他 Agent 文件被触碰。
