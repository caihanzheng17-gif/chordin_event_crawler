# M7_TASK_E_GD_APPROVAL_SHENZHEN_CANDIDATE_CORRELATION — 深圳审批候选 × 第一方来源只读关联验证

- 日期：2026-12-03
- 前置：Task D（`sources/gd_whly_approval.py` + `run_gd_whly_approval.py` + 真实审批候选）
- 范围：**只读**关联验证 Task D 真实深圳审批候选 × 现有 SZYYT / SZSO / SZBO 第一方采集结果；**不重复抓审批、不重复开发 Adapter、不重复深圳全面盘点**
- 边界遵守：未改 Frozen Core / identity / dedup / 推荐 / 跨源匹配规则；未自动合并 Event / 未生成 Event；未改 Task C Tracker；未改 current_run.json / M4 正式目录 / 发布指针；未抓抓 113 页审批；未做深圳来源全量重盘点。

---

## 0. 结论速览

| 审批候选（记录） | 城市 | 演出日期 | 场馆 | 分类 |
|---|---|---|---|---|
| `320100120473` 李健巡回演唱会-深圳站 | 深圳 | 2027-01-01 | 深圳体育中心体育馆 | **NO_MATCH** |
| `440304120039` 法国 Fills Monkey 打击秀《We Will Drum You》-深圳站 | 深圳 | 2026-12-31 | 光明文化艺术中心 | **NO_MATCH** |
| `440106120201` Avec le Vent 与风同行 Cécile Corbel 深圳站 | 深圳 | 2026-12-19 | 蛇口风华大剧院 | **NO_MATCH** |
| `440303110009` 拉赫林的疯狂一日（第一场） | 深圳 | 2027-01-09 | 深圳音乐厅 | **FOUND_CONCRETE**（逐条↔场次见 AMBIGUOUS 备注） |
| `440303110009` 拉赫林的疯狂一日（第二场） | 深圳 | 2027-01-09 | 深圳音乐厅 | **FOUND_CONCRETE**（同上） |
| `440303110009` 拉赫林的疯狂一日（第三场） | 深圳 | 2027-01-09 | 深圳音乐厅 | **FOUND_CONCRETE**（同上） |
| `440304120051` BBC威尔士国家交响乐团新年音乐会 | 深圳 | 2027-01-01 | 深圳音乐厅 | **EARLY_LEAD**（真实发现缺口） |

深圳第一方来源：SZYYT=深圳音乐厅、SZSO=深圳交响乐团、SZBO=深圳滨海艺术中心。

---

## 1. 深圳审批候选盘点（Task D 真实数据）

来源 `._m7_gd_whly_fix/gd_whly_approval_candidates.ndjson`（Task D 真实运行产物，11 条全国；其中 **7 条 city=深圳**）。每条保留审批身份：approval_id / project_name / organizer / city / venue_address / local_show_date / approval_date / performer_count / decision_kind / source_url。

| approval_id | 项目名 | 举办单位 | 本地演出日期 | 审批日期 | 决定事项 | 演员数 | maybe_classical | 详情链接(post_id) |
|---|---|---|---|---|---|---|---|---|
| 320100120473 | “万物安生时”李健巡回演唱会-深圳站 | 南京声生动听文化传播有限公司 | 2027-01-01 | 2026-11-06 | 涉外/涉港澳台营业性演出 | 34（人） | false | post_4979544.html |
| 440304120039 | 法国Fills Monkey爆笑打击秀《We Will Drum You》-深圳站 | 深圳市戏乐汇文化科技有限公司 | 2026-12-31 | 2026-11-06 | 涉外/涉港澳台营业性演出 | 4（人） | false | post_4979509.html |
| 440106120201 | Avec le Vent 与风同行二十周年 Cécile Corbel 深圳站 | 广州煌尚文化传播有限公司 | 2026-12-19 | 2026-11-06 | 涉外/涉港澳台营业性演出 | 4（人） | false | post_4979511.html |
| 440303110009 | 拉赫林的疯狂一日（第一场） | 深圳交响乐团 | 2027-01-09 | 2026-11-06 | 涉外/涉港澳台营业性演出变更 | 128（人） | false | post_4979515.html |
| 440303110009 | 拉赫林的疯狂一日（第二场） | 深圳交响乐团 | 2027-01-09 | 2026-11-06 | 涉外/涉港澳台营业性演出变更 | 128（人） | false | post_4979518.html |
| 440303110009 | 拉赫林的疯狂一日（第三场） | 深圳交响乐团 | 2027-01-09 | 2026-11-06 | 涉外/涉港澳台营业性演出变更 | 128（人） | false | post_4979528.html |
| 440304120051 | BBC威尔士国家交响乐团新年音乐会 | 深圳音乐厅运营管理有限责任公司 | 2027-01-01 | 2026-11-06 | 涉外/涉港澳台营业性演出变更 | 127（人） | **true** | post_4979531.html |

**区分多记录（不只凭审批编号/名称合并）**：拉赫林 3 条共享 `approval_id=440303110009`、同日期同场馆同举办单位，但**是 3 条独立许可记录、3 个独立详情页**（post_4979515/4979518/4979528.html），对应 3 个不同场次（第一/二/三场）。**不得仅凭审批编号合并**（见 §4-2 数据质量）。

---

## 2. 与第一方来源的只读关联

关联数据源（现有采集产物）：
- 正式交付 `M4_S3_RUNS/20261201-201121-900717/m4_s3_recommendations.csv`（99 推荐行）
- 同 delivery `inputs/szyyt-*.ndjson`（31+29 原始观测）、`inputs/szso-*.ndjson`（14）、`inputs/szbo-*.ndjson`（10）

### 2.1 拉赫林的疯狂一日（3 条审批记录）— **FOUND_CONCRETE**

第一方**多字段强一致**（非仅名称相似）：

| 字段 | 审批记录 | 第一方（SZYYT） | 第一方（SZSO） |
|---|---|---|---|
| 城市 | 深圳 | 深圳 | 深圳 |
| 演出日期 | 2027-01-09 | 2027-01-09 | 2027-01-09 |
| 场馆 | 深圳音乐厅（福田区福中一路2016号） | 深圳音乐厅 | 深圳音乐厅 |
| 举办单位/来源 | 深圳交响乐团（SZSO） | —（SZYYT 为场馆运营） | SZSO |
| 项目/演出名 | 拉赫林的疯狂一日（第一/二/三场） | 拉赫林的疯狂一日 I / II / III | 拉赫林的疯狂一日 ×3 |
| 场次 | 3 条许可记录 | 3 场（11:00/16:00/20:30） | 3 场（11:00/16:00/20:30） |
| 数据状态 | — | VERIFIED / CLASSICAL | VERIFIED / CLASSICAL |

SZYYT 3 场：`show_100001026229427`（11:00）/ `show_100001027669173`（16:00）/ `show_100001029737768`（20:30）
SZSO 3 场：`http://www.sso.org.cn/infodetail.action?id=8a7d559d9eedeea001a08a7f7ad800fb&pid=305`（11:00/16:00/20:30 三行同 id）

**判定**：城市 + 日期 + 场馆 + 举办单位(ZSso) + 演奏者(拉赫林) + **3 场次结构完全平行**，多字段闭合 → **FOUND_CONCRETE**。
**AMBIGUOUS 备注**：审批记录无「时刻」字段，3 条记录同日期同场馆，**无法逐条确定 11:00/16:00/20:30 对应哪条许可记录**；仅能在「项目→3 具体场次」聚合层面对应。按 Task 分类，逐条映射属 **AMBIGUOUS**（同一项目 3 许可记录 ↔ 3 场次，不能确定一一对应）。

### 2.2 BBC威尔士国家交响乐团新年音乐会 — **EARLY_LEAD**（真实发现缺口）

- 审批：`440304120051`，2027-01-01，深圳音乐厅，举办单位=深圳音乐厅运营（SZYTT 运营方），maybe_classical=true。
- 第一方核对（全量扫描交付 99 行 + 全部 inputs）：
  - **无任何** szyyt / szso / szbo 记录含「威尔士/BBC」或 2027-01-01 深圳音乐厅场次。
  - szyyt 在 BBC 附近的跨年窗口：12-27 意大利爱乐 / 12-28 圣彼得堡爱乐 → **直接跳到 01-09 拉赫林**，**01-01 为空缺**。
  - 全交付仅两条 2027-01-01 = SHOAC 上海东方艺术中心（成都爱乐合唱团，上海，不同）。
  - 唯一的「BBC」命中 = meet-in-shanghai「英国BBC交响乐团2026上海音乐会」（上海东方艺术中心，**非威尔士、非深圳**）。
- 无第一方浑名/别名变体可对应 BBC威尔士。
- **判定**：审批已许可（2026-11-06），但第一方来源当前数据**尚未发现该具体场次** → **EARLY_LEAD**。这是「审批已出现、第一方未发现具体场次」的**真实关联缺口**（§4-1）。

### 2.3 李健演唱会 / Fills Monkey 打击秀 / Cécile Corbel — **NO_MATCH**

| 记录 | 场馆 | 第一方核对 | 判定 |
|---|---|---|---|
| 李健 `320100120473` | 深圳体育中心体育馆 | szyyt/szso/szbo 均无（非古典/非音乐厅/无同名场） | **NO_MATCH** |
| Fills Monkey `440304120039` | 光明文化艺术中心 | szyyt/szso/szbo 均无同名场；光明文化艺术中心非第一方覆盖点 | **NO_MATCH** |
| Cécile Corbel `440106120201` | 蛇口风华大剧院 | szyyt 12-19 20:00 有「万里长城永不倒·香港影视金曲大型交响音乐会」@深圳音乐厅，**场馆不同、项目不同**，非同一场 | **NO_MATCH** |

3 条均 `maybe_classical=false`（流行/打击/民谣），本就在古典推荐范围外；第一方古典源无对应属预期，**不强行匹配**。

---

## 3. 分类汇总（7 条）

| 分类 | 条数 | 记录 |
|---|---|---|
| FOUND_CONCRETE | 3 | 拉赫林（第一/二/三场）※ 逐条↔场次为 AMBIGUOUS 聚合对应 |
| EARLY_LEAD | 1 | BBC威尔士新年音乐会 |
| NO_MATCH | 3 | 李健 / Fills Monkey / Cécile Corbel |
| POSSIBLE_MATCH | 0 | （无「关键身份信息不足但可能关联」残留） |
| AMBIGUOUS | （拉赫林 3↔3 逐条映射归属本类）— 见 §4-2 |

---

## 4. 已发现的关联缺口与数据质量问题（仅报有证据的）

### 4-1 BBC威尔士 = 真实发现缺口（审批已出现，第一方未发现具体场次）
- 证据：审批 `440304120051`（2026-11-06 许可）已在，但 szyyt 当前采集（覆盖到 2027-07 乐季）在 2027-01-01 深圳音乐厅**没有任何场次**；szyyt 01-09 拉赫林已列表说明抓取已覆盖 2027-01，BBC 威尔士要么尚未在 szyyt 官网上线、要么抓取时未出现。
- **建议**：一次**受控的新 szyyt discovery 复验**（2027-01-01 窗口）确认是否已上线 — 属代码/网络验证事项，**超出本任务只读范围，报告中提出待总控决定**，不自行运行全量来源 Runtime。

### 4-2 拉赫林 3 记录 ↔ 3 场次：审批记录无法逐条映射（AMBIGUOUS）
- 3 条记录共享 `approval_id=440303110009`、同日期、同场馆、同组织者，仅项目名后缀（第一/二/三场）与详情 URL 不同；审批页「本地演出日期」为**日期级**（2027-01-09），**无时刻**。
- 后果：若按审批记录计数 → 1 项目计 3 条又对应 3 场次，但**单条记录无法归一到具体时刻**；按审批编号计数会把 1 场项目错当「1 条许可」。
- **修复导向**：稳定实体键用**详情页 post_id**（4979515/4979518/4979528），而非 approval_id。

### 4-3 审批日期 vs 实际演出日期需持续分离
- 同一批 2026-11-06 `approval_date` 覆盖 11 月下旬~2027-01 全谱（李健 01-01 / Fills 12-31 / Corbel 12-19 / 拉赫林 01-09 / BBC 01-01）。
- 字段已正确分离（`approval_date` 与 `local_show_date` 是 Task D 两个独立字段），**不把审批日期当演出日期**。
- 注意：`approval_date=2026-11-06` 且多为「变更」类（拉赫林×3、BBC 均为「涉外演出变更」）→ 立项/变更时间 ≠ 演出时间。

### 4-4 maybe_classical 提示需防误用
- `maybe_classical` 为 Keyword 提示非权威；BBC 因含「交响」「新年音乐会」=true，拉赫林含「李…」否（项目名未含乐团关键词）→ **不据此决定匹配**。本关联未用 maybe_classical 作匹配依据，仅作 triage 提示。

---

## 5. 审批记录稳定身份 + Tracker 接入建议（仅设计，不实施）

基于 Task C（Source Lifecycle Tracker）现有机制给出最小方案；**不进行 Tracker 接线**。

### 5-1 稳定实体键
- **不能只用 `approval_id`**（拉赫林 3 条共享证号 → 会错误合并/计数）。
- 建议：**详情页 post_id（`source_url` 的 `post_<id>.html`）为稳定唯一键**，与审批记录一一对应、跨探测稳定，类似其它源的 `source:event_id`。杜绝「同证号多场次」误合并。
- 如需项目级聚合，另建 `(approval_id, project_name_normalized, local_show_date)` 辅助视图，但**不用做实体主键**。

### 5-2 审批候选与具体 Event 的只读关联
- 关联槽位 = `(city, local_show_date, venue)` + 项目名归一 + organizer/source，复用现有 cross_source 候选旁路（**只读、不合并**）。
- 审批记录是 **early-lead 层**：`datetime`（时刻）恒缺 → 若接入 Tracker，`is_concrete_session` 闸门（需 city+date+venue+**concrete start_time**）会判其为**恒 early_lead**，**天然不投影为 Event、不进推荐** — 这正是「避免审批记录被错误投影为 Event」的既有闸门。
- 拉赫林式「审批 lead → 第一方 concrete Event」的关联：在 first-party 出现同 (city,date,venue,organizer) 具体场次时，可令审批 lead 由 POSSIBLE 关联收敛到 FOUND_CONCRETE（人工/下游确认，不自动合并）。

### 5-3 更新 / 重复公告 / 撤销的追踪
- **更新**：`decision_kind`（许可 vs 变更）、`organizer`、`venue_address`、`local_show_date` 变化 → 复用 Tracker `UPDATED` + field_changes。
- **重复公告**：按 post_id 去重（同 post 重发不重复建实体）；不同 post 若同证号同项目 → 保持为**独立实体**（不因 approval_id 相同而 merge），由关联层标注。
- **撤销/作废**：Task 未提供「撤销」结构化字段；只能以「该 post 不再出现在审批目录」判 **MISSING**（生命周期 MISSING，**不投影 CANCELLED**，与 Task C 一致）。

### 5-4 审批日期 vs 计划演出日期 vs 实际演出日期
- 三态分离并分字段：`approval_date`（许可/变更日期）、`local_show_date`（审批页登记的本地演出日期，**计划性**）、`actual_event_date`（以第一方 concrete Event 的 `event_date` 为准）。
- **不把 approval_date 当 event_date**；`local_show_date` 仅作关联线索，实际放映日期以 first-party concrete Event 为准，审批不覆盖。

### 5-5 与 Task C 关系
- 本方案仅设计建议；Tracker 接线（probe 函数、config 条目、实体键落库）属 **Task C-Fix（Qwen 负责）** 范畴，本任务**不实施**。

---

## 6. 来源链接与证据

| 审批记录 | 审批来源链接（whly.gd.gov.cn detail） |
|---|---|
| 李健 | https://whly.gd.gov.cn/audit_newspjggg/content/post_4979544.html |
| Fills Monkey | https://whly.gd.gov.cn/audit_newspjggg/content/post_4979509.html |
| Cécile Corbel | https://whly.gd.gov.cn/audit_newspjggg/content/post_4979511.html |
| 拉赫林一/二/三场 | post_4979515.html / post_4979518.html / post_4979528.html |
| BBC威尔士 | https://whly.gd.gov.cn/audit_newspjggg/content/post_4979531.html |

| 第一方来源 | 拉赫林具体场次链接 |
|---|---|
| SZYYT I/II/III | show_100001026229427 / show_100001027669173 / show_100001029737768 |
| SZSO 三场 | sso.org.cn infodetail id=8a7d559d9eedeea001a08a7f7ad800fb（11:00/16:00/20:30） |
| SZYYT 跨年窗口（无BBC） | 12-27 意大利爱乐 / 12-28 圣彼得堡爱乐 / 01-09 拉赫林 |
| SZBO（无相关） | 维也纳系新年音乐会@深圳滨海艺术中心（0关联） |
| 全交付 2027-01-01 | 仅 SHOAC 上海花样年华（0 关联） |

原始审批候选：`._m7_gd_whly_fix/gd_whly_approval_candidates.ndjson`（Task D 真实产物）
第一方采集：`M4_S3_RUNS/20261201-201121-900717/m4_s3_recommendations.csv` + `inputs/szyyt-*.ndjson` + `inputs/szso-*.ndjson` + `inputs/szbo-*.ndjson`

---

## 7. 工程边界遵守确认

- ✅ 只读检查现有来源数据/运行产物，未改任何文件（本任务仅产出一份报告 MD，未改代码）。
- ✅ 未改 Frozen Core / identity / dedup / 推荐规则 / 跨源匹配规则。
- ✅ 未自动合并 Event / 未生成 Event。
- ✅ 未改 Task C Tracker。
- ✅ 未改 current_run.json / M4 正式目录 / 发布指针。
- ✅ 未重复抓取 113 页审批；未重新开发 Task D Adapter；未重复深圳来源全面盘点。
- ✅ 需代码/网络验证的事项（BBC威尔士 szyyt 是否已上线）仅在报告 §4-1 提出，未自行扩大任务范围。

---

**本任务完成即暂停；等待总控验收。**
