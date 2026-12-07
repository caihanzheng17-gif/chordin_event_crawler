# Mac 跨平台测试收口报告

**日期：** 2026-12-07  
**项目：** Chordins  
**范围：** Windows / macOS 双平台测试兼容性与已知失败收口

## 1. 收口结论

本轮针对 Mac 完整测试过程中发现的跨平台问题和环境依赖问题，完成了根因调查、最小修复、Windows 定向验证、GitHub 推送及 Mac 定向验证。

截至本报告日期，此前已知的五类测试失败均已处理：

1. Frozen Core SHA256 跨平台换行符差异。
2. M4 测试固定日期与当前日期漂移。
3. SHAOAC 测试固定日期与当前日期漂移。
4. NCPA 来源 URL 测试契约陈旧。
5. H1V1 验证 C 对 Windows 本机历史运行数据的依赖。

此外，初始测试收集阶段发现的 SZSO `Tuple` 导入缺失也已修复。

**结论：此前报告中的已知 Mac 测试失败均已得到处理，没有已确认的未解决真实代码缺陷。**

本轮没有重新运行完整测试套件，因此本报告不宣称完整测试套件全部通过。

## 2. 修复记录

### 2.1 SZSO 测试收集阻塞

**根因：** `chordins_core/sources/szso.py` 缺少 `Tuple` 类型导入，导致 Mac 上测试收集失败。

**修复：**
- 补充 `Tuple` 导入。
- 仅修改对应生产模块的 import。

**Commit：** `45c8c4e`

**验证：**
- `tests/test_m3_szso_runtime_e2e.py`
- `tests/test_szso_adapter.py`
- 合计 67 passed。
- 完整测试收集成功：1731 collected。

### 2.2 Frozen Core SHA256 跨平台差异

**根因：** 原测试直接对文件原始字节计算 SHA256。Windows CRLF 与 macOS LF 换行符差异导致哈希不一致，并非 Frozen Core 业务逻辑发生变化。

**修复：**
- 测试哈希前统一换行符为 LF。
- 更新六个 pipeline 文件的 LF 基准哈希。
- `models/event.py` 基准保持不变。
- 不修改 Frozen Core 文件本身。

**Commit：** `9ed27486b2cac0706c55253fd1b95a1fe3c6bfef`

**验证：**
- Windows Frozen Core 目标测试通过。
- Windows `tests/test_v16_audit_log.py`：70 passed。
- Mac 对应 Frozen Core 目标测试通过。

### 2.3 M4 测试日期漂移

**测试：** `test_success_via_frozen_publisher`

**根因：** 测试事件日期固定为 2026-11-22，但 publisher 使用实际当前日期 2026-12-07，导致事件落在推荐窗口之外，`on_sale_observed` 实际为 0。

**修复：**
- 仅在测试中显式传入固定 `today=date(2026, 11, 20)`。
- 不修改事件 fixture 日期和生产逻辑。

**Commit：** `91376bd70f4c135f4b1fdbf4bbb49e436da4702e`

**验证：**
- Windows 目标测试通过。
- Mac 拉取后目标测试通过。

### 2.4 SHAOAC 测试日期漂移

**测试：** `test_city_literal_mismatch_causes_needs_review`

**根因：** 固定事件日期为 2026-12-03，但测试使用实际当前日期 2026-12-07，导致正常城市路径被判定为 `OUTSIDE_WINDOW`，而不是测试预期的城市校验结果。

**修复：**
- 仅在测试中将 `today` 固定为 `date(2026, 11, 20)`。
- 保留城市规范化和 `NEEDS_REVIEW` 原有断言。

**Commit：** `945801ccfcad381ad58972e903dbf682759e6c79`

**验证：**
- Windows 目标测试通过。
- Mac 拉取后目标测试通过。

### 2.5 NCPA 来源 URL 契约陈旧

**测试：** `test_ncpa_carries_verified_concert_hall_url`

**根因：** 测试仍要求逐场 `ycxm/...html` 详情页，但 NCPA 日历 Discovery 当前真实来源契约是官方演出购票栏目页 `https://www.chncpa.org/ycgp_220/`。

逐场详情 URL 无法从可达来源可靠推导；此前将 `product_id` 拼入详情页 URL 的做法曾导致链接 HTTP 404。

**修复：**
- 将测试断言更新为精确契约：
  `ev.source_url == "https://www.chncpa.org/ycgp_220/"`
- 保留 `ev.source == "NCPA"`。
- 更新测试注释，说明日历 Discovery 使用栏目页，而非逐场详情页。
- 不修改 NCPA adapter、`SOURCE_URL` 或生产代码。

**Commit：** `8ba425ece85253ff0c8521aaf340396fe1834ddc`

**验证：**
- Windows 目标测试通过。
- Windows 整个 `tests/test_source_provenance.py`：7 passed。
- Mac 目标测试通过。

### 2.6 H1V1 本机历史运行数据依赖

**测试文件：** `tests/test_h1v1_program_cleanup_verification.py`

**根因：**
- C1-C3 依赖 Windows 本机 S6 历史 NDJSON。
- C4 依赖同一历史运行目录中的 SQLite。
- 相关目录被 `.gitignore` 排除，不属于可移植仓库内容。
- Mac 没有这些 Windows 本机历史运行数据。

这属于本机集成回归测试的数据依赖，不是生产代码缺陷。

**修复：**
- 为 C1-C3 增加共用 `_require_ndjson()` 文件存在性守卫。
- 为 C4 增加 `_require_sqlite()` 文件存在性守卫。
- 仅当对应文件不存在时调用 `pytest.skip()`。
- 文件存在时继续执行原有读取、处理和断言。
- 不捕获读取异常，不按操作系统名称判断，不修改路径定义。
- 不复制或提交历史运行数据。

**Commit：** `162e9ef838c7fa69811c3dd2162a5aa21b808e14`

**Windows 验证：**
- S6 NDJSON 和 SQLite 文件均实际存在。
- A/B：8 项通过。
- C1-C4：全部实际执行并通过，未 skip。
- 整个文件：12 passed。
- 缺失数据分支也通过进程内临时路径验证。

**Mac 验证：**
- A/B：8 passed。
- C1-C3：3 skipped，原因是本机 S6 NDJSON 不存在。
- C4：1 skipped，原因是本机 S6 SQLite 不存在。
- 总计：8 passed, 4 skipped。

## 3. 平台测试职责

| 测试类型 | Windows | Mac |
|---|---|---|
| 通用单元测试与跨平台测试 | 执行 | 执行 |
| H1V1 A/B | 执行 | 执行 |
| H1V1 C：本机 S6 历史数据验证 | 数据存在时执行 | 数据缺失时条件 skip |
| T18 真实 Windows 同卷替换测试 | 执行 | 按设计 skip |
| Frozen Core 跨平台哈希测试 | 执行 | 执行 |

项目目前没有 `.github/workflows/` CI 工作流配置，因此本轮没有 CI 执行结果，也不将 CI 验证描述为已完成。

## 4. Git 提交记录

本轮相关提交均已正常推送至 `origin/master`，未使用 force push、rebase 或 amend。

| Commit | 内容 |
|---|---|
| `45c8c4e` | 修复 SZSO Tuple 导入 |
| `9ed2748` | Frozen Core 哈希跨平台归一化 |
| `91376bd` | 固定 M4 测试日期 |
| `945801c` | 固定 SHAOAC 测试日期 |
| `8ba425e` | 修正 NCPA 来源 URL 测试契约 |
| `162e9ef` | H1V1 本机数据缺失时条件 skip |

最新相关提交：`162e9ef838c7fa69811c3dd2162a5aa21b808e14`

## 5. 保持不变的工程边界

本轮未修改以下内容：

- Frozen Core 业务逻辑文件。
- H1V1 生产逻辑。
- NCPA adapter 和来源常量。
- M4、SHAOAC 生产发布逻辑。
- Windows 本机 SQLite / NDJSON 历史运行数据。
- H1V1 A/B 测试逻辑。
- T18 Windows 专属测试的 skip 条件。
- 其他未涉及的测试契约。

没有将机器专属运行数据纳入 Git，也没有将 Windows 运行数据复制到 Mac。

## 6. 后续建议

1. 保持 Windows 与 Mac 使用 GitHub 同一代码分支。
2. 两台设备分别保留自己的本机运行数据，不通过 Git 同步 SQLite / NDJSON。
3. 后续代码变更继续采用 Windows 实施、Mac 定向验证的流程。
4. 只在有具体理由时运行完整测试套件，避免重复消耗。
5. 如未来增加 CI，应明确区分跨平台测试和本机历史数据集成测试。

## 7. 最终状态

本轮已知 Mac 测试问题全部完成根因调查、最小修复、提交推送和 Mac 定向验证。

H1V1 的 4 个本机数据依赖测试在 Mac 上按预期 skip，在 Windows 上实际执行并通过。

T18 Windows 专属测试在 Mac 上按预期 skip。

**本轮跨平台测试收口完成。**

注意：本报告记录的是已知失败的收口结果，不代表在本轮之后重新运行过全部 1731 项测试。
