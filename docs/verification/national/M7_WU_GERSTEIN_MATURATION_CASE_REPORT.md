# DP — Wu Promotion 真实项目成熟化案例验证报告（Kirill Gerstein）

日期：2026-12-08
对象：实网运行 `._m7_wu_national_real/wu_national_project_leads.db` 中的 **Kirill Gerstein** 项目
依据：真实运行数据 + 真实 `wupromotion.com` 文章（news_1436）

---

## 结论摘要

**部分验证**。项目线索真实形成、城市成熟度（广州/深圳）有可靠单一证据并能唯一确认场次、具体场次可进入既有 Event 流程、项目身份与 Event 身份保持分离；但发现 **1 个必要能力缺口**（上海停靠证据未解析）和一个**语义风险**（ANNOUNCED 可能误读为"文章未提及"）。详见 §6/§7。

---

## 1. 项目线索是否成功形成 ✅

Project SQLite 中 Gerstein 记录完整：
```
key          : wu:Kirill Gerstein@2026-09-16
group        : Kirill Gerstein
window_start : 2026-09-16  window_end: 2026-09-27
source_url   : http://wupromotion.com   (homepage slider 发现)
first_seen   : 2026-12-08T09:05:14+00:00 (本次真实运行写入)
city_maturity: 上海=ANNOUNCED  广州=STOP_CONFIRMED  深圳=STOP_CONFIRMED
```
- 身份来源依据：真实 homepage slider 窗口 "Kirill Gerstein China Tour"(09-16..27) + 真实文章 news_1436（`Pianist Kirill Gerstein is Going to Start His FIRST China Tour!`）。
- 项目窗口与来源赋值全部来自真实数据，未臆造。

## 2. 城市场次成熟是否有可靠证据 ✅（广州/深圳）

真实文章正文（news_1436）：
> "Gerstein will start his recital tour in **Tianjin on the 18th**, followed by **Xi’an on the 20th**, **Shanghai on the 22nd**, **Guangzhou on the 24th**, and he will close his first China tour on **the 26th in Shenzhen**."

- **广州（STOP_CONFIRMED）**：证据 = "Guangzhou on the 24th" + 星海音乐厅票链。`extract_stop_events` 唯一候选：**星海音乐厅 2026-09-24**，无第二个广州候选 → **唯一确认**，日期/场馆/城市依据可靠。
- **深圳（STOP_CONFIRMED）**：证据 = "…on the 26th in Shenzhen"。唯一候选 **2026-09-26，venue=None**（permissive 保留，正文未附深圳场馆名）→ **城市+日期唯一确认**，场馆缺位如实（NEEDS_CHECK），未伪造场馆。
- **无 AMBIGUOUS**：两城市各仅一个候选。

## 3. 具体场次能否进入既有 Event 流程 ✅

用**同一份真实文章**过既有 `build_events_from_article(..., cities=("上海","广州","深圳"))`（内存构建，不写库）：
```
event_id=583504b9e3b6cbad  广州  2026-09-24  星海音乐厅/音乐厅  NEEDS_CHECK
event_id=21f362d801d6d75d  深圳  2026-09-26  venue=None          NEEDS_CHECK
```
- 广州/深圳具体场次能通过既有流程形成 Event；`data_status=NEEDS_CHECK`（start_time 缺）是 Discovery 源的正确预期（非缺陷）。
- **未发生"项目已 STOP_CONFIRMED ⇒ 直接认定 Event 成熟"**：Event 仍按证据判定 NEEDS_CHECK，不因项目层成熟而自动成熟。

## 4. 项目身份与 Event 身份是否分离 ✅

- 项目键：`wu:Kirill Gerstein@2026-09-16`（group+window 派生）。
- Event ID：`583504b9...`/`21f362d8...`（source+city+date+venue+name 指纹，`make_event_id` 派生）。
- **两套身份完全不同、无混淆**；项目线索只存 project SQLite，Event 走 run_wu_promotion 链；无重复创建（每城市每证据一 Event）、无跨来源匹配。

## 5. 当前链路缺少的必要能力 ⚠️

**真实缺口（本轮不擅自扩大实施）：**

1. **上海停靠证据未被项目层/Event 层解析**。真实正文明确 "**Shanghai on the 22nd**"（上海 09-22 停靠），但：
   - `extract_stop_events` 对上海走 **strict**（要求 venue + anchored day 共现），正文此形态无上海英文场馆名 → 上海既无项目 STOP_CONFIRMED，也无上海 Event。
   - 正文票段的中文场馆 "凯迪拉克•上海音乐厅" 不在 `_SHANGHAI_VENUE_EN` 别名表，无法反向绑定 venue。
   - 结果：项目层上海标 **ANNOUNCED**，但**事实上文章已给出上海停靠** —— ANNOUNCED 在此反映"程序未解析出上海场次"，而非"文章未提及上海"。这是**解析能力缺口**，非来源证据缺失。
2. 由此带来**语义风险**：`ANNOUNCED`（未解析到停靠）与 `MISSING`/`无停靠`在现有项目层无清晰区分。任务 §三.4 的语义需代码改进才能严谨表达 —— 本轮仅记录。

## 6. 生命周期判断（基于真实案例）

- **CREATED**：✅ 成立 —— 本次真实运行首次发现 Gerstein 项目（first_seen=2026-12-08）。
- **UPDATED**：未观察到（单次运行；窗口/文章/城市在本次无变更）。
- **MATURED**：✅ 广州、深圳 —— 具体城市场次被真实单一证据唯一确认。
- **MISSING**：**不可判定** —— 上海"未解析"是解析缺口，不是证据缺失；Tianjin/Xi'an 在本项目只监测沪穗深，属范围外，不应判 MISSING。
- **AMBIGUOUS**：未出现 —— 无城市存在多候选。
- **关键红线（任务 §三.4）**：没有找到场次 ≠ MISSING；来源页滚动/下架不可认定项目消失。本次未发生误判。

## 7. 是否有必要进入下一步生命周期机制建设

**有必要，但作为独立小步、不是本轮的通用 Tracker**：
- 现状已能覆盖"发现线索 + 城市场次成熟 + 具体 Event 衔接 + 身份分离"，证明基础衔接成立。
- 下一步最小、有据的补强集中在**能力缺口**：
  1. 上海"City on the Nth"形态的解析（当前 strict 需 venue 致漏解析）—— 属 Adapter 解析增强。
  2. 项目层补充 `MISSING`/`UPDATED` 语义与 `MISSING ≠ 未提及` 的严谨区分，避免 ANNOUNCED 误读。
  3. （可选）项目层记录每城 STOP_CONFIRMED 所依托的文章/source_url，增强证据可追溯。
- 这些是**增量能力**，不是通用生命周期再造；本轮未改任何代码。

---

## 附：约束遵守
未开发通用 Tracker、未修改 Frozen Core / Event / SQLite / 推荐逻辑、未写正式 Event/M4 数据库、未跨来源合并、未补造日期/场馆/场次。发现缺口仅记录，未擅自扩大实施。
