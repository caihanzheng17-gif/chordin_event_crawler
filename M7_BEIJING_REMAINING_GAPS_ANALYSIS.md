# M7 北京来源建设：剩余缺口综合分析

- 分析对象：正式交付 `20261127-231338-240598`
- 分析日期：2026-11-29（项目时区）
- 性质：只读证据审查；未创建、修改或发布 Event，未修改采集器、Frozen Core 或生产数据。

## 结论摘要

当前交付 CSV 存在且含 96 行。逐行核对结果显示，NCPA 有 25 条 `INCLUDED`（不是此前身份复核口径中的 20 条正式交付候选数，也不是既往报告所述 29 条），且这 25 条均缺节目、演出者、票价，票务状态均为 `UNKNOWN`。北京音乐厅在当前 CSV 中没有来源名为“北京音乐厅”的记录；历史身份核验中的 1 条已交付不能据此视为当前交付现状。当前交付的 NCPA、北京音乐厅实际 INCLUDED 行数需要严格按本 CSV 的 source 字段和状态理解。

当前 ChatGPT 项目镜像和仓库中均未找到此前提到的 142 条候选逐条复核 CSV/JSON（`_recon_tmp/beijing_142_verification_details.csv/.json`）。因此无法将候选 ID/标题与指定 Runtime 77 条 observation 做逐条连接。Runtime 输入确实在交付目录中，但用户要求的 35 条逐条 Event/F-id/推荐原因归因，及 86 条逐条演出真实性/范围分类，缺少逐条候选材料作为连接键；不能用历史汇总或猜测填充。这是本次主要阻塞，报告对 142 条逐条保留“材料缺失，无法分类”，而不伪造满足验收的结论。

## 1. 北京建设现状与口径

指定 manifest `m4_s3_manifest.json` 的输入有 10 个来源、593 observations、556 projected events、96 recommendable rows；CSV 为推荐投影，其中有 58 条 INCLUDED、38 条 OUTSIDE_WINDOW。manifest 所列北京相关输入是 NCPA 与北京音乐厅，但 96 行推荐 CSV 中按 source 字段统计，NCPA 25 条 INCLUDED；没有北京音乐厅来源行。注意身份复核的 142 候选/77 observation 使用的是先前专项比对集合，不等于此 manifest 全部 593 observations，不能混算。

身份复核提供的分类合计为：正式交付 21、仅 Runtime 33、Runtime 同场次多 observation 2、指定范围未匹配 86，共 142。两条多 observation 分别为《锦鲤》（舞剧，2026-11-29 19:30）与瓦因施泰因钢琴独奏音乐会 I/II/III/IV（2026-12-05 19:30）。这只是此前报告的汇总事实；逐条详情文件在本次可访问仓库中缺失。

## 2. Runtime 未交付候选（35）

| 子组 | 数量 | 当前可得结论 | 阻塞/下一步 |
|---|---:|---|---|
| NCPA 仅 Runtime | 29 | 历史核验称未进入当前正式交付；不能据此判定推荐资格、F-id、过滤原因或投影失败 | 缺候选明细及专项 77 条 observation 的映射表；需恢复核验 CSV/JSON 与原 Runtime 输入清单后逐条连接 |
| 北京音乐厅仅 Runtime | 4 | 同上；空 source_url 按已知情况不作身份异常 | 缺逐条候选/observation 对照与 Event 投影状态 |
| 两条同场次多 observation | 2 | 有相同场次的多条 Runtime observation 这一历史结论；不是两条可直接计数的独立演出 | 对《锦鲤》还需业务确认是否属于古典推荐范围；对钢琴独奏需核具体 observation 字段和过滤状态；不能推断发布批准 |

因此 35 条没有被归因为采集、字段质量、推荐过滤或交付投影中的任何一类；这样做需要尚未提供的逐条字段和构建诊断。当前只能确认问题发生在“需要解释 Runtime 到当前交付的差异”这一步，根因未证实。

## 3. 86 条指定范围未匹配候选

逐条分类材料缺失：当前可访问路径没有 142 条候选详情文件。无法逐项确认真实未来演出、古典范围、日期是否已过、字段完整性、规范化差异、观察时间差异或确实缺 Runtime observation。因此本报告不将这 86 条视为漏采，也不把它们逐条塞入六类中的任何确定类别。总体类别为“本次任务材料不足，无法逐条判定”；在材料恢复后，再按要求的六类逐条归因。当前只保留“历史指定比对范围未匹配”这一已知事实。

## 4. 当前正式交付质量（CSV 实测）

按 `recommendation_status=INCLUDED` 分组计算，字段缺失为 CSV 空字符串：

| 来源 | INCLUDED | program 空 | performers 空 | ticket_price 空 | source_url 空 | venue_hall 空 | ticket_status UNKNOWN |
|---|---:|---:|---:|---:|---:|---:|---:|
| NCPA | 25 | 25 | 25 | 25 | 0 | 0 | 25 |
| SHOAC | 13 | 13 | 13 | 0 | 0 | 0 | 0 |
| meet-in-shanghai | 5 | 5 | 5 | 0 | 0 | 3 | 5 |
| anticket | 1 | 0 | 1 | 0 | 1 | 0 | 1 |
| szbo | 1 | 0 | 0 | 0 | 0 | 0 | 0 |
| szso | 2 | 0 | 0 | 2 | 0 | 2 | 2 |
| szyyt | 7 | 0 | 1 | 0 | 0 | 0 | 7 |
| 上海音乐厅（乱码标签，需核源字段编码） | 2 | 0 | 2 | 0 | 0 | 0 | 0 |
| 北京音乐厅（乱码标签，需核源字段编码） | 2 | 2 | 2 | 0 | 2 | 2 | 0 |
| **合计** | **58** |  |  |  |  |  |  |

CSV 的中文来源名在本次 PowerShell 管道输出中呈现乱码，需用 UTF-8 读取器核实原始标签后再下来源名结论；但数值列按字节解析得到两类中文来源各 2 条。NCPA 在 CSV 的真实数是 25 条 INCLUDED，并全部缺节目/演出者/票价且 ticket UNKNOWN。它们的 source_url 与 venue_hall 均非空。历史所称“29 条 NCPA INCLUDED”和“北京音乐厅 3 条 INCLUDED”不适用于此指针 CSV，或源于其他运行/口径，不能作为当前事实。需明确：NCPA 25 条并非都能据此判定可售；UNKNOWN 必须保持 UNKNOWN。

北京音乐厅的 2 条 CSV 行均缺 program、performers、source_url、venue_hall；两条 ticket_status 并非 UNKNOWN（源 CSV 显示非空票务状态）。这与过去报告中的 3 条可能是不同运行/数据版本。需以当前指针文件为准，先确认乱码标签解码与来源映射再做发布决定。

## 5. 六类来源的覆盖能力与盲区

证据来自来源实现文件、SOURCE_TRUST_MATRIX、SOURCE_IMPLEMENTATION_ROADMAP、M7 接入报告和本次 manifest/CSV；以下描述能力不等同于本次北京实际采集成功。

| 来源 | 已有能力/证据 | 北京覆盖判断与局限 |
|---|---|---|
| NCPA | 官方国家级演出日历；manifest 中有真实 Runtime 输入，当前交付 25 条 INCLUDED | 北京核心供给来源，覆盖自有场馆日历；字段丰富度不足（本次交付节目/演出者/票价全空，票务未知），首要改进应是详情/票务字段补全，而非新增来源 |
| 北京音乐厅 | 自有场馆官方日历；manifest 有 Runtime 输入 | 单一场馆覆盖；当前 CSV 中文源行需 UTF-8 核验；已见字段缺失较多、source_url 为空，需判断源端限制与可定位性，不要误判成身份问题 |
| CNSO | `cnso.py` 官方乐团来源实现 | 乐团自办/参与演出有价值，但本次 manifest 无 CNSO 输入，不能声称本交付有覆盖；检查排程和历史运行以判断是否存在北京行程漏入 |
| CPO | `cpo.py` 官方乐团来源实现 | 同为机构自有演出/巡演范围，manifest 无 CPO 输入；可能补充 NCPA/场馆日历之外的乐团节目，仍须运行证据确认北京覆盖 |
| Wu Promotion | M7 报告确认全国多城、新闻发现及逐场能力；最近真实发现曾有文章但未必形成具体北京 Event | 适合补巡演和推广演出，受新闻公布粒度影响；需逐场日期/场馆；没有逐场事件不等于漏采器故障 |
| KAJIMOTO | M7 报告称日历覆盖沪/京/港，但当时未来中国场次为 0 | 适合其代理艺术家巡演；北京覆盖机会由官方排期决定。历史 0 场是运行时点事实，不代表当前永远无场次 |

明显盲区：场馆型来源覆盖特定场馆，乐团/推广方覆盖自有或代理项目；没有任何单一来源覆盖全北京古典活动。新增来源前应先确认现有来源覆盖范围与运行日期，并证明具体活动未被现有官方渠道覆盖。跨源重复只能作为候选提示，禁止在本分析中自动合并。

## 6. 剩余缺口优先级

| 优先级 | 缺口 | 证据/影响 | 建议 |
|---|---|---|---|
| P0 | 当前北京音乐厅两行和来源标签需 UTF-8 复核；当前 source 数据解码呈乱码 | 影响来源归属和质量审计；当前无法可靠引用标题样例 | 用 UTF-8 直接读取 CSV/JSON 输出再核验，不能改写状态 |
| P1 | NCPA 当前 25/25 INCLUDED 缺 program、performers、ticket_price，25/25 ticket UNKNOWN | 影响用户判断节目、艺术家、预算和购票状态 | 评估已接入详情/票务字段路径；保持 UNKNOWN，不应把字段空值误归为推荐器 bug |
| P1 | 北京音乐厅当前 2/2 缺 program、performers、source_url、venue_hall | 推荐信息和场次定位能力弱 | 查官方输出字段与来源 URL 可得性，制定字段呈现/补充方案；空 source_url 仍非身份异常 |
| P1 | 本任务要求的 35/86 逐条归因不可完成 | 逐条候选 CSV/JSON 不在可访问路径，不能验证过滤根因/漏采 | 恢复此前核验详情和 77 observation 组成清单；再连接 Event/F-id/recommendation_reason |
| P2 | CNSO、CPO 未出现在指定 manifest；Wu/KAJIMOTO 是否覆盖该窗口需看对应 run | 来源实现存在不等同于本次交付运行覆盖 | 只对实际北京未来场次及明确时间窗做小范围运行记录核对；有实证缺口后再排实现 |
| P3 | 扩大到更多未知来源 | 当前未证明现有六类来源之后仍有确定缺口 | 暂缓；先解决数据可追溯性、NCPA/BMH 可用信息和运行覆盖证据 |

## 7. 下一阶段建议

### 可直接交给 Qwen 实施
- 只读恢复并核对 142 候选详情 CSV/JSON、77 observation 原始输入清单和对应 manifest；重新产出 142 行逐条归因表，不执行抓取或写库。
- 用 UTF-8 读取交付 CSV，列出 25 条 NCPA 与北京音乐厅实际行的 event_id、标题、日期、source_url、字段缺失；核实来源乱码是否仅终端显示问题。
- 对 35 条按 observation → Event/F-id → `is_recommendable`/recommendation_status → CSV 投影逐层诊断，不能以“没有进入 CSV”反推推荐过滤。

### 适合交给 DeepSeek 批量处理（额度恢复后）
- 基于恢复后的 86 条明细做规则辅助分类与异常候选聚类；每条输出证据字段和置信度，机器结果由人工抽查，不能自动定为真实漏采。
- 仅对确有场次标题/日期/场馆证据的 NCPA/BMH 空字段记录，辅助生成字段完整性差异清单；不重新抓取外网，不直接补写数据。

### 需要人工业务决定
- 《锦鲤》作为舞剧是否排除于古典音乐推荐（不可默认归入）。
- Runtime-only 项是否进入未来正式交付；Runtime 存在不代表业务批准。
- NCPA 票务 UNKNOWN 与缺节目/演出者情况下是否仍满足产品推荐展示标准。
- 北京音乐厅空 source_url 的可接受展示策略，以及来源中文标签异常对账规则。

### 暂时不值得投入
- 为没有证据的 86 条直接新增采集器或重抓官网。
- 为扩大来源数字而新增泛化来源。
- 自动合并两条多 observation 或任何跨来源场次。
- 把 ticket UNKNOWN 批量改成 ON_SALE，或因非空状态推断可售。

## 8. 证据路径与限制

- 正式 CSV：`m4_s5_s1_root_sIVxcE/M4_S3_RUNS/20261127-231338-240598/m4_s3_recommendations.csv`
- Manifest：`m4_s5_s1_root_sIVxcE/M4_S3_RUNS/20261127-231338-240598/m4_s3_manifest.json`
- Runtime 输入目录：`m4_s5_s1_root_sIVxcE/M4_S3_RUNS/20261127-231338-240598/inputs/`
- 来源能力：`chordin_event_crawler/sources/{ncpa.py,beijing_music_hall.py,cnso.py,cpo.py,wu_promotion.py,kajimoto.py}`、`chordin_event_crawler/SOURCE_TRUST_MATRIX.md`、`SOURCE_IMPLEMENTATION_ROADMAP.md`
- M7 既有报告：`M7_SOURCE_ONBOARDING_PUBLISH_REPORT.md`、`M7_SOURCE_MAINLINE_INTEGRATION_SUMMARY_REPORT.md`、`M7_WU_CASED_TEST_COUNT_AND_KAJIMOTO_FUTURE_CAPABILITY_REPORT.md`
- 缺失材料：`_recon_tmp/beijing_142_verification_details.csv`、`_recon_tmp/beijing_142_verification_details.json` 在本次检查的仓库路径中不存在；候选 JSON 原始清单也未找到。

本报告明确区分当前指针文件实测、此前对话给出的历史汇总、以及尚待验证的解释。由于关键逐条明细缺失，本报告不满足“142 条逐条确定性分类”的验收要求；应在材料恢复后补充，而非将不确定信息包装为完成结果。
