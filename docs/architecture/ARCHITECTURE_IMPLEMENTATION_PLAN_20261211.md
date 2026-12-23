> **历史架构实施方案**  
> 编制日期：2026-12-11。本文保留原始设计意图、规划和决策背景；其中计划和状态不保证仍然有效。实施事实以正式实施报告、Delivery 记录和后续 Owner 决策为准。

# V1 下一阶段架构实施方案（设计稿 v3，未实施）

- **日期**：2026-12-11
- **版本**：v3（本版本含两轮定点修订：v2 修订五组问题；v3 修订 lifecycle 迁移错误 / `last_seen` 与 `last_activity` 区分 / 归类历史追溯 / 版本信息统一，详见下方「v3 修订记录」）
- **状态**：设计供审阅，**未修改任何业务代码 / 测试 / 数据库 Schema / 数据库内容 / 正式数据 / Frozen Core / current_run / delivery 指针**。本轮仅修订方案设计稿，未开始任何代码实施。
- **依据**：`V1_ARCHITECTURE_CONSISTENCY_VERIFICATION_20261211.md` 的验证结论，以及 2026-12-11 审阅修订意见（v1 见本文件历史）。
- **v3 修订记录**：
  1. **修复 lifecycle 迁移错误**：移除 `lifecycle_origin NOT NULL DEFAULT 'NEW'`（其会使既有项目被默认赋 NEW），改为可空列 + 显式回填 `MIGRATED`；给出 SQLite 可执行迁移步骤、旧记录回填 SQL、幂等策略、新旧项目初始化逻辑（见 `1.6` / `1.7`）。
  2. **区分 `last_seen` 与 `last_activity`**：明确 `last_seen`=系统观察时间、`last_activity`=有来源依据的实际活动时间；单独 `last_seen` 不得作为 ACTIVE 归类依据；近期活动按实际活动时间判断，不得按抓取时间判断（见 `1.6` / `1.7`）。
  3. **补充归类历史追溯**：从 NULL 归类为 ACTIVE/INACTIVE 时，利用既有 `project_changes`（含 detail）记录归类时间/迁移来源/证据类型/证据实际时间/归类结果（见 `1.7`）。
  4. **版本信息统一为 v3**（本段）。
- **原则**（沿用）：
  - 不重新审计本轮已验证内容；不重复设计已确定的证据规则；
  - 不把关系层（`cross_source_matching`/`candidate_index`）与派生审计层（`quality`/`freshness`）当作事实层；
  - 不提前修改 Event 主链 / Frozen Core / `recommend` / `recommendation_filter`；
  - 全部新实现走**只读旁路不可变层**或**独立自有 SQLite**，与权威数据隔离；
  - 最小必要、不增加微服务 / 独立基础设施 / 不必要抽象层。
- **未定项约定**：凡尚未确定的参数（如确认门槛的具体独立证据数量、时效具体天数）一律标注 **【待真实样本验证】** 或 **【待 Owner 决策】**，不擅自定案。

---

## 0. 核心概念与贯穿性定义

为避免 P1–P5 语义冲突，先统一下列贯穿性概念（后续各阶段均引用）：

- **Discovery Identity**：同一来源内容或公告的**稳定身份**（如一个新闻文章、一个公告页的唯一标识）。不随重复抓取 / 页面版本变化而改变。
- **Discovery Version**：该内容在某次修订后的**具体版本**（内容变化即为新版本，归属同一 Identity）。
- **Observation**：系统在某次运行中**观察到**某个 Discovery Identity / Version 的记录（含 observed_at、源引用）。重复观察只是新增 Observation，不产生新 Discovery。
- **Event**：进入既有 Event Pipeline 的权威具体场次（Frozen Core 定义），本方案**只引用、不修改**。
- **Relation（关系）**：仅允许出现在候选层或正式关联层；正式关联必须有有效 Claim 支撑，候选层可保留不确定性。低置信关系（POSSIBLE / SAME_EVENT）绝不在本方案内自动合并或升级。

> 术语边界：本方案中"Claim / Observation / Assessment"三者为三个不同实体（P2/P3 详述），不混用；"实际观察"与"状态变化"是两个不同概念（P1 详述）。

---

## 0.1 实施排序与依赖

| 优先级 | 项 | 目标 | 依赖 |
|---|---|---|---|
| P1 | Project Lead 历史保留与生命周期 | 追加式历史 + 三态生命周期 + 城市 Stop 观察/成熟度正确语义 | 无 |
| P2 | Evidence Claim 持久化 | Discovery Identity/Version + Observation + 独立不可变 Claim + 撤回/纠错/替代 | P1 的追加历史模式可作参考 |
| P3 | Fact Assessment | 可配置字段门槛 + Predicate 级时效 + 不可变评估历史 | P2 |
| P4 | Project Lead ↔ Event Many-to-Many | 正式关联(须有 Claim) 与候选关联(可含不确定性) 分工 + 多对多 | P1 项目键、P2 Claim id |
| P5 | Discovery 统一与香港覆盖 | Source Capability / Discovery Result / Coverage Status 三概念分离 + 香港真实覆盖 | P2 之上语义统一 |

> 依赖链：P1→P2→P3 纵向；P4 复用 P1 项目键与 P2 Claim id；P5 为收尾统一。各 P 独立交付、不阻塞现行运行主链。

---

## P1. Project Lead 历史保留与生命周期

### 1.1 问题（本轮已确认）
- `wu_project_lead.py` `ProjectTrackerStore.upsert`（:440-463）与 `_PROJECT_SCHEMA`（:406-418）只保留 `current` JSON，**整字典覆盖**、无历史；真实 DB 全 `first_seen==last_seen`（单轮，无跨轮实证）。
- 无项目级生命周期状态机；只有 per-city `STAGE_ANNOUNCED / STOP_CONFIRMED`。

### 1.2 生命周期三状态语义

| 状态 | 语义 | 规则类型 | 自动判定 |
|---|---|---|---|
| **ACTIVE** | 存在**近期有效活动证据**，项目仍在推进 | Adaptive | 新发现有近期活动 → 默认 ACTIVE（**不得默认 INACTIVE**） |
| **INACTIVE** | 暂时没有近期活动，但无明确证据证明已结束 | Adaptive | 可因"长时间无新有效活动"进入，但属观察性提示，**不是** CLOSED 依据 |
| **CLOSED** | 有**明确依据**证明已结束 / 被明确撤回 / 取消 | **Explicit** | 仅当有明确依据才设置；**永不自动 CLOSED** |

硬性规则：
- 新发现且近期有活动的项目不能默认 INACTIVE。
- 无更新、抓取失败、页面不可访问、某城市本轮未出现，**均不能自动将项目关闭**。
- INACTIVE 不得仅因长期无更新自动转为 CLOSED。
- CLOSED 与重新开放（REOPENED）都必须有明确操作依据，并**保留历史**。
- **ACTIVE → INACTIVE 自动转换在 Owner 明确确认阈值前保持禁用**（见 1.3 转换表注）；不得通过代码默认值、定时任务或隐式规则绕过该禁用。
- **既有项目迁移不得无条件标记为 ACTIVE**（见 1.6 / 1.7 迁移规则）：只能依据可验证的活动证据归类，无法判断的保留"待分类"（迁移过渡态），不得伪造历史活动证据。

### 1.3 状态转换表

| 转换 | 触发证据 | 自动? | 依据要求 | 历史记录 |
|---|---|---|---|---|
| 首次发现 → ACTIVE | 首轮解析出近期活动（有窗口 / 有城市 Stop 证据） | 是（默认 ACTIVE） | 首轮观察即可 | 写一条 `first_seen` + 首次 `project_changes`（见 1.5） |
| 首次发现 → INACTIVE | 首轮仅公告、无任何近期活动 / Stop 证据 | 是（默认，仅当无近期活动） | 无近期活动证据 | 写首次 `project_changes`，状态 INACTIVE |
| 既有项目迁移 → ACTIVE / INACTIVE | 迁移时依据既有项目**可验证的活动证据**（历史 `current` 中的窗口 / 已确认 Stop / last_activity）分类 | 是（按证据） | 必须有可验证证据；证据不足 → 保留"待分类"（见 1.7） | 迁移归类写 `change_kind='ACTIVE'`/`'INACTIVE'`（带 `MIGRATED` 标记）或保持待分类 |
| ACTIVE → INACTIVE | 超过阈值无新有效活动（【待 Owner 决策】阈值 N 天）；**无更新≠结束** | **暂禁用**（见下注） | 阈值未定，不启用；仅实现机制与可配置参数 | 启用后写 `change_kind='INACTIVE'`；禁用期间不产生 |
| INACTIVE → ACTIVE | 出现新的有效活动 / 明确的新证据（观察到新 Stop 或窗口更新） | 是（按证据） | 有新活动证据 | 写 `change_kind='ACTIVE'`（INACTIVE→ACTIVE） |
| ACTIVE / INACTIVE → CLOSED | 来源撤回、明确取消公告、项目明确结束 | **否（仅显式）** | 必须有明确依据，写 `lifecycle_reason` | 写 `change_kind='CLOSED'` + reason |
| CLOSED → ACTIVE（REOPENED） | 明确重新开放依据（撤回的公告恢复 / 取消撤销 / 新确认活动） | **否（仅显式）** | 必须有明确依据 | 写 `change_kind='REOPENED'` + reason |

> **ACTIVE → INACTIVE 自动转换——待 Owner 决策，暂禁用**：
> - 阈值天数（N）尚未由 Owner 确认 → **【待 Owner 决策】**。
> - 在 Owner 确认前：**可以实现**状态转换机制与可配置参数（`predicate_tiers`/阈值常量/读配置入口），但**不得**自行设置默认天数，**不得启用自动 ACTIVE → INACTIVE**，也**不得**通过代码默认值、定时任务或隐式规则绕过该限制。
> - 该转换规则处于**待 Owner 决策状态**；未启用期间，INACTIVE 仅能由"新项目无近期活动"或"既有项目迁移归类"按证据进入，不能由 ACTIVE 自动降入。
> - 其余生命周期语义维持已确认规则：INACTIVE = Adaptive，CLOSED = Explicit（永不自动 CLOSED）。

### 1.4 城市 Stop 观察与成熟度规则（修正）

将"观察到什么"（观察）与"判断成熟度"（状态变化）分离。每城市单独记录本轮观察结果，并只在满足条件时改变成熟度：

| 观察结果 | 含义 | 对成熟度的影响 |
|---|---|---|
| `OBSERVED_CONFIRMED` | 本轮观察到该城市 Stop 的正面确认证据 | 维持 / 提升 该城成熟度（→STOP_CONFIRMED） |
| `OBSERVED_ANNOUNCED` | 本轮观察到项目公告仍提及该城市（无逐场确认） | 维持 ANNOUNCED，不降低 |
| `NOT_OBSERVED` | 本轮**没有观察到**该城市 Stop | **保留历史成熟度，不代表事实失效**；不删除该城记录，不自动 REGRESS |
| `SOURCE_CORRECTED` | 来源**明确纠正**了此前发布的信息（来源侧纠错） | 记录来源纠错（来源侧），作为可查事件，改为按纠错后的观察处理 |
| `REGRESS` | **存在明确反证**，足以证明原阶段判断不再成立 | 仅此条件下允许降级；页面缺失/抓取失败/未观察/来源滚动移除旧内容，**都不能**单独构成 REGRESS |

关键约束：
- 来源滚动移除旧内容、页面缺失、抓取失败、某城市本轮未出现 → 一律 `NOT_OBSERVED`，**保留历史成熟度**。
- `REGRESS` 仅在有明确反证时使用；P1 尚无 P2 Claim 系统，因此 **P1 只能记录来源观察与变化，不得把普通观察记录伪装成"事实级反证"**。反证的判据门槛见 P3（评估层落地后由 P3 判定；P1 阶段 REGRESS 仅记录来源明确给出的反证，不由"未观察到"推断）。

### 1.5 历史与数据更新模型（追加式、不可变历史）

`project_changes` 采用**追加式**历史，不覆盖旧历史；实际观察与状态变化分开记录：

```sql
-- 追加式状态变化历史（每个项目每次状态/成熟度变化一行，append-only）
CREATE TABLE IF NOT EXISTS project_changes (
    seq         INTEGER PRIMARY KEY AUTOINCREMENT,
    key         TEXT NOT NULL,          -- 项目 key（同 project_leads.key）
    observed_at TEXT NOT NULL,          -- 本次运行时间
    change_kind TEXT NOT NULL,          -- 'FIRST_SEEN'|'ACTIVE'|'INACTIVE'|'CLOSED'|'REOPENED'
                                        -- |'CITY_ANNOUNCED'|'CITY_CONFIRMED'|'SOURCE_CORRECTED'|'REGRESS'|'WINDOW_CHANGE'
    field       TEXT NOT NULL,          -- 'lifecycle' | 'city_maturity.<city>' | 'window' | 'source_url' ...
    before      TEXT,                   -- JSON 旧值（首次或新增城市可为 NULL）
    after       TEXT                    -- JSON 新值
);

-- 每次运行的实际观察记录（观察 ≠ 状态变化；仅记录"本轮观察到什么"，不作覆盖）
CREATE TABLE IF NOT EXISTS project_observations (
    obs_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    key         TEXT NOT NULL,
    observed_at TEXT NOT NULL,
    city        TEXT,                   -- 关联城市（或 NULL=项目级观察）
    obs_kind    TEXT NOT NULL,          -- 'OBSERVED_CONFIRMED'|'OBSERVED_ANNOUNCED'|'NOT_OBSERVED'|'SOURCE_CORRECTED'|'REGRESS'
    detail      TEXT                    -- 附加说明（如来源给出的纠错/反证内容）
);
```

规则：
- **首次发现也必须形成历史记录**（`change_kind='FIRST_SEEN'` + 首次 city 状态的 `CITY_*`）。
- **实际观察与状态变化是两个概念**：观察写 `project_observations`（记录"本轮看到了什么"）；只有真正变化才写 `project_changes`（状态变化）。未观察到的城市不走 `NOT_OBSERVED` 之外的变化、**不得从历史删除**。
- 当前项目状态可更新（`project_leads.current` 反映最新投影），**历史事件不可变**（追加、不覆盖、不删除）。
- `city_maturity` **按城市合并更新**，不能整份字典覆盖 —— 避免某一轮只发现部分城市时丢失其他城市的成熟度。实现：对每城市独立 compare-and-write，未出现城市不写（保留旧值），仅在 REGRESS 时才显式降级并留痕。

### 1.6 数据模型（`project_leads` 增列）

```
lifecycle           TEXT                     -- ACTIVE|INACTIVE|CLOSED；可空：NULL=待分类（迁移过渡态或首次证据未定）
lifecycle_reason    TEXT                     -- CLOSED / REOPENED / 迁移归类 必填；其余可空
last_activity       TEXT                     -- 最近一次有效活动时间（有来源依据支持的项目实际活动时间，非观察时间）
lifecycle_origin    TEXT                     -- 'NEW'（首次发现归类的项目）| 'MIGRATED'（既有项目迁移归类）| 'REOPENED'；可空=NULL（待分类/未定）
```

**关键修正（相对 v2）**：
- **不使用 `NOT NULL DEFAULT 'ACTIVE'`**。该默认会让所有既有历史项目被无条件标记 ACTIVE，与"ACTIVE 必须有近期有效活动证据"语义冲突。
- 新项目：由首次发现证据按 1.3 初始化入 ACTIVE 或 INACTIVE；首轮证据未定前可短暂为 NULL（待分类），由后续增量归类。**不默认 ACTIVE**。
- 既有项目迁移：见 1.7，依据可验证证据归类；证据不足时保持 `lifecycle=NULL`（待分类）＋ `lifecycle_origin='MIGRATED'`；**不得伪造历史活动证据**、不得无条件 ACTIVE。
- 不新增正式生命周期状态：「待分类」是迁移过渡态（`lifecycle=NULL`），不是第 4 种正式状态。

**`last_seen` 与 `last_activity` 的语义区分（不得混用）**：
- `last_seen`：**系统观察时间**——最近一次抓取/观察该项目轮次的墙钟时间。它只说明"我们什么时候看过它"，不是项目活动证据。
- `last_activity`：**有来源依据支持的项目实际活动时间**——项目内容实际发生/更新的时间（如公告窗口起止、已确认 Stop 日期中可支撑的时间锚点），必须能从来源数据验证。
- **单独的 `last_seen` 不得作为 ACTIVE 迁移归类依据**；`last_seen` 的推进（本仓库反复抓取旧公告）也**不得**被当作"刷新了项目活动时间"。
- 近期活动窗口是否成立，须根据 `last_activity`（实际活动时间）判断，**不得**根据最近抓取时间（`last_seen`）判断。
- 初始化 / 迁移归类 `lifecycle_origin`：`NEW` 由应用层在新建项目首次发现归类时显式写入；`MIGRATED` 由迁移回填显式写入；**均不依赖 DB 列默认值**。

### 1.7 迁移兼容性（既有项目生命周期归类）

**迁移步骤（对既有 32 行库，SQLite 可执行，幂等）**：

> 幂等策略：**不依赖列默认值**完成归类（见下）；逐列 `ALTER` 前先检查目标列是否已存在（查 `PRAGMA table_info(project_leads)`），仅对缺失列执行 `ALTER TABLE ... ADD COLUMN`，避免重复 ADD 报错。`ALTER TABLE ... ADD COLUMN` 无法用 `IF NOT EXISTS`，故用应用层/脚本按 `PRAGMA` 守卫实现幂等。

```sql
-- ① 逐列 ADD（全部可空，无任何 NOT NULL DEFAULT 业务默认值）——避免既有行被默认值无条件赋值
ALTER TABLE project_leads ADD COLUMN lifecycle TEXT;            -- 可空：NULL=待分类
ALTER TABLE project_leads ADD COLUMN lifecycle_reason TEXT;
ALTER TABLE project_leads ADD COLUMN last_activity TEXT;        -- 实际活动时间，非观察时间
ALTER TABLE project_leads ADD COLUMN lifecycle_origin TEXT;     -- 可空：不用 DEFAULT 'NEW'，避免既有行误赋 NEW

-- ② 回填 lifecycle_origin='MIGRATED'（旧记录全部为既有项目，按行显式回填，不靠列默认值）
UPDATE project_leads
   SET lifecycle_origin = 'MIGRATED',
       lifecycle_reason = COALESCE(lifecycle_reason, 'MIGRATED')  -- 迁移归类依据见下方"ACTIVE 证据判定"
 WHERE lifecycle_origin IS NULL;

-- ③ 按证据归类（依据"有来源支持的实际活动时间"判定，见下方"ACTIVE 证据判定规则"）
--    仅对"能由既有 current 中窗口 / 已确认 Stop 验证实际活动时间且仍在近期窗口内"的项目置 ACTIVE；
--    余者保持 lifecycle=NULL（待分类），不默认 ACTIVE/INACTIVE。
--    （具体判定在应用层遍历 current 执行；此段为意图示例，不在此写死 SQL 具体 WHERE）
```

**新旧项目的初始化逻辑**：
- **新项目**（迁移后新发现）：在首次发现归类时由应用层显式写入 `lifecycle_origin='NEW'`，并按 1.3 将 `lifecycle` 置 ACTIVE 或 INACTIVE（依据首次发现的实际活动证据，不默认 ACTIVE）；不可靠时暂为 NULL。**不依赖列默认值**。
- **既有项目**（迁移）：全部先显式回填 `lifecycle_origin='MIGRATED'`（步骤②），再按证据归类；无法确认活动时间的保持 `lifecycle=NULL`。
- **绝不**让任何记录依靠 `ADD COLUMN` 的 `DEFAULT` 得到 `NEW` 或 `ACTIVE`。

**ACTIVE 证据判定规则（迁移/增量统一，不得用 last_seen）**：
- 唯二可支撑 ACTIVE 的证据：
  1. 既有 `current`（或增量观察）中的**活动窗口**，且其实际活动时间落在近期窗口内（按实际活动时间判断）；
  2. **已确认 Stop**（该城市具体场次得到确认形成的锚点），且其实际时间落在近期窗口内。
- 单独 `last_seen`（最近抓取/观察时间）**不构成** ACTIVE 迁移归类依据；`last_seen` 距今近只能说明"最近看过"，不能说明"最近有活动"。
- 无法从既有 `current` 验证出确定实际活动时间的项目 → 保持 `lifecycle=NULL`（待分类）。
- **不得**通过重新抓取旧公告来刷新/构造 `last_activity`；`last_activity` 只能来自来源给定的实际活动时间锚点。
- 近期窗口的具体天数沿用 1.3 的【待 Owner 决策】阈值；在阈值未定前，迁移归类只做"能验证其在近期窗口内"的判定，不启用 ACTIVE→INACTIVE 自动转换。

**迁移后的数据约束**：
- `lifecycle` 取值仅 `ACTIVE` / `INACTIVE` / `CLOSED` / `NULL(待分类)`；`NULL` ≠ 新正式状态（迁移过渡态）。
- `lifecycle_origin` 取值 `'NEW'` / `'MIGRATED'` / `'REOPENED'` / `NULL(待分类)`。
- `lifecycle='CLOSED'` 时 `lifecycle_reason` 必填；`lifecycle_origin='MIGRATED'` 且归类为 ACTIVE/INACTIVE 时，`lifecycle_reason` 记录迁移依据。
- **约束**：任何既有项目**不得因 `ALTER TABLE` 默认值被置为 ACTIVE 或 NEW**；ACTIVE 只能由可验证实际活动证据归类。
- 迁移后 `list_projects` 兼容缺列与 NULL。

**归类历史追溯（从 NULL 归类为 ACTIVE/INACTIVE 时必须可追溯）**：
- 使用既有 `project_changes` 的字段承载，不新增表：归类时写一条 `change_kind='ACTIVE'`（或 `'INACTIVE'`），并在 `detail`（JSON）中记录：
  - **归类时间**：该条 `project_changes` 的写入时间；
  - **迁移来源**：`lifecycle_origin`（此处为 `'MIGRATED'`）+ 来源侧 discovery/current 引用；
  - **采用的证据类型**：`window` / `confirmed_stop`（或 `none/insufficient`）；
  - **证据对应的实际时间**：所依据窗口/ Stop 的实际活动时间（非抓取时间）；
  - **归类结果**：`ACTIVE` / `INACTIVE` / `PENDING`(保持 NULL)。
- 即要求：任何从 NULL → ACTIVE/INACTIVE 的转换，都能凭 `project_changes` 反查"何时、因何迁移来源、采用何种证据、证据实际时间、归类结果"。

**待分类项目的后续归类条件（在增量处理中完成）**：
- 迁移后 `lifecycle IS NULL AND lifecycle_origin='MIGRATED'` 的项目，在下一次真实运行中：
  1. 若观察到近期有效活动（窗口 / 新 Stop，按实际活动时间判定）→ 归类 `ACTIVE`，写 `change_kind='ACTIVE'` + `lifecycle_origin='MIGRATED'` + 追溯 detail（见上）。
  2. 若确认无近期活动且无结束证据 → 归类 `INACTIVE`，写 `change_kind='INACTIVE'` + 追溯 detail。
  3. 仍无足够证据 → 保持待分类（`lifecycle=NULL`），**不伪造证据、不默认 ACTIVE**，等待更多轮观察。
- 该归类是**增量、证据驱动**的，不是一次性默认填充。

**其余迁移规则**：
- 既有 `current` 不做追溯改写（不伪造历史）；迁移不写入任何既有正式数据 / 不读核心库。

### 1.8 真实样本验证方式（隔离，不重建正式数据）
隔离临时目录复跑 `run_wu_project_lead.py` 两轮，验证：① `first_seen` 保留、`last_seen` 推进；② 首次发现写入 `FIRST_SEEN` 历史；③ 城市阶段变化写入 `project_changes`、观察写入 `project_observations` 且分离；④ 某城市本轮未出现 → 成熟度保留、仅 `NOT_OBSERVED`、无 REGRESS；⑤ 来源明确反证 → `REGRESS` + 留痕；⑥ 人工 `close(reason)` / `reopen()` 产生 CLOSED/REOPENED + 历史；⑦ city_maturity 部分城市消失不丢其他城市。**【规则 ③—⑥ 的具体触发/阈值在有真实样本前标注待验证】**

### 1.9 与 Frozen Core 隔离
- 只碰项目自有库；不 import Event / `sqlite_store` / Frozen Core；新增仅 stdlib + `json`/`sqlite3`。

---

## P2. Evidence Claim 持久化

### 2.1 定位
- 验证确认仓库**无任何 Claim / Evidence / Fact 持久化**。P2 首次落地独立不可变 Claim 层，但**不做**字段级门槛（P3）、**不做**事实确认（主链职责）；P2 只记录"来源对某谓词的主张"及独立性。
- **严禁**把 `cross_source_matching` 的匹配原因字符串、`observations` 快照、`quality` 结果包装成 Claim。

### 2.2 三概念分离（核心修订）

| 概念 | 定义 | 身份键 | 是否可重复 |
|---|---|---|---|
| **Discovery Identity** | 同一来源内容/公告的稳定身份 | `source + discovery_id`（公告/文章稳定 id，如 URL 规范化后或公告主键） | 唯一 |
| **Discovery Version** | 该内容某次修订后的具体版本 | `discovery_id + version_no`（内容变化则 version 递增） | 一 Identity 多 Version |
| **Observation** | 某次运行观察到某 Identity/Version 的记录 | `obs_id`（自增） | 可无限追加 |

> **不得**用 `source_url + observed_at` 作为 Discovery Identity —— 否则同一公告每次重复观察都会被误判为新 Discovery。正确做法：Identity 用稳定 `discovery_id`（来源侧公告/文章稳定键），版本用 `version_no`（内容变化才递增），观察单独追加为 Observation。

> **P2 职责边界（修订要求，P2 实施前须落实）**：
> - **`content_hash` 原则上属于 `discovery_versions`，Identity（`discoveries` 表）不保存可变的版本内容指纹**。内容变化 → 新 `version_no` 及对应 `content_hash`，Identity 保持稳定；据此判断"同一公告改版"（新版本）而非"新发现"。
> - **Discovery Identity / Discovery Version / Observation 职责边界**：
>   - Identity = 这条内容/公告是谁（稳定身份）；
>   - Version = 这条内容某一次修订的具体样子（内容指纹/内容状态所在）；
>   - Observation = 系统某次运行实际看到了哪个 Identity/Version（时间戳 + 源引用，可无限追加）。
>   - 三者不可混用：Identity 不存版本内容、Observation 不当作新 Identity、Version 不当作覆盖 Identity。

### 2.3 模块边界与数据模型
- 新增只读旁路模块 `chordins_core/pipeline/evidence_claim.py` + 独立自有 `evidence_claims.db`；不接 Event 主链 / `sqlite_store` / M4；不新增 CLI（除非有消费方）。

```sql
-- ① Discovery Identity + Version
CREATE TABLE IF NOT EXISTS discoveries (
    discovery_id   TEXT PRIMARY KEY,     -- 稳定身份（source + 来源侧公告/文章稳定键），不随内容版本变化
    source         TEXT NOT NULL,
    canonical_url  TEXT NOT NULL,        -- 规范化来源内容 URL（稳定）
    created_at     TEXT NOT NULL
    -- 注意：Identity 不保存内容指纹 content_hash；
    --       版本化内容指纹隶属于 discovery_versions（见下表与 2.2 修订说明）
);
CREATE TABLE IF NOT EXISTS discovery_versions (
    discovery_id TEXT NOT NULL,
    version_no   INTEGER NOT NULL,
    content_hash TEXT,                   -- 该版本内容指纹（可变版本指纹只在此表，不属 Identity）
    captured_at  TEXT NOT NULL,
    PRIMARY KEY (discovery_id, version_no)
);

-- ② Observation（单独记录，不与 Claim 混淆）
CREATE TABLE IF NOT EXISTS observations (
    obs_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    discovery_id  TEXT NOT NULL,
    version_no    INTEGER,
    observed_at   TEXT NOT NULL,
    source        TEXT NOT NULL,
    note          TEXT
);

-- ③ 不可变 Claim（原始事实主张；值锁定；观察与撤回在别处表达）
CREATE TABLE IF NOT EXISTS evidence_claims (
    claim_id      TEXT PRIMARY KEY,      -- sha1(确定性规范化：source+discovery_id+version+predicate+subject_uri)
    source        TEXT NOT NULL,
    discovery_id  TEXT NOT NULL,         -- 引用 discoveries.discovery_id（稳定身份）
    version_no    INTEGER NOT NULL,      -- 引用 discovery_versions（具体版本）
    predicate     TEXT NOT NULL,         -- 'event_date'|'venue'|'artist'|'ticket_status'|'cancelled'|'program'|'start_time'
    subject_uri   TEXT NOT NULL,         -- 指向对象（项目 key / 候选 ref / 未来 event_id 占位）
    object_json   TEXT NOT NULL,         -- 谓词值（**不可变**）
    independence  TEXT NOT NULL,         -- INDEPENDENT | DERIVED | UNKNOWN
    derived_from  TEXT,                  -- 同公告派生 → 指向同一 discovery_id；跨源独立=NULL
    first_seen    TEXT NOT NULL
);

-- ④ 追加式撤回记录（表达撤回，不修改原 Claim）
CREATE TABLE IF NOT EXISTS claim_withdrawals (
    withdrawal_id INTEGER PRIMARY KEY AUTOINCREMENT,
    claim_id      TEXT NOT NULL,         -- 指向被撤回的 Claim（不删除、不修改原 Claim）
    reason        TEXT NOT NULL,         -- 撤回依据（来源撤回内容 / 纠错）
    withdrawn_at  TEXT NOT NULL,
    withdrawn_by  TEXT NOT NULL          -- LOCAL（仅该来源该 Claim） | EXPLICIT（明确纠错）
);

-- ⑤ Claim 之间的关系（纠错 / 替代）
CREATE TABLE IF NOT EXISTS claim_relations (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    from_claim    TEXT NOT NULL,
    to_claim      TEXT NOT NULL,
    relation      TEXT NOT NULL,         -- 'CORRECTS' | 'SUPERSEDES'
    reason        TEXT,
    created_at    TEXT NOT NULL
);
```

### 2.4 Claim 不可变性（解决 v1 冲突）
- **原始事实主张内容不可变**：`object_json`、`predicate`、`subject_uri`、`discovery_id/version`、`independence` 写入后不可改（`evidence_claims` 无 last_seen / is_withdrawn 可变列）。
- **重复观察**通过 Observation（②表）表达，不更新 Claim。
- **来源撤回**通过追加式撤回记录（④表）表达，不删除原 Claim；撤回只影响其**明确指向的来源或 Claim**，不自动影响其他来源的 Claim，也**不自动取消 Event**（Local 语义）。
- 不再在 Claim 上更新 `last_seen`/`is_withdrawn`/`withdrawn_at`（v1 的字段已移除，语义冲突消除）。

### 2.5 纠错与替代关系（来源纠错 vs 事实变化 vs 系统误判）
- 来源对同一 Discovery 的**内容修订**：表现为新 `version_no`（同 Identity 新版本），据此生成新 Claim，并用 `claim_relations` 记录：
  - `CORRECTS`：新 Claim **明确纠正**旧 Claim 中的错误值（来源纠错）。保留新旧 Claim 及依据。
  - `SUPERSEDES`：新 Claim 在语义上**替代**旧 Claim（如事实变化，值合法演进）。保留新旧 Claim 及依据。
- 区别：
  - **来源纠错（SOURCE_CORRECTED）**：来源自己改错 → 新版本 Claim `CORRECTS` 旧 Claim。
  - **事实变化（事实真实改变）**：来源同一公告/新观察给出新值 → 新 Claim `SUPERSEDES` 旧 Claim。
  - **系统误判**：非来源问题，是解析/判定错误 → 由 P3 重新评估处理（`reason_kind`），不新建来源 Claim 冒充来源纠错。
- **不能**只通过"撤回旧 + 新建新"表达纠错/替代：必须保留 `claim_relations` 中的 CORRECTS/SUPERSEDES 关系与依据。

### 2.6 持久化 / 增量 / 迁移 / 隔离
- 增量：以 `(source, discovery_id, version_no, predicate, subject_uri)` 稳定键去重 claim；重复观察只追加 Observation。
- 迁移：全新库，无历史迁移；不接触既有任何库。
- 隔离：只读旁路自有库；不 import Event / `validate` / Frozen；不写推荐链。

### 2.7 真实样本验证方式（隔离只读）
用已有真实运行产物构造最小样本：① 同公告多字段 → 多条 Claim 且 `derived_from` 指向同一 `discovery_id`、`independence=DERIVED`；② 不同来源同谓词同值 → `INDEPENDENT`；③ 同一公告重复抓取 → 只追加 Observation，不新增 Identity/Claim；④ 来源改版 → 新 version + `CORRECTS`；⑤ 来源撤回 → 追加 withdrawal 且 Event 不动。**【具体 sample 集待真实样本确定后补充】**

### 2.8 Frozen Core 隔离
- 只读旁路自有库；不 import Event / Frozen；不写推荐链。P2 阶段不接主链，不产生任何"已确认事实"。

---

## P3. Fact Assessment（字段级门槛 + Predicate 级时效 + 不可变评估历史）

### 3.1 定位
- 在 P2 Claim 之上构建只读"事实评估"：对多个（可能冲突/过时）Claim 产出字段级门槛评估与谓词级时效评估，**保留不可变评估历史**，允许新证据重评。
- **不是**重写主链 latest-wins：P3 是独立只读评估视图，输出评估记录，**不上写** `sqlite_store` / 权威 Event。

### 3.2 模块边界
- 新增 `chordins_core/pipeline/fact_assessment.py`（只读评估器）+ 并入 `evidence_claims.db` 的评估表；不触碰 `sqlite_store.py`（其中 latest-wins 为最终投影，不改）。

### 3.3 数据模型（含 v1 缺失字段补齐）

```sql
-- 字段级确认门槛（可配置；具体数量待真实样本验证后确定，本表只是承载规则）
CREATE TABLE IF NOT EXISTS confirmation_rules (
    predicate     TEXT PRIMARY KEY,
    tier          TEXT NOT NULL,         -- LONG | MEDIUM | SHORT | CANCEL
    min_independent INTEGER,             -- 所需 INDEPENDENT 证据数（【待真实样本验证】，不写死）
    require_independent_only INTEGER NOT NULL DEFAULT 1,  -- 是否仅认 INDEPENDENT（DERIVED 不计）
    notes         TEXT
);

-- predicate 时效策略（可配置）
CREATE TABLE IF NOT EXISTS predicate_tiers (
    predicate   TEXT PRIMARY KEY,
    freshness_kind TEXT NOT NULL,        -- LONG | MEDIUM | SHORT | CANCEL（见 3.4）
    max_age_days INTEGER,                -- 供 SHORT/MEDIUM 参考（【待 Owner 决策】具体天数）；LONG 无
    stale_action TEXT NOT NULL           -- 'keep'（保留，需反证才降级）| 'recheck_window'（仅提示重查）
);

```sql
-- 事实评估（每次评估一条新记录；**历史不可变**）
-- 注意：本表建在 evidence_claims.db；新建库用下方 CREATE TABLE，
--       若该库已存在旧版表，则用单独 ALTER 迁移（见 3.3 迁移说明），二者分开。
CREATE TABLE IF NOT EXISTS fact_assessments (
    assess_id       TEXT PRIMARY KEY,    -- 主键仅在此处声明一次（无重复声明）
    subject_uri     TEXT NOT NULL,
    predicate       TEXT NOT NULL,
    value           TEXT NOT NULL,       -- 评估后当前可接受值
    state           TEXT NOT NULL,       -- 评估状态：CONFIRMED | PROBABLE | UNKNOWN | CONFLICTED（与确认等级分离，见下）
    confirmed_level INTEGER NOT NULL,    -- 确认程度（达到的独立证据门槛数值），见下方定义
    reason_kind     TEXT NOT NULL,       -- 'normal'|'source_corrected'|'fact_change'|'system_reclassified'|'retraction'
    based_on_claims TEXT NOT NULL,       -- 引用的 claim_id 列表（JSON array），有据可查
    assessed_at     TEXT NOT NULL,
    evidence        TEXT,                -- 评估依据说明
    superseded_by   TEXT                 -- 本评估被后续哪个评估替代（重评时由新记录回填；见 3.6）
);
```

**新库初始化 vs 既有库 ALTER（分开）**：
- 全新库：直接 `CREATE TABLE ... fact_assessments( ... superseded_by TEXT ... )`（上述完整定义）。
- 既有库已有旧版 `fact_assessments`（如含 `supersedes` 列）：请用**独立的 ALTER 迁移**，例如 `ALTER TABLE fact_assessments ADD COLUMN superseded_by TEXT;`（若旧列缺失才 ADD），并视需要保留/弃用旧 `supersedes` 列——**不要把 CREATE 与 ALTER 混在同一段执行**，避免对已存在表重复建表或重复声明主键报错。实际以目标 SQLite 版本下迁移测试为准。

**确认程度（`confirmed_level` 数值定义）——只表达"达到多少独立证据门槛"，不含 CONFLICTED**：
- `0 = UNKNOWN`：无足够证据。
- `1 = PROBABLE`：有 DERIVED 或弱证据，未达独立门槛。
- `2 = CONFIRMED`：达到该 predicate 的 `min_independent` 独立证据门槛。
（数值仅示意分级；最终分级与门槛在真实样本验证后由 Owner 确认。）

**评估状态（`state` 字段，与确认等级分离）**：
- `CONFIRMED` / `PROBABLE` / `UNKNOWN` / `CONFLICTED`。
- **`CONFLICTED` 是评估状态，不是高于 CONFIRMED 的确认等级**：它描述"存在冲突、当前无法裁决"这一**评估情形**，不代表确认程度更高；一个 CONFLICTED 的评估其 `confirmed_level` 仍只反映达到了多少独立证据门槛（如 2），但 `state=CONFLICTED` 表示该程度下结论不一致、未可采信。
- 确认程度（数值门槛轴）与评估状态（state 轴）是两个正交维度，分开表达。（具体是否需要 4 状态或可精简，**留待真实样本验证**模型后由 Owner 确认。）

**`reason_kind` 取值与语义**：
- `normal`：常规评估（无纠错/变化）。
- `source_corrected`：来源纠正（对应用 P2 `CORRECTS`）。
- `fact_change`：事实真实变化（对应用 P2 `SUPERSEDES`）。
- `system_reclassified`：系统此前判定有误，重新归类（非来源问题）。
- `retraction`：来源撤回（对应 P2 withdrawal），评估据此降级，**不删除 Event**。

**Assessment ↔ Claim 引用**：`based_on_claims` 引用 `evidence_claims.claim_id`；若某依赖 Claim 被撤回或纠错，依 `claim_relations` / `claim_withdrawals` 找出影响，触发该 subject 重新评估。

**冲突触发重评**：当同一 `(subject_uri, predicate)` 出现 ≥2 个 `INDEPENDENT` 且值冲突时 → 生成新评估（`state=CONFLICTED`）；重评不修改旧评估（见 3.6）。

### 3.4 Field 级确认门槛（可配置，不定死数量）
- 门槛放在 `confirmation_rules` 表承载，可配置；`min_independent` 具体值【**待真实样本验证**】，本方案**不写死**"≥1"（v1 写死需移除/降级为占位）。
- 当前定性方向（仅方向，非最终规则）：
  - `venue` / `event_date` / `artist`：身份/结构类，需独立证据、时效 LONG。
  - `program` / `start_time`：内容类，需独立证据、时效 MEDIUM。
  - `ticket_status`：**易变**，时效 SHORT（需短窗口新鲜度）。
  - `cancelled`（明确取消公告）：**有明确事实依据的取消信息**，时效 **CANCEL/LONG** —— 不能仅因时间过去就自动失效；只要来源明确公告取消，就应保留为取消事实，除非被明确反证（如取消撤销）。

### 3.5 Predicate 级时效（替代统一 TTL，区分 SHORT 与明确取消）
- 不使用统一 TTL；`freshness.py` 的 `DEFAULT_MAX_AGE_DAYS=30` 仅保留作派生提示，不作事实判定。
- `ticket_status`（SHORT）：短窗新鲜度是其确认条件之一；超窗仅触发"重查提示"（`recheck_window`），不自动改值、不自动当作失效。
- `cancelled`（CANCEL）：**明确取消 ≠ 易变票态**；取消事实有来源明确依据，不因时间过去自动失效；仅当有撤销/反证时才有新的评估（`fact_change`）。
- 抓取失败 / 页面不可访问 / 票务信息消失：一律不作为事实失效（沿用 `event_transition` 反例规则）。
- 具体 max_age_days / 每 tier 保留策略【**待 Owner 决策**】。

### 3.6 评估历史不可变 + supersession
- 每次评估生成**新** Assessment 记录；**不修改旧 Assessment**。
- 新旧通过 `supersedes`/`superseded_by` 关联（建议固定用后向 `superseded_by`，前向为冗余可裁——**【待 Owner 决策】**是否保留双向）。
- 每条评估保留：时间（`assessed_at`）、依据（`based_on_claims`+`evidence`）、结论（`value`/`state`/`confirmed_level`）、原因（`reason_kind`），从而能追溯事实判断为何变化。

### 3.7 真实样本验证方式（隔离只读）
- ① 同 source 多字段 → DERIVED → venue 独立不足 → 维持 UNKNOWN；② 两独立源同 venue → CONFIRMED；③ SHORT 票态源过期 → 仅重查提示、不改值（非"最新覆盖"）；④ 明确取消公告 → CANCEL 保留，不因时间失效；⑤ 撤回 → 该 subject 重评降级、Event 不动；⑥ 冲突两独立源 → CONFLICTED 且不按最新覆盖。
- **门槛数量 / 时效天数均以样本结果校准，样本集【待真实样本确定】**。

### 3.8 增量 / 迁移 / 隔离
- 增量：仅对发生 Observation 变化或新增/撤回/纠错 Claim 的 subject 做惰性重评；全量不触发。
- 迁移：全新库；不接触既有库。
- Frozen Core / Event 主链隔离：只读评估视图，任何输出不写 `sqlite_store`。

---

## P4. Project Lead ↔ Event Many-to-Many

### 4.1 定位
- 项目层**无**项目↔场次关联。P4 补齐，但关联的"场次"在项目层**不建 Event**（沿用"线索非 Event"），记录到候选或正式关联。
- **STOP_CONFIRMED（场次身份确认）与"该场次属于某 Project Lead"（项目归属确认）是两个独立判断，必须分别有证据**：某城市场次得到确认，**不自动**证明它属于某个项目。

### 4.2 两表职责分工（消除 v1 职责重复）

| 表 | 职责 | 允许内容 | 是否需 Claim |
|---|---|---|---|
| `candidate_links` | 保存**尚未确认**的候选关系（可含不确定性与待核实原因） | 仅候选、POSSIBLE | 不需要（可含来源线索文本），**永不升级为正式** |
| `project_event_links` | 只保存**已有有效 Claim 支持**的正式关联 | 仅 CONFIRMED | **必须**引用有效 Claim（`evidence_claim_id` 非空且对应 Claim 未撤回） |

### 4.3 数据模型

```sql
-- 候选关联（保留不确定性与待核实原因；不引用正式 Claim）
CREATE TABLE IF NOT EXISTS candidate_links (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    project_key    TEXT NOT NULL,
    event_ref      TEXT,                 -- 候选场次引用（可空=仅城市级线索）
    city           TEXT,
    relation       TEXT NOT NULL DEFAULT 'POSSIBLE',
    uncertain_reason TEXT,               -- 待核实原因（如"仅城市+日期，无场馆/无逐场锚点"）
    source_hint    TEXT,                 -- 来源线索（非 Claim，仅溯源）
    first_seen     TEXT, last_seen TEXT
);

-- 正式关联（仅有效 Claim 支持）
CREATE TABLE IF NOT EXISTS project_event_links (
    project_key      TEXT NOT NULL,
    event_ref        TEXT NOT NULL,      -- 指向权威 Event 稳定引用（event_id）
    ref_kind         TEXT NOT NULL,      -- 'event_id'（已确认场次在权威 Event 中）
    evidence_claim_id TEXT NOT NULL,     -- 必须引用有效 Claim（未撤回）
    relation         TEXT NOT NULL DEFAULT 'CONFIRMED',
    first_seen       TEXT NOT NULL,
    last_seen        TEXT,
    PRIMARY KEY (project_key, event_ref, evidence_claim_id)
);
```

### 4.4 表位置与跨库约束（修订）
- **正式关联表 `project_event_links` 的归属**：它同时引用项目方（`project_key`，位于项目自有库）与证据方（`evidence_claim_id`，位于 evidence 库）。**这两个表位于不同 SQLite DB**。
- **不得假设可使用普通跨库外键**：SQLite 不支持跨 `.db` 文件的外键约束。要么把 `project_event_links` 建在 evidence 库中（它以 `evidence_claim_id` 为强外键；`project_key` 在应用层校验）、要么建在项目库中（反之以 `project_key` 为本地键、`evidence_claim_id` 应用层校验）。**推荐**：`project_event_links` 建在 **evidence 库**（因其以 Claim 为存在前提），`project_key` 通过应用层一致性校验；最终归属**【待 Owner 决策】**。
- **Claim 有效性校验方式（应用层，非跨库外键）**：写入/读取正式关联时，由 `fact_assessment`/`evidence_claim` 模块提供只读查询，确认：① `evidence_claim_id` 在 evidence 库存在；② 该 Claim 未被撤回（无 `claim_withdrawals` 记录或未标记撤回）；③ 该 Claim 的谓词与值能支撑"该场次属于该项目"的归属主张。校验不满足 → 该行不得作为正式关联（回落候选）。

### 4.5 规则
- 正式关联的 `evidence_claim_id` 必须指向 **P2 中未撤回、且谓词能支撑"该场次属于该项目"** 的 Claim。**仅凭城市 / 艺术家 / 标题 / 日期相似，不能建立正式关系**。
- Many-to-Many：一个 Project Lead 可关联多个 Event（`project_key` 重复、`event_ref` 不同）；一个 Event 可关联多个 Project Lead（`event_ref` 重复、`project_key` 不同）。
- **场次身份确认 ≠ 项目归属确认**：`STOP_CONFIRMED` 只说明"该城市有具体场次得到确认"，不自动证明它属于某 Project Lead；归属须另有证据（如该场次确由该项目的停靠公告支撑的 Claim）。
- 候选关系**绝不**因相似度自动升级为正式；低置信关系（POSSIBLE / SAME_EVENT）留在候选层，不做自动合并，不提升为 Event 推荐。
- **候选不自动升级，但新 Claim 出现后可重新建立正式关联**：当一个原属 `candidate_links` 的候选关系，后来出现了有效归属 Claim（满足 4.4 校验）时，可在 `project_event_links` **新增一条正式关联**；原 `candidate_links` 行可保留作溯源、或置 `CONFIRMED` 由正式表承接（保留方案**【待 Owner 决策】**）。候选到正式的转换是"在新证据下重新建立正式关联"，而非把候选行就地打升级标记。

### 4.6 增量 / 迁移 / 隔离
- 增量：按 `(project_key, event_ref, evidence_claim_id)` upsert，`first_seen/last_seen` 维护；`event_ref` 稳定引用不因项目更新改写。
- 迁移：既有 32 项目无历史关联，不伪造；新正式关联从"真实 Stop 确认信号对应的有效 Claim"写入。
- 隔离：所有表在项目自有库 / evidence 库；**不新增 Event**、不碰 `sqlite_store`。

### 4.7 真实样本验证方式（隔离读）
- 用隔离库：对某项目某确认城市注入"场次确认 Claim"与"归属 Claim"，只对含归属 Claim 者写 `project_event_links`；未确认城市只进 `candidate_links`（含 uncertain_reason）；验证多对多及"STOP_CONFIRMED 但无归属 Claim → 不进正式关联"的行为。

---

## P5. Discovery 统一与香港全国覆盖

### 5.1 三概念严格区分（核心修订）

| 概念 | 定义 | 能否单凭登记宣称覆盖 |
|---|---|---|
| **Source Capability** | 来源**理论上**能覆盖哪些城市/项目/场次（Registry 登记的能力） | **不能** |
| **Discovery Result** | 来源**实际发现**了什么（真实发现记录） | 仅它能成为覆盖证据 |
| **Coverage Status** | 某城市/项目**是否已有真实发现证据**（由 Discovery Result 归并得出） | 是"实际发现证据"的结果 |

> 来源注册或能力声明 **不能**等同于实际发现覆盖。登记 "KAJIMOTO 覆盖香港" 不等于 "香港已被覆盖"；只有真实 Discovery Result 进入统一发现记录，才构成香港/全国覆盖证据。

### 5.2 Registry 轻量职责边界
- **职责**：① 登记每源 **Source Capability**（结构化只读常量，源于 `SOURCE_TRUST_MATRIX.md` 逐源能力：Discovery/Detail/Ticketing、可覆盖城市、是否含香港、run freq）；② 提供 **归一化映射**（把各 adapter 真实输出映射为 `DiscoveryRecord`）。
- **不职责**：不复制整份 Source Trust Matrix、不维护额外信任评估体系、不自证覆盖达成。Registry 是**能力与归一化**的轻量只读层，**不产生 Coverage Status**。
- 三者关系：Registry（Capability+映射）→ 各 adapter 产生 **Discovery Result** → 归并得 **Coverage Status**；Coverage 只能由真实 Discovery Result 支撑。

### 5.3 香港覆盖规则（真实证据优先）
- 全国发现范围**包含香港**；但不得强迫 Wu 等全国源添加无证据的香港 Stop。
- 规则：
  1. 全国来源真实发现到含香港的具体项目或场次 → 进入统一发现记录（Discovery Result），标注其真实来源。
  2. 香港城市来源（HK Phil / HKAF / LCSD）直接发现的项目/场次 → 同样进入统一发现记录。
  3. 全国项目**实际包含香港场次**时，经有证据的全国来源或香港城市来源识别并记录，归属需有 Claim（衔接 P4 归属判断）。
  4. 仅登记了 KAJIMOTO / HK Phil / HKAF / LCSD 的能力，**不构成**香港覆盖完成的宣称；覆盖以真实 Discovery Result 为准。

### 5.4 数据/持久化与 Coverage 跨轮保留（修订）
- Registry 为只读常量（无持久化）；Discovery Result 以归一化记录（内存或轻量只读表，**不新增独立基础设施**）；Coverage Status 为派生只读视图。
- 发现记录含：`source / kind(project|concrete_stop) / city / date_range / source_url / discovery_identity / version`，为 P2 的 `discoveries` / `discovery_versions` 提供稳定身份入口（衔接 P2）。

**Coverage Status 的计算数据来源与跨轮保留（修订）**：
- **Coverage Status 必须基于跨轮累积的 Discovery Result，不能仅依赖单轮运行结果**——否则无法具备"持续覆盖判断能力"，也不得据此宣称某城市/项目"已覆盖"。
- **数据来源**：Coverage 由一个**只读归并**从"历史 Discovery Result 集合"计算得出；该集合来自多轮运行（每轮各 adapter 的 Discovery Result 追加进统一发现记录，与 P2 `observations`/`discoveries` 一致）。
- **跨轮保留机制**：Discovery Result 不覆盖式丢弃；以 `(source, discovery_identity, kind, city)` 为稳定键累积（可引用 P2 `discoveries`/`discovery_versions`/`observations` 作历史来源）。Coverage 派生时，对某 `(city, project)` 判定"是否有至少一次、且不被反证撤销的真实发现证据"（衔接 P2 撤回语义）。
- **单轮不足的表述**：某城市某一轮没有 Discovery Result，**不等于**该城市无覆盖；覆盖判断引用历史证据集合，而非"最近一轮的活跃结果"。明确"不得因单轮扫描空/未发现，就论断覆盖缺失或来源失效"。
- 具体"跨轮保留粒度 / 覆盖证据有效期"【**待真实样本验证**】；本方案先明确"多轮累积 + 只读归并 + 反证撤销"原则。

### 5.5 真实样本验证方式（只读）
- 对 `SOURCE_TRUST_MATRIX.md` 与 `sources/*.py` 抽 5 源核对 Registry 逐项一致；用**两轮** Discovery Result 样本验证：① 仅单轮有结果 → Coverage 存在但注明"基于单轮观察窗"，不宣称稳定覆盖；② 两轮均有 → 可持续覆盖；③ 某轮缺失另一轮有 → Coverage 保留（不因单轮空而取消）。验证"香港由 KAJIMOTO/香港城市源真实发现"才能产出香港 Coverage，登记本身不产出；不做抓取。

### 5.6 增量 / 迁移 / 隔离
- Registry 与归一化只读、不存历史；**Discovery Result 需跨轮保留**（承接 5.4，作为覆盖归并来源），该保留沿用 P2 的发现/观察持久化，不另建独立历史体系。
- 完全不触碰 Event 主链 / M4 / Frozen Core。

---

## 一、与 Frozen Core 的总体隔离边界（贯穿 P1–P5）

| 层 | 新增/改动 | 隔离方式 |
|---|---|---|
| P1 | `wu_project_lead.py` 持久化（追加历史 + 三态） | 项目自有库；不 import Event/Frozen |
| P2 | `pipeline/evidence_claim.py` + `evidence_claims.db`（discoveries/versions/observations/claims/withdrawals/relations） | 只读旁路自有库 |
| P3 | `pipeline/fact_assessment.py` + 评估表（并入 evidence 库） | 只读评估视图，不上写 `sqlite_store` |
| P4 | 项目库 + evidence 库新增关联表 | 两自有库，不新增 Event |
| P5 | `sources/registry.py` + 归一化映射 | 只读常量/即时映射，不存历史 |
| 严禁触碰 | `models/event.py`、`pipeline/dedup.py`、`identity.py`、`event_diff.py`、`event_lifecycle.py`、`quality_flags.py`、`validate.py`、`recommend.py`、`recommendation_filter.py`、`sqlite_store.py`（投影写路径） | — |

## 二、实施顺序（每条独立可交付、不阻塞现行运行）
1. **P1**：追加式 `project_changes`/`project_observations` + ACTIVE/INACTIVE/CLOSED 三态 + 城市 Stop 观察判据 + 合并式 city_maturity。验收：1.8 各项（隔离两轮实证）。
2. **P2**：Identity/Version/Observation/Claim/Withdrawal/Relation 六表 + 三概念边界 + 不可变与撤回追加。验收：2.7 各项。
3. **P3**：可配置门槛 + predicate 时效（含 SHORT 与 CANCEL 分离）+ 不可变评估历史 + `state`/`confirmed_level` 正交分离 + `reason_kind`。验收：3.7 各项。
4. **P4**：`candidate_links`（候选）与 `project_event_links`（须 Claim）分工 + 多对多 + 归属/场次两判断分离。验收：4.6 各项。
5. **P5**：Registry（Capability+归一化） + 香港真实覆盖规则。验收：5.5 各项。

## 三、仍需 Owner 决策 / 待真实样本验证的事项（不擅自定案）
- **【待 Owner 决策】**（P1）ACTIVE→INACTIVE 的"长期无新有效活动"阈值天数；在 **Owner 明确确认前，ACTIVE→INACTIVE 自动转换保持禁用**（已实现转换机制与可配置参数，但不得自设默认天数、不得经定时任务或隐式规则启用）。
- **【待 Owner 决策】**（P4）`project_event_links` 表的最终归属（evidence 库 vs 项目库）；候选→正式转换后原 `candidate_links` 行是否保留（保留作溯源 vs 由正式表承接）。
- **【待 Owner 决策】**（P5）Coverage 证据的跨轮保留粒度与"覆盖证据有效期"。
- **【待 Owner 决策】**（P1/P3）`predicate_tiers.max_age_days` 具体天数（SHORT/MEDIUM）；`fact_assessments` 是否保留双向 supersedes/superseded_by（或仅单向 `superseded_by`）；P2 撤回 `withdrawn_by` 是否拆更细枚举；P5 Registry 是否落为只读表（当前倾向内存/轻量，不引入基础设施）。
- **【待真实样本验证】**：`confirmation_rules.min_independent` 各 predicate 具体独立证据数；`confirmed_level` 数值分级（当前示意 0/1/2）与 `state` 状态集（4 状态）是否精简；P1 REGRESS 反证判据与既有项目迁移"近期活动证据"判定窗口在实际样本下的触发范围；P2 内容指纹 `content_hash` 的具体算法（P5 完善前用稳定 URL/公告主键）。

> 本方案为设计稿 v3，未开始任何编码。进入实施前需 Owner 审阅并确认上述未定项；实施时仍遵守：只读旁路 / 自有库隔离 / Frozen Core 保护 / 最小必要 / 真实样本验证 / 不提前改 Event 主链 / 不擅自决定未定规则。

> **v3 补充未定项（见 `1.6`/`1.7`）**：迁移归类"近期活动窗口"的具体天数（沿用 ACTIVE→INACTIVE 阈值，【待 Owner 决策】）；迁移归类证据类型细化粒度（`window` / `confirmed_stop` 的细分）留待真实样本验证。
