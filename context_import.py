"""Bounded local preview sessions. No persistent chat writes until an exact preview is confirmed."""
from __future__ import annotations
import contextlib
import datetime as dt
import json
import secrets
import sqlite3
import tempfile
import threading
import time

import context_formats as fmt
import context_store as private
import store as st

EXPIRY=30*60
CAPACITY=3
MAX_CHUNK=1024*1024
LOCK=threading.Lock()
SESSIONS={}
LOADING=threading.BoundedSemaphore(1)


def _expires():
    return time.monotonic()+EXPIRY


def _check_strings(items):
    if not isinstance(items,list) or len(items)>2000 or not all(
            isinstance(item,str) and len(item)==40 for item in items):
        raise ValueError("会话选择超出范围，请按标题或日期缩小范围")
    return items


class Draft:
    def __init__(self,kind):
        with st.connect() as db:
            self.zone=st.ZoneInfo(st.config(db)['tz'])
        self.names,terms=private.catalog()
        self.tag=private.matcher(terms)
        # Empty filename requests a private temporary SQLite database, deleted when closed.
        self.db=sqlite3.connect("",check_same_thread=False)
        self.db.row_factory=sqlite3.Row
        self.db.executescript("""
          PRAGMA journal_mode=MEMORY;
          PRAGMA cache_size=-8192;
          CREATE TABLE draft(mid TEXT PRIMARY KEY,thread TEXT,title TEXT,position INTEGER,at TEXT,
              day_start TEXT,role TEXT,who TEXT,body TEXT,masked INTEGER,tags TEXT,intent TEXT);
          CREATE INDEX thread_rows ON draft(thread,role,who);
          CREATE INDEX sender_rows ON draft(who);
          CREATE TABLE actors(who TEXT PRIMARY KEY,label TEXT,hint TEXT,owner INTEGER);
          CREATE TABLE picked(mid TEXT PRIMARY KEY);
          CREATE TABLE eligible(mid TEXT PRIMARY KEY,reason TEXT);
          CREATE TABLE matching(thread TEXT PRIMARY KEY,title TEXT,num INTEGER,latest TEXT,selected INTEGER);
        """)
        self.reader=fmt.Reader(self.receive,kind,str(self.zone))
        self.key=secrets.token_urlsafe(30)
        self.cancelled=threading.Event()
        self.confirming=False
        self.expires=_expires()
        self.lock=threading.Lock()
        self.files=0
        self.size=0
        self.revision=None
        self.reviewed=False
        self.mode="topics"
        self.duplicates=0
        self.titles={}
        self.people=set()

    def receive(self,mid,source,thread,title,position,at,role,who,label,hint,owner,body):
        if self.cancelled.is_set():
            raise fmt.FormatError("已取消本次预览")
        if thread not in self.titles:
            if len(self.titles)>=50_000:
                raise fmt.FormatError("单批超过 5 万个会话，请拆分后再试")
            self.titles[thread]=private.mask(title)
        safe_title,n=self.titles[thread]
        if role=="participant" and who not in self.people:
            if len(self.people)>=50_000:
                raise fmt.FormatError("发言人过多，请先缩小聊天范围")
            self.people.add(who)
            self.db.execute("INSERT OR IGNORE INTO actors VALUES(?,?,?,?)",
                            (who,private.mask(label)[0],hint,owner))
        text,m=private.mask(body)
        if not text:
            self.reader.skipped+=1
            return
        day_start=""
        if at:
            local=dt.datetime.fromisoformat(at).astimezone(self.zone)
            day_start=local.replace(hour=0,minute=0,second=0,microsecond=0).astimezone(fmt.UTC).isoformat()
        is_reply=role=="assistant"
        # Delay any concept analysis of group messages until an identity is explicitly chosen.
        tags=st.dump([] if is_reply else self.tag(text)) if role!="participant" else None
        intent="reply" if is_reply else "" if role=="participant" else "visit" if role=="visit" else private.intent(text)
        saved=self.db.execute("INSERT OR IGNORE INTO draft VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                (mid,thread,safe_title,position,at,day_start,role,who,text,n+m,tags,intent))
        if not saved.rowcount:
            self.duplicates+=1

    def append(self,stream,suffix,size):
        if self.files>=100 or self.size+size>fmt.MAX_FILE:
            raise ValueError("一次最多选择 100 个文件，合计不超过 4 GiB")
        self.files+=1
        self.size+=size
        self.revision=None
        self.reviewed=False
        self.reader.read(stream,suffix)
        self.db.commit()

    def actors(self,q=""):
        if not isinstance(q,str) or len(q)>120:
            raise ValueError("请输入发言人昵称或编号末四位")
        return [dict(r) for r in self.db.execute("""SELECT a.*,
            (SELECT count(*) FROM draft WHERE who=a.who) AS count FROM actors a
            WHERE instr(lower(a.label),lower(?)) OR instr(a.hint,?) OR a.who=?
            ORDER BY owner DESC,count DESC,who LIMIT 150""",(q,q,q))]

    def info(self):
        r=self.reader
        counts=dict(self.db.execute("""SELECT count(*) AS messages,count(DISTINCT thread) AS threads,
           sum(role='assistant') AS replies,sum(role='me') AS own,sum(role='visit') AS visits,
           count(DISTINCT who) AS identities,
           min(nullif(at,'')) AS first,max(at) AS latest FROM draft""").fetchone())
        return dict(token=self.key,platform=r.platform,files=self.files,counts=counts,actors=self.actors(),
            actor_count=len(self.people),skipped=r.skipped,ignored_files=r.ignored_files,truncated=r.truncated,
            duplicates=self.duplicates,missing_dates=r.missing_dates,invalid_threads=r.invalid_threads,
            fallbacks=r.fallbacks,browser_skips=dict(r.browser_skips),ttl=EXPIRY//60)

    def page(self,p):
        if not self.reviewed:
            raise ValueError("请先核对发言身份与导入范围")
        offset=p.get("offset",0)
        if type(offset) is not int or not 0<=offset<=50_000:
            raise ValueError("会话页码无效")
        rows=[dict(r) for r in self.db.execute(
            "SELECT * FROM matching ORDER BY latest DESC,title,thread LIMIT 25 OFFSET ?",(offset,))]
        return dict(threads=rows,offset=offset,total=self.db.execute("SELECT count(*) FROM matching").fetchone()[0])

    def compare(self):
        additions=upgrades=duplicates=0
        cursor=self.db.execute("SELECT mid FROM picked")
        with private.connect() as db:
            while True:
                chunk=cursor.fetchmany(1000)
                if not chunk:
                    break
                keys=[row[0] for row in chunk]
                existing=dict(db.execute("""SELECT mid,max(body!='') FROM entries WHERE
                    mid IN (SELECT value FROM json_each(?)) GROUP BY mid""",(st.dump(keys),)))
                additions+=len(keys)-len(existing)
                for has_body in existing.values():
                    if not has_body and self.mode=="text":
                        upgrades+=1
                    else:
                        duplicates+=1
        return dict(added=additions,upgraded=upgrades,duplicates=duplicates)

    def preview(self,p):
        self.revision=None
        self.reviewed=False
        self.mode=p.get("mode","topics")
        sender=p.get("sender","")
        if self.mode not in ("topics","text") or type(p.get("replies",False)) is not bool:
            raise ValueError("请选择保存范围")
        if self.people:
            if not isinstance(sender,str) or sender not in self.people:
                raise ValueError("请先确认哪位发言人是你本人")
            for r in self.db.execute("SELECT mid,body FROM draft WHERE who=? AND tags IS NULL",(sender,)):
                self.db.execute("UPDATE draft SET tags=?,intent=? WHERE mid=?",
                                (st.dump(self.tag(r["body"])),private.intent(r["body"]),r["mid"]))
        elif sender:
            raise ValueError("文件里没有这位发言人")
        browsing=self.reader.platform=="browser"
        allow_replies=(self.mode=="text" and p.get("replies",False) and not self.people
                       and self.reader.platform not in ("browser","notes"))
        if p.get("replies") and not allow_replies:
            raise ValueError("只有明确选择保存 AI 对话文本时可以保留回复")
        after,before=private.window(p,self.zone)
        query=p.get("query","")
        if not isinstance(query,str) or len(query)>150:
            raise ValueError("筛选限 150 字以内")
        selection=p.get('selection','exclude')
        if selection not in ("include","exclude"):
            raise ValueError("会话范围无效")
        ids=_check_strings(p.get('ids',[]))
        omit=_check_strings(p.get('omit',[]))
        skip_masked=p.get('skip_masked',False)
        if type(skip_masked) is not bool or len(ids)+len(omit)>3400:
            raise ValueError("排除条目过多，请按日期分批导入")
        scope="d.role='participant' AND d.who=?" if self.people else "d.role='visit'" if browsing else "d.role='me'"
        params=[sender] if self.people else []
        dates=[]
        if after:
            dates.append("d.at>=?")
            params.append(after)
        if before:
            dates.append("d.at!='' AND d.at<?")
            params.append(before)
        if dates:
            scope+=" AND "+" AND ".join(dates)
        if browsing and query.strip():
            # One matching page must not bring along the rest of a site's history.
            scope+=" AND (instr(lower(d.title),lower(?)) OR instr(lower(d.body),lower(?)))"
            params.extend([query.strip(),query.strip()])
        self.db.execute("DELETE FROM picked")
        self.db.execute("DELETE FROM eligible")
        self.db.execute("DELETE FROM matching")
        # A matching thread includes all own messages in the selected date range. Never select a
        # conversation just because someone else in it, or the assistant, used a search term.
        flag="IN" if selection=="include" else "NOT IN"
        self.db.execute(f"""INSERT INTO matching SELECT d.thread,max(d.title),count(*),max(d.at),
            d.thread {flag} (SELECT value FROM json_each(?))
            FROM draft d WHERE {scope} GROUP BY d.thread
            HAVING max(instr(lower(d.title),lower(?))>0 OR instr(lower(d.body),lower(?))>0)""",
            [st.dump(ids)]+params+[query.strip(),query.strip()])
        visible=scope
        if allow_replies:
            visible="d.role IN ('me','assistant')"
            if dates:
                visible+=" AND "+" AND ".join(dates)
        self.db.execute(f"""INSERT INTO eligible SELECT d.mid,CASE
              WHEN d.mid IN (SELECT value FROM json_each(?)) THEN 'manual'
              WHEN ? AND d.masked>0 THEN 'masked'
              WHEN ? AND d.tags='[]' THEN 'unmatched' ELSE '' END
            FROM draft d JOIN matching m ON d.thread=m.thread WHERE m.selected=1 AND {visible}""",
            [st.dump(omit),skip_masked,self.mode=="topics"]+params)
        self.db.execute("INSERT INTO picked SELECT mid FROM eligible WHERE reason=''")
        excluded=dict(self.db.execute("SELECT reason,count(*) FROM eligible WHERE reason!='' GROUP BY reason"))
        info=dict(self.db.execute("""SELECT count(*) AS messages,count(DISTINCT d.thread) AS conversations,
            coalesce(sum(d.masked>0),0) AS masked,coalesce(sum(d.role='assistant'),0) AS replies
            FROM draft d JOIN picked k USING(mid)""").fetchone())
        info.update(self.compare())
        info.update(omitted=excluded.get("unmatched",0),manual=excluded.get("manual",0),
                    skipped_masked=excluded.get("masked",0))
        topics=[self.names[r[0]]|dict(count=r[1]) for r in self.db.execute(
            """SELECT j.value,count(*) AS n FROM draft d JOIN picked k USING(mid),json_each(d.tags) j
              GROUP BY j.value ORDER BY n DESC,j.value LIMIT 20""") if r[0] in self.names]
        self.db.commit()
        self.revision=secrets.token_urlsafe(24) if info["messages"] else None
        self.reviewed=True
        samples=self.samples({})
        return dict(review=self.revision,mode=self.mode,counts=info,items=samples["items"],topics=topics,
                    **self.page(p))

    def samples(self,p):
        if not self.reviewed:
            raise ValueError("请先核对发言身份与导入范围")
        thread=p.get("thread","")
        offset=p.get("offset",0)
        if not isinstance(thread,str) or type(offset) is not int or not 0<=offset<=500_000:
            raise ValueError("请选择有效会话")
        if thread:
            # Always reapply the identity, date and conversation filters, even with a guessed thread ID.
            query="""FROM draft d JOIN eligible k USING(mid) WHERE d.thread=?"""
            args=[thread]
            order="d.position,d.mid"
            limit=10
            length=fmt.MAX_TEXT
        else:
            query="""FROM draft d JOIN eligible k USING(mid) WHERE k.reason IN ('','unmatched')"""
            args=[]
            order="d.at DESC,d.position DESC"
            limit=6
            length=360
        count=self.db.execute("SELECT count(*) "+query,args).fetchone()[0]
        rows=self.db.execute("""SELECT d.mid,d.thread,d.title,d.role,d.at,d.masked,
            substr(d.body,1,?) AS excerpt,d.tags,k.reason """+query+" ORDER BY "+order+" LIMIT ? OFFSET ?",
            [length]+args+[limit,offset])
        return dict(items=[dict(r)|dict(tags=[self.names[x]["name"] for x in json.loads(r["tags"]) if x in self.names])
                           for r in rows],offset=offset,total=count,size=limit)

    def confirm(self,p):
        if not self.revision or p.get("review")!=self.revision or p.get("confirm") is not True:
            raise ValueError("预览已更改，请重新核对后再确认")
        with LOCK:
            if self.cancelled.is_set():
                raise ValueError("本次预览已取消")
            self.confirming=True
        try:
            rows=self.db.execute("SELECT d.* FROM draft d JOIN picked k USING(mid) ORDER BY d.rowid")
            return private.write(rows,self.reader.platform,self.mode)
        finally:
            self.confirming=False

    def close(self):
        self.db.close()
        self.reader.emit=None
        self.titles.clear()
        self.people.clear()


def reap():
    """Called by the existing HTTP server while running, even if a tab was closed abruptly."""
    with LOCK:
        now=time.monotonic()
        for k,d in list(SESSIONS.items()):
            if now>d.expires and d.lock.acquire(False):
                try:
                    SESSIONS.pop(k)
                    d.close()
                finally:
                    d.lock.release()


def _forget(d):
    with LOCK:
        if SESSIONS.pop(d.key,None):
            d.close()


def begin(kind):
    if not isinstance(kind,str) or kind not in fmt.FORMATS:
        raise ValueError("请选择支持的导入类型")
    reap()
    with LOCK:
        if len(SESSIONS)>=CAPACITY:
            raise ValueError("待确认的预览过多，请先取消其他预览或在 30 分钟后重试")
        draft=Draft(kind)
        SESSIONS[draft.key]=draft
    return dict(token=draft.key,ttl=EXPIRY//60)


def discard(key):
    """Also cancel a running upload or review. Its owner releases the temporary DB on exit."""
    with LOCK:
        draft=SESSIONS.get(key) if isinstance(key,str) else None
        if not draft:
            return dict(ok=True)
        if draft.confirming:
            raise ValueError("已确认保存，请在导入记录中撤销")
        draft.cancelled.set()
        if draft.lock.acquire(False):
            try:
                SESSIONS.pop(key)
                draft.close()
            finally:
                draft.lock.release()
        else:
            draft.db.interrupt()
    return dict(ok=True)


@contextlib.contextmanager
def _using(key):
    reap()
    with LOCK:
        if not isinstance(key,str) or key not in SESSIONS:
            raise ValueError("预览已过期或已撤销，请重新选择文件")
        draft=SESSIONS[key]
        if draft.cancelled.is_set():
            raise ValueError("本次预览已取消")
        if not draft.lock.acquire(False):
            raise ValueError("正在处理上一步，请稍后重试")
        draft.expires=_expires()
    try:
        yield draft
    finally:
        with LOCK:
            if draft.cancelled.is_set() and SESSIONS.pop(key,None):
                draft.close()
            draft.expires=_expires()
            draft.lock.release()


def upload(stream,size,suffix,kind,token=None):
    if type(size) is not int or not 0<size<=fmt.MAX_FILE or suffix not in fmt.SUFFIXES:
        raise ValueError("请选择支持的文件，单批合计不超过 4 GiB")
    if not LOADING.acquire(False):
        raise ValueError("另一个文件正在解析，请稍后重试")
    try:
        if not token:
            token=begin(kind)['token']
        with _using(token) as draft:
            try:
                if draft.reader.kind!=kind:
                    raise ValueError("同一批次的平台选择必须一致")
                if draft.files>=100 or size+draft.size>fmt.MAX_FILE:
                    raise ValueError("一次最多选择 100 个文件，合计不超过 4 GiB")
                # On macOS the temporary upload has no persistent directory entry.
                with tempfile.TemporaryFile() as source:
                    remain=size
                    while remain:
                        if draft.cancelled.is_set():
                            raise ValueError("已取消本次预览")
                        chunk=stream.read(min(remain,MAX_CHUNK))
                        if not chunk:
                            raise ValueError("文件读取中断，请重新选择")
                        source.write(chunk)
                        remain-=len(chunk)
                    source.seek(0)
                    if draft.cancelled.is_set():
                        raise ValueError("已取消本次预览")
                    draft.append(source,suffix,size)
                if draft.cancelled.is_set():
                    raise ValueError("已取消本次预览")
                return draft.info()
            except Exception:
                _forget(draft)
                raise
    finally:
        LOADING.release()


def action(name,p):
    if name=="status":
        reap()
        with LOCK:
            return dict(busy=bool(SESSIONS))
    if name=="begin":
        return begin(p.get("format","auto"))
    if name=="discard":
        return discard(p.get("token"))
    if name in ("review","page","actors","samples","confirm"):
        with _using(p.get('token')) as draft:
            if not draft.files:
                raise ValueError("请先选择用于预览的文件")
            if name=="actors":
                return dict(actors=draft.actors(p.get("q","")))
            if name=="page":
                return draft.page(p)
            if name=="samples":
                return draft.samples(p)
            if name=="review":
                return draft.preview(p)
            result=draft.confirm(p)
            _forget(draft)
            return result
    return private.dispatch(name,p)
