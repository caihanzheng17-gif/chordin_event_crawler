# M7 — SHOAC 真实采集验证报告（Real Run Validation Report）

- 日期：2026-11-26
- 性质：**一次性真实网络采集验证**（非代码实施）。对已完成的最小接入（`sources/shoac.py` + `scripts/run_shoac.py`）在官网真实数据上执行一次隔离采集，并只读核对采集、质量、身份、合唱误判、跨来源重叠。**未修改任何代码/测试/配置/Adapter/数据**；未运行正式 publish；未改 `current_run.json`；未覆盖正式 delivery；未改 Event Schema / Frozen Core / 分类器 / dedup / Review Layer；未扩展任务范围。
- 前置只读核验：`M7_SHOAC_MINIMAL_IMPLEMENTATION_REPORT.md`（最小接入实施 PASS），`M7_SHANGHAI_THREE_VENUE_PREFLIGHT.md`（东艺 READY_WITH_CONCERNS，Discovery 一页 ≈50 条），`M7_SHANGHAI_PHILHARMONIC_PREFLIGHT.md`（SPO 窗口 3 场完整音乐会，含柴科夫斯基之夜 11-30 / 拉赫玛尼诺夫之夜 12-03）。
- **结论：`PASS_WITH_CONCERNS`** —— 真实采集完整成功、replay/SQLite、身份、质量、合唱误判、跨来源重叠全部核对通过，核心行为符合设计；concern 为已按既定产品口径识别但**不修正**的合唱误判（星河旅馆/春天少年/花样年华 仍在 CLASSICAL 推荐），以及 Discovery 完整性按 Route A 如实声明 **UNKNOWN**。

---

## 1. 实际运行命令及运行时间

```
/bin/bash @ 2026-11-26 ~13:48
PYTHONUTF8=1 python scripts/run_shoac.py --real \
  --audit-dir .m7_shoac_real_run_20261126_1346/audit \
  --out    .m7_shoac_real_run_20261126_1346/shoac.sqlite
```

- `EXIT=0`；`RUN_ID=d1aefda7f15d4d4bb3a4088bbf496f58`；模式 `REAL`
- `EVENTS_RECORDED=75`；`REAL_MODE: 0 project-level network/parse failures`（Discovery→per-project Show-detail 全成功）
- `REBUILD_STATUS=OK`（runs_rebuilt=1, observations=75, events_projected=75, files_skipped=0）
- 参数以 `scripts/run_shoac.py` 实际 CLI 为准（`--real`、`--audit-dir`、`--out`），未猜参、未加额外改写参数。`--today` 非 run_shoac 参数（该脚本无 per-run today gate），未传。
- 只执行一次真实采集；全新临时目录 `.m7_shoac_real_run_20261126_1346/`（此前不存在），未覆盖/清理任何历史产物。

## 2. 新运行目录

- `.m7_shoac_real_run_20261126_1346/`（全新）
  - `audit/SHOAC-d1aefda7f15d4d4bb3a4088bbf496f58.ndjson`
  - `shoac.sqlite`
- 未触碰既有交付/current pointer/正式 delivery。

## 3. 采集情况

| 指标 | 值 |
|---|---|
| Discovery 项目数（展开详情成功） | **51** 个唯一 projectId |
| Detail 成功数 | **51**（0 个 show-detail 返回空 / 0 个异常） |
| Detail 失败数 | **0**（`REAL_MODE` 打印 0 条 project-level failure） |
| 展开 Session 总数 | 75（= Event 数，一 Session → 一 Event） |
| 唯一项目内 Session 分布 | 34×1 / 14×2 / 2×3 / 1×7 |

说明：
- 预检（11-25）观察到 Discovery 一页 50 条；本次（11-26）唯一项目数 51。**微小增量**（可能新上架一条），属正常在售目录漂移，非异常。
- **每项目 events 数**：34 个单场次 + 17 个多场次（最多 7 场）→ 逐场正确展开，无「一项目一 Event」塌缩。
- 全部 51 项目均成功解析出 ≥1 Event，`REAL_FAIL` = 0。

## 4. NDJSON Replay / SQLite

- **NDJSON**：77 行 = 1 `run_header` + 75 `event` + 1 `run_meta`；`seq` 0–74 连续等长；0 行 malformed；所有 event 行 JSON 可解析。
- **`crawl_runs`**：`audit_status=complete`、`query_eligible=1`、`corrupted_lines=0`。
- **SQLite**：`crawl_runs` 1 行（`ok_with_output` / `events_emitted=75` / `page_errors=0`）；`observations=75`；`events=75`。
- replay 完整性、损坏行数、投影均与输出一致。

## 5. 数据质量分布

### 5.1 data_status / music_scope / ticket_status

| 维度 | 分布 |
|---|---|
| data_status | **VERIFIED 24** / NEEDS_CHECK 51 |
| music_scope | **CLASSICAL 18** / NON_CLASSICAL 3 / MIXED 3 / None 51 |
| ticket_status | **ON_SALE 75（100%）**；无 UNKNOWN / SOLD_OUT / NOT_ON_SALE |
| event_status | NORMAL 75 |
| is_recommendable | **18**（全 VERIFIED+CLASSICAL） |

### 5.2 字段完整性

| 字段 | 缺失数 | 备注 |
|---|---|---|
| event_date | 0 | 范围 2026-11-28 → 2027-05-23 |
| start_time | 0 | 全部有具体时刻 |
| venue | 0 | 全部 `上海东方艺术中心` |
| venue_hall | 0 | 东方音乐厅 39 / 东方歌剧厅 26 / 东方演奏厅 10 |
| source_url | 0 | 全部 `https://www.shoac.com.cn/detail?projectId={projectId}`（51 唯一） |
| ticket_price | 0 | 32 种价表单（如 ¥100-680） |
| **program** | **75** | **如实留空（API 不暴露）** ✓ |
| **performers/soloists/conductor/soloists** | **75** | **如实留空** ✓ |

- **源端音乐元数据缺口如实呈现**：SHOAC 不暴露结构化曲目/演奏者 → 75 条全部 program/performers 为空（不猜测）。其中 51 条因此 `music_scope=None` → `data_status=NEEDS_CHECK`（诚实，未 REJECTED、未伪造）。另有 3 NON_CLASSICAL + 3 MIXED 由标题级分类器正确判定，行为符合预检「无音乐元数据 → 多数 NEEDS_CHECK」模型。
- **ticket_status=ON_SALE 全部 75**：SHOAC 详情 `showStatusName` 真实返回在售态（与 SSO 的恒 UNKNOWN 不同，属该源真实能力）。数据直接取自源端 `showStatusName`→build_event 映射，未伪造、未放大。

## 6. 推荐

- **`is_recommendable`（VERIFIED + CLASSICAL）= 18**，全部 `ticket_status=ON_SALE`。
- 窗口 [2026-11-26, 2026-12-26]（today=2026-11-26，WINDOW_DAYS=30 含边界，Asia/Shanghai 口径）：
  - **窗内可推荐 15**（2026-11-28 → 2026-12-26）
  - 窗外 3（全部 2027-01-01 花样年华×2 会话 + 2027-01-26 游园欢乐颂）
- **15 条窗内 INCLUDED 推荐**：海上雅乐·琶音诗话、星河旅馆×2、春天少年合唱团、柴科夫斯基之夜(11-30)、拉赫玛尼诺夫之夜(12-03)、匡俊宏吉他独奏、管风琴之旅、当巴赫遇见海顿、琥珀四重奏与王丽雅、中法声乐作品专场、贝多芬《命运交响曲》、竖琴与萨克斯二重奏、葛灏钢琴独奏、海上雅乐·岁末听弦。
- 本次仅为真实采集验证聚合（本地只读核算 `recommend.is_recommendable` 公式 + 窗口过滤），**不代表正式发布交付物变化**。

## 7. 身份（F-id / P-id）

- **F-id = 75**（100%）：全部 Event 具备完整身份字段（city/date/start_time/venue/event_name → F 键）。
- **P-id = 0**：无 Event 缺必要身份字段（无 P 键记录，无需单独列出）。
- **event_id 唯一 = 75 / 0 重复 / 0 碰撞**。
- **event_id 确定性**：对 75 条用 `pipeline.dedup.make_event_id` 逐一重算，**0 mismatch**，证明存储的 event_id 与冻结身份逻辑一致。
- 身份逻辑未修改，仅只读核对。

## 8. 已知合唱误判（按既定口径保留，不加过滤）

以下 3 类共 **5 条**记录均被标题级分类器判为 **CLASSICAL** 且 `is_recommendable`，**按既定产品口径原样保留，未新增过滤规则、未篡改 music_scope**：

| 记录 | 日期/时间 | data_status | music_scope | ticket | 窗口 |
|---|---|---|---|---|---|
| 《星河旅馆》金承志与上海彩虹室内合唱团 | 2026-11-28 19:30 | VERIFIED | CLASSICAL | ON_SALE | IN |
| 《星河旅馆》金承志与上海彩虹室内合唱团 | 2026-11-29 14:30 | VERIFIED | CLASSICAL | ON_SALE | IN |
| 东方市民音乐会：向未来——春天少年合唱团成立三十周年 | 2026-11-28 10:00 | VERIFIED | CLASSICAL | ON_SALE | IN |
| “花样年华”经典国语电影专场新年音乐会-成都爱乐合唱团 | 2027-01-01 19:30 | VERIFIED | CLASSICAL | ON_SALE | OUT |
| “花样年华”经典国语电影专场新年音乐会-成都爱乐合唱团 | 2027-01-01 14:30 | VERIFIED | CLASSICAL | ON_SALE | OUT |

说明：星河旅馆/春天少年/花样年华标题无「合唱」明确否定信号，分类器按现规则升 CLASSICAL —— 这是已知产品口径下的**单源假正**，按 M7 授权如实保留（`M7_SHOAC_MINIMAL_IMPLEMENTATION_REPORT` 已记录，不引入过滤规则）。

## 9. 跨来源重叠（只读检查，不修改 dedup / 不合并）

### 9.1 与 SPO（上海爱乐乐团）— 确认同场重叠

| 维度 | SHOAC（本运行） | SPO（`M7_SHANGHAI_PHILHARMONIC_PREFLIGHT`） | 判定 |
|---|---|---|---|
| 柴科夫斯基之夜 | 2026-11-30 19:30 东方艺术中心·东方音乐厅，演奏:上海爱乐乐团，指挥:张亮 | 2026-11-30 19:30 上海东方艺术中心·音乐厅，指挥 张亮 | **SAME EVENT** |
| 拉赫玛尼诺夫之夜 | 2026-12-03 19:30 东方艺术中心·东方音乐厅，演奏:上海爱乐乐团，指挥:张亮 | 2026-12-03 19:30 上海东方艺术中心·音乐厅，指挥 张亮 | **SAME EVENT** |

→ 这两场为**同一物理演出**经东艺（场馆/SHOAC 源）与爱乐乐团（SPO 源）双源呈现的跨源同场重叠。**只报告证据，未修改 dedup、未合并事件**（与 `M7_SHANGHAI_THREE_VENUE_PREFLIGHT` 预检时「东艺承办 SPO 柴科夫斯基/拉赫玛尼诺夫 → 与 SPO/SSO 同场重叠」的观察一致）。

### 9.2 与 SSO（上海交响乐团）— 无同场重叠

- SSO 现成真实数据（`.m6_sso_b_real_run_20261124_1958`）核对：SSO 无 11-30/12-03 在东方艺术中心的演出。
- 仅有的近似项目均不同事件：`20261218 拉赫玛尼诺夫的音乐碎片`（上交音乐厅）、`20270319 柴可夫斯基2+2`（上交音乐厅）—— 同日/同作家但**不同节目、不同场馆、不同日期**，**不作同场判定**。
- **结论：SHOAC ↔ SSO 无同场重叠；重叠唯一发生在 SHOAC ↔ SPO（11-30 / 12-03 两场）**。

## 10. 失败项 / 限制 / 未验证事项

- **无采集失败**：0 项目级网络/解析失败；0 malformed；0 corrupted；0 event_id 重复。
- **Discovery 完整性 UNKNOWN（Route A 诚实声明）**：`discovery` 状态如实标 `UNKNOWN`（run_shoac 输出 `DISCOVERY: UNKNOWN`）。SHOAC Discovery 单页不暴露独立终止原因，虽 API 返回 total=51 且本次 51 项目全成功展开，但**不宣称已证明 Discovery 完整覆盖全部场次**（漏场次不设防，按授权不新增防御）。
- **合唱误判（§8）**：属既定产品口径下已知假正，非本任务引入，按授权保留不修正。
- **跨源重叠（§9）**：仅只读报告证据，未改动 dedup。
- **未运行正式 publish / 未改 current_run.json / 未覆盖 delivery**：本轮仅为隔离真实采集验证。
- **`is_recommendable` 与窗口推荐为本地只读核算**（`recommend.is_recommendable` 公式 + `recommendation_filter` 窗口语义），非交付物变化。
- 事件 city 存为 `上海市`，窗口/推荐按 Asia/Shanghai 口径一致处理。

## 11. 结论

**`PASS_WITH_CONCERNS`**

- ✅ **采集完整成功**：51 个项目全成功、75 事件逐场展开、0 失败/0 损坏/0 空详情；NDJSON 77 行（1 header+75 event+1 meta）seq 连续、corrupted=0；SQLite runs/observations/events 与输出一致，query_eligible=1。
- ✅ **质量如实**：日期/场馆/厅/时间/票价/source_url 全部完整；**曲目/演奏者/指挥按源端不暴露如实留空**（51 条 → NEEDS_CHECK，非 REJECTED 非伪造）；ticket_status 全部 ON_SALE 直接取自源端；`is_recommendable=18`、窗内可推荐 15。
- ✅ **身份**：75 F-id / 0 P-id / 0 重复 / 0 碰撞 / 确定性重算 0 mismatch；身份逻辑未修改。
- ✅ **已知合唱误判**（星河旅馆×2 / 春天少年 / 花样年华×2）按既定口径如实保留 CLASSICAL，**未加过滤、未篡改 music_scope**。
- ✅ **跨来源重叠只读报告**：确认 SHOAC ↔ SPO 柴科夫斯基之夜(11-30) / 拉赫玛尼诺夫之夜(12-03) 为同场重叠（仅报告、未合并）；SHOAC ↔ SSO 无同场重叠。
- ✅ 未运行正式 publish / 未改 current pointer / 未覆盖 delivery / 未扩展范围；全新临时目录，历史产物零改动。
- ⚠️ **CONCERNS**：① 三段合唱误判仍入 CLASSICAL 推荐（既定口径单源假正，产品已接受，非本任务引入）；② Discovery 完整性按 Route A 如实 **UNKNOWN**（漏场次不设防）。

**已完成并停止。未进行真实发布，未改 current_run.json，等待独立审查。**
