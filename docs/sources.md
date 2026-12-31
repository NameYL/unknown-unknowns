# 发现系统的信息来源与复用决策

调研日期为 2026-12-30（上海）。先对照公开文档与产品，再用本机匿名 HTTPS 读取元数据。下表区分“值得借用的机制”和“本机已接入的接口”。本页不会将订阅榜、论文引文量或仓库星数当作可信度。

## 为什么保留本地发现层

假设今天完全没有分布式事务的新闻。只盯关键词、热度或用户订阅，就可能永远错过这个概念。每天至少给教材目录、与兴趣无关的学科、工程事故各一次进入候选池的机会。搜索和阅读工具可以在用户选中一条线索后继续帮忙，个人理解证据、未覆盖范围、反馈和配额单独保存在本机。

| 工具及原始资料 | 擅长的任务 | 对本项目的取舍 |
| --- | --- | --- |
| [RSSHub](https://github.com/DIYgod/RSSHub) | 把不同网站的内容按路由发布为 RSS | 先接上游原始订阅。无官方订阅时逐条核对上游许可、访问频率和部署凭据。暂不依赖第三方实例，也不直接信任任意实例地址。 |
| [FreshRSS](https://github.com/FreshRSS/FreshRSS)、[Miniflux](https://miniflux.app/docs/api.html) | 前者适合自托管阅读与订阅管理，后者提供管理订阅、分类、条目的 REST API | 如果已经部署，可加一个按更新时间拉条目的适配器。初版无需再运行阅读服务、管理第二套数据库及密钥。已读状态不能代替知识掌握证据。 |
| [Feedly AI](https://help.feedly.com/article/764-what-is-an-ai-feed-feedly)、[Inoreader](https://www.inoreader.com/developers/) | 概念筛选和监控，多渠道订阅及经授权的阅读 API | 可作为外部来源。用户的完整关注主题、阅读记录和反馈不默认上传。不能用关注词命中作为唯一路径。 |
| [TrendRadar](https://github.com/sansan0/TrendRadar)、[AI News Brief](https://github.com/frankzch/ai-news-brief)、[Huginn](https://github.com/huginn/huginn) | 分别提供多平台热榜与 RSS 监控、AI 去重和日报、事件触发自动化 | 借用分源适配、低成本过滤和分阶段报告思路。第三方项目功能来自其项目说明，本次未部署、未验证宣传指标。避免默认打开外部推送、运行远程脚本、发送全部正文或部署额外服务。 |
| [Zotero API](https://www.zotero.org/support/dev/web_api/v3/)、[Obsidian 本地文件](https://obsidian.md/help/Files%2Band%2Bfolders/How%2BObsidian%2Bstores%2Bdata) | 前者适合论文元数据与馆藏管理，后者适合 Markdown 长期沉淀 | 优先通用 Markdown 与 JSON。未来由用户显式选择馆藏或笔记再导入，不扫描目录。收藏仅是兴趣线索。 |
| [Semantic Scholar Graph](https://api.semanticscholar.org/api-docs/)、[Recommendations](https://api.semanticscholar.org/api-docs/recommendations)、[Connected Papers](https://www.connectedpapers.com/about) | 从已知论文追作者、引文，或按正负样本找近邻。共引和参考文献耦合也能找到没有直接互引的论文 | 适合拿一篇确定有用的论文深入扩展。未来建单跳边并分开记录直接引用与文献相似。暂不抓可视化页面，不把用户反馈库发给第三方。 |
| [OpenAlex 学科树](https://help.openalex.org/data/topics/)、[随机采样](https://help.openalex.org/how-to/api-recipes/)、[访问规则](https://help.openalex.org/api/authentication/) | 按领域分层，配日期种子可重跑抽样，可以按年份找早期工作 | 作为独立探索主源。按发表日期分桶，每次只抽一小批，不做镜像。匿名请求共享配额，返回限额错误就延后。按新增/更新时间同步需要[额外权限](https://help.openalex.org/api/filtering/)。索引会变，复核用本地快照。 |

## 数据接入设计

- **软件项目**　[GitHub Trending](https://github.com/trending) 是榜单页面，[Explore](https://github.com/github/explore) 包含社区整理的主题与收藏。正式采集用 [REST 仓库搜索](https://docs.github.com/en/rest/search/search) 的 [created、pushed、stars 等过滤条件](https://docs.github.com/en/search-github/searching-on-github/searching-for-repositories)，保留新建和老项目两组，另读 [Releases](https://docs.github.com/en/rest/releases/releases)。不把查询样本称作官方 Trending 排名。单次搜索最多 1,000 个结果，匿名搜索受单独的频率限制。公开仓库可能没有开源许可。
- **开发者社区**　[HN 官方数据](https://github.com/HackerNews/API#live-data) 的 newstories 上限 500，showstories 上限 200。[Algolia HN 索引](https://hn.algolia.com/api) 可按时间窗口找投稿，是第三方索引，保留讨论页追溯。低票 Show HN 作品单独采样，不能只读首页。[Lobsters](https://lobste.rs/rss) 提供另一条社区渠道，仍有英语技术社区偏差。
- **下游依赖和失败案例**　读取 [npm 运行时依赖](https://docs.npmjs.com/specifying-dependencies-and-devdependencies-in-a-package-json-file/) 能从多个公开软件反查共同基础设施。仅用明确声明的直接依赖，样本共现不代表全网普及程度，也不能推断用户用过某个包。[Dan Luu 的事故回顾索引](https://github.com/danluu/post-mortems) 可作为查找原始复盘的入口，目录描述是二手资料。
- **论文**　[arXiv 订阅](https://info.arxiv.org/help/rss.html) 支持分类，按发布节奏更新。需要历史查询时用[元数据 API](https://info.arxiv.org/help/api/user-manual.html)，预印本不等于已同行评审。[HF Daily Papers](https://huggingface.co/docs/huggingface_hub/en/package_reference/hf_api#huggingface_hub.HfApi.list_daily_papers) 用日期选择社区入选论文，入选日期可能晚于原论文发表日。带仓库只表示有链接。可用 arXiv ID 做跨来源归并。
- **基础知识**　[Rice University 的 OpenStax 教材目录](https://openstax.org/apps/cms/api/v2/pages/?type=books.Book&fields=search_description&limit=5) 来自[其 Wagtail CMS](https://github.com/openstax/openstax-cms)，能匿名读取书名、页面简介和原始页面。该站点接口未承诺长期稳定，需检查返回结构。另有 [MIT OCW 公开课内容仓库](https://github.com/mitocwcontent) 与 [明尼苏达大学的开放教材 API](https://open.umn.edu/opentextbooks/api-docs/index.html)。本机首测后者 TLS 验证失败，暂不接入，禁止关闭证书校验。
- **访问条件**　[Product Hunt](https://www.producthunt.com/v2/docs) 需要访问令牌和遵守用途限制。[OpenReview](https://docs.openreview.net/how-to-guides/data-retrieval-and-modification/how-to-get-all-notes-for-submissions-reviews-rebuttals-etc) 需按会议和 API 代际处理公开投稿、意见及版本，不能把未公开评审作为来源。[Crossref](https://www.crossref.org/documentation/retrieve-metadata/rest-api/access-and-authentication) 适合 DOI 校核，需遵守请求池、频率与并发限制。其他接口的实际接入状态见下文。

## 当前实现与开关

应用由 [feeds.py](../feeds.py) 与 [channels.py](../channels.py) 合计注册 139 个来源，初始开启 47 个。下表列出基础来源，完整目录与近期状态见「信息来源」。切换只影响未来采集，已保存的观察不会被删除。重新启动会更新内置说明并保留用户选择。表内的“天”按 UTC 日期轮换，报告时间由应用设置决定。每次只采集有限窗口，停机太久后无法补齐所有历史帖子。

| 默认 | 来源 | 每次采集什么 |
| --- | --- | --- |
| 开 | `github`、`github_old` | 新建约一周的仓库中按星数取一页，及三年以上、近 30 天推送、20–500 星的仓库中按语言轮换取一页。每页最多 32 条，再排除未识别语言、空库和部分明显垃圾条目。记录 GitHub 提供的 SPDX 标识或“许可待查”，缺描述的前两项按默认分支尝试补读 README.md。仓库建立日期不代表代码首次公开日期。 |
| 开 | `hn`、`hn_branches` | 主流从上次成功前 2 小时开始，首次取 24 小时，最远回看 3 天。读取最近 500 个投稿，保留最多 60 个作品、25 个其他讨论。独立评论源规则见下节。 |
| 开 | `arxiv`、`hf` | arXiv 取 cs.PL、cs.LO、cs.OS、cs.DC、cs.AI、cs.NI 合并后的最新 36 篇。HF 最多 50 篇，当天为空时最多回退两天，提交日期与论文发表日分开记录。两者均为部分学科样本。 |
| 开 | `openalex`、`classics` | 独立通道看近 90 天，另一路在错开九个学科的位置选十年以上且引用超过 50 次的论文或综述。每路按日期种子随机取最多 20 条，重建倒排摘要并排除过短摘要。时间和引用条件不能证明一篇论文已成为经典。 |
| 开 | `openstax`、`mit`、`npm`、`postmortems` | 开放教材抽 8 本，MIT 的 12 个可核查目录轮换 2 门课程。对比 [Express](https://registry.npmjs.org/express/latest) 与 [Koa](https://registry.npmjs.org/koa/latest) 的直接依赖交集。事故目录抽 8 条，作者可能只提供二手简述。 |
| 开 | `lobsters`、`codex`、`rust`、`openai` | [Lobsters](https://lobste.rs/rss)、[Codex 发布记录](https://github.com/openai/codex/releases.atom)、[Rust 官方博客](https://blog.rust-lang.org/feed.xml)、[OpenAI](https://openai.com/news/rss.xml)。RSS、Atom 和 RDF 每次取前 25 条，增量时允许约一至两天重叠。 |
| 关 | `deepseek`、`claude`、`pypi` | [DeepSeek 仓库](https://github.com/deepseek-ai)、[Claude Code 发布记录](https://github.com/anthropics/claude-code/releases.atom)、[PyPI 新包](https://pypi.org/rss/packages.xml)。前两项仅代表对应组织的公开软件活动。 |
| 关 | `deepmind`、`msr`、`apple`、`nvidia`、`meta` | [DeepMind](https://deepmind.google/blog/rss.xml)、[Microsoft Research](https://www.microsoft.com/en-us/research/feed/)、[Apple ML Research](https://machinelearning.apple.com/rss.xml)、[NVIDIA](https://blogs.nvidia.com/feed/)、[Meta 工程博客](https://engineering.fb.com/feed/)。 |
| 关 | `cloudflare`、`willison`、`nature`、`usenix`、`crossref` | [Cloudflare](https://blog.cloudflare.com/rss/)、[Simon Willison](https://simonwillison.net/atom/everything/)、[Nature](https://www.nature.com/nature.rss)、[USENIX](https://www.usenix.org/rss.xml) 的更新，含新闻和会议通知。[Crossref](https://www.crossref.org/documentation/retrieve-metadata/rest-api/tips-for-using-the-crossref-rest-api/) 按日轮换系统失效、组织学习、人因、消防、事故分析的英文题名检索，每次最多 12 条，只在年月日完整时显示发布日期。 |
| 关 | `awesome`、`ossu`、`rustbook`、`explore` | [Awesome 总目录](https://github.com/sindresorhus/awesome)、[OSSU 计算机自学课程](https://github.com/ossu/computer-science)、[Rust 官方教材目录](https://github.com/rust-lang/book/blob/main/src/SUMMARY.md)、[GitHub Explore 学编程合集](https://github.com/github/explore/tree/main/collections/learn-to-code)。每个目录抽 6 项，OSSU 读建议先修课和预估时长。链接目标未逐项核实，部分课程可能收费，不自动报名。 |
| 关，需联系标识 | `wiki`、`crates` | [Wikipedia API](https://www.mediawiki.org/wiki/API%3AQuery) 按日期从 16 个主题抽 4 个，选取英文词条简介、[Wikidata](https://www.wikidata.org/wiki/Wikidata%3AData_formats) 标识和修订链接。仅提供 Wikidata 关联入口。[crates.io](https://crates.io/data-access) 读最多 20 个 Rust 新包。 |

### 让评论里的作品浮上来

`hn_branches` 与 `hn` 可分别关闭。每轮回看最近约 30–31 小时。先从最近 500 条有评论的投稿里，按讨论数选至多 3 个 GitHub 主帖、2 个 Show HN 或社交媒体主帖。将帖子 ID 合并为一次评论查询，最多看最近 500 条评论，仅保留父 ID 直接指向主帖的一级评论。大讨论串会挤占这个窗口。

对每条评论，提取不同仓库的 GitHub 链接，或保留投稿者补充及出现第一人称制作、发布、维护线索的外链。过滤 HN 自链和指向主帖同一仓库的路径。按自述、投稿者同名、仓库链接三种信号排序，最多 12 条。`via` 指向评论，`extra` 指向主帖，时间属于评论。英语自述可能指另一件事，转载者与项目作者也可能不同。不能凭此推定作者身份、证明原创或确认性能。采集器不访问这些外链。

例如主帖指向社交媒体，[这条评论](https://news.ycombinator.com/item?id=50963567)附有仓库链接。这可以说明该机制为何有用，未承诺任意历史帖子都能挤进当天的五个讨论窗口。

### 添加学科与订阅

默认 23 项在 `feeds.DISCIPLINES`。当前表用 OpenAlex 领域、子领域和主题 ID 分层，并对信息论和工业设计使用固定英文短语。安全工程涵盖风险、可靠性和质量，认知科学部分由实验与认知心理学近似，生物学偏生态与演化。这些是选题入口，可能命中相邻方向。

可在本地数据目录 `UU_DATA` 新建 `disciplines.json`，下次采集即读入，无需修改策略。选取 [OpenAlex 分类](https://help.openalex.org/data/topics/) 的真实编号。支持 `field`、`subfield` 及 `topic`，防止把用户笔记误写成外部查询，新增项只发送编号，不上传标签。

```json
[
  {"label":"教育学","level":"subfield","id":"3304"},
  {"label":"化学","level":"field","id":"16"}
]
```

在「信息来源」点击「添加 RSS」，填写不含账号、密钥、端口和查询参数的公开 HTTPS 地址。预览会访问该站，确认后导入预览内容并启用采集。预览在 15 分钟后失效。点击「OPML」可导出已启用的 RSS 和 Atom 订阅，对应本机地址 `http://127.0.0.1:8765/api/subscriptions.opml`。

在代码里添加一个内置公开订阅时，把 `_feed("新的稳定ID", "显示名称", "学科", "https://来源域名/路径")` 追加至 `feeds.SOURCES` 列表内，然后重启或重新安装运行副本。此举会信任新主机，需先确认它确实是公开数据服务。程序也接受已信任域名下的 `type="rss"` 来源字典。全新协议请实现独立解析函数，从 `collect` 分派，用 `_item` 返回统一字段，为异常、空结果、过期与重复条目补测试。

### 网络边界与访问条件

- 默认只会向已启用来源发送公开选题、时间窗、文章或仓库标识等请求。不会把私人笔记、个人模型、反馈、收藏、浏览历史或本机密钥传给采集源。外部服务器仍可见网络出口 IP 和匿名应用标识。
- 只有启用对应来源并明确提供环境变量时，才会将 `UU_WIKIMEDIA_CONTACT` 或 `UU_CRATES_CONTACT` 作为 User-Agent 的联系方式发送给对应服务。可使用公开联系页网址，遵守 [Wikimedia 请求标识指引](https://foundation.wikimedia.org/wiki/Policy%3AWikimedia_Foundation_User-Agent_Policy) 和 [crates.io 访问说明](https://crates.io/data-access)。默认后台服务不会从个人资料获取这些信息。启动代理需要单独配置进程环境，终端里的临时变量不会自动传给 launchd。
- 仅通过 HTTPS 访问内置域名或用户指定的公开订阅域名，端口 443，验证 TLS，拒绝重定向、私网和回环地址。域名解析后直连已检查的地址。使用 198.18.0.0/15 作 Fake-IP 的代理环境中，内置域名允许此范围，自定义域名需单独选择兼容选项。仍验证原主机名的 TLS 证书。每个响应限制 4 MB，XML 禁用 DTD 和实体声明，不渲染外部 HTML。
- 默认套接字超时 8 秒，Crossref 为 18 秒，暂时性网络错误和部分 5xx 至多重试一次。遇到 403、429、服务端指明 Retry-After 或证书校验错误，结束当轮访问并记录来源错误。HTTP 成功响应按需缓存于 `UU_DATA/cache/http.sqlite3`，默认 10 分钟，教材等 24 小时。支持 ETag、Last-Modified、304 再验证，定期清理超过三天未更新的条目。缓存可以删除重建。
- 学术数据库、RSS 和 CMS 随时可能调整结构。Semantic Scholar 匿名检索本机遇到 HTTP 429，OpenReview 的 ICLR 2026 API 请求遇到 HTTP 403。后续先确认公开会场标识、服务授权、配额和重试策略。GitHub Trending 暂用仓库搜索与本机增长快照代替。Anthropic 通用新闻订阅候选地址本机返回 404，Meta AI 候选地址返回网页，当前通过对应项目发布记录和工程博客补充。暂未批量接入学校正式培养方案、完整会议录、全生态依赖图或其他厂商私有接口。可从公开课程目录和获准的元数据接口逐个扩展。

## 复核

`python3 -m unittest test_feeds` 运行离线测试，使用隔离临时目录，任何意外外网请求都会失败。已检查网络白名单、条件请求、失败重试、RSS 增量、原始凭据边界、GitHub 许可与 README 回退、评论层级、课程表变体、摘要重建、日期过滤和依赖交集。

2026-12-30 上海时间，早期版本通过隔离缓存逐个实测的 33 个无需额外配置的适配器均有真实条目，另核查 MIT 12 个课程文件均可解析。两项联系标识来源已探查公开端点与数据形态，常驻自动访问默认关闭，未用任何个人联系方式进行验证。用户数据库中的实际接入数和最新状态以本机的运行日志为准。
