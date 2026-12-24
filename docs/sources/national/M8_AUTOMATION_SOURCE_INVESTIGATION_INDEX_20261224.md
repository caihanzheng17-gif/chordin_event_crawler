# M8 自动化来源调查归档索引（2026-12-24）

## 调查报告与设计审查

- [小红书自动化读取评估](M8_XIAOHONGSHU_AUTOMATION_ASSESSMENT_20261224.md)：自动化产品方向暂停；XHS Workbench 仅作技术参考；CLI v0.2.0 匿名 Feed 实测与证据边界。
- [微信公众号自动化评估](M8_WECHAT_AUTOMATION_ASSESSMENT_20261224.md)：官方准入先行，暂不开发生产采集器；只提取结构化演出事实，不展示文章正文和图片。
- [官方营业性演出审批来源验证](M8_OFFICIAL_PERFORMANCE_APPROVAL_VALIDATION_20261224.md)：全国、北京、广州、徐汇、洪山的真实页面读取、重复读取、样本和变更识别。
- [上海乐历 API 样本研究](M8_SHANGHAI_YUELI_API_RESEARCH_20261224.md)：`LIMITED_USE` 结论、本地 JSON 样本结构、Evidence/Permit 及增量边界。
- [官方营业性演出审批三地只读 Adapter 设计审查](../../architecture/M8_OFFICIAL_APPROVAL_ADAPTER_DESIGN.md)：广州、北京、武汉洪山三地只读 Adapter 设计、P5/P6/P2/P3 复用边界与风险评估。
- [全国演出发现来源研究（2026-12-23）](M8_NATIONAL_DISCOVERY_SOURCE_RESEARCH_20261223.md)：既有 M8 来源范围和 `m8_publication` 接入背景。

> 注：广州审批 Adapter 第一阶段实施报告已单独提交于 [`docs/delivery/national/M8_GUANGZHOU_APPROVAL_ADAPTER_IMPLEMENTATION.md`](../../delivery/national/M8_GUANGZHOU_APPROVAL_ADAPTER_IMPLEMENTATION.md)，此处不重复归档。

## 脚本和测试证据

- 离线解析脚本：[scripts/m8/official_approval/build_outputs.py](../../../scripts/m8/official_approval/build_outputs.py)。只处理已归档的本地审批样本，不发网络请求。
- 官方审批原始样本、CSV、请求清单和哈希：[tests/fixtures/m8_official_approval_validation/](../../../tests/fixtures/m8_official_approval_validation/)。
- 小红书 CLI v0.2.0 命令输出及二进制 SHA-256：[tests/fixtures/m8_xiaohongshu_cli_v020/](../../../tests/fixtures/m8_xiaohongshu_cli_v020/)。不包含二进制、源码或登录凭据。

## 结论状态

- **小红书**：自动化产品方向暂停；XHS Workbench 仅作技术参考（`ANONYMOUS_ACCESS_NOT_VERIFIED`）。
- **微信公众号**：官方准入先行，暂不开发生产采集器；只提取结构化演出事实，不展示文章正文和图片（`CONDITIONAL / UNRESOLVED`）。
- **审批公示与上海乐历**：广州、北京、洪山进入三地只读 Adapter 设计审查；徐汇与全国入口仍受访问/解析限制；上海乐历 API 评定为 `LIMITED_USE`。

所有来源仍只进入既有 Discovery → P2 Claims → P3/P4 核验路径，不直接创建 VERIFIED Event。
