# M7_CROSS_SOURCE_MATCHING_GZ_MINIMAL_EXTENSION — GSO × 星海 跨来源匹配器最小增量扩展

- 日期: 2026-12-03（today=2026-12-02；各 run 用真实 Runtime 产物 + 显式数据，见 §5）
- 类型: 最小增量实施（M7 只读候选层）
- 前置报告: `M7_GUANGZHOU_DUAL_SOURCE_INTEGRATION_VERIFICATION.md`（14 重复推荐阻塞双源交付）、`M7_GUANGZHOU_CROSS_SOURCE_MATCHING_VERIFICATION.md`（识别率 0/14，根因=厅别硬阻断+泛名）
- 边界遵守: **仅改 M7 跨来源候选匹配层及必要测试**；未改 Frozen Core / Event / identity / dedup / 推荐 / 分类器 / 票态 / F-id；未自动合并 Event、未删 Observation；未改 `current_run.json`、未发布正式交付；未做无关重构；**未实现 M4 展示层去重**

---

## 0. 结论速览

| 判定项 | 结果 |
|---|---|
| 14 场可推荐重复项 | ✅ **14/14 全部进入 POSSIBLE_MATCH** |
| 01-01 精确 F-id 已折叠场次 | ✅ SAME_EVENT（保留高相似规则，不重复入候选，不产生新重复） |
| 03-14 MIXED | ✅ 识别同场关系（POSSIBLE_MATCH），但候选层不改变推荐资格 |
| POSSIBLE_MATCH / SAME_EVENT 数量 | **15 / 1**（16 场 GSO↔星海同场全部入选） |
| 误匹配 / 漏匹配 | **误匹配 0；漏匹配 0**（16/16 召回） |
| 同日同场馆实际不同场次负例 | ✅ 仍 NOT_MATCHED（日期/时间冲突、无共用艺人、厅别缺省均不救） |
| 深圳已有候选匹配回归 | ✅ **无任何不合理变化**（0 深圳候选，0 误匹配） |
| 全量测试 | ✅ 1616 passed / 5 既有失败（frozen_publisher、NCPA source_url 测试、GBK 子进程解码）/ 3 skip；**零新增失败** |

> ⚠️ 候选层产出=**只读候选关系（sidecar）**，仅供展示层/人工复核消费；不自动去重、不改推荐资格。

---

## 1. 修改文件

| 文件 | 改动 |
|---|---|
| `chordin_event_crawler/pipeline/cross_source_matching.py` | ① `_HALL_ALIASES` 增补 `星海`（厅别别名）；② 新增人员正向匹配 helpers（`person_tokens` / `_shared_person_tokens` / `_PERSON_ALIASES`）；③ `match()` 的 `sim<SIM_LO` 分支新增"人员佐证→POSSIBLE_MATCH"救援；④ 模块头/设计注释同步 |
| `chordin_event_crawler/tests/test_cross_source_matching.py` | 追加 15 个新测试（GZ 扩展单元 + 负例 + 端到端 build），27→42 |

- **未改**: Frozen Core、`models/event.py`、`pipeline/dedup.py`、identity、`pipeline/normalize.py`、任何 adapter、`scripts/build_cross_source_matches.py`、推荐/发布/m4 渲染、`current_run.json`。

---

## 2. A. 厅别归一（先决，解锁全部 16 场）

- 新增 `_HALL_ALIASES["星海"]`：`交响乐厅 ↔ 交响乐演奏大厅`、`室内乐厅 ↔ 室内乐演奏厅`。
- **键为 canonical venue token `星海`**（非 `星海音乐厅`）：既有冻结 `normalize.split_venue` 会把 venue 尾部的 NCPA hall 后缀"音乐厅"切掉，故 `canonical_venue_and_hall` 对 GSO/星海 都返回 `('星海', hall)`；alias 表按 canonical venue 作用域限定，**不影响上海东方艺术中心及任何其他场馆**（有专项测试 `test_gz_hall_alias_is_scoped_to_xinghai_only`：非星海 venue 下 `交响乐厅`/`交响乐演奏大厅` 仍判 hall 冲突）。
- 改造后 16 场 GSO↔星海 `hall_conflict` 消失，`name_sim` 开始计算。

---

## 3. B. 人员正向匹配

新增只读、确定性的**艺人 token 重合**规则（非通用模糊实体匹配）：

- 输入字段：`conductor` + `soloists`（合并为一个 token 桶 → 天然支持 `conductor↔conductor`、`soloists↔soloists`、`conductor↔soloists` 跨字段）。
- 原语规范化（无 ML）：
  - 名单分隔符 `；;，,、/\n` 拆 token；
  - 角色前缀（`男高音：`/`指挥：`/`小提琴：`…）剥离；
  - CJK 名后随的 Latin 转写（`… Alban Gerhardt`、`… Emmanuel Pahud`）剥离，仅以中文名作比较 token；
  - 中点分隔符 `•`/`・`/`‧` 统一为 `·`（`让-伊夫`↔`让-伊夫`：连字符与空格噪声统一）；
  - 姓名顺序差异（`左章；周颖` vs `周颖；左章`）经 token **集合重合**处理；
  - 中文转写差异（`克劳斯·彼得·弗洛尔` vs `克劳斯·彼得·弗洛`、`西尔凡·坎布雷林` vs `西尔万·康布勒兰`）：小数 curated `_PERSON_ALIASES` 归并（数据驱动，仅真实数据中出现的两对）。
- **`performers`（乐团）明确排除**：本数据中 `performers=广州交响乐团` 为全季共享的演奏团体，不具备区分度，纳入会导致同场不同艺人误升；已作为边界写入模块注释与专项测试（`test_ensemble_performers_alone_never_person_matches`）。

---

## 4. C. 匹配等级

- **触发条件**（`match()` 的 `sim < 0.6` 分支）：
  1. 硬冲突全无（日期/场馆/厅别/时间已先通过既有硬阻断）；
  2. **整个场次槽位完全确认**：`slot_time_confirmed`（双端具体且相等 start_time）**且** 双端 hall 均存在且归一后相等；
  3. 双端（conductor∪soloists）存在 ≥1 个共用归一艺人 token。
- 满足 → **POSSIBLE_MATCH**（keep-for-review），并写证据 `name_low_sim_person_corroborated` + `shared_person=<token>`、`matched_fields += [conductor_or_soloists]`。
- **绝不升级 SAME_EVENT**：SAME_EVENT 仍需 `sim≥0.8`（或 `[0.6,0.8)` + 内嵌乐团 token）等既有高相似规则；人员佐证只够升 POSSIBLE_MATCH。
- 场次槽位不完全确认（缺时间/缺厅）→ 人员佐证不生效（保持 NOT_MATCHED）；日期/时间冲突硬优先（人员不覆盖硬冲突）。

---

## 5. 16 场召回（GSO × 星海真实 Runtime）

输入：`._m7_gso_onb_real`（RUN 83908d47，25 事件，0 失败）+ `._m7_xh_onb_real`（RUN 9d1e97ad，41 事件，0 失败），today=2026-12-02。`scripts/build_cross_source_matches.py` 复跑：

- **match_count = 16**（原先 0）
- **POSSIBLE_MATCH = 15**，**SAME_EVENT = 1**（2027-01-01）

| 日期 | GSO（泛名/指挥/独奏） | 星海（主题名/指挥/独奏） | verdict | 主要共用艺人证据 |
|---|---|---|---|---|
| 2026-12-18 | 乐季音乐会 6 / 黄屹 / 让-伊夫·蒂博戴 | 黄屹×蒂博戴法式璀璨浪漫夜 / 黄屹 / 让-伊夫·蒂博戴 | **POSSIBLE** | 黄屹、让-伊夫·蒂博戴 |
| 2026-12-24 | 乐季音乐会 7 / 余隆 / 左章；周颖 | 余隆的柴可夫斯基协奏曲之夜 / 余隆 / 周颖；左章 | **POSSIBLE** | 余隆、左章、周颖（顺序差异） |
| 2027-01-01 | 2027（第35届）广州新年音乐会 | 2027（第35届）广州新年音乐会 | **SAME** | 同名 sim=1.0（F-id 精确折叠） |
| 2027-01-10 | 乐季音乐会 8 / 丁嘉滢 / 伊曼纽尔·帕胡德 | 丁嘉滢携手长笛之王帕胡德 / 丁嘉滢 / 伊曼纽尔·帕胡德 | **POSSIBLE** | 丁嘉滢、伊曼纽尔·帕胡德（Latin 剥离） |
| 2027-03-06 | 乐季音乐会 9 / 西尔凡·坎布雷林 / 贝特朗·沙马尤 | 德彪西与拉威尔的梦幻交响 / 西尔万·康布勒兰 / 贝特朗·沙马尤 | **POSSIBLE** | 贝特朗·沙马尤（指挥转写经 alias） |
| 2027-03-14 | 乐季音乐会 10 / 黄屹 / 莱昂尼达斯·卡瓦科斯 | 黄屹携手卡瓦科斯 / 黄屹 / 莱昂尼达斯·卡瓦科斯 | **POSSIBLE**（MIXED 场，资格不变） | 黄屹、卡瓦科斯 |
| 2027-03-27 | 乐季音乐会 11 / — / 朱利安•拉赫林；莎拉·麦克尔拉维 | 拉赫林的马勒第一交响曲 / 朱利安·拉赫林 / 莎拉·麦克尔拉维 | **POSSIBLE** | 跨字段：GSO.soloists↔XH.conductor（`•`↔`·`） |
| 2027-04-02 | 乐季音乐会 12 / 余隆 / 朱慧玲 | 余隆的柴可夫斯基第六交响曲 / 余隆 / 朱慧玲 | **POSSIBLE** | 余隆、朱慧玲 |
| 2027-04-17 | 乐季音乐会 13 / 克劳斯•彼得•弗洛尔 / 刘孟捷 | 彼得·弗洛的布鲁克纳第四 / 克劳斯·彼得·弗洛 / 刘孟捷 | **POSSIBLE** | 刘孟捷（指挥转写经 alias） |
| 2027-04-23 | 乐季音乐会 14 / 汉斯约尔格·阿尔布雷希特 / 拉明·巴赫拉米 | 交响巴赫 / 汉斯约尔格·阿尔布雷希特 / 拉明·巴赫拉米 | **POSSIBLE** | 双方指挥/独奏全同 |
| 2027-05-05 | 特别制作 乐季音乐会 15 / 黄屹 / 马蒂亚斯•戈埃内 | …肖斯塔科维奇第十三 / 黄屹 / 马蒂亚斯·戈埃内 | **POSSIBLE** | 黄屹、马蒂亚斯·戈埃内 |
| 2027-05-14 | 乐季音乐会 16 / 金郁矿 / 阿尔班·格哈特 | 阿尔班·格哈特演绎舒曼大提琴 / 金郁矿 / 阿尔班·格哈特 | **POSSIBLE** | 金郁矿、阿尔班·格哈特 |
| 2027-06-06 | 乐季音乐会 17 / 安德里斯•波嘉 / 王雅伦；曾韵 | 安德里斯·波嘉演绎柴科夫斯基 / 安德里斯·波嘉 / 曾韵；王雅伦 | **POSSIBLE** | 波嘉（`•`↔`·`）、曾韵、王雅伦（顺序） |
| 2027-06-11 | 乐季音乐会 18 / 亚历山大·布里格 / 王紫桐 | 柴科夫斯基与肖邦 / 亚历山大·布里格 / 王紫桐 | **POSSIBLE** | 布里格、王紫桐 |
| 2027-07-09 | 乐季音乐会 19 / 黄屹 / 张昊辰；上海四重奏 | 黄屹×张昊辰×上海四重奏 / 黄屹 / 张昊辰 | **POSSIBLE** | 黄屹、张昊辰 |
| 2027-07-16 | 闭幕音乐会 / 余隆 / 李伟纲；李宏刚 | 闭幕音乐会 余隆的马勒第五 / 余隆 / 李伟纲；李宏刚 | **POSSIBLE** | 余隆、李伟纲、李宏刚 |

- **误匹配 0**：除上述 16 组 GSO↔星海同场外，未产生任何其它候选（含与深圳全部来源）。
- **漏匹配 0**：16/16。

---

## 6. 回归验证（任务 D）

1. **14 场可推荐重复项** → 全部 POSSIBLE_MATCH（§5 除 01-01/03-14 外的 14 行）。✅
2. **01-01 精确 F-id 已折叠场次** → SAME_EVENT（sim=1.0，既有高相似规则），不重复入候选、不 double-count；F-id 折叠在 M4 投影层、候选 sidecar 各独立，不冲突。✅
3. **03-14 MIXED** → 识别同场关系（POSSIBLE_MATCH）；候选层只读、不触碰推荐资格/分类器，MIXED 不推荐语义不受影响。✅
4. **同日同场馆实际不同场次负例**（新增专项测试）：
   - 共用指挥 `余隆` 但**日期不同** → NOT_MATCHED(`date`)（人员不覆盖日期硬冲突）；
   - 同日同馆同时但**不同 time** → NOT_MATCHED(`time`)；
   - 同场槽位但**无共用艺人**（共乐团不同艺人，`performers` 不救） → NOT_MATCHED(`name`)；
   - 缺厅 → 槽位不完全确认 → 人员不救 → NOT_MATCHED(`name`)（`performers` 排除专项）。
   - 实数据中无"同 slot 不同场"自然碰撞（两源内部/跨源同 slot 皆同场），负例以真实结构镜像合成 fixtures。✅
5. **深圳回归**：合并 GSO+星海+szbo+szso+szyyt×2（118 事件 6 runs）→ match_count=16，**0 条触及深圳来源**；改动前深圳为 0 候选，改动后仍无新增/无删减 → 无不合理变化。✅
6. **测试**：见 §7。✅

---

## 7. 测试结果

- 定向 `tests/test_cross_source_matching.py`：**42 passed**（原 27 + 新增 15）。
- 全量（repo 根，`PYTHONPATH=.`）：**1616 passed / 5 failed / 3 skipped**。
- 5 failed 全为**既有失败、与本改动无关**（模块 grep 证实这 5 个测试不 import `cross_source_matching`）：
  - `test_success_via_frozen_publisher`（既有 frozen_publisher）；
  - `test_ncpa_carries_verified_concert_hall_url`（NCPA source_url 已由 M6 改为 `ycgp_220/` 栏目级，早于本任务而致的测试/现状失配）；
  - `test_v18_*` / `test_cli_subprocess_is_read_only`（GBK 子进程 stdout 解码，Windows 既有限制）。
- **零新增失败**。

---

## 8. 展示层消费设计（下一步，待 owner 授权，不在本任务实施）

候选 sidecar 已可被 **M4 展示层去重**安全消费：

1. 对 POSSIBLE_MATCH/SAME_EVENT 跨源对，在投影后按候选关系**合并为同一条推荐展示**，避免 GSO UNKNOWN 与星海 ON_SALE 双行并出；
2. 默认详情选**更可行动副本**（星海 ON_SALE 优于 GSO UNKNOWN；`on_sale` 子集据此），其余来源记录作为该推荐的**来源证据数组**保留（source/source_url/event_id）；
3. 不因候选改票态（GSO UNKNOWN 保持），不删任一 Observation/Event；
4. 仅展示层去重，不改 F-id、不改事件持久层、不实现 M4 展示层去重（本任务边界）。

---

## 9. 边界遵守确认

- ✅ 仅改 `pipeline/cross_source_matching.py` + `tests/test_cross_source_matching.py`
- ✅ 未改 Frozen Core / Event / identity / dedup / 推荐 / 分类器 / 票态 / F-id / CITY_TZ
- ✅ 未自动合并 Event、未删 Observation
- ✅ 未改 `current_run.json`、未发布正式交付
- ✅ 未实现 M4 展示层去重
- ✅ 无无关重构

---

## 附：证据产物（临时，已清理部分）
- `._m7_gso_onb_real/gso-*.ndjson`（GSO 真实 run，25 事件）
- `._m7_xh_onb_real/xinghai-*.ndjson`（星海真实 run，41 事件）
- 复跑 sidecar：GSO×星海 match_count=16（15 POSSIBLE + 1 SAME）；+深圳 6 runs 仍 16、0 深圳触及
- 测试：`test_cross_source_matching.py` 42 passed
