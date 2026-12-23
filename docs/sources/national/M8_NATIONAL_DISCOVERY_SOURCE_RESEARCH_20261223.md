# M8 全国演出发现来源调查（2026-12-23）

## 结论

M8 的最小可用入口是由维护者提交公开文章 URL 和经人工核实的项目字段，再复用 P5 Discovery、P6 编排、P1 ProjectLead、P2 Claims 与 P3 Assessment。它保留发布主体、原始 URL、发布时间、项目身份、城市和巡演窗口；不抓取登录态内容，不直接生成 Event。

## 官方微信公众号

微信公众号是重要的官方发布渠道。微信公众平台提供已发布内容列表接口，但这是公众号开发接口，调用需要对应账号的 `access_token`；它不是面向任意公众号的免授权全网发现接口。[微信公众平台：获取成功发布列表](https://developers.weixin.qq.com/doc/offiaccount/Publish/Get_publication_records.html) M8 本轮没有账号方授权，因此不请求凭据、不抓登录态页面；采用公开文章链接的人工/半自动录入。公众号运营者若以后授权其自身接口，可另行验证授权范围、频率与维护成本。

优先候选为国内外乐团、剧院/音乐厅、艺术节和巡演主办方的官方账号。筛选标准是明确机构身份、能公开到达原文、提供具体项目/城市/时间信息，并能由场馆或主办方场次页交叉核验。没有实际维护入口和样本前，不批量登记公众号。

## 全国巡演策划与推广机构

- 吴氏策划已有正式 Adapter、P5 能力登记、项目线索和历史样本，继续复用。其官网覆盖大陆、香港、台湾、澳门及亚洲巡演信息；官网近期同时列有 2027 深圳 Verbier Festival 等项目。其巡演页可作为全国项目线索，单个城市场次仍需独立证据。[Wu Promotion 官网](https://www.wupromotion.com/zh) · [Wu Promotion 巡演说明](https://wupromotion.com/en/great-china-tour)
- IMG Artists 的 2026-12-18 新闻稿宣布 BBC National Orchestra of Wales 新年中国巡演，并列出南京（12/30、12/31）、深圳（1/1）、长沙（1/2）、武汉（1/3）。这是一个可复核的真实跨城市项目样本。该发布属于巡演项目/站点证据，M8 只录入四个城市 Project Discovery 与一条共享项目线索；不会把它自动转换成四个已核实 Event。[IMG Artists 官方新闻稿](https://imgartists.com/news/img-artists-is-delighted-to-be-touring-the-bbc-national-orchestra-of-wales-with-its-principal-guest-conductor-jaime-martin-throughout-china-to-celebrate-new-year/)
- 香港管弦乐团官方发布也可作为跨区巡演线索：2026/27 乐季发布提及北京、上海及大湾区的内地演出，但该段没有给出具体日期。它支持跨城市项目发现，不替代城市场次核验。[香港管弦乐团新闻稿](https://www.hkphil.org/press-release/tarmo-peltokoski-and-the-hong-kong-philharmonic-orchestra-the-inaugural-season-2026-27)
- KAJIMOTO 保持现有来源与历史材料。Wu/KAJIMOTO 联合内容应保留各自发布主体和证据身份；不能因同一项目或转载而把两条记录当作独立证据。

本轮没有新增 Wu 或 KAJIMOTO 网络抓取器：现有 Adapter 足以继续获取可公开访问的页面；新的机构按统一公开 URL intake 进入 Discovery，避免再造平行抓取架构。

## 小红书专业音乐博主

小红书仅作为弱 Discovery 线索。北京日报的行业回顾描述了古典乐相关笔记、演出体验与音乐人传播，但本轮公开搜索无法稳定取得 30–50 篇可直接复核的笔记页面，也无法证明原创线索相对官方渠道的稳定提前量。[北京日报相关报道](https://bjrb-app.bjd.com.cn/content/s691b8ce8e4b02424b0c3202b.html)

因此，本轮不自动化访问小红书、不绕过登录或反爬，不把笔记作为 Event 或 STOP_CONFIRMED 证据。后续可由维护者挑选 10–20 个专业账号、人工抽样约 30–50 篇公开笔记，记录原文 URL、发布时间、原创/转载/评论类别，并以官方来源 URL 关联验证；转载同一海报不算独立证据。

## 专业音乐媒体

专业媒体可提供巡演预告、背景与早期项目线索，但媒体报道本身通常不等同于具体场次确认。若报道引用官方公告，应保存媒体来源作为独立线索，并另外关联官方原文；不能把转载当作第二个独立事实来源。本轮可公开复核的 IMG Artists 发布本身是推广机构的一手项目公告，不代表一般媒体渠道已证明具有早于官方渠道的稳定发现增量。

## 接入与事实边界

新入口 `m8_publication` 接收人工整理的公开文章字段，每个城市生成独立 P5 project Discovery，所有城市共享可人工控制的 P1 project key；同一来源文章的不同城市记录以城市拆开，来源 URL 和发布时间保留在 Discovery/P2。社交及专业媒体可形成项目线索，但其记录不能把城市成熟度标为 `STOP_CONFIRMED`。所有 Discovery/ProjectLead 仍不可直接推荐，具体 Event 仍由现有来源和 Event Pipeline 独立确认，并遵守 `VERIFIED + CLASSICAL` 规则。
