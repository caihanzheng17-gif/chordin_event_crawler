# M8 广州官方营业性演出审批只读 Adapter 实施记录

实施日期：2026-12-24。范围限广州官方周清单读取和解析；未接 P1/P2/P5/P6，不生成 Event 或 ProjectLead。

## 1. 实现结果

- [`chordins_core/sources/m8_guangzhou_approval.py`](../../../chordins_core/sources/m8_guangzhou_approval.py)：广州专属索引/周表解析、许可行身份、字段内容 SHA-256 和普通未认证 HTTP GET。没有业务数据库、Event、推荐或 Source Registry 依赖。
- [`scripts/run_m8_guangzhou_approval.py`](../../../scripts/run_m8_guangzhou_approval.py)：隔离 CLI。默认只读取已归档 fixture；只有传 `--real` 才发真实请求。必须传 `--out`。支持 `--max-index-pages`、`--max-weekly-posts`、`--rate-seconds`，请求顺序执行，默认间隔 2 秒。
- [`tests/m8/test_m8_guangzhou_approval.py`](../../../tests/m8/test_m8_guangzhou_approval.py)：真实广州 fixture 的离线解析和 runner 测试。

输出目录每次创建 `runs/<run-id>/`，含 `raw/`、`records.jsonl` 和 `run_manifest.json`。原始页的请求 URL、最终 URL、采集时间、HTTP 状态、Content-Type、字节数、SHA-256 与 raw 相对路径记录在 manifest。离线 fixture 的 HTTP 状态为空，并记录 fixture 路径，不伪装成新网络请求。

输出根目录另有 `record_state.json` 与追加式 `observations.jsonl`。记录身份为 `(gz_mct_weekly_approval, permit_no)`；规范化许可字段内容 hash 相同记为重复观察，hash 不同保留新版本。历史版本不覆盖。一次扫描内/同周出现重复许可号的行原样保留并标记 `review_duplicate_permit_in_week`。业务类型中的“变更”只保留原文，不建父子关系。最新清单不再出现某记录不会生成撤销或取消结论。

## 2. 字段和边界

每条记录保留周文章 ID/URL、行号、许可编号、许可日期原文、许可对象原文、业务类型原文、许可事项原文、演出地址原文、演出日期原文、8 个原始表格单元格、解析状态和字段内容 SHA-256。许可对象没有改名为主办方或演出者；演出地址没有改名为规范场馆。没有推导演出时刻、文章首次发布时间、Chordins 首次观察时间、取消状态或 CLASSICAL 类别。

索引只将标题包含“行政许可事项（营业性演出）”的 post 识别为周许可清单，排除同栏目内的演出经纪机构许可证公告。索引分页链接只取页面实际 href，不拼造 URL。遇到解析结构异常记失败；有表头但无许可行记 `success_zero_rows`；失败、空结果、缺 fixture 和触及页数/周数上限分别留痕。受限扫描、存在失败或 fixture 覆盖缺口均标 `partial`；没有完整扫描契约时不输出“完整历史已采集”。

## 3. 测试与实测

### 离线测试

命令：

```bash
UV_CACHE_DIR=/private/tmp/uv-m8-approval-cache uv run --python 3.12 \
  --with pytest --no-project python -m pytest -q tests/m8/test_m8_guangzhou_approval.py
```

结果：**15 passed**。覆盖最新和历史真实周表、字段原样保留、许可号身份、重复行标记、内容变化版本、变更不关联父许可、索引与历史分页链接、结构异常、成功零行与请求失败区分、扫描上限 partial、离线不访问网络和必须显式指定输出目录。

### 真实只读请求

执行命令：

```bash
python3 scripts/run_m8_guangzhou_approval.py --real \
  --out /private/tmp/m8-gz-live-validation \
  --max-index-pages 1 --max-weekly-posts 1 --rate-seconds 2
```

实际结果：索引和一份由索引链接的周表均 HTTP 200；共 2 个顺序 GET，Content-Type 均为 `text/html; charset=utf-8`。索引响应 45,029 bytes，SHA-256 `a209d7aa68030e0ad6b70de4ca717570cb22a7721253ab7c310b3d7591437d80`；周表响应 151,770 bytes，SHA-256 `abd2f64750cb290a62fefbc70ee7e737b2aacdef463c0f0b9f254a3d2f48b2a0`。解析 35 条许可记录，0 请求/解析失败。索引发现 5 份周清单，但因 `--max-index-pages 1 --max-weekly-posts 1` 留有未扫描范围，manifest 正确标为 `partial`。原始响应和 manifest 留在 `/private/tmp/m8-gz-live-validation/`，没有写入仓库或业务 DB。

### fixture 计数复核

既有 2026-12-24 验证报告写最新/历史周表为 36/53 条。本次对归档原始 HTML 的结构化复核发现：最新表头之后有 **35 条数据行**，历史表头之后有 **52 条数据行**；此前数字与表格记录数各差 1，和把表头计入记录数相符。本 Adapter 以许可编号所在的实际 body rows 计数，真实低频请求也解析出 35 条。既有来源验证报告未在本轮改写，计数差异留在这里说明。

## 4. 回归测试

广东旧审批解析器、重庆审批解析器、M8 publication 和冻结 Core 相关回归命令（包含 dedup、quality、validate、Project/Event link、推荐 gate 等）：**265 passed, 2 deselected**。排除的两个重庆测试名为 `runner_isolated`、`missing_fixture_batches`，它们调用不存在的旧路径 `scripts/run_cq_whly_approval.py`；当前 runner 位于 `scripts/m7/chongqing/run_cq_whly_approval.py`。未修改旧测试或历史脚本。

完整 suite 首次 collection 因未装项目声明的 `requests` 而有 2 个 import error，之后在 `/private/tmp` 的隔离 uv cache 安装依赖重试。完整 collection 仍被既有 `scripts/m7/xian/snpac_ocr_pilot.py` 第 76 行的未闭合 docstring 语法错误阻断。对其余 suite 用 `--ignore=tests/m7/xian/test_snpac_ocr_pilot.py -k 'not runner_isolated and not missing_fixture_batches'` 执行，结果：**2233 passed、30 failed、5 errors、5 skipped、7 deselected**。失败涉及仓库中不存在的历史 runner/smoke 脚本路径、既有 CLI import-path 问题及相关缺文件测试；与本次广州 Adapter 文件无关。完整 suite 不通过，不能报告为全绿。

本次变更文件的 `compileall` 和 `git diff --check` 结果在交付前复核。未修改 Event V1.1、Frozen Core、P1–P6、Source Registry、数据库、生产配置/指针或其它来源；没有实现北京/洪山 Adapter，没有提交或推送。

## 5. 未解决事项

1. 历史索引公开页可能较深；fixture 和本轮真实试读都没有完成全历史扫描。大规模历史补采需另行控制页数与请求间隔，并保留 partial 状态。
2. 广州“演出地址”不一定是规范场馆名；本阶段不做场馆标准化。
3. 许可变更缺稳定父许可 ID；本阶段不进行跨许可自动关联。
4. `record_state.json` 是输出目录中的隔离本地快照，不是数据库或生产去重状态；部署前需由 Owner 审阅运行目录保留、备份与并发策略。
5. 真实请求只验证一页索引和一份周清单，不能代表无人值守长期稳定性或全历史完整性。
