# M8 公共出版物项目线索入口（2026-12-23）

## 交付内容

- `chordins_core/sources/publication_project.py`：校验人工整理的公开发布信息；统一生成 P5 project Discovery 与现有 P1 `ProjectLead`。发布主体/文章身份（`publisher_id`、`publication_ref`）与策划项目身份（`project_ref`）分开，便于保留不同来源证据并由维护者明确关联同一巡演。
- `chordins_core/sources/registry.py`：登记 `m8_publication` 的 project 发现能力。空城市能力表表示能力登记不声称城市覆盖。
- `scripts/run_m8_publication_project_intake.py`：JSON 输入入口，所有 DB 路径必须显式给出；在打开任何库前校验全部输入。

## 流程与约束

每个文章中明确提到的城市形成一条 Discovery，带同一公开来源 URL、文章发布时间与巡演窗口；P6 对项目类发现进行分类，P1 以稳定 `project_ref` 建立或更新一个项目，P2/P3 继续记录并评估 discovery 层字段证据。相同项目下多个城市仍然是独立 Discovery，不是一个 Event。该入口没有 Event handler，输出的 `routed_events` 为零；不会写 Event、推荐或生产指针。

媒体/社交线索不能声明城市站点已确认。官方或推广方内容只有在维护者核对原文明确列出城市后，才可人工提供 `STOP_CONFIRMED`；这仍然只是 P1 项目成熟度，不等同具体场次 Event VERIFIED。转载与原始发布主体必须分开记录。

没有默认 DB 路径，避免误写正式库。运行前应选定隔离的 P1、P6 和 P2/P3 SQLite 文件：

```powershell
py scripts/run_m8_publication_project_intake.py `
  --input .\m8-publications.json `
  --project-db <explicit-p1.sqlite> `
  --discovery-db <explicit-p6.sqlite> `
  --evidence-db <explicit-p2-p3.sqlite> `
  --run-id m8-20261223-review `
  --window-id 2026-12-23-public-review
```

输入 JSON 结构示例（字段应来自被检查的公开原文；示例不代表生产数据）：

```json
{
  "schema_version": 1,
  "publications": [{
    "publisher_id": "example-promoter",
    "publisher_name": "Example Promoter",
    "channel_type": "promoter",
    "publication_ref": "article-unique-id",
    "project_ref": "tour-stable-key",
    "project_name": "Tour display name",
    "source_url": "https://example.org/public-tour-announcement",
    "published_at": "2026-12-23",
    "window_start": "2027-01-01",
    "window_end": "2027-01-04",
    "city_maturity": {"北京": "ANNOUNCED", "上海": "ANNOUNCED"}
  }]
}
```

`project_ref` 仅在维护者确认是同一项目时跨文章复用。缺少可靠日期窗口和确认城市时，P6 会保守降为一般信息；不会臆造日期或城市。正式数据接入前需完成来源访问、字段校验与事件级独立核验。
