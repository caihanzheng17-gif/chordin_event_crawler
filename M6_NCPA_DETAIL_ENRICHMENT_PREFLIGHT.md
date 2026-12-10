# M6 — NCPA 详情页信息补充可行性预检（只读）

- 日期：2026-11-23
- 基线：当前正式交付 `20261123-225315-700822`（NCPA 29 条 recommendable / 29 source_url / program 0·performers 0·ticket UNKNOWN）。
- 性质：**只读预检**。未改任何文件；未运行正式采集/发布；未调用 wticket；未改 Event Schema/Frozen Core/推荐逻辑/Renderer；未绕过访问限制；未为补充字段编造信息。共发起少量只读 GET（29 条 HEAD + 8 条 GET 抽样 + 若干 URL 探针），均为确认详情页可达性所需。
- **结论：NOT_READY**（详见文末）。

---

## 1. 抽查数量与结果

| 项 | 结果 |
|---|---|
| 交付 NCPA source_url（distinct） | 29 |
| 逐条 HTTP 状态（HEAD 29/29） | **全部 404 Not Found** |
| GET 抽样（8 条，覆盖不同节目） | 8/8 HTTP 404 |
| NCPA 主页 `www.chncpa.org/` | 200（可访问），但 HTML 中 **0 个 `/ycxm/` 项目详情链接** |
| 广告 listing `/ycgp_220/`（adapter 的 `discover_projects` 入口） | 200 但 **0 个 `[title](ycxm)` detail-row 匹配**（`LISTING_ROW_RE` 命中 0） |
| 日历 API 当月 payload（90 行，12 keys） | **无 program / performers / 曲目 字段**，仅 title/date/hall/productid/time/图片 |
| 候选真实详情 URL（product 10002930 的多形式） | 全部 404（`ycxm/<pid>.html`、`ycxm/<YYYYMM>/t<date>_<pid>.html`、图片目录形式等） |

**一手结论**：当前交付里的 29 条 NCPA `source_url` **全部为失效链接（404）**；且 NCPA 当前站点结构（主页/listing/日历 API 均核查）**未暴露任何可用的 `/ycxm/` 项目详情页 URL**。详情页路径在现网不可达。

## 2. program、performers 的实际可获取比例

- **0 / 29**（基于当前交付的 `source_url` 与现有站点路径）。
- 原因分层（区分真实缺失/页面未提供/暂时无法访问）：
  - **暂时无法访问（占主因）**：29 条 `source_url` 全部 404；无一条可锚定详情页 → 无法从详情页取曲目。
  - **真实缺失（无页面靠得住也取不到的部分）**：日历 API 本身无 program/performers 字段；listing 页无 detail 行。即使有详情页，也需其 HTML 含「曲目」文本才可补充。
  - **performer 结构性限制**：现有 parser 将 performers 视为「嵌入 program 文本」、`raw_performer_text=None` → 即便详情页可用，单独 `performers` 字段仍不产出（需从曲目正文再拆），属额外解析工作。

## 3. 现有 parser 可复用程度

- **可复用（条件性）**：`parse_detail_to_raw_candidates` + `split_sessions` 已具备「详情页 → 会话体 → `raw_program_text`」能力，`build_event` 会把 `raw_program_text → program`（`build_event.py:57`）。
- **但输入不可达**：该路径需要**可访问的详情页内容**；现网无可用详情 URL，故 parser 有「接收器」无「源」。`fetch_project_page` 是需注入 `fetch_fn` 的 seam（非自动网络路径）。
- 结论：**解析代码可复用，但当前无法喂给它真实详情页输入**；复用不等于可用。

## 4. 最小实施范围（假设要实施）

1. **打通详情 URL 解析**：新增「从 product_id/日期 解析出真实可访问详情页 URL」机制（现站点结构不支持，需先确认站点是否提供项目页——探针显示当前不提供）。
2. **真实 fetch_fn**：为 `fetch_project_page` 提供真实 HTTP（空壳的 `urlopen` GET，不调 wticket）。
3. **字段回填**：把 `parse_detail_to_raw_candidates` 产出的 `raw_program_text/raw_performer_text` 经 `build_event` 合并回日历事件（program 可回填；performers 需额外从正文拆分，或保留 None）。
4. **重校验 + 重发布**：新采集走 isolation 验证 → 正式发布 → 验收。

**前置阻断**：第 1 步「可用详情 URL」现无任何实证来源（主页/listing/日历 API 均无）→ 最小实施范围目前无法落地。

## 5. 是否值得实施

**当前不值得（/暂不可行）。**
- 核心链路「取详情页 → 补曲目」在现网**输入端已断**：29 条 `source_url` 全 404，站点未暴露可用详情 URL。
- 实施前必须先解决「如何拿到可用详情 URL」——这属于未知的新发现机制，且探针显示当前站点没有现成出口；在未实证可用详情源前，投入详情 enrichment 属「先射后画靶」。

## 6. 主要风险与明确限制

- **URL 失效/站点结构变动（已发生）**：`source_url` 为日历 parser 合成的 `/ycxm/<YYYYMM>/t<date>_<pid>.html`，现全部 404；`/ycgp_220/` listing 不再返回 detail 行——与 adapter 注释（2026-09 可解析详情页）相比，**站点结构已变化**。
- **交付 source_url 为死链（次生数据质量项）**：当前 29 条 NCPA `source_url` 用户点按即 404，本身是交付质量问题（本预检只记录，不做修复）。
- **performers 无法独立获取**：即便详情页可用，`performers` 也需从曲目正文额外拆分，parser 现不产出。
- **不绕过限制**：wticket（票务/票价）仍 robots/繁忙受限，不在本预检范围；未调 wticket。
- **杜绝以少数成功推断全部**：本预检 29/29 均 404，无「成功样本」，故不存在以偏概全。

---

## 结论

**NOT_READY。**

- 当前交付的 NCPA 详情补充无法实施：29 条 `source_url` 全部 404，且 NCPA 现网（主页/listing/日历 API）**无可用项目详情页 URL**，program/performers 的实际可获取比例为 **0/29**。
- 现有 parser 有接收能力但输入不可达；实施详情 enrichment 前必须先在现网**实证拿到可用详情 URL 及其中含「曲目」文本**，否则任何补充都是无源之水。
- 建议：暂缓 NCPA 详情页信息补充；**如需改善北京可执行性，优先另谋有程序来源证据的途径**（如实证可解析 program 的新来源），并在确认站点恢复项目页后重做本预检。与此同时，交付中 29 条死链 `source_url` 应记为一处数据质量关注项（本预检不实施修复）。

已完成并停止，等待独立审查。
