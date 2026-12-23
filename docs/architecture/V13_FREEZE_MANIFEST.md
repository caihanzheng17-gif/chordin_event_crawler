# V1.3 Freeze Manifest — V1.2 baseline record

Date: 2026-09-20
Recorded by: DP (V1.3 engineering mainline)
Purpose: 真实记录 V1.2 freeze 态，供 V1.3 旁路能力对照与回归验证。

## 1. Test baseline

```
python -m pytest chordin_event_crawler/tests -q
620 passed / 0 failed / 0 skipped / 0 error   (≈0.95–1.1s)
```

构成（已验证，V12_FINAL_QA.md / V12_FINAL_REVIEW.md）:
- 528 V1.1 baseline
- +26 V1.2 capability (`test_v12_capabilities.py`)
- +66 V1.2 edge-case (`test_v12_edge_cases.py`)
- 合计 620

## 2. Frozen files (V1.3 禁止修改) — sha256 manifest

| 文件 | sha256 |
|---|---|
| `models/event.py` | `3bed8d32c7b374e62647904f606379812c3daee70ea128345701b0a78f4b7da3` |
| `pipeline/dedup.py` | `2b8229738e51574f93f20509f262a06f862157b37b6352c86f84757051377187` |
| `pipeline/identity.py` | `8eee5de12a0303a8e12163a4324ad0a644124e8773f7aaac147e9d348cdc2c20` |
| `pipeline/event_diff.py` | `9bd591239697ca3a8045faf923ea52c5d957adfcdb049fb97921a0239b1f280c` |
| `pipeline/event_lifecycle.py` | `a80e6f15fa7e950c52f6f05104714195d8967ebec056261f7d5b2fc97ef6035e` |
| `pipeline/quality_flags.py` | `1a8fe124b2ed43b805ad3b64505d8d7b56348acdc28fedd88f6bca331a291d3c` |
| `pipeline/validate.py` | `a9c77b1eaa5bd501c7d72100ad2a21d06085dfda6f81b2dac373b753c8b1d377` |

附加只读依赖（V1.3 复用时决不修改）:
- `pipeline/quality.py`（共享 `_is_blank` / `_is_non_concrete_time` / `check_event` / `status_risks`）
- `pipeline/lifecycle.py`（V1.1 `apply_lifecycle`，mutation 参考）
- `sources/*`、既有 `tests/*`、既有 `fixtures/*`

## 3. Freeze semantics 约束（V1.3 必须保持）

- `ANNOUNCED` = 当前 `UPCOMING` 的兼容语义
- `CANCELLED` / `POSTPONED` 优先于日期推断
- `SOLD_OUT` / `CLOSED` ≠ 取消
- `MISSING` ≠ `CANCELLED`
- 抓取失败不覆盖已有状态
- `STALE` 不是生命周期状态（独立 freshness 维度）
- `PROBABLE_DUPLICATE` ≠ 已合并
