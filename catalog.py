"""Curated vocabulary, teaching examples and typed connections. No reading claims."""

import curriculum

# id | Chinese | English | domain | short definition | suggested exercise | reading
# A short w: link points to a general reference rather than a primary study.
_TERMS = """
agent|智能体|AI agent|人工智能|智能体在观察环境后选择工具或行动，并根据结果决定下一步。|在一次代码修改记录中标出观察、行动、结果与停止条件。|https://www.anthropic.com/engineering/building-effective-agents
codex|Codex 命令行工具|Codex CLI|软件工程|Codex CLI 在终端中组织代码阅读、修改和测试等任务。|沿仓库中的 codex-rs 目录查看状态模块如何声明异步依赖。|https://github.com/openai/codex
deepseek|DeepSeek 智能体框架|DeepSeek Harness|软件工程|这个开源框架把多种智能体能力组织成插件。|从一个插件的入口追踪它何时得到上下文、何时交还控制权。|https://github.com/deepseek-ai/deepseek-harness
claude|Claude 编程助手|Claude Code|软件工程|Claude Code 把编码任务与项目环境中的工具调用连接起来。|比较项目规则和一次性任务说明各适合存放在哪里。|https://github.com/anthropics/claude-code
multi|多智能体协作|Multi-agent systems|人工智能|多个智能体通过分工与通信完成共同或相互关联的任务。|对同一份调研任务比较独立检索与分工汇总各遗漏了哪些证据。|https://www.anthropic.com/engineering/multi-agent-research-system
a2a|智能体间协议|Agent2Agent Protocol|网络工程|A2A 规定不同智能体之间如何描述能力和交换任务状态。|画出远端任务从提交到完成的时序，单独标出调用方断线的时刻。|https://a2a-protocol.org/latest/
mcp|模型上下文协议|Model Context Protocol|网络工程|MCP 定义应用与工具、资源及提示模板提供方之间的交互。|区分查询一篇已存文章和调用工具触发一次采集。|https://modelcontextprotocol.io/specification/latest
harness|智能体运行环境设计|Harness engineering|软件工程|工具、权限、状态记录和检查机制共同约束模型能做什么。|把一次失败拆成判断错误、工具错误与验收遗漏，分别找可重放的证据。|https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents
context|上下文工程|Context engineering|人工智能|在有限的上下文内选择、组织和更新完成任务所需的信息。|给同一任务只换证据摆放位置，检查答案能否引用正确段落。|https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents
memory|智能体记忆|Agent memory|人工智能|让跨会话保存的信息在需要时重新进入模型上下文。|对用户偏好存下时间和证据，确认新偏好能取代冲突的旧记录。|a:2310.08560
recovery|任务状态迁移与恢复|Checkpoint and recovery|软件工程|持久化进度能让中断的流程从可识别的位置继续。|设想日报已写入而状态还没更新时程序退出，检查重跑会否增加一份。|https://docs.langchain.com/oss/python/langgraph/durable-execution
inference|大模型推理性能|LLM inference|计算机体系结构|首次生成前的输入处理和后续逐步生成，有不同的延迟与资源消耗。|用短输入长输出和长输入短输出分别记录首字延迟与每秒生成量。|https://huggingface.co/docs/transformers/main/llm_optims
token|文本分词|Tokenization|人工智能|分词器将文本分解成模型词表中的单元，字符数与单元数可以不同。|比较相同意思的中文、英文和 JSON 在同一个分词器下各占多少单元。|https://huggingface.co/docs/transformers/tokenizer_summary
kv|键值缓存|KV cache|计算机体系结构|逐步生成时复用前面位置的键和值，省去重复计算，同时占用内存。|固定模型和并发量，把上下文长度加倍，比较缓存占用与总内存。|https://huggingface.co/docs/transformers/kv_cache
edge|端侧模型|On-device models|计算机体系结构|在用户设备上进行模型推理时要共同考虑内存、功耗与响应时间。|用同一组中文问题比较两种量化版本的准确率和峰值内存。|https://github.com/ml-explore/mlx-lm
transformer|Transformer 架构|Transformer|人工智能|通过注意力等模块组合不同位置的表示。|在一个翻译片段中区分源句位置和正在生成的目标词。|a:1706.03762
attention|注意力机制|Attention|人工智能|按查询与键的匹配程度加权组合值向量。|用三个候选词手算一次加权求和，观察一个权重变大后其他权重的变化。|a:1706.03762
vla|视觉语言动作模型|Vision-language-action model|人工智能|把图像观察和语言任务映射到动作表示。|固定指令更换物体位置，查看评测是否真的要求动作随观察改变。|a:2406.09246
jepa|联合嵌入预测架构|Joint embedding predictive architecture|人工智能|在潜在表示空间中预测被遮挡或将来出现的信息。|对照预测像素与预测特征两个目标，列出各自可能忽略的图像细节。|a:2301.08243
rust|Rust 语言|Rust|编程语言|Rust 通过所有权、借用等约束管理内存和资源。|读一个函数签名，判断调用后原字符串能否继续使用。|b:ch04-01-what-is-ownership
ownership|所有权|Ownership|编程语言|值由所有者负责释放，移动一个值通常会让原绑定失效。|把 String 交给函数，再改成借用 &str，比较返回后还能用哪个变量。|b:ch04-01-what-is-ownership
lifetime|引用生命周期|Lifetimes|编程语言|生命周期标注表达引用有效期之间的约束，不延长对象本身的寿命。|给返回较长字符串切片的函数画图，判断两个输入中哪个先失效。|b:ch10-03-lifetime-syntax
borrow|借用检查器|Borrow checker|编译原理|编译器检查引用是否有效，以及访问同一数据的借用能否共存。|先保留列表首项的引用再追加元素，比较在追加前后使用引用时的检查结果。|b:ch04-02-references-and-borrowing
cargo|Rust 构建与包管理|Cargo|软件工程|Cargo 从清单解析依赖，协调构建与测试。|在同一仓库对照 Cargo.toml 的版本要求与 Cargo.lock 的具体版本。|https://doc.rust-lang.org/cargo/guide/dependencies.html
tokio|Tokio 异步运行时|Tokio|软件工程|Tokio 提供任务调度、计时器和异步输入输出。|把网络等待与 CPU 密集的解析分开，检查解析是否拖慢同线程计时器。|https://docs.rs/crate/tokio/latest
runtime|异步运行时|Async runtime|操作系统|运行时在任务就绪时推进计算，让等待中的任务让出执行机会。|跟踪两个下载请求从等待到被唤醒的先后顺序。|https://tokio.rs/tokio/tutorial/async
concurrency|并发模型|Concurrency|操作系统|把多个可能交错推进的计算组织成可协调的任务。|对比用消息队列与共享计数器统计完成任务时的同步需求。|b:ch16-02-message-passing
poll|操作系统事件通知|I/O multiplexing|操作系统|应用可以等待多个文件描述符就绪，再处理相应事件。|对比 macOS 的 kqueue 与 Linux 的 epoll 分别如何登记读取事件。|https://docs.rs/mio/latest/mio/struct.Poll.html
rattle|Rattle 语言|Rattle|编程语言|Anthropic 的研究预览将类 Rust 系统语言与契约和证明结合。|读一个函数的前置条件，列出没有被契约承诺的行为。|https://github.com/anthropics/rattle
formal|形式化验证|Formal verification|数学|明确规格和假设后，用严格方法检查实现是否满足指定性质。|把任务恢复的目标写成命题，区分「至多发布一次」与「最终会发布」。|https://lamport.azurewebsites.net/tla/tla.html
dependent|依赖类型|Dependent types|编程语言|类型可以依赖具体值，让一部分约束直接进入函数签名。|比较普通列表与长度为 n 的向量，思考哪些拼接错误可在编译前排除。|https://lean-lang.org/theorem_proving_in_lean4/dependent_type_theory.html
antt|AnTT 证明助手|AnTT|数学|Rattle 使用 AnTT 表达契约并检查证明。|阅读 AnTT 的信任假设，分清证明项的检查与源程序含义的转换。|https://github.com/anthropics/rattle/blob/main/antt/README.md
sculta|Sculta 建模引擎|Sculta|工业设计|面向智能体的 Rust 三维建模引擎，覆盖无界面网格建模和预览等工作。|对照仓库列出的导入和导出功能，检查已有 Blender 文件能否直接往返编辑。|https://github.com/wrong-nebula/sculta
os|操作系统|Operating systems|操作系统|操作系统抽象并管理进程、内存、设备与存储。|描出读取本地模型文件时进程、缓存与存储设备各承担的工作。|https://pages.cs.wisc.edu/~remzi/OSTEP/
schedule|多级反馈队列|Multilevel feedback queue|操作系统|根据任务过去的行为在不同优先级队列间移动任务。|模拟十个短查询和一次长索引重建，比较有无定期提升优先级时长任务的等待。|https://pages.cs.wisc.edu/~remzi/OSTEP/cpu-sched-mlfq.pdf
arch|计算机体系结构|Computer architecture|计算机体系结构|研究指令、处理器和存储层次怎样配合执行程序。|为一次矩阵乘法分别估算运算次数和必须搬运的数据量。|https://ocw.mit.edu/courses/6-823-computer-system-architecture-fall-2005/
roofline|屋顶线性能模型|Roofline model|计算机体系结构|用运算强度、内存带宽和算力峰值估计可达到的性能上界。|对同一模型比较单请求生成与批处理时的每字节运算次数。|https://doi.org/10.1145/1498765.1498785
distributed|分布式系统|Distributed systems|计算机科学|多个节点靠通信协作，必须面对延迟、局部失败和状态不一致。|画出执行成功却丢掉回执的时序，标出调用方无法确认的状态。|https://pdos.csail.mit.edu/6.824/
clock|逻辑时钟|Logical clocks|计算机科学|用事件之间的先后约束记录因果顺序，避免仅依赖机器时钟。|给两个智能体的发送和接收日志编号，找出无法判定先后的两次操作。|https://lamport.azurewebsites.net/pubs/time-clocks.pdf
transactions|数据库事务|Database transactions|数据库|事务把一组数据库更新作为一个整体提交或回滚。|把保存任务结果和标记完成放进同一事务，在两次更新之间模拟中断。|https://www.postgresql.org/docs/current/tutorial-transactions.html
wal|预写日志|Write-ahead logging|数据库|先记录足够的日志，再写数据页，以便崩溃后恢复。|比较 SQLite 的 WAL 文件与主文件何时包含新提交，检查备份是否一致。|https://sqlite.org/wal.html
idempotent|幂等性|Idempotence|网络工程|重复执行同一请求与只执行一次具有相同的预期效果。|让两次日报写入使用同一个日期和类型作为唯一键，检查记录总数。|https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.2
ir|信息检索|Information retrieval|计算机科学|从文档集合寻找与需要匹配的证据，并按相关性排序。|用三条有标准答案的笔记问题比较关键词搜索与语义搜索的前五个结果。|https://nlp.stanford.edu/IR-book/
inverted|倒排索引|Inverted index|数据库|从词项直接定位包含它的文档，缩小检索范围。|给三条中文笔记按双字片段建立词表，找出交集里缺失的同义表达。|https://www.sqlite.org/fts5.html
network|网络工程|Computer networking|网络工程|研究数据如何经由分层协议在设备间传递。|把一次域名访问拆成名称解析、连接建立、请求与响应四段测时。|https://www.rfc-editor.org/rfc/rfc1122
openwrt|OpenWrt 路由系统|OpenWrt|网络工程|OpenWrt 为路由器等设备提供可配置的 Linux 系统。|查看网络配置说明，分开记录物理设备、逻辑接口和地址的关系。|https://openwrt.org/docs/guide-user/network/network_configuration
tailscale|Tailscale 组网|Tailscale|网络工程|Tailscale 在设备之间建立虚拟网络，连接路径可能经过中继。|对照官方连接类型说明，判断延迟上升是否值得先检查所经路径。|https://tailscale.com/kb/1257/connection-types
control|控制理论|Control theory|控制理论|研究如何调节输入，让系统在扰动下接近指定目标。|分别画出目标队列长度、实际长度和采集并发数随时间的变化。|https://fbsbook.org/
feedback|反馈控制与延迟|Feedback control|控制理论|控制器依据观测偏差调整动作，反馈延迟会改变闭环行为。|用纸笔模拟看到上轮积压就把并发翻倍，比较立即反馈和延迟两轮的队列。|https://fbsbook.org/
game|博弈论|Game theory|博弈论|多个决策者的选择相互影响，单方的收益取决于其他方的行为。|比较团队按个人任务数与按共同验收结果计分时，各方是否还愿意帮助排错。|https://oyc.yale.edu/economics/econ-159
nash|纳什均衡|Nash equilibrium|博弈论|给定其余参与者的策略，任何一方单独改变策略都不能提高自身收益。|用两种报告策略画出收益表，寻找双方都没有单独改动动力的格子。|w:Nash_equilibrium
safety|安全工程|Safety engineering|安全工程|通过识别危险、分析失效场景和验证约束来降低系统风险。|给自动化任务标出损失、潜在危险和负责执行约束的组件。|https://psas.mit.edu/get_file.php?name=STPA_handbook.pdf
stpa|系统理论过程分析|System-Theoretic Process Analysis|安全工程|STPA 关注控制者在特定情境下发出或遗漏的动作如何导致危险。|画出规划器、执行器与审批人，检查撤销批准后旧指令仍生效的路径。|https://psas.mit.edu/get_file.php?name=STPA_handbook.pdf
fire|消防工程|Fire protection engineering|安全工程|结合火灾现象、人员行为和工程设施研究火灾中的安全问题。|查清一份公开模拟报告里的烟气参数来自测量还是输入假设。|https://www.nist.gov/el/fire-research-division-73300
fds|火灾动力学模拟器|Fire Dynamics Simulator|安全工程|NIST 发布的 FDS 用来模拟火灾环境中的流动与热输运。|对照 FDS 验证和确认手册，区分代码检查与实验对照各能回答什么。|https://pages.nist.gov/fds-smv/manuals.html
validation|验证与确认|Verification and validation|系统工程|验证检查实现是否符合规定，确认评估模型是否适合预定用途。|把一个模拟任务的验收拆成数值检查和对照实验两列，查看缺了哪类证据。|https://pages.nist.gov/fds-smv/manuals.html
"""

_TERMS += """
bayes|贝叶斯更新|Bayesian updating|数学|把已有判断和新证据的似然结合起来更新概率。|用一百个提案的基准通过率估计一次高评分究竟提供了多少信息。|w:Bayesian_inference
conservation|守恒定律|Conservation law|物理学|在指定条件下，系统的某些总量保持不变。|用收支表检查一段模拟中总量的变化是否能由边界通量和内部源项解释。|w:Conservation_law
queue|排队论与利特尔法则|Little’s law|系统工程|在稳定且长期平均量存在的条件下，平均在系统的数量等于吞吐率乘平均逗留时间。|一个稳定队列每小时完成 12 项，平均逗留半小时，检查平均在途数量是否接近 6。|https://doi.org/10.1287/opre.9.3.383
emergence|涌现|Emergence|复杂系统|局部规则和相互作用可以在整体上产生单个成员没有的模式。|比较让每个任务各自立即重试与集中错峰重试时，拥堵如何随时间改变。|w:Emergence
rate|率失真理论|Rate–distortion theory|信息论|给定可接受的平均失真，研究表示信息所需的最低速率。|给摘要的约束遗漏、数值误差和措辞变化分别计分，比较压缩后的任务成功率。|w:Rate%E2%80%93distortion_theory
forage|信息觅食|Information foraging|认知科学|人会依据线索估计继续在一处查找与转向其他来源的收益。|记录浏览第五篇同主题文章的新增证据，再与切换学科后的第一篇比较。|https://doi.org/10.1037/0033-295X.106.4.643
plasticity|突触可塑性|Synaptic plasticity|神经科学|神经元之间的传递效能可以随活动发生变化。|读一幅长期增强实验图，找出刺激发生的时刻和前后比较的量。|w:Synaptic_plasticity
spacing|间隔效应|Spacing effect|心理学|将学习分散到多个时段常有助于延迟回忆，效果依赖任务与时间间隔。|用两组术语分别集中复习和分次复习，一周后都做无提示回忆。|https://doi.org/10.1037/0033-2909.132.3.354
opportunity|机会成本|Opportunity cost|经济学|选择一种方案时放弃的最佳替代方案也有价值。|比较两小时完善采集脚本和两小时补读一篇经典论文各会带来什么。|w:Opportunity_cost
bottleneck|瓶颈与约束|Theory of constraints|管理学|识别限制整体产出的环节，优先改善这个环节。|记录一周采集、阅读、实践的完成量，判断扩充来源是否能增加已验证的发现。|w:Theory_of_constraints
transactive|交互记忆系统|Transactive memory|组织行为学|团队通过共享「谁知道什么」来协调知识的存取。|让各研究角色维护证据目录，换人后测试能否找回一个结论的原始出处。|w:Transactive_memory
falsify|可证伪性|Falsifiability|哲学|考察哪些可能的观察会与一个理论冲突。|给「个性化会增加有效发现」预先写出一条能使自己放弃它的观测结果。|https://plato.stanford.edu/entries/popper/
paradigm|范式转变|Paradigm shift|科学史|库恩用范式讨论科学共同体怎样改变研究范例和问题标准。|对照两代研究综述，标出曾被当成噪声、后来变成核心问题的现象。|https://plato.stanford.edu/entries/thomas-kuhn/
niche|生态位|Ecological niche|生物学|物种的生存条件、资源利用和生态作用共同描述它所处的位置。|比较同一片森林中两种鸟的觅食高度和时间，区别栖息地相同与资源利用相同。|w:Ecological_niche
affordance|可供性|Affordance|工业设计|环境或器物为特定行动者提供哪些可行的动作。|对照推门板和拉手，记录首次使用者会尝试哪个动作，再检查界面按钮。|w:Affordance
weak|弱关系的力量|The strength of weak ties|社会学|联系不紧密的人有时连接着彼此隔离的社群，带来圈外信息。|把最近十条线索按最初发布者归组，看看五个渠道是否都在转述同一个人。|https://doi.org/10.1086/225469
mmr|最大边际相关性|Maximal marginal relevance|信息检索|选择下一篇文档时，同时奖励相关性并惩罚与已选文档的相似度。|对一篇论文的原文、两篇转载和一个反例排序，看加入去重惩罚后的变化。|https://doi.org/10.1145/290941.291025
bandit|汤普森采样|Thompson sampling|数学|按各选项的后验分布抽取可能收益，再选择本次估计最优的一项。|比较只被评价一次的学科和积累了十次反馈的学科各自的抽样波动。|a:1707.02038
lbd|基于文献的发现|Literature-based discovery|信息检索|用多份文献共有的中间概念产生尚待验证的新联系。|把状态恢复和数据库文献中的「重放」连起来，再查两者各允许什么副作用。|https://doi.org/10.1086/601720
lost|长上下文的中间位置效应|Lost in the Middle|人工智能|论文在部分受测模型和检索任务中观察到，关键证据位于中段时表现下降。|固定一个提问，把目标段落移到开头、中间和末尾，分别记录引用正确率。|a:2307.03172
failure|多智能体协作失败分类|Why Do Multi-Agent LLM Systems Fail?|人工智能|研究者从系统设计、智能体间协调、验证与终止等角度整理了观测到的失败。|挑三次失败，检查是遗漏了要求、重复劳动，还是无人检查最终结果。|a:2503.13657
spec|证明的适用边界|Rattle contract semantics|编程语言|Rattle 指南举例说明，缺少额外契约时某些函数仍可能触发 panic 或永不返回。|找一段返回值契约，单独标出正确性、终止性和异常三类承诺。|https://github.com/anthropics/rattle/blob/main/rattle/docs/GUIDE.md
measurement|指标替代目标的风险|Goodhart’s law|经济学|当代理指标成为优化目标时，行为改变可能削弱它与真实目标的关系。|把日报按点击量和按决策影响各排一次，查看前五名的差别。|w:Goodhart%27s_law
"""
# Each transfer states a testable condition and at least one limit.
TRANSFERS = {
    "stpa": ("multi", "怎样发现各组件都正常、组合起来却出错的任务？",
             "若能标出控制权和反馈路径，可按缺失、误发和时机错误检查控制动作。开放式对话很难枚举全部危险。"),
    "transactions": ("recovery", "重启后为何任务已经完成却找不到结果？",
                     "结果与进度在同一事务范围时可以一起提交。已经发出的外部消息无法靠数据库回滚撤回。"),
    "rate": ("context", "上下文要缩短一半，允许丢掉哪些信息？",
             "任务有可度量的错误代价时才能比较压缩方案。若遗漏罕见禁令代价极大，平均失真可能掩盖风险。"),
    "schedule": ("multi", "如何避免一次长调研挡住所有短查询？",
                 "任务可分段且有可观测的等待时间时可以借用分级调度。外部工具调用未必能抢占或暂停。"),
    "feedback": ("agent", "为什么越是追着积压量调整并发，队列波动越大？",
                 "要能测量目标、延迟和可调输入。模型输出与外部限流会变化，不能直接套用固定增益。"),
    "transactive": ("multi", "如何减少多个角色各自重复检索同一事实？",
                    "分工稳定且证据可寻址时可以记录谁保管了什么。角色更替时目录可能过期，仍需回到原文。"),
    "queue": ("inference", "吞吐率不变时，多排几个并发请求会怎样？",
              "只有统计边界一致且长期稳定时才可用平均值估算。它不能预言突发流量下最慢的请求要等多久。"),
    "weak": ("ir", "为什么加了许多订阅却很少看到新方向？",
             "若能追溯原始发布者，可以检查来源是否跨越社群。新社群并不保证证据可靠。"),
    "falsify": ("formal", "实验过关能否证明程序对所有输入都正确？",
                "可清楚陈述预期行为时，反例能推翻全称判断。找不到反例不能替代证明。"),
    "conservation": ("fds", "除了对比图像，还可以怎样检查一个模拟结果？",
                     "先明确系统边界及全部源汇项，再核算收支。收支吻合无法单独保证空间分布正确。"),
    "nash": ("multi", "每个执行者都拿到了高分，为什么整体结果仍很差？",
             "有清晰策略和激励时，可检查谁有动机单独改变行为。智能体未必理性，均衡也未必是全局最优。"),
    "bottleneck": ("agent", "吞吐量翻倍为何仍没有更多任务通过验收？",
                   "能分别观察生成、审查和交付的完成量时，可以定位限制整体速度的步骤。多条路径共享资源时，瓶颈可能随任务组合移动。"),
    "forage": ("context", "什么时候应停止追加同一来源的段落？",
               "能估计新段落增加多少独立证据时，可比较切换来源的边际收益。涉及罕见但关键的约束时，提前停止会漏读。"),
    "affordance": ("mcp", "工具有哪些能力，可以让调用方一眼看懂吗？",
                   "工具名和参数能可靠传递用法时，可以借鉴界面设计的可见线索。模型对文字的反应需要实测，不能直接套用人的操作习惯。"),
    "opportunity": ("inference", "为了缩短一秒延迟，总共需要放弃什么？",
                    "知道算力、维护时间和其他候选任务时，可以比较同预算下的替代收益。未量化的可靠性损失不应被计作零。"),
    "emergence": ("distributed", "单个任务的合理重试会怎样改变整个队列？",
                  "许多任务共享同一服务时，独立重试会相互影响。模拟出的拥塞形态仍依赖流量分布和重试间隔。"),
    "bayes": ("safety", "一个很准的报警器为何还会产生大量误报？",
              "有基准发生率与条件检测率时可估计报警后的风险。若环境已变或样本有偏，需要重新估计这些量。"),
}
COUNTERS = {
    "lost": ("context", "把检索到的材料全塞进窗口一定更好吗？", "先测证据位置敏感性，再决定是否需要扩大窗口。旧模型上的结果需要在当前模型上复测。"),
    "failure": ("multi", "再加入一个智能体就能提高成功率吗？", "与同预算的单智能体比较，确认新增分工能抵消协调和验收成本。"),
    "spec": ("rattle", "有了形式化证明，还需要审查需求吗？", "先核对规格覆盖的性质与信任边界，再决定哪些测试可以减少。"),
    "measurement": ("agent", "点击率变高能说明有效发现更多吗？", "用后续实践与决策改变记录校验点击指标，同时保留没有反馈的样本。"),
    "validation": ("fds", "数值结果稳定就足以说明现实预测可靠吗？", "分别检查数值误差与针对目标场景的实验数据，避免跨场景套用结论。"),
}
# Starter topics for a new database. They carry no evidence of mastery.
_SEEDS = set("agent codex multi rust ir control".split())
_ALIASES = {
    'agent': ['智能体','agent','agents','AI Agent'], 'multi':['multi-agent','multiple agents','多智能体'],
    'recovery':['checkpoint','durable execution','state recovery','状态恢复','上下文迁移','状态迁移'],
    'memory':['long-term memory','agent memory','长期记忆'], 'inference':['inference','decoding','prefill','推理速度'],
    'kv':['KV Cache','kv-cache','key-value cache','键值缓存'], 'edge':['on-device','端侧模型','local LLM'],
    'codex':['Codex'], 'vla':['VLA'], 'jepa':['JEPA','I-JEPA'], 'a2a':['A2A'], 'mcp':['MCP'],
    'distributed':['distributed computing','分布式'], 'fds':['FDS'], 'formal':['formal methods','定理证明','theorem proving'],
    'sculta':['wrong-nebula/forma'], 'safety':['system safety'], 'stpa':['STPA'], 'ir':['RAG','retrieval','检索'],
    'lbd':['LBD','文献发现'], 'mmr':['MMR'], 'bandit':['bandits','multi-armed bandit','多臂老虎机'],
    'schedule':['MLFQ','任务调度'], 'wal':['WAL'], 'queue':["Little's law",'排队论'],
    'transactions':['事务','transactional'], 'rate':['rate-distortion'], 'token':['tokens','Token'],
    'harness':['harness','智能体框架'], 'os':['操作系统','operating system'], 'attention':['self-attention'],
    'rust':['Rust language'], 'control':['feedback control'],
}
_PREREQS = {
    'multi':'distributed concurrency', 'context':'ir token', 'recovery':'transactions idempotent', 'memory':'ir transactions',
    'inference':'arch transformer', 'a2a':'network distributed', 'mcp':'network', 'edge':'arch',
    'vla':'transformer', 'jepa':'attention', 'kv':'attention', 'transformer':'attention', 'rattle':'formal',
    'lifetime':'ownership', 'borrow':'lifetime', 'tokio':'concurrency', 'wal':'transactions',
    'schedule':'os', 'poll':'os', 'openwrt':'network', 'tailscale':'network', 'clock':'distributed',
    'stpa':'safety', 'fds':'fire conservation', 'bandit':'bayes', 'mmr':'ir', 'nash':'game', 'feedback':'control',
}
_RELATED = {
    'agent':'harness multi mcp', 'harness':'context recovery', 'context':'memory kv', 'multi':'a2a clock',
    'deepseek':'harness', 'claude':'context', 'jepa':'vla', 'edge':'inference', 'inference':'kv roofline',
    'rust':'ownership cargo', 'ownership':'lifetime', 'lifetime':'borrow', 'rattle':'formal', 'formal':'dependent',
    'dependent':'antt', 'runtime':'concurrency poll', 'concurrency':'poll','transformer':'attention','attention':'kv',
    'safety':'stpa validation','fire':'fds','game':'nash', 'control':'feedback', 'os':'schedule',
    'arch':'roofline', 'distributed':'clock idempotent', 'transactions':'wal', 'memory':'inverted',
    'ir':'inverted mmr forage lbd', 'forage':'bandit opportunity', 'network':'openwrt tailscale',
    'bottleneck':'queue', 'emergence':'game', 'spacing':'forage', 'affordance':'sculta', 'paradigm':'falsify',
}
_DEPS = [
    ('codex','rust','Codex CLI 仓库中的 codex-rs 目录包含 Rust 实现。'),
    ('codex','cargo','codex-rs 使用 Cargo 管理工作区和依赖。'),
    ('codex','tokio','codex-rs/state/Cargo.toml 直接列出 Tokio 和运行时特性。'),
    ('tokio','runtime','Tokio 实现异步运行时，负责在任务就绪时推进执行。'),
    ('tokio','poll','Tokio 的事件驱动机制利用操作系统提供的事件队列。'),
    ('sculta','rust','Sculta 官方仓库说明核心建模引擎使用 Rust。'),
    ('rattle','antt','Rattle 契约与证明由 AnTT 表达和检查。'),
]
DEP_URL = {('codex', 'tokio'): 'https://github.com/openai/codex/blob/main/codex-rs/state/Cargo.toml',
           ('codex', 'cargo'): 'https://github.com/openai/codex/blob/main/codex-rs/Cargo.toml'}
_DATES = {'stpa':'2018-03','failure':'2025-03-17','lost':'2023-07-06','memory':'2023-10-12','bandit':'2017-07-07',
          'transformer':'2017-06-12','attention':'2017-06-12','vla':'2024-06-13','jepa':'2023-01-19'}


_TERMS += curriculum.TERMS
TRANSFERS.update(curriculum.TRANSFERS)
COUNTERS.update(curriculum.COUNTERS)
_PREREQS.update(curriculum.PREREQS)
_RELATED.update(curriculum.RELATED)


def _url(link):
    if link == '-':
        return ''
    if link.startswith('w:'):
        return 'https://en.wikipedia.org/wiki/' + link[2:]
    if link.startswith('b:'):
        return 'https://doc.rust-lang.org/book/' + link[2:] + '.html'
    if link.startswith('a:'):
        return 'https://arxiv.org/abs/' + link[2:]
    return link


def catalog():
    result = []
    for row in _TERMS.strip().splitlines():
        if not row:
            continue
        id_, zh, en, domain, description, example, link = row.split('|')
        result.append(dict(id=id_, zh=zh, en=en, domain=domain, aliases=list(_ALIASES.get(id_, [])),
                           description=description, example=example, url=_url(link), published=_DATES.get(id_, ''),
                           prereqs=_PREREQS.get(id_, '').split(), related=_RELATED.get(id_, '').split(),
                           projects=[s for s,t,_ in _DEPS if t == id_], seed=id_ in _SEEDS))
    return result


def edges():
    by_id = {n['id']:n for n in catalog()}
    result = []
    def add(s,t,kind,reason):
        result.append(dict(source=s, target=t, type=kind, reason=reason))
    for s,t,reason in _DEPS:
        add(s,t,'dependency',reason)
    for t,(s,question,limits) in TRANSFERS.items():
        add(s,t,'transfer',question + limits)
    for t,(s,question,limits) in COUNTERS.items():
        add(s,t,'counter',question + limits)
    for n in by_id.values():
        for field, kind, prefix in [('prereqs','prerequisite','建议先理解'), ('related','related','可以接着看')]:
            for t in n[field]:
                node = by_id[t]
                add(n['id'],t,kind, f"{n['zh']}，{prefix}{node['zh']}。{node['description']}")
    return result
