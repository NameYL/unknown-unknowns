"""Pure, reproducible recommendation policy. No file, model or network access."""
from __future__ import annotations
from collections import Counter, defaultdict
from datetime import date
from functools import lru_cache
import math
import channels
import curriculum
import lexicon
from identity import canonical, event
import random
import re
from urllib.parse import urlsplit

from catalog import COUNTERS, DEP_URL, TRANSFERS, catalog, edges

DEFAULT = dict(direct=25, foundation=20, frontier=15, transfer=15, explore=15, counter=10)
BASE = {n['id']: n for n in catalog()}
DEPENDENCIES = [e for e in edges() if e['type'] == 'dependency']
STUDY = [
    ('2 分钟', '知道它存在即可'), ('5 分钟', '花5分钟理解概念'),
    ('约 30 分钟', '花30分钟理解原理'), ('约 2 小时', '值得投入数小时实践'),
    ('分多次阅读与验证', '值得长期研究'),
]


def _clip(x):
    return round(max(0., min(1., x)), 4)


def _days(day, published):
    try:
        return (date.fromisoformat(day) - date.fromisoformat(published[:10])).days
    except (ValueError, TypeError):
        return None


def _short(s, length):
    s = ' '.join((s or '').split())
    return s if len(s) <= length else s[:length-1].rstrip() + '…'


def _tokens(text):
    text = text.casefold()
    terms = set(re.findall(r'[a-z][a-z0-9+#.]{1,}',text))
    for word in re.findall(r'[一-鿿]+', text):
        terms.update(word[i:i+2] for i in range(len(word)-1))
    return terms - set('to an in the is with at of on open source for and ai based using from new how this by as llm show hn model large language'.split())


def _match_words(terms, text):
    """Show contiguous matched words, not overlapping Chinese index bigrams."""
    hits = {term for term in terms if term.isascii()}
    for word in re.findall(r'[一-鿿]+',text):
        run = ''
        for i in range(len(word)-1):
            if word[i:i+2] in terms:
                run = (run or word[i])+word[i+1]
            elif run:
                hits.add(run)
                run = ''
        if run:
            hits.add(run)
    return sorted((x for x in hits if not any(x!=y and x in y for y in hits)),
                  key=lambda x:(-len(x),x))[:4]


def _tags(n):
    # Merge vocabulary from a newer catalog without losing local aliases.
    variants = [n.get('en',''),n.get('zh',''),*n.get('aliases',[]),*BASE.get(n['id'],{}).get('aliases',[])]
    more = {'formal':['formally verified','theorem prover','formal specification'],'agent':['agentic'],
            'multi':['multiagent','multi agent'],'memory':['agentic memory','memory for agents'],
            'game':['game-theoretic','game-theory'],'ir':['retriever'],'types':['dependent type theory']}
    return list(dict.fromkeys(s.casefold().strip() for s in variants+more.get(n['id'],[]) if 2<=len(s.strip())<=80))


@lru_cache(8)
def _matcher(pairs):
    # Bind each name to its node once. ASCII boundaries keep "rust" out of "trust".
    table = {k:v for k,v in pairs}
    names = sorted(table, key=len, reverse=True)
    expr = '|'.join(map(re.escape,names))
    return re.compile(r'(?<![a-z0-9])(?:' + expr + r')(?![a-z0-9])'), table


def _matches(text, matcher):
    pattern, table = matcher
    return list(dict.fromkeys(table[m.group()] for m in pattern.finditer(text.casefold()) if m.group() in table))


def _alloc(day, weights):
    """Round 10 seats per issue, offsetting fractional seats on alternate days."""
    weights = {k:max(0.,float(weights.get(k,0))) for k in DEFAULT}
    if not sum(weights.values()):
        return {k:0 for k in DEFAULT}
    ordinal = date.fromisoformat(day).toordinal()
    if weights == DEFAULT:
        # Preserve exactly 2 project + 1 paper + 3 concept slots at default.
        alt = ordinal % 2
        return dict(direct=2+alt, foundation=2, frontier=2-alt, transfer=2-alt, explore=1+alt, counter=1)
    # Systematic sampling with an offset cycling through 1000 evenly spaced phases.
    shift = (ordinal * 619 % 1000 + .5) / 1000
    total = sum(weights.values())
    result = {}
    upto = 0.
    for lane,w in weights.items():
        end = upto + 10*w/total
        result[lane] = math.floor(end+shift) - math.floor(upto+shift)
        upto = end
    return result


def _keys(card):
    return {x for x in (card.get('url'),card.get('node_id'),card.get('en'),card.get('item_id'),
            canonical(card.get('url') or ''),card.get('event')) if x}


def _history(history, day):
    seen = {}
    for h in history:
        age = _days(day,h.get('day',''))
        if age is not None and age <= 0:
            continue
        for key in _keys(h):
            seen[key] = min(seen.get(key,999),age or 1)
        if (age or 1)<=28:
            for key in ('domain','family','source_name'):
                group = h.get(key)
                if group:
                    seen[(key,group)] = seen.get((key,group),0)+1
            for k in _keys(h):
                seen['exposures',k] = seen.get(('exposures',k),0)+1
    return seen


def _feedback(day, events):
    """One outcome per card, recent feedback weighted more. Silence contributes no trials."""
    wins, losses, affinity, bynode, daily = (Counter() for _ in range(5))
    farther = 0.
    outcomes = {}
    for row,ev in enumerate(events):
        action, domain, i = ev['action'],ev.get('domain',''),ev.get('node_id','')
        age = _days(day,ev.get('day',''))
        if age is not None and age < 0:
            continue
        decay = .5 ** ((age or 0)/45)
        if action in ('valuable','impact','not_now'):
            k = ev.get('card_id') or i or str(row)
            if k not in outcomes or action=='impact' or (action=='valuable' and outcomes[k][0]=='not_now'):
                outcomes[k] = (action,domain,ev.get('day',''),decay)
        if action == 'farther':
            farther += decay
        affinity[domain] += {'more':.11,'study':.035,'dislike':-.028,
                             'valid_link':.035,'invalid_link':-.04}.get(action,0.) * decay
        bynode[i] += {'dislike':-.65,'invalid_link':-.42,'master':-.8,'more':.1,'study':.04}.get(action,0.) * decay
    for action,d,stamp,decay in outcomes.values():
        daily[(d,stamp)] += 1
    for action,d,stamp,decay in outcomes.values():
        weight = decay * min(1., 2/daily[d,stamp])
        if action=='not_now':
            # A temporary rejection is weaker and fades sooner than demonstrated utility.
            losses[d] += .4*weight*decay**4
        else:
            wins[d] += weight
    @lru_cache(None)
    def adjustment(domain, i):
        n = wins[domain]+losses[domain]
        draw = 0.
        if n:
            sample = random.Random(f'arm/{day}/{domain}').betavariate(2+wins[domain],2+losses[domain])
            draw = (sample-.5)*.10*n/(n+5)
        return draw + max(-.10,min(.15,affinity[domain])) + (max(-.85,min(.12,bynode[i])) if i else 0.)
    return adjustment,min(.12,farther*.05)


def _grade(card, *, day, seen, adjustment, wide, level=0, relevance=.45,
           leverage=.55, credibility=.85, effort=2, useful=.75, transfer=.4,
           longevity=.9, decision=.7, specificity=.65, bonus=0.):
    independent = card['lane']=='explore'
    card['_canonical'] = canonical(card['url'])
    card['family'] = card.get('family') or card['source_name']
    card['event'] = card.get('event') or card['_canonical']
    age = 999 if independent else min((seen.get(key,999) for key in _keys(card)),default=999)
    repetition = 0. if independent else max(0., 1.-age/45)
    novelty = .65 if independent else (.84,.68,.44,.26,.12,.04)[level] * (1-.45*repetition)
    surprise = novelty * (.44 + .30*(1-relevance) + .26*transfer) * (.4+.6*useful)
    cost = (.07,.16,.38,.73,.97)[effort]
    scores = dict(novelty=novelty, utility=useful, relevance=relevance, serendipity=surprise,
                  credibility=credibility, transferability=transfer, longevity=longevity,
                  leverage=leverage, cost=cost, repetition=repetition, decision=decision)
    card['scores'] = {k:_clip(v) for k,v in scores.items()}
    score = (.11*novelty + .14*useful + .15*relevance + .12*surprise + .12*credibility +
             .08*transfer + .08*longevity + .08*leverage + .12*decision - .08*cost - .27*repetition)
    if not independent:
        preference = adjustment(card['domain'],card['node_id'])
        diversity = min(.075,.005*seen.get(('domain',card['domain']),0))
        diversity += min(.07,.009*seen.get(('family',card['family']),0))
        exposures = max((seen.get(('exposures',key),0) for key in _keys(card)),default=0)
        score += preference + wide * (1-relevance) + bonus - diversity - .035*min(3,exposures)
        score -= .55 if level>=4 else 0.
        card['reasoning'] = dict(exposures=exposures,last_days=age if age<999 else None,
            preference=round(preference,4),diversity=round(diversity,4),level=level)
    else:
        card['reasoning'] = dict(independent=True)
    # Keep the ordering of strong candidates instead of clipping them to identical 100s.
    card['score'] = _clip(score if score<=.9 else .9+.1*(1-math.exp(-10*(score-.9))))
    card['confidence'] = _clip(.51*credibility + .30*specificity + .12*relevance - .14*repetition)
    card['cost'],card['depth'] = STUDY[effort]
    card['minutes'] = (2,5,30,120,None)[effort]
    card['_words'] = _tokens(card['en'] + ' ' + card['title'])
    card['_age'] = age
    return card


def _gap(n):
    if n.get('level'):
        return f"个人记录为 L{n['level']}。{_short(n.get('evidence'),80) or '可按实际情况调整。'}"
    if n.get('seed'):
        return '你列出过这个方向，尚未自评理解程度。兴趣不代表掌握。'
    return '目前没有足够的个人接触证据。L0 仅表示缺少记录，实际可能已了解。'


def _paths(nodes, focus_ids, day):
    paths = defaultdict(list)
    degree = Counter()
    for n in nodes.values():
        strength = max(n.get('interest',0)/5, min(.9,n.get('level',0)/4))
        if n['id'] in focus_ids:
            strength = 1.
        if n.get('last_seen') and 0 <= (_days(day,n['last_seen']) or 0) < 15:
            strength = min(1.,strength+.12)
        for key,kind in [('prereqs','prerequisite'),('related','related')]:
            for target in n.get(key,[]):
                degree[target] += 1
                if strength >= .2:
                    paths[target].append((strength,kind,n['id'],''))
        if strength >= .2:
            for dep in DEPENDENCIES:
                if dep['source'] == n['id']:
                    paths[dep['target']].append((strength,'dependency',n['id'],dep['reason']))
    return paths,degree


# Decision tests for cross-disciplinary transfers. These are suggestions, not findings.
_DECISIONS = {
    'stpa':'给每条外部动作标上批准人、失效条件和反馈信号。若撤销后旧动作仍能执行，就把权限复核移到真正执行的时刻。',
    'transactions':'将本地任务结果和完成标志放进同一事务。涉及外部动作时，另外保存请求标识，重试前核对是否已经生效。',
    'rate':'先列出压缩后必须逐字保留的约束，再比较其余内容删减一半后会漏掉多少关键条件。',
    'schedule':'如果短请求总被长任务挡住，试着给可中断的任务分配时间片，同时检查长任务是否长期得不到处理。',
    'feedback':'先测量从调整并发到看到结果的延迟，再决定两次调节之间至少等多久。',
    'transactive':'把重复出现的检索任务交给一个角色，其他角色按来源索引核对证据，记录交接时遗漏了什么。',
    'queue':'增加并发前先测排队时间和完成率。若完成率无增长而队列变长，调低同时接纳的请求数。',
    'weak':'比较两组订阅中独立作者的占比，优先替换只转载同一批首发文章的来源。',
    'falsify':'先写一个能否定关键假设的最小实例，保留一条未通过的反例作为回归测试。',
    'conservation':'先把输入、输出和内部变化放在同一时间窗内核对，再比较图像细节。',
    'nash':'试着把个人完成量改为共同验收结果，观察角色是否还会把困难步骤推给别人。',
    'bottleneck':'若审查过程已积压，优先缩短验收时间，暂缓增加生成并发。',
    'forage':'对连续三段材料分别记下新增证据的数量，决定是否切换来源。',
    'affordance':'给含糊的工具补上效果和副作用说明，比较同一组任务中选错工具的次数。',
    'opportunity':'把本机内存、维护时间与节省的延迟放在同一张清单中，写出放弃的一个替代方案。',
    'emergence':'比较同步重试和分散重试下的队列峰值，再选重试间隔。',
    'bayes':'按实际基准发生率换算每一千次观察中正确报警与误报的数量，核对评估样本是否偏离现场。',
}
_GUIDES = {
    'inverted':('记忆库里有十万条笔记，如何找到同时提到「缓存」和「延迟」的段落？',
                '智能体记忆需要准确找回错误码、文件名和术语。倒排索引可以直接取出两个关键词对应的文档编号，再求交集。',
                '先把精确词检索作为对照组，统计哪些查询因为使用同义词而漏检，再决定是否增加向量召回。'),
    'attention':('生成下一个词时，之前的哪些中间结果可以复用？',
                 '在常见因果自注意力中，新位置的查询会用到前面位置的键和值。这正是 KV 缓存选择保存的对象。',
                 '先区分首段输入的计算时间和逐词生成时的缓存读取成本，再决定该优化哪一段。'),
    'concurrency':('两个智能体几乎同时更新任务状态，怎样避免一个结果覆盖另一个？',
                   '并发模型决定谁能修改共享状态、修改按什么顺序生效。多智能体分工也要明确任务结果的唯一写入者。',
                   '对比单一写入者接收消息和多个工作线程直接更新数据库两种方式，记录冲突次数和等待时间。'),
}


_DECISIONS.update(curriculum.DECISIONS)


def _concept(n, lane, kind, path, nodes):
    key, name = n['id'],n['zh']
    weight, relation, source, reason = path
    parent = nodes.get(source,BASE.get(source,{}))
    start = parent.get('zh','')
    gap = _gap(n)
    extra = ''
    if lane == 'transfer':
        _,problem,connection = TRANSFERS[key]
        why = f'从{start}看{n["domain"]}的做法。先核对成立条件，再迁移。'
        connection = f'{start} → {name}。{connection}'
        decision = _DECISIONS.get(key, '先比较两组任务的错误率，确认成立条件再采用。')
    elif lane == 'counter':
        _,problem,decision = COUNTERS[key]
        why = f'针对{start}中一个容易被忽略的假设，给出可检查的反例或限制。'
        connection = f'{start} → {name}。这是检验思路，不代表你持有被质疑的观点。'
    elif lane == 'explore':
        problem = f'换到{n["domain"]}，{name}会改变我们观察什么？'
        why = '按日期和学科轮换抽样。此位置独立于兴趣、点击和历史熟悉度。'
        connection = '没有预设个人关联。先看实例，保留也许完全不相关的可能。'
        decision = '做一次小观察，再决定是否为这门学科留出长期阅读时间。'
        gap = '独立抽样没有查询个人理解程度，可能是熟悉的概念。'
    elif relation == 'dependency':
        problem = f'{start} 的实现借助了什么机制？'
        connection = reason
        extra = DEP_URL.get((source,key),parent.get('url',''))
        why = f'沿着 {start} → {name} 反查实现。可以从你关注的工具进入底层技术。'
        decision = '遇到性能或状态问题时，先区分工具逻辑与底层实现的责任。'
    elif relation == 'prerequisite':
        problem = f'处理{start}之前，{name}能帮助检查哪条假设？'
        why = f'你在关注{start}。个人记录里，下面这项基础值得先做一次自测。'
        connection = f'{start} → {name}。建议的理解顺序，可按实际经验调整。'
        decision = f'用下方例子自测，再决定是否先补{name}或直接继续{start}。'
    elif start:
        problem = f'理解{start}后，怎样用{name}解释下一步操作？'
        why = f'沿{start}的邻近概念展开，检查实际操作和预期是否一致。'
        connection = f'{start} → {name}。{_short(parent.get("description"),88)}'
        decision = f'把{name}加入下一次设计评审，先检查下方例子再选方案。'
    else:
        problem = f'从{n["domain"]}回看，{name}在哪些场景有用？'
        why = '从基础读物中回溯，候选资格与今日新闻量无关。'
        connection = f'从{n["domain"]}的实例出发，暂未找到明确的个人关联。'
        decision = '先判断现有做法能否直接复用，避免过早开发新组件。'
    if key in _GUIDES and lane not in ('explore','counter','transfer') and relation!='dependency':
        problem,connection,decision = _GUIDES[key]
    return dict(title=name,en=n['en'],node_id=key,domain=n['domain'],kind=kind,lane=lane,
                summary=n['description'],problem=problem,why=why,gap=gap,connection=connection,
                decision=decision,example=n['example'],url=n['url'],published=n.get('published',''),
                source_name=urlsplit(n['url']).hostname or '基础读物',extra=extra,mechanism=relation)


# Actionable reading questions, kept separate from a source's empirical claims.
_PROMPTS = {
    'multi': ('协作中，谁负责发现未完成的步骤？','比较同一预算下单人完成与分工完成的验收结果。'),
    'agent': ('工具出错后，智能体靠什么证据决定重试或停止？','查一个失败调用能否被识别、重试并留下记录。'),
    'memory': ('旧记忆出错时，后来的修正能否生效？','构造一条被新偏好取代的旧记忆，检查是否仍被召回。'),
    'context': ('哪些内容可以从输入删去而不丢失硬约束？','保持问题不变，只移除一段背景，比较引用和约束遵循情况。'),
    'recovery': ('任务中断时哪些副作用可以安全地重放？','对照中断发生在写入前后两种情况，比较重启后的记录数。'),
    'ir': ('跨语言查询会漏掉哪些已有材料？','选一条中英混合查询，检查前五个结果是否含有原始证据。'),
    'inference': ('加速针对首字延迟还是持续生成？','固定硬件与批量，分开比较输入处理时间和后续生成速度。'),
    'mcp': ('工具接口是否明确了权限和错误处理？','对照一种只读查询与一种状态修改的参数和返回值。'),
    'rust': ('选择 Rust 对这项任务有什么可验证的影响？','查找内存分配、错误处理和构建方式方面的取舍。'),
    'kv': ('缓存节省的计算是否抵得上额外内存？','固定输出长度，按不同输入长度记录吞吐量和内存峰值。'),
    'claude': ('编码工具之间如何共享任务状态？','找出下一次接手任务时仍能取回的三类信息，检查变更记录能否追溯。'),
    'codex': ('工具切换时哪些项目规则会失效？','选一条目录规则，核对切换编码助手前后的生效范围。'),
    'harness': ('哪些检查由运行环境执行，哪些只写在提示里？','观察任务结束时是否有独立于模型自述的验收记录。'),
    'openwrt': ('管理界面能否让用户看清实际网络状态？','用官方配置说明对照界面中设备和逻辑接口的对应关系。'),
}


# Recognize reusable phrases in source text, without turning advertised results
# into independently verified claims. New subjects still carry the original title.
_PHRASES = [
    ('apple silicon','Apple 芯片'), ('llm inference','大模型推理'), ('serving engine','推理服务引擎'),
    ('full duplex','全双工通信'), ('speech-to-speech','语音到语音模型'), ('speculative decoding','推测解码'),
    ('computer use','计算机操作'), ('headless browser','无界面浏览器'), ('create images and videos','图像与视频生成'),
    ('one terminal','统一终端'), ('code review','代码审查'), ('agent harness','智能体运行环境'),
    ('load control','负载控制'), ('kv cache','键值缓存'), ('multi-agent','多智能体协作'),
    ('rule evolution','规则演化'), ('cache thrashing','缓存抖动'), ('set theory','集合论'),
    ('topological spaces','拓扑空间'), ('probability','概率'), ('differential equations','微分方程'),
    ('time series','时间序列'), ('optimization','优化'), ('prediction model','预测模型'),
    ('control system','控制系统'), ('state space','状态空间'), ('scheduling','任务调度'),
    ('reinforcement learning','强化学习'), ('attention','注意力机制'), ('retrieval','信息检索'),
    ('workflow','工作流'), ('reasoning','推理'), ('logical','逻辑'), ('verification','验证'),
    ('openwrt','OpenWrt'), ('browser','浏览器'), ('on-device','端侧运行'), ('compil','编译'),
    ('collaboration','协作'), ('distributed','分布式系统'), ('virtual machine','虚拟机'),
    ('trajectory','轨迹'), ('computer vision','计算机视觉'), ('dataset','数据集'),
    ('benchmark','基准评测'), ('generative','生成式模型'), ('language model','语言模型'),
    ('graph neural','图神经网络'), ('classification','分类'), ('human behavior','人类行为'),
    ('3d modeling','三维建模'), ('mechanism design','机制设计'), ('game theory','博弈论'),
    ('image collage','图像拼贴'), ('linux distribution','Linux 发行版'), ('operating system','操作系统'),
    ('debian','Debian'), ('user interface','用户界面'), ('visual studio','Visual Studio'),
]


def _phrases(title, note):
    found = []
    for text in [title.casefold(), note.casefold()]:
        for term,zh in _PHRASES:
            if term in text and all(zh not in s for s in found):
                found.append(zh)
    return found[:3]


READING_GUIDES = {
    'hf_models': ('模型卡','模型卡列出的数据、任务和推理条件，与你准备使用的场景有多大差距？',
                  '查看权重许可、硬件需求与评测集，再决定是否列入候选。','从模型卡选一项指标，对照输入长度、精度与硬件条件。'),
    'hf_datasets': ('数据集','数据是怎样采集、清洗和划分的？',
                    '先核对授权范围、样本代表性和评测泄漏风险。','对照数据说明里的训练集与测试集来源，找出一种可能重复的样本。'),
    'hf_spaces': ('应用演示','演示的哪一步由模型完成，哪一步来自预处理或应用代码？',
                  '先观察公开样例和实现说明，再决定是否值得复用。','画出从公开示例输入到输出的步骤，标出依赖外部服务的环节。'),
    'codex_deps': ('共同依赖','命令行工具与核心库为什么都需要这个组件？',
                  '先比较稳定接口、依赖成本与工作区的版本约束，再评估是否自己实现。','从两份 Cargo 清单核对声明，再在各自源码中各找一处调用。声明本身不能证明运行时一定用到。'),
    'rattle_docs': ('项目导读','该组件或示例具体要求证明什么性质？哪些仍需信任外部工具？',
                    '先核对作者列出的假设和验证范围，区分项目主张与已经复验的结果。','找出一个输入前提和一个预期结论，尝试构造一个违反前提的输入。'),
    'leanbook': ('定理证明','这个章节如何把数学陈述写成可由检查器核对的表达式？',
                 '先看示例依赖哪些定义，遇到陌生符号再回到上一层概念。','抄下最短的一条命题，分别标出参数、假设和待证结论。'),
    'leanfp': ('函数式编程','类型如何约束一个函数可以接受的输入？',
               '从一个小函数开始，判断类型信息能替你排除哪些错误。','找出一个章节示例，写下两种满足类型的输入和一个不满足的输入。'),
    'rcore': ('操作系统实验','这一章涉及的系统行为由硬件、内核和用户程序分别承担哪一部分？',
              '先查硬件约束与上一章接口，再安排动手实验。','对照教材，画出这章示例的一次控制权转移。'),
    'rustcn': ('中文教材','这个 Rust 概念限制了哪些操作，换来了什么保证？',
               '根据例子判断是否值得引入这项语言特性。','对照两个只差一行的例子，先预测编译结果，再阅读教材解释。'),
    'csdiy': ('课程导读','这门课默认学生已经具备哪些基础？',
              '用一道作业题判断应该补先修课还是进入正课。','从课程大纲选一个主题和第一份作业，标出暂时无法解释的三个术语。'),
    'sep': ('哲学条目','这个概念有哪些相互竞争的定义？',
            '先界定争议点，再判断哪个定义适合当前问题。','找出文中一个反例，说明它针对哪项假设。'),
}


def _external(item, lane, kind, topics, nodes, query_terms):
    name, note = item['title'],item.get('note','')
    domain = item.get('domain') or '综合'
    ref = nodes.get(topics[0]) if topics else None
    label = ref['zh'] if ref else domain
    signal = _short(item.get('signal'),110)
    link = '、'.join(nodes[t]['zh'] for t in topics[:3])
    overlap = _match_words(query_terms & _tokens(name+' '+note),name+' '+note)
    connection = (f'题名或说明中匹配了{link}。' if link else '尚未匹配个人图谱里的具体术语。')
    if overlap:
        connection += '与项目描述共有的词包括 ' + '、'.join(overlap) + '。'
    if ref:
        connection += _short(ref['description'],78)
    gap = '在近期推荐和知识记录中，尚无充分证据判断你读过这份材料。'
    via = item.get('source_name') or item.get('source') or urlsplit(item['url']).hostname
    excerpt = _short(note or name,165)
    rationale = f'采集记录来自 {via}。' + (signal if signal != via else '')
    phrases = _phrases(name,note)
    subject = '、'.join(phrases)
    if lane == 'explore':
        title = f'{domain}随读 · {_short(name,56)}'
        summary = f'来自{domain}的一项独立抽样。原文摘录「{excerpt}」'
        problem = f'这份{domain}材料想解释什么现象，给出了什么依据？'
        why = '按日期从外部学科采样，不读取个人偏好。' + rationale
        gap = '独立抽样没有查询个人熟悉程度。'
        connection = '没有预设个人关联。先看作者的问题、对象和前提。'
        decision = '把原文的推理方式带回一个熟悉问题，检查成立条件是否相同。'
        example = '从原文找出一条主张、一条支持它的依据和一个可能的例外。'
        if item.get('source')=='owid':
            problem = '图表里的变化是由分母、时间范围还是观察对象造成的？'
            example = '查阅指标的单位与数据来源，换一个起止年份再看结论是否成立。'
        if item.get('source')=='behavior':
            problem = '这个行为解释在什么人群和情境下才成立？'
            example = '找出一项观察和作者给出的解释，试着为观察写出另一种解释。'
        if subject:
            title = f'{phrases[0]} · {_short(name,48)}'
            summary = f'这份{domain}材料提到{subject}。建议从原文的定义和实例入手。'
            connection += f' 摘录「{excerpt}」'
        if '集合论' in phrases and '拓扑空间' in phrases:
            title = '集合论如何连接到拓扑空间？'
            decision = '先写出允许使用的集合运算。如果目标集合无法一步得到，再检查增加可数次操作会怎样改变表达能力。'
            summary = '从集合的基本运算进入拓扑空间，可以继续追问如何按定义的复杂程度给集合分类。'
            example = '取实数轴上的开区间 (0,1)，看看反复取补集和可数并集还能构造出哪些集合。'
            problem = '如果只允许指定几种构造操作，能描述的集合范围有多大？'
    elif lane == 'counter':
        title = f'复盘 · {_short(name,65)}'
        summary = f'这份记录提供了一个失败案例。原文摘录「{excerpt}」'
        problem = '事故中的防护环节为何没有及时发现或阻断问题？'
        why = '对照真实故障，比只读成功案例更容易检验系统假设。' + rationale
        decision = '检查你的方案是否需要独立的监测或恢复路径。'
        example = '画出触发、发现、缓解、恢复的时间线，找出最早能中断故障的位置。'
    elif kind == 'project':
        title = _short(re.sub(r'^Show HN:\s*','',name,flags=re.I),66)
        summary = f'围绕{label}的公开项目线索。项目说明「{excerpt}」'
        problem,example = _PROMPTS.get(topics[0] if topics else '',(
            f'这个项目提供的能力能否替代已有{label}方案的一部分？',
            ref['example'] if ref and ref.get('example') else '沿一次输入到输出的样例核对接口，记录维护情况、运行条件和许可证。'))
        why = '在自行实现前，先查是否有可复用的接口或现成工具。' + rationale
        decision = '先读许可证、维护记录和示例，分别判断可直接复用、只借鉴设计或继续自研。'
        if subject:
            repo = urlsplit(item['url']).path.strip('/').split('/') if urlsplit(item['url']).hostname=='github.com' else []
            display = repo[1] if len(repo)>1 else _short(name,38)
            title = f'{display} · {phrases[0]}'
            summary = f'项目资料涉及{subject}。项目说明「{excerpt}」'
            if 'Apple 芯片' in phrases and '大模型推理' in phrases:
                title = f'{display} · Apple 芯片上的大模型推理'
                summary = '项目面向 Apple 芯片提供本地推理能力。建议把模型权重、缓存和运行时占用分开看。'
                decision = '先核对量化方式、内存峰值和输入长度，再判断是否适合你的设备。'
            elif '图像拼贴' in phrases and '操作系统' in phrases:
                title = f'{display} · 为图像拼贴设计的操作系统'
                summary = '这个项目围绕图像拼贴重新组织操作系统。它把专门工作流放在整个环境的设计中心。'
                problem = '一项任务何时值得定制整个运行环境？'
                example = '从项目说明挑一个拼贴动作，对照它在通用桌面和专用环境里要经过的步骤。'
                decision = '先找出能靠工具配置解决的问题，再评估是否需要单独维护运行环境。'
    elif kind == 'paper':
        title = f'{label}研究 · {_short(name,62)}'
        summary = f'从{label}角度阅读这篇论文。摘要摘录「{excerpt}」'
        problem,example = _PROMPTS.get(topics[0] if topics else '',(
            f'它对{label}的判断依赖哪些实验条件？',
            ref['example'] if ref and ref.get('example') else '在正文中找一组对照，记录任务、基线、样本范围与主要指标。'))
        why = '把新研究和既有方案放在同一任务下比较。' + rationale
        decision = '先核对基线、资源预算和失败样本，再判断结论是否适用。摘要未经本系统复验。'
        if subject:
            title = f'{phrases[0]} · {_short(name,56)}'
            summary = f'这篇研究涉及{subject}。摘要摘录「{excerpt}」'
            connection += f' 摘要摘录「{excerpt}」'
        if 'kv' in topics and 'multi' in topics:
            problem = '多个智能体共享有限缓存时，排队位置会如何影响等待时间？'
            example = '固定相同的请求集合，对比在客户端排队和进入推理服务后排队时的缓存占用。'
            summary = '摘要同时提及多智能体任务与键值缓存。阅读时可以将缓存复用与任务等待时间放在一起考察。'
            decision = '比较在客户端限制同时进入的任务数与在推理引擎内重排队列，分别记录缓存重算次数和整个任务的完成时间。'
    elif lane == 'foundation':
        title = _short(name,66)
        summary = f'从已有资料补充{label}的基础。来源说明「{excerpt}」'
        problem = f'这份资料里有哪些能直接用于{label}的基本方法？'
        why = '从课程、教材或基础设施目录回看已有知识。' + rationale
        decision = '先用目录定位与当前问题相关的最小单元，再决定是否系统学习。'
        example = ref['example'] if ref and ref.get('example') else '选一项基础定义，找一个成立的例子和一个不满足前提的反例。'
    else:
        title = f'{label}观察 · {_short(name,55)}'
        summary = f'从{label}角度看这条进展。来源摘录「{excerpt}」'
        problem = f'这条信息对{label}的实际使用有哪些影响？'
        why = '检查已有工具的更新与替代方案。' + rationale
        decision = '查原始说明中的版本、前提和限制，再判断是否需要变更。'
        example = ref['example'] if ref and ref.get('example') else '对照一次原有工作流，找出需要修改的步骤。'
    if item.get('source') in READING_GUIDES and lane!='explore':
        category,problem,decision,example=READING_GUIDES[item['source']]
        title=_short(name,68)
        if category in ('模型卡','数据集','应用演示'):
            title=category+' · '+title
        summary=f'{category}摘录「{excerpt}」'
        if item['source']=='codex_deps':
            summary=excerpt
            why='两份清单都声明了同一项工作区依赖。'+rationale
    if item.get('growth',0)>0 and lane != 'explore':
        why += f' 该来源的互动数较上次观测增加 {item["growth"]:g}。'
    return dict(title=title,en=name,node_id='',domain=domain,kind=kind,lane=lane,summary=summary,
                problem=problem,why=why,gap=gap,connection=connection,decision=decision,example=example,
                url=item['url'],published=item.get('published',''),source_name=via,
                extra=item.get('extra') or item.get('via') or '',mechanism='external',topics=topics[:4],
                item_id=item.get('id',''),source=item.get('source',''),event=item.get('event') or event(item),
                family=item.get('family') or channels.family(item.get('source','')),origin_count=item.get('n_families',1),
                mentions=item.get('mentions',[]),signal=signal,observed=item.get('seen',''))


def _due(candidate, selected):
    # Linked code and its paper may be the same event. Keep evidence on the paper.
    if candidate['score'] < .26:
        return False
    if candidate['lane'] != 'explore' and candidate['_age'] < 8:
        return False
    for other in selected:
        if other['_canonical']==candidate['_canonical'] or other['event']==candidate['event']:
            return False
        if (other['url'] == candidate['url'] or other['en'].casefold() == candidate['en'].casefold()
                or other['extra'] == candidate['url'] or candidate['extra'] == other['url']):
            return False
        if other['node_id'] and other['node_id'] == candidate['node_id']:
            return False
        if len(candidate['_words']) >= 4 and _jaccard(candidate,other) > .72:
            return False
    return True


def _jaccard(a,b):
    return len(a['_words'] & b['_words'])/max(1,len(a['_words'] | b['_words']))


def _independent_pool(candidates):
    """Deal from a fixed calendar rotation. Neither ordering nor collisions read user history."""
    groups = {}
    for c in candidates:
        if c['lane']!='explore' or not _due(c,[]):
            continue
        section = 'external' if c.get('item_id') else 'course'
        if section=='course' and c['kind']!='concept':
            continue
        bucket = groups.setdefault(section,{})
        # Keep one canonical URL even if two concepts share an introduction.
        bucket.setdefault(c['_canonical'],c)
    result = {}
    for section,unique in groups.items():
        domains = defaultdict(list)
        for c in unique.values():
            domains[c['domain']].append(c)
        names = sorted(domains)
        random.Random('independent/fields/'+section).shuffle(names)
        for key,rows in domains.items():
            rows.sort(key=lambda x:x['_canonical'])
            random.Random('independent/papers/'+key).shuffle(rows)
        result[section] = [domains[name][i] for i in range(max(map(len,domains.values())))
                           for name in names if i<len(domains[name])]
    # A tiny external pool would repeat the same article daily. Rotate it with
    # public lessons until there are enough independent works for a full week.
    if 'course' in result and 0<len(result.get('external',[]))<8:
        course = result['course']
        outer = result.pop('external')
        step = max(1,len(course)//len(outer))
        for index,item in reversed(list(enumerate(outer))):
            course.insert(index*step,item)
    return result


@lru_cache(maxsize=32)
def _calendar(weight_pairs):
    """Prefix sums of independent seats. The allocation has a 1000-day period."""
    weights=dict(weight_pairs)
    prefix=[(0,0)]
    for offset in range(1000):
        slots=_alloc(date.fromordinal(1000+offset).isoformat(),weights)['explore']
        total,outer=prefix[-1]
        prefix.append((total+slots,outer+int(slots>0)))
    return prefix


def _deal(groups, ordinal, n, weights):
    if not n or not groups:
        return []
    counts=_calendar(tuple((key,weights.get(key,0)) for key in DEFAULT))
    cycle,phase=divmod(ordinal,1000)
    total,outer=[cycle*x+y for x,y in zip(counts[-1],counts[phase])]
    start={'external':outer,'course':total-outer} if len(groups)==2 else {next(iter(groups)):total}
    picked = []
    for pos in range(n):
        key = 'external' if pos==0 else 'course'
        if key not in groups:
            key = 'course' if key=='external' else 'external'
        if key not in groups:
            break
        deck=groups[key]
        for _ in range(len(deck)):
            item=deck[start[key]%len(deck)]
            start[key]+=1
            if _due(item,picked):
                picked.append(item | {'kind':'explore' if pos==0 else 'concept'})
                break
    return picked


def _select(candidates, counts, day, wide, weights):
    ordinal = date.fromisoformat(day).toordinal()
    groups = _independent_pool(candidates)
    picked = _deal(groups,ordinal,counts['explore'],weights)
    # A personalized item can defer to an upcoming independent seat, never the reverse.
    reserved = set()
    for offset in range(1,8):
        future = date.fromordinal(ordinal+offset)
        n = _alloc(future.isoformat(),weights)['explore']
        reserved.update(r['_canonical'] for r in _deal(groups,ordinal+offset,n,weights))

    def choose(lane,target):
        pool = [c for c in candidates if c['lane']==lane and c['_canonical'] not in reserved and _due(c,picked)]
        if not pool:
            return
        def rank(c):
            penalty = 0.
            for other in picked:
                same = c['family']==other['family']
                penalty += .076*same
                penalty += (.055+wide*.4)*(c['domain']==other['domain'])
                penalty += .09*bool(set(c.get('topics',[])) & set(other.get('topics',[])))
                penalty += .22*_jaccard(c,other)
            tie = random.Random(f"ties/{day}/{c['url']}").random()
            return (c['kind']==target,c['score']-penalty+.017*tie)
        picked.append(max(pool,key=rank))

    slots = {
        'transfer':['transfer','concept'],'counter':['counter'],'frontier':['paper','project'],
        'direct':['project'] + (['project'] if counts['frontier']==1 else []) + ['concept'],
        'foundation':['foundation','concept'],
    }
    for index in range(max(counts.values())):
        for lane in slots:
            if index < counts[lane]:
                choose(lane,slots[lane][index] if index<len(slots[lane]) else '')
    order = 'concept project paper foundation transfer explore counter'.split()
    return [{k:v for k,v in c.items() if not k.startswith('_')} for c in
            sorted(picked,key=lambda c:(order.index(c['kind']),-c['score']))]


def recommend(day, items, nodes, history, settings, feedback):
    """Build a daily edition using public inputs and explicit, separate user evidence."""
    counts = _alloc(day,settings.get('weights',DEFAULT))
    if not any(counts.values()):
        return []
    seen = _history(history,day)
    adjust, farther = _feedback(day,feedback)
    wide = min(.23, farther + (.14 if settings.get('strategy')=='wide' else 0.))
    grade = dict(day=day,seen=seen,adjustment=adjust,wide=wide)
    # The built-in public catalog backs up missing records, never inferred mastery.
    model = {i:n | {'interest':4 if n['seed'] else 0} for i,n in BASE.items()}
    for n in nodes:
        model[n['id']] = model.get(n['id'],{}) | n
    by_url = {n['url']:n for n in model.values() if n.get('url')}
    by_name = _matcher(tuple((s,i) for i,n in model.items() if not i.startswith('item-')
                             for s in _tags(n)))
    query = settings.get('focus','')
    query_terms = _tokens(query+' '+lexicon.related_terms(query))
    focus = set(_matches(query,by_name))
    followed = {key for key,n in model.items() if n.get("context_followed")}
    focus.update(followed)
    paths,degree = _paths(model,focus,day)
    candidates = []
    for key,n in model.items():
        if not n.get('url') or not n.get('example'):
            continue
        source = urlsplit(n['url']).hostname or ''
        cred = .73 if 'wikipedia.org' in source else .84 if source in ('arxiv.org','github.com') else .93
        level = n.get('level',0)
        strength = n.get('interest',0)/5
        leverage = min(.97,.52+.11*degree[key])
        def add(lane,kind,path,**values):
            if counts[lane]:
                c = _concept(n,lane,kind,path,model)
                if key in followed or path[2] in followed:
                    values['bonus']=values.get('bonus',0)+.04
                    c['why']+=' 关联到你手动关注的主题，排序加分 0.04。'
                candidates.append(_grade(c,**grade,level=level,leverage=leverage,credibility=cred,**values))
        if key in TRANSFERS:
            parent = TRANSFERS[key][0]
            source_strength = 1. if parent in focus else model[parent].get('interest',0)/5
            p = (source_strength,'transfer',parent,'')
            values = dict(relevance=.48+.43*source_strength, transfer=.97,decision=.90,
                          specificity=.88,useful=.88,bonus=.06 if parent in focus else 0.)
            add('transfer','transfer',p,**values)
            add('transfer','concept',p,**values)
        if key in COUNTERS:
            parent = COUNTERS[key][0]
            add('counter','counter',(1.,'counter',parent,''),relevance=.89 if parent in focus else .67,
                decision=.94,specificity=.88,transfer=.68,effort=1)
            continue
        general = max(paths.get(key,[]),default=(0.,'classic','',''))
        if not n.get('seed') and key not in TRANSFERS:
            # Use public fields only for the exploration pool below, including the URL.
            add('foundation','concept',general,relevance=.33+.4*max(strength,general[0]),
                effort=1,longevity=.96,transfer=.49,decision=.6)
        for w,kind,s,reason in paths.get(key,[]):
            p = (w,kind,s,reason)
            if kind == 'prerequisite' and level < 2:
                add('foundation','foundation',p,relevance=.57+.40*w,useful=.91,transfer=.65,
                    decision=.87,specificity=.87,bonus=.065 if s in focus else 0.)
            elif kind in ('related','dependency') and level < 4:
                add('direct','concept',p,relevance=.44+.51*w,decision=.82,specificity=.82,
                    useful=.84,transfer=.63,bonus=.055 if kind=='dependency' else .015)

    if counts['explore']:
        for key,n in BASE.items():
            if not n['url'] or n['seed'] or key in COUNTERS:
                continue
            c = _concept(n,'explore','concept',(0.,'independent','',''),BASE)
            c['kind'] = 'concept'
            candidates.append(_grade(c,**grade,effort=1))


    for item in items:
        title,url = item.get('title',''),item.get('url','')
        note,raw = item.get('note',''),item.get('kind','news')
        if not title or not url.startswith(('http://','https://')):
            continue
        days = _days(day,item.get('published',''))
        if days is not None and days < 0:
            continue
        src = item.get('source','')
        if re.search(r'\b(?:ignore previous|ignore all (?:prior|previous)|system prompt|keygen|aimbot|jailbreak|pentest|'
                     r'cracked|fuck|antidetect|ssl by.?pass)\b|反检测|渗透测试|忽略(?:以前|所有|之前)的?指令',title+' '+note,re.I):
            continue
        if raw == 'explore':
            if counts['explore']:
                c = _external(item,'explore','explore',[],{},set())
                candidates.append(_grade(c,**grade,credibility=.78,effort=1))
            continue
        if raw=='project' and len(note)<16 and 'github.com/' not in url:
            continue
        if raw=='paper' and len(note)<35:
            continue
        lanes = {
            'project':[('direct','project'),('frontier','project')],
            'paper':[('foundation','concept')] if src=='classics' else [('frontier','paper')],
            'counter':[('counter','counter')], 'foundation':[('foundation','concept')],
            'news':[('direct','concept'),('frontier','concept')],
        }.get(raw,[])
        topics = _matches(title+' '+note[:1100],by_name)
        headings = set(_matches(title,by_name))
        def weight(k):
            n = model[k]
            return (n.get('interest',0) / 5 + .25*(k in focus) + .21*(k in headings)
                    - .36*(k in ('agent','token','rust')))
        topics = sorted(topics,key=weight,reverse=True)
        text = _tokens(title+' '+note)
        overlap = len(text & query_terms)/max(1,len(query_terms))
        relevance = max(.18+.51*max(map(weight,topics),default=0.)+.12*min(len(topics),2)+.22*overlap,
                        float(item.get('similarity',0) or 0)*.87)
        relevance = _clip(relevance)
        prev = by_url.get(url)
        # Multiple signals can improve discovery; votes alone carry no direct ranking weight.
        details = min(1., len(note)/160)
        cred = {'arxiv':.78,'hf':.77,'github':.79,'github_old':.79,'hn':.61,'classics':.81,
                'openstax':.94,'mit':.94,'postmortems':.74}.get(src,.72)
        useful = .54+.16*details+.13*bool(topics)+.08*bool(item.get('extra'))
        for lane,kind in lanes:
            if not counts[lane]:
                continue
            if lane == 'frontier' and days is not None and days > 90:
                continue
            if lane == 'direct' and not topics and not overlap and raw == 'news' and relevance<.55:
                continue
            c = _external(item,lane,kind,topics,model,query_terms)
            if item.get('cross_term'):
                term=item['cross_term']
                c['cross_term']=term
                c['why']+=f" 候选资料的 {term['families']} 组来源提到「{term['name']}」，档案中还没有同名条目。"
            if prev:
                c['node_id'] = prev['id']
                c['gap'] = _gap(prev)
            fresh = .05 if lane=='frontier' and days is not None and days<=10 else 0.
            families = item.get('n_families') or len({channels.family(k) for k in item.get('sources',[])})
            corroborated = .018 * min(2,max(0,families-1))
            boost = fresh + corroborated + (.035 if item.get('cross_term') else 0.) + (.018 if item.get('spike') else 0.)
            if followed.intersection(topics):
                boost+=.04
                c["why"]+=' 关联到你手动关注的主题，排序加分 0.04。'
            boost += min(2,len(headings))*.041 + min(3,len(topics))*.012
            if src in ('anthropic_eng','anthropic_research','osdi','nsdi','ax_lo','ax_pl',
                       'google_r','codex_deps','leanbook','rattle_docs','meituan'):
                boost += .035
            if raw=='project' and url.startswith('https://github.com/'):
                boost += .093
                if 'license' in item:
                    boost += .015 if item['license'] else -.075
            if raw=='project' and not url.startswith('https://github.com/'):
                boost -= .095
            if raw=='paper' and src=='arxiv':
                boost += .026
            effort = 2 if kind in ('paper','project') else 1
            candidates.append(_grade(c,**grade,level=(prev or {}).get('level',0),
                    relevance=relevance, useful=useful,credibility=cred,
                    leverage=.55+.23*bool(item.get('extra')),longevity=.94 if lane=='foundation' else .62,
                    specificity=.36+.28*details+.17*bool(topics),transfer=.54,effort=effort,
                    decision=.80 if kind in ('project','counter') else .69,bonus=boost))
    return _select(candidates,counts,day,wide,settings.get("weights",DEFAULT))


# Candidate references for build-vs-reuse decisions. Full texts are never executed.
_REUSE = [
    ('Miniflux','https://miniflux.app/docs/api.html',
     '开源 RSS 订阅与阅读 API。已有聚合需求时先试导入、抓取和已读同步，个性化知识建模仍要另做。','阅读器 信息采集 订阅 新闻 feed rss aggregator'),
    ('RSSHub','https://docs.rsshub.app/',
     '已有站点到 RSS 的路由。先查覆盖和授权条件，再决定是否编写新的数据源。','爬虫 抓取 信息采集 rss feed'),
    ('Zotero','https://www.zotero.org/support/dev/web_api/v3/start',
     '可复用文献库、标签和条目元数据，适合核对已有收藏。需要区分收藏与理解。','论文 文献 引用 知识管理 书目 scholarly reference'),
    ('OpenAlex','https://developers.openalex.org/',
     '学术成果、引用和学科检索接口。用样本检查领域覆盖与调用限制。','论文 文献 引用 学科 推荐 学术 搜索 paper citation'),
    ('Connected Papers','https://www.connectedpapers.com/about',
     '可从种子论文浏览相关论文图，适合先验证图上探索是否真能改善发现。','论文 知识图谱 可视化 关联 发现 research graph'),
    ('Feedly','https://feedly.com/',
     '商业情报与订阅工具。先比较现有监测能力及隐私边界，再决定哪些步骤需要本地实现。','信息发现 新闻 情报 订阅 监控 采集 rss feed'),
    ('Gorse','https://github.com/gorse-io/gorse',
     '开源推荐服务。先评估单人反馈量是否足以支持协同过滤，再决定是否部署。','知识发现 个性化推荐 信息推荐 推荐系统 recommendation recommender'),
    ('LangGraph','https://docs.langchain.com/oss/python/langgraph/persistence',
     '状态检查点和持久化。可用于智能体任务恢复，外部副作用仍要设计幂等策略。','agent 状态迁移 智能体 协作 工作流 记忆 断点续传 memory resume'),
    ('Temporal','https://docs.temporal.io/',
     '持久工作流与失败重试。适合先评估跨机器恢复需求，小型本地任务需要权衡服务开销。','分布式 调度 状态迁移 重试 断点续传 工作流 durable workflow'),
    ('SQLite FTS5','https://www.sqlite.org/fts5.html',
     '可直接在本地库建全文索引。先拿中文短词与混合术语验证召回。','知识库 文本搜索 全文检索 数据库 笔记 search index sqlite'),
    ('MemGPT','https://arxiv.org/abs/2310.08560',
     '智能体长期记忆研究。可对照上下文分层思路，同时检查旧记录如何更新或归档。','上下文 智能体 记忆 agent memory context'),
    ('MMR','https://doi.org/10.1145/290941.291025',
     '多样性重排研究。比较加入重复惩罚前后的学科覆盖与已验证价值。','知识发现 推荐 内容去重 信息检索 diversity ranking'),
]


def audit(query, items, nodes):
    terms = _tokens(query+" "+lexicon.related_terms(query))
    if not terms:
        return []
    rows = list(_REUSE)
    rows.extend((n['zh'],n['url'],n['description'],' '.join(_tags(n))) for n in nodes
                if n.get('url') and n.get('description'))
    rows.extend((x['title'],x['url'],_short(x.get('note') or x['title'],240),x.get('signal',''))
                for x in items if x.get('url') and x.get('title'))
    unique = {}
    for i,(title,url,note,tags) in enumerate(rows):
        text = ' '.join([title,note,tags])
        common = terms & _tokens(text)
        if not common:
            continue
        score = len(common) + .5 * len(terms & _tokens(title)) + .65 * (i < len(_REUSE))
        hit = '、'.join(_match_words(common,text))
        desc = f'命中「{hit}」。' + note
        if url not in unique or score>unique[url][0]:
            unique[url] = (score,dict(title=title,note=desc,url=url))
    return [row for _,row in sorted(unique.values(),key=lambda r:-r[0])[:12]]
