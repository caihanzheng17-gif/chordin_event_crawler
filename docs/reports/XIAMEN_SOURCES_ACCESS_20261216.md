# 厦门城市来源接入报告：xmpo + mndxy（2026-12-16）

> 基线：正式 HEAD=`7af3979`；正式 delivery=`20261216-112131-710371`（杭州收尾）。
> 本阶段=厦门城市来源接入（Phase 2 厦门）：**厦门爱乐 xmpo.org** + **闽南大戏院 mndxy.org**。
> Phase 4 已备正式 delivery **候选统计**，但**不执行 M4-S3 pointer switch**（需 Owner 另行授权）。

## 0. 结论

厦门两源均已**接入（IMPLEMENTED + REGISTERED + offline RUNNING）**，契约实测、离线可验证，
但**实时（live）访问此刻均被反爬/边缘阻断**，如实记为 RUNNING-BLOCKED，不当作空集：

- **xmpo（厦门爱乐乐团）**：实时 `NewsList.ashx` 直连 **403**（anti-bot wtime/wtoken 间歇）。
  用今日 06:16 真实快照离线验证：30 条 item → **1 场未来单日演出**
  （俄罗斯的虹光 12-25，Content 载 指挥/钢琴/曲目 格林卡 歌剧序曲），冻结 `classify` **不强标
  CLASSICAL**（scope=None / NEEDS_CHECK）→ **0 推荐**。
- **mndxy（闽南大戏院）**：实时 `searchV5` 被 **remote host 强制关闭**（WinError 10054，边缘阻断）。
  用今日 06:16 真实快照离线验证：全量 **2 条租场节目** → 2 场音乐会 Event →
  **1 场 CLASSICAL**（克莱德曼 12-23，VERIFIED + is_recommendable），但克莱德曼属**跨界**，
  M4-S3 冻结推荐过滤器将其判 **NEEDS_REVIEW**（艺人命中但节目缺失）→ **不自动成为正式推荐**；
  维也纳皇家交响 12-27 冻结 classify=None（title-only 无作曲证据）。

**诚实统计（两个新城市）**：真实场次 **15**（西安 12 + 厦门 3），**窗内可正式推荐 CLASSICAL = 0**
（厦门 mndxy 唯一 CLASSICAL 跨界定为 NEEDS_REVIEW，不可自动 INCLUDED；西安两场 CLASSICAL 均在窗口外）。

**「不得因票务平台默认属古典」纪律**：mndxy 是 piaowutong 白标票务源，本 adapter **不**把其节目
默认为古典 —— 每场 music_scope 均由冻结 `classify` 判定（克莱德曼 CLASSICAL、维也纳皇家 None）。

## 1. 城市基础支持

- `CITY_TZ["厦门"]="Asia/Shanghai"`（西安阶段一并新增，recommendation_filter.py）
- `_CITY_CANONICAL["厦门市"]="厦门"`（西安阶段一并新增，normalize.py）
- 厦门不在 City 门禁之外（与杭州同理）—— 无需额外注册。

## 2. 契约确认（实测，非泛化调查）

### xmpo（厦门爱乐乐团）
- **接口**：`GET http://www.xmpo.org/Ajax/NewsList.ashx?TypeId=10001&Page=N&PageSize=30&WebSiteID=10001`
- 返回 JSON：`{"success":1,"total":224,"data":{"page":…,"items":[…]}}`，30 条/页（新闻+演出混合倒序）。
- **关键字段**（实测）：`AddDate`="2026.12.25"（演出日期）、`Source`="19:30 PM"（开演时分）、
  `Title`/`Content`（Content 富结构化：日期/指挥/钢琴/演奏/地点/「——音乐会曲目——」曲目段）。
- **反爬间歇**：06:16 快照 200 → 本会话复核 **403**。403 = 鉴权挑战，如实 `SourceAccessError` 上报。
- **分页**：按 Page 推进，直到无未来场次；past-date gate 客户端执行；无 start_time 的区间公告不产。

### mndxy（闽南大戏院）
- **接口**：`POST https://www.mndxy.org/MService.asmx/searchV5`，body 带 `jsondata`（urlencoded JSON）。
- **白标家族**：与 gzdjy 同属 piaowutong 白标 —— **复用 gzdjy 的传输/信封/行解析**（不复制新基础设施）。
  专属 `OrgId=87`、`SiteId=53`；行布局同 gzdjy（[0]detail [1]title [2]date [3]venue [5]price
  [6]on_sale [7]hid_state [10]category [16]program_id）。
- 实测全量 2 条（envelope total=2）：**均「【租场】」**（非闽南自产）——克莱德曼 2026-12-23、
  维也纳皇家交响 2026-12-27，类别=音乐会，on_sale=False，hid_state_id=7。
- **live 阻断**：连接被 remote host 强制关闭（边缘反爬），如实 `RUN_SOURCE_BLOCKED` 上报。

## 3. Adapter / Runtime

- `chordins_core/sources/xmpo.py`：NewsList 解析 + past gate + Content 词性提取
  （指挥/钢琴/演奏者/地点/曲目段供 classify）→ build_event 链。
- `chordins_core/sources/mndxy.py`：**import gzdjy 复用** `_parse_envelope/`_decode_cell/`_ROW_*`/
  `split_sessions/`split_venue_hall`，仅 mndxy 专属 URL/Org/Site；CATEGORY=音乐会 prefilter。
- `scripts/run_xmpo.py` / `scripts/run_mndxy.py`：offline(fixture)/real(网络) → audit NDJSON + sqlite_store。
- `registry.default_registry()`：加 `xmpo`、`mndxy` 能力（city 厦门，kind=concrete_stop）。
- fixtures：`chordins_core/fixtures/xmpo/news_20261216.json`（30 条真实）、
  `chordins_core/fixtures/mndxy/searchV5_20261216.xml.txt`（2 条真实信封）。

## 4. 真实运行验证

| 源 | offline（fixture 真实快照） | live |
|---|---|---|
| xmpo | ✅ 1 场未来单日（俄罗斯的虹光）；完整 date+time+venue+performers+program | ⛔ 403（anti-bot）→ RUN_SOURCE_BLOCKED，**不当作空集** |
| mndxy | ✅ 2 场音乐会（克莱德曼/维也纳）；完整 date+time+venue+price | ⛔ 连接被强关 → RUN_SOURCE_BLOCKED，**不当作空集** |

Event 生命周期：build_event → make_event_id → apply_lifecycle → sqlite_store rebuild（均 OK）。

## 5. 正式链路候选（Phase 4）

状态：**IMPLEMENTED → REGISTERED(registry) → offline RUNNING / live BLOCKED → FORMAL_DELIVERY 候选统计就绪**
（未切指针）。

| 指标 | xmpo | mndxy | 两源合计 |
|---|---|---|---|
| 真实场次数 | **1** | **2** | **3** |
| 古典音乐数 | **0** | **1**（克莱德曼，跨界） | **1** |
| VERIFIED 数 | 0 | 1 | **1** |
| 推荐数（CLASSICAL+VERIFIED） | 0 | 1 | **1** |
| 窗口内数 [12-16..01-15] | 1 | 2 | 3（窗内 CLASSICAL=1） |
| **窗内可正式推荐（INCLUDED）** | **0** | **0** | **0** |

**诚实说明（未完事项）**：
- **克莱德曼 12-23 是 CLASSICAL+VERIFIED+`is_recommendable`，但因跨界**（CROSSOVER_ARTISTS 含
  理查·克莱德曼）——M4-S3 冻结 `_evaluate_crossover`：艺人命中但 mndxy 无 program 证据 →
  **NEEDS_REVIEW**，**不会**自动 INCLUDED（需人工复核曲目才可放行）。这正体现了「不默认票务平台全古典」。
- **维也纳皇家交响 12-27** 为真实交响音乐会，但 title-only 冻结 classify=None（无作曲/曲目证据）
  → 保持 None/NEEDS_CHECK，不强标（与北京/西安 title-only 分类回归同类）。
- **xmpo 唯一未来场（俄罗斯的虹光）** Content 其实载有曲目（格林卡 歌剧《鲁斯兰与柳德米拉》序曲），
  但冻结 classify（program+performers+title）仍未判 CLASSICAL —— 真实缺口，诚实记录，不放宽。
- **live 两源均被反爬/边缘阻断**：offline 用真实快照完成验证；待反爬窗口恢复后可 real run 复核
  （与杭州同类间歇性反爬处理）。xmpo 未来还有更多场次（页后续）但当前仅 1 场已到未来。

## 6. 测试

- `tests/test_xmpo_adapter.py`：**9 passed**（解析/日期时规范化/仅未来单日/完整字段/古典分类诚实/
  0推荐/票态UNKNOWN/registry/runner端到端/403如实上报）。
- `tests/test_mndxy_adapter.py`：**8 passed**（信封复用/行布局/日期解析/完整字段/分类诚实不默认全古典/
  跨界候选不预压/票态UNKNOWN/registry/runner端到端）。
- 全量 pytest：**2078 passed / 3 skipped / 3 failed**（3 failed 为既有 `test_v18_*` GBK 子进程解码
  环境问题，非本次；skips 为 symlink 环境限制）。

## 7. 提交

- 按分城市提交：厦门提交含 `xmpo.py`/`mndxy.py`/`run_xmpo.py`/`run_mndxy.py`/
  `test_xmpo_adapter.py`/`test_mndxy_adapter.py`/`fixtures/xmpo/`/`fixtures/mndxy/`/
  `registry.py`（+xmpo/mndxy 能力）/本报告。
- Core 冻结文件零改动；正式指针未切（待 Owner）。
