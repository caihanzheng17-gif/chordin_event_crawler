# HK-LCSD — 康文署官方音乐节目发现来源实施报告

- **日期**：2026-12-10
- **任务**：实现香港康乐及文化事务署（LCSD，康文署）官方音乐节目**发现（Discovery）**来源
- **基线（正式指针）**：`20261210-133949-437623`（R4 香港艺术节正式版）
- **交付物**：`HK_LCSD_IMPLEMENTATION_REPORT.md`、`chordins_core/sources/lcsd.py`、`scripts/run_lcsd.py`、`chordins_core/fixtures/lcsd/`、`tests/test_lcsd_adapter.py`
- **性质**：**低成本发现层**——"先发现后完善"，非大型采集工程

---

## 1. 范围与定位

LCSD 是香港政府康文署官方来源，其音乐节目入口为公开 XML 索引
`section_highlight.xml`（**非全量节目清单**）+ SSR 详情页 `programs_{page_id}.html`。

按 R3 判定，本轮将其实现为**发现层**：

- **Discovery / Leads**：从 XML 提取节目**线索**（标题 + 日期范围 + 详情页路径），
  汇入 `leads.jsonl` 作为**审计证据**——**不代表**具体场次，**不投影**为可推荐行，
  非新数据库 / 生命周期系统。
- **Confirmed / Events**：仅当详情页给出**具体日期 + 时刻 + 可正向验证的香港场馆**，
  才转为 **1 Event = 1 场次**（真正入选推荐链路）。

未把无法确认的节目线索强行转成 Event，也未据此补齐整个 LCSD 网站。

---

## 2. 复用与最小新增

**完全没有改动 Frozen Core / 推荐逻辑 / Event schema**，全部复用既有正式实现：

| 复用组件 | 说明 |
|---|---|
| `build_event` / `classify` | 冻结分类器（简体关键词规则）照常用    |
| `validate` / `make_event_id` | 不变    |
| `recommend.is_recommendable` | 需 VERIFIED + CLASSICAL，不变    |
| `CITY_TZ["香港"]="Asia/Hong_Kong"` | R2 已由 owner 授权的香港时区，本轮未新增    |
| `audit_log` / `sqlite_store.rebuild` | 标准 NDJSON / SQLite 链    |
| HK Phil `run_*.py` 结构 | `run_lcsd.py` 复用其 runner 骨架    |

**新增仅为最小必要**：`lcsd.py` adapter、`run_lcsd.py` runner、6 个 fixture 详情页 +
XML、15 个针对性测试。

---

## 3. 数据结构与时间语义（关键发现）

R3 曾误判详情页时间格式；本轮用**原始 HTML** 精确核验后修正：

- 页面时间为**香港墙钟（直接读取，无 UTC 偏移）**，例如：
  `11.12.2026 (五) 19:30` = 2026-12-11 19:30。
- 与 HKAF（StartTime 为真实 UTC，需 +8h）**不同**——LCSD **不需时区平移**。
- 日期格式 `DD.MM.YYYY` / `DD.MM.YY`（**日.月.年**），已用 XML `start_date`
  交叉核对证实（题目 2031：XML 2026-12-11 == 详情 11.12.26）。

**场馆门控**：LCSD 是香港政府来源，身份即香港，但 `venue/venue_name` 在 XML 中为空，
需从详情页提取。仍对场馆文本做**正向香港信号匹配**（扩展的信号集：
香港 / 元朗 / 大埔 / 荃灣 / 沙田 / 屯門 / 西貢 / 大嶼山 / 觀塘 / 深水埗 / 大會堂 /
文娛中心 / 文化中心 / 演講廳 / 演奏廳 / 黑盒 / 大館 / 西九 等），
非香港场馆会被剔除。

---

## 4. 真实数据

真实联网采集（`--real`，非 fixture）：

- **run_id**：`27308bc38a1d49719e633dd5c5a3ef9f`
- **NDJSON**：`.hk_lcsd_candidate/audit/lcsd-27308bc38a1d49719e633dd5c5a3ef9f.ndjson`
- **LEADS_DISCOVERED**：**6**（`leads.jsonl`，发现证据）
- **EVENTS_RECORDED**：**14**（确认的具体 HK 场次）
- **REBUILD**：OK，observations=14，events_projected=14

### 4.1 发现的线索（leads，非事件）

| 节目 | 日期范围 | 分类 |
|---|---|---|
| 歌劇：普契尼《波希米亞生涯》 | 2026-12-11~13 | music |
| 香港愛樂民樂團「民樂新氣象」音樂會 | 2026-12-12 | music |
| 香港聖樂團七十周年：《聖誕感恩頌》 | 2026-12-13 | music |
| 朱仟青《如何建造______》、吳希維《致：》 | 2026-12-18~20 | dance |
| 無伴奏合唱示範講座系列：《聲 · 味俱全》 | 2027-01-13~27 | music |
| 泛亞交響樂團：《黃河 · 梁祝》音樂會 | 2027-01-16~17 | music |

### 4.2 确认的事件（14）

| 节目 | 场次 | 分类 |
|---|---|---|
| 朱仟青 / 吳希維　系列 | 4 | None |
| 普契尼《波希米亞生涯》 | 3 | None |
| **無伴奏合唱示範講座系列** | **3** | **CLASSICAL** |
| 泛亞交響樂團《黃河 · 梁祝》 | 2 | None |
| 香港愛樂民樂團 | 1 | None |
| 香港聖樂團 | 1 | None |

**场馆分布（全为正香港信号，无误标）**：
大埔文娛中心黑盒劇場(4) / 香港大會堂音樂廳(3) / 香港太空館演講廳(3) /
荃灣大會堂演奏廳(2) / 元朗劇院(1) / 香港文化中心音樂廳(1)。

---

## 5. 分类诚实性

冻结分类器作用在真实繁/简标题上，**中乐 / 舞蹈 / 歌剧 / 交响乐团 均未被强制 CLASSICAL**：

- `無伴奏合唱示範講座`（含"合唱" → 命中）→ **CLASSICAL**
- `普契尼歌劇`、`泛亞交響樂團`、`香港愛樂民樂團`（中乐）、`朱仟青`（舞蹈）、
  `香港聖樂團` → **None**（不会因是香港古典来源就贴 CLASSICAL 标签）

判定：**3 CLASSICAL / 11 None**，data_status 相应为 **3 VERIFIED / 11 NEEDS_CHECK**。

---

## 6. 票务诚实性

详情页展示了 HK$ 票价（如 `$720, $520, $380, $280`）与"立即購買"（URBTIX 跳转），
但**这些不是售票证据** → `ticket_status` 恒为 **UNKNOWN**（14/14），
未凭空推断 on-sale，价格文本保留在 `ticket_price`。

---

## 7. 候选 M4（隔离，未发布）

以正式基线 `20261210-133949-437623`（18 源）为输入，追加 lcsd NDJSON，
`today=2026-12-10`（固定同口径）构建隔离候选：

| 指标 | 基线 | 候选 | 净变化 |
|---|---:|---:|---:|
| observations | 901 | **915** | +14 |
| recommendable_rows | 215 | **218** | **+3** |
| INCLUDED | 71 | **71** | +0 |
| OUTSIDE_WINDOW | 144 | **147** | +3 |
| on_sale | 30 | **30** | +0 |
| cross_source_fid_groups | 8 | **8** | +0 |

- **rebuild：PASS**；**run_id_conflicts：{} 空**
- **cross_source_fid_groups=8（与基线一致）** → lcsd 未参与任何跨源自动合并
- 候选 manifest：`.hk_lcsd_candidate/m4/m4_s3_manifest.json`；CSV：`.hk_lcsd_candidate/m4/m4_s3_recommendations.csv`

lcsd 贡献 **3 条 recommendable**（全为 CLASSICAL / VERIFIED / UNKNOWN）：
無伴奏合唱示範講座 2027-01-13 / 01-20 / 01-27，**city=香港**，**venue=香港太空館演講廳**。

### 7.1 六城零回归（同 today）

| 城市 | 旧 | 新 | 结果 |
|---|--:|--:|---|
| 北京 | 20 | 20 | ✅ |
| 上海 | 14 | 14 | ✅ |
| 深圳 | 14 | 14 | ✅ |
| 广州 | 13 | 13 | ✅ |
| 天津 | 5 | 5 | ✅ |
| 香港（HK Phil） | 5 | 5 | ✅ |

非 lcsd recommendable：**旧 == 新 = True**，且 **旧 ⊆ 新 = True**
（lcsd 未移除 / 未修改任何既有推荐行，严格零回归）。

---

## 8. 正确性数据核对（14 事件）

| 项 | 结果 |
|---|---|
| source | 全 lcsd ✅ |
| city | 全香港 ✅ |
| source_url | 全含 `lcsd.gov.hk`（官方详情页）✅ |
| 场馆 | 14 全为正香港信号，非香港误标 0 ✅ |
| ticket_status | 全 UNKNOWN（14）——不凭空推断售票 ✅ |
| music_scope | CLASSICAL 3 / None 11（非强制）✅ |
| 时间语义 | 香港墙钟直接读取，无时区平移（与 HKAF 的 UTC 不同）✅ |

---

## 9. 测试

新增 `tests/test_lcsd_adapter.py` **15** 个针对性测试，覆盖任务要求的 12 项：

1. XML 解析（page_id/标题/日期/详情路径/item_status）✅
2. 历史（ended+已过）vs 未来过滤（6 活线索保留，7 手册下载剔除）✅
3. 详情页日期解析 `DD.MM.YYYY` / `DD.MM.YY` → ISO ✅
4. 时间解析（墙钟 HH:MM，香港，无时区平移）✅
5. 场馆提取 + 非香港场馆排除 ✅
6. 多场次拆分（2031→3 场，2011→4 场）✅
7. 仅有线索无具体场次 → **不生成 Event** ✅
8. 分类边界（CLASSICAL / None / NEEDS_CHECK）✅
9. source_url 完整性（官方详情页）✅
10. ticket_status 有票价仍恒 UNKNOWN，不升级 ✅
11. 离线 runner 冒烟 + `leads.jsonl` 发现证据 ✅
12. HK Phil + HKAF 测试回归 ✅

**汇总：49 passed**（lcsd 15 + hkaf 17 + hkphil 17，全绿）。

---

## 10. 边界与声明

本轮授权范围内，**未执行**：

- ❌ 正式 M4 发布 / 切换 `current_run`（当前仍指 `20261210-133949-437623`）
- ❌ 修改正式运行数据（`M4_S3_RUNS/20261210-133949-437623/`、`M4_S3_CURRENT/` 未动）
- ❌ 修改 Frozen Core / 推荐逻辑 / Event schema
- ❌ 修改 HK Phil / HKAF 既有实现
- ❌ 跨源自动合并（cross_source=8 与基线一致，无新增）
- ❌ Git commit / push
- ❌ 更新 Notion
- ❌ 清理历史证据或候选目录（R2/R4 归档完整保留）

**性质声明**：这是一个低成本发现层——只把"可确认的 HK 具体场次"转成 Event，
把其余节目线索留在 `leads.jsonl` 供后续成熟度完善；一旦节目详情给出明确日期时刻场馆，
接口 `build_confirmed_from_fetcher` 自会将其纳入。未做大而全的 LCSD 全站采集。

---

## 11. 候选路径清单

```
chordins_core/sources/lcsd.py                      # Adapter（新增）
scripts/run_lcsd.py                                # Runtime（新增）
chordins_core/fixtures/lcsd/section_highlight.xml  # 真实 XML（722 项）
chordins_core/fixtures/lcsd/detail_{2031,2034,2021,2011,2029,2035}.html
tests/test_lcsd_adapter.py                         # 15 项测试（新增）
.hk_lcsd_candidate/audit/lcsd-27308bc3….ndjson      # 真实采集
.hk_lcsd_candidate/audit/leads.jsonl                # 发现证据（6 线索）
.hk_lcsd_candidate/m4/m4_s3_manifest.json           # 隔离候选 M4（rebuild PASS）
.hk_lcsd_candidate/regression.txt                   # 六城回归核对
HK_LCSD_IMPLEMENTATION_REPORT.md                    # 本报告
```

**候选结论**：LCSD 作为低成本香港官方发现层已就绪——真实 14 场（3 CLASSICAL），
隔离候选 M4 零回归、无跨源合并。**未发布**，等待授权后再转正式。
