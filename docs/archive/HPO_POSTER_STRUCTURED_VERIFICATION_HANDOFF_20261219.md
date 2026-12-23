# HPO 海报结构化视觉核验交接（DP 进度记录）— 2026-12-19

> 依据 2026-12-19 会话指令：停止 DP 端海报视觉解读，将**五张海报**交由独立
> Codex / Antigravity 会话做**外部结构化视觉核验**；DP 在本记录后暂停，
> 等待结构化核验结果再继续后续职责（回到 SeasonEvent/M4、P1–P6 Claims、隔离验证）。
> **本记录不涉及任何图像解读，全部对应关系来自官网 HTML 纯文本解析。**

---

## 一、已完成官网调查结论（保留，不再重调查）

1. HPO 官网乐季页 (`www.hzpo.org/plan.html`，SSR) 能发现**具体场次 + 完整绝对日期**
   （`data-time="YYYY-MM-DD">标题</div>`，含分页 `/plan/p-{off}-{size}.html`）。
2. 每场有独立 `detail_url`（`/detail_1/{id}.html`）。
3. 详情页只有日期文本，**正文演出信息以海报图片呈现**（结构化字段有限）。
4. **页脚地址不能作为单场演出 venue**（一律不用）。
5. 官网 HTML **没有**可直接使用的 `start_time`、`venue` 结构化字段。
6. 已定位**五场未来演出**的唯一正文海报图，并成功下载（见第二节）。

## 二、五张海报：文件位置 / 对应场次

海报目录：仓库根 `_hpo_poster_20261219/`（未跟踪，仅图片文件）。

| detail_id | 海报文件 | 海报原始 URL | HPO 原始场次标题 | 演出日期 |
|---|---|---|---|---|
| 92 | `_hpo_poster_20261219/poster_92.jpg` | `https://omo-oss-image.thefastimg.com/portal-saas/new2023022716223080451/cms/image/4b95e531-6542-4478-80f7-064ceb2d2ba5.jpg` | 悲喜同源【大师】余隆的俄罗斯之夜 | 2027-03-27 |
| 93 | `_hpo_poster_20261219/poster_93.png` | `.../fdeddc12-09ab-4328-9f04-e01b47ddf086.png` | 杨洋×帕胡德：金笛之夜 【致敬】纪念贝多芬逝世200周年音乐会Ⅰ | 2027-01-15 |
| 95 | `_hpo_poster_20261219/poster_95.png` | `.../f6aded3f-75ad-482c-a86d-790917b98c8e.png` | 四季无界 【大师】帕格尼尼金奖之夜 | 2027-04-11 |
| 96 | `_hpo_poster_20261219/poster_96.png` | `.../009d7048-32a1-45fb-9372-4bf878d1259c.png` | 极致弦音 宁峰演绎莫扎特全套小提琴协奏曲I | 2027-01-23 |
| 97 | `_hpo_poster_20261219/poster_97.png` | `.../1f223ac0-15c5-4272-89f3-4744c1bcde02.png` | 极致弦音 宁峰演绎莫扎特全套小提琴协奏曲II | 2027-01-24 |

- 详情页：`http://www.hzpo.org/detail_1/{92,93,95,96,97}.html`
- 场次关联依据：`plan*.html` 中同一 DOM 列表项同时含 `detail_1/NN.html`（标题+日期）与该正文海报图 URL。
- 五场均为**今天 2026-12-19 之后**的未来演出（对齐 12-18 隔离 M4 的 5 场未来场次）。
- 字段基线：`start_time / venue / conductor / program` 官网结构化缺失 → 全部待从海报核验填补。

## 三、等待外部视觉核验的字段（每场需输出的结构化字段）

对五张海报各输出：

- HPO 原始场次标题
- 演出日期
- 开演时间（start_time）
- 演出场馆（venue）
- 海报原始 URL
- 图片中对应字段的文字内容
- 是否存在歧义
- 核验结论（CONFIRMED / UNKNOWN；无法辨认必须标记 UNKNOWN，不得推断）

## 四、当前代码是否有修改

**无 tracked 代码修改**（`git diff` 为空）。本次 HPO 海报调查仅新增未跟踪目录
`_hpo_poster_20261219/`（5 张海报图片）。其余未跟踪文件均为历史遗留项，未触碰。
`git log` HEAD = `f738ef7`（12-19 凌晨 MNDXY 正式交付，与本调查无关）。

## 五、当前正式数据是否有修改

**无**。本次 HPO 海报调查未写任何正式数据：
- `M4_S3_CURRENT/current_run.json` 仍指向 `20261219-052837-025877`（12-19 MNDXY 正式切换，非本次）；
- `evidence_claims.db` 最后修改 2026-12-17（SnPAC OCR 正式写入），本次未触碰；
- 未切换 current_run、未发布正式数据。

## 六、后续 DP 职责（收到结构化核验结果后执行）

1. 回到既有 HPO `SeasonEvent`（`chordins_core/sources/hpo_discovery.py`，已含
   `start_time`/`venue`/`conductor`/`program` 字段位，当前默认 None）与 M4 实现
   （`scripts/run_hpo.py`）。
2. 检查现有结构是否已支持 `start_time`、`venue`（字段位已存在，待填充）。
3. 复用 P1–P6 Evidence Claims / Fact Assessment / Discovery Integration。
4. 为每项补充信息保留原始海报 URL、核验结果和场次关联依据。
5. 仅将**明确核验**的字段用于隔离 Event 构建。
6. 执行**隔离 M4 验证**，检查 VERIFIED / CLASSICAL / is_recommendable / INCLUDED 变化。

**边界**：不改 Frozen Core、不放松推荐规则、不自动跨源合并、不切换正式 current_run。
