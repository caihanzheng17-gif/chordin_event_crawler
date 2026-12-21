# M7 收尾核对：BSO 与报告归档

日期：2026-12-21。只读调查与文档整理；生产输入和代码未改。

## 基线

- 分支 `master`；HEAD `0e6082e30b6cfcf34a336251135c7c3c63616597`，`origin/master` `8ed5a195895a100e657e9868dbe23e43fe62aed4`。本地领先两项文档提交；HEAD 上一提交 `0e6082e` 为 M7 五项场馆报告与索引提交。
- `M4_S3_CURRENT/current_run.json` 指向 `20261221-064830-618013`；`inputs/` 有 30 个正式来源文件。
- 工作树存在既有删除：`docs/delivery/source_audit/M7_REGIONAL_VENUE_CANDIDATES_20261221.md`、`REGIONAL_VENUE_SOURCE_REAUDIT_20261221.md`；并有同名或相关 `docs/reports/` 未跟踪文件、临时抓取目录和其他杭州文档。未覆盖、移动、暂存或清理这些材料。

## A. BSO 三场收尾

官方一手证据：[北京交响乐团 2027 新年新春发布报道](https://xinwen.bjd.com.cn/content/5b21d73be4b02439500383f1/s6b279d33e4b0e42f8f0461b7.html)（北京日报客户端，2026-12-20）确认 1 月 2 日歌剧《冷月无声》2027 北京新年音乐会、1 月 23 日《光荣绽放》2027 北京新春交响音乐会，均在人民大会堂万人大礼堂。两场由北京交响乐团参与；1 月 2 日范焘执棒，廖昌永、孙砾、林子豪出演，另有福州海峡交响乐团、福建艺术职业学院演出力量及北京音乐家协会合唱团；1 月 23 日郑健任艺术总监并执棒，包含《春节序曲》《我和我的祖国》《沁园春·雪》《今夜无人入睡》《灯火里的中国》等。该报道是可验证的一手新闻发布证据，但未取得 BSO 自站的对应逐场 JSP URL。未见可信开演钟点。

| 日期 | 官方标题/场馆 | 已确认演出者/节目 | 与生产 30 源匹配 | 状态与缺口 |
|---|---|---|---|---|
| 2027-01-02 | 歌剧《冷月无声》2027北京新年音乐会；人民大会堂·万人大礼堂 | 范焘；廖昌永、孙砾、林子豪；北京交响乐团、福州海峡交响乐团等 | 无生产精确记录命中；生产检索未命中不能证明未覆盖 | `UNRESOLVED`：无开演时间、BSO 详情 URL；不能断言 NET_NEW |
| 2027-01-09 14:30 | 《海雾与风暴——门德尔松与莫扎特》；北京艺术中心·音乐厅 | 李昊冉、阿比萨尔·捷杰耶夫；《赫布里底群岛》、莫扎特 K.491、第三交响曲《苏格兰》；[BSO 详情](https://www.ccbso.com/ychd/2400.jhtml) | 30 源检索未发现可确认同场项 | `UNRESOLVED`：精确场次身份已证实，但生产无命中不足以证明未覆盖 |
| 2027-01-23 | 《光荣绽放》2027北京新春交响音乐会；人民大会堂·万人大礼堂 | 郑健；杨洪基、阎维文、廖昌永、雷佳、王庆爽、孙砾等；节目见上 | 无生产精确记录命中；不能据此判无覆盖 | `UNRESOLVED`：无开演时间及 BSO 自站详情 URL；不能断言 NET_NEW |

生产复核范围是当前 30 个 NDJSON。关键词/日期/场馆命中核查未发现这三场的明确 Event；这是“未检出”，不是全量无记录的证明。1 月 2 日同日存在其他来源的维也纳新年音乐会记录，但其标题、乐团和场馆不同，不构成匹配。1 月 23 日的人民大会堂新春演出也不能只按“新春音乐会”词面与其他场馆/团体记录合并。三场均 UNRESOLVED，已证实 NET_NEW 为 0（非实际净增为零结论）。

决策：BSO 保持 `DISCOVERY_READY`，目前不建设独立 Adapter。重新进入建设决策的条件是取得三场精确场次生产记录对照，并证明至少一场未被覆盖且有持续供给价值。

## B. reports 文档归档盘点

仓库根目录不存在 `reports/`。实际有 21 份 Markdown 位于现有正式目录 `docs/reports/`；该目录已在当前文档体系中承载调查、阶段总结和专题实施报告。本轮没有根级文件可移动，故没有执行迁移，避免对既有删除和未跟踪文件造成覆盖。

按现有 21 个文件名及文档内容所标用途，分类如下（均已在 `docs/reports/`）：

- 来源调查/路线：`CHONGQING_SOURCE_SURVEY.md`、`CITY_SOURCE_ROADMAP.md`、`NATIONAL_SOURCE_EXPANSION_SURVEY.md`、`HANGZHOU_SOURCE_SURVEY.md`、`XIAN_SOURCE_SURVEY.md`、`XIAMEN_SOURCE_SURVEY.md`、`XIAN_XIAMEN_SOURCE_EXPANSION_ROUND3_20261217.md`、`XIAN_XIAMEN_ROUND2_DEEPENING_20261217.md`、`XIAN_SOURCE_CLOSURE_NEXT_STEPS_20261217.md`。
- 专项验证/接入/阶段交付：`HANGZHOU_SOURCE_SYSTEM_FINALIZATION_20261216.md`、`HPO_M4_INTEGRATION_20261218.md`、`HZPH_1_DELIVERY.md`、`HZPH_2_DELIVERY.md`、`SNPAC_OCR_PILOT_20261217.md`、`SNPAC_OCR_P2_CLAIM_IMPLEMENTATION_20261217.md`、`XIAMEN_SOURCES_ACCESS_20261216.md`、`XIAN_SNPAC_ACCESS_20261216.md`、`XIAN_XIAMEN_M4_VALIDATION_20261217.md`、`XIAN_XIAMEN_ROUND2_DEEPENING_20261217.md`、`XI_AN_XIAMEN_JOINT_RUN_20261216.md`。
- 区域场馆专项（工作树已有未跟踪副本）：`M7_REGIONAL_VENUE_CANDIDATES_20261221.md`、`REGIONAL_VENUE_SOURCE_REAUDIT_20261221.md`。它们仍在 `docs/reports/`，但对应 `docs/delivery/source_audit/` 路径呈删除状态；不在本轮恢复或提交范围。
- 两份区域场馆报告当前在 `docs/reports/` 是工作树已有未跟踪副本，原 `docs/delivery/source_audit/` 路径显示删除；本轮未把其纳入提交，也未推断为安全迁移。

扫描到正式 Markdown 对 `reports/` 的引用主要在 README 和文档正文；由于文件已经在 `docs/reports/`，本轮仅更新 README 中索引路径并核对现存位置，不批量改写历史报告正文。根级非文档运行材料：无（根级 `reports/` 不存在）。未发现可据此删除的副本；潜在重复以工作树中两个场馆报告副本和删除状态为限，留待工作树所有者确认。

## M7 状态核对

以当前指针与正式交付为生产事实，城市/来源矩阵保持既有内容，不因本轮调查改动。当前 30 源 Delivery 已发布；已调查候选不等于已接入。杭州大剧院维持低价值/观察，保利广州维持 OBSERVE，CPO 分类待 Owner 决策等事项仍按原正式报告处理。本轮仅增加 BSO 一手发布证据：两场人民大会堂场次被证实为真实具体活动，但生产覆盖状态仍未解决，不能据此关闭 M7 或宣称净新增。

核验结论：生产指针未变；没有修改生产 NDJSON、Adapter、来源注册表、Event/Frozen Core 或全局分类规则。文档链接只检查了本报告涉及的本地目标与 README 索引；没有对全仓历史链接运行会改写文件的工具。

