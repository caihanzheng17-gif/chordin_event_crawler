# M8 上海乐历 API 样本研究归档（2026-12-24）

## 结论

**`LIMITED_USE`。** 样本展示了可用的演出项目、场次、场馆、作品、艺术家、系列、来源记录和许可信息，适合作为外部 Discovery 辅助来源及交叉核验线索。但列表 API 文档描述的是“即将举行的演出”，样本没有证明它能提前发现未确认项目；`updatedAt` 等字段也不等于稳定的增量同步契约。

## 样本与请求状态

本机原始 JSON 样本保留在 `/private/tmp/`（不纳入 Git）：

| 文件 | 大小 | SHA-256 | 解析状态与内容 |
|---|---|---|---|
| `sc-concerts.json` | 25,847 bytes | `7de05c75b708371c00c4264ff21ff112438acfc2d643d8f7b1abd938229ef032` | `code=0`, `message=ok`；`data.items` 2 条，`data.total=190` |
| `sc-series.json` | 20,135 bytes | `80b7bbb1ee40aceeb058042a15d96a0d11fb37664a23996dad67a5f33ac8729d` | `code=0`, `message=ok`；`data` 25 条 |
| `sc-venues.json` | 113,386 bytes | `35293156d7182b863ff600f8b9c25c4f5106f27bfcb95eeeb10c8c64bad62c89` | `code=0`, `message=ok`；`data` 45 条 |

此前研究还对两个 slug 做了真实详情请求（`shanghai-ballet-nutcracker`、`tatarstan-ballet-nutcracker`），均返回 `code=0`、`message=ok`。列表样本仅 2 条而 `total=190`，不代表完整列表覆盖范围。

## 实际数据结构

- **Concert**：含 `id`、`slug`、中英文标题与描述、`status`、`pubState`、`confidenceScore`、`lastCheckedAt`、`createdAt`、`updatedAt`、图片来源、售票信息、价格及 `venue` / `series` 关联。
- **Performance**：独立场次实体，含 `id`、`eventId`、`venueId`、`date`、`time`、`endTime`、`status`、`notes` 及创建/更新时间。两条详情样本分别有 4 场和 2 场。
- **时间语义**：`date` 与 `time` 为分离字符串且无时区标记；`createdAt`、`updatedAt`、`onSaleAt` 使用带 `Z` 的 UTC ISO 时间，不能据此推定场次时刻也为 UTC。
- **关联对象**：`Venue`、`Artist`（含角色与排序）、`Work`（可嵌套 composer）、`Series`。
- **Evidence 与 Permit**：Evidence 记录来源名称、`url`、`readings[]` 与 `onFile`（部分条目 `url` 为空，且无逐字段归因或原始 payload）；`tatarstan-ballet-nutcracker` 详情含两条涉外营业性演出许可记录（含许可编号、主办单位、日期范围、场馆、场次数、决定日期、`sourceUrl` 与 `permitAction`，其中一条标为“变更”）。

## 增量同步与能力边界

- **文档明确**：OpenAPI `1.0.0` 描述 `GET /api/concerts`（支持 `page`、`pageSize`、`q`、`series`、`venue`）和 `GET /api/concerts/{slug}`。
- **未证实**：无 `updated_since` / 增量游标 / 变更订阅接口；无删除标记；样本仅见 `confirmed`/`published`/`scheduled`；未证明未确认/草稿项目覆盖及 offset 分页稳定性。
- **不可替代性边界**：API 中的 Evidence/Permit 仍属第三方整理结果，必须回溯官方来源按 Chordins 规则独立核验，不得直接视为已核实事实。

## Chordins 适配建议

如未来考虑只读 API Adapter：

1. 仅作外部辅助来源，记录读取时间与原始来源 URL。
2. 将项目/场次转为 Discovery/Claims 候选，保留上海乐历自身 ID 与来源信息。
3. 对政府 Permit 的 `sourceUrl` 及其他官方来源单独核验，不自动升级 `VERIFIED`。
4. 不新增平行 Event/Evidence 模型，不改变 Event V1.1、Frozen Core 或 P1–P6 既有链路。
