# M6 — SSO 方案 B：真实运行验证报告（Real Run Validation Report）

- 日期：2026-11-24
- 性质：**一次性真实运行验证**（非代码实施）。在方案 B 门禁改动**已落地**的基础上，对 SSO 真实网络执行一次隔离采集并核对行为。**未修改任何代码/测试/配置/Adapter/数据**；未发布、未改 current pointer；未重试 1125、未绕过认证/反爬；未覆盖/清理旧目录；未使用文件哈希/指纹作为验收。
- 前置只读核验：`M6_SSO_B_IMPLEMENTATION_REPORT.md`（方案 B 实施 PASS）、`scripts/run_sso_offline.py --real`（真实采集入口；`_collect_events_real` 用 `sso._post` 单发 schedule 请求、无重试、无发布），既有真实目录 `.m6_sso_real_run_20261123_115527/`（方案 B 前的 77 条全 NEEDS_CHECK 基线）与 current pointer（`20261124-113544-948074`）均已核实，本次不触碰。
- **结论：`PASS_WITH_CONCERNS`** —— 核心行为完全符合方案 B（67 VERIFIED / 0 伪 ON_SALE / 60 recommendable / 11 窗内推荐），但**真实数据显示 price-gate 存在一个方案预测模型未覆盖的路径**（12 条远未来 2027 节目收到非 None 但空价表 → VERIFIED+recommendable），记为 concern。

---

## 1. 实际运行命令及运行时间

```
/usr/bin/bash @ 2026-11-24 ~19:59
PYTHONUTF8=1 python scripts/run_sso_offline.py --real \
  --audit-dir .m6_sso_b_real_run_20261124_1958/audit \
  --out    .m6_sso_b_real_run_20261124_1958/sso.sqlite \
  --today  2026-11-24
```

- `EXIT=0`；`RUN_ID=5f2983eab9694e55bbab46f689858b9a`
- `EVENTS_RECORDED=77`；`REBUILD_STATUS=OK`（runs_rebuilt=1, observations=77, events_projected=77）
- `REAL_MODE: 0 program-level network/parse failures`（Discovery→Detail→Price→Schedule 全成功；schedule 全 1125 但被 adapter 恢复，非请求失败）
- 未传 `--real` 之外的任何改写参数；未调用发布/推荐闭环（推荐输出仅本地只读 apply `recommendation_filter.classify` 计算）。

## 2. 新运行目录

- `.m6_sso_b_real_run_20261124_1958/`（全新，之前不存在；未覆盖任何历史产物）
  - `audit/sso-5f2983eab9694e55bbab46f689858b9a.ndjson`
  - `sso.sqlite`
- 旧目录 `.m6_sso_real_run_20261123_115527/` 与 current pointer（`20261124-113544-948074`）**均未改动**（复核一致）。

## 3. 真实事件总数

- **77 条**（与方案 B 前基线 77 条一致）。

## 4. VERIFIED / NEEDS_CHECK 数量

- **VERIFIED 67** / **NEEDS_CHECK 10**
- NEEDS_CHECK 的 10 条 = **全部 None-scope**（演艺厅高清放映《哈姆雷特》等 + 音乐地图课堂「民族乐派」）—— 均在 `parse_price_list` 有价，但 `music_scope is None`，`validate()` 因 scope∉ALL 判 NEEDS_CHECK。**该 10 条与 price/schedule 无涉**。
- 对比方案 B 前：VERIFIED 0 / NEEDS_CHECK 77 → **+67 VERIFIED / −67 NEEDS_CHECK**，完全符合 B 的预期语义（1125 不再强制降级，hold 回 `validate` 判决）。

## 5. ticket_status 分布

- **UNKNOWN = 77（100%）；ON_SALE = 0；SOLD_OUT = 0；NOT_ON_SALE = 0；FREE_RESERVATION = 0**
- **UNKNOWN 恒未被错误标记为 ON_SALE** ✓（1125 路径 `map_ticket_status({})` 逐分支不命中 → UNKNOWN；`is_saleable(UNKNOWN)=False`）。

## 6. CLASSICAL 推荐数量

- music_scope：CLASSICAL **60** / MIXED 6 / NON_CLASSICAL 1 / None 10
- **`is_recommendable=1` = 60（全部为 CLASSICAL，且全部 VERIFIED）**
- **`VERIFIED + CLASSICAL + UNKNOWN + recommendable = 60`** ✓ 核心行为成立。
- 方案 B 前 `is_recommendable=0` → **净 +60**。

## 7. Price 缺失数量

- 投影 `ticket_price is None` 的 event：**12 条**（与基线一致，为 2027 年远未来节目的稳定源端行为）。
- **关键 finding（CONCERN）**：这 12 条在本次真实运行中 **data_status=VERIFIED 且 recommendable**，而非 NEEDS_CHECK。原因：
  - 保留的 price 门禁是 `if price_payload is None: NEEDS_CHECK`（键在**原始 payload 是否为 None**）。
  - 真实 SSO 对这 12 条（2027-01~2027-06 未开票节目）返回的是**非 None 的价格响应 dict，但其价格列表解析为空** → `parse_price_list` 返回 None → `ticket_price=None`，但 `price_payload` 非 None → **门禁不触发** → validate 判 VERIFIED。
  - 方案 B 预测模型（§2 表）只以 `price_payload is None` 作为「price 缺」唯一形态，未覆盖「空价表但 payload 非 None」这一真实路径。
- **缓解（重要）**：这 12 条全部落在 **窗口外**（2027 年，OUTSIDE_WINDOW），**不进入窗内推荐列表**。核对：11 条窗内 INCLUDED 推荐**均有价格**（price-missing 窗内 = 0）。
- 原始 `price_payload is None` 门禁本身仍由既有测试覆盖且有效（`test_price_failure_does_not_drop_event`：price=None + schedule 健康 → NEEDS_CHECK），未退化。

## 8. 推荐输出核查（只读 apply 既有 `recommendation_filter.classify`，today=2026-11-24）

对 60 条 recommendable 逐条计算 `recommendation_status / ticket_label / ticket_saleable`：

- **recommendation_status**：`OUTSIDE_WINDOW 49` / `INCLUDED 11`（窗口 [2026-11-24, 2026-12-24] 含边界；WINDOW_DAYS=30）
- **ticket_label**：**全部 60 = 「票务未知」**（UNKNOWN 未读状态被明确展示）✓
- **ticket_saleable**：**全部 60 = False**（无一进 ON_SALE 子集）✓

**11 条窗内 INCLUDED 推荐（全有价，全「票务未知」非可售）：**
音乐小天使 优才培育计划、安德烈亚斯·施泰尔独奏会、张楚晗音画钢琴独奏音乐会、扬·利谢茨基钢琴独奏音乐会、上交室内乐4 风与键的编年史、音乐地图课堂3 乐无中西、晚高峰音乐会2 弦上东西、华人贝多芬钢琴独奏全集1 黄家正、拉赫玛尼诺夫的音乐碎片、「小步舞曲两百年II」薛颖佳钢琴独奏会、余隆、蒂博代与上海交响乐团演绎圣-桑。

## 9. 与原始运行结果的差异

| 指标 | 方案 B 前（11-23，77条） | 本真实运行（11-24，77条） | 差异 |
|---|---|---|---|
| 事件数 | 77 | 77 | 0 |
| CLASSICAL | 60 | 60 | 0 |
| None-scope | 10 | 10 | 0 |
| ticket_price 缺失 | 12 | 12 | 0 |
| VERIFIED | 0 | **67** | +67 |
| NEEDS_CHECK | 77 | 10 | −67 |
| is_recommendable | 0 | **60** | +60 |
| 窗内 INCLUDED 推荐 | 0 | **11** | +11 |
| ticket_status 分布 | 全 UNKNOWN | 全 UNKNOWN | 0 |

**底层节目数据两次运行完全一致**（77/60/10/12 全等），唯一差异是 `data_status`：B 解除 1125 强制降级后，满足 `validate`（6 字段+scope∈ALL）的 67 条现为 VERIFIED，其中 60 条 CLASSICAL 达可推荐，11 条窗内进入推荐列表。**未改变任何事件身份/字段的可推荐性之外的内容，亦未移除任何既有推荐**（旧推荐为 0）。

## 10. 场次完整性

- 事件总数 77；按日期去重后：多事件日期（2026-11-28/12-02/12-13/12-26/2027-03-19/05-29）经逐个核对**均为同一天的不同节目**（名称不同，如 12-26 三场高清放映《哈姆雷特》《进入黑夜的漫长旅程》《危险关系》分别为独立 program 行），**未观察到同日异构多场次（同 program 同天多场）塌缩实例**（同 date+name 对 = 0）。
- **不宣称 Discovery 已完整覆盖全部场次**：Discovery 终止原因未独立暴露 → 维持 **UNKNOWN**（Route A 诚实声明）；Schedule 全 1125 → 逐场 session 枚举不可用，**同日异构多场次的完整性无法确证，标记为 UNKNOWN**（方案 B 已知限制，按授权不新增防御）。跨日多场次（如迪欧蒂玛（一）（二）、哈姆雷特多场）各自独立成事件，不受塌缩影响。

## 11. 未验证事项 / 限制

- **price-gate 空价表路径**（§7 CONCERN）：12 条 2027 远未来节目 price_payload 非 None 但 `ticket_price=None` → VERIFIED+recommendable（虽全在窗口外，不污染窗内列表）。方案预测模型未建模此路径；是否把「投影 ticket_price 为 None」纳入 NEEDS_CHECK 属**产品/规则层决策，超出 B 授权范围**，本轮仅记录、不实施。
- 逐场售票态仍未获取（Schedule 全 1125 → ticket 恒 UNKNOWN）；待 1125 恢复后可用 `listSchedule` 补。
- Discovery 完整性未确证（Route A UNKNOWN）。
- 未做真实发布/未改 current pointer；推荐输出为本地只读核算，不代表已发布交付物变化。
- 本次 `--today` 用 2026-11-24（与运行日一致）；窗口/推荐数为该日口径。

## 12. 结论

**`PASS_WITH_CONCERNS`**

- ✅ 核心行为成立：**67 VERIFIED + ticket 全 UNKNOWN（0 伪 ON_SALE）+ 60 VERIFIED+CLASSICAL+UNKNOWN+recommendable + 11 窗内 INCLUDED 推荐**，`UNKNOWN` 全程如实展示为「票务未知」并在 ON_SALE 子集外。
- ✅ 场次数据与基线一致（77/60/10/12），仅 `data_status` 按 B 语义改变；无移除既有推荐。
- ✅ 未改任何代码/数据/指针；隔离新目录；未发布、未重试 1125；完整性与表结构核验通过（audit complete, corrupted=0, integrity ok）。
- ⚠️ **CONCERN**：真实数据暴露 price-gate 的「空价表但 payload 非 None」路径 → 12 条远未来节目 VERIFIED+recommendable（当前全在窗口外，不污染窗内推荐）；是否放宽/收紧 price 语义超出 B 授权，仅作记录待独立审查与产品决策。

**已完成并停止。未进行真实发布、未改 current pointer，等待独立审查。**
