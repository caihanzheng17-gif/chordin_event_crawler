# M6 北京、上海覆盖缺口梳理 — 下一步工作建议报告

**任务**: M6 北京/上海现有来源覆盖现状梳理 + 最值得处理缺口 + 最小可行改进建议。
**性质**: 只读现状梳理与建议，本轮不实施、不发布、不启动大规模改造。
**日期**: 2026-11-27（baseline today 参考当前交付 local_today=2026-11-26）
**结论**: 北京数量已达标但可执行字段弱；上海由 SHOAC 撑起总量但刷票/可购为空；**最值得立即做的上海增量 = 乐游 detail-bridge VERIFIED 场次入链**（5 条窗内可推荐流失中）。

---

## 一、现状基线（当前正式推荐交付 20261127-105809-426468，local_today=2026-11-26）

全量 recommendable=86：深圳 32 / 北京 32 / 上海 22。
窗内 INCLUDED=55：北京 29（NCPA 27 + 北京音乐厅 2）、上海 17（SHOAC 15 + 上海音乐厅 2）、深圳 9。
**跨全部 INCLUDED：ticket_saleable=0；ticket_status UNKNOWN=35/55。** 这是可执行/可购层面的全局短板。

---

## 二、北京来源与覆盖

| 来源 | 正式入口 | 链内? | 可建 Event? | 真实未来证据 | 可执行字段 | 主要限制 |
|------|---------|-------|------------|-------------|-----------|---------|
| NCPA | run_ncpa_real.py / run_ncpa_offline.py | ✅ 29 推荐/27 INCLUDED | 是（日期+厅+19:30） | .m6_ncpa_real_run 68 事件，窗内 11-23..12-21 全未来 | **全 None**：program/performers/price=None，ticket 恒 UNKNOWN，source_url=栏目级 | 源端 calendar 无曲目/票价；wticket 被墙；ycxm 详情 id 映射无源 |
| 北京音乐厅 | run_beijing_music_hall.py | ✅ 3 推荐/2 INCLUDED | 是（日期+start_time，venue_hall=null） | 7 事件 11-22..12-31；3 VERIFIED+CLASSICAL；ticket ON_SALE + 真实票价 | **program/performers=None**，source_url="" 恒空 | 标题级 classify 低估（CNSO 季场次落 NEEDS_CHECK）；无逐场跳转链接 |
| CNSO | 无 run，仅 smoke | ❌ | 是但恒 NEEDS_CHECK（无时刻/价/票态） | 磁盘无 NDJSON；live 近 0 未来（新闻流多回顾） | 弱 | 无法构 VERIFIED |
| CPO | 无 run，仅 smoke | ❌ | 是（元数据最优：program/conductor/soloists，覆盖保利/中山） | 磁盘无 NDJSON；fixtures 为 2026 上半年过季 | price=None/ticket UNKNOWN；cpolive HTTP-only | 未接链 + 无窗内真实证据 |
| 北京旅游网 | 无 run，仅 smoke | ❌ | 是（周台账，覆盖长尾场馆） | 磁盘无 NDJSON；每周古典占比极小 | 无 price/状态 | 周频 + 需分页 harness |

**北京关键结论**：数量达标（NCPA 为主力 27/29 INCLUDED），但 `ticket_saleable=0` + NCPA 全无曲目/票价 = 用户只看到"有演出+日期+场馆+厅"，看不到曲目/卡司/票价/跳转。核心瓶颈在 **NCPA 详情/曲目补充**（源端限制：ycxm id 映射 + wticket 均不可及）。

---

## 三、上海来源与覆盖

| 来源 | 正式入口 | 链内? | 可建 Event? | 真实未来证据 | 可执行字段 | 主要限制 |
|------|---------|-------|------------|-------------|-----------|---------|
| SHOAC(东艺) | run_shoac.py | ✅ 18 推荐/15 INCLUDED | 是 | M7 real run 75 事件（VERIFIED 24/NEEDS_CHECK 51）；CLASSICAL 18 全窗内 15 | program 留空如实；ticket 恒 UNKNOWN | 合唱误判保留；ticket 源端无 |
| 上海音乐厅 | run_shanghai_music_hall.py | ✅ 4 推荐/2 INCLUDED | 是 | id-walk；2 VERIFIED+CLASSICAL | ticket UNKNOWN | 已正式；量小 |
| Anticket(大剧院/大歌剧院) | run_anticket.py | ❌（仅验证未入链） | 是 | **今日真实 run 5 条未来**（12-06/12-31/2027-01-14/02-08/02-10，2 VERIFIED+CLASSICAL） | ticket UNKNOWN（1125 门禁） | 未并入正式链；1125 |
| **乐游(LeYou)** | run_leyou_shanghai.py | ⚠️ Discovery 变体在链 330 条全 NEEDS_CHECK→**0 推荐** | 是 | **.m6_leyou_detail_run 有 detail-bridge 变体：9 VERIFIED+CLASSICAL，含真实票价，5 条在窗内(11-26..12-26)** | detail 变体有 ticket_price/start_time；Discovery 变体无 | **正式链用了 Discovery 变体（全 NEEDS_CHECK），浪费 9 条可推荐上海场次** |
| Wu Promotion | run_wu_promotion.py | ❌ | 否（仅范围/城市列表） | M7 real run 0 Event | — | Case C 阻塞（逐场数据缺失），Closed |
| KAJIMOTO | run_kajimoto.py | ❌ | 否（今日 0 事件） | M7 real run 0 Event | — | Closed（过去/无未来） |

**上海关键结论**：总 INCLUDED=17（SHOAC 15 撑起），但全部 ticket UNKNOWN、`saleable=0`。**最大立即增量 = 乐游 detail-bridge 的 9 条 VERIFIED+CLASSICAL 场次未入正式链**（窗内 5 条流失），且跨 4 场馆（上交 4/东艺 2/上音 2/贺绿汀 1）。Anticket 今日 5 条未来场次也是未并入的上海增量。
> 注：乐游 9 VERIFIED 中含 `扬·利谢茨基钢琴独奏 2026-12-09`——与吴氏巡演调查中的 in-window tour 相呼应（跨源候选线索）。

---

## 四、最重要的 3 个以内缺口（按影响排序）

1. **上海·乐游 detail-bridge 场次未入正式链（最高性价比）**
   正式链用 Discovery 变体（330 全 NEEDS_CHECK→0 推荐），丢失 detail 变体已实证的 **9 条 VERIFIED+CLASSICAL（窗内 5）**含真实票价。这是"已发现且可进入 Event"但目前被浪费的场次，非新开发。

2. **北京·NCPA 详情/曲目与票价缺失（全局可执行字段最大短板，源端受限）**
   NCPA 是北京主力（27/29 INCLUDED）却全无 program/performers/price + 恒 UNKNOWN + 栏目级 source_url。根因=calendar 源端不含这些，wticket 被墙，ycxm 详情 id 映射无源（M6 已论证 NOT_READY）。**可执行改进空间有限，属需立项/源端协商**。

3. **跨北京/上海：窗内 `ticket_saleable=0`（可购/可执行 UX 短板）**
   55 条 INCLUDED 无一可购；35 条 ticket UNKNOWN。根源=多源未来场次票态接口被 1125 门禁或源端不售。非代码单点，属产品/规则立项（如"预开售 UNKNOWN 如何呈现"语义）。

---

## 五、每个缺口的最小修正建议

**缺口 1（乐游入链）— 推荐优先执行**
- 复用既有 detail-bridge opt-in 路径（M6 LeYou detail bridge 已验证产出 9 VERIFIED），把 detail 变体作为正式 `run_leyou_shanghai` 的入链输入，替换/并接当前 Discovery 全 NEEDS_CHECK 变体。
- 不改 Event V1.1 / Frozen Core / 推荐 / SQLite / dedup；仅"改用已验证的积累输出进正式链"，属接缝级接入（类似 M6 NCPA publish 的 publish(inputs,today) seam）。
- 预期：上海 INCLUDED +5（窗内）、+4 场真实票价、4 个新场馆覆盖增量。
- 边界：detail bridge 为 opt-in VERIFIED 路径，需确认其诚实性（不留伪 VERIFIED）；未动吴/KAJIMOTO。

**缺口 2（NCPA 详情）— 暂缓/需先立项**
- 不强行绕墙（M6 已 DEFER wticket / ycxm）。最小可行=仅把 NCPA ENRICH 作为独立只读旁路评估（不阻塞现有 29 推荐）。
- 若未来 wticket/ycxm 出现可及通道再重做；本轮不建议投入。

**缺口 3（可购语义）— 产品/规则立项**
- 非单点代码修；建议独立立项：窗内 UNKNOWN 票态/不可购场次如何呈现与排序（对齐 M6 SSO 空价表语义。不可单靠上游修复）。
- 不淘汰真实具体场次（边界），不把 UNKNOWN 当无效。

---

## 六、建议执行顺序

1. **先做缺口 1**（乐游 detail-bridge 入正式链，上海窗内 +5，改动最小、证据已有、诚实验证过的路径）。
2. **并行立项**缺口 3（可购/UNKNOWN 呈现语义，产品决策，非代码）。
3. **缺口 2 暂缓**（NCPA 详情，源端受限，待通道；不投入绕墙）。

---

### 边界遵守说明
未改 Event V1.1 / Frozen Core；未为字段完整淘汰真实场次；未把 UNKNOWN 票态当无效；未扩大已关闭的 Wu/KAJIMOTO 调查；未重复开发已验收功能；未建新目录/平行体系；未过度工程化。本轮仅提交报告与建议，未实施、未发布。

*主要证据目录：`m4_s5_s1_root_sIVxcE/M4_S3_RUNS/20261127-105809-426468/`（交付 CSV/manifest）、`.m6_leyou_detail_run_20261123_134922/audit/`（9 VERIFIED）、`.m6_ncpa_real_run_20261123_212322/`、`.m7_anticket_real_gate_20261127/audit/`（5 未来）、`.m7_shoac_*`（75 事件）。*
