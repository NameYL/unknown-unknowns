"""Selection, decision records, evaluation and portable reports."""
import datetime as dt
import collections
import json
import re
from pathlib import Path

import store as st
import models
import insights
import context_store
import signals
from insights import evaluation

TITLES = {kind:st.PRODUCT_NAME + label for kind,label in
          [('daily','日报'),('weekly','周报'),('monthly','月报')]}
FIELDS = dict(summary='一句话解释', problem='解决的问题', why='推荐依据', gap='熟悉度证据', connection='已有联系与适用边界',
              decision='可能改变的选择', example='具体例子',cost='学习成本',depth='建议投入',analysis='模型补充 · 待核实')


def cards(db, ids):
    result = []
    for key in ids:
        row = db.execute('SELECT data FROM cards WHERE id=?',(key,)).fetchone()
        if row:
            card = json.loads(row[0])
            if card.get('item_id') and not card.get('mentions'):
                old = db.execute("SELECT source,data FROM items WHERE id=?",(card['item_id'],)).fetchone()
                if old:
                    item = json.loads(old['data'])
                    card['source'] = item['source']
                    card['origin_count'] = item.get('n_families',1)
                    card['mentions'] = item.get('mentions',[])
            result.append(card | {'actions':st.actions(db,key)})
    return result


def report(db, kind, day):
    row = db.execute('SELECT * FROM reports WHERE kind=? AND day=?',(kind,day)).fetchone()
    if not row:
        return None
    result = dict(row)
    result['cards'] = cards(db,json.loads(result.pop('ids')))
    return result


def feedback(db,start='0000',end='9999'):
    return [dict(r) for r in db.execute('SELECT * FROM feedback WHERE day BETWEEN ? AND ? ORDER BY id',(start,end))]


def candidate_input(db,day):
    s = st.config(db)
    start = (dt.date.fromisoformat(day)-dt.timedelta(days=90)).isoformat()
    history = [json.loads(r['data']) | dict(day=r['day']) for r in
               insights.published(db,start,(dt.date.fromisoformat(day)-dt.timedelta(days=1)).isoformat())]
    # An enabled secondary origin keeps a document eligible even when its primary origin is paused.
    # Select IDs before loading JSON, so a long history does not force a full payload scan.
    rows = db.execute("""WITH ranked AS (
        SELECT o.item,o.source,row_number() OVER (PARTITION BY o.source
            ORDER BY o.last_seen DESC,i.metric DESC,i.id) AS n
        FROM origins o JOIN sources s ON o.source=s.id JOIN items i ON o.item=i.id WHERE s.enabled=1
    ), ids AS (SELECT item,min(n) AS n FROM ranked WHERE n<=130 GROUP BY item)
    SELECT i.data FROM ids JOIN items i ON ids.item=i.id ORDER BY n,i.seen DESC,i.id""")
    enabled = {r[0] for r in db.execute("SELECT id FROM sources WHERE enabled=1")}
    items = []
    for row in rows:
        item = json.loads(row[0])
        eligible = set(item.get('sources',[item['source']])) & enabled
        if item['source'] not in enabled or len(eligible)!=len(item.get('sources',[])):
            docs = [json.loads(r[0]) for r in db.execute("""SELECT payload FROM origins
                WHERE item=? AND payload!='{}' AND source IN (SELECT id FROM sources WHERE enabled=1)
                ORDER BY source""",(item['id'],))]
            if not docs:
                continue
            item = st._combine(docs,eligible)
        # Only a fixed list of public non-personalized channels can occupy independent seats.
        if item['source'] in ('quanta','owid','behavior','aeon','sciencenews','nasa','designboom','neuro','tao','cook'):
            item['kind'] = 'explore'
        items.append(item)
    profile=st.nodes(db)
    followed=context_store.followed()
    for n in profile:
        if n["id"] in followed:
            n["context_followed"]=True
    signals.annotate(items,profile)
    return dict(day=day,items=items,nodes=profile,history=history,settings=s,feedback=feedback(db))


def discover(day):
    import engine
    with st.connect() as db:
        args = candidate_input(db,day)
    infer = models.Inference(args['settings'])
    try:
        infer.shortlist(args['items'])
    except (TypeError,ArithmeticError,ValueError):
        with st.connect() as db:
            st.log(db,'model','向量或分类结果异常，沿用规则',False)
    picks = engine.recommend(**args)
    if not picks:
        raise RuntimeError('没有通过筛选的候选。保留已有报告。')
    infer.enrich(picks,args['items'])
    return args,picks


def publish_daily(day):
    args,picks = discover(day)
    strategy = args['settings']['strategy']
    with st.connect(True) as db:
        ids = []
        for card in picks:
            card['url']=st.clean_url(card.get('url'))
            card['extra']=st.clean_url(card.get('extra'))
            key = card.get('node_id')
            if not key or not st.node(db,key):
                key = 'item-' + (card.get('item_id') or st.uid(st.canonical(card['url']) if card['url'] else card['title']))
                if not st.node(db,key):
                    n = st.blank(key) | dict(zh=card['title'],en=card.get('en',''),description=card['summary'],
                         domain=card['domain'],url=card['url'],published=card.get('published',''),
                         projects=[card['url']] if card['kind']=='project' else [],
                         evidence='系统收录，尚未收到本人理解程度的反馈')
                    st.save_node(db,n,'discovery')
            if key.startswith('item-'):
                old = st.node(db,key)
                n = old.copy()
                if not db.execute("SELECT 1 FROM events WHERE node=? AND action='edit'",(key,)).fetchone():
                    n.update(zh=card['title'],en=card.get('en',''),description=card['summary'])
                if not st.get(db,'edited/'+key+'/related'):
                    for target in card.get('topics',[]):
                        if not st.node(db,target) or target in n['related'] or key==target:
                            continue
                        n['related'] = n['related']+[target]
                        db.execute('INSERT OR IGNORE INTO edges VALUES(?,?,?,?)',
                                   (key,target,'related','标题或说明中出现此术语，是否有实质关联有待核对。'))
                if n!=old:
                    st.save_node(db,n,'link',old)
            card['node_id'] = key
            card['id'] = st.uid(day+'|'+key+'|'+card['kind']+'|'+card['url'])
            ids.append(card['id'])
            db.execute('INSERT OR REPLACE INTO cards VALUES(?,?,?,?)',(card['id'],day,strategy,st.dump(card)))
        body = f"从 {len(args['items'])} 条公开资料及 {len(args['nodes'])} 个知识节点中选出 {len(ids)} 项。熟悉程度以本人反馈为准。"
        db.execute('INSERT OR REPLACE INTO reports VALUES(?,?,?,?,?,?,?)',
                   ('daily',day,st.stamp(),TITLES['daily'],body,strategy,st.dump(ids)))
        if ids:
            db.execute('''DELETE FROM cards WHERE day=? AND id NOT IN (SELECT value FROM json_each(?))
                       AND id NOT IN (SELECT card_id FROM feedback)''',(day,st.dump(ids)))
    return len(ids)


def aggregate(kind,day):
    end = dt.date.fromisoformat(day)
    if kind=='weekly':
        start = end - dt.timedelta(days=6)
    else:
        end = end.replace(day=1) - dt.timedelta(days=1)
        start = end.replace(day=1)
    a,b = start.isoformat(),end.isoformat()
    with st.connect() as db:
        s = st.config(db)
        metrics = evaluation(db,a,b)
        nodes = st.nodes(db)
        by_id = {n['id']:n for n in nodes}
        recs = [json.loads(r['data']) for r in insights.published(db,a,b)]
        actions = feedback(db,a,b)
        zone = st.ZoneInfo(s['tz'])
        lo,hi = (dt.datetime.combine(d,dt.time(),zone).astimezone(dt.timezone.utc).isoformat()
                 for d in [start,end+dt.timedelta(days=1)])
        changes = [dict(r) for r in db.execute('SELECT * FROM events WHERE stamp>=? AND stamp<?',(lo,hi))]
        subjects = collections.Counter(c['domain'] for c in recs)
        skipped = sorted({n['domain'] for n in nodes if n['domain']}-set(subjects))
        gaps = [by_id[k]['zh'] for n in nodes if n['seed'] or n['level']>1 for k in n['prereqs']
                if k in by_id and by_id[k]['level']<2]
        valuable = [by_id[r['node_id']]['zh'] for r in actions if r['action']=='valuable']
        learned = [by_id[r['node_id']]['zh'] for r in actions if r['action']=='first']
        levels = [r for r in changes if r['before']!='null' and json.loads(r['before'])['level']!=json.loads(r['after'])['level']]
        delta = sum(int(json.loads(r['after'])['level']>=2)-int(json.loads(r['before'])['level']>=2) for r in levels)
        links = sum(len(set(json.loads(r['after'])[k])-set((json.loads(r['before']) or {}).get(k,[])))
                    for r in changes for k in ('related','prereqs'))
        sample,limited = signals.sample(db,lo,hi)
        terms=signals.detect(sample,nodes,limit=60)
        repeated=[g for g in terms if g['status']=='unrated']
        outside=[g for g in terms if g['status']=='outside']
        directions=list(dict.fromkeys(valuable[:1]+[g['name'] for g in outside[:1]]+gaps[:1]+
            [g['name'] for g in repeated]+[c['title'] for c in recs]+skipped))[:3]
        def listing(values):
            return '、'.join(list(dict.fromkeys(values))[:8]) or '本期暂无证据'
        lines = [f'{a} 至 {b} · 推荐 {len(recs)} 项，涉及 {metrics["domains"]} 个学科，来自 {metrics["sources"]} 个来源。',
                 '本人确认第一次接触的内容有 '+listing(learned)+'。',
                 '本人标记有价值的内容有 '+listing(valuable)+'。',
                 f'有 {len(levels)} 次理解程度修订，达到 L2 及以上的节点净变化为 {delta:+d}，新建显式关联 {links} 条。',
                 '建议核对的前置知识有 '+listing(gaps)+'。未自评不等于不会。',
                 '多个来源提及的未自评概念有 '+listing([f"{g['name']}（{g['families']} 组来源）" for g in repeated])+'。',
                 '档案里尚未匹配到的跨站线索有 '+listing([f"{g['name']}（{g['families']} 组来源）" for g in outside])+'。可对照原文，核对它们是否指同一件事。',
                 '当前项目可以回看的成熟方案有 '+listing([c['title'] for c in recs if c['kind']=='foundation']+gaps)+'。',
                 '各学科分布为 '+listing([f'{k} {v} 项' for k,v in subjects.most_common()])+'。',
                 '本期没有覆盖的领域包括 '+listing(skipped)+'。',
                 f'本期日报中有 {metrics["impact"]} 项被标记影响决策，{metrics["studied"]} 项进入深入研究。',
                 '建议下阶段优先探索 '+listing(directions)+'。']
        for key,label in [('discovery','首次接触且有用'),('serendipity','首次、有用且出乎意料')]:
            rate = metrics['rates'][key]
            if rate['n']:
                lines.append(f"{label}占已回答相应问题的 {rate['yes']}/{rate['n']}。未回答的条目不计入分母。")
            else:
                lines.append(f"{label}还没有完整的评价记录。")
        if limited:
            lines.append("本期线索和待覆盖学科按最近入库的 4,000 份启用来源材料计算。")
        for g in outside[:2]:
            e1,e2=g['examples'][:2]
            lines.append(f"核对「{g['name']}」的两种用法。{e1['source_name']}《{e1['title'][:60]}》 {e1['url']}  ·  "
                         f"{e2['source_name']}《{e2['title'][:60]}》 {e2['url']}")
        lines.append("本期启用来源的新材料中，以下学科暂未进入日报。"+listing(
            [d for d,_ in collections.Counter(i.get('domain','综合') for i in sample).most_common() if d not in subjects])+"。")
        if kind=='monthly':
            trends = [f"{row['name']} 共 {row['count']} 项，获认可 {row['valuable']} 项" for row in metrics['strategies']]
            lines.insert(-1,'策略观察为 '+listing(trends)+'。不同日期的读者反馈不能直接归因于算法。')
            if metrics['accuracy'] is not None:
                lines.insert(-1,f"在明确反馈价值的条目中，正向占比 {metrics['accuracy']:.1%}。")
            else:
                lines.insert(-1,'缺少价值评价，暂不能衡量推荐准确度。')
        if subjects and subjects.most_common(1)[0][1] > .4*len(recs):
            lines.insert(-1,'本期超过四成推荐集中在'+subjects.most_common(1)[0][0]+'，建议提高独立探索比例。')
        db.execute('INSERT OR REPLACE INTO reports VALUES(?,?,?,?,?,?,?)',
                   (kind,day,st.stamp(),TITLES[kind],'\n\n'.join(lines),s['strategy'],'[]'))
    return len(recs)


def safe(text):
    raw = ' '.join(str(text or '').split())
    return re.sub(r'([\\*_`\[\]<>!|])',r'\\\1',raw)


def as_markdown(r):
    out = [f"# {r['day']} · {r['title']}",'',r['body'],'']
    if r['cards']:
        out += ['项目和论文的描述来自公开资料。推荐理由、学习投入和行动建议为系统判断。置信度反映匹配依据，不能当作结论正确的概率。','']
    for j,c in enumerate(r['cards'],1):
        out += [f"## {j}. {safe(c['title'])} · {safe(c.get('en'))}",'']
        for k,v in FIELDS.items():
            if c.get(k):
                out.append(f"- **{v}**　{safe(c[k])}")
        url = c['url'].replace('(','%28').replace(')','%29')
        if c.get('extra'):
            alt = c['extra'].replace('(','%28').replace(')','%29')
            out.append(f'- [补充资料或讨论]({alt})')
        seen = {c.get('url'),c.get('extra')}
        for info in c.get('mentions',[]):
            for role in ('url','via','extra'):
                link = st.clean_url(info.get(role))
                if not link or link in seen:
                    continue
                seen.add(link)
                alt = link.replace('(','%28').replace(')','%29')
                out.append(f"- [出处 · {safe(info.get('source_name'))}]({alt})")
        out += [f"- **来源**　[{safe(c['source_name'])}]({url}) · {safe(c.get('published') or '日期未提供')} · 推荐置信度 {c['confidence']:.0%}",'']
    return '\n'.join(out)


def save_report(kind,day,folder=None):
    root = folder or st.DATA / 'reports'
    root.mkdir(exist_ok=True,parents=True)
    with st.connect() as db:
        r = report(db,kind,day)
    for ext,data in [('md',as_markdown(r)),('json',st.dump(r))]:
        path = root / f'{day}-{kind}.{ext}'
        temp = path.with_suffix('.'+ext+'.tmp')
        temp.write_text(data,encoding='utf-8')
        temp.replace(path)
