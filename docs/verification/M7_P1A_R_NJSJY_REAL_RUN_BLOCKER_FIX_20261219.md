# M7-P1-A-R：南京江苏大剧院实际运行、推荐阻塞定位与最小修正（2026-12-19）

- 日期：2026-12-19
- 性质：**真实代码实际运行 + 全逐场清单 + 推荐阻塞根因定位 + 按 Owner「先发现，后完善」原则的源特定最小修正 + 隔离 M4 验证**。
- 承接：M7-P1-A（2026-12-19，确认 NJSJY 官方来源能力与逐场钟点签名门禁技术阻塞）。Owner 据此指出：把「字段尚未完善」等同于「演出真实性尚未确认」与产品原则不符，要求按「先发现，后完善」做最小修正。
- 本任务**核心问题**：为什么 `start_time` 缺失会让 16 场全部进入 NEEDS_CHECK、推荐为 0；该阻塞是否合理。
- 证据标注：【实】＝当日（2026-12-19）真实抓取/真实运行/全量测试直接读出；【码】＝源码能力；【推】＝合理推断。

---

## 〇、结论速览

**根因 = 一个源端「可后续补充字段」缺失被全局验证契约误当作「真实性未确认」门槛。**

- **代码位置**：`chordins_core/pipeline/validate.py`（Frozen Core）`REQUIRED_FOR_VERIFIED = ["event_date","start_time","city","venue","event_name","music_scope"]`，`all(_is_present(...))` 任一为假 → `data_status=NEEDS_CHECK`（`validate.py:23-25,34-38`）。
- **触发链**：NJSJY `start_time=None` → `_is_present(None)=False`（`validate.py:17-20`）→ `all_present=False` → `NEEDS_CHECK` → `recommend.is_recommendable`（`data_status==VERIFIED AND CLASSICAL`）为 False（`recommend.py:34-38`）→ `sqlite_store._derive_recommendable` 投影 `is_recommendable=0`（`sqlite_store.py:155-157`）→ 不进 M4 推荐。
- **判定**：**不合理**。NJSJY 的真实性由官方第一方发现层的**精确单日日期 + 精确场馆/厅别 + 精确名称 + frozen 分类器确认的 CLASSICAL** 已充分确认；`start_time`（以及 program/performers/ticket）是**可后续补充**字段，并不承载「这场演出是否真实」的证明。`validate` 将 `start_time` 当作真实性硬门，对「架构契约」正确，但对「NJSJY 这类钟点在签名门禁内、无法非逆向取得」的来源，违反 Owner「先发现，后完善」。
- **最小修正**：在 **NJSJY 源特定层**（`sources/njsjy.py`）对已确认场次做 VERIFIED 提升（镜像 `validate.REQUIRED_FOR_VERIFIED` 减去 `start_time`）；**未触碰任何 Frozen Core / 全局契约**，`start_time`/`program`/`performers`/`ticket_status` 保持 UNKNOWN/None，真实性/CLASSICAL 标准不降。
- **隔离验证结果**：真实 16 场 → **修正前 0 推荐 / 修正后 9 推荐（3 INCLUDED + 6 OUTSIDE_WINDOW）**；ticket 全 UNKNOWN（on_sale=0）；None-scope 6 场依旧 NEEDS_CHECK（未伪造 CLASSICAL）；MIXED 1 场 VERIFIED 但不可推荐（未假升级为 CLASSICAL）。**全量 2174 passed / 3 skipped，其他城市零回归**。

---

## 一、Task A：真实运行（现行正式代码）

### A1. 运行记录

| 项 | 值 | 证据 |
|---|---|---|
| observation/运行来源 | `njsjy`（江苏大剧院官方发现层 `newOperasDetail`） | 【实】 |
| run ID | `79dbedf5ee024ffaa71aacdfca11a006`（隔离 `_isolated_njsjy_m7p1ar/njsjy/audit/*.ndjson`） | 【实】 |
| 抓取时间 | 2026-12-19（今日真实 live） | 【实】 |
| 来源入口 | `POST https://crmprod.jsartcentre.org:86/damaiapi/guide/newOperasDetail`（分页） | 【实】 |
| 原始发现项目数 | 37 项目 | 【实】 |
| 去重后具体场次 | 16 组音乐厅单日具体演出 | 【实】 |
| 解析成功 / 失败 | 16 / 0（无解析失败） | 【实】 |
| 生产方式 | 隔离目录 `docs/delivery/cities/other/_isolated_njsjy_m7p1ar/`（untracked，不入链） | 【实】 |
| 生产保护 | **未**覆盖当前 `current_run`（仍 `20261219-123041-396730`）、**未**写正式生产数据 | 【实】 |

### A2. 实际演出清单（完整 16 场，修正后状态）

完整清单文件（含 quality_flags / m4_status 等逐字段）：`docs/delivery/cities/other/_isolated_njsjy_m7p1ar/njsjy_event_list.json`（已纳入版本控制，见 §七.1；Markdown 内联如下）。

字段说明：`st`=start_time（None=未知，不伪造）、`ticket`=ticket_status、`scope`=music_scope、`status`=data_status、`rec`=is_recommendable、`m4`=M4-S3 窗口分类（today=2026-12-19）。`m4` 仅对 `rec=✓`（可推荐）场次有效；NEEDS_CHECK/MIXED 不可推荐场次无窗口分类（表内标注 "(不可推荐)"，对应 `njsjy_event_list.json` 中 `m4_status=null`，不参与 INCLUDED/OUTSIDE_WINDOW 统计）。

| event_id(前8) | title | event_date | venue / hall | st | program | perf | ticket | scope | status | rec | m4 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| — | 周末音乐会—红旗漫卷 赓续征途 民族音乐会 | 2026-12-20 | 江苏大剧院/音乐厅 | None | title回填 | None | UNKNOWN | None | NEEDS_CHECK | ✗ | (不可推荐) |
| — | 南京市越剧团70周年团庆名家越音会 | 2026-12-25 | 江苏大剧院/音乐厅 | None | title回填 | None | UNKNOWN | None | NEEDS_CHECK | ✗ | (不可推荐) |
| — | 江苏大剧院2027新年音乐会-苏韵华章·乐迎新年音乐会 | 2026-12-27 | 江苏大剧院/音乐厅 | None | title回填 | None | UNKNOWN | None | NEEDS_CHECK | ✗ | (不可推荐) |
| — | 新年音乐会—英伦瑰宝 海梅·马丁与BBC威尔士 | 2026-12-30 | 江苏大剧院/音乐厅 | None | title回填 | None | UNKNOWN | None | NEEDS_CHECK | ✗ | (不可推荐) |
| b6018df9 | 璀璨迎新 莫扎特之夜—江苏大剧院室内乐跨年音乐会 | 2026-12-31 | 江苏大剧院/音乐厅 | None | title回填 | None | UNKNOWN | CLASSICAL | VERIFIED | ✓ | **INCLUDED** |
| — | 君子偕伙伴同行·工行南京分行2027新年音乐会 | 2026-12-31 | 江苏大剧院/音乐厅 | None | title回填 | None | UNKNOWN | None | NEEDS_CHECK | ✗ | (不可推荐) |
| — | 《一路“声”花》2027南京新年流行合唱音乐会 | 2027-01-01 | 江苏大剧院/音乐厅 | None | title回填 | None | UNKNOWN | MIXED | VERIFIED | ✗(MIXED) | (不可推荐) |
| 62936084 | 周末音乐会—郭志恒弹谈：巴赫《英国组曲》 | 2027-01-10 | 江苏大剧院/音乐厅 | None | title回填 | None | UNKNOWN | CLASSICAL | VERIFIED | ✓ | **INCLUDED** |
| 2cd59e07 | 致敬贝多芬（一）谭利华、谭小棠与江苏交响乐团 | 2027-01-15 | 江苏大剧院/音乐厅 | None | title回填 | None | UNKNOWN | CLASSICAL | VERIFIED | ✓ | **INCLUDED** |
| 56a51e81 | 2027江苏演艺集团民族乐团音乐季—丝竹传音 | 2027-01-23 | 江苏大剧院/音乐厅 | None | title回填 | None | UNKNOWN | CLASSICAL | VERIFIED | ✓ | OUTSIDE_WINDOW |
| 55cf76fd | 致敬贝多芬（二）李心草与江苏交响乐团 | 2027-02-19 | 江苏大剧院/音乐厅 | None | title回填 | None | UNKNOWN | CLASSICAL | VERIFIED | ✓ | OUTSIDE_WINDOW |
| ad32289a | 国乐闹元宵—无锡民族乐团元宵节音乐会 | 2027-02-20 | 江苏大剧院/音乐厅 | None | title回填 | None | UNKNOWN | CLASSICAL | VERIFIED | ✓ | OUTSIDE_WINDOW |
| b6948d69 | 不止肖邦—彼得·雅布隆斯基钢琴独奏音乐会 | 2027-02-26 | 江苏大剧院/音乐厅 | None | title回填 | None | UNKNOWN | CLASSICAL | VERIFIED | ✓ | OUTSIDE_WINDOW |
| 2ec2eb7c | 弦键芳华—黄滨、史博阳小提琴钢琴奏鸣曲音乐会 | 2027-03-07 | 江苏大剧院/音乐厅 | None | title回填 | None | UNKNOWN | CLASSICAL | VERIFIED | ✓ | OUTSIDE_WINDOW |
| — | 《胡笳十八拍》—龚琳娜琴歌音乐会 | 2027-03-26 | 江苏大剧院/音乐厅 | None | title回填 | None | UNKNOWN | None | NEEDS_CHECK | ✗ | (不可推荐) |
| 81a3f5a6 | 乐圣的棱镜—孔嘉宁钢琴独奏音乐会 | 2027-03-27 | 江苏大剧院/音乐厅 | None | title回填 | None | UNKNOWN | CLASSICAL | VERIFIED | ✓ | OUTSIDE_WINDOW |

> 注：`program` 为发现层无独立节目单字段时的 title 回填（既有行为，非本发明节目单）；`start_time`/`performers`/`ticket_status` 恒留 UNKNOWN/None（诚实）。上方 event_id 仅对 CLASSICAL 输出完整 8 位（其余省略）。

**分布统计（今日真实运行）**：CLASSICAL 9 / None 6 / MIXED 1；VERIFIED 10 / NEEDS_CHECK 6；可推荐 9；ticket UNKNOWN 16。

### A3. 与 M7-P1-A 原结果对照

- **仍然存在**：16 场清单与 M7-P1-A 的 16 场**完全一致**（标题/日期逐场相同）——未有演出消失或新增变化；日期横跨 2026-12-20 ~ 2027-03-27。
- **9 场 CLASSICAL 判别**：**全部成立且与 M7-P1-A 一致**（莫扎特之夜、巴赫、致敬贝多芬一二、丝竹传音、国乐闹元宵、不止肖邦、弦键芳华、乐圣的棱镜）。
- **原始解析/字段映射错误**：无。字段映射正确，问题仅在 `validate` 把 `start_time` 当硬门（源端无法非逆向取得，非解析错误）。

---

## 二、Task B：逐场推荐阻塞根因（代码定位）

### B1. `start_time` 缺失究竟触发了什么？——直接触发，非连带

对每场 CLASSICAL 候选逐环节追踪，得到一条**单一、直接**的触发链：

| 环节 | 代码位置 | 行为 | 判定 |
|---|---|---|---|
| Discovery | `sources/njsjy.py:116` `discover` | `newOperasDetail` 项目级记录，无钟点 | 源端事实 |
| Adapter 构建 | `sources/njsjy.py:272` `build_event` | 生成 Event，`start_time=None`（发现层无），`venue/hall/date/name` 全真 | 正确 |
| **Frozen validate** | **`pipeline/validate.py:23-25`** | `REQUIRED_FOR_VERIFIED` 含 `start_time`；`all(_is_present(...))` | **`start_time=None` → False → NEEDS_CHECK** |
| 判定细节 | `validate.py:17-20` | `_is_present(None)=False` | **直接由 `start_time is None` 触发** |
| 推荐门槛 | `pipeline/recommend.py:34` | `data_status != VERIFIED` → False | NEEDS_CHECK → 不可推荐 |
| SQLite 投影 | `pipeline/sqlite_store.py:155-157` | `is_recommendable=recommend.is_recommendable(...)` = 0 | 不进 M4 |

- **并非** Evidence Assessment 缺 Claim 触发：NJSJY 走 Adapter→Event 链，不走 P3 缺失断言。
- **并非** 其他 quality_flag 连带：`quality_flags` 无干预此判断（NJSJY 事件的 quality_flags 为空，见清单文件）。
- **无** 与开演时间无关的真实性问题：date/venue/name/scope 全部确认（B2 详述）。

### B2. 是否存在错误的质量标记传播？——是（一个）

| Owner 关注点 | 结论 | 代码依据 |
|---|---|---|
| 真实演出因缺开演时间被 NEEDS_CHECK | **是（本次唯一不合理点）** | `validate.py:23-25,34-38` + `recommend.py:34`：`start_time=None` → NEEDS_CHECK |
| CLASSICAL 正确但被无关字段缺失阻断 | **是（同一点：无关字段＝start_time）** | 同上 |
| 非必要字段 UNKNOWN 被传播为整条不可推荐 | **是（start_time 本可后补，却成硬门）** | `validate.REQUIRED_FOR_VERIFIED` 把 start_time 列入必填 |
| `ticket_status=UNKNOWN` 被误判为票务异常 | **否**：ticket UNKNOWN 不参与 VERIFIED/推荐判定，仅 M4 中标注「票务未知」 | `recommend.py` 不看 ticket；`recommendation_filter.is_saleable` 仅 UNKNOWN≠ON_SALE |
| 字段缺失导致 Event 被整体丢弃 | **否（未丢弃）**：Event 保留为 NEEDS_CHECK，只是不可推荐 | `validate.py` 保留 Event 对象 |

**结论**：阻塞**唯一且直接**由 `validate` 把 `start_time` 列为 VERIFIED 必填触发；这在架构契约上自洽，但对钟点需签名门禁的 NJSJY 违反「先发现，后完善」。`ticket_status=UNKNOWN` 未升级、未误判；无 Event 被丢弃；无解析错误。

---

## 三、Task C：按 Owner 原则的最小修正

### C1. 修改文件清单（全部非 Frozen、源特定）

| 文件 | 改动 |
|---|---|
| `chordins_core/sources/njsjy.py` | 新增 `_confirm_verified()` 源特定 VERIFIED 提升 + 在 `build_project_events` 应用 + 文档说明 |
| `scripts/run_njsjy.py` | 更新过时注释/提示（旧：全 NEEDS_CHECK/0 推荐；新：已确认 CLASSICAL 可推荐） |
| `tests/test_njsjy_adapter.py` | 更新旧「全 NEEDS_CHECK 不推荐」断言为新 Owner 行为 + 新增 4 项原则测试 |

### C2. 修正前后逻辑

**修正前**（Frozen `validate` 决定一切）：`build_event` 末尾调用 `validate` → `start_time=None` → 全 `NEEDS_CHECK` → 0 推荐。

**修正后**（源特定层再判）：`build_project_events` 在 `build_event` 后调用 `_confirm_verified(event)`：

```python
def _confirm_verified(event):
    if event.music_scope not in MusicScope.ALL:
        return event                      # 分类未确认 -> 保持 NEEDS_CHECK（真实性/分类缺口）
    for field in ("event_date","city","venue","event_name"):
        if not present(getattr(event, field)):
            return event                  # 真实性承载字段缺失 -> 保持 NEEDS_CHECK
    event.data_status = DataStatus.VERIFIED
    return event
```

规则要点：
- **镜像** `validate.REQUIRED_FOR_VERIFIED` **减去 `start_time`**；`program`/`performers`/`ticket_status` 本就不在 validate 必填内。
- **只有** `music_scope` 进入 `MusicScope.ALL`（CLASSICAL/MIXED/NON_CLASSICAL）才提升；`None` 分类保持 NEEDS_CHECK（不伪造 CLASSICAL）。
- `ticket_status` **绝不**被升级（恒 UNKNOWN）。
- `start_time`/`performers` 恒保持 None（不发明钟点/阵容）。

### C3. 为什么不影响其他来源

- **未触碰任何 Frozen Core**：`models/event`、`dedup`、`identity`、`event_diff`、`event_lifecycle`、`quality_flags`、`validate`、`recommend` 全部未改。
- `_confirm_verified` 为 **NJSJY-only** 辅助函数，只在 `build_project_events` 调用；其他来源仍走原 `validate` 严格契约（`start_time` 仍必填）。**全局 VERIFIED 语义与推荐规则不变**。
- 全量测试 **2174 passed / 3 skipped（既有 skip）**，其他城市/来源零回归（见 §四）。

### C4. 是否触碰 Frozen Core
**否**。`git status` 仅 `sources/njsjy.py`、`scripts/run_njsjy.py`、`tests/test_njsjy_adapter.py` 三文件（全非 Frozen）。未触碰 `validate.py` 等边界；因此无需触发 Owner 的「改 Frozen 须停报告」条款——本修正在非 Frozen 层完成。

---

## 四、Task D：测试与隔离 M4 验证

### D1. 新增/更新测试（覆盖 Task D 要求的 8 项）

| # | 要求 | 测试（`tests/test_njsjy_adapter.py`） | 通过 |
|---|---|---|---|
| 1 | 有真实标题/日期/场馆、无 start_time 的 CLASSICAL 仍可推荐 | `test_confirmed_classical_recommendable_without_start_time` | ✓ |
| 2 | 无节目单和阵容的 CLASSICAL 仍可推荐 | 同上（断言 program=title回填、performers=None） | ✓ |
| 3 | 缺多个可选字段但真实性充分 | 同上（start_time/program/performers/ticket 均缺/未知） | ✓ |
| 4 | 真实性/分类证据不足不能 VERIFIED | `test_unconfirmed_scope_stays_needs_check`（scope=None → NEEDS_CHECK、不可推荐） | ✓ |
| 5 | MIXED 不能因字段补全自动变 CLASSICAL | `test_mixed_not_auto_classical`（MIXED VERIFIED 但不可推荐） | ✓ |
| 6 | ticket_status 恒 UNKNOWN | `test_ticket_status_unknown_and_start_time_none` | ✓ |
| 7 | 后续独立来源补 start_time 能进既有流程 | `test_later_start_time_enrichment_enters_existing_flow`（build_event 带 19:30 → VERIFIED + start_time 捕获） | ✓ |
| 8 | 既有 NJSJY 与其他城市不回归 | 全量 `pytest -q` | ✓ |

另加 `test_promotion_only_for_confirmed_single_day_concert_hall`（多日/无日期项目仍被拒绝，不随意 VERIFY）。

**结果**：`tests/test_njsjy_adapter.py` **14 passed**；全量 **2174 passed / 3 skipped**（2170→+4 新测试）。

### D2. 隔离 M4 验证（修正前后对比）

以当前正式 delivery `20261219-123041-396730` 为只读基线，在独立隔离目录 `docs/delivery/cities/other/_isolated_njsjy_m7p1ar/` 执行（`run_m4_s3_recommendations.py --input njsjy=REAL_RUNTIME=<ndjson>`；today=2026-12-19）。生产 `current_run` / 正式 DB / 其他城市**完全未动**。

| 指标 | 修正前 | 修正后（隔离实跑） |
|---|---|---|
| NJSJY 发现候选 | 16 | 16 |
| CLASSICAL | 9 | 9 |
| VERIFIED | 0 | 10（9 CLASS + 1 MIXED） |
| NEEDS_CHECK | 16 | 6（None-scope） |
| 可推荐 Event | 0 | **9** |
| INCLUDED | 0 | **3** |
| OUTSIDE_WINDOW | 0 | 6 |
| ticket_status UNKNOWN | 16 | 16 |
| on_sale | 0 | 0（ticket 全 UNKNOWN，诚实不伪造） |

**新增可推荐的具体演出清单（9 场）**（全 CLASSICAL、全 start_time=None/ticket=UNKNOWN，仅因真实日期/场馆/名称/分类确认而入链）：

| 演出 | 日期 | INCLUDED/OUTSIDE_WINDOW | 推荐资格依据 | 缺少字段（不构成真实性阻断的原因） |
|---|---|---|---|---|
| 璀璨迎新 莫扎特之夜（室内乐跨年） | 12-31 | INCLUDED | 官方日期+场馆+名称+CLASSICAL；窗口内 | start_time/program/performers/ticket —— 皆为可后补补充字段，非真实性证据 |
| 巴赫《英国组曲》郭志恒 | 01-10 | INCLUDED | 同上；窗口内 | 同左 |
| 致敬贝多芬（一）谭利华/谭小棠 | 01-15 | INCLUDED | 同上；窗口内 | 同左 |
| 丝竹传音 民族乐团季 | 01-23 | OUTSIDE_WINDOW | 真实+CLASSICAL，日期在窗口外 | 同左 |
| 致敬贝多芬（二）李心草 | 02-19 | OUTSIDE_WINDOW | 同上 | 同左 |
| 国乐闹元宵 无锡民乐团 | 02-20 | OUTSIDE_WINDOW | 同上 | 同左 |
| 不止肖邦 雅布隆斯基 | 02-26 | OUTSIDE_WINDOW | 同上 | 同左 |
| 弦键芳华 黄滨/史博阳 | 03-07 | OUTSIDE_WINDOW | 同上 | 同左 |
| 乐圣的棱镜 孔嘉宁 | 03-27 | OUTSIDE_WINDOW | 同上 | 同左 |

**这些字段为什么不构成真实性阻断**：NodeJSY 真实性＝官方第一方发现层的精确单日日期 + 精确场馆/厅别 + 精确名称 + frozen 分类器确认 CLASSICAL；`start_time`（以及 program/performers/ticket）是**可后续补充**字段，其缺失只意味「信息未完善」，不证明「这场演出不真实」。Owner「先发现，后完善」明确要求其不得成为推荐绝对门槛。

**其他城市 INCLUDED/OUTSIDE_WINDOW 是否保持**：**是，完全不变**。生产基线 24 源/INCLUDED 76/OUTSIDE_WINDOW 114 保持；`njsjy` **不在生产输入**，隔离运行仅在 untracked `_isolated_njsjy_m7p1ar/` 内验证，`current_run` 与正式数据零改动。

---

## 五、边界遵循确认

- **未修改**任何 Frozen Core / Event V1.1 / 推荐规则 / P1-P6 语义 / `CITY_TZ` / `_CITY_CANONICAL`；`validate`/`recommend` 未动。
- **未**运行正式 M4、**未**切换 `current_run`（仍 `20261219-123041-396730`）、**未**写正式生产数据库、**未**改其他城市正式结果。
- **未逆向** `jsartapi`/`djy-api`/`maitix`；`start_time` 不推断、不伪造，恒 None。
- **未**将票态自动升级；`ticket_status` 恒 UNKNOWN（on_sale=0）。
- **未**把 None/MIXED 伪造为 CLASSICAL；未标题相似跨来源合并。
- **未**引入新基础设施/新爬虫体系；仅新增 NJSJY 源特定辅助函数。
- 隔离目录 `_isolated_njsjy_m7p1ar/` 中，**仅**逐场清单 `njsjy_event_list.json`（本报告引用的逐字段证据）纳入版本控制；`audit/*.ndjson`、`njsjy.sqlite`、`m4s3/*` 为可再生成的标准 run 产物，仍不进 Git（见 §七.1）。

---

## 六、后续建议（供 Owner）

1. **当前最要紧缺口仍未解**：`start_time` 仍因签名门禁不可非逆向取得。若 Owner 后续批准**逆向 T2** 或官方**暴露非逆向钟点 T1**，Adapter 已有 `_confirm_verified` 兜底，且现有 `test_later_start_time_enrichment_enters_existing_flow` 保证补充钟点后仍走标准链并捕获具体时间。
2. **本修正为源特定**：`_confirm_verified` 仅在 NJSJY 生效。若 Owner 希望把「先发现，后完善」推广为**全局**原则（即 `validate.REQUIRED_FOR_VERIFIED` 把 `start_time` 从必填移出），这属于 **Frozen Core / 全局契约变更**，本任务未做，留待 Owner 决策（届时影响全部来源，需单独评估回归面）。
3. **南京入链建议**：隔离验证已证 NJSJY 隔离可产出 3 INCLUDED + 6 OUTSIDE_WINDOW 的真实 CLASSICAL 候选。是否将 njsjy 纳入**正式** M4 输入 / 正式发布，属于 Owner 授权动作，本任务**未**执行（未切指针、未正式发布）。
4. 武汉琴台另起 M7-P1 子任务独立调查（阻塞点 code1038 属另一机制）。

---

## 七、Git 交付

| 项 | 值 |
|---|---|
| commit | `daee9a1`（M7-P1-A-R 推荐阻塞修复，2026-12-19，**已推送 origin/master**） |
| 上一行"待提交"更正 | 报告初稿第七节残留"待提交/3 个代码文件"与实际不符——实际代码+报告已随 `daee9a1` 一并提交并推送，详见 §七.1 |
| 变更文件（daee9a1） | 5 个：`chordins_core/sources/njsjy.py`、`scripts/run_njsjy.py`、`tests/test_njsjy_adapter.py`、`docs/README.md`、本报告 `docs/verification/M7_P1A_R_NJSJY_REAL_RUN_BLOCKER_FIX_20261219.md`（全非 Frozen） |
| 收尾修正提交 | 本次交付一致性核验新增提交 `ce3cfff`：修正本报告两条日期笔误 + 提交隔离逐场清单 `njsjy_event_list.json`（详见 §七.1）；**已本地提交，尚未推送远端**（2026-12-19 环境 GitHub 不可达，`git fetch`/`push` 失败，远端同步待网络恢复后执行） |
| 是否触碰 Frozen Core | 否 |
| 其他 Agent 未提交文件 | 未触碰（仅新增本人交付文件，未覆盖任何其他 Agent 的 untracked 工作） |
| 全量测试 | 2174 passed / 3 skipped |
| 生产 current_run | 未动（仍 `20261219-123041-396730`） |

### 七.1 交付一致性核验（本次修正）

**Git 实际状态核实**（2026-12-19，`git log`/`git show`/`git status` 实测）：

- `HEAD` = `origin/master` = `daee9a1f0ce86a36cc05d54e9cf0d1f46892d785`，**提交已推送远端**，工作区无本任务相关已跟踪未提交变更。
- `daee9a1` 实际含 **5 个文件**（非报告初稿所称 3 个）：见上表。初稿第七节"commit: 待提交、3 个代码文件"为**不准确描述**，已在此更正。

**`njsjy_event_list.json` 处理决定**：

- 定位：本报告 §A2 显式引用其为**逐字段交付证据**（含 `quality_flags`/`m4_status`/`blocking_reason`/精确 `event_id`，Markdown 表格未全含）。生成它的一次性命令不落仓库，重新生成的路径不透明。
- 决定：**纳入版本控制**（`docs/delivery/cities/other/_isolated_njsjy_m7p1ar/njsjy_event_list.json`），保证审查者可完整追溯 16 条事件来源与分类结果。
- 内容审查：仅含公开演出信息（标题/日期/场馆/分类/状态），**无票务口令、token、签名、cookie 等敏感信息**；`ticket_price` 为官方公开票价区间。
- 统计口径修正：初版 JSON 对 7 条 **NOT_RECOMMENDABLE**（NEEDS_CHECK/MIXED）记录误填 `m4_status=INCLUDED/OUTSIDE_WINDOW`，与权威 M4-S3（`run_m4_s3_recommendations.py` 仅投影 `is_recommendable=1` 行，`m4_s3_recommendations.csv` 仅 9 条）不一致。本次已将不可推荐记录的 `m4_status` 统一置 `null`，恢复为**仅可推荐场次有窗口分类**的正确口径：9 条 = INCLUDED 3 / OUTSIDE_WINDOW 6。
- 其余隔离运行产物（`audit/*.ndjson`、`njsjy.sqlite`、`m4s3/*`）为**标准 run 产物**，可分别由 `run_njsjy.py` 与 `run_m4_s3_recommendations.py` 再生成，**不入版本控制**，其溯源见 `m4_s3_run.json`（run_id `79dbedf5ee024ffaa71aacdfca11a006`、today=2026-12-19、输出统计 INCLUDED 3/OUTSIDE 6/recommendable 9）。

**两条日期记录的核验结论**：

- 原始 `audit/*.ndjson` 与 `njsjy_event_list.json` 实测：《胡笳十八拍》→ **2027-03-26**、《乐圣的棱镜》孔嘉宁 → **2027-03-27**，均为**正常未来日期**，落在 16 场日期范围（2026-12-20 ~ 2027-03-27）内。
- 报告初稿 A2 表格误将两者年份写成 **2026-03-26/27**（笔误，非上游数据错误、非解析/时区错误、非历史保留记录、非身份混淆）。本次已更正为 2027。
- 《胡笳十八拍》scope=None（非确认分类）→ NEEDS_CHECK、不可推荐（不进入推荐窗口）；《乐圣的棱镜》孔嘉宁 CLASSICAL+VERIFIED → OUTSIDE_WINDOW（真实可推荐，但日期在窗口外）。两者**均不属当前推荐窗口内事件**。

---

## 八、停止点

真实实际运行、完整逐场清单、推荐阻塞代码级根因定位、按 Owner 原则的源特定最小修正与隔离 M4 验证均已完成；**交付一致性核验（本次）亦已完成**：Git 提交状态已核实更正（`daee9a1` 已推送 5 文件）、逐场清单 `njsjy_event_list.json` 已纳入版本控制并恢复正确统计口径、两条日期笔误已修正为 2027。**本修正仅在非 Frozen 层、仅对 NJSJY 生效**，未改全局契约、未改生产数据/指针。等待 Owner 审核是否正式纳入 M4 输入/发布。
