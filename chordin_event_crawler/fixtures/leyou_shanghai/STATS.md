# 乐游上海 / Meet in Shanghai — 批量抓取统计摘要

> 生成时间：2026-09-13（UTC 12:27 快照）
> 来源：乐游上海 / Meet in Shanghai（上海市文旅局官方聚合）
> 接口：`GET https://api1.meet-in-shanghai.net/api/place/public/page`
> 检索：`searchKey=音乐会 · siteCode=cn · siteId=4 · size=50`（312 条 → 7 页）
> 标记：`REAL_FIXTURE`（原始响应逐字保存于 `page_1.json ~ page_7.json`）

---

## 1. 总数与分页

| 项 | 值 |
|---|---|
| 总记录数 | **312** |
| 每页记录数 | 50（末页 12），总 7 页 |
| 唯一 `translatorFile` | 312（**重复 0**） |
| 主题分布 | 音乐会 302 · 演唱会音乐节 4 · 话剧音乐剧 3 · 活动推荐 2 · 戏曲 1 |

## 2. 场馆分布（top）

| 场馆 | 记录数 |
|---|---|
| 上海东方艺术中心 | 110 |
| 捷豹上海交响音乐厅 | 90 |
| 贺绿汀音乐厅 | 30 |
| 上海文化广场 | 17 |
| 上音歌剧院 | 11 |
| 上海保利大剧院 | 7 |
| 美琪大戏院 / 兰心大戏院 / 大宁剧院 / 山吉堂·华影雅集 / 棒呆留学·上海爱乐演奏厅 / 光新无限演艺中心 | 各 3 |
| 上海大剧院 等其余 | 各 1–2 |

共 **35 个唯一场馆**。

## 3. 区划分布

徐汇区 134 · `上海市`(市级空值) 117 · 黄浦区 16 · `None` 15 · 浦东新区 7 · 静安 4 · 松江 4 · 普陀 3 · 闵行 3 · 闸北 3 · 长宁 2 · 奉贤 2 · 嘉定 1 · 杨浦 1。共 14 个区标签。

## 4. 日期分布

| 项 | 值 |
|---|---|
| 有 `dateTimer` | **45 / 312（14.4%）** |
| 无 `dateTimer` | 267（85.6%） |
| 未来（<2030） | 23 |
| 过去 / 当年 | 22 |
| 年份 | 2025:1 · 2026:42 |

**格式**：`YYYY-MM-DD~YYYY-MM-DD`(36) · 双日期对(6) · 四日期对(1) · `N月N日 HH:MM-HH:MM`(2，含具体时刻含 19:30)

## 5. 空字段比例

| 字段 | 缺失 |
|---|---|
| venueName | 0 / 312 (0.0%) |
| address | 2 / 312 (0.6%) |
| district | 15 / 312 (4.8%) |
| dateTimer | 267 / 312 (85.6%) |
| description | 298 / 312 (95.5%) |
| content | 312 / 312 (100.0%) |

> **注意**：负载**无 program / performers / conductor / soloists / start_time / ticket_price / ticket_status**。

## 6. 重复比例

按 `translatorFile` 去重：**0 重复**（312 唯一）。

## 7. 标题分类（使用现有 `pipeline.classify`，仅标题信号）

| 分类 | 数量 |
|---|---|
| CLASSICAL | 71 |
| MIXED | 1 |
| NON_CLASSICAL | 5 |
| 无信号 (None) | 235 |

> ⚠️ 本负载无节目/艺术家文本，**仅标题**分类**严重低估古典值**。235 条"无信号"中绝大多数实为古典（如"上海爱乐乐团2026-2027音乐季 开幕音乐会""谭盾…与宁波交响乐团音乐会"）。

## 8. 特殊信号

- 5 条标题带 `取消/已取消` 前缀（可能的 event_status 提示，非 schema 字段）。

## 9. 结论（供负责人判断）

- ✅ **极佳的 DISCOVERY 层**：场馆/区/地址/标题/稳定 URL 覆盖极高、无访问限制、无重复、纯公开。
- ⚠️ **不能作最终 VERIFIED 源**：缺具体场次时间（大多无日期）、缺 program/艺术家/票价/票务 → 即便接入也只能落 NEEDS_CHECK。
- 基本为**上海本地**覆盖（`searchKey=音乐会` 无上海境外记录）。

---

## 文件清单（本批次创建）

| 文件 | 说明 |
|---|---|
| `page_1.json` … `page_7.json` | 原始响应（REAL，逐字） |
| `MANIFEST.json` | 来源/时间/接口/分页/标记 |
| `samples.json` | 候选样本索引（标题分类，标注 TITLE-ONLY） |
| `synthetic_edge_cases.json` | 合成边界用例（`SYNTHETIC_FIXTURE` 显式标记） |
| `scripts/leyou_shanghai_fetch.py` | 批量抓取脚本 |

> ⚠️ 目录下另有并发方创建的 `leyou_*.json`（`leyou_empty/error/page`），其中 `leyou_page.json` 为合成测试行但**缺 `SYNTHETIC_FIXTURE` 标记**，已上报负责人，未改动。
