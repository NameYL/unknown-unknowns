"""Find recurring terms using distinct works and publishers, independently of clicks."""
from collections import Counter,defaultdict
from functools import lru_cache
import datetime as dt
import json
import math
import re
import unicodedata

import channels
import identity

# Merge surface forms, never ask an external service what the reader knows.
SYNONYMS = [
    "WebAssembly|Wasm|Web Assembly", "RISC-V|RISC V", "PostgreSQL|Postgres",
    "JavaScript|JS", "TypeScript|TS", "Kubernetes|K8s", "WebGPU|Web GPU",
    "强化学习|reinforcement learning", "世界模型|world model|world models",
    "语音识别|speech recognition|automatic speech recognition|ASR",
    "混合专家|mixture of experts|mixture-of-experts|MoE",
    "向量数据库|vector database|vector databases", "生成模型|generative models|generative model",
    "图神经网络|graph neural network|graph neural networks|GNN",
    "提示词注入|prompt injection", "模型蒸馏|knowledge distillation|model distillation",
    "检索增强生成|retrieval augmented generation|RAG",
    "推测解码|speculative decoding", "多模态|multimodal|multi-modal",
    "微调|fine tuning|fine-tuning", "低秩适配|low-rank adaptation|LoRA",
    "推理时计算|test-time compute|inference-time compute",
    "状态空间模型|state space models|state space model", "向量检索|vector search",
    "卷积神经网络|convolutional neural networks|CNN", "代码生成|code generation",
    "静态分析|static analysis", "程序综合|program synthesis", "并行计算|parallel computing",
    "分布式系统|distributed computing|distributed systems", "类型系统|type system|type systems",
    "编译器|compiler|compilers", "机器人|robotics", "粒子系统|particle system",
    "内存安全|memory safety|memory-safe", "垃圾回收|garbage collection",
    "数据库|database|databases", "深度学习|deep learning", "状态机|state machine|state machines",
    "图形处理器|GPU|GPUs", "形式化验证|formal verification|formally verified|formal methods",
    "依赖类型|dependent types|dependent type theory", "定理证明|theorem proving|theorem prover",
    "键值缓存|KV cache|KV-cache", "多智能体协作|multi-agent|multi agent|multiagent|多智能体",
    "博弈论|game theory|game theoretic", "数据可视化|data visualization",
    "文本转语音|text to speech|TTS", "人工智能代理|AI agents|AI agent|agentic AI",
]
# Exclude navigational boilerplate and uninformative superlatives.
IGNORE = set("""ai llm llms api sdk ui cli html pdf json xml http https url rss us eu uk usa mit sql gpl bsd
  pro gpu gpus cpu cpus css app apps db i ii iii iv mac os gpu ux ide pdf php phd www oss fig
  gb mb kb tb ms ml linux code python openai google github hn arxiv hugging huggingface
  this how when that why where from your best with what who which while into using use uses new
  our their data model models show paper work results task tasks current system systems tools tool
  prove study studies online large small very first second third last more than over year years
  under about built build user users one two three free research post state time can all runs run
  training high higher based support fast better real open source language languages web method
  methods performance design analysis problem approach problems different performance approaches
  simple learning agent agents server local only limited low important leading general number
  art well via through recent however existing next public information set supports
  day today hello release released version updates framework official making world human
  javascript runtime how work engineering software project projects provides provide efficiently
  evaluation framework automated practical example examples range database review scalable efficient
  online systems science ai-powered see requires evidence yet without guide applications application
  before after direct people network networks million neural current frameworks multiple modern series
  enough optimal features solution solutions report mostly like read written browser moving platform
  create available directly arbitrary possible future code benchmark benchmarks and are for the does
  they could would can cannot should must may might you yours there their these those does have been our can better need into through might more some many very what why how such when using from normal neural data researchers common key scale end point allow company version framework platform""".split())
GENERIC = set("""open-source self-hosted real-time real-world high-quality large-scale end-to-end
    high-performance general-purpose long-term short-term low-cost low-latency state-of-the-art
    ready-to-use proof-of-concept next-generation open-access easy-to-use first-class
    closed-source open-weight open-weights oss-security full-stack user-friendly
    command-line state-dependent trade-offs text-based well-known web-based domain-specific""".split())
MACHINE = re.compile(r"(?<![a-zA-Z0-9])(?:[A-Za-z][a-z]{1,20}[A-Z][a-zA-Z0-9]{1,38}|"
                     r"[A-Z][A-Z0-9]{2,10}s?|[A-Za-z0-9]{3,20}(?:-[A-Za-z]{3,18}){1,3})(?![a-zA-Z0-9-])")
CJK = re.compile(r"[\u4e00-\u9fff]{2,7}(?:模型|缓存|编译|渲染|协议|学习|压缩|记忆|检索|验证|引擎|语言|智能体|算法|数据库|推理|网络|机器人|系统|设计|计算|定理|悖论|理论)")


@lru_cache(1)
def _matcher():
    table = {}
    for group in SYNONYMS:
        label,*names = group.split("|")
        for spelling in [label]+names:
            table[spelling.casefold()] = label
    pattern = re.compile(r"(?<![a-z0-9])(?:"+"|".join(re.escape(x) for x in sorted(table,key=len,reverse=True))+r")(?![a-z0-9])")
    return table,pattern


@lru_cache(maxsize=6000)
def _extract(title,note):
    table,pattern = _matcher()
    terms = {}
    for text,shown in [(note[:450],False),(title[:220],True)]:
        text = unicodedata.normalize("NFKC",text)
        text = re.sub(r"https?://\S+|[\w.-]+@[\w.-]+", " ", text)
        for raw in MACHINE.findall(text):
            key = raw.casefold()
            if key in table or key in IGNORE or key in GENERIC or key.startswith(("http","non-")):
                continue
            if raw.endswith("s") and raw[:-1].isupper():
                key = key[:-1]
            terms[key] = (raw,shown,"shape")
        if shown:
            # Sliding title pairs, with both words substantive. Only repeated pairs are surfaced.
            for match in re.finditer(r"(?i)(?=\b([a-z][a-z]{2,23}) +([a-z]{3,23})\b)",text):
                words = tuple(w.casefold() for w in match.groups())
                key = " ".join(words)
                if key in table or any(w in IGNORE for w in words) or key in GENERIC:
                    continue
                terms[key] = (" ".join(match.groups()),True,"pair")
            for part in re.split(r"[和与的在是了为一用把有到与给上可对与或，。]",text):
                for word in CJK.findall(part):
                    if word not in table:
                        terms[word]=(word,True,"pair")
        for m in pattern.finditer(text.casefold()):
            name = table[m[0]]
            terms[name.casefold()] = (name,shown,"alias")
    return tuple((key,*v) for key,v in terms.items())


def node_index(nodes):
    table,_ = _matcher()
    result = {}
    for n in nodes:
        if n['id'].startswith('item-'):
            continue
        for name in (n.get('zh',''),n.get('en',''),*n.get('aliases',[])):
            if not name:
                continue
            key = name.casefold()
            result[table.get(key,key).casefold()]=n
    return result


def _excerpt(key,item,heading):
    """Provide the actual matched spelling, including translated aliases."""
    terms,_ = _matcher()
    text = unicodedata.normalize("NFKC",item["title"][:220] if heading else item.get("note","")[:450])
    text = re.sub(r"\s+"," ",text)
    forms = [term for term,name in terms.items() if name.casefold()==key] or [key]
    for term in sorted(forms,key=len,reverse=True):
        boundary = bool(re.fullmatch("[a-z0-9 -]+",term))
        pattern = r"(?<![a-z0-9])"+re.escape(term)+r"s?(?![a-z0-9])" if boundary else re.escape(term)
        match=re.search(pattern,text,re.I)
        if match:
            a,b = match.span()
            return {"where":"标题" if heading else "摘要","word":match[0],
                    "prefix":("…" if a>56 else "")+text[max(0,a-56):a],
                    "suffix":text[b:b+90]+("…" if b+90<len(text) else "")}
    return None


def detect(items,nodes,limit=32):
    """No inferred ignorance. Deduplicate by work, require multiple editorial families."""
    records = defaultdict(dict)
    aliases = node_index(nodes)
    works,titles_seen=set(),set()
    for item in items:
        if not item.get('title') or not item.get('id'):
            continue
        title = re.sub(r"[\W_]+","",unicodedata.normalize("NFKC",item['title']).casefold())
        event = item.get("event") or (identity.event(item) if item.get('url') else item["id"])
        if event in works or (title and title in titles_seen):
            continue
        works.add(event)
        titles_seen.add(title)
        for key,name,heading,method in _extract(item['title'],item.get('note','')[:450]):
            records[key][item['id']] = (name,heading,method,item)
    groups = []
    for key,docs in records.items():
        if len(docs)<2:
            continue
        families=set()
        titles=0
        domains=Counter()
        display=Counter()
        for name,heading,method,item in docs.values():
            titles+=heading
            display[name]+=1
            domains[item.get('domain','综合')]+=1
            # The primary payload contains this term. A second URL pointing to the same
            # paper cannot establish that the other outlet also used the word.
            families.add(item.get('family') or channels.family(item.get("source","")))
        if len(families)<2 or (not titles and len(families)<3):
            continue
        if method=='pair' and titles<2:
            continue
        if method=='shape' and (key.endswith(('-based','-like','-level','-free','-specific')) or
                              (len(key)<4 and len(families)<3)):
            continue
        n = aliases.get(key)
        # A user-confirmed concept and an unassessed node are different states.
        level = n.get("level",0) if n else None
        hint = "outside" if not n else "unrated" if not level else "known"
        score = (1.5*math.log2(len(families))+math.log2(1+titles)+.6*math.log2(len(domains))
                 +.25*math.log2(len(docs))+.42*(method=="alias"))
        # Prefer a small set of independent examples to a wall of links from the same publisher.
        evidence,used=[],set()
        ordered = sorted(docs.values(),key=lambda p:(p[1],p[-1].get("seen",""),p[-1]['id']),reverse=True)
        for _,heading,_,item in ordered:
            group=item.get('family') or channels.family(item["source"])
            if group in used:
                continue
            used.add(group)
            example={k:item.get(k,'') for k in ("title","source","source_name","url","id","domain","seen")}
            example['excerpt']=_excerpt(key,item,heading)
            evidence.append(example)
            if len(evidence)>=5:
                break
        if len(evidence)<2:
            continue
        title=display.most_common(1)[0][0]
        if method=="pair" and any(w in IGNORE for w in key.split()):
            continue
        if '-' in title and title.casefold().split('-')[0] in IGNORE and method=='shape':
            continue
        groups.append(dict(name=title,status=hint,level=level,node=n['id'] if n else "",method=method,
            families=len(families),count=len(docs),headline=titles,domains=list(domains),examples=evidence,
            key=key,score=round(score,3),first=min(d.get('seen','') for _,_,_,d in docs.values())))
    groups.sort(key=lambda x:(-x['score'],x['name'].casefold()))
    return groups[:limit]


def annotate(items,nodes):
    """Attach a small, inspectable signal only to eligible non-independent candidates."""
    chosen = {g["key"]:g for g in detect(items,nodes,limit=24)
              if g["status"]=="outside" and g["headline"]>=2 and g["families"]>=3}
    for item in items:
        if item.get("kind")=="explore":
            continue
        hits = [chosen[key] for key,name,heading,method in _extract(item['title'],item.get("note","")[:450])
                if heading and key in chosen]
        if hits:
            best = max(hits,key=lambda g:g["score"])
            item["cross_term"] = {k:best[k] for k in ("name","families","count")}



def sample(db,lo,hi,cap=4000):
    import store as st
    enabled={s[0] for s in db.execute('SELECT id FROM sources WHERE enabled=1')}
    docs=[]
    for row in db.execute("""SELECT data FROM items WHERE seen>=? AND seen<?
            AND id IN (SELECT item FROM origins WHERE source IN (SELECT id FROM sources WHERE enabled=1)
                       AND payload!='{}') ORDER BY seen DESC,id LIMIT ?""",(lo,hi,cap+1)):
        item=json.loads(row[0])
        if item['source'] not in enabled:
            options=[json.loads(r[0]) for r in db.execute("""SELECT payload FROM origins
                WHERE item=? AND payload!='{}' AND source IN (SELECT id FROM sources WHERE enabled=1)
                ORDER BY source""",(item['id'],))]
            item = st._primary(options) | {"seen":item["seen"]}
        docs.append(item)
    return docs[:cap],len(docs)>cap


def overview(db,days):
    import store as st
    from insights import bounds
    if days not in (7,14,30,90):
        raise ValueError("请选择 7 至 90 天内的支持时段")
    end=st.now(st.config(db)).date()
    start=end-dt.timedelta(days=days-1)
    docs,limited=sample(db,*bounds(db,start.isoformat(),end.isoformat()))
    groups=detect(docs,st.nodes(db),limit=60)
    return dict(groups=groups,days=days,docs=len(docs),limited=limited)
