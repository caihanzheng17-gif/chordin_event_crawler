# M7-ANTICKET-PAST-DATE-GATE-REAL-VERIFICATION-REPORT

**Task**: Anticket Task 6 真实运行验证 — 验证过去日期过滤修正的真实行为。
**Date**: 2026-11-27 (system date 2026-11-27, baseline today consistent)
**Verdict**: **PASS**

## 1. 验证方式 / 实际运行参数

使用既有生产入口 `scripts/run_anticket.py` 真实运行模式，未修改生产代码：

```
python scripts/run_anticket.py \
  --audit-dir .m7_anticket_real_gate_20261127/audit \
  --out      .m7_anticket_real_gate_20261127/out.db \
  --real
```

- 独立新运行目录 `.m7_anticket_real_gate_20261127/`，未覆盖此前真实运行证据（`.m7_anticket_real_validate/` 保留）。
- `today` 默认系统今日 = 2026-11-27。
- 不发布任何数据。

## 2. 运行结果

- **RUN_ID** : `e5cde98b0c8640289a4c9ce79d211d6a`
- **EVENTS_RECORDED** : 5（追加门后记录）
- **outcome** : `ok_with_output`；**page_errors** : 0；**REBUILD_STATUS** : OK（runs_rebuilt=1, observations=5, events_projected=5）
- 程序级网络/解析失败 : 0；ticket 接口 fallback : 6（1125 门禁 → Discovery-confirmed show, ticket_status=UNKNOWN, 未伪造）
- header/run_meta/event 行一致性 : RUN_ID 一致、emitted(5)==event 行(5)

## 3. 历史场次过滤证据（核心）

| 通道 | 结果 |
|------|------|
| 本次 NDJSON（post-gate） | **0 个过去日期**（全部 event_date >= 2026-11-27） |
| 本次 SQLite 投影 | **0 个过去日期**，且与 NDJSON 追加 1:1 完全一致 |
| 对照运行（pre-gate `.m7_anticket_real_validate`） | 曾把历史 **2026-09-29** 《剧院魅影四十周年》捕获进采集结果 |

判定：**历史场次不再进入最终追加及 SQLite 投影 —— 过滤验证通过**。

## 4. 今天/未来场次保留验证

本次真实运行 Discovery 实际返回并保留了 **5 条今天/未来具体场次**（全部 ≥ today），
逐场追加 + SQLite 投影齐全：

| event_date | event_name (摘要) | data_status | music_scope | ticket_status |
|------------|-------------------|-------------|-------------|---------------|
| 2026-12-06 | 安娜·盖纽申涅钢琴独奏音乐会 | VERIFIED | CLASSICAL | UNKNOWN |
| 2026-12-31 | 维也纳施特劳斯乐团2027新年音乐会 | NEEDS_CHECK | null | UNKNOWN |
| 2027-01-14 | 孙卓汉&黄家正《冬之旅》 | VERIFIED | CLASSICAL | UNKNOWN |
| 2027-02-08 | 弗拉明戈舞剧《巴黎圣母院》 | NEEDS_CHECK | null | UNKNOWN |
| 2027-02-10 | 弗拉明戈舞剧《歌剧魅影》 | VERIFIED | CLASSICAL | UNKNOWN |

结论：**今天/未来具体场次正常保留、追加并投影 —— 验证通过**（非仅"未验证"，本次确有未来场次且被门保持保留）。

## 5. 边界遵守

- 未重新实现 Task 6；未修改 Discovery / fallback / Event V1.1 / Frozen Core / SQLite projection / 推荐规则；未加新防御/审计/SHA 层。
- 独立目录、未覆盖旧证据、未发布。

## 6. 交付物

- 运行目录：`.m7_anticket_real_gate_20261127/`
  - `audit/anticket-e5cde98b0c8640289a4c9ce79d211d6a.ndjson`
  - `out.db`（crawl_runs / observations / events 三表）
- 证据对比：pre-gate 对照 `.m7_anticket_real_validate/audit/anticket-a2207938…ndjson`

## 结论

**PASS** —— 过去日期 Event 已从真实采集（NDJSON 追加 + SQLite 投影）中过滤；今天及未来的具体场次正常保留、追加、投影，且本次确有未来场次（2026-12-06 起 5 场）得到直接验证。
