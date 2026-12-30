# 从偶然遇见到主动发现

## 要解决的任务

早上打开工作台，应当能在一屏内判断先读哪两条。每条都要给出能检查的原文、推荐依据和预估投入。晚上回看时，用户应该能回答「这条内容改变了我的哪个选择」。后一个问题比阅读时长更有价值。

一次真实的发现过程说明为什么只订阅关键词会漏掉好内容。

1. 从 [Sculta](https://github.com/wrong-nebula/sculta) 的项目说明可以知道，作者实现的是供 Agent 使用的独立 Rust 三维建模引擎。流传的「重写 Blender」省略了适用范围。
2. [Rattle 的项目元数据](https://api.github.com/repos/anthropics/rattle) 在调研时缺少描述和话题标签。[README](https://github.com/anthropics/rattle) 才说明形式化契约、证明助手和研究预览的边界。只在标题与标签中搜「形式化验证」会漏掉它。
3. 顺着 [Hacker News 讨论中的一条评论](https://news.ycombinator.com/item?id=50953941) 可以找到作者写的 [Cinch 介绍](https://www.iankduncan.com/engineering/2026-11-24-introducing-cinch)。一篇热门投稿可以引出独立开发者的另一条语言设计路线。
4. 两个名字还指向一个交叉项目。[sculta-rattle 首版记录](https://github.com/ShuaixinHuang/sculta-rattle/releases/tag/v0.1.0) 写明当时以 Rust 兼容构建测试，原生编译与证明仍待完成。早期状态不能直接外推到最新版本。

以上是人工核验的设计案例，不作为日报数据写入。可将这条链作为回归测试的思路，逐步检查系统是否能发现缺描述的项目、评论中的非主角，以及与宣传文案有差异的版本记录。

## 研究如何影响产品

| 研究 | 可验证的设计选择 | 界限 |
| --- | --- | --- |
| Pirolli 与 Card 的 [Information Foraging](https://doi.org/10.1037/0033-295X.106.4.643) 及 [APA 对信息线索的解释](https://www.apa.org/monitor/2012/03/information) | 让来源、主题、成本和解释先出现。需要时才展开应用和详细依据。每期条目有限，另设信息流供主动探索。 | 滑动、点开、停留本身都不能证明学习发生。 |
| [个性化检索与结果多样化](https://www.microsoft.com/en-us/research/publication/improving-personalized-web-search-using-result-diversification/) | 先获取覆盖不同意图的候选，再使用个人信号重排。每日保留跨领域与独立探索名额。 | 如果召回已经排除陌生学科，重排无法补救。 |
| Hogan 等的 [Knowledge Graphs](https://kgbook.org/) | 用稳定 ID 表示概念，关系有方向、类型和解释。图谱与个人模型共用同一节点。 | 左右位置、距离、节点大小都不能作为因果或掌握程度的证据。 |
| Corbett 与 Anderson 的 [Knowledge Tracing](https://doi.org/10.1007/BF01099821) | 让熟悉程度随有证据的事件更新，允许本人纠错，保留时间和判断依据。 | 原研究有答题和技能观测。这里缺少标准化测验，采用可解释的自评等级，不把页面行为换算成贝叶斯掌握概率。 |
| Settles 的 [Active Learning Literature Survey](https://minds.wisc.edu/items/37538f44-36ae-413e-8967-e6c831e17a8e) | 提供低成本的主动标注入口。未来可优先询问会改变多项推荐的高不确定节点，例如课程的共同前置概念。 | 这是后续的提问策略，当前反馈由用户主动触发。需要允许跳过。 |
| [MemGPT](https://arxiv.org/abs/2310.08560) 与 [LongMemEval](https://arxiv.org/abs/2410.10813) | 长期记忆分开存放原始事件和当前判断。读取时只选当前任务需要的事实。验收时检查更正、时间先后、证据不足时保留未知。 | 长对话摘要可能丢掉相互矛盾的证据。摘要不能覆盖用户后来的更正。 |

## 现有产品与可复用能力

| 产品或开源组件 | 可借鉴或直接接入的部分 | 最小版的取舍 |
| --- | --- | --- |
| [RSSHub](https://github.com/DIYgod/RSSHub)、[FreshRSS](https://freshrss.github.io/FreshRSS/en/users/03_Main_view.html)、[Miniflux](https://miniflux.app/docs/api.html) | 订阅源转换、列表和阅读视图、订阅与文章 REST 接口 | 有公开源时直接消费。已有聚合器可作为未来的上游适配器，避免强制再运行三个服务。 |
| [Feedly AI](https://feedly.com/ai)、[Inoreader](https://www.inoreader.com/features/) | 按概念监测、统一阅读、搜索和监控 | 把需要持续跟踪的主题与独立探索分开，默认不会将个人画像上传到这类服务。 |
| [GitHub Trending](https://github.com/trending)、[Hacker News API](https://github.com/HackerNews/API) | 发现短期热度和开发者讨论，沿评论树追踪作者自述与替代方案 | 热门程度仅提供候选线索。将原始项目和社区说法分开核验。 |
| [NewsNow](https://github.com/newsnext/newsnow)、[TrendRadar](https://github.com/sansan0/TrendRadar) | 多源快速浏览、订阅聚合、热点筛选和可选的分析与通知 | 吸收来源分组和异常提示的交互。个人知识证据、经典回溯和跨学科推荐在本地独立维护。 |
| [Zotero](https://www.zotero.org/support/collections_and_tags)、[Obsidian](https://obsidian.md/help/plugins/graph) | 同一条目进入多个集合，围绕一个节点浏览邻居，按标签和文本缩小范围 | 收藏与研究状态共享内容标识。图谱优先展示可读的局部关系，并提供等价的文字浏览入口。 |
| [Semantic Scholar Research Feeds](https://webflow.semanticscholar.org/faq/what-are-research-feeds)、[OpenAlex Works](https://help.openalex.org/data/works/)、[Connected Papers](https://www.connectedpapers.com/about) | 文献反馈、文献实体与主题、根据共引和共享参考文献找相似论文 | 引用邻居适合拓展候选。相似论文间可以没有直接引用，不能把相似关系写成引用或前置关系。 |

表中是产品调研与复用决策。实际接入和最近一次运行结果以数据源管理、项目部署文档为准。

## 反馈和验证

| 用户行为 | 可以据此更新 | 应保留的未知 |
| --- | --- | --- |
| 把 Agent Memory 列作兴趣 | 兴趣或选题线索 | 第一次接触和掌握程度 |
| 第一次听说 | 此前自报陌生，此刻有接触证据 | 对原理的理解 |
| 以前听说过 | 存在较早接触 | 更早接触的确切时间 |
| 非常有价值、暂时没有价值 | 对当前推荐的评价 | 个人知识水平、其他学科的价值 |
| 加入待读、深入研究 | 个人行动意愿 | 是否读完、是否成功应用 |
| 不感兴趣 | 当前偏好 | 客观质量和未来需要 |
| 自我更正并记录实践 | 按本人陈述修正等级、补充依据 | 未提及的其他技能 |

建议验收时连续检查三个场景。其一，首次导入兴趣种子后，观察 L0、没有反馈和本人确认陌生能否区分。其二，在同一条记录上分别标记陌生与高价值，刷新后两者都应保留。其三，从知识图谱进入邻居，检查来源与联系理由，手工更正后返回个人模型查看结果。效果统计必须给出分母或样本量，空样本不当作零准确率。未标注的曝光应与明确负反馈分开。

## 前端维护和复核

工作台由 static/index.html、static/style.css 和 static/app.js 提供。服务端提供同源 [API](API.md)。页面不依赖 CDN，不下载远程图片或字体。卡片、图谱、个人模型、收藏与历史报告从同一份本地数据读取。哈希路由可以直接定位页面，例如 #graph 和 #status。搜索快捷键为 ⌘K 或 Ctrl+K，阅读时按左右方向键切换条目。窄屏点开列表项进入详情，用「列表」返回原处。

图谱显示焦点节点与一跳邻居，点选邻居可继续展开。学科和理解程度过滤节点与邻居，文本仅检索焦点。每组桌面最多 10 个邻居，手机最多 4 个，可翻页。画布支持拖动、缩放和复位，下方列出有向关系和解释。反馈中的「第一次听说」描述阅读前状态，节点的 L1 描述首次接触之后的状态。

更改界面后，建议先在与正式个人档案分离的临时数据目录运行服务，使用真实采集的材料复核以下行为。

1. 桌面、平板和手机宽度下依次打开全部 12 页，检查整页不出现横向滚动。在手机详情里打开「反馈」，确认所有选择可以通过滚动触达。
2. 分别评价同一条卡片的熟悉度和个人价值，切换待读，再在图谱核对理解程度。刷新后检查持久化结果。
3. 新建含有特殊字符的测试节点，确认界面只呈现纯文本，按别名可以找到它，来源链接只接受 HTTP 或 HTTPS。
4. 按来源和标题检索归档资料，检查图谱筛选与缩放、修改设置、切换数据源、下载报告。跨日或运行补采任务后，确认日报日期和最近成功时间符合本地时区。

本轮用隔离服务和无头 Chrome 复核了 320、375、390、768、1024、1130、1280、1440 像素宽度。上述验证反映响应式布局，实际 iOS Safari 的触控、系统字体和下载交互仍需真机复核。
