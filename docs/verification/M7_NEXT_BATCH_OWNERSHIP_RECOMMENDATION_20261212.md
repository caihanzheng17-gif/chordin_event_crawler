# M7 阶段报告：全国巡演真实归属与推荐增量验证（下一批 Project–Event）

- 日期：2026-12-12
- 前置：`60cafff` 已推送（本报告前）；Gerstein news_1436 逐城核验已完成，不重复。
- 性质：**只读真实样本验证**（复用现有 Project Lead 池 + 既有官方来源/场馆/乐团 Adapter，不开发新 Adapter）。未改任何代码 —— 现有能力足够，**不为交付而改代码**。
- 交付：只读探查脚本 + 本报告 + `docs/README.md` 更新；**先提交，不推送**，等待 Owner Review。

---

## 一、已推送到位确认（第一部分）

- `git fetch origin` 无新提交；`HEAD=60cafff`，`origin/master=60cafff` 一致。
- 工作区无其他 Agent/Owner 改动（仅受保护未跟踪 plan 文件）。
- `git push --dry-run`：`30b0d23..60cafff` 干净 fast-forward → **已推送**。推送后本地与远端同步。

## 二、筛选范围与方法（§2.1）

从现有 `._m7_wu_national_real/wu_national_project_leads.db` 读取 **32 个真实 Project Lead**（真实窗口/城市/URL）。按任务判断依据筛选，**不按数量/城市数/知名度排序**：

1. 官方来源是否明确为具体巡演/项目；
2. 是否**直接列出实名场馆+日期+对应演出**（满足 strict value：同句 co-locate / 官方表格同行 / 明确场次条目）；
3. 是否有现有 Adapter 或真实 Event 可精确解析；
4. 是否有机会形成有效 ownership Claim；
5. 对应场次是否有当前/未来推荐窗口价值（当前 M4 指针窗口 ≈ 2026-12-10 → +30 天）。

### 当前推荐窗口内（窗口与 M4 指针重叠）的项目

| 项目 | 窗口 | 来源直接 venue+date 同句? | 真实 Event 存在? | 已在 M4 链? |
|---|---|---|---|---|
| **Jan Lisiecki** | 12-05..12-16 | ❌ 无（仅 tour_slider 窗口，无 news 文章、无同句 venue+date） | ✅ 星海 12-11、深音 12-12 | ✅ **已推荐** |
| **Jan Vogler** | 12-03..12-14 | ❌ 无（news_1447 只列城市无逐城日期 + 票链分句） | ✅ 星海 12-09（另有 SZSO 客席） | ✅ 经 SZSO「布鲁克纳的浪漫」在链 |
| **Eifman Ballet** | 11-29..12-21 | ❌ 无（无 news 文章） | ❌ 无（szbo 24357 为 Danny Elfman 误配） | ❌ |

### 严格直接证据标准下「同句 co-locate」达标的文章（过去窗口）

| 项目 | 窗口 | 来源直接同句 venue+date | 真实 Event 存在? |
|---|---|---|---|
| **The 12 Cellists of the BPO** | 2026-07-01..10 | ✅ news_1432：「Xinghai Concert Hall on July 2nd」「Shanghai Oriental Art Center on the 5th」「a NCPA on the 8th and 9th」 | ❌ 星海源存档无 07-02 场 |
| **Budapest Festival Orchestra** | 2026-03-27..04-01 | ✅ news_1424：「NCPA in Beijing on the 28th and 29th」「Shanghai Oriental Arts Centre on the 31st」 | ❌ NCPA/SHOAC 存档无对应场 |

## 三、真实场次核验与直接/推导区分（§2.2）

**12 Cellists（news_1432，直接同句）**：
> "They will visit **Xinghai Concert Hall on July 2nd**, Nantong Grand Theatre on the 4th, Shanghai Oriental Art Center on the 5th, and close their tour on the 8th and 9th **a NCPA**!"
- **直接声明**：广州星海 07-02、南通大剧院 07-04、上海东方艺术中心 07-05、国家大剧院 07-08/09（venue+date 同句）。
- **既有 Event 解析**：星海源无 07-02 大提琴 event（存档中 大提琴 匹配为其它场次）。
- **无程序推导**（直接 co-locate，无跨句/城市映射）。

**Budapest（news_1424，直接同句）**：
> "The orchestra is going to visit **National Centre for the Performing Arts in Beijing on the 28th and 29th** while arriving at **Shanghai Oriental Arts Centre on the 31st**."
- **直接声明**：北京国家大剧院 03-28/29、上海东方艺术中心 03-31（venue+date 同句）。
- **既有 Event 解析**：NCPA/SHOAC 存档无对应场次。

## 四、Claim 与 Link 结果（§2.3，可复现）

探查脚本 `scripts/run_next_batch_ownership_probe.py`（只读临时 SQLite）：
```
news_1432 12 Cellists 直接同句关联站 = 4
news_1424 Budapest 直接同句关联站 = 3
现有星海源真实 concrete events = 60
  广州 07-02 星海 -> refused（no exact venue+date+artist match）
  南通 07-04 -> refused ... 上海 07-05 -> refused ... 北京 07-08 -> refused
  北京 03-28 -> refused ... 北京 03-29 -> refused ... 上海 03-31 -> refused
[12 Cellists + Budapest] created claims = 0 / 7
```

- **7 个直接同句 co-locate 站，全部在 `resolve_event_id` 诚实拒绝**——既有没有匹配同日期同 venue 的真实 Event。**无 Claim、无 Formal Link，不制造、不加塞。**
- 幂等/撤回语义由 `test_ownership_claim_production.py`（11 项）覆盖：重复运行不新增 Claim；推导/无佐证 Claim 撤回、P6-C 不维持正式。

## 五、推荐增量评估（§2.4，诚实）

- **Lisiecki**：其真实 Event（星海 12-11 黑白键上的舞蹈、深音 12-12 翩跹琴舞）**已在当前 M4 推荐链内**（CLASSICAL/VERIFIED/INCLUDED）。即使能形成归属关联，也只是"新增项目关联"，**无新增可推荐 Event**。
- **Vogler**：星海 12-09 已在 M4 链（out-window 附近）；另以 SZSO 客席出现在「布鲁克纳的浪漫」（已在链）。来源无直接 venue+date → 无 Claim，且不新增可推荐 Event。
- **Eifman**：无真实 Event。
- **12 Cellists / Budapest**：过去窗口 + 无真实 Event → 无任何推荐影响。
- **结论**：**严格 direct-venue 标准下，本批无项目同时满足"形成有效 ownership Claim"与"带来真实新增推荐覆盖增量"**。不因建立关联意愿修改 M4/正式指针。

## 六、真实来源缺口与下一步（诚实）

**缺口**：当前可访问的 Wu 官方来源中——
1. **同句直接 co-locate venue+date** 的巡演文（12 Cellists、Budapest）都是**过去窗口**，且其对应真实 Event 未收录进既有来源存档；
2. 当前推荐窗口内的巡演（Lisiecki、Vogler、Eifman）来源只给窗口/城市或票链，**无逐场次同句 venue+date**，不满足严格归属标准；
3. 既有场馆源存档（星海/深音/NCPA/SHOAC）缺少上述真实巡演场次的 concrete event，无法将直接站 resolve 到 Event。

**下一步最有价值动作（待 Owner 决策，本任务不实施）**：
- 接入当前窗口巡演（Lisiecki/Vogler 等）的**逐场次官方场次页/票务条目**（damai/大麦、剧场官网等）作为可直接 resolve 的真实 Event 供给；仅当其来源同句直接关联 venue+date 时才可落 Claim。
- 对 12 Cellists/Budapest 这类"同句直接但过去窗口"的关联，可作为存量历史关联补全，但无推荐增量价值，非优先。

## 七、边界与合规确认

- 未开发新 Adapter；未新增架构层/数据库/P7；未改 Frozen Core、Event V1.1、M4、正式数据、`current_run`；未自动跨来源合并 Event；未为增加 Link 放宽证据标准。
- 未重复全量审计 / 全量测试（仅跑了与本次相关的 `test_ownership_claim_production.py` 11 项，通过）。
- 只读：探查脚本用临时 SQLite，不触碰正式 DB 与指针。
- `git status`：无已跟踪改动；仅新增探查脚本 + 预存在未追踪 plan 文件（未触碰）。**未推送，等待 Owner Review。**
