# 西安 snpac 官方票务来源接入报告（2026-12-16）

> 基线：正式 HEAD=`7af3979`；正式 delivery=`20261216-112131-710371`（杭州收尾）。
> 本阶段=西安 snpac 官方票务来源接入（Phase 1 西安）。Phase 4 已备正式 delivery
> **候选**，但**不执行 M4-S3 pointer switch**（需 Owner 另行授权）。

## 0. 结论

西安官方票务来源 **snpac.com**（陕西大剧院·西安音乐厅集团 / XSO）已接入：
- Adapter / Runner / Registry / fixtures / 9 项单元测试全通过。
- 真实运行稳定：实时抓取 22 条在售，→ 12 场真实音乐会 Event；完整日期+钟点+场馆+票价。
- 古典分类诚实（不放宽标准）：冻结 `classify(title)` 仅判 **2 场 CLASSICAL**
  （美声的魅力 / 芭比室内乐），均 **VERIFIED + is_recommendable**；新年音乐会系列
  （南捷克/XSO/跨年）因 title-only 无作曲/曲目证据不强标 CLASSICAL（真实缺口）。
- 当前窗口 [2026-12-16..2027-01-15] 内 **0 场 CLASSICAL**（2 场 CLASSICAL 皆窗后：
  美声 01-16、芭比 01-23）。
- Core 零改动；Event V1.1 不变；ticket_status=UNKNOWN 保留（不因销售平台推断 ON_SALE）。

## 1. 城市基础支持

- `CITY_TZ["西安"]="Asia/Shanghai"`（新增，recommendation_filter.py）
- `_CITY_CANONICAL["西安市"]="西安"`（新增，normalize.py）
- 仅见已存在则不再重复。

## 2. 契确认（实测，非泛化调查）

- **API**：`GET .../getHotProgramList.xhtml`，直发头 `cmpappkey: SXtheatre`（必须直接作
  header；包进 `Header:` 包装或裸请求 → `errcode 1101`）。
- 返回 `{"errcode":"0000","success":true,"data":[...]}`，实时 22 条（12-16 05:49=21，
  证明源持续更新）。
- 字段：`cnName`、`startTime`（`YYYY-MM-DD HH:MM:SS` 含钟点）、`endTime`、`stadiumName`、
  `venueName`、`minPrice/maxPrice`、`category`/`smallCategory`（古典音乐会 等来源侧标签）、
  `saleType`（全 sale）、`status`（全 Y）、`stadiumCityName`（西安市）、`programCode`/`id`。
- **分页**：当前为单页全量（22 条）；无分页参数观察到。
- **噪声/历史**：含「测试项目（请勿购买）」「明清皮影艺术博物馆门票」等过期/非演出项 →
  客户端 past-date gate + 标题特征排除。
- **分类证据**：`category`∈{音乐会,戏剧,舞蹈,脱口秀,活动,沉浸式,None}、
  `smallCategory`∈{古典音乐会,IP音乐会,非古典曲目音乐会,中文戏剧,None} —— 来源侧标签；
  music_scope 以冻结 `classify` 为准，不放宽。
- **票态**：在售 head 无逐场买票状态粒度 → ticket_status 默认 **UNKNOWN**（仅在 status
  非 Y 时 NOT_ON_SALE，绝不由价格/销售平台推断 ON_SALE）。

## 3. Adapter / Runtime

- `chordins_core/sources/snpac.py`：Program 解析 + 过滤 + `build_event` 链
  （RawCandidate→build_event→make_event_id→apply_lifecycle，冻结 Core）。
- `scripts/run_snpac.py`：offline(fixture)/real(网络) → audit_log NDJSON + sqlite_store。
- `registry.default_registry()`：加 `snpac` 能力（city 西安，kind=concrete_stop）。
- fixtures：`chordins_core/fixtures/snpac/hotprograms_20261216.json`（真实快照 22 条）。

## 4. 真实运行验证

| 项 | 结果 |
|---|---|
| 稳定获取真实演出 | ✅ 实时 22 条，EVENTS_RECORDED:12，REBUILD rus=1 obs=12 projected=12 |
| 完整场次信息 | ✅ 12 场全含日期+钟点+场馆+票价 |
| 真实古典音乐场次 | ✅ 2 场 CLASSICAL（美声魅力/芭比室内乐，title-classified） |
| 进 Event 生命周期 | ✅ build_event→lifecycle→sqlite_store rebuild OK |
| 正式候选输入 | ✅ ready for M4-S3（Phase 4，待 Owner 授权 pointer switch） |

## 5. 正式链路候选（Phase 4）

状态：**IMPLEMENTED → REGISTERED(registry) → RUNNING(real run OK) → FORMAL_DELIVERY 候选就绪**
（未切指针）。

| 指标 | 值 |
|---|---|
| 真实场次数 | **12**（音乐会，窗内+未来） |
| 古典音乐数 | **2**（美声魅力 01-16；芭比室内乐 01-23） |
| VERIFIED 数 | **4**（2 CLASSICAL + 1 MIXED + 1 NON_CLASSICAL） |
| 推荐数（CLASSICAL+VERIFIED） | **2** |
| 窗口内数 [12-16..01-15] | **9** 场，其中窗内 CLASSICAL=**0** |

**诚实说明（未完事项）**：
- 新年音乐会系列（南捷克爱乐 12-31 / XSO 2027西安新年音乐会 01-01 / 跨年之夜 12-31 /
  2027新年音乐会 12-26 等 8 场）为真实古典乐团音乐会，但**仅凭 title 冻结 classify 无法
  判定 CLASSICAL**（无作曲/曲目证据）→ 保持 None/NEEDS_CHECK，**不强行标记**（与北京
  title-only 分类回归同类）。若日后接入节目单/作曲证据（详情 API 目前无稳定可逆路径），
  这些场次可正确升至 CLASSICAL —— 已记为真实缺口，非本轮超范围。
- 2 场 CLASSICAL 均当前窗口之后；随窗口滑动（进入 01-16/**01-23**）将自然进入推荐窗口。

## 6. 测试

- `tests/test_snpac_adapter.py`：**9 passed**（解析/噪声/past/非音乐会过滤/Event完整字段/
  古典分类诚实/票态UNKNOWN/registry/runner端到端）。
- 全量 pytest：**2055 passed / 3 skipped / 3 failed**（3 failed 为既有 `test_v18_*`
  GBK 子进程解码环境问题，非本次）。

## 7. 提交

- 按分城市提交：本阶段西安提交包含 `snpac.py`/`run_snpac.py`/`test_snpac_adapter.py`/
  `fixtures/snpac/`/`registry.py`/`recommendation_filter.py`/`normalize.py`/本报告。
- Core 冻结文件零改动；正式指针未切（待 Owner）。
