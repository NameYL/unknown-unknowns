"""A compact reading list of decision tests. Exercises and analogies are proposals, not measurements."""

# id | Chinese | English | domain | definition | exercise | reading
TERMS = """
cascade|级联失效|Cascading failures|系统工程|一处异常把更多工作转移到其他组件，当接手方也被压垮，故障就会扩大。|把一个超时任务的每次重试和额外排队画在同一条时间轴上。|https://sre.google/sre-book/addressing-cascading-failures/
shedding|负载丢弃|Load shedding|分布式系统|资源接近饱和时，先拒绝部分可降级任务，为关键请求保留完成机会。|把摘要、检索和写入分成三级，列出哪些任务可以仅返回原文。|https://sre.google/sre-book/handling-overload/
signals|四个服务观测信号|Four golden signals|系统工程|延迟、流量、错误和饱和度分别说明请求体验、需求、失败和资源余量。|把模型队列等待、单位时间输入、失败比例、显存余量分别填入四栏。|https://sre.google/sre-book/monitoring-distributed-systems/
restoretest|恢复演练|Recovery testing|可靠性工程|存在备份文件只能证明曾写入一份副本。恢复演练检验它能否在时间约束内还原可用状态。|把副本恢复到临时目录，运行一次搜索并核对几条已有反馈。|https://sre.google/sre-book/data-integrity/
postmortem|无责复盘|Blameless postmortem|组织行为学|重建参与者当时掌握的信息、限制和行动，追查系统为何允许错误扩大。|重写一次错误交接记录，保留当时可见的证据，去掉对动机的推断。|https://sre.google/sre-book/postmortem-culture/
burn|错误预算消耗速度|Error budget burn rate|可靠性工程|把观测到的失败率与目标允许的失败率比较，可以判断当前速度会多快用完容错空间。|每日允许漏收 1% 的条目，连续一小时漏收 5% 时，记录流量后再估算预算消耗。|https://sre.google/workbook/alerting-on-slos/
canary|小流量验证|Canary release|软件工程|在有限范围内让新版本和对照版本运行，先检查退化风险，再决定是否扩大。|用同一份固定资料并排试两种排序，先查漏项，再比较阅读价值。|https://sre.google/workbook/canarying-releases/
jitter|退避与随机抖动|Backoff and jitter|网络工程|让重试间隔增长，再随机打散重试时间，降低大量请求同步返回的概率。|在纸上画出十个任务同时失败后，固定一秒重试和随机延迟的请求峰值。|https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/
isolation|事务隔离|Transaction isolation|数据库|并发事务的隔离级别决定哪些变化可见、哪些并发执行需要中止或重试。|用两张纸模拟两个任务同时领取最后一个名额，写出各自读取和提交的顺序。|https://www.postgresql.org/docs/current/transaction-iso.html
sqlite_limits|嵌入式数据库的适用范围|When to use SQLite|数据库|单机读多写少与多台机器并发写入的约束不同，选型取决于写入竞争、访问位置和可靠性需求。|为当前应用列出同时写入者、最长写入时长与文件所在设备。|https://sqlite.org/whentouse.html
commit|原子提交|Atomic commit|数据库|把多个持久化步骤组织成可恢复的整体，让崩溃后可见的状态落在提交前或提交后。|给落盘、索引更新和提交边界逐一标号，分别模拟断电后重开数据库。|https://www.sqlite.org/atomiccommit.html
wilson|二项比例的区间估计|Wilson score interval|统计学|同样是半数认可，2 次和 200 次评价所支持的精度不同。区间估计展示与观测相容的比例范围。|比较 1/2 与 100/200 的区间宽度，再写下主动反馈可能漏掉哪类人。|https://www.itl.nist.gov/div898/handbook/prc/section2/prc241.htm
blocks|随机区组设计|Randomized block designs|实验设计|先按影响结果的已知条件分组，再在组内随机安排方案，减少条件差异的干扰。|把简单任务与复杂任务分开，在各组中随机指定两个方案。|https://www.itl.nist.gov/div898/handbook/pri/section3/pri332.htm
factorial|全因子实验|Full factorial design|实验设计|同时测试多个因素的水平组合，可以发现一个因素的效果是否随另一个因素变化。|把模型大小与上下文长度各取两档，四种组合使用同一个测试集。|https://www.itl.nist.gov/div898/handbook/pri/section3/pri333.htm
recognition|识别与回忆|Recognition and recall|认知科学|看见线索后认出答案，和在没有线索时主动回忆，需要不同程度的记忆提取。|隐藏定义，用一句话解释事务隔离。再看四个候选答案，比较两次判断。|https://www.nngroup.com/articles/recognition-and-recall/
disclosure|渐进式呈现|Progressive disclosure|交互设计|先呈现作决定所需的核心信息，把次要细节保留到读者需要时展开。|把推荐卡折成题名、判断依据和原文证据三层，请读者找出一条可质疑的主张。|https://www.nngroup.com/articles/progressive-disclosure/
tail|尾延迟|Tail latency|分布式系统|多路并行工作如果要等所有任务返回，少数特别慢的请求也会影响整体时延。|记录一次并行采集最后完成的三个来源，比较它们和中位用时。|https://research.google/pubs/the-tail-at-scale/
debt|机器学习系统的隐性技术债|Hidden technical debt in ML systems|软件工程|数据依赖、隐蔽反馈环和组件耦合会让模型之外的维护成本累积。|把一个特征的上游数据和下游用途都画出来，标出没有明确负责人的环节。|https://research.google/pubs/hidden-technical-debt-in-machine-learning-systems/
info_cascade|信息级联|Information cascades|社会学|一个人观察前人的选择后可能放弃自己的独立信号，后续一致意见因此可能来自同一个起点。|追查三篇报道的第一手出处，把复制同一新闻稿的文章折成一条证据。|https://www.cs.cornell.edu/home/kleinber/networks-book/networks-book-ch16.pdf
attachment|累积优势|Preferential attachment|复杂系统|如果已经拥有更多连接的对象更容易得到新连接，最初的小差距就可能积累。|给两份质量未知的资料不同的初始曝光量，观察按点击数排序如何放大差距。|https://www.cs.cornell.edu/home/kleinber/networks-book/networks-book-ch18.pdf
pagerank|链接结构与排序|Link analysis and web search|信息检索|一个链接的作用取决于指向它的页面及这些页面还指向哪里。链接关系可以提供文字匹配以外的信号。|画四个来源的引用关系，比较按入边数和按来源分摊权重得到的排序。|https://www.cs.cornell.edu/home/kleinber/networks-book/networks-book-ch14.pdf
braess|布雷斯悖论|Braess's paradox|博弈论|当个体各自选择最快路径，增加一条可选通路有时会使均衡下的总体通行时间上升。|画出多个智能体都选择同一低延迟服务时的排队时间，比较限流前后。|https://www.cs.cornell.edu/home/kleinber/networks-book/networks-book-ch08.pdf
counterfactual|反事实因果推理|Counterfactual causation|哲学|追问某个条件发生变化时结果是否仍会出现，借此澄清因果主张依赖的额外假设。|当新提示词与新模型同时上线，列出还缺哪两组测试才能区分效果。|https://plato.stanford.edu/entries/causation-counterfactual/
bounded|有限理性|Bounded rationality|经济学|时间、信息与计算能力受限时，决策者可能采用满足目标的可行规则。|给一次技术调研写下停止条件和错误代价，再估算多读一小时的收益。|https://plato.stanford.edu/entries/bounded-rationality/
repro|科学结果的可复现性|Reproducibility of scientific results|科学哲学|重复分析原始数据和用独立数据检验同一结论，能回答不同问题。|把项目 README 的结果拆成可运行脚本、公开数据、缺失条件和独立验证四栏。|https://plato.stanford.edu/entries/scientific-reproducibility/
abduction|溯因推理|Abduction|哲学|从观察出发构造可能的解释，再比较哪些解释覆盖了更多证据并能给出新预测。|针对一次检索无结果，分别写下无资料、词汇不匹配和索引故障的区分测试。|https://plato.stanford.edu/entries/abduction/
retrieval_practice|提取练习|Retrieval practice|认知心理学|从记忆中主动取回内容是一种学习活动，也能暴露仅靠重复阅读难以察觉的遗忘。|关闭资料，写出今天最想带走的一点，再打开原文检查遗漏。|https://www.retrievalpractice.org/why-it-works
risk|技术风险管理|Technical risk management|系统工程|记录不确定事件、可能后果、监测方式及处理计划，持续追踪风险变化。|把一个外部数据接口纳入风险表，写清停用信号、降级方案和恢复条件。|https://www.nasa.gov/reference/6-4-technical-risk-management/
"""

TRANSFERS = {
    "shedding":("agent","算力不足时，智能体可以先放弃哪些工作？","服务降载可用于区分必须完成的步骤与可选增强。前提是能识别重要性，涉及一致性的步骤不能随意跳过。"),
    "signals":("inference","为什么模型变快了，用户却等得更久？","把模型请求看作一条有队列的服务路径，分别观察响应和资源饱和。四个量都不能代替输出质量。"),
    "postmortem":("multi","如何复盘几个智能体之间的错误交接？","把可用信息和行动约束还原到交接时点。日志缺失时保留未知，避免给模型赋予动机。"),
    "burn":("recovery","一次漏收值得立刻中断当前流程吗？","把允许的失败量换成一段时间内可消耗的预算。缺少总量或损失后果差异巨大时，必须分开评估。"),
    "canary":("harness","怎样提前发现新工作流在少数任务上的退化？","保留旧流程作对照并逐步扩大试用。固定样本只测回放质量，真实用户收益还需明确反馈。"),
    "blocks":("inference","两个推理方案面对的任务难度一致吗？","按任务长度和类型分块，再在块内随机比较。样本太少或条件变化时只能进行描述。"),
    "factorial":("inference","更长上下文对大模型和小模型的作用相同吗？","用完整组合观察交互效应。任务集、硬件和采样设置也要保持可比。"),
    "disclosure":("context","如何让智能体只在需要时读取更多背景？","先提供目录，按线索展开正文。必要限制应始终可见，过早隐藏会造成遗漏。"),
    "tail":("multi","把工作拆得更细一定能缩短总时间吗？","等待全部结果时，要检查最慢分支和合并开销。能提前结束的任务需要另算。"),
    "pagerank":("ir","哪篇文章连接了两个平常分开的领域？","查看链接是否把不同作者连接起来。未采集的链接不可见，链接数量无法证明内容可靠。"),
    "bounded":("agent","代理应该何时停止继续检索？","把时间和算力当作决策成本。先给出最低证据要求，高后果任务需要更严格的停止条件。"),
    "abduction":("agent","系统只返回一个解释，如何找出竞争假说？","将可能的解释并排列出，优先找能区分它们的证据。首选解释仍有可能是错的。"),
    "risk":("harness","工具失效时，哪一步应切换到降级方案？","借用工程项目的风险登记方法，把触发条件和负责动作配对。风险概率需独立估算。"),
}
COUNTERS = {
    "cascade":("multi","给每个任务加上重试，就会更可靠？","在过载条件下，叠加重试会抬高总负载。先设总重试预算，再用超时曲线验证。"),
    "restoretest":("memory","备份成功就意味着记忆可以恢复？","在隔离环境核对恢复耗时、关系和检索结果，再决定原有备份策略是否足够。"),
    "jitter":("agent","统一固定的等待时间能解决限流吗？","检查同时失败的任务会不会同时重试。遵守上游重试时间，并设置次数上限。"),
    "isolation":("multi","用上事务就能消除并发冲突吗？","先确认隔离级别、约束和冲突后的处理，按实际操作顺序构造并发测试。"),
    "sqlite_limits":("memory","项目一增长就有必要迁移到独立数据库服务吗？","测量真正的并发写入量和跨机访问需求，再估算迁移成本。"),
    "wilson":("bandit","三次评价中两次有用，足以调整整个推荐策略吗？","先看分母、区间宽度和反馈选择偏差。支持度有限时只作小幅、可撤销的调整。"),
    "recognition":("spacing","读到时觉得眼熟，就能独立解释吗？","把识别和主动回忆分开测量，优先用具体例子检验理解。"),
    "debt":("agent","模型更新之后，所有旧流程都能自动改善吗？","先画出依赖关系，对容易受输出格式影响的环节做回归检查。"),
    "info_cascade":("multi","五个模型同意就算五份独立证据吗？","核查是否共享检索结果或互相看过答案。保留一轮彼此隔离的判断。"),
    "attachment":("ir","不断按点击量排序就能找到最好的材料吗？","先检查初始曝光是否均衡，保留不依赖点击的独立入口作对照。"),
    "braess":("multi","增加一条快捷路径总会提高吞吐吗？","分别模拟共享端点拥挤和独占端点两种情形。独立决策、拥堵与代价结构是关键假设。"),
    "counterfactual":("harness","效果改善一定由最近的修改引起吗？","列出同时发生的变化，保留原流程作可比对照，缺少可比性时不作因果归因。"),
    "repro":("inference","能运行作者给的示例就足以支持性能结论吗？","先在同样条件下重跑，再换一个独立任务集，分别报告结果。"),
}
PREREQS = {
    "isolation":"transactions concurrency","commit":"transactions wal","cascade":"queue",
    "braess":"game nash","pagerank":"ir","blocks":"bayes","wilson":"bayes",
    "factorial":"blocks","signals":"queue","tail":"queue","burn":"signals",
    "jitter":"network","recognition":"spacing","info_cascade":"weak",
}
RELATED = {
    "cascade":"jitter shedding","jitter":"idempotent","commit":"restoretest","canary":"repro blocks",
    "info_cascade":"attachment","recognition":"retrieval_practice","disclosure":"recognition",
    "postmortem":"risk","counterfactual":"abduction","repro":"counterfactual","debt":"measurement",
    "bounded":"forage","pagerank":"attachment","shedding":"tail","wilson":"blocks",
}
DECISIONS = {
    "shedding":"预先决定哪些请求允许延后，把不可逆写入和必要校验留在受保护的路径上。",
    "signals":"先按等待和运行拆分总时延，再决定增加并行度还是优化单次推理。",
    "postmortem":"把改进措施落实为可观察的交接条件，保留未确认的原因。",
    "burn":"分别给短时突发和慢性失效安排响应阈值，避免一次波动触发长期改造。",
    "canary":"先回放旧记录，保留能一键退回的方案，再扩大新方案的覆盖。",
    "blocks":"按任务类型分别报告差异，检查总体平均值是否只是样本构成改变。",
    "factorial":"如果收益只在某个组合上出现，就限定使用场景，再测其他条件。",
    "disclosure":"在提示中常驻目标、硬约束和目录，其余材料按需展开。",
    "tail":"先测最慢分支，再决定是否减少扇出，或允许部分结果提前返回。",
    "pagerank":"优先核对连接多个领域的原文，独立检查其观点与引用方向。",
    "bounded":"写出停止条件和必要证据，记录多查一轮实际新增了什么。",
    "abduction":"先做一项能排除竞争解释的测试，再动手修改更大范围的流程。",
    "risk":"把健康检查和降级动作相连，恢复后核对漏掉的时间窗口。",
}
