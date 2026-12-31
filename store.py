"""Local event log, profile, documents and search. No private files are discovered here."""
from __future__ import annotations
import channels
import identity
from identity import canonical
import lexicon
import contextlib
import datetime as dt
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import re
import sqlite3
import urllib.parse as up
from zoneinfo import ZoneInfo

# Display name only. Keep the storage and service identifiers stable across renames.
PRODUCT_NAME = '另见'
DATA = Path(os.environ.setdefault('UU_DATA', str(Path.home() / 'Library/Application Support/UnknownUnknowns/data'))).resolve()
DB = DATA / 'discovery.db'
LANES = dict(direct=25, foundation=20, frontier=15, transfer=15, explore=15, counter=10)
DEFAULT = dict(weights=LANES, strategy='balanced', focus='知识发现与信息检索',
               tz='Asia/Shanghai', interval=2, daily='08:00', weekly='20:00', weekday=6, monthday=1,
               monthly='08:30', budget_day=0, budget_month=0, models={
                   k:dict(provider='off', model='', url='', input_price=0, output_price=0)
                   for k in ['embed','classify','deep']})
SCHEMA = """
CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY,v TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sources(id TEXT PRIMARY KEY,info TEXT,enabled INTEGER,last_ok TEXT DEFAULT '',
 last_error TEXT DEFAULT '',count INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS items(id TEXT PRIMARY KEY, url TEXT, title TEXT, source TEXT, kind TEXT,
 seen TEXT, updated TEXT, metric INTEGER, growth REAL, data TEXT);
CREATE INDEX IF NOT EXISTS by_seen ON items(seen DESC);
CREATE INDEX IF NOT EXISTS by_source ON items(source,seen DESC);
CREATE TABLE IF NOT EXISTS observations(item TEXT,source TEXT,stamp TEXT,metric INTEGER,
 PRIMARY KEY(item,source,stamp));
CREATE INDEX IF NOT EXISTS obs_source ON observations(source,item,stamp DESC);
CREATE TABLE IF NOT EXISTS aliases(alias TEXT PRIMARY KEY,item TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS aliases_item ON aliases(item);
CREATE TABLE IF NOT EXISTS origins(item TEXT,source TEXT,first_seen TEXT,last_seen TEXT,payload TEXT,PRIMARY KEY(item,source));
CREATE INDEX IF NOT EXISTS origins_source ON origins(source,item);
CREATE TABLE IF NOT EXISTS citations(item TEXT,source TEXT,label TEXT,target TEXT,url TEXT,stamp TEXT,PRIMARY KEY(item,source,label,url));
CREATE INDEX IF NOT EXISTS referenced ON citations(target);
CREATE TABLE IF NOT EXISTS library(item TEXT PRIMARY KEY,stamp TEXT);
CREATE TABLE IF NOT EXISTS doc_numbers(item TEXT UNIQUE);
CREATE TABLE IF NOT EXISTS source_runs(id INTEGER PRIMARY KEY,source TEXT,stamp TEXT,ok INTEGER,received INTEGER,
 added INTEGER,spikes INTEGER,elapsed REAL,error TEXT,retry_at TEXT);
CREATE INDEX IF NOT EXISTS runs_source ON source_runs(source,stamp DESC);
CREATE VIRTUAL TABLE IF NOT EXISTS search USING fts5(id UNINDEXED, title, note, tokenize='unicode61');
CREATE TABLE IF NOT EXISTS nodes(id TEXT PRIMARY KEY,data TEXT);
CREATE TABLE IF NOT EXISTS edges(a TEXT,b TEXT,kind TEXT,reason TEXT,PRIMARY KEY(a,b,kind));
CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY,stamp TEXT,node TEXT,action TEXT,before TEXT,after TEXT);
CREATE TABLE IF NOT EXISTS feedback(id INTEGER PRIMARY KEY,stamp TEXT,day TEXT,card_id TEXT,node_id TEXT,
 action TEXT,note TEXT,lane TEXT,domain TEXT,UNIQUE(card_id,action));
CREATE TABLE IF NOT EXISTS feedback_effects(card TEXT,section TEXT,before TEXT,after TEXT,event INTEGER,
 PRIMARY KEY(card,section));
CREATE TABLE IF NOT EXISTS reviews(card TEXT PRIMARY KEY,stage INTEGER,day TEXT,due TEXT,result TEXT,previous INTEGER);
CREATE INDEX IF NOT EXISTS feedback_date ON feedback(day);
CREATE TABLE IF NOT EXISTS reports(kind TEXT,day TEXT,created TEXT,title TEXT,body TEXT,strategy TEXT,ids TEXT,
 PRIMARY KEY(kind,day));
CREATE TABLE IF NOT EXISTS cards(id TEXT PRIMARY KEY,day TEXT,strategy TEXT,data TEXT);
CREATE INDEX IF NOT EXISTS card_day ON cards(day);
CREATE TABLE IF NOT EXISTS jobs(task TEXT,slot TEXT,status TEXT,stamp TEXT,message TEXT,PRIMARY KEY(task,slot));
CREATE TABLE IF NOT EXISTS log(id INTEGER PRIMARY KEY,at TEXT,task TEXT,ok INTEGER,message TEXT);
CREATE TABLE IF NOT EXISTS calls(id INTEGER PRIMARY KEY,stamp TEXT,task TEXT,model TEXT,price REAL,
 tokens_in INTEGER,tokens_out INTEGER,cached INTEGER,status TEXT);
CREATE TABLE IF NOT EXISTS cache(k TEXT PRIMARY KEY,at TEXT,data TEXT);
"""


def dump(obj):
    return json.dumps(obj, ensure_ascii=False, allow_nan=False)


def uid(value):
    return hashlib.sha256(value.encode()).hexdigest()[:24]


def stamp():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds')


def now(settings):
    return dt.datetime.now(ZoneInfo(settings['tz']))


def iso(day):
    return day.date().isoformat()


@contextlib.contextmanager
def connect(write=False):
    db = sqlite3.connect(DB, timeout=25)
    db.row_factory = sqlite3.Row
    try:
        if write:
            db.execute('BEGIN IMMEDIATE')
        with db:
            yield db
    finally:
        db.close()


def get(db, k, default=None):
    row = db.execute('SELECT v FROM meta WHERE k=?', (k,)).fetchone()
    return json.loads(row[0]) if row else default


def put(db, k, v):
    db.execute('INSERT OR REPLACE INTO meta VALUES (?,?)', (k,dump(v)))


def config(db):
    return DEFAULT | get(db,'settings',{})


def log(db, task, message, ok=True):
    db.execute('INSERT INTO log(at,task,ok,message) VALUES(?,?,?,?)',(stamp(),task,int(ok),str(message)[:1000]))
    db.execute('DELETE FROM log WHERE id < (SELECT max(id)-3000 FROM log)')


def clean_url(value):
    value = str(value or '').strip()
    try:
        parts = up.urlsplit(value)
        if (parts.scheme not in ('https','http') or not parts.hostname or parts.username is not None
              or len(value)>2048 or parts.port==0 or re.search(r'[\x00-\x20\x7f\s<>"\\]', value)):
            return ''
        host=parts.hostname.lower().rstrip('.')
        if not host or host=='localhost' or host.endswith(('.local','.localhost','.internal','.home','.lan')):
            return ''
        try:
            if not ipaddress.ip_address(host).is_global:
                return ''
        except ValueError:
            if re.fullmatch(r'(?:0x[0-9a-f]+|[0-9]+)(?:\.(?:0x[0-9a-f]+|[0-9]+))*',host):
                return ''
        return value
    except ValueError:
        return ''


def item_key(db, url, repo_id=None):
    """A numeric ID outlives a rename. Reuse of an old URL must not hijack that ID."""
    alias = canonical(url)
    if not alias:
        return ""
    key = db.execute('SELECT item FROM aliases WHERE alias=?',(alias,)).fetchone()
    if type(repo_id) is int and repo_id>0 and alias.startswith('repo:'):
        numeric = 'github:' + str(repo_id)
        pinned = db.execute('SELECT item FROM aliases WHERE alias=?',(numeric,)).fetchone()
        if pinned:
            if key and key[0]!=pinned[0] and not db.execute(
                "SELECT 1 FROM aliases WHERE item=? AND alias LIKE 'github:%'",(key[0],)).fetchone():
                _consolidate(db,pinned[0],key[0])
            return pinned[0]
        if key and db.execute("SELECT 1 FROM aliases WHERE item=? AND alias LIKE 'github:%'",(key[0],)).fetchone():
            return uid(numeric)
    if key:
        return key[0]
    fallback = uid(alias)
    if db.execute('SELECT 1 FROM items WHERE id=?',(fallback,)).fetchone():
        # Legacy IDs sometimes represented an entire repository instead of a single file.
        return uid('doc:'+alias)
    return fallback


def _resolve(db,key):
    alias=db.execute("SELECT item FROM aliases WHERE alias=?",("legacy:"+key,)).fetchone()
    return alias[0] if alias else key


def _consolidate(db,key,prior):
    """A repository rename may have been discovered via a roundup before the API.

    Keep old report, card and node records byte-for-byte. Their links into the archive
    resolve through a permanent alias. Called only inside the enclosing merge transaction.
    """
    db.execute("UPDATE aliases SET item=? WHERE item=?",(key,prior))
    db.execute("INSERT OR REPLACE INTO aliases VALUES(?,?)",("legacy:"+prior,key))
    for row in list(db.execute("SELECT * FROM origins WHERE item=?",(prior,))):
        data=json.loads(row["payload"])
        if data:
            data["id"]=key
        db.execute("""INSERT INTO origins VALUES(?,?,?,?,?) ON CONFLICT(item,source) DO UPDATE SET
            first_seen=min(origins.first_seen,excluded.first_seen),last_seen=max(origins.last_seen,excluded.last_seen),
            payload=CASE WHEN (excluded.last_seen>origins.last_seen AND excluded.payload!='{}')
                OR origins.payload='{}' THEN excluded.payload ELSE origins.payload END""",
            (key,row["source"],row["first_seen"],row["last_seen"],dump(data)))
    db.execute("DELETE FROM origins WHERE item=?",(prior,))
    for table in ['observations','citations','library']:
        db.execute(f"UPDATE OR IGNORE {table} SET item=? WHERE item=?",(key,prior))
        db.execute(f"DELETE FROM {table} WHERE item=?",(prior,))
    db.execute("UPDATE items SET seen=min(seen,(SELECT seen FROM items WHERE id=?)) WHERE id=?",(prior,key))
    db.execute('DELETE FROM items WHERE id=?',(prior,))
    db.execute('DELETE FROM search WHERE rowid IN (SELECT rowid FROM doc_numbers WHERE item=?)',(prior,))
    db.execute('DELETE FROM doc_numbers WHERE item=?',(prior,))
    _index(db,key,[json.loads(r[0]) for r in db.execute(
        "SELECT payload FROM origins WHERE item=? AND payload!='{}'",(key,))])


def _record_origin(db, item, when):
    key, src = item['id'],item['source']
    old = db.execute('SELECT payload FROM origins WHERE item=? AND source=?',(key,src)).fetchone()
    prev = json.loads(old[0]) if old else {}
    if not item['note'] and prev.get('note'):
        item['note'] = prev['note']
    if src=='hn':
        history = set(prev.get('discussions',[])) | set(item.get('discussions',[]))
        history.update(x for x in (prev.get('via'),item.get('via')) if x)
        item['discussions'] = sorted(history)[-20:]
        if len(history)>1:
            item['signal'] += f' · {len(history)} 个讨论入口'
    alias = canonical(item['url'])
    db.execute('INSERT OR REPLACE INTO aliases VALUES(?,?)',(alias,key))
    if item.get("repo_id") and alias.startswith("repo:"):
        db.execute('INSERT OR REPLACE INTO aliases VALUES(?,?)',('github:'+str(item['repo_id']),key))
    db.execute("""INSERT INTO origins(item,source,first_seen,last_seen,payload) VALUES(?,?,?,?,?)
        ON CONFLICT(item,source) DO UPDATE SET last_seen=excluded.last_seen,payload=excluded.payload""",
        (key,src,when,when,dump(item)))
    for label,link in identity.source_links(item):
        if not clean_url(link) or len(link)>2048:
            continue
        db.execute("""INSERT INTO citations(item,source,label,target,url,stamp) VALUES(?,?,?,?,?,?)
            ON CONFLICT(item,source,label,url) DO UPDATE SET stamp=excluded.stamp""",
            (key,src,label,canonical(link),link,when))


def _index(db,key,docs):
    db.execute('INSERT OR IGNORE INTO doc_numbers(item) VALUES(?)',(key,))
    number = db.execute('SELECT rowid FROM doc_numbers WHERE item=?',(key,)).fetchone()[0]
    titles = " ".join(dict.fromkeys(i["title"] for i in docs))
    notes = " ".join(dict.fromkeys(i.get('note','') for i in docs))
    db.execute('INSERT OR REPLACE INTO search(rowid,id,title,note) VALUES(?,?,?,?)',
               (number,key,lexicon.document(titles),lexicon.document(notes)))


def _migrate_index(db):
    """Rebuild derived data once, without mutating nodes, settings, reports or feedback."""
    version=get(db,'index.version',0)
    if version>=3:
        return
    if version<2:
        db.execute('DELETE FROM search')
        for row in db.execute('SELECT id,updated,data FROM items'):
            item = json.loads(row['data'])
            _record_origin(db,item,row['updated'])
            db.execute('UPDATE origins SET first_seen=? WHERE item=? AND source=?',
                       (item['seen'],row['id'],item['source']))
            _index(db,row['id'],[item])
        db.execute("""INSERT OR IGNORE INTO origins(item,source,first_seen,last_seen,payload)
            SELECT item,source,min(stamp),max(stamp),'{}' FROM observations GROUP BY item,source""")
    for row in db.execute('SELECT id,seen FROM items ORDER BY rowid'):
        origins=list(db.execute("SELECT source,payload FROM origins WHERE item=? ORDER BY source",(row['id'],)))
        docs=[json.loads(r[1]) for r in origins if r[1]!='{}']
        if docs:
            merged=_combine(docs,[r[0] for r in origins])
            merged['seen']=row['seen']
            db.execute('UPDATE items SET data=? WHERE id=?',(dump(merged),row['id']))
    put(db,'index.version',3)


def _primary(docs):
    def score(d):
        return (not d.get("metadata_only"),bool(d.get('repo_id')), d.get('source') in ('github','github_old','arxiv','hf','deepseek'),
                d.get('kind') in ('paper','project','foundation'),bool(d.get('published')),
                min(1000,len(d.get('note',''))),d.get('source',''))
    return max(docs,key=score).copy()


def _combine(docs,keys):
    item = _primary(docs)
    item['sources'] = sorted(set(keys))
    known = {d['source']:d.get('family') or channels.family(d['source']) for d in docs}
    item['n_families'] = len({known.get(x,channels.family(x)) for x in keys})
    item['family'] = known[item['source']]
    item['event'] = identity.event(item)
    item['discussions'] = sorted(set(x for d in docs for x in d.get('discussions',[])))[:20]
    item['mentions'] = [{k:d[k] for k in ('source','source_name','url','via','extra','metric','signal','published')
                         if k in d} for d in docs]
    return item


def merge_items(db, source, rows, when):
    created = spikes = 0
    for raw in rows:
        url = clean_url(raw.get('url'))
        title = str(raw.get('title') or '').strip()[:450]
        if not url or not title or len(url)>2048:
            continue
        src = source['id']
        repo_id = raw.get('repo_id') if src in ('github','github_old','deepseek') else None
        if type(repo_id) is not int or repo_id<=0:
            repo_id = None
        key = item_key(db,url,repo_id)
        old = db.execute('SELECT seen,data FROM items WHERE id=?',(key,)).fetchone()
        first_seen = old['seen'] if old else when
        item = dict(raw,id=key,title=title,url=url,source=src,source_name=source['name'],
                    family=source.get('family',src) if source.get('custom') else channels.family(src),
                    seen=first_seen,kind=raw.get('kind') or source['kind'],repo_id=repo_id,
                    note=str(raw.get('note') or '')[:2600],metric=max(0,int(raw.get('metric') or 0)),
                    extra=clean_url(raw.get('extra')),via=clean_url(raw.get('via')))
        for field in ['published','domain','signal']:
            item[field] = str(item.get(field) or '')
        previous = db.execute("SELECT payload,last_seen FROM origins WHERE item=? AND source=?",(key,src)).fetchone()
        last = json.loads(previous[0]) if previous else {}
        comparable = bool(last) and (src!='hn' or last.get('via')==item['via']) and previous[1]!=when
        delta = item['metric']-last.get('metric',0) if comparable else 0
        item['growth'] = delta
        item['spike'] = bool(comparable and delta >= max(5,.25*last.get('metric',0)))
        if item['spike']:
            item['signal'] += f" · 同源较上次 +{delta}"
            spikes += 1
        _record_origin(db,item,when)
        origins = list(db.execute("SELECT source,payload FROM origins WHERE item=? ORDER BY source",(key,)))
        docs = [json.loads(r[1]) for r in origins if r[1]!='{}']
        merged = _combine(docs,[r[0] for r in origins])
        merged['seen'] = first_seen
        if not old:
            created += 1
        db.execute('INSERT OR REPLACE INTO observations VALUES(?,?,?,?)',(key,src,when,item['metric']))
        db.execute('INSERT OR REPLACE INTO items VALUES(?,?,?,?,?,?,?,?,?,?)',
                   (key,merged['url'],merged['title'],merged['source'],merged['kind'],first_seen,when,
                    merged['metric'],merged['growth'],dump(merged)))
        if (last.get('title'),last.get('note'))!=(item['title'],item['note']):
            _index(db,key,docs)
    return created,spikes


def _aliases(db):
    values = db.execute("""SELECT data FROM nodes WHERE id LIKE 'user-%' OR id IN
                           (SELECT node FROM events WHERE action='edit') ORDER BY id LIMIT 600""")
    return tuple((n['zh'],n['en'],*n['aliases']) for n in map(lambda r:json.loads(r[0]),values) if n.get('aliases') or n['en'])


def items(db,query='',source='',offset=0,*,kind='',lang='',mode='',order='',domain='',exact=False,limit=60):
    params, terms, hints = [], [], []
    base = ' FROM items i'
    if query.strip():
        expression,hints = lexicon.expand(query,_aliases(db),exact)
        if not expression:
            return dict(items=[],total=0,hints=[],offset=offset)
        base += ' JOIN search ON search.id=i.id'
        terms.append("search MATCH ? AND search.rank MATCH 'bm25(0.0,6.0,1.0)'")
        params.append(expression)
    if source:
        terms.append('i.id IN (SELECT item FROM origins WHERE source=?)')
        params.append(source)
    if kind:
        terms.append('i.kind=?')
        params.append(kind)
    if domain:
        terms.append("json_extract(i.data,'$.domain')=?")
        params.append(domain)
    if lang:
        terms.append("""i.id IN (SELECT o.item FROM origins o JOIN sources s ON s.id=o.source
                      WHERE json_extract(s.info,'$.lang')=?)""")
        params.append(lang)
    if mode=='multiple':
        terms.append("json_extract(i.data,'$.n_families')>=2")
    elif mode=='growth':
        terms.append("json_extract(i.data,'$.spike')=1")
    elif mode=='saved':
        terms.append('i.id IN (SELECT item FROM library)')
    elif mode=='cited':
        terms.append("i.id IN (SELECT a.item FROM aliases a JOIN citations c ON c.target=a.alias WHERE c.item<>a.item)")
    elif mode=='links':
        terms.append("""i.id IN (SELECT item FROM citations WHERE label IN
            ('文中提及','关联实现','所属仓库','相关链接','CLI 清单','core 清单','Koa 清单','Express 清单'))""")
    elif mode=='active':
        terms.append("i.id IN (SELECT item FROM origins WHERE source IN (SELECT id FROM sources WHERE enabled=1))")
    where = base + (' WHERE '+' AND '.join(terms) if terms else '')
    total = db.execute('SELECT count(*)'+where,params).fetchone()[0]
    sort = {"recent":"i.seen DESC","published":"json_extract(i.data,'$.published') DESC",
            "growth":"i.growth DESC","multiple":"json_extract(i.data,'$.n_families') DESC"}.get(order)
    sort = sort or ('search.rank' if query.strip() else 'i.seen DESC')
    rows = db.execute('SELECT i.data,EXISTS(SELECT 1 FROM library WHERE item=i.id) AS saved'+where+
        f' ORDER BY {sort},i.seen DESC,i.id LIMIT ? OFFSET ?',params+[max(1,min(limit,100)),offset])
    return dict(items=[json.loads(r[0]) | dict(saved=bool(r[1])) for r in rows],
                total=total,hints=hints,offset=offset)


def evidence(db,key):
    key=_resolve(db,key)
    row = db.execute('SELECT data FROM items WHERE id=?',(key,)).fetchone()
    if not row:
        raise ValueError("未找到这条资料")
    item = json.loads(row[0])
    history = []
    for origin in db.execute('SELECT * FROM origins WHERE item=? ORDER BY first_seen,source',(key,)):
        data = json.loads(origin['payload'])
        points = [dict(r) for r in db.execute("""SELECT stamp,metric FROM observations
            WHERE item=? AND source=? ORDER BY stamp DESC LIMIT 40""",(key,origin['source']))]
        history.append(dict(source=origin['source'],info=data,first=origin['first_seen'],
                            latest=origin['last_seen'],points=points[::-1]))
    incoming = [dict(r) for r in db.execute("""SELECT DISTINCT i.id,i.title,i.url,c.label,c.source
        FROM aliases a JOIN citations c ON c.target=a.alias JOIN items i ON i.id=c.item
        WHERE a.item=? AND c.item<>a.item ORDER BY c.stamp DESC LIMIT 24""",(key,))]
    links = [dict(r) for r in db.execute("""SELECT c.label,c.url,c.source,a.item AS id,i.title
        FROM citations c LEFT JOIN aliases a ON a.alias=c.target LEFT JOIN items i ON i.id=a.item
        WHERE c.item=? ORDER BY c.stamp DESC,c.source LIMIT 60""",(key,))]
    return dict(item=item,history=history,incoming=incoming,links=links,
                saved=bool(db.execute('SELECT 1 FROM library WHERE item=?',(key,)).fetchone()))


def detour(db):
    """Choose fields first, then documents; never access knowledge, activity or preference tables."""
    rows = db.execute("""WITH bag AS (SELECT id, json_extract(data,'$.domain') field FROM items
        WHERE source IN (SELECT id FROM sources WHERE enabled=1) AND length(json_extract(data,'$.note'))>=45),
        picked AS (SELECT id,row_number() OVER (PARTITION BY field ORDER BY random()) n FROM bag)
        SELECT data,EXISTS(SELECT 1 FROM library WHERE item=i.id) FROM items i
        JOIN picked ON picked.id=i.id WHERE n=1 ORDER BY random() LIMIT 3""")
    return dict(items=[json.loads(r[0])|dict(saved=bool(r[1])) for r in rows])


def save_item(db,key,saved):
    key=_resolve(db,key)
    if type(saved) is not bool or not db.execute('SELECT 1 FROM items WHERE id=?',(key,)).fetchone():
        raise ValueError("请检查资料与收藏状态")
    if saved:
        db.execute("INSERT OR IGNORE INTO library VALUES(?,?)",(key,stamp()))
    else:
        db.execute("DELETE FROM library WHERE item=?",(key,))
    return saved


def nodes(db):
    return [json.loads(r[0]) for r in db.execute('SELECT data FROM nodes ORDER BY id')]


def node(db, key):
    row = db.execute('SELECT data FROM nodes WHERE id=?',(key,)).fetchone()
    return json.loads(row[0]) if row else None


def blank(key):
    return dict(id=key,zh='',en='',aliases=[],domain='',description='',prereqs=[],related=[],projects=[],
                url='',published='',seed=False,level=0,interest=0,confidence=0.,evidence='',first_seen='',
                last_seen='',applications='')


def save_node(db,n,action,before=None):
    if not n.get('zh'):
        raise ValueError('请输入概念名称')
    db.execute('INSERT OR REPLACE INTO nodes VALUES(?,?)',(n['id'],dump(n)))
    db.execute('INSERT INTO events(stamp,node,action,before,after) VALUES(?,?,?,?,?)',
               (stamp(),n['id'],action,dump(before),dump(n)))


def edit_node(db,params):
    key = params.get('id') or 'user-' + uid(str(params.get('zh','')) + stamp())
    before = node(db,key)
    if params.get('id') and not before:
        raise ValueError('节点不存在')
    n = (before or blank(key)).copy()
    for k in ['zh','en','domain','description','evidence','applications','url']:
        if k in params:
            n[k] = str(params[k]).strip()[:3000]
    n['url'] = clean_url(n['url'])
    for k in ['level','interest']:
        if k in params:
            if type(params[k]) is not int or not 0<=params[k]<=5:
                raise ValueError('熟悉度和兴趣必须在 0 到 5 之间')
            n[k] = params[k]
    for k in ['aliases','related','prereqs','projects']:
        if k in params:
            if not isinstance(params[k],list) or any(not isinstance(v,str) for v in params[k]):
                raise ValueError('关联或别名必须是数组')
            n[k] = list(dict.fromkeys(params[k][:80]))
            if k in ('related','prereqs'):
                kind = 'prerequisite' if k=='prereqs' else k
                db.execute('DELETE FROM edges WHERE a=? AND kind=?',(key,kind))
                put(db, 'edited/'+key+'/'+kind, True)
                for target in n[k]:
                    if not node(db,target) or target==key:
                        raise ValueError('无效关联')
                    db.execute('INSERT OR REPLACE INTO edges VALUES(?,?,?,?)',(key,target,kind,'手动设置'))
    if 'level' in params and (not before or before['level'] != n['level']):
        n['confidence'] = 1. if n['level'] else 0.
        n['evidence'] = n['evidence'] or ('本人自评' if n['level'] else '')
        if n['level']:
            n['first_seen'] = n['first_seen'] or stamp()
            n['last_seen'] = stamp()
    save_node(db,n,'edit',before)
    return n


def init():
    import feeds, catalog
    DATA.mkdir(parents=True,exist_ok=True,mode=0o700)
    with connect() as db:
        db.execute('PRAGMA journal_mode=WAL')
        db.executescript(SCHEMA)
        if not get(db,'installed'):
            put(db,'installed',stamp())
        # A program upgrade must not silently opt an existing installation into new network sources.
        fresh=db.execute("SELECT 1 FROM sources LIMIT 1").fetchone() is None
        for src in feeds.SOURCES:
            db.execute('INSERT INTO sources(id,info,enabled) VALUES(?,?,?) ON CONFLICT(id) DO UPDATE SET info=excluded.info',
                       (src['id'],dump(src),int(fresh and src['enabled'])))
        _migrate_index(db)
        for raw in catalog.catalog():
            n = blank(raw['id']) | raw
            n.update(level=0,interest=4 if n['seed'] else 0,confidence=0,
                     evidence='内置示例方向，未自评理解程度' if n['seed'] else '')
            db.execute('INSERT OR IGNORE INTO nodes VALUES(?,?)',(n['id'],dump(n)))
        for e in catalog.edges():
            if get(db, 'edited/'+e['source']+'/'+e['type']):
                continue
            db.execute('INSERT OR IGNORE INTO edges VALUES(?,?,?,?)',(e['source'],e['target'],e['type'],e['reason']))


def sources(db):
    """Per-source last check plus a seven-day window. An unchecked source has no success rate."""
    since = (dt.datetime.now(dt.timezone.utc)-dt.timedelta(days=7)).isoformat()
    summary = {r[0]:dict(attempts=r[1],success=r[2],received=r[3],added=r[4],seconds=round(r[5],1))
        for r in db.execute("""SELECT source,count(*),sum(ok),sum(received),sum(added),avg(elapsed)
                           FROM source_runs WHERE stamp>=? GROUP BY source""",(since,))}
    result = []
    for r in db.execute('SELECT * FROM sources ORDER BY rowid'):
        history = db.execute("""SELECT ok,stamp,received,added,elapsed,retry_at FROM source_runs
            WHERE source=? ORDER BY stamp DESC,id DESC LIMIT 8""",(r['id'],)).fetchall()
        streak = next((i for i,v in enumerate(history) if v[0]),len(history))
        last = dict(history[0]) if history else {}
        result.append(json.loads(r['info']) | dict(enabled=bool(r['enabled']),last_ok=r['last_ok'],
            last_error=r['last_error'],count=r['count'],recent=summary.get(r['id']),check=last,
            retry_at=last.get('retry_at',''),failures=streak))
    return result


def actions(db,key):
    return [r[0] for r in db.execute('SELECT action FROM feedback WHERE card_id=? ORDER BY id',(key,))]


FAMILIARITY = {'first':1,'heard':1,'understand':2,'master':4}
GROUPS = {'familiar':set(FAMILIARITY),'value':{'valuable','not_now'},'surprise':{'unexpected','expected'},
          'similar':{'more','dislike'},'association':{'valid_link','invalid_link'}}
ACTIONS = set().union(*GROUPS.values()) | {'star','study','later','read','impact','correct','farther'}


def feedback(db,params):
    key, action = params.get('card_id'),params.get('action')
    row = db.execute('SELECT data FROM cards WHERE id=?',(key,)).fetchone()
    if not row or action not in ACTIONS:
        raise ValueError('无效反馈')
    card = json.loads(row[0])
    before = node(db,card['node_id'])
    n = before.copy()
    note = str(params.get('note') or '').strip()[:1500]
    current = actions(db,key)
    group = next((k for k,v in GROUPS.items() if action in v),action)
    remove = GROUPS.get(group,{action})
    active = params.get('selected',action not in current or action in ('correct','impact'))
    if type(active) is not bool:
        raise ValueError('请选择是否保留反馈')
    if (not active and action not in current) or (active and action in current and action not in ('correct','impact')):
        return current
    # Only undo the fields written by this card. A later manual assessment takes priority.
    effect = db.execute('SELECT before,after,event FROM feedback_effects WHERE card=? AND section=?',(key,group)).fetchone()
    superseded = False
    if effect:
        prior,after = json.loads(effect[0]),json.loads(effect[1])
        later = db.execute("""SELECT 1 FROM events WHERE node=? AND id>? AND
            (action='edit' OR (action IN ('first','heard','understand','master','correct','undo') AND ?='familiar')
             OR (action='impact' AND ?='impact')) LIMIT 1""",(n['id'],effect[2],group,group)).fetchone()
        superseded = later or any(n[k]!=v for k,v in after.items())
        if not superseded:
            n.update(prior)
        db.execute('DELETE FROM feedback_effects WHERE card=? AND section=?',(key,group))
    db.executemany('DELETE FROM feedback WHERE card_id=? AND action=?',[(key,x) for x in remove])
    if not active:
        if n!=before:
            save_node(db,n,'undo',before)
        return actions(db,key)

    original = n.copy()
    when = stamp()
    local_day = iso(now(config(db)))
    if action=='correct' or (action in FAMILIARITY and not superseded):
        level = params.get('level',n['level']) if action=='correct' else FAMILIARITY[action]
        if type(level) is not int or not 0<=level<=5:
            raise ValueError('无效理解程度')
        # A before-reading answer does not erase stronger existing evidence.
        if action=='correct' or level>=n['level']:
            n.update(level=level,last_seen=when,first_seen=n['first_seen'] or when,confidence=1. if level else 0.,
                     evidence=note or {'first':'本人确认第一次听说','heard':'本人表示以前听说过',
                        'understand':'本人自评了解概念','master':'本人自评掌握，按可应用记录','correct':'本人更正'}.get(action))
    if action=='impact' and not superseded:
        n['applications'] = (n['applications'] + '\n' + local_day + ' ' + (note or '本人标注影响了决策')).strip()
    if n!=before:
        save_node(db,n,action,before)
    if original!=n and group in ('familiar','impact'):
        fields = {k:n[k] for k in n if n[k]!=original[k]}
        event = db.execute('SELECT max(id) FROM events WHERE node=?',(n["id"],)).fetchone()[0]
        db.execute('INSERT OR REPLACE INTO feedback_effects VALUES(?,?,?,?,?)',
                   (key,group,dump({k:original[k] for k in fields}),dump(fields),event))
    db.execute('INSERT OR REPLACE INTO feedback(stamp,day,card_id,node_id,action,note,lane,domain) VALUES(?,?,?,?,?,?,?,?)',
               (when,local_day,key,n['id'],action,note,card['lane'],card['domain']))
    return actions(db,key)


def review(db,key,result):
    if result not in ('again','recalled','apply') or 'study' not in actions(db,key):
        raise ValueError('请先把这张卡加入深入研究')
    today = now(config(db)).date()
    old = db.execute('SELECT stage,day,previous FROM reviews WHERE card=?',(key,)).fetchone()
    prior = (old['previous'] if old['day']==today.isoformat() else old['stage']) if old else 0
    stage = 0 if result=='again' else min(5,prior+(2 if result=='apply' else 1))
    due = today + dt.timedelta(days=(1,3,7,14,30,60)[stage])
    db.execute('INSERT OR REPLACE INTO reviews VALUES(?,?,?,?,?,?)',
               (key,stage,today.isoformat(),due.isoformat(),result,prior))
    return due.isoformat()


def review_queue(db):
    today = now(config(db)).date().isoformat()
    out = []
    for r in db.execute("""SELECT card_id,feedback.day started,reviews.* FROM feedback
             LEFT JOIN reviews ON card_id=card WHERE action='study' ORDER BY coalesce(due,feedback.day)"""):
        due = r["due"] or (dt.date.fromisoformat(r["started"])+dt.timedelta(days=1)).isoformat()
        out.append(dict(id=r['card_id'],stage=r['stage'] or 0,due=due,ready=due<=today,result=r['result']))
    return out
