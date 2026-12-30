"""Curated channel directory. All network targets are static and reviewed here."""
RAW = "https://raw.githubusercontent.com/"
# id, display label, topic, URL, editorial description.
DIRECT = [
    ("leanbook", "Lean · 定理证明教材", "数理逻辑", "https://lean-lang.org/theorem_proving_in_lean4/",
     "从 Theorem Proving in Lean 4 目录获取章节和依赖类型、归纳法等基础概念。"),
    ("leanfp", "Lean · 函数式编程", "编程语言", "https://lean-lang.org/functional_programming_in_lean/",
     "从 Functional Programming in Lean 目录定位章节。"),
    ("rattle_docs", "Rattle · 项目导读", "编程语言", RAW+"anthropics/rattle/main/README.md",
     "解析项目维护者列出的语言、证明工具和验证示例。性能、正确性等主张仍需核实。"),
    ("fast", "USENIX · FAST 2026", "存储系统", "https://www.usenix.org/conference/fast26/technical-sessions",
     "按日轮换存储系统会议论文和摘要。"),
    ("atc", "USENIX · ATC 2025", "操作系统", "https://www.usenix.org/conference/atc25/technical-sessions",
     "从早先的系统会议中寻找被新热点遮住的工程工作。"),
    ("hello", "HelloGitHub 月刊", "软件工程", RAW+"521xueweihan/HelloGitHub/master/README.md",
     "拆解当期项目，直达 GitHub 仓库，保留中文介绍和原刊出处。"),
    ("weekly", "阮一峰 · 科技爱好者周刊", "跨学科", RAW+"ruanyf/weekly/master/README.md",
     "分开提取每期的工具、文章和学习资源，保留原刊和原文。"),
    ("csdiy", "CS 自学指南", "计算机科学", RAW+"PKUFlyingPig/cs-self-learning/master/mkdocs.yml",
     "从中文社区的高校课程索引中抽样，保留课程代码和分类。"),
    ("rustcn", "Rust 语言圣经", "编程语言", RAW+"sunface/rust-course/main/src/SUMMARY.md",
     "按目录轮换中文章节，直接阅读所有权、并发和异步编程等材料。"),
    ("rcore", "清华 rCore 操作系统教程", "操作系统", RAW+"rcore-os/rCore-Tutorial-Book-v3/main/source/index.rst",
     "沿教材目录选取操作系统实验章节，展示 Rust 内核的实现步骤。"),
    ("codex_deps", "Codex · Rust 依赖", "编程语言", RAW+"openai/codex/main/codex-rs/Cargo.toml",
     "对照 CLI、core 和工作区三份 Cargo 文件，发现共同依赖及版本约束。"),
    ("anthropic_eng", "Anthropic Engineering", "软件工程", "https://www.anthropic.com/engineering",
     "官方工程文章目录，覆盖工具链、开发实践和模型部署。"),
    ("anthropic_research", "Anthropic Research", "人工智能", "https://www.anthropic.com/research",
     "官方研究目录中的报告和文章，保留作者提供的摘要。"),
    ("nsdi", "USENIX · NSDI 2026", "网络工程", "https://www.usenix.org/conference/nsdi26/technical-sessions",
     "按日轮换会议程序中的网络系统论文和摘要。"),
    ("osdi", "USENIX · OSDI 2026", "操作系统", "https://www.usenix.org/conference/osdi26/technical-sessions",
     "按日轮换会议程序中的系统论文和摘要，直达会议原文。"),
    ("hf_spaces", "Hugging Face Spaces", "人工智能", "https://huggingface.co/api/spaces",
     "公开应用与交互演示，按平台趋势抽取。只取元数据。"),
    ("hf_models", "Hugging Face Models", "人工智能", "https://huggingface.co/api/models",
     "公开模型的任务标签、许可声明与点赞快照。无需下载权重。"),
    ("hf_datasets", "Hugging Face Datasets", "数据科学", "https://huggingface.co/api/datasets",
     "新近受到关注的公开数据集。只取简介和标签。"),
]
# Deliberately bounded choices at first install. Existing switches always survive updates.
CHINESE = [
    ("v2ex", "V2EX · 分享创造", "软件工程", "https://www.v2ex.com/feed/create.xml"),
    ("v2program", "V2EX · 程序员", "软件工程", "https://www.v2ex.com/feed/programmer.xml"),
    ("oschina", "开源中国", "软件工程", "https://www.oschina.net/news/rss"),
    ("infoq", "InfoQ 中文", "软件工程", "https://www.infoq.cn/feed"),
    ("meituan", "美团技术团队", "软件工程", "https://tech.meituan.com/rss.xml"),
    ("cf_cn", "Cloudflare 中文", "网络工程", "https://blog.cloudflare.com/zh-cn/rss/"),
    ("solidot", "Solidot", "科技与社会", "https://www.solidot.org/index.rss"),
    ("qbit", "量子位", "人工智能", "https://www.qbitai.com/feed"),
    ("sspai", "少数派", "产品设计", "https://sspai.com/feed"),
    ("tw93", "潮流周刊", "产品设计", "https://weekly.tw93.fun/rss.xml"),
    ("catcoding", "Cat Coding", "软件工程", "https://catcoding.me/atom.xml"),
    ("codingnow", "云风的 BLOG", "软件工程", "https://blog.codingnow.com/atom.xml"),
]
ARXIV = [
    ("cs.LO","计算机逻辑"),("cs.PL","编程语言"),("cs.GT","博弈论"),("cs.GR","计算机图形学"),
    ("cs.OS","操作系统"),("cs.FL","形式语言"),("cs.IR","信息检索"),("cs.DC","分布式系统"),
    ("cs.DB","数据库"),("cs.RO","机器人"),("cs.CL","计算语言学"),("cs.HC","人机交互"),
    ("cs.SE","软件工程"),("eess.SY","控制与系统"),
]
JOURNALS = [
    ("j_fire","Fire Safety Journal","消防工程","0379-7112"),
    ("j_safety","Safety Science","安全工程","0925-7535"),
    ("j_ress","Reliability Engineering & System Safety","系统工程","0951-8320"),
    ("j_toplas","ACM TOPLAS","编程语言","0164-0925"),
    ("j_org","Organization Science","组织行为学","1047-7039"),
    ("j_nature","Nature","自然科学","0028-0836"),
]
GLOBAL = [
    ("lean_rel", "GitHub Releases · Lean 4", "数理逻辑", "https://github.com/leanprover/lean4/releases.atom"),
    ("rocq_rel", "GitHub Releases · Rocq", "数理逻辑", "https://github.com/rocq-prover/rocq/releases.atom"),
    ("cmu_cs", "CMU · 计算机学院", "计算机科学", "https://www.cs.cmu.edu/news/feed"),
    ("jmlr", "JMLR · 机器学习期刊", "数据科学", "https://jmlr.org/jmlr.xml"),
    ("distill", "Distill · 图解经典", "人工智能", "https://distill.pub/rss.xml"),
    ("redblob", "Red Blob Games", "计算机图形学", "https://www.redblobgames.com/blog/posts.xml"),
    ("hillel", "Hillel Wayne", "形式化方法", "https://www.hillelwayne.com/post/index.xml"),
    ("linux", "Linux 内核版本", "操作系统", "https://www.kernel.org/feeds/kdist.xml"),
    ("producthunt", "Product Hunt", "产品设计", "https://www.producthunt.com/feed"),
    ("hfb", "Hugging Face Blog", "人工智能", "https://huggingface.co/blog/feed.xml"),
    ("inside_rust", "Inside Rust", "编程语言", "https://blog.rust-lang.org/inside-rust/feed.xml"),
    ("twir", "This Week in Rust", "编程语言", "https://this-week-in-rust.org/atom.xml"),
    ("go", "Go Blog", "编程语言", "https://go.dev/blog/feed.atom"),
    ("postgres", "PostgreSQL", "数据库", "https://www.postgresql.org/news.rss"),
    ("tailscale", "Tailscale", "网络工程", "https://tailscale.com/blog/index.xml"),
    ("slack", "Slack Engineering", "软件工程", "https://slack.engineering/feed/"),
    ("rfc", "RFC Editor", "网络工程", "https://www.rfc-editor.org/rfcrss.xml"),
    ("lwn", "LWN", "操作系统", "https://lwn.net/headlines/rss"),
    ("fowler", "Martin Fowler", "软件工程", "https://martinfowler.com/feed.atom"),
    ("morning", "The Morning Paper", "计算机科学", "https://blog.acolyer.org/feed/"),
    ("rsc", "Russ Cox", "编程语言", "https://research.swtch.com/feed.atom"),
    ("antirez", "Antirez", "数据库", "https://antirez.com/rss"),
    ("lilian", "Lilian Weng", "人工智能", "https://lilianweng.github.io/index.xml"),
    ("interconnects", "Interconnects", "人工智能", "https://www.interconnects.ai/feed"),
    ("karpathy", "Andrej Karpathy", "人工智能", "https://karpathy.github.io/feed.xml"),
    ("apple_dev", "Apple Developer", "软件工程", "https://developer.apple.com/news/rss/"),
    ("yc", "Y Combinator", "创业与产品", "https://www.ycombinator.com/blog/rss"),
    ("google_r", "Google Research", "计算机科学", "https://research.google/blog/rss/"),
    ("bair", "Berkeley AI Research", "人工智能", "https://bair.berkeley.edu/blog/feed.xml"),
    ("pmlr", "PMLR · 机器学习会议录", "人工智能", "https://proceedings.mlr.press/feed.xml"),
    ("nist", "NIST · 标准与测量", "系统工程", "https://www.nist.gov/news-events/news/rss.xml"),
    ("fds_release", "GitHub Releases · FDS", "安全工程", "https://github.com/firemodels/fds/releases.atom"),
    ("smv_release", "GitHub Releases · Smokeview", "安全工程", "https://github.com/firemodels/smv/releases.atom"),
    ("openai_status", "OpenAI 服务事件", "系统工程", "https://status.openai.com/history.rss"),
    ("gh_status", "GitHub 服务事件", "系统工程", "https://www.githubstatus.com/history.rss"),
    ("claude_status", "Claude 服务事件", "系统工程", "https://status.claude.com/history.rss"),
]
CROSS = [
    ("tao", "Terence Tao", "数学", "https://terrytao.wordpress.com/feed/"),
    ("cook", "John D. Cook", "应用数学", "https://www.johndcook.com/blog/feed/"),
    ("quanta", "Quanta Magazine", "数学与自然科学", "https://www.quantamagazine.org/feed/"),
    ("owid", "Our World in Data", "社会科学", "https://ourworldindata.org/atom.xml"),
    ("sep", "斯坦福哲学百科", "哲学", "https://plato.stanford.edu/rss/sep.xml"),
    ("aeon", "Aeon", "哲学", "https://aeon.co/feed.rss"),
    ("behavior", "Behavioral Scientist", "心理学", "https://behavioralscientist.org/feed/"),
    ("neuro", "Nature Neuroscience", "神经科学", "https://www.nature.com/neuro.rss"),
    ("human", "Nature Human Behaviour", "认知科学", "https://www.nature.com/nathumbehav.rss"),
    ("computational", "Nature Computational Science", "计算科学", "https://www.nature.com/natcomputsci.rss"),
    ("econlib", "Econlib", "经济学", "https://www.econlib.org/feed/"),
    ("nber", "NBER 工作论文", "经济学", "https://back.nber.org/rss/new.xml"),
    ("ieee", "IEEE Spectrum", "系统工程", "https://spectrum.ieee.org/feeds/feed.rss"),
    ("nasa", "NASA", "空间科学", "https://www.nasa.gov/feed/"),
    ("sciencenews", "Science News", "自然科学", "https://www.sciencenews.org/feed"),
    ("designboom", "designboom", "工业设计", "https://www.designboom.com/feed/"),
    ("smashing", "Smashing Magazine", "交互设计", "https://www.smashingmagazine.com/feed/"),
    ("ciechanow", "Bartosz Ciechanowski", "物理学", "https://ciechanow.ski/atom.xml"),
]
DEFAULTS = set("""leanbook rattle_docs ax_pl ax_gt ax_gr ax_lo hillel hello weekly csdiy rustcn rcore codex_deps anthropic_eng anthropic_research osdi
                  hf_spaces hf_models hf_datasets v2ex meituan cf_cn twir google_r
                  quanta owid sep behavior fds_release j_fire j_safety""".split())
GROUPS = {
    "开源与产品": "lean_rel rocq_rel github github_old deepseek hf_spaces hf_models hf_datasets crates pypi producthunt codex claude fds_release smv_release",
    "社区与创作者": "redblob hillel hn hn_branches lobsters willison hello weekly v2ex v2program oschina infoq solidot qbit sspai tw93 catcoding codingnow twir lwn fowler morning rsc antirez lilian interconnects karpathy yc",
    "论文与研究": "fast atc cmu_cs jmlr arxiv hf classics crossref osdi nsdi openai deepmind msr apple nature usenix anthropic_research google_r bair pmlr nber neuro human computational",
    "课程与依赖": "leanbook leanfp rattle_docs distill openstax mit npm wiki awesome ossu rustbook explore csdiy rustcn rcore codex_deps sep",
    "工程与标准": "linux rust meta nvidia cloudflare meituan cf_cn anthropic_eng hfb inside_rust go postgres tailscale slack rfc apple_dev nist",
    "事故与复盘": "postmortems openai_status gh_status claude_status",
}
_GROUP = {k: group for group, keys in GROUPS.items() for k in keys.split()}
KINDS = {k: label for label, keys in {
    "foundation":"leanbook leanfp rattle_docs distill csdiy rustcn rcore codex_deps sep rfc",
    "project":"hello hf_spaces hf_models hf_datasets producthunt",
    "paper":"fast atc jmlr osdi nsdi nber", "counter":"openai_status gh_status claude_status"
}.items() for k in keys.split()}
# An editorial family is a conservative way to avoid counting multiple desks as independent.
FAMILIES = {k: family for family, keys in {
    "Hacker News":"hn hn_branches", "GitHub":"github github_old explore gh_status",
    "Hugging Face":"hf hf_spaces hf_models hf_datasets hfb", "OpenAlex":"openalex classics",
    "Anthropic":"anthropic_research anthropic_eng claude claude_status rattle_docs",
    "OpenAI":"openai openai_status codex codex_deps", "Cloudflare":"cloudflare cf_cn",
    "Nature":"nature neuro computational human", "Apple":"apple apple_dev",
    "Google":"deepmind google_r", "V2EX":"v2ex v2program", "Firemodels":"fds_release smv_release",
    "Rust":"rust rustbook inside_rust", "USENIX":"osdi nsdi usenix atc fast", "Lean":"lean_rel leanbook leanfp"
}.items() for k in keys.split()}
FAMILIES.update({"ax_"+code.split(".")[-1].lower():"arXiv" for code,_ in ARXIV})
FAMILIES["arxiv"]="arXiv"
FAMILIES.update({key:"Crossref" for key,_,_,_ in JOURNALS})
FAMILIES.update(crossref="Crossref",j_nature="Nature")
_GROUP.update({key:"论文与研究" for key in FAMILIES if key.startswith("ax_")})


def register(sources, source):
    for key,title,domain,issn in JOURNALS:
        sources.append(source(key,title+" · 题录","paper",domain,
            "https://api.crossref.org/journals/"+issn+"/works",
            f"Crossref 公开元数据 · ISSN {issn}，保留题名、DOI 与实际给出的摘要。题录不代表全文开放。",
            key in DEFAULTS,adapter="journal"))
        _GROUP[key]="论文与研究"
    for code, topic in ARXIV:
        key = "ax_"+code.split(".")[-1].lower()
        sources.append(source(key, "arXiv · "+code+" "+topic, "paper",topic,
                              "https://rss.arxiv.org/rss/"+code,
                              f"{topic}分区的独立订阅，含新稿、交叉收录和修订。日期为公告日期。",
                              key in DEFAULTS, adapter="rss"))
    for entry in DIRECT + CHINESE + GLOBAL + CROSS:
        key, label, domain, url, *note = entry
        text = note[0] if note else f"{domain} · 公开 RSS / Atom 订阅"
        if key.endswith("_status"):
            text = "服务商公开的事件通知与修复进度，不据此推定根因。"
        if key in {"fds_release", "smv_release"}:
            text = "Firemodels 官方版本记录，保留版本标签并标识测试构建。"
        sources.append(source(key, label, KINDS.get(key, "news"), domain, url, text,
                              key in DEFAULTS, adapter=key if note else "rss"))
    chinese = {r[0] for r in CHINESE} | {"hello", "weekly", "csdiy", "rustcn", "rcore"}
    for s in sources:
        key = s["id"]
        group = _GROUP.get(key, "跨学科")
        cadence = 6
        if s["type"]=="journal":
            cadence=24
        elif key in "github github_old hn hn_branches lobsters codex claude deepseek pypi crates".split() or key.endswith("_status"):
            cadence = 2
        elif key in "arxiv hf".split():
            cadence = 3
        elif group == "课程与依赖" or key in "classics openalex postmortems osdi nsdi hello weekly".split():
            cadence = 20
        elif group in {"跨学科", "论文与研究"}:
            cadence = 12
        s.update(group=group, lang="中文" if key in chinese else "多语" if key in {
            "github","github_old","deepseek","hf_models","hf_datasets","hf_spaces","openalex","classics"
        } else "英文", family=FAMILIES.get(key, s["name"]), interval=cadence)


def family(key):
    return FAMILIES.get(key, key)


def feed_family(host, sources):
    """Two custom feeds from one host share a vote, including matching official feeds."""
    from urllib.parse import urlsplit
    host = host.lower().removeprefix("www.")
    groups = {family(s["id"]) for s in sources
              if (urlsplit(s['url']).hostname or '').removeprefix("www.")==host}
    return next(iter(groups)) if len(groups)==1 else host
