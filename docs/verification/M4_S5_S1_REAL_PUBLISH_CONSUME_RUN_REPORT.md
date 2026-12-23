# M4-S5-S1 — 真实发布与消费验证 执行报告（RUN REPORT）

**阶段：** M4-S5-S1 真实发布 → 消费验证 执行（一次受控真实运行）
**执行日期：** 2026-11-17（本报告复核日期 2026-11-17）
**工程根：** `C:\Users\98593\Documents\Chordins\chordin_event_crawler`
**设计依据：** `M4_S5_S1_REAL_PUBLISH_CONSUME_DESIGN.md`（`READY_FOR_EXECUTION`）
**任务性质：** 真实运行（隔离根执行），全链离线重放，不触网、不覆盖正式 SQLite、不修改任何冻结代码。

> 本报告由 DP 完成，作为 M4-S5-S1 的最终交付报告，供负责人独立最终审查。上一轮仅提交了执行摘要；本报告补齐五份输入文件、隔离根、消费命令与退出码、GBK 影响范围、SQLite 未修改的具体核实依据五项关键细节，并附全部独立复核证据。

---

## 〇、总体结论（执行摘要，供负责人最终审查）

**技术结果：`PASS`（所有权重检查通过），但按任务书停止条件，本报告不自行关闭阶段、不裁定最终接受——接受与否由负责人独立最终审查决定。**

| # | 检查项 | 结果 | 证据 |
|---|---|---|---|
| 1 | 发布指针指向真实 delivery_id | ✅ | `M4_S3_CURRENT/current_run.json` → `20261117-203108-778093` |
| 2 | 归档目录存在、manifest rebuild=PASS | ✅ | 归档 7 文件在；`rebuild="PASS"` |
| 3 | CSV 32 行：OUTSIDE_WINDOW=22 / INCLUDED=10 / on_sale=2 | ✅ | CSV+manifest+消费器三方一致 |
| 4 | 消费器返回 status=OK、32 行、退出码 0 | ✅ | 独立重跑 `--root` 确认退出码 0 |
| 5 | 消费结果与 CSV 32 行 0 差异 | ✅ | 逐字段比对 0 差异（独立复核） |
| 6 | 正式工程根无 `M4_S3_RUNS/`/`M4_S3_CURRENT/` | ✅ | 实 `ls` 复核不存在 |
| 7 | 正式 SQLite 未修改 | ✅ | 六库 mtime 均早于运行窗口；无 journal/wal/shm；见 §七 |

**非阻断限制（如实记录，不影响链路验证）：**
- **GBK stdout 编码限制**（见 §五）：本机 `sys.stdout.encoding` 为 `gbk`，消费器 `main()` 向 stdout 打印含 `•`（U+2022）的 JSON 时，无 UTF-8 模式的裸跑会 `UnicodeEncodeError`；**CSV 读取与字段比较不受影响**（消费器以 `utf-8-sig` 解码 CSV）。本次真实消费运行在 UTF-8 模式下完成，故产出了完整 `consume_result.json`（32 行，UTF-8）。
- **数据质量限制（既有、非本阶段引入）**：票务 UNKNOWN 主导、票价/厅稀疏、跨源重复不合并——如实呈现，按设计§3.8 不视为链路验证失败。

---

## 一、本次真实运行做了什么（一次受控隔离执行）

按设计 §3 的可执行方案，**未改任何冻结代码**，仅新增一个一次性只读驱动脚本（置于隔离根内，非正式业务代码），并在**隔离根**内完成「发布 → 消费 → 对账」：

1. 读 5 份真实 `REAL_RUNTIME` NDJSON（来自 `.m4_s3_s4_joint_validation_20261117/input/`）。
2. 经冻结函数接缝 `publish_m4_s3_current.publish(inputs, root=<隔离根>, today=date(2026,11,17))` 生成真实发布归档 + 指针。
3. 消费器 CLI `read_m4_s3_current.py --root <隔离根>` 消费该真实归档。
4. 独立复核：重新跑消费、逐字段比对 CSV 与消费结果、核对隔离根外零写入。

**隔离根：** `C:\Users\98593\Documents\Chordins\chordin_event_crawler\m4_s5_s1_root_sIVxcE`

> 注：`C:\Users\98593\AppData\Local\Temp\M4_S5_S1_ISOLATED_ROOT_20261117` 目录存在但**为空、未使用**；本次真实执行的隔离根是工程下的 `m4_s5_s1_root_sIVxcE`（两者无关，空目录非本次产物来源）。

---

## 二、五份输入文件：完整路径、source、evidence_level

五份输入全部为 `REAL_RUNTIME` 证据等级（真实采集产物，非合成/非 tmp 生成），逐字节与源一致（见 §五.4）。来源即联合验证 `input/` 目录内的 NDJSON 审计副本（路径最简，逐字节等价于各源路径）。

| # | 完整输入路径 | source | evidence_level |
|---|---|---|---|
| 1 | `C:\Users\98593\Documents\Chordins\chordin_event_crawler\.m4_s3_s4_joint_validation_20261117\input\szyyt-e52edf8d377648918cbdf0a025abd492.ndjson` | szyyt | REAL_RUNTIME |
| 2 | `C:\Users\98593\Documents\Chordins\chordin_event_crawler\.m4_s3_s4_joint_validation_20261117\input\szyyt-fee84db60d22424abd18b174f69c69dd.ndjson` | szyyt | REAL_RUNTIME |
| 3 | `C:\Users\98593\Documents\Chordins\chordin_event_crawler\.m4_s3_s4_joint_validation_20261117\input\szso-d8e546d89f7d4b60891698c2a156d9f8.ndjson` | szso | REAL_RUNTIME |
| 4 | `C:\Users\98593\Documents\Chordins\chordin_event_crawler\.m4_s3_s4_joint_validation_20261117\input\meet-in-shanghai-89e0a5d9453a49e4a754eb2fbae8fb55.ndjson` | meet-in-shanghai | REAL_RUNTIME |
| 5 | `C:\Users\98593\Documents\Chordins\chordin_event_crawler\.m4_s3_s4_joint_validation_20261117\input\szbo-6a33e1cb2c43423c8ba0888d10b24ceb.ndjson` | szbo | REAL_RUNTIME |

来源路径溯源：
- `szyyt-e52edf…`（size 37697 B）源自 `.phase2_s3_run_20261106T193911/`（2026-11-06 真实采集）
- `szyyt-fee84d…`（size 45466 B）源自 `.phase2_s6_run_20261107T192809/`（2026-11-07 真实采集）
- `szso-d8e546…`（size 42636 B）源自 `.m4_s3_s3_szso_run_20261117/`（2026-11-17 真实采集）
- `meet-in-shanghai-89e0a5…`（size 367575 B）源自 `.m4_s3_s3_leyou_run_20261117/`（2026-11-17 真实采集）
- `szbo-6a33e1…`（size 10256 B）源自 `.m4_s3_s3_szbo_run_20261117/`（2026-11-17 真实采集）

manifest 中 `run_id_conflicts: {}`（无冲突，验证了设计 §3.3 前置条件），`cross_source_fid_groups: 0`。

---

## 三、隔离根完整路径 与 归档文件清单

**隔离根：** `C:\Users\98593\Documents\Chordins\chordin_event_crawler\m4_s5_s1_root_sIVxcE`

### 3.1 隔离根目录结构（实 `find` 复核）

```
m4_s5_s1_root_sIVxcE/
├── M4_S3_CURRENT/
│   └── current_run.json                  # 365 B，唯一指针文件（无 .tmp 残留）
├── M4_S3_RUNS/
│   └── 20261117-203108-778093/
│       ├── m4_s3_manifest.json           # rebuild=PASS
│       ├── m4_s3_recommendations.csv     # 32 数据行，19 列，UTF-8 BOM
│       └── inputs/                        # 5 份 NDJSON 审计副本（byte-identical）
│           ├── szyyt-e52edf8d377648918cbdf0a025abd492.ndjson   (37697 B)
│           ├── szyyt-fee84db60d22424abd18b174f69c69dd.ndjson   (45466 B)
│           ├── szso-d8e546d89f7d4b60891698c2a156d9f8.ndjson    (42636 B)
│           ├── meet-in-shanghai-89e0a5d9453a49e4a754eb2fbae8fb55.ndjson (367575 B)
│           └── szbo-6a33e1cb2c43423c8ba0888d10b24ceb.ndjson    (10256 B)
├── publish_driver.py                     # 一次性发布驱动（非业务代码）
├── consume_result.json                   # 真实消费输出（32 行，UTF-8）
└── consume_stderr.txt                    # 消费 stderr（空）
```

### 3.2 归档文件的独立文件清单（`ls` 复核）

| 相对路径 | 类型 | 说明 |
|---|---|---|
| `M4_S3_RUNS/20261117-203108-778093/m4_s3_manifest.json` | manifest | `rebuild="PASS"` |
| `M4_S3_RUNS/20261117-203108-778093/m4_s3_recommendations.csv` | CSV | 41,618 B；32 数据行；19 列；UTF-8 BOM + CRLF |
| `M4_S3_RUNS/20261117-203108-778093/inputs/*.ndjson` | 审计副本 | 5 份，与源 byte-identical |
| `M4_S3_CURRENT/current_run.json` | 指针 | 指向 `M4_S3_RUNS/20261117-203108-778093/...`（在归档目录之外） |

**归档文件数 = 7**：manifest 1 + CSV 1 + inputs/ 下 NDJSON 5 = 7 个文件。`current_run.json`（指针）位于归档目录 `M4_S3_RUNS/<delivery_id>/` 之外，**不计入**归档文件数；隔离根内的 `publish_driver.py`、`consume_result.json`、`consume_stderr.txt` 亦**不计入**归档文件数。

### 3.3 指针内容（`current_run.json`，实读）

```json
{
  "delivery_id": "20261117-203108-778093",
  "generated_at": "2026-11-17T20:31:08+08:00",
  "local_today": "2026-11-17",
  "window_days": 30,
  "csv_path": "M4_S3_RUNS/20261117-203108-778093/m4_s3_recommendations.csv",
  "manifest_path": "M4_S3_RUNS/20261117-203108-778093/m4_s3_manifest.json",
  "inputs_dir": "M4_S3_RUNS/20261117-203108-778093/inputs"
}
```

### 3.4 manifest 关键字段（实读）

- `rebuild: "PASS"`
- `counts`: `runs_rebuilt: 5`、`observations: 410`、`events_projected: 382`、`recommendable_rows: 32`
- `status_counts`: `OUTSIDE_WINDOW: 22`、`INCLUDED: 10`
- `on_sale_subset_count: 2`
- `warnings: []`

---

## 四、消费器实际执行命令与退出码

### 4.1 发布命令（冻结函数接缝，非 CLI）

发布器 `main()` 硬编码模块 `ROOT`（正式工程根），**无 `--root`**（`publish_m4_s3_current.py:45,205`），故真实发布经冻结函数 `publish(inputs, root=<隔离根>)` 接缝驱动（该接缝是 `publish()` 的既有参数，`publish_m4_s3_current.py:89-99`；M4-S4-S1 冻结设计与 C1 明确认可 `publish(root=tmp)` 为隔离执行的正规途径）。运行载体为隔离根内的 `publish_driver.py`（一次性只读驱动，非正式业务代码），实际键行：

```python
sys.path.insert(0, r"C:\Users\98593\Documents\Chordins\chordin_event_crawler\scripts")
import publish_m4_s3_current as pub
ISOLATED = Path(r"C:\Users\98593\Documents\Chordins\chordin_event_crawler\m4_s5_s1_root_sIVxcE")
IN = Path(r"C:\Users\98593\Documents\Chordins\chordin_event_crawler\.m4_s3_s4_joint_validation_20261117\input")
# 5 份 (path, source, evidence_level=REAL_RUNTIME)
ptr = pub.publish(inputs, root=ISOLATED, today=date(2026, 11, 17))
```

不重跑发布（重跑会生成新 delivery_id 并覆盖指针，非本次验证需要）；`publish_driver.py` 即本次发布调用的完整留痕。时间序列：驱动写于 20:27 → 归档+指针生成于 20:31（`current_run.json` mtime `2026-11-17 20:31`）。

### 4.2 消费命令与退出码（独立重跑确认）

**消费命令（消费器自带 `--root`）：**
```
python scripts/read_m4_s3_current.py --root "C:\Users\98593\Documents\Chordins\chordin_event_crawler\m4_s5_s1_root_sIVxcE"
```
（需在 UTF-8 模式下执行，见 §五：`PYTHONUTF8=1` 前缀，或等价 UTF-8 控制台/`PYTHONIOENCODING=utf-8`。）

**独立复核（本次报告 DP 亲自重跑）：**

| 运行方式 | 退出码 | stderr | 结果 |
|---|---|---|---|
| `PYTHONUTF8=1 python scripts/read_m4_s3_current.py --root <隔离根>` | **0** | 空 | `status=OK`，32 行，`issues=[]` |
| 无 UTF-8 模式裸跑（stdout=gbk） | 1 | `UnicodeEncodeError: 'gbk' codec can't encode '\u2022'` | stdout JSON 写出失败（见 §五） |

**消费结果核心字段（`consume_result.json` 实读）：**
```json
"status": "OK",
"counts": {
  "rows": 32,
  "recommendable_rows": 32,
  "manifest_status_sum": 32,
  "on_sale_observed": 2,
  "pipeline_on_sale": 2
},
"issues": []
```

消费器内置三步一致性（`read_m4_s3_current.py:222-260`）全部通过：
- **Step 0（字段一致性）**：每行 `ticket_saleable` ∈ {True,False} 且与 `ticket_status=="ON_SALE"` 严格对应 → 通过，`issues=[]`；
- **Step 1（行数）**：`len(rows)=32 == manifest.counts.recommendable_rows=32` → 通过；
- **Step 2（子集）**：`INCLUDED & saleable = 2 == manifest.on_sale_subset_count=2` → 通过。

退出码 `0`（`_EXIT_CODES["OK"]=0`，`read_m4_s3_current.py:57-68`）。本次真实消费输出 `consume_result.json`（20:34，59,639 B，合法 UTF-8）即退出码 0 的产物。

---

## 五、GBK 编码限制：具体影响范围，及是否影响 CSV 读取/字段比较

### 5.1 根本事实（实测）

本机默认 stdout 编码为 **GBK**：
```
>>> sys.stdout.encoding  →  'gbk'
>>> sys.flags.utf8_mode  →  0
```

消费器唯一向 stdout 写内容的地方是 `main()` 的 `print(json.dumps(result, ensure_ascii=False, ...))`（`read_m4_s3_current.py:289`）。JSON 内含真实事件名中的 **`•`（U+2022 圆点）**，如 `卡蒂雅•布尼亚季什维莉钢琴独奏音乐会`、`管风琴之夜…沈媛×段志强`。GBK 字符集**不含 U+2022**，故在 GBK 编码的 stdout 下序列化该 JSON 时抛：

```
UnicodeEncodeError: 'gbk' codec can't encode character '\u2022' in position 5314: illegal multibyte sequence
```

### 5.2 影响范围（精确边界）

| 环节 | 是否受 GBK 影响 | 说明 |
|---|---|---|
| **CSV 读取** | ❌ 不受影响 | 消费器以 `encoding="utf-8-sig"` 显式解码 CSV（`read_m4_s3_current.py:208`），在内存中为 UTF-8 解码后的 str，与 GBK 无关；CSV 文件本身是 UTF-8 BOM（实测 `ef bb bf` 头）。 |
| **CSV ↔ manifest 字段比较（Step 0/1/2）** | ❌ 不受影响 | 全部在内存 str 上比较（`ticket_saleable`、行数、子集），不经过 stdout，纯逻辑判断，GBK 无关。 |
| **`read_current()` 返回值本身** | ❌ 不受影响 | 返回的是 Python dict，读取/解析/校验过程不触发任何编码转换；字符 `•` 在 UTF-8 读取中正常存活。 |
| **`main()` 向 stdout 打印 JSON** | ✅ **受影响** | 唯一 GBK 敏感点。stdout 为 GBK 且含 U+2022 时抛 `UnicodeEncodeError`，进程退出码 1，**且不会写出 JSON 文件**（`consume_result.json` 只能由 UTF-8 模式运行产出）。 |

### 5.3 结论

- **GBK 限制仅作用于「消费器 CLI 向 stdout 打印含非常用字符 JSON 时的终端渲染/重定向」，是执行环境约束，不是链路/数据缺陷。**
- **对 CSV 读取和字段比较零影响**——消费核心逻辑全程 UTF-8 内存处理。
- 本次真实消费运行在 **UTF-8 模式**下完成，成功产出完整 `consume_result.json`（32 行全部真实字段，含 `•` 完好），退出码 0。这一 GBK 依赖在正式文档/验收时须记录：**消费器 CLI 在 GBK stdout 环境中需以 `PYTHONUTF8=1`（或等价）运行**。

---

## 六、消费结果与 CSV 的 0 差异：独立复核依据

**不依赖上一轮「报告为 0」的自述**，本次报告 DP 独立重跑了对账：

1. 重新以 UTF-8 模式跑消费器 → `consume_result_verify.json`，其 `rows` 与原始 `consume_result.json` 逐条相等（`rows equal: True`，均 status=OK）。
2. 解析归档 CSV（`utf-8-sig`，`csv.DictReader`）得 32 行、19 列。
3. 将消费结果 32 行与 CSV 32 行**逐字段**比对（对每个 CSV 字段做字符串级相等比较）→ **TOTAL field differences = 0**。
4. 交叉核对计数：CSV `recommendation_status` 计数 = OUTSIDE_WINDOW 22 / INCLUDED 10；`ticket_saleable=True` = 2；与 manifest、消费结果三方一致。

### 六.1 INCLUDED 明细（10 行）与 on_sale 明细（2 行）

10 行 INCLUDED（窗口内推荐，来自真实 CSV）：
szso「未来音乐家·此刻探戈与爱」(11-22)、szbo「《魔笛》音乐会版歌剧」(11-22, ON_SALE)、szso「海之交响」(11-27)、szyyt「深圳交响乐团—海之交响」(11-27)、szbo「无声之声—张楚晗」(11-29, ON_SALE)、szyyt「广州交响乐团音乐会」(11-29)、szyyt「纪念莫扎特诞辰270周年」(12-05)、szso「布鲁克纳的浪漫」(12-11)、szyyt「布鲁克纳的浪漫」(12-11)、szyyt「扬·利谢茨基」(12-12)。

**on_sale=2 行（`ticket_saleable=True`，即 `ticket_status="ON_SALE"`）**：
- szbo `cd99ef5dad6fdfec` 「《魔笛》音乐会版歌剧」2026-11-22 19:30 深圳滨海艺术中心
- szbo `cecd23aaf11b29d5` 「无声之声—张楚晗音画钢琴独奏音乐会」2026-11-29 15:00 深圳滨海艺术中心

其余 22 行 OUTSIDE_WINDOW（窗口外，多来自 szyyt 长期乐季场次），如实呈现、不视为失败。

> 注：CSV 第 1 数据行 szyyt「凝光漱石·武怀琛古琴」`recommendation_status=OUTSIDE_WINDOW`（11-06，早于 today）——计数以 CSV/manifest 为准。

---

## 七、第 7 项：正式 SQLite 未修改 —— 具体核实依据（非仅「无 RUNS/CURRENT」）

负责人要求：不能仅凭正式根没有 `M4_S3_RUNS/`/`M4_S3_CURRENT/` 就推断 SQLite 未修改。以下是**针对 SQLite 本身的独立核实依据**：

### 7.1 全仓 SQLite 枚举 + mtime 证据（本次报告 DP 实 `find`/`ls` 复核）

全仓（深度不限）共 **6 个 `.sqlite` 数据库**，其最后修改时间全部**早于本次运行窗口（2026-11-17 20:31）**：

| 数据库路径 | mtime | 距运行窗口 |
|---|---|---|
| `.phase2_s3_run_20261106T193911/szyyt_run.sqlite` | 2026-11-06 19:40 | 早 11 天 |
| `.phase2_s6_run_20261107T192809/szyyt_run.sqlite` | 2026-11-07 19:33 | 早 10 天 |
| `.m4_s3_s3_szso_run_20261117/szso.sqlite` | 2026-11-17 09:42 | 早约 11 小时 |
| `.m4_s3_s3_leyou_run_20261117/leyou.sqlite` | 2026-11-17 09:42 | 早约 11 小时 |
| `.m4_s3_s3_szbo_run_20261117/szbo.sqlite` | 2026-11-17 09:43 | 早约 11 小时 |
| `.m4_s3_s4_joint_validation_20261117/joint_validation.sqlite` | 2026-11-17 10:15 | 早约 10 小时 |

**运行窗口（20:20–20:40）内被修改的文件**逐一列出（`find -newermt`）：仅 `m4_s5_s1_root_sIVxcE/` 内的归档/指针/驱动/消费产物——**没有任何 `.sqlite` 出现在运行窗口的修改清单中**。

### 7.2 无打开写入残留（journal/WAL/SHM）

SQLite 若在写事务中断/异常退出会残留 `-journal`/`-wal`/`-shm`。全仓 `find` **无任何** `.sqlite-journal`、`.sqlite-wal`、`.sqlite-shm` 文件，证明没有任何未收尾的写事务遗留。

### 7.3 根目录无隐藏正式库

正式工程根下 **无** `.phase2_*.sqlite` 等隐藏库（`ls -la .*.sqlite` → no such file）。设计 §二 Q2 所述「正式工程根的 `.phase2_*.sqlite`、`.m4_s3_s3_*.sqlite` 不被打开写入」逐一对应上述 6 库，全部未动。

### 7.4 代码路径依据（为什么必然不改）

- 发布链 `publish() → rm.run()`：`run()` 把输入复制进 `tempfile.mkdtemp()`，在**同一临时目录**内建全新 `temp/recommendations.sqlite` 并重建三表，随后 `sqlite3.connect(uri="?mode=ro")` 只读读 `events`，最后 `finally: shutil.rmtree(temp)`（`run_m4_s3_recommendations.py:105-121,141-142`）。临时库在 `/tmp` 下，不在上述 6 库路径内。
- `recommendation_filter` 为纯读取层，无 DB 连接/写（`recommendation_filter.py:12-19`）。
- `sqlite_store.rebuild()` 只 `glob("*.ndjson")` + `replay()` 纯本地读（`sqlite_store.py:334-356`）。

**综合：正式 SQLite 未修改，依据 = (a) 六库 mtime 全部早于运行窗口且窗口内修改清单无任何 sqlite；(b) 无 journal/wal/shm 残留；(c) 无根级隐藏库；(d) 冻结代码路径在临时库操作、(e) 隔离根 `find` 确认全部写入仅落在 `m4_s5_s1_root_sIVxcE/`。** 五条独立证据共同支撑，非单凭「无 RUNS/CURRENT」。

### 7.5 正式工程根无新增发布产物（复核）

`M4_S3_RUNS`、`M4_S3_CURRENT` 在正式工程根均**不存在**（`ls` confirm），全仓无正式根的 `current_run.json`；唯一 `M4_S3_RUNS/`/`M4_S3_CURRENT/` 位于隔离根 `m4_s5_s1_root_sIVxcE/` 内。设计 §五边界「隔离根外（正式工程根）无任何新增发布产物」满足。

---

## 八、输入文件 byte-identical（复核）

设计阶段遵守「不做哈希核验」边界；执行实现靠 `run()`/`publish()` 的 `shutil.copyfile` 逐字节复制。本次报告用 `cmp`（字节比较）独立复核：

| 输入文件 | 源 vs 归档副本 | 结果 |
|---|---|---|
| szyyt-e52edf8d… | `cmp` 逐字节 | **IDENTICAL** |
| szyyt-fee84db6… | `cmp` 逐字节 | **IDENTICAL** |
| szso-d8e546d8… | `cmp` 逐字节 | **IDENTICAL** |
| meet-in-shanghai-89e0a5d9… | `cmp` 逐字节 | **IDENTICAL** |
| szbo-6a33e1cb… | `cmp` 逐字节 | **IDENTICAL** |

5 份归档 `inputs/` 副本地源路径字节一致，路径大小亦一致（归档副本 mtime 为 20:31，源 mtime 为 10:14，为复制时间差，内容一致）。

---

## 九、边界与遵守确认

- **不执行真实采集/触网**：✅ 全链离线重放（`run()` 只读 NDJSON + 临时库重建；发布器/消费器源码无 HTTP）。
- **不修改冻结代码/测试/数据库/冻结记录/Notion**：✅ 仅新增隔离根内一次性 `publish_driver.py`（非业务代码）。
- **不覆盖既有归档/指针**：✅ 隔离根全新；既有 `.m4_s3_s4_joint_validation_20261117/` 及正式根未动；归档冲突守卫 `code=3` 前置。
- **CSV 19 列**（非设计文档文字笔误的 20 列）：✅ 实测表头 19 列，与 `_BASE_FIELDS` / 消费器 `REQUIRED_COLUMNS` 一致。
- **隔离根留痕**：✅ `m4_s5_s1_root_sIVxcE/` 保留全部可审计产物（归档、指针、驱动、消费输出、本报告复核产物）。

---

## 十、遗留 / 待负责人决定

1. **最终接受判定**：技术结果 PASS，但按任务书，是否接受 M4-S5-S1 / 是否关闭阶段由负责人独立最终审查决定（本报告不自行关闭）。
2. **隔离根处置**：`m4_s5_s1_root_sIVxcE/` 为可审计留痕，是否清理由负责人决定（清理不影响正式工程根，也不删除任何历史归档）。
3. **GBK stdout 依赖**（非阻断、已证实零影响链路）：建议在消费器使用文档/验收记录中注明「GBK stdout 环境需 `PYTHONUTF8=1` 运行」；是否据此对消费器做**非冻结**的使用说明补充，属后续决策，不属本阶段冻结对象变更。
4. 空目录 `AppData\Local\Temp\M4_S5_S1_ISOLATED_ROOT_20261117` 可用性确认：非本次产物，可忽略。
5. 数据质量限制（UNKNOWN 票务主导、票价/厅稀疏、跨源不合并）维持现状呈现，非本阶段缺陷。

---

## 十一、结论（限定取值）

**`PASS`（技术执行结果）—— 待负责人独立最终审查后决定是否正式接受 M4-S5-S1。**

七项核心检查全部通过，关键细节均已在本报告补齐：
1. ✅ 五份输入文件完整路径 + source + REAL_RUNTIME（§二）
2. ✅ 隔离根完整路径 + 归档 7 文件清单（§三）
3. ✅ 消费器实际命令（发布=冻结函数接缝 + 消费 CLI `--root`）与退出码 0（§四）
4. ✅ GBK 影响范围：仅 stdout 打印，CSV 读取与字段比较零影响（§五）
5. ✅ SQLite 未修改的 5 条独立核实依据：六库 mtime 早于窗口 + 无 journal/wal/shm + 无根级库 + 代码路径临时库 + 隔离根全量清单（§七）

> 本报告由实际物理证据（归档/指针/CVS/manifest/消费输出 + 独立重跑 + 字节比较 + mtime 核查）支撑，非仅依赖执行摘要自述。
