# M7 CPO 未发布 Runtime 14 条候选定位与逐条复核报告

- 阶段：第二阶段（定位核对 + 逐条复核）
- 日期：2026-12-02
- 范围：`C:\Users\98593\Documents\Chordins\chordin_event_crawler\`（严格只读）
- 结论：**14 条全部确认存在、真实、具体、未来场次；其中 12 条有明确古典证据，2 条（05-25 / 06-05）无结构化古典证据 → music_scope=None。所有 14 条均因「来源信息缺失」保持 NEEDS_CHECK（季节页无逐场钟点 + 无逐场 `art_1701` 页），当前无一可升级 VERIFIED，无一应直接推荐。**
- 本报告未经任何正式交付链路改动；未发布、未重建候选、未改动 Frozen Core/classifier/recommendation_filter/current_run.json。

---

## Phase 1 定位结果（定位核对）

| 项 | 值 |
|---|---|
| 独立验证目录 | `C:\Users\98593\Documents\Chordins\chordin_event_crawler\._m7_cpo_verify\` |
| 真实 NDJSON | `.\._m7_cpo_verify\real-audit\cpo-7c5d8ef19608441c8084d04f10e8678f.ndjson` |
| RUN_ID（真实） | `7c5d8ef19608441c8084d04f10e8678f`（header/footer，run_started_at=2026-12-01T12:23:29+08:00） |
| 离线 NDJSON | `.\._m7_cpo_verify\offline-audit\cpo-fb7d515f03064f06944c78bbdd56ea2a.ndjson`（RUN_ID `fb7d515f…`） |
| 事件条数 | **14 条**（NDJSON 结构 = 1 header + 14 event 行 + 1 run_meta footer） |
| run_meta | `events_emitted:14, outcome:ok_with_output, page_errors:0` |
| 日期范围 | 2026-12-12 → 2027-06-26 |
| 城市 | 全部 北京 |
| data_status | 全部 NEEDS_CHECK |
| music_scope | 12 条 CLASSICAL；2 条 None（05-25「中国爱乐乐团成立 27 周年」、06-05「古典正青春」） |
| source_url | 全部同一季页 `http://www.cpolive.com/art/2026/9/18/art_1694_49322.html` |

**与 `M7_CPO_BEIJING_SOURCE_INCREMENTAL.md` 一致性核对：**
- 报告记录「真实采集 14 未来北京场 / 0 错 / REBUILD observations=14 events_projected=14」→ 与本次实测 header/footer 完全一致。
- 报告记录的 14 场日期集合（12-12、12-20、01-17、02-28、03-07、03-13、04-11、05-08、05-16、05-21、05-25、06-05、06-11、06-26）与 NDJSON 逐条一致。
- offline 与 real 两 run 的 14 条 event_id 集合逐条完全一致，无漂移。
- 报告记录的 01-17 event_id `c065d7ad7e8fb4dd` 与 NDJSON 一致。
- 报告记录的 12-12 NCPA 同场 `b5a34b034fae42de`、12-20 NCPA 同场 `66152bbcc767067c`（VERIFIED，NCPA 已覆盖）→ 本阶段为交叉佐证，未在正式交付中改动。

**live 现场复核（2026-12-02，低频单次 GET）**：官方季页 `art_1694_49322.html` 当前可访问（len 31797，与 12-01 capture 字节一致），经现有 `parse_season_schedule` 解析出 19 卡；其中 12-12→06-26 的 14 场与 NDJSON 完全对应，5 场过去场次（09-19/10-18/10-25/11-08/11-22）被过去门正确滤除。

---

## Phase 2 逐条复核表

表头固定。每条缩写：原始 status = data_status / music_scope。V=venue（场馆定位）、D=event_date、H=hall、P=program、T=start_time、C=conductor、S=soloists、Pr=price、TS=ticket_status。

**官方证据 URL** 列统一说明：所有 14 条唯一官方证据页均为 2026-27 音乐季日程文章（`http://www.cpolive.com/art/2026/9/18/art_1694_49322.html`，live 可访问，2026-12-02 复核）。该页含每场的日期/场馆/标题/指挥/独奏/曲目卡，但**无逐场钟点、无票价、无票态**；逐场 `art_1701` 页当前不存在（旧季 399-417 之后 418-420 实测 HTTP 错误，报告亦载明「逐场页发布后升级」）。

| event_id | title | date / venue | original_status(原始 data_status/music_scope) | music evidence | missing fields | NEEDS_CHECK reason | official evidence(URL) | conclusion(可补全/保持 NEEDS_CHECK/不应推荐) |
|---|---|---|---|---|---|---|---|---|
| 36e1ecfac9d0555a | 征途的变幻 | 2026-12-12 / 国家大剧院(音乐厅) | NEEDS_CHECK / CLASSICAL | 强。program=圣-桑 F 大调第五钢琴协奏曲 Op.103；德彪西《三首夜曲》/《大海》；独奏让-伊夫·蒂博戴(钢琴) | H 有；P 有；C 有；S 有；**T=None；Pr=None；TS=UNKNOWN；performers=None** | 结构完整但 season 卡无钟点 → `start_time=None` → REQUIRED_FOR_VERIFIED 缺 start_time → NEEDS_CHECK（non-recommendable） | 季页 art_1694_49322.html | **可补全**（NCPA 已有 VERIFIED 同场 b5a34b… 带 19:30）；CPO 记录待逐场页补时间后升级 |
| c3d2a4653614a403 | 双峰的协奏 | 2026-12-20 / 国家大剧院(音乐厅) | NEEDS_CHECK / CLASSICAL | 强。program=德沃夏克 a 小调小提琴协奏曲；肖斯塔科维奇 c 小调第八交响曲；独奏吕思清(小提琴) | T=None；Pr=None；TS=UNKNOWN；performers=None；余字段全有 | 同因 start_time=None → NEEDS_CHECK | 季页 art_1694_49322.html | **可补全**（NCPA 已有 VERIFIED 同场 66152bb… 带 19:30）；CPO 记录待补时间 |
| c065d7ad7e8fb4dd | 名剧笛中笛 | 2027-01-17 / 国家大剧院(音乐厅) | NEEDS_CHECK / CLASSICAL | 强。program=柴可夫斯基《罗密欧与朱丽叶》幻想序曲/《哈姆雷特》OP.67；莫扎特《魔笛》序曲 K.620；福布斯/博尔纳《魔笛》《卡门》幻想曲；独奏帕胡德/李筱熹(长笛) | T=None；Pr=None；TS=UNKNOWN；performers=None；余全有 | 同因 start_time=None → NEEDS_CHECK | 季页 art_1694_49322.html | **可补全**（CPO 独占；逐场页发布后补 19:30 即升级 VERIFIED + recommendable） |
| dd33eaf1f3c4e187 | 大师的意象 | 2027-02-28 / 国家大剧院(音乐厅) | NEEDS_CHECK / CLASSICAL | 强。program=德彪西《牧神午后前奏曲》/《意象集》L.122；拉威尔 D 大调左手钢琴协奏曲；独奏贝特朗·夏玛尤 | T=None；Pr=None；TS=UNKNOWN；performers=None；余全有 | 同因 start_time=None → NEEDS_CHECK | 季页 art_1694_49322.html | **保持 NEEDS_CHECK**（CPO 独占；待逐场页） |
| a67181384624b57b | 以经典致念 | 2027-03-07 / 国家大剧院(音乐厅) | NEEDS_CHECK / CLASSICAL | 强。program=勃拉姆斯 D 大调小提琴协奏曲 Op.77；g 小调第一钢琴四重奏（勋伯格管弦版）；独奏卡瓦科斯 | T=None；Pr=None；TS=UNKNOWN；performers=None；余全有 | 同因 start_time=None → NEEDS_CHECK | 季页 art_1694_49322.html | **保持 NEEDS_CHECK** |
| b6b26cdb5e5662aa | 指弦画心象 | 2027-03-13 / 中山公园音乐堂 | NEEDS_CHECK / CLASSICAL | 强。program=拉威尔《丑角的晨歌》；陈其钢《悲喜同源》；伯恩斯坦第二交响曲《焦虑年代》；独奏左章/周颖 | H=None(中山无 hall)；T=None；Pr=None；TS=UNKNOWN；performers=None；余全有 | 结构完整但 season 卡无钟点 → start_time=None → NEEDS_CHECK | 季页 art_1694_49322.html | **保持 NEEDS_CHECK**（中山公园音乐堂场，CPO 独占；待逐场页补时间） |
| 34eaf4a53b45f8a5 | 暗与光的角力 | 2027-04-11 / 国家大剧院(音乐厅) | NEEDS_CHECK / CLASSICAL | 强。program=贝多芬 c 小调第三钢琴协奏曲；布鲁克纳降 E 大调第四交响曲《浪漫》；独奏刘孟捷 | T=None；Pr=None；TS=UNKNOWN；performers=None；余全有 | 同因 start_time=None → NEEDS_CHECK | 季页 art_1694_49322.html | **保持 NEEDS_CHECK** |
| c38a6fcbba694420 | 声音的纪念碑 | 2027-05-08 / 国家大剧院(音乐厅) | NEEDS_CHECK / CLASSICAL | 强。program=肖斯塔科维奇降 b 小调第十三交响曲《娘子谷》Op.113；低男中音马蒂亚斯·格内、音乐永恒合唱团 | T=None；Pr=None；TS=UNKNOWN；performers=None；余全有 | 同因 start_time=None → NEEDS_CHECK | 季页 art_1694_49322.html | **保持 NEEDS_CHECK** |
| 4e185164fa007203 | 未竟之境 | 2027-05-16 / 国家大剧院(音乐厅) | NEEDS_CHECK / CLASSICAL | 强。program=舒曼 a 小调大提琴协奏曲 Op.129；布鲁克纳 d 小调第九交响曲 WAB109；独奏阿尔班·格哈特 | T=None；Pr=None；TS=UNKNOWN；performers=None；余全有 | 同因 start_time=None → NEEDS_CHECK | 季页 art_1694_49322.html | **保持 NEEDS_CHECK** |
| d7142e5754cc6e3a | 巨人的成长 | 2027-05-21 / 北京保利剧院 | NEEDS_CHECK / CLASSICAL | 强。program=普罗科菲耶夫第一交响《古典》/第三钢琴协奏曲/第五交响曲；独奏王雅伦 | H=None(保利无 hall)；T=None；Pr=None；TS=UNKNOWN；performers=None；余全有 | 结构完整但 start_time=None → NEEDS_CHECK | 季页 art_1694_49322.html | **保持 NEEDS_CHECK**（保利剧场场，CPO 独占） |
| 17e1e4ff7e64fa22 | 中国爱乐乐团成立 27 周年 | 2027-05-25 / 国家大剧院(音乐厅) | NEEDS_CHECK / None | **无结构化证据**。季页卡为「中国爱乐乐团成立 27 周年 / 特别音乐会」，**无任何指挥/独奏/曲目行**；正文仅「下载」占位，未见曲目 | P=None；C=None；S=None；performers=None；T=None；Pr=None；TS=UNKNOWN；H 有 | 无曲目/无演奏者 → classifier 无输入 → music_scope=None（validate.py:30）→ NEEDS_CHECK | 季页 art_1694_49322.html | **保持 NEEDS_CHECK（不应推荐）**：真实存在的年度团庆特别音乐会但季页未公开曲目，缺古典证据，不臆断 CLASSICAL |
| cb9a9eca797c3d0e | 古典正青春 | 2027-06-05 / 中山公园音乐堂 | NEEDS_CHECK / None | **弱/非结构化**。季页副题「青年艺术家们演绎古典音乐作品」；卡内 cast 行=钢琴季沁姚瑶/李明彦、小提琴敖晋睿/金于诚、美声女声刘志芸、美声男声祝君灿；**无作曲家:作品曲目行** | P 仅 cast 非曲目；C=None；T=None；Pr=None；TS=UNKNOWN；performers=None；H=None | classifier 输入（program/title）仅「美声男声/美声女声/古典正青春」，无 composer / form-word（「美声×」非 form，钢琴/小提请等独奏名不进入 raw_program）→ music_scope=None → NEEDS_CHECK | 季页 art_1694_49322.html | **保持 NEEDS_CHECK（不建议直接推荐）**：明显是青年艺术家古典音乐会，但结构化古典证据缺失，按现状 classifier 如实 None；如需入推荐须补结构化曲目/独奏证据（属外部信息缺失，非应推荐内容的负判定） |
| 9f538c6978adead7 | 决围的号角 | 2027-06-11 / 国家大剧院(音乐厅) | NEEDS_CHECK / CLASSICAL | 强。program=肖斯塔科维奇 C 大调第七交响曲《列宁格勒》Op.60；指挥余隆；S=None | P 有；C 有；**S=None**；T=None；Pr=None；TS=UNKNOWN；performers=None | 结构完整但 start_time=None → NEEDS_CHECK | 季页 art_1694_49322.html | **保持 NEEDS_CHECK**（季页未列该场独奏；纯乐队/交响，无独奏实属正常） |
| 17f8d7ee2466d6f0 | 中国爱乐乐团 2026‑2027 音乐季闭幕音乐会 | 2027-06-26 / 国家大剧院(音乐厅) | NEEDS_CHECK / CLASSICAL | 强。program=贝多芬《莱奥诺拉第三序曲》Op.72b；李斯特降 E 大调第一钢琴协奏曲 S.124；贝多芬 c 小调第五交响曲 Op.67；独奏王紫桐 | T=None；Pr=None；TS=UNKNOWN；performers=None；余全有 | 同因 start_time=None → NEEDS_CHECK | 季页 art_1694_49322.html | **保持 NEEDS_CHECK**（乐季收官场） |

---

## NEEDS_CHECK 直接原因（读 `sources/cpo.py` + `pipeline/validate.py`）

- `validate.py:23-25` `REQUIRED_FOR_VERIFIED = ["event_date","start_time","city","venue","event_name","music_scope"]`；
  - `validate.py:34-38`：`music_scope` 合法（CLASSICAL）且其余地字段全 present 才能 VERIFIED，否则 NEEDS_CHECK。
- **12 条 CLASSICAL**：所有 season 卡都无钟点（`parse_season_schedule` 不读时钟，`cpo.py` 注释明言「season cards carry NO clock time」）→ `start_time=None` → `all_present=False` → NEEDS_CHECK。**缺失字段 = start_time（唯一）**；performers 聚合列恒 None，但 conductor/soloists 已填。
- **2 条 None（05-25/06-05）**：`validate.py:30-32` → `music_scope not in MusicScope.ALL` → 直接 NEEDS_CHECK。为 05-25「无曲目」、06-05「曲目仅 cast 行无 composer:work」所致。
- **ticket_status/price**：source 页无票务字段 → 恒 UNKNOWN/None（如实，不推断），不入 VERIFIED。

## 缺失字段归因：属「来源信息缺失」还是「classifier 无法识别」

- **12 条 CLASSICAL**：均为**来源信息缺失（无钟点）**——不是 classifier 问题；事件内容（曲目/演奏者/指挥/场馆/日期）完整且分类正确。
- **05-25（成立 27 周年）**：**来源信息缺失（季页未公布曲目/演奏者）**＋ classifier 无输入；属内容未发布，非分类误判。
- **06-05（古典正青春）**：**二者叠加**。来源端有副题「青年艺术家们演绎古典音乐作品」+ 大量器乐/声乐 cast，但**结构化 composer:work 曲目缺失**；classifier 输入路径（raw_program/raw_title）不含这些 cast/副题，故返回 None。本质：**cast 信息未进入 classifier 输入 + 缺结构化曲目**。

## 官方页面能否补充

所有 14 条唯一官方证据 = 季页 `art_1694_49322.html`（live，2026-12-02 复核）。该页**已含**每场日期/场馆/标题/指挥/独奏/曲目（除 05-25 缺曲目、06-05 缺 composer:work）。**当前无逐场 `art_1701` 页**（旧季 399-417，之后 418-420 实测 HTTP 错误；`discover_program_links` 今天仍只发现 399-417 旧页）→ **暂无官方逐场页可为这 14 条补钟点/票价**。报告 `M7_CPO_BEIJING_SOURCE_INCREMENTAL.md` §9.1 亦载：「当 2026-27 逐场 art_1701 页发布后（届时 01-17 等将获得 19:30），可自然升级 VERIFIED」。**当前阶段：无可用官方补充 → 全部维持 NEEDS_CHECK。**

## 是否属不应推荐内容

- **12 条 CLASSICAL**：均为真实具体未来古典音乐会 → **属应推荐内容**（仅卡在无钟点，正式链路上 recommendable 需 VERIFIED，故现为 0 行）。无教育/排练/未落场次/非古典内容。
- **05-25**：真实具体未来演出（团庆特别音乐会）但**缺古典证据** → 按现状**不应推荐**（无证据支撑入古典推荐）。
- **06-05**：真实具体未来演出，明显为青年艺术家古典音乐会，但缺结构化证据 → **严谨做法为保持 NEEDS_CHECK / 不直接推荐**，需补结构化曲目后才可入推荐。二者均非「教育/排练/官宣未落场」，属「证据不足」类别而非「内容不合格」类别。

---

## 最终统计（可回溯到原始 NDJSON 具体事件）

| 统计项 | 数量 | 对应事件 |
|---|---|---|
| 实际找到候选 | 14 | 全部（12-12→06-26） |
| 确认真实具体未来场次 | 14 | 全部（live 季页逐条复核，日期/场馆/场次明确） |
| 有明确古典音乐证据 | 12 | 36e1ec…/c3d2a4…/c065d7…/dd33ea…/a67181…/b6b26c…/34eaf4…/c38a6f…/4e1851…/d7142e…/9f538c…/17f8d7… |
| 具备可补全条件（现即可补） | 2 | 12-12、12-20（NCPA 已有同场 VERIFIED 带时间，可交叉补全体；但为跨源，正式并入属跨源 dedup 立项，本轮只读不并） |
| 应继续 NEEDS_CHECK | 14 | 全部（现无逐场页补钟点/票态）——**其中 12 条 CLASSICAL「待逐场页补时间升级」，2 条 None「待官方公开曲目/结构化证据」** |
| 不应推荐 | 2 | 05-25（成立 27 周年，无古典证据）、06-05（古典正青春，缺结构化证据）——按现状不应入推荐；非「内容不合格」而是「证据不足」 |

注：「可补全」= 存在官方/可靠来源可把该条推到 VERIFIED/recommendable 的条件。12-12/12-20 的 NCPA 同场（VERIFIED 带 19:30）是现成外部可靠证据；其余 12 条为 CPO 独占，须等官方逐场页。

## 结论

1. **CPO 未发布 Runtime 的 14 条候选全部定位成功且全部复核为真实、具体、未来、北京场次**；与 `M7_CPO_BEIJING_SOURCE_INCREMENTAL.md` 记载完全一致（14 场/0 错/1541-1542 passed/数字与事件集逐条吻合）。
2. **12 条 CLASSICAL 为高质量古典候选**（曲目多为莫扎特/贝多芬/勃拉姆斯/舒曼/昌德/拉威尔/德彪西/普罗科菲耶夫/肖斯塔科维奇/布鲁克纳等），但全部卡在**来源缺失（无逐场钟点）→ NEEDS_CHECK → recommendable=0**。这是如实状态，非缺陷。
3. **2 条 None（05-25/06-05）** 无结构化古典证据，classifier 如实返回 None；按现状**不应推荐**，需官方公开曲目/结构化证据后才能定档。
4. **当前无可补全路径**：官方逐场 `art_1701` 页（带 19:30/票务）尚未发布（旧季 417 之后 418-420 实测不存在），`discover_program_links` 仍只见旧季页 → 所有 14 条维持 NEEDS_CHECK。**唯一升级路径 = 等官网发布 2026-27 逐场节目页后把入口切回逐场页（报告 §9.1 已明示）。**
5. 工程合规：零改动、未发布、未接入正式交付、未编辑 Notion、未重建候选；临时取证文件已用后即删。

## 局限声明

- 本报告基于 2026-12-02 单次低频 live 复核 + 12-01 原始 NDJSON。官方页可能有反爬/内容变动；如后续逐场页发布，上述建议的升级路径即时生效，需重跑确认钟点与票态。
- 官方站点为 HTTP 非 HTTPS（`cpolive.com`），证书类校验不适用，此处以内容为据。
- 「可补全 2 条（12-12/12-20）」依赖跨来源（NCPA）同场；是否正式合并属跨来源 dedup 立项边界，本报告仅记录关系，未实施。
- 对 06-05 的「应推荐性」判断：其内容性质（青年古典艺术家音乐会）倾向正向，但因结构化证据缺失，本报告按「严谨不推荐」处理，未越权代 classifier 判定。

## 证据路径

- 原始 NDJSON（14 条事件）：`C:\Users\98593\Documents\Chordins\chordin_event_crawler\._m7_cpo_verify\real-audit\cpo-7c5d8ef19608441c8084d04f10e8678f.ndjson`
- 离线对照：`...\._m7_cpo_verify\offline-audit\cpo-fb7d515f03064f06944c78bbdd56ea2a.ndjson`
- 官方季页（live，2026-12-02 复核）：`http://www.cpolive.com/art/2026/9/18/art_1694_49322.html`
- 解析路径：`...\chordin_event_crawler\sources\cpo.py`（`parse_season_schedule`/`season_card_to_event`/`program_to_event`）
- 验证逻辑：`...\chordin_event_crawler\pipeline\validate.py`（`REQUIRED_FOR_VERIFIED`/`NEEDS_CHECK`）
- 运行器：`...\scripts\run_cpo.py`
- 官方源实施说明书：`C:\Users\98593\Documents\Chordins\chordin_event_crawler\M7_CPO_BEIJING_SOURCE_INCREMENTAL.md`
