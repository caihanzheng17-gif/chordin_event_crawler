# M8 小红书自动化读取调查归档（2026-12-24）

## 结论

当前没有经验证、可合规持续监测 Chordins 指定小红书账号并自动提取新笔记的产品级方案。匿名路线未验证成功；需要登录态的工具目前没有 Owner 授权样本，也没有服务端长期运行、账号权限和平台许可方面的证据。小红书只保留为弱 Discovery 研究方向，自动化路线暂不投入产品实现。

既有 M8 全国来源调查也把小红书定位为弱 Discovery，并记录了公开样本和原创提前量不足的限制，见 [`M8_NATIONAL_DISCOVERY_SOURCE_RESEARCH_20261223.md`](M8_NATIONAL_DISCOVERY_SOURCE_RESEARCH_20261223.md)。本文件补充实际 CLI 运行证据和自动化判断。

## CLI 实测证据

候选工具：[`tamnd/xiaohongshu-cli`](https://github.com/tamnd/xiaohongshu-cli)，macOS ARM64 Release v0.2.0。

从本机实际执行的 `xhs version` 输出确认：

- Version：`0.2.0`
- Commit：`96743ce`
- Date：`2026-06-13T19:41:05Z`
- 本机二进制 SHA-256：`1ebd057035712734244e00e6daba13960366739433a3dda0b53344293ac375c2`

`xhs feed --list` 返回类别清单，进程退出码为 0。匿名 `xhs feed -n 5 --rate 2s --no-cache -o jsonl` 没有输出笔记，stderr 返回：

> Xiaohongshu -101: account state error: this surface needs a logged-in cookie (redirected to login (rate-limited or this surface needs a logged-in cookie)).

该错误将登录墙与限流写在同一候选解释中，不能据此确定具体原因。该次 CLI 进程退出码为 0，但 stdout 为空，所以不算采集成功。`xhs note --help` 已留档；因 Feed 没有返回可用 URL，本轮没有真实 Note 详情请求，Note 能力仍未实测。

此前 12 个指定账号的匿名主页/列表失败是既往测试结论；当前本机未找到逐账号原始响应日志，因此报告不把该结论伪装成可独立复核的本轮样本。此次及既往匿名测试均未使用 Cookie、登录账号或代理；没有验证码绕过。

## 产品化能力判断

| 需求 | 证据与结论 |
|---|---|
| 指定账号主页和笔记列表 | 既往 12 账号匿名测试返回登录重定向；当前无可用公开列表样本。 |
| Feed 自动发现 | 匿名 Feed 返回 `-101`，没有取得记录。 |
| Note 正文/作者/原始发布时间 | 无成功 Feed URL，未实测。 |
| 分页、增量、持久化去重 | 本轮没有可用记录集，未验证。 |
| 机构账号的登录态读取 | 未获 Owner 授权登录样本；不推定可用或获准。 |
| 服务端、多账号、无人值守部署 | 没有实测证据；浏览器本地跑通也不能证明 App 产品可行。 |
| 合法授权范围及内容再利用 | 未得到平台书面许可或账号运营方授权，仍未解决。 |

此前还调查过 `Algovate/xhs-mcp`、`partme-ai/OpenCLI`、`xiewuchen666/xhs-workbench`（XHS Workbench）及浏览器自动化方向。能读取当前登录用户/可见内容或项目文档宣称有自动化，并不足以满足 Chordins 的核心目标 C：指定公开账号长期监控。

其中 **XHS Workbench 仅作技术参考**：源码确认存在本地桌面工作台、SQLite 持久化（`account_posts` / `refresh_account`）、定时轮询与按 ID 去重标记新笔记的实现思路，并声明托管本地 `xiaohongshu-mcp` 引擎；但录入账号依赖人工提供 `user_id` 和 `xsec_token`，主页列表缺少明确游标分页，登录失效会暂停自动采集，不具备云端多账号长期运行和产品授权依据，且仓库未发现 `LICENSE` 文件，不能作为可复用的商业产品基础。

现有资料没有证明任何候选同时具有多账号目标监控、可靠增量、受授权的服务端持续运行和产品用途许可。因此不以这些项目作为已可用方案。

## 决策

- **已实测**：Release v0.2.0 版本标识、匿名 Feed 命令输出及 `-101` 模糊错误；`feed --list` 只返回类别。
- **尚未实测**：Note 详情、有效分页、重复去重、新笔记增量、账号授权后的目标作者监测。
- **当前结论**：**自动化产品方向暂停**（`ANONYMOUS_ACCESS_NOT_VERIFIED`）；**XHS Workbench 仅作技术参考**。不把匿名 Feed 或 Note 标为可用，不进入生产 Adapter 实现。
- **停止边界**：不再重试同一失败匿名接口，不用代理、验证码绕过或未经授权 Cookie。只有存在明确平台授权依据和 Owner 授权账号时，才讨论受限的合规验证。

## 归档证据

本地 CLI stdout/stderr、帮助文本及退出码位于 [`tests/fixtures/m8_xiaohongshu_cli_v020/`](../../../tests/fixtures/m8_xiaohongshu_cli_v020/)。仅归档命令输出与二进制哈希，不把 10 MB 第三方二进制或源码放入 Chordins 仓库；没有登录凭据。部分 help 文本包含工具支持的 Cookie 参数名，不包含 Cookie 值。

## Chordins 边界

如未来获得可持续授权来源，小红书内容只能作为 Discovery 线索进入既有 `m8_publication` / P2 Claims / P3-P4 核验链路；不直接创建 Event 或写入推荐结果。官方场馆/主办方证据仍需独立核验。
