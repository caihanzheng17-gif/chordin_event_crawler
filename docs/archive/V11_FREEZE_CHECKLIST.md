# V1.1 Freeze Checklist — 一致性修复审计 (2026-09-19)

Scope: 上海 V1.1 + 北京 V1 / V1.1 全工作树做 V1.1 Freeze 一致性审计。
所有判断均以当前工作树为准（不做 live 抓取），基线 `pytest -q` **497 passed / 0 failed**。

---

## 1. 审计项核对表（AUDIT MATRIX）

| # | 审计项 | 结论 | 说明 |
|---|---|---|---|
| 1 | Event model / normalize / session_split / classify / validate / dedup / recommend / lifecycle / build_event 行为一致性 | PASS | 见 §2；本轮修复 validate 一处不一致 |
| 2a | `normalize_time("待公布")` 会被 validate 判 VERIFIED？ | **FIXED** | 见 §B1 |
| 2b | 北京旅游网 category2 非古典过滤回归测试 | PASS（已有） | `test_rows_to_events_rejects_non_classical_category2` 参数化覆盖全部 13 个 token + 真实 fixture 用例 |
| 2c | 北京旅游网“北京”非具体场馆进入正式 Event | **FIXED** | 见 §B2 |
| 2d | F/P event_id、venue_hall 忽略规则、跨来源 dedup 与测试/文档一致 | PASS | 见 §3 |
| 3 | 上海/北京全部 adapter 走共享 pipeline、无绕过 validate/lifecycle | PASS | 见 §4 |
| 4 | `_recon_tmp` / `_review_leyou_out.txt` / `_wt.txt` / 缓存遗留物清单 | 清单+建议 | 见 §5（未删除任何用户文件） |
| 5 | README / BEIJING_V1_REPORT / BEIJING_V11_REPORT / BEIJING_V11_FINAL_QA 事实一致性 | 见 §6 | README 过时（已加状态横幅）；V11_REPORT 的 48-events 数值被 FINAL_QA 取代；FINAL_QA venue=“北京”根因误判（已修） |

---

## 2. 管线行为一致性（审计项 1）

- 单一共享管线：`RawCandidate → build_event(classify+make_event_id+validate) → apply_lifecycle → 存储`。
  所有 adapter（NCPA / 北京音乐厅 / CNSO / CPO / 北京旅游网 / SSO / SHOAC / 上海音乐厅 /
  LeYou / Anticket / Wu Promotion）均进入该管线；`Event` 直构的 adapter（北京音乐厅、SSO、
  SHOAC、上海音乐厅、cpo、wu）也在直构后显式调用 `validate()` +（除上海音乐厅外）`apply_lifecycle()`。
  **无 adapter 绕过 validate/lifecycle。**
- `normalize` / `classify` / `session_split` / `dedup` / `recommend` 无重复实现：recommend 独立于
  pipeline 主链（作为可选扩展），dedup 只被 build_event / 各 adapter 复算指纹时调用。

## 3. F/P、venue_hall、跨来源 dedup（审计项 2d）

- **F/P event_id**：`make_event_id` 当 city/date/time/venue/name 全部具体（time 非空且非“待公布”）
  → F 键（source 无关）；否则 P 键（含 source/source_url 的 source-local 临时 id）。
  与 `test_batch2b_boundary` / `test_pipeline_audit_boundary`(M2) 断言一致。✓
- **venue_hall 忽略规则**：venue_hall 不参与指纹与相似度合并（R5 记录为“deferred policy”），
  `test_same_venue_different_halls_collapse` / `test_2a_different_venue_hall_still_flagged_duplicate_policy`
  明确钉住该行为。与 dedup 文档一致。✓（已知盲区，见 §7 E4）
- **跨来源 dedup**：city 规范化（上海市→上海 等）进入指纹与城市门；标题清理 `clean_title` 支持
  尾随“·12月31日”剥离的精确标题例外（H5/D1）。`test_dedup_d1_boundary` 全绿。✓

## 4. 共享管线 / 无临时代码（审计项 3）

- 除 `sources/` 下各 adapter 外无重复实现。`scripts/*_smoke.py` 为手动/CI 冒烟，非默认 pytest。
- 无绕过 validate 的路径、无临时代码路径。`_recon_tmp` 内为侦察 HTML/txt，非被导入代码。

## 5. 遗留物清单（审计项 4）— 未删除任何文件

| 路径 | 类型 | 建议 |
|---|---|---|
| `chordin_event_crawler/_recon_tmp/`（37 个 HTML/txt/jsonp） | 侦察抓取遗留 | 移至 `recon/` 或归档；勿入版本库 |
| `chordin_event_crawler/_review_leyou_out.txt`（28 KB） | LeYou 人工复核输出 | 保留或移出源树 |
| `chordin_event_crawler/_wt.txt`（394 B） | NCPA wticket 探针输出 | 可删或归档 |
| `./.pytest_cache/`、`chordin_event_crawler/.pytest_cache/` | pytest 缓存 | 加 .gitignore |
| `**/__pycache__/`（6 处） | Python 缓存 | 加 .gitignore |
| `chordin_event_crawler/requirements.txt` | 运行/测试依赖清单 | 工程文件，保留 |

> 建议（不做自动删除）：把 `_recon_tmp/`、`_review_leyou_out.txt`、`_wt.txt` 标记为不追踪
> （若引入 VCS），或归档到 `recon_archive/`。`requirements.txt` 建议保留并纳入版本库。

## 6. 文档事实一致性（审计项 5）

| 文档 | 事实项 | 一致性 |
|---|---|---|
| `README.md` | “V1 (NCPA only) / 13 tests” | **过时**。现为上海 V1.1+北京 V1/V1.1，10+ adapter，497 tests。已加顶部状态横幅澄清。其余 schema/pipeline/无-LLM 约束仍成立。 |
| `BEIJING_V1_REPORT.md` | 447 tests，北京 V1 四源 | 与其时点快照一致 ✓（历史报告，不回溯修改） |
| `BEIJING_V11_REPORT.md` | “北京旅游网 48 events / 46 CLASSICAL / 21 venues”；“有条件冻结” | **被后续 supersede**：FINAL_QA 发现 category2 BLOCKER 后该数值（48）与“有条件冻结”结论已失效。现为 **29 events / 21 venues**。报告本身即早于修复。 |
| `BEIJING_V11_FINAL_QA.md` | header “447→479 (Qwen)”，body “479→495” | 需与当前 **497**（本轮 +2）并列阅读；属顺序快照非互斥矛盾。§2D venue=“北京”根因误判（见 §B2）。FINAL_QA 所列 HIGH#3（修 venue=“北京”）在树下此前**未落地**，本轮已修复。 |

## 7. 尚未解决的风险（OPEN RISKS）

- E1 CPO 乐季空窗：2026-27 上线前实时 Discovery 为 0（非缺陷，夹具已证逻辑）。
- E2 小柯《最后的爱人》：source 自身把流行音乐剧误标 category2=“歌剧”→ 仍 CLASSICAL。拒绝“歌剧”会误伤真歌剧，故有意不拒（FINAL_QA 记录）。
- E3 classify 作曲家别名盲区（柴可夫斯基/陈怡/科恩戈尔德 不在 `CLASSICAL_COMPOSERS`）→ 部分真古典落 NEEDS_CHECK（跨源受益的补别名被归类为“未来可评估”，本体不再改）。
- E4 venue_hall 不参与指纹 → 同一场馆不同厅同日同时同名的两场不同演出会错并为重复（deferred policy，有意保留）。
- E5 北京旅游网台账为周级提前量 + 周附件 URL 版本号可能轮换（CDN 结构变化需复审）。
- E6 wticket / KAJIMOTO 等 live-busy 或域名问题的外部依赖未实测验证（维持 best-effort）。

## 8. 本轮修复清单（FIXED）

| 项 | 文件 | 修复 | 验证 |
|---|---|---|---|
| B1 待公布 VERIFY 隐患 | `pipeline/validate.py` | `_is_present` 将“待公布”/“待核”按非具体占位排除，与 dedup 对齐 | 更新 `test_pipeline_audit_boundary` R3；全套 497 绿 |
| B2 venue=“北京”错入 | `pipeline/normalize.py` | 将“北京音乐厅”加入 `_KNOWN_WHOLE_VENUES` 白名单，防 NCPA 厅后缀误切 | `test_batch2b_boundary` 新增 `test_split_venue_beijing_music_hall_is_not_split`；`test_beijing_tourism` 新增 `test_rows_to_events_no_city_name_as_venue` |

## 9. 新增 / 修改测试（CHANGED TESTS）

- 修改：`tests/test_pipeline_audit_boundary.py`（R3/R8 断言与 docstring 更新：`_is_present("待公布") is False`）。
- 新增：`tests/test_batch2b_boundary.py::test_split_venue_beijing_music_hall_is_not_split`
- 新增：`tests/test_beijing_tourism.py::test_rows_to_events_no_city_name_as_venue`
- 合计 **495 → 497**（+2），`pytest -q` 全绿。

## 10. Freeze Gate

- [x] category2 非古典过滤 + 回归测试（已有）
- [x] venue=“北京”非具体场馆进入正式 Event（B2，本轮修）
- [x] 待公布 VERIFY 隐患（B1，本轮修）
- [x] 全部 adapter 走共享管线、无绕过
- [x] F/P / venue_hall / 跨来源 dedup 与测试文档一致
- [x] 文档事实一致性（README 加状态横幅；报告数值以 FINAL_QA 为最新）
- [ ] （可选）E3 classify 作曲家别名补充 —— 建议独立批次，非本批阻塞
- [ ] （可选）E4 venue_hall 入指纹 —— 风险已知、有意 deferred，需 Franz 决策

**结论：V1.1 Freeze 候选，剩余项均为已知且非阻塞。**
