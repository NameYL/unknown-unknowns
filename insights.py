"""Outcome statistics for local editions. Every rate exposes its numerator and denominator."""
import collections
import datetime as dt
import json
import math

import channels
import store as st


def published(db,start='0000',end='9999'):
    """Use only current daily editions. Keep superseded cards accessible through their feedback."""
    return db.execute("""SELECT c.id,c.strategy,c.day,c.data FROM reports r JOIN json_each(r.ids) j
        JOIN cards c ON c.id=j.value WHERE r.kind='daily' AND r.day BETWEEN ? AND ?
        ORDER BY r.day DESC,j.key""",(start,end))


def cohort(db,start,end):
    chosen = {r['id']:dict(json.loads(r['data']),strategy=r['strategy'],day=r['day']) for r in published(db,start,end)}
    flags = collections.defaultdict(set)
    for key,action in db.execute("""SELECT f.card_id,f.action FROM feedback f JOIN cards c
             ON c.id=f.card_id WHERE c.day BETWEEN ? AND ? ORDER BY f.id""",(start,end)):
        if key not in chosen:
            continue
        # Resolve overlapping historical answers for statistics without deleting the original record.
        for group in st.GROUPS.values():
            if action in group:
                flags[key].difference_update(group)
        flags[key].add(action)
    return [(c,flags[k]) for k,c in chosen.items()]


def ratio(x,n):
    return round(x/n,4) if n else None


def fraction(x,n):
    """Wilson score interval. A descriptive interval does not fix self-selection."""
    interval = None
    if n:
        z = 1.95996398454
        p = x/n
        center = (p+z*z/(2*n))/(1+z*z/n)
        margin = z*math.sqrt((p*(1-p)+z*z/(4*n))/n)/(1+z*z/n)
        interval = [round(max(0.,center-margin),4),round(min(1.,center+margin),4)]
    return dict(yes=x,n=n,rate=ratio(x,n),interval=interval)


def counts(pairs):
    c = collections.Counter()
    for _,flags in pairs:
        familiar = bool(flags & st.GROUPS["familiar"])
        value = bool(flags & st.GROUPS["value"])
        surprise = bool(flags & st.GROUPS["surprise"])
        c.update(flags)
        c["total"] += 1
        c["rated"] += bool(flags)
        c["familiar"] += familiar
        c["value"] += value
        c["joint"] += familiar and value
        c["judged_new"] += "first" in flags and value
        c["new_value"] += {"first","valuable"}<=flags
        c["surprise"] += surprise
        c["all_three"] += familiar and value and surprise
        c["serendipity"] += {"first","valuable","unexpected"}<=flags
        c["link"] += bool(flags & st.GROUPS["association"])
    return c


def groups(pairs,by):
    table = collections.defaultdict(list)
    for card,actions in pairs:
        table[card.get(by) or "未分类"].append((card,actions))
    rows = []
    for name,subset in table.items():
        c = counts(subset)
        rows.append(dict(name=name,count=c['total'],judged=c['familiar'],novel=c['first'],rated=c['value'],
            valuable=c['valuable'],both=c['joint'],discoveries=c['new_value'],impact=c['impact'],
            discovery=fraction(c['new_value'],c['joint']),value=fraction(c['valuable'],c['value'])))
    return sorted(rows,key=lambda g:(-g['count'],g['name']))


def bounds(db,start,end):
    tz = st.ZoneInfo(st.config(db)['tz'])
    def utc(day,offset=0):
        if day in ('0000','9999'):
            return day
        local = dt.date.fromisoformat(day)+dt.timedelta(days=offset)
        return dt.datetime.combine(local,dt.time(),tz).astimezone(dt.timezone.utc).isoformat()
    return utc(start),utc(end,1)


def evaluation(db,start='0000',end='9999',pairs=None):
    if pairs is None:
        pairs = cohort(db,start,end)
    c = counts(pairs)
    keys = {card.get('item_id') or st.canonical(card['url']) or card['node_id'] for card,_ in pairs}
    stats = {
        'coverage':fraction(c['familiar'],c['total']),
        'novel':fraction(c['first'],c['familiar']),
        'value':fraction(c['valuable'],c['value']),
        'novel_value':fraction(c['new_value'],c['judged_new']),
        'discovery':fraction(c['new_value'],c['joint']),
        'unexpected':fraction(c['unexpected'],c['surprise']),
        'serendipity':fraction(c['serendipity'],c['all_three']),
        'link':fraction(c['valid_link'],c['link']),
        'study':fraction(c['study'],c['total']),
    }
    lo,hi = bounds(db,start,end)
    expense = db.execute("SELECT coalesce(sum(price),0) FROM calls WHERE stamp>=? AND stamp<?",(lo,hi)).fetchone()[0]
    domains = collections.Counter(card['domain'] for card,_ in pairs)
    entropy = -sum((x/len(pairs))*math.log(x/len(pairs)) for x in domains.values())
    return dict(total=c['total'],rated=c['rated'],novel=c['first'],valuable_novel=c['new_value'],
        valuable=c['valuable'],impact=c['impact'],studied=c['study'],read=c['read'],unexpected=c['unexpected'],
        serendipity=c['serendipity'],rates=stats,repeat=ratio(c['total']-len(keys),c['total']),unique=len(keys),
        domains=len(domains),effective_domains=round(math.exp(entropy),2) if pairs else None,
        sources=len({card['source_name'] for card,_ in pairs}),strategies=groups(pairs,'strategy'),
        effective_cost=ratio(expense,c['new_value']),novel_rate=stats['novel']['rate'],
        valuable_novel_rate=stats['novel_value']['rate'],surprise_rate=stats['serendipity']['rate'],
        accuracy=stats['value']['rate'],link_validity=stats['link']['rate'],study_rate=stats['study']['rate'])


def overview(db,days):
    if days not in (7,14,30,90,180,365):
        raise ValueError("不支持的统计时间范围")
    settings = st.config(db)
    zone = st.ZoneInfo(settings["tz"])
    end = st.now(settings).date()
    start = end-dt.timedelta(days=days-1)
    a,b = start.isoformat(),end.isoformat()
    lo,hi = bounds(db,a,b)
    pairs = cohort(db,a,b)
    metrics = evaluation(db,a,b,pairs)
    installed = dt.datetime.fromisoformat(st.get(db,"installed")).astimezone(zone).date().isoformat()
    def to_local(stamp):
        return dt.datetime.fromisoformat(stamp).astimezone(zone).date().isoformat()
    def tally(table,column):
        # Fetch only timestamps. Local-day conversion preserves historical UTC offsets across DST.
        counter = collections.Counter()
        for stamp,total in db.execute(f"SELECT {column},count(*) FROM {table} WHERE {column}>=? AND {column}<? GROUP BY {column}",(lo,hi)):
            counter[to_local(stamp)] += total
        return counter
    additions = tally("items","seen")
    changes = tally("feedback","stamp")
    daily = collections.defaultdict(list)
    for card,flags in pairs:
        daily[card["day"]].append((card,flags))
    history = []
    for j in range(days):
        day = (start+dt.timedelta(days=j)).isoformat()
        c = counts(daily[day])
        history.append(dict(day=day,available=day>=installed,added=additions[day],total=c["total"],
            judged=c['familiar'],joint=c['joint'],novel=c['first'] if c['familiar'] else None,
            valuable=c['new_value'] if c['joint'] else None,feedback=changes[day]))
    raw = collections.Counter()
    by_source = collections.defaultdict(collections.Counter)
    for src,total,success,received,new,elapsed in db.execute("""SELECT source,count(*),sum(ok),sum(received),sum(added),avg(elapsed)
            FROM source_runs WHERE stamp>=? AND stamp<? GROUP BY source""",(lo,hi)):
        by_source[src].update(dict(attempts=total,ok=success,received=received,first_written=new,seconds=round(elapsed,2)))
    exclusive = collections.Counter()
    multi = 0
    for domain,keys,nfamilies,tally_count in db.execute("""SELECT json_extract(data,'$.domain'),
            json_extract(data,'$.sources'),json_extract(data,'$.n_families'),count(*)
            FROM items WHERE seen>=? AND seen<? GROUP BY 1,2,3""",(lo,hi)):
        sources = json.loads(keys or '[]')
        raw[domain or "综合"] += tally_count
        if (nfamilies or len({channels.family(k) for k in sources}))>1:
            multi += tally_count
        if len(sources)==1:
            exclusive[sources[0]] += tally_count
        for src in sources:
            by_source[src]['materials'] += tally_count
    for card,flags in pairs:
        src = card.get("source")
        if not src and card.get('item_id'):
            row = db.execute("SELECT source FROM items WHERE id=?",(card['item_id'],)).fetchone()
            src = row[0] if row else None
        if src:
            by_source[src]['picks'] += 1
            by_source[src]['valuable'] += 'valuable' in flags
            by_source[src]['rated'] += bool(flags & st.GROUPS['value'])
    supply = [dict(id=k,exclusive=exclusive[k],**v) for k,v in by_source.items()]
    supply.sort(key=lambda row:(-row['exclusive'],-row.get('materials',0),row['id']))
    subjects = groups(pairs,'domain')
    for row in subjects:
        row["examples"] = [dict(day=card["day"],id=card["id"],title=card["title"],url=card["url"])
                           for card,_ in pairs if card['domain']==row['name']][:20]
    shown = {row['name'] for row in subjects}
    omitted = [dict(domain=k,count=v) for k,v in raw.most_common() if k not in shown]
    levels = collections.Counter(n['level'] for n in st.nodes(db))
    current = sum(j["available"] for j in history)
    previous = start - dt.timedelta(days=days)
    prior_end = start-dt.timedelta(days=1)
    last = None
    if installed<=previous.isoformat():
        last = evaluation(db,previous.isoformat(),prior_end.isoformat())
    return dict(start=a,end=b,days=days,installed=installed,days_available=current,totals=metrics,prior=last,
        history=history,issues=len({card['day'] for card,_ in pairs}),added=sum(additions.values()),
        sources=supply,multiple=multi,domains=subjects,lanes=groups(pairs,"lane"),kinds=groups(pairs,"kind"),
        omitted=omitted,levels=[levels[i] for i in range(6)],incoming_domains=len(raw),
        before_tracking=bool(not any('attempts' in s for s in supply)),
        reviews=sum(r['ready'] for r in st.review_queue(db)))
