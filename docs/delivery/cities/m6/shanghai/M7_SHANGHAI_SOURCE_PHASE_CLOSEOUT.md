# M7 上海来源调查阶段总结

## 阶段结论

上海来源调查阶段性完成，工作转入运行维护与增量观察。本结论不代表上海数据完整，也不代表 M6 整体完成。

已接入并正式发布的上海相关来源为 SHOAC、乐游上海、Anticket；保留 SSO 与上海音乐厅现有来源。Anticket 仅暂定为环上海地区票务补充来源，不称为全国来源；本轮新增来源的 `ticket_status` 为 `UNKNOWN`，不得推断为 `ON_SALE`。

## 来源处置

- SPO 不单独接入：现有证据显示与 SSO 重叠。
- 上海大剧院/上海大歌剧院独立增量尚未证实。
- 上海文化广场低优先级；Wu Promotion/KAJIMOTO 低频观察。
- SHCM/MCT：`DEFER`；静安低频观察；黄浦、浦东、杨浦暂不投入。

## 已确认基线与证据

- 2026-11-27 正式交付报告 [M6_LEYOU_ANTICKET_FORMAL_DELIVERY_REPORT.md](M6_LEYOU_ANTICKET_FORMAL_DELIVERY_REPORT.md)：10 runs / 593 observations / 556 projected events。
- 96 recommendable：**待核验**。目前未找到确切支持段落，不作为已确认数字。
- SHOAC 真实运行报告 [../../../../verification/cities/m6/shanghai/M7_SHOAC_REAL_RUN_VALIDATION_REPORT.md](../../../../verification/cities/m6/shanghai/M7_SHOAC_REAL_RUN_VALIDATION_REPORT.md) 记录采集日期为 2026-11-26；本总结仅引用该报告，不另行推定其运行统计。

## 后续重开来源评估的触发条件

出现以下任一情况时，重新评估上海来源：官方明确公布未来场次；来源提供稳定可解析字段；或现有来源遗漏高价值古典场次。触发前以运行维护和增量观察为主。


