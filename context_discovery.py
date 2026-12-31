"""On-demand joins between a private context and already indexed public sources.

Private input never enters the public extractor, cache, model prompt or search URL.
Only public evidence and aggregate counts are returned here. Private evidence stays
behind the separate POST-only search interface.
"""
from __future__ import annotations

from collections import defaultdict
import datetime as dt

import context_store as private
from insights import bounds
import lexicon
import signals
import store as st


def _day(value,zone):
    if not value:
        return ""
    try:
        return dt.datetime.fromisoformat(value).astimezone(zone).date().isoformat()
    except (TypeError,ValueError,OverflowError):
        return ""


def _evidence(item):
    return {k:item.get(k,"") for k in ("id","title","kind","source_name","seen","published")}


def _intersections(docs,nodes,terms,known,zone):
    """Start with phrases found in independent public materials, never private names."""
    groups=signals.detect(docs,nodes,limit=120)
    intersections=[]
    with private.connect() as db:
        for group in groups:
            name=group["name"]
            if group["node"] or name.casefold() in terms or group["key"] in known:
                continue
            expression,_=lexicon.expand(name,exact=True)
            if not expression:
                continue
            row=db.execute("""SELECT count(*) AS total,
                    count(DISTINCT CASE WHEN e.role='me' THEN e.thread END) AS threads,
                    count(DISTINCT CASE WHEN e.role='visit' THEN e.at END) AS days,
                    max(e.at) AS latest FROM current_entries e
                    WHERE e.role IN ('me','visit') AND e.id IN (
                    SELECT rowid FROM private_fts WHERE private_fts MATCH ?)""",('body : ('+expression+')',)).fetchone()
            if not row["threads"] and row["days"]<2:
                continue
            intersections.append(dict(name=name,threads=row["threads"],days=row["days"],
                count=row['total'],last=_day(row['latest'],zone),families=group["families"],
                documents=group["count"],examples=[_evidence(i) for i in group["examples"][:2]]))
            if len(intersections)==8:
                break
    return intersections


def discover(p):
    """Use the same active-source window as the cross-site page. No network access."""
    days=p.get("days",30)
    if type(days) is not int or days not in (7,30,90):
        raise ValueError("请选择 7、30 或 90 天")
    history=private.overview()
    topics={t['id']:t for t in history["topics"]}
    total=history['totals']
    stored=total["retained"]+total["web_retained"]
    with st.connect() as db:
        settings=st.config(db)
        zone=st.ZoneInfo(settings["tz"])
        end=st.now(settings).date()
        start=end-dt.timedelta(days=days-1)
        docs,limited=signals.sample(db,*bounds(db,start.isoformat(),end.isoformat()))
        nodes=st.nodes(db)
    names,terms=private.labels(nodes)
    tag=private.matcher(terms)
    groups=defaultdict(list)
    for item in docs:
        headline=tag(item["title"])
        found=list(dict.fromkeys(headline+tag(item.get("note","")[:1100])))
        extra=[dict(id=k,name=names[k]["name"]) for k in found
               if k not in topics and (names[k].get('level') or 0)<2]
        seen=_day(item['seen'],zone)
        for key in found:
            source=topics.get(key)
            if not source or not source['count'] and source['days']<2:
                continue
            prior=_day(source['latest'],zone)
            later=bool(prior and seen and seen>prior)
            rank=(later,key in headline,bool(extra),item.get('n_families',1),seen,item['id'])
            result=dict(topic=key,name=source['name'],day=prior,later=later,seen=seen,visits=source['days'],
                mentions=source['count'],where='标题' if key in headline else '摘要',
                item=_evidence(item),adjacent=extra[:2])
            groups[key].append((rank,result))
    selected=[]
    used=set()
    def priority(key):
        topic=topics[key]
        return (not any(r['later'] for _,r in groups[key]), not topic['followed'],
                -topic['threads'],-topic['days'],-topic['count'],key)
    for key in sorted(groups,key=priority):
        for _,r in sorted(groups[key],key=lambda p:p[0],reverse=True):
            if r['item']['id'] not in used:
                selected.append(r)
                used.add(r['item']['id'])
                break
        if len(selected)>=12:
            break
    linked=_intersections(docs,nodes,terms,{v["name"].casefold() for v in topics.values()},zone) if stored and docs else []
    return dict(days=days,docs=len(docs),limited=limited,stored=stored,
                matches=selected,intersections=linked,
                start=start.isoformat(),end=end.isoformat())
