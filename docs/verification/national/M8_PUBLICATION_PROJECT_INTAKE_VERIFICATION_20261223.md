# M8 公共出版物项目线索入口验证（2026-12-23）

## 验证环境

定向测试用系统 Python 3.12 和标准库执行；所有 SQLite 文件建在测试临时目录，未触碰仓库中的正式/本地数据库。当前运行时未安装 pytest，因此三个新增测试函数由 Python 直接调用；测试逻辑仍来自 `tests/national/test_m8_publication_project.py`。新实现、脚本和测试通过 `compileall`；`git diff --check` 通过。

## 真实跨城市来源样本

使用 IMG Artists 2026-12-18 的 BBC National Orchestra of Wales 新年中国巡演公开稿作为人工核对的真实项目样本。发布列出南京、深圳、长沙、武汉四站及日期。测试将每个明确城市转换为独立 P5 project Discovery；P6 将四条记录分流到同一个稳定 P1 ProjectLead；P2 Claims 与 P3 Assessment 对 discovery 字段继续处理。

测试结果：4 条 Discovery 均成功；P1 只有 1 个巡演项目、包含 4 个城市；P2/P3 产生记录；`routed_events=0`。这验证的是对已人工整理字段的项目线索链路，不是对 IMG 页面进行自动抓取，也不是四个 Event 的验收。

## 测试结果

- `test_publication_project_emits_city_scoped_project_discoveries`：通过。
- `test_media_and_social_cannot_confirm_tour_stops`：通过。
- `test_real_promoter_project_flows_through_p5_p6_p1_p2_p3_without_events`：通过。
- 总计：3 通过、0 失败。

## 未验证项

- pytest 完整套件未运行：当前可用 Python 运行时没有 pytest，且本轮未安装依赖。
- 不代表公开文章采集器已运行；M8 入口是人工/半自动公开 URL intake。
- 小红书的 30–50 篇样本研究没有完成，无法证明稳定发现增量。
- 微信公众号跨账号自动读取需要账号方授权/API凭证；本轮未取得授权，不做自动抓取。
- M8 目前只验证项目线索和证据记录链；没有将巡演项目自动转换成 Event，也没有改变现有推荐链路。
