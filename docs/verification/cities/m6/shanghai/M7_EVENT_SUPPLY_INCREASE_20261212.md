# M7 阶段报告：真实 Event 供给增量验证（Anticket 1125 fallback 受控真实运行）

- 日期：2026-12-12
- 性质：**受控真实运行验证**（复用已批准的 Anticket Discovery/1125 fallback，上海大剧院/大歌剧院共享后端）。**未修改任何代码**（现有能力足够/涉及防伪造语义扩展需 Owner 决策，见 §六）。只读 + 临时 gitignored 实验目录，已清理。
- 交付：本真实样本报告 + `docs/README.md` 更新；**无代码改动，故无待推送提交**。

---

## 一、已读前置

- `run_anticket.py`（上海大剧院/大歌剧院单源 Runtime）+ `sources/anticket.py` 的 `discovered_show_fallback_events`：
  - Discovery `getHotProgramList` 行本身是一条具名 show，携带具体 `start_time`/venue/hall/city（不依赖 ticket 门禁）。
  - 当逐场 ticket 接口 `listScheduleByDate` 返回业务码 `1125`（抛 `AnticketError`）时，保留这条 Discovery 确认的 show，`ticket_status=UNKNOWN`（绝不猜测 ON_SALE/SOLD_OUT）。
  - 防伪造：仅当 Discovery 行有具体 `start_time` 才 emit；无场次返回 `[]`。
- 测试 `test_anticket_ticket_decoupling.py` 已有：healthy→full、1125→fallback 保留、无具体场次→不伪造、UNKNOWN 不误标。
- 此前交付：`M7 Anticket past-date gate`（run 层 final gate 丢弃 `event_date < today`）、`M6 乐游+Anticket 正式交付`。

## 二、受控真实运行（本次）

```
$ run_anticket.py --real --today 2026-12-12
真实 Discovery programs = 50
真实 Discovery 里目标巡演艺术家匹配：
  Eifman   -> program 22803  [上海大歌剧院]圣彼得堡艾夫曼芭蕾舞团《罪与罚》《叶甫盖尼·奥涅金》《安娜·卡列尼娜》三部曲  上海大歌剧院 2026-12-09 19:30  city=上海市
  Lisiecki -> 无（星海 12-11 / 深音 12-12 在广州/深圳，非上海后端覆盖）
  Vogler   -> 无（星海/深交客席在广州/深圳）

EVENTS_RECORDED: 6（均为 1125 fallback 保留：ticket=UNKNOWN）
  recorded scopes: CLASSICAL×3（冬之旅、歌剧魅影舞剧、南迁歌剧）+ NON_CLASSICAL×1 + None×2
REAL_FALLBACK: 7 个 program 命中 1125，各保留 1 条 Discovery 确认 show
Eifman 22803 在 recorded events 中 = 否（被丢弃）
```

### 逐项核验目标项目

| 项目 | 真实 Anticket Discovery | 说明 |
|---|---|---|
| **Eifman Ballet** | ✅ **22803** `艾夫曼芭蕾舞团…三部曲` @上海大歌剧院(申厅) 2026-12-09 19:30 | 巡演窗口 11-29..12-21 内 → 确认是真实巡演上海站；**但 session dates 接口返回空（非 1125）** |
| **Jan Lisiecki** | ❌ 无 | 其 Event（星海 12-11 / 深音 12-12）在广州/深圳，上海共享后端不覆盖；已有 Event 证据不缺 |
| **Jan Vogler** | ❌ 无 | 星海 12-09(SZSO 客席)/深音，非上海后端覆盖 |

## 三、真实来源返回的原始场次事实（§六.1）

Eifman 22803 的 **Discovery 原始场次事实**（真实返回，可追溯）：
- 标题：`[上海大歌剧院]圣彼得堡艾夫曼芭蕾舞团《罪与罚》《叶甫盖尼·奥涅金》《安娜·卡列尼娜》三部曲(120926)`
- venue=上海大歌剧院；venue_hall=申厅；city=上海市
- start_time=**2026-12-09 19:30**（具体日期+时间）

## 四、Discovery 实际发现 vs 已有 Event（§六.2/3）

- **Eifman 22803 是真实新发现**：此前基于 fixtures 只读核验曾判定"Eifman 无 real event"，本次真实 Discovery **证实存在**一个上海大歌剧院场次 —— 纠正了 fixture-only 的覆盖盲区认知。
- **已有 Event / M4**：当前 M4 推荐主链中 **Eifman/艾夫曼 = 0 行，上海大歌剧院 = 0 行**（strue 未覆盖）。故 22803 是**未覆盖的新发现**，非重复发现。

## 五、新增 concrete Event & VERIFIED+CLASSICAL（§六.4/5）

**新增 concrete Event = 0**，原因（诚实，三层叠加）：
1. Eifman 22803 的 ticket/session 接口返回**空日期列表（[]，非抛 1125）**→ 当前 `run_anticket` 链：正常 per-date 路径 0 事件；1125 fallback **不触发**（其仅捕获 `AnticketError` 抛错，不覆盖空 results）→ **Discovery 确认的 concrete show 被静默丢弃**。
2. 其日期 **2026-12-09 < today(12-12)** → 即便进入 Event 流，也会被 past-date gate 丢弃。
3. 其 music scope（ballet 标题）=`None`（非 CLASSICAL）→ 即便进入，也**达不到 VERIFIED+CLASSICAL**，不成为 recommendable。

**验证：6 条 recorded events 中无 22803/艾夫曼**（NDJSON 无命中）。

## 六、当前推荐窗口内新增可推荐 Event 数量（§六.6）

**= 0**。Eifman 12-09 为**过去场次**（仅用于验证历史供给缺口，任务 §二不计入当前推荐增量）；Lisiecki/Vogler 不在上海后端 Discovery 且其 Event 已在链。

## 七、真实 Event 供给是否增加（成功标准）

**本次真实运行未新增可推荐 Event。** 但确认真实 Discovery **存在**一条未被覆盖的 Eifman 具体场次（上海大歌剧院 12-09），暴露了一个 **Discovery 供给缺口**。

### 缺口定性（需要 Owner 决策，本任务不擅自改）
`run_anticket` 的 1125 fallback **只在 ticket 接口抛 `AnticketError`（业务码 1125）时触发**。当 ticket/session 接口返回 **空日期列表（[]，非抛错）**时，Discovery 已确认的 concrete show 会被**静默丢弃**，既不走正常路径也不走 fallback。

- 这是否为缺口取决于语义：空日期可合法表示"已公布但尚未放票/未排场次"。把 fallback 扩展覆盖空列表，**有把'宣布但无实际演出'的 show 伪造为 Event 的风险**，违背 §三.4"没有具体场次不得推算 Event"与防伪造原则。
- 因此**不擅自扩展 fallback**；留待 Owner 判定该来源空日期语义（实际放票 vs 真实无演出）。
- 且该场次已过去、非 CLASSICAL，扩展亦无当前推荐增量。

## 八、因来源权限/信息不足无法完成的验证（§六.7）

- **Eifman 22803 逐场演出时段**：ticket 接口返回空 → 无法枚举具体场次（仅 Discovery 行确认首场日期 12-09）。已记录 URL/场次/缺失字段，**不擅自抓取外部页面**。
- **Lisiecki/Vogler 的上海后端场次**：上海大歌剧院共享后端不覆盖广深场馆；其真实 Event 已由星海/深音服务。无缺失。

## 九、边界与合规确认

- 未新增架构层/数据库/P7；未改 Frozen Core、Event V1.1、M4、正式数据、`current_run`；未开发新 Adapter；未改 `is_recommendable=VERIFIED+CLASSICAL`。
- 真实运行仅写临时 gitignored 实验目录（已清理），未触碰正式 DB/指针。
- 未把 fallback 语义扩展为覆盖空日期（防伪造风险，待 Owner 决策）。未为"增加 Event 数量"放宽任何标准。
- `git status`：无已跟踪改动；仅受保护未跟踪 plan 文件（未触碰）。

## 十、结论与下一步

- **真实 Event 供给未增加**（新增 concrete Event=0、recommendable=0）。
- **真实 Discovery 确证了一条未覆盖场次**：Eifman Ballet @上海大歌剧院 2026-12-09（历史供给缺口，非当前推荐增量）。
- **下一步最有价值动作（待 Owner）**：① 判定上海大歌剧院 ticket 空日期语义 —— 若属"已公布未放票"，可让 Discovery 确认 show 以 `ticket=UNKNOWN` 保留（供未来窗口落位），但需防伪造设计（如要求后续该 show 有 real session 才落位）；② 关注 Eifman 巡演上海站放票后的逐场补充采集（不新开发 Adapter，复用现有 Anticket 链）。
