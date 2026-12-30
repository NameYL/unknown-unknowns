"""Bilingual local search. Phrases are joined with AND, aliases within each phrase with OR."""
import re
import unicodedata
from functools import lru_cache

import catalog
from signals import SYNONYMS

# Additional search terms intentionally kept separate from the user's knowledge nodes.
EXTRA = [
    "依赖类型|dependent type theory|dependent types|dependent type|依值类型",
    "缓存 cache caches caching", "数据库 database databases dbms", "事务 transaction transactions",
    "多智能体|multi-agent|multiagent|multi-agent systems|multiple agents|多智能体协作",
    "智能体记忆|agent memory|agentic memory|memory for agents|agent memories|memory systems for agents",
    "智能体|agent|agents|agentic|ai agent", "记忆 memory memories", "推理 inference reasoning",
    "形式化验证|formal verification|formally verified|formal methods|formalization|formalisation|theorem proving|定理证明",
    "检索 retrieval retriever retrieving", "并发 concurrency concurrent", "调度 scheduling scheduler schedulers",
    "博弈论|game theory|game theoretic|game-theoretic|博弈理论",
    "大模型|llm|llms|large language model|large language models|大语言模型",
    "状态迁移|state transfer|state migration|state transition|checkpoint|state recovery|durable execution|状态恢复",
    "操作系统|operating system|operating systems|os", "开源|open source|open-source",
    "生成 generation generative", "智能体框架|agent framework|agent harness|harness",
    "语言模型|language model|language models|语言建模", "上下文 context contexts",
    "工作流 workflow workflows", "模型 model models", "概率 probability probabilistic",
    "分布式|distributed|distributed systems|分布式系统", "图谱|knowledge graph|knowledge graphs|知识图谱",
    "工具 tools tool tooling", "图形学|computer graphics|graphics|计算机图形学", "渲染 rendering renderer",
    "重写 rewrite rewritten rewriting reimplementation", "编译器 compiler compilers",
    "控制理论|control theory|feedback control|控制论", "优化 optimization optimisation", "设计 design",
    "学习 learning", "推断 inference", "评测 evaluation evaluations benchmark benchmarks",
    "机器学习|machine learning", "深度学习|deep learning", "强化学习|reinforcement learning",
    "测试 testing tests", "可靠性 reliability", "系统 system systems", "火灾 fire fires",
    "模拟 simulation modeling modelling simulator", "消防|fire safety|fire protection",
    "时间 time temporal", "神经科学 neuroscience", "经济学 economics", "数学 mathematics math mathematical",
    "语言 language languages", "隐私 privacy", "网络 network networks networking",
    "心理学 psychology psychological", "哲学 philosophy", "认知 cognitive cognition",
    "推荐系统|recommender systems|recommendation|recommender", "搜索 search searching",
    "分词|tokenizer|tokenization", "推理引擎|inference engine|inference server",
    "注意力|attention|self-attention|注意力机制", "内存 memory", "压缩 compression",
    "异步 asynchronous async", "机器人 robot robots robotic robotics", "性能 performance",
    "操作|operation|operations", "故障 failure failures outage incident postmortem",
    "证明|proof|proofs|proving", "依赖 dependencies dependency", "架构 architecture architectures",
]
_CJK = re.compile(r"[\u3400-\u9fff]")
_WORDS = re.compile(r"[\u3400-\u9fff]|[^\W_\u3400-\u9fff]+")
_IGNORED = set("的了和与中在是有等或吗")


def terms(text):
    return _WORDS.findall(unicodedata.normalize("NFKC", text).casefold())


def document(text):
    # FTS5 unicode61 groups entire unspaced sentences as one token.
    return " ".join(terms(text))


def _label(tokens):
    return re.sub(r"(?<=[\u3400-\u9fff]) (?=[\u3400-\u9fff])", "", " ".join(tokens))


@lru_cache(maxsize=4)
def vocabulary(extra=()):
    groups = [(n["zh"], n["en"], *n["aliases"]) for n in catalog.catalog()]
    groups += [s.split("|") for s in SYNONYMS]
    groups += [x.split("|") if "|" in x else x.split() for x in EXTRA]
    result = {}
    for group in groups + list(extra):
        choices = tuple(dict.fromkeys(tuple(terms(s)) for s in group if isinstance(s,str) and 1<len(s)<80))
        for term in choices:
            if term:
                result[term] = tuple(x for x in choices if x and len(x) <= 12)
    return result


def expand(query, extra=(), exact=False):
    words = terms(query)[:75]
    if not words:
        return "", []
    dictionary = vocabulary(extra)
    if exact:
        return '"' + " ".join(words) + '"', []
    i, groups, hints = 0, [], []
    while i < len(words) and len(groups) < 10:
        key = next((tuple(words[i:i+n]) for n in range(min(len(words)-i,12),0,-1)
                    if tuple(words[i:i+n]) in dictionary), None)
        if key:
            reasons = dictionary[key]
            hints.append(dict(term=_label(key), aliases=[_label(w) for w in reasons if w!=key][:7]))
            i += len(key)
        else:
            if words[i] in _IGNORED and len(words)>1:
                i += 1
                continue
            start = i
            i += 1
            while (i<len(words) and _CJK.fullmatch(words[start]) and _CJK.fullmatch(words[i])
                   and words[i] not in _IGNORED and not any(
                       tuple(words[i:i+n]) in dictionary for n in range(1,min(12,len(words)-i)+1))):
                i += 1
            reasons = (tuple(words[start:i]),)
        expr = ['"' + " ".join(w) + '"' for w in reasons[:14]]
        if expr:
            groups.append("(" + " OR ".join(expr) + ")")
    return " AND ".join(groups) or '"' + " ".join(words) + '"', hints


def related_terms(text):
    """Public aliases only. Exact phrase expansion for the reuse checker."""
    _, hints = expand(text)
    return " ".join(label for h in hints for label in h["aliases"])
