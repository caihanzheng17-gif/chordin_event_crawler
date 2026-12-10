# M7 — Wu Promotion & KAJIMOTO 来源接入能力正式发布报告

- 日期：2026-11-27
- 性质：**来源接入能力（source-integration capability）正式登记/发布**；**非演出数据交付**。
- 已遵守数据边界：未重新采集/制造 Event；未发布空数据集；未覆盖既有正式数据或 `current` 指针。

---

## 1. 两个来源的正式接入状态与使用入口

两个来源的 adapter、运行脚本、测试、报告此前均已实现（`SOURCE_IMPLEMENTATION_ROADMAP.md` §4/§5/§11 为正式授权与实施记录）。本轮完成其在**正式来源清单（`SOURCE_TRUST_MATRIX.md`）中的登记**，并确认运行入口可被正式运行体系识别与调用。

| 项 | Wu Promotion | KAJIMOTO |
|---|---|---|
| 适配器 | `sources/wu_promotion.py` | `sources/kajimoto.py` |
| 运行入口 | `scripts/run_wu_promotion.py` | `scripts/run_kajimoto.py` |
| 覆盖(城市) | 全国多城（沪/京/穗/深/西/宁） | 全国（沪/京/港） |
| Discovery | /en/news 索引 + 首页 slider + /en/news/{id} | `/concerts/schedule/` 单 SSR 页 |
| Detail | per-stop via article（12 Cellists 实证） | `/concerts/{slug}/` project detail |
| 证据/测试 | `test_wu_promotion_adapter.py`+`test_wu_gzsz_adapter.py`+`test_wu_real_tour_matching.py`+`test_wu_news_index_discovery.py` | `test_kajimoto_adapter.py` |

## 2. 实际修改文件与测试结果

**修改（最小、仅登记）：**
- `chordin_event_crawler/SOURCE_TRUST_MATRIX.md`（唯一改动的正式文件，3 处）：
  1. 能力矩阵：新增 KAJIMOTO 行 + 更新 Wu 行为全国多城/有逐场时；
  2. §4 分级：登记两源为 promoter/Discovery（honest ok_zero 说明）；
  3. §5 运行策略：登记 `run_wu_promotion.py`、`run_kajimoto.py`（每周 promoter 检查）。
  - 另在文件头加入「2026-11-27 正式接入登记（非数据交付）」说明。
- **未改动**：`wu_promotion.py`、`kajimoto.py`、`run_*.py`、tests、fixtures、Frozen Core、Event V1.1、SQLite、`publish_m4_s3_current.py`、推荐规则。

**测试：**
- 定向：Kajimoto + 4 个 Wu 测试文件 = **91 passed / 0 fail**。
- 全量：**1519 passed / 3 skipped / 1 failed**（唯一 fail = 既有已知冻结基准
  `test_m4_s4_s2_read_current.py::test_success_via_frozen_publisher`，0 引用 Wu/KAJIMOTO，非本批回归）。

**运行入口调用检查（离线，fixture 驱动，隔离 scratch 目录 `_m7_onboard_check/`）：**
- `run_kajimoto.py` → `REBUILD_STATUS=OK`，`ok_zero`（0 events，正确）。
- `run_wu_promotion.py` → `REBUILD_STATUS=OK`，`ok_zero`（0 events，正确）。
- 两者均产出完整 run_meta NDJSON（`ok_zero`, `page_errors=0`），可被 Formal runtime 识别与调用。

## 3. 正式发布位置 / 注册证据

- **正式来源清单登记**：`chordin_event_crawler/SOURCE_TRUST_MATRIX.md`（能力矩阵 §2 新增 KAJIMOTO、更新 Wu；§4/§5 分级与运行策略）。
- **正式实施状态记录**：`SOURCE_IMPLEMENTATION_ROADMAP.md`（§4 KAJIMOTO、§5 吴氏，已列 `run_*.py` 与「已实施」）。
- **运行入口**：`scripts/run_kajimoto.py`、`scripts/run_wu_promotion.py`（既有主链入口，本轮验证可调用）。
- **回归基线**：全量 1519 passed（唯一 fail 为既有 frozen_publisher 基准）。

## 4. 明确：未发布新演出数据、未改变正式数据读路径

- 未调用 `publish_m4_s3_current.publish()`；`current` 指针未动。
- 正式运行时根 `m4_s5_s1_root_sIVxcE/M4_S3_CURRENT/current_run.json` **保持不变**，仍指向既有交付
  `20261127-105809-426468`（SHOAC）。
- 未新增任何交付归档到 `M4_S3_RUNS/`；本轮运行全部落在隔离 scratch `_m7_onboard_check/`，非正式交付。
- 正式推荐读路径（`read_m4_s3_current.py` → CSV / SQLite）读路径零改动。
- KAJIMOTO 当前真实=0 未来中国场次、Wu=18 篇文章 0 Event —— **如实保留**，未虚构任何 Event。

## 5. 最终状态

- **Wu Promotion：已正式接入（发布为来源接入能力）**。适配器（多城 + Case D 动态 /en/news 发现 + 逐场解析能力）已登记入正式来源清单，`run_wu_promotion.py` 可被运行时识别与调用；offline 调用 `ok_zero` 为如实当前状态（官方尚未公布即将巡演的逐场）。
- **KAJIMOTO：已正式接入（发布为来源接入能力）**。全国化适配器（沪/京/港）已登记入正式来源清单，`run_kajimoto.py` 可被运行时识别与调用；offline 调用 `ok_zero` 为如实当前状态（日程页无未来中国场次）。

两源均登记为 **promoter / Discovery（低频每周）** 类来源，未宣称已形成稳定全面的全国未来古典覆盖；作为国际艺术家补充/互证源纳入体系。

---

## 边界 / 约束遵守
- 只读+登记：改的唯一正式文件为 `SOURCE_TRUST_MATRIX.md`（登记）；未改任何功能/冻结/规则/结构代码。
- 未新建顶层目录/平行工程结构；scratch 证据在既有仓库内 `_m7_onboard_check/`。
- 未增加多余防御/审计/重复校验。
- 未访问外部票务平台；未做无必要 SHA。
