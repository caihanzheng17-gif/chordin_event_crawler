# M7 无锡城市支持注册（CITY_TZ / _CITY_CANONICAL / Registry）

- **日期**：2026-12-18
- **任务**：DP「M7 无锡双来源接入与隔离 M4 验证」Phase 1 —— 城市标准化支持，使命中城市门、`local_today`、M4-S3 `CITY_TZ` 与 `normalize` 指纹/去重规范化均能正确处理无锡。
- **性质**：恒等/纯增量注册，不改变其他城市语义；剥离验证在 Phase 4。
- **基线**：HEAD = `6ab97cc`（无锡 recon 报告提交后）。

---

## 一、做了什么（最小、定向）

### 1. `chordins_core/pipeline/recommendation_filter.py` — `CITY_TZ`
在厦门之后新增：

```python
"无锡": "Asia/Shanghai",  # Wuxi (2026-12-18, owner 决策) — 无锡交响乐团 + 保利场馆矩阵.
```

`CITY_TZ` 是 M4-S3 命中判定（未知城市 → NEEDS_REVIEW）与 `local_today` 时区基准。无锡为
Asia/Shanghai（UTC+8，无 DST），与现有中国大陆城市同一时区。

### 2. `chordins_core/pipeline/normalize.py` — `_CITY_CANONICAL`
新增：

```python
"无锡市": "无锡",      # Wuxi (2026-12-18, owner 决策)
```

`_CITY_CANONICAL` 用于城市规范化（去重/指纹/make_event_id 的 canonical 城市键）。把
「无锡市」规范为规范名「无锡」，与绝大多数场馆来源给出的「无锡大剧院／无锡交响音乐厅」
场馆文本保持一致路径。

### 3. `tests/test_m4_s3_recommendation_filter.py` — 5 项新测试
在天津区块之后新增（见 Phase 4/全量测试）：
- `test_wuxi_city_included_in_window` —— 无锡在窗内 → 不因未知城市落入 NEEDS_REVIEW；
- `test_wuxi_city_outside_window_outside` —— 无锡窗外 → OUTSIDE_WINDOW；
- `test_wuxi_city_canonical_registered_in_normalize` —— 「无锡市」规范为「无锡」；
- `test_local_today_wuxi_returns_date` —— `local_today("无锡")` 返回 Asia/Shanghai 日期；
- `test_other_cities_unchanged_by_wuxi` —— 其余城市（上海/北京/广州/深圳/天津等）语义不变。

### 4. `chordins_core/sources/registry.py` — `default_registry()` 两条能力登记
新增 `wxdjy`、`wuxisymphony` 两个 `SourceCapability`（discovery_kinds=concrete_stop，
cities=("无锡",)，basis 指向 recon 文档与各自 adapter），并保留 source 稳定身份。Registry
只做能力登记，不产生覆盖证据。

---

## 二、为什么可行（不扰动既有城市）

- `CITY_TZ` / `_CITY_CANONICAL` 为**纯增键**字典，`"无锡"` 为新增键，不覆盖任何既有键；
  对既有城市（查询路径完全相同）零语义影响。
- `Registry` 为只读登记表，`default_registry()` 尾部追加两条，既有条目索引不变。
- 无 Core（Frozen）/Event V1.1 / classify / validate / recommend 改动。

---

## 三、其他城市不受影响的验证

Phase 1 的 5 项无锡测试 + 全量回归（2146 passed / 3 skipped，含 B 类 3 项 Windows
symlink 权限跳过，与本改动无关）确认：既有城市记分、窗口、时区、规范化路径无回归
（详见 `M7_WUXI_ISOLATED_M4_VERIFICATION_20261218.md` §六）。

---

## 四、结论

无锡城市支持就绪：M4-S3 命中门（CITY_TZ）、`local_today("无锡")` 时区基准、
`normalize` 指纹规范化、Registry 能力登记全部就位且零回归。后续保利 / 无锡交响
Adapter（Phase 2/3）依赖此注册。
