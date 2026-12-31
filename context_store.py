"""Personal conversation index. Isolated from discovery, subscriptions, models and normal exports."""
from __future__ import annotations
import collections
import contextlib
import datetime as dt
import json
import re
import secrets
import sqlite3
import unicodedata

import engine
import lexicon
import signals
import store as st
from context_formats import digest

SCHEMA="""
CREATE TABLE IF NOT EXISTS batches(id TEXT PRIMARY KEY,created TEXT,platform TEXT,mode TEXT,
    added INTEGER,upgraded INTEGER,threads INTEGER,masked INTEGER);
CREATE TABLE IF NOT EXISTS entries(id INTEGER PRIMARY KEY,mid TEXT,batch TEXT REFERENCES batches(id) ON DELETE CASCADE,
    platform TEXT,thread TEXT,position INTEGER,at TEXT,role TEXT,intent TEXT,title TEXT,body TEXT,UNIQUE(mid,batch));
CREATE INDEX IF NOT EXISTS newest ON entries(mid,id DESC);
CREATE INDEX IF NOT EXISTS by_batch ON entries(batch);
CREATE INDEX IF NOT EXISTS by_thread ON entries(thread,at,position);
CREATE INDEX IF NOT EXISTS by_date ON entries(at DESC);
CREATE TABLE IF NOT EXISTS tags(entry INTEGER REFERENCES entries(id) ON DELETE CASCADE,node TEXT,PRIMARY KEY(entry,node));
CREATE INDEX IF NOT EXISTS node_entry ON tags(node,entry);
CREATE TABLE IF NOT EXISTS followed(node TEXT PRIMARY KEY,created TEXT);
CREATE VIEW IF NOT EXISTS current_entries AS SELECT e.* FROM entries e WHERE NOT EXISTS
    (SELECT 1 FROM entries x WHERE x.mid=e.mid AND x.id>e.id);
CREATE VIRTUAL TABLE IF NOT EXISTS private_fts USING fts5(title,body,tokenize='unicode61');
CREATE TRIGGER IF NOT EXISTS drop_fts AFTER DELETE ON entries WHEN OLD.body!='' BEGIN
    DELETE FROM private_fts WHERE rowid=OLD.id;
END;
"""

def path():
    return st.DATA/"private"/"context.db"


@contextlib.contextmanager
def connect(write=False):
    target=path()
    if write:
        target.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    absent=not target.exists()
    with contextlib.closing(sqlite3.connect(target if write or not absent else ":memory:",timeout=15)) as db:
        db.row_factory=sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("PRAGMA secure_delete=ON")
        if write or absent:
            db.executescript(SCHEMA)
        if write:
            target.chmod(0o600)
            db.execute("BEGIN IMMEDIATE")
            if sqlite3.sqlite_version_info>=(3,42,0):
                db.execute("INSERT INTO private_fts(private_fts,rank) VALUES('secure-delete',1)")
        else:
            db.execute("PRAGMA query_only=ON")
        with db:
            yield db


# Conservative local masks. Texts and titles are masked before entering the draft index.
MASKS=[
    (re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----[\s\S]*?(?:-----END [A-Z0-9 ]*PRIVATE KEY-----|\Z)"),"私钥"),
    (re.compile(r"(?im)^[ \t]*(?:cookie|set-cookie|authorization|proxy-authorization|x-api-key)[ \t]*:[^\r\n]+"),"凭据"),
    (re.compile(r"(?i)(?<![a-z0-9_-])(?:sk-[a-z0-9_-]{12,}|gh[pousr]_[a-z0-9]{12,}|github_pat_[\w-]{12,}|"
                r"AKIA[A-Z\d]{16}|Bearer[ \t]+[a-z0-9+/=_\.-]{6,}|eyJ[a-z0-9_-]{7,}\.[\w-]+\.[\w-]+)"),"密钥"),
    (re.compile(r'''(?i)(?<![a-z0-9])(?:[a-z_]{0,30}(?:api[_-]?key|access[_-]?token|secret|password|passwd)|'''
                r'''授权码|验证码|密码|令牌|密钥|cookie|authorization|token)["']?[ \t]*(?:[:：=]|是)[ \t]*'''
                r'''(?:"[^"\n]*"|'[^'\n]*'|[^\s,，;；]+)'''),"凭据"),
    (re.compile(r"(?i)https?://[^\s<>]+?(?:\?[^\s<>]+|#[^\s<>]+|@[^\s<>]+)"),"含参数链接"),
    (re.compile(r"(?i)[a-z0-9_.+-]{1,64}@[a-z0-9.-]{1,180}\.[a-z]{2,30}"),"邮箱"),
    (re.compile(r"(?<![0-9])(?:\+?86[- ]?)?1[3-9][0-9](?:[- ]?\d{4}){2}(?![0-9])"),"手机"),
    (re.compile(r"(?<!\d)\d{17}[\dxX](?!\d)"),"证件号"),
    (re.compile(r"(?i)(?:QQ号?|微信号|wechat\s*id)[ \t]*[=：:]?[ \t]*[a-z0-9_-]{5,24}"),"联系方式"),
]
def mask(value):
    value=unicodedata.normalize("NFC",value.encode('utf-8','replace').decode('utf-8'))
    value=re.sub(r'[\x00-\x08\x0b-\x1f\x7f\u202a-\u202e\u2066-\u2069]','',value).strip()
    hits=0
    for pattern,name in MASKS:
        value,n=pattern.subn("〔已隐藏"+name+"〕",value)
        hits+=n
    return value,hits


INTENTS={
    "decision":"决策线索","goal":"目标线索","preference":"习惯与约束",
    "question":"提过的问题","other":"其他发言","reply":"AI 回复","visit":"浏览线索"
}
_MARKERS=[
    ("decision",r"(?:我|我们)?(?:决定|最终选|已采用|改用|准备用|确定采用|计划改成|选择了)|\b(?:we decided|I chose|decided to|settled on)\b"),
    ("preference",r"我(?:更)?(?:偏好|习惯|喜欢|不喜欢|不希望)|请(?:务必|不要|尽量|始终)|必须|不能接受|\b(?:I prefer|do not|must not|I always)\b"),
    ("goal",r"我(?:想要?|希望|打算|准备|正在做|计划)|目标(?:是|为)|想实现|\b(?:I want|my goal|I plan|I am building|I'm building)\b"),
    ("question",r"[？?]|如何|为什么|怎么办|能否|怎样|怎么|可不可以|能不能|\b(?:How|What|Why|Can I)\b"),
]
_MARKERS=[(k,re.compile(v,re.I)) for k,v in _MARKERS]


def intent(text):
    return next((name for name,pattern in _MARKERS if pattern.search(text)),"other")


def labels(nodes):
    """Match curated and user-vetted concepts. Never turn arbitrary names from chat into public topics."""
    topics={}
    terms={}
    def norm(s):
        return unicodedata.normalize("NFKC",s).casefold().strip()
    for n in nodes:
        if n["id"].startswith("item-"):
            continue
        topics[n['id']]=dict(id=n['id'],name=n['zh'],domain=n['domain'],level=n['level'],node=True)
        for t in engine._tags(n):
            term=norm(t)
            if term and term not in ("os","ir","js","ai","ts","token","tokens","it","go"):
                terms.setdefault(term,n['id'])
    for group in signals.SYNONYMS:
        parts=group.split('|')
        key=next((terms[norm(v)] for v in parts if norm(v) in terms),None)
        alias="vocab-"+digest(parts[0])[:19]
        # Keep older topic-only records intelligible even after a matching node has been added.
        topics[alias]=dict(id=alias,name=parts[0],domain="跨站词表",level=None,node=False,link=key or "")
        key=key or alias
        for name in parts:
            if len(name)>2 or not name.isascii():
                terms.setdefault(norm(name),key)
    return topics,terms


def matcher(terms):
    # A trie avoids running one regular expression per concept on every long message.
    trie={}
    for term,key in terms.items():
        current=trie
        for c in term:
            current=current.setdefault(c,{})
        current[""]=key
    def word(c):
        return c.isascii() and c.isalnum()
    def find(text):
        value=unicodedata.normalize('NFKC',text).casefold()
        keys={}
        i=0
        while i<len(value):
            c=value[i]
            if c not in trie or (i and word(c) and word(value[i-1])):
                i+=1
                continue
            j=i
            current=trie
            best=None
            while j<len(value) and value[j] in current:
                current=current[value[j]]
                j+=1
                if "" in current and (not word(value[j-1]) or j==len(value) or not word(value[j])):
                    best=current[""],j
            if best:
                keys[best[0]]=True
                i=best[1]
            else:
                i+=1
        return list(keys)[:40]
    return find


def catalog():
    with st.connect() as db:
        return labels(st.nodes(db))


def _iso_limit(value,end=False):
    if not value:
        return ""
    if not isinstance(value,str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}",value):
        raise ValueError("日期格式应为 YYYY-MM-DD")
    try:
        day=dt.date.fromisoformat(value)
        if end:
            day+=dt.timedelta(days=1)
        return day.isoformat()
    except (ValueError,OverflowError):
        raise ValueError("请选择有效日期") from None


def window(params,zone):
    begin=_iso_limit(params.get("after"))
    end=_iso_limit(params.get("before"),True)
    if begin and end and begin>=end:
        raise ValueError("开始日期不能晚于结束日期")
    def utc(day):
        if not day:
            return ""
        return dt.datetime.combine(dt.date.fromisoformat(day),dt.time(),zone).astimezone(dt.timezone.utc).isoformat()
    return utc(begin),utc(end)


def followed():
    """Only IDs are passed into ranking. A missing or damaged optional index must not stop the daily edition."""
    if not path().is_file():
        return set()
    try:
        with connect() as db:
            return {r[0] for r in db.execute("SELECT node FROM followed")}
    except (OSError,sqlite3.Error):
        return set()


def follow(p):
    key=p.get("id")
    if type(p.get("enabled")) is not bool or not isinstance(key,str):
        raise ValueError("请选择主题和关注状态")
    names,_=catalog()
    with connect(True) as db:
        if p["enabled"]:
            if not names.get(key,{}).get("node") or not db.execute(
                "SELECT 1 FROM tags t JOIN current_entries e ON t.entry=e.id WHERE t.node=? LIMIT 1",(key,)).fetchone():
                raise ValueError("只有已关联到知识档案的个人主题可以关注")
            db.execute("INSERT OR IGNORE INTO followed VALUES(?,?)",(key,st.stamp()))
        else:
            db.execute("DELETE FROM followed WHERE node=?",(key,))
    return {"ok":True}


def write(rows,platform,mode):
    """One transaction per batch. A text upgrade shadows the earlier topic-only row until undone."""
    batch=secrets.token_hex(12)
    threads=set()
    added=duplicates=masked=upgraded=0
    with connect(True) as db:
        db.execute("INSERT INTO batches VALUES(?,?,?,?,0,0,0,0)",(batch,st.stamp(),platform,mode))
        for r in rows:
            old=db.execute("SELECT body!='' FROM entries WHERE mid=? ORDER BY id DESC LIMIT 1",(r['mid'],)).fetchone()
            if old and (old[0] or mode=="topics"):
                duplicates+=1
                continue
            text=mode=="text"
            topics=json.loads(r['tags']) if r['role']!='assistant' else []
            if not text and not topics:
                continue
            role=r["role"] if r['role'] in ('assistant','visit') else 'me'
            title=r['title'] if text else ""
            body=r['body'] if text else ""
            # Retain the beginning of the local day in UTC, no titles or excerpts.
            when=r['at'] if text or not r['at'] else r["day_start"]
            cursor=db.execute("""INSERT INTO entries(mid,batch,platform,thread,position,at,role,intent,title,body)
                VALUES(?,?,?,?,?,?,?,?,?,?)""",(r["mid"],batch,platform,r['thread'],r['position'],when,
                    role, r['intent'] if text or role=='visit' else 'mention',title,body))
            pk=cursor.lastrowid
            db.executemany("INSERT INTO tags VALUES(?,?)",[(pk,k) for k in topics])
            if text:
                db.execute("INSERT INTO private_fts(rowid,title,body) VALUES(?,?,?)",
                           (pk,lexicon.document(title),lexicon.document(body)))
            threads.add(r["thread"])
            masked+=int(text and r['masked']>0)
            if old:
                upgraded+=1
            else:
                added+=1
        if added+upgraded:
            db.execute("UPDATE batches SET added=?,upgraded=?,threads=?,masked=? WHERE id=?",
                       (added,upgraded,len(threads),masked,batch))
        else:
            db.execute("DELETE FROM batches WHERE id=?",(batch,))
    return dict(ok=True,id=batch if added+upgraded else "",platform=platform,added=added,upgraded=upgraded,duplicates=duplicates,
                threads=len(threads),masked=masked)


def undo(p):
    key=p.get("id")
    if p.get("confirm") is not True or not isinstance(key,str):
        raise ValueError("请确认撤销所选导入批次")
    with connect(True) as db:
        old=db.execute("SELECT added,upgraded FROM batches WHERE id=?",(key,)).fetchone()
        if not old:
            raise ValueError("这个批次不存在或已经撤销")
        db.execute("DELETE FROM batches WHERE id=?",(key,))
        if sqlite3.sqlite_version_info<(3,42,0):
            db.execute("INSERT INTO private_fts(private_fts) VALUES('rebuild')")
        db.execute("DELETE FROM followed WHERE node NOT IN (SELECT DISTINCT t.node FROM tags t JOIN current_entries e ON e.id=t.entry)")
    return dict(ok=True,removed=old[0]+old[1])


def reindex(p):
    """Re-evaluate only derived tags. No new texts, personal feedback, levels or subscriptions."""
    if p.get("confirm") is not True:
        raise ValueError("请确认按当前知识档案重新匹配主题")
    if not path().is_file():
        return dict(ok=True,updated=0,linked=0,unfollowed=0)
    names,terms=catalog()
    only=p.get("link","")
    if not isinstance(only,str) or only and not names.get(only,{}).get('link'):
        raise ValueError("请在知识节点的名称或别名中保留原来的主题名称")
    tag=matcher(terms)
    linked=updated=0
    with connect(True) as db:
        for old,meta in names.items():
            if not meta.get('link') or (only and only!=old):
                continue
            db.execute("INSERT OR IGNORE INTO tags SELECT entry,? FROM tags WHERE node=?",(meta['link'],old))
            linked+=db.execute("DELETE FROM tags WHERE node=?",(old,)).rowcount
        if not only:
            for row in db.execute("""SELECT e.id,e.body,(SELECT group_concat(node) FROM tags WHERE entry=e.id) AS prior
                                      FROM entries e WHERE e.body!='' AND e.role IN ('me','visit')"""):
                desired=set(tag(row['body']))
                if desired==set(row['prior'].split(',') if row['prior'] else []):
                    continue
                db.execute("DELETE FROM tags WHERE entry=?",(row['id'],))
                db.executemany("INSERT INTO tags VALUES(?,?)",[(row['id'],k) for k in sorted(desired)])
                updated+=1
        unfollowed=db.execute("""DELETE FROM followed WHERE node NOT IN (
            SELECT DISTINCT t.node FROM tags t JOIN current_entries e ON e.id=t.entry)""").rowcount
    return dict(ok=True,updated=updated,linked=linked,unfollowed=unfollowed)


def _scope(p,zone):
    after,before=window(p,zone)
    where,args=[],[]
    for key in ("platform","thread","batch","intent","role"):
        if p.get(key):
            if not isinstance(p[key],str) or len(p[key])>120:
                raise ValueError("请检查筛选条件")
            where.append("e."+key+"=?")
            args.append(p[key])
    if after:
        where.append("e.at>=?")
        args.append(after)
    if before:
        where.append("e.at!='' AND e.at<?")
        args.append(before)
    if p.get("topic"):
        if not isinstance(p["topic"],str):
            raise ValueError("主题无效")
        where.append("e.id IN (SELECT entry FROM tags WHERE node=?)")
        args.append(p["topic"])
    if p.get("q"):
        q=p["q"]
        if not isinstance(q,str) or len(q)>160:
            raise ValueError("请输入 160 个字符内的关键词")
        expression,_=lexicon.expand(q,exact=bool(p.get("exact")))
        if not expression:
            raise ValueError("请输入文字或数字")
        where.append("e.id IN (SELECT rowid FROM private_fts WHERE private_fts MATCH ?)")
        args.append('body : ('+expression+')' if p.get('body_only') is True else expression)
    if p.get("evidence_only") is True:
        where.append("e.role IN ('me','visit')")
    return (" AND ".join(where) or "1"),args


def overview(p=None):
    p=p or {}
    with st.connect() as db:
        nodes=st.nodes(db)
        zone=st.ZoneInfo(st.config(db)["tz"])
        edges=[dict(r) for r in db.execute("SELECT a,b,kind,reason FROM edges ORDER BY a,b,kind")]
    names,_=labels(nodes)
    scope,args=_scope(p,zone)
    with connect() as db:
        totals=dict(db.execute("""SELECT count(*) AS messages,count(DISTINCT CASE WHEN e.role!='visit' THEN e.thread END) AS threads,
                    count(DISTINCT e.platform) AS platforms,coalesce(sum(e.role='me'),0) AS own,
                    coalesce(sum(e.role='visit'),0) AS visits,
                    count(DISTINCT CASE WHEN e.role='visit' THEN e.thread END) AS sites,
                    count(DISTINCT CASE WHEN e.role='visit' THEN e.at END) AS visit_days,
                    coalesce(sum(e.body!='' AND e.role='me'),0) AS retained,
                    coalesce(sum(e.body!='' AND e.role='visit'),0) AS web_retained,
                    min(nullif(e.at,'')) AS first,max(e.at) AS latest
                    FROM current_entries e WHERE """+scope,args).fetchone())
        sources=[dict(r) for r in db.execute("""SELECT platform,count(*) AS count,count(DISTINCT thread) AS threads
                    FROM current_entries GROUP BY platform ORDER BY count DESC,platform""")]
        followed_ids={r[0] for r in db.execute("SELECT node FROM followed")}
        rows=list(db.execute("""SELECT t.node AS topic,sum(e.role='me') AS count,
                    count(DISTINCT CASE WHEN e.role='me' THEN e.thread END) AS threads,
                    sum(e.role='visit') AS visits,
                    count(DISTINCT CASE WHEN e.role='visit' THEN e.thread END) AS sites,
                    count(DISTINCT CASE WHEN e.role='visit' THEN e.at END) AS days,
                    max(CASE WHEN e.role='visit' THEN e.at END) AS last_visit,
                    max(CASE WHEN e.role='me' THEN e.at END) AS last_mention,
                    group_concat(DISTINCT e.platform) AS platforms,min(nullif(e.at,'')) AS first,max(e.at) AS latest,
                    sum(e.intent='question') AS questions FROM tags t JOIN current_entries e ON e.id=t.entry
                    WHERE e.role IN ('me','visit') AND """+scope+""" GROUP BY t.node
                    ORDER BY threads DESC,count DESC,days DESC,sites DESC,latest DESC,t.node""",args))
        batches=[dict(r) for r in db.execute("SELECT * FROM batches ORDER BY created DESC,rowid DESC")]
        intents={r[0]:r[1] for r in db.execute("""SELECT e.intent,count(*) FROM current_entries e WHERE
                        e.role='me' AND e.body!='' AND """+scope+" GROUP BY e.intent",args)}
        newest=[dict(r) for r in db.execute("""SELECT e.thread,e.platform,max(e.title) AS title,count(*) AS count,
                   max(e.at) AS latest FROM current_entries e WHERE e.role='me' AND e.body!='' AND """+
                   scope+" GROUP BY e.thread,e.platform ORDER BY latest DESC,max(e.id) DESC LIMIT 5",args)]
        mentioned={r[0] for r in db.execute("SELECT DISTINCT node FROM tags t JOIN current_entries e ON e.id=t.entry")}
        browsing=[dict(r) for r in db.execute("""SELECT e.at,count(*) AS visits,count(DISTINCT thread) AS sites
                FROM current_entries e WHERE e.role='visit' AND """+scope+
                " GROUP BY e.at ORDER BY e.at DESC LIMIT 365",args)] if totals["visits"] else []
    topics=[]
    for r in rows:
        if r['topic'] in names:
            topics.append(names[r["topic"]]|dict(r)|dict(followed=r["topic"] in followed_ids,
                            platforms=r["platforms"].split(",")))
    links=collections.defaultdict(list)
    for edge in edges:
        target=edge['b']
        if target in mentioned or target not in names or names[target]['level']>=2:
            continue
        links[edge['a']].append(edge)
    rank={"prerequisite":0,"transfer":1,"dependency":2,"counter":3,"related":4}
    suggestions=[]
    used=set()
    for source in topics:
        if not source["count"] and source["days"]<2:
            continue
        for e in sorted(links[source['id']],key=lambda e:rank.get(e['kind'],5)):
            if e['b'] not in used:
                suggestions.append(dict(source=source["id"],target=e["b"],kind=e["kind"],reason=e["reason"]))
                used.add(e['b'])
                break
        if len(suggestions)>=12:
            break
    return dict(totals=totals,topics=topics,batches=batches,sources=sources,intents=intents,
                recent=newest,suggestions=suggestions,browsing=browsing,following=sorted(followed_ids))


def search(p):
    with st.connect() as db:
        zone=st.ZoneInfo(st.config(db)['tz'])
    scope,args=_scope(p,zone)
    offset=p.get('offset',0)
    if type(offset) is not int or not 0<=offset<=5_000_000:
        raise ValueError("无效页码")
    size=30
    ordering="e.at DESC,e.id DESC"
    if p.get("thread") and p.get("role")!="visit":
        ordering="e.position,e.id"
    with connect() as db:
        total=db.execute("SELECT count(*) FROM current_entries e WHERE "+scope,args).fetchone()[0]
        rows=[dict(r) for r in db.execute("""SELECT e.id,e.thread,e.title,e.platform,e.at,e.role,e.intent,
            substr(e.body,1,480) AS excerpt,length(e.body) AS length,
            (SELECT group_concat(node) FROM tags WHERE entry=e.id) AS labels
            FROM current_entries e WHERE """+scope+f" ORDER BY {ordering} LIMIT ? OFFSET ?",args+[size,offset])]
        for r in rows:
            r['labels']=r['labels'].split(',') if r['labels'] else []
    return dict(items=rows,total=total,offset=offset,size=size)


def around(p):
    if type(p.get("id")) is not int:
        raise ValueError("请选择一条记录")
    with connect() as db:
        selected=db.execute("SELECT thread,position,id FROM current_entries WHERE id=?",(p['id'],)).fetchone()
        if not selected:
            raise ValueError("记录已撤销或不存在")
        values=(selected['thread'],selected['position'],selected['id'])
        rows=[]
        for op,ordering in (('<','DESC'),('>=','ASC')):
            subset=[dict(r) for r in db.execute(f"""SELECT e.id,e.thread,e.title,e.platform,e.at,e.role,e.intent,e.body,
                    (SELECT group_concat(node) FROM tags WHERE entry=e.id) AS labels FROM current_entries e
                    WHERE thread=? AND (position,id){op}(?,?) ORDER BY position {ordering},id {ordering} LIMIT ?""",
                    values+(3 if op=='<' else 4,))]
            rows.extend(subset[::-1] if op=='<' else subset)
        return dict(items=rows,id=p['id'],thread=selected['thread'])


def handoff(p):
    """Produce editable evidence first. No inferred conclusions, automatic sending or model prompt."""
    with st.connect() as db:
        zone=st.ZoneInfo(st.config(db)['tz'])
    scope,args=_scope(p,zone)
    with connect() as db:
        rows=[dict(r) for r in db.execute("""SELECT e.id,e.thread,e.platform,e.at,e.intent,substr(e.body,1,1800) AS body
                FROM current_entries e WHERE e.role='me' AND e.body!='' AND """+scope+
                " ORDER BY e.at DESC,e.id DESC LIMIT 600",args)]
    if not rows:
        raise ValueError("当前筛选没有保存过的本人发言。只存主题时无法还原原文。")
    by_intent=collections.defaultdict(list)
    seen=set()
    for r in rows:
        # Keep representative self-authored excerpts. A question may have been solved later.
        passage=" ".join(r["body"].split())
        normalized=passage[:250].casefold()
        if normalized in seen or len(by_intent[r["intent"]])>=4:
            continue
        seen.add(normalized)
        day=dt.datetime.fromisoformat(r["at"]).astimezone(zone).date().isoformat() if r["at"] else "日期未知"
        excerpt=passage[:245]+("…" if len(passage)>245 else "")
        by_intent[r['intent']].append(dict(id=r["id"],platform=r["platform"],day=day,excerpt=excerpt))
    sections=[dict(name=INTENTS[k],items=by_intent[k]) for k in ("goal","decision","preference","question","other")
              if by_intent[k]]
    return dict(sections=sections,examined=len(rows))


def dispatch(action,p):
    from context_discovery import discover
    methods={"overview":overview,"search":search,"around":around,"handoff":handoff,"follow":follow,"undo":undo,
             "reindex":reindex,"discover":discover}
    if action not in methods:
        raise ValueError("没有这个上下文接口")
    return methods[action](p)
