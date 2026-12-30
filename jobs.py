"""Run one job at a time. Checkpoints are committed after each source."""
import collections
import contextlib
import datetime as dt
from concurrent.futures import ThreadPoolExecutor, as_completed
import fcntl
import json
import os
from pathlib import Path
import shutil
import sqlite3
import threading
import time
import traceback
import store as st
import reporting
import feeds


def eligible_source(src, at, manual=False):
    retry = src.get("retry_at")
    if retry and dt.datetime.fromisoformat(retry) > at:
        return False
    if manual or not src['last_ok'] or src.get('last_error'):
        return True
    elapsed = (at-dt.datetime.fromisoformat(src['last_ok'])).total_seconds()
    return elapsed >= 3600*src.get("interval",2)-120


def _retry_after(exc,failures):
    delay = min(24*3600,900*2**min(failures,7))
    if isinstance(exc,feeds.FetchError):
        if exc.status in (401,403,404,410):
            delay = max(delay,24*3600)
        if exc.status == 429:
            delay = max(delay,3600*4)
        delay = max(delay,min(exc.wait,30*86400))
    return delay


def collect(manual=True, only=None):
    when = st.stamp()
    at = dt.datetime.fromisoformat(when)
    with st.connect() as db:
        enabled = [src for src in st.sources(db) if src['enabled'] and (not only or src['id'] in only)]
        sources = [src for src in enabled if eligible_source(src,at,manual)]
    if not enabled:
        raise ValueError('请先启用至少一个来源')
    if not sources:
        if not only:
            with st.connect(True) as db:
                st.put(db,'last_collect',when)
        return '当前没有到期的来源，已保留各来源的重试时间'

    def fetch(src):
        since = dt.datetime.fromisoformat(src['last_ok']) if src['last_ok'] else None
        src['_start'] = time.monotonic()
        return feeds.collect(src,since)

    def record(db,src,ok,n=0,added=0,spikes=0,error='',retry=''):
        elapsed = round(time.monotonic()-src['_start'],3)
        db.execute("""INSERT INTO source_runs(source,stamp,ok,received,added,spikes,elapsed,error,retry_at)
                      VALUES(?,?,?,?,?,?,?,?,?)""",(src['id'],when,ok,n,added,spikes,elapsed,error,retry))

    added = spikes = ok = 0
    with ThreadPoolExecutor(max_workers=4) as pool:
        tasks = {pool.submit(fetch,src):src for src in sources}
        for f in as_completed(tasks):
            src = tasks[f]
            name,key = src['name'],src['id']
            try:
                rows = f.result()
                with st.connect(True) as db:
                    new,growth = st.merge_items(db,src,rows,when)
                    db.execute("""UPDATE sources SET last_ok=?,last_error='',count=
                               (SELECT COUNT(*) FROM origins WHERE source=?) WHERE id=?""",(when,key,key))
                    record(db,src,True,len(rows),new,growth)
                    st.log(db,'source',f'{name} · 返回 {len(rows)} 条，新增 {new} 条，快速增长 {growth} 条')
                ok += 1
                added += new
                spikes += growth
                print(name,len(rows),new,flush=True)
            except Exception as exc:
                error = f'{type(exc).__name__} {str(exc)[:180]}'
                retry_at = dt.datetime.now(dt.timezone.utc)+dt.timedelta(seconds=_retry_after(exc,src['failures']))
                with st.connect(True) as db:
                    db.execute('UPDATE sources SET last_error=? WHERE id=?',(error,key))
                    record(db,src,False,error=error,retry=retry_at.isoformat(timespec='seconds'))
                    st.log(db,'source',f'{name} · {error}',False)
                print(name,error,flush=True)
    if not ok:
        raise RuntimeError('所有来源均未成功，保留上次进度')
    if only:
        return f'已检查 {ok} 个指定来源，新增 {added} 条，快速增长 {spikes} 条'

    with st.connect(True) as db:
        st.put(db,'last_collect',when)
        # Compare two adjacent 24h windows only after the baseline exists.
        end = dt.datetime.fromisoformat(when)
        if end-dt.datetime.fromisoformat(st.get(db,'installed'))>=dt.timedelta(days=2):
            middle = (end-dt.timedelta(days=1)).isoformat()
            start = (end-dt.timedelta(days=2)).isoformat()
            bursts = db.execute('''SELECT json_extract(data,'$.domain') name, SUM(seen>=?) fresh, SUM(seen<?) previous
                FROM items WHERE seen>=? AND kind IN ('project','paper','news') GROUP BY name
                HAVING fresh>=6 AND fresh>=2*previous AND previous>=2
                ORDER BY fresh-previous DESC LIMIT 5''',(middle,middle,start)).fetchall()
            if bursts:
                summary = '，'.join(f"{r[0]} {r[2]}→{r[1]}" for r in bursts)
                st.log(db,'trend','近 24 小时入库量较前 24 小时翻倍 · '+summary+'。来源变化也会影响计数。')
        cutoff = (dt.datetime.now(dt.timezone.utc)-dt.timedelta(days=90)).isoformat()
        db.execute('DELETE FROM observations WHERE stamp<? AND stamp < (SELECT MAX(x.stamp) FROM observations x WHERE x.item=observations.item AND x.source=observations.source)',(cutoff,))
        db.execute('DELETE FROM cache WHERE at<?',(cutoff,))
        db.execute('DELETE FROM source_runs WHERE stamp<?',(cutoff,))
    return f'{ok}/{len(sources)} 个来源成功，新增 {added} 条，快速增长 {spikes} 条'


def backup():
    root = st.DATA/'backups'
    root.mkdir(exist_ok=True)
    dest = root / ('discovery-'+dt.datetime.now().strftime('%Y%m%d-%H%M%S-%f')+'.db')
    with st.connect() as src, contextlib.closing(sqlite3.connect(dest)) as target:
        src.backup(target)
        if target.execute('PRAGMA integrity_check').fetchone()[0]!='ok':
            raise RuntimeError('备份校验失败')
    for path in sorted(root.glob('discovery-*.db'))[:-14]:
        path.unlink()
    return str(dest)


def restore(path):
    src = Path(path).expanduser().resolve(strict=True)
    if src==st.DB or not src.is_file():
        raise ValueError('请指定备份副本')
    with contextlib.closing(sqlite3.connect(src.as_uri()+'?mode=ro',uri=True)) as db:
        if db.execute('PRAGMA integrity_check').fetchone()[0]!='ok':
            raise ValueError('备份校验失败')
        check = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if not {'nodes','meta','items','feedback','reports','cards','calls'}<=check:
            raise ValueError('不是本项目的数据库')
        if st.DB.exists():
            backup()
        with st.connect() as dest:
            db.backup(dest)


def due(db,at,s):
    """Coalesce missed collection intervals. A late digest is dated when actually made."""
    local = at.astimezone(st.ZoneInfo(s['tz']))
    born = dt.datetime.fromisoformat(st.get(db,'installed')).astimezone(local.tzinfo)
    def eligible(task,slot):
        rec = db.execute('SELECT status,stamp FROM jobs WHERE task=? AND slot=?',(task,slot)).fetchone()
        return not rec or (rec[0]!='done' and (local-dt.datetime.fromisoformat(rec[1])).total_seconds()>600)
    interval = dt.timedelta(hours=s['interval'])
    last = st.get(db,'last_collect')
    if not last or local-dt.datetime.fromisoformat(last)>=interval:
        slot = str(int(local.timestamp()//interval.total_seconds()))
        if eligible('collect',slot):
            yield 'collect',slot
    for task in ['daily','weekly','monthly','backup']:
        h,m = map(int,(s[task] if task!='backup' else '03:30').split(':'))
        target = local.replace(hour=h,minute=m,second=0,microsecond=0)
        if task=='weekly':
            target -= dt.timedelta(days=(target.weekday()-s['weekday'])%7)
            if target>local: target -= dt.timedelta(days=7)
        elif task=='monthly':
            target = target.replace(day=s['monthday'])
            if target>local:
                target=(target.replace(day=1)-dt.timedelta(days=1)).replace(day=s['monthday'])
        elif target>local:
            target-=dt.timedelta(days=1)
        if target < born: continue
        slot = st.iso(target)
        if eligible(task,slot):
            yield task,slot


def perform(task,slot=None,only=None):
    with st.connect(True) as db:
        s = st.config(db)
        today = st.iso(st.now(s))
        manual = slot is None
        slot = slot or ('manual-'+st.stamp())
        if not manual and db.execute("SELECT 1 FROM jobs WHERE task=? AND slot=? AND status='done'",(task,slot)).fetchone():
            return
        db.execute("INSERT OR REPLACE INTO jobs VALUES(?,?,'running',?,'')",(task,slot,st.stamp()))
        st.log(db,task,'开始运行')
    error = None
    try:
        if task=='collect':
            result = collect(manual=manual,only=only)
        elif task=='backup':
            result = backup()
        elif task in reporting.TITLES:
            day = today if manual or task=='daily' else slot
            if task=='daily':
                count = reporting.publish_daily(day)
            else:
                count = reporting.aggregate(task,day)
            reporting.save_report(task,day)
            result = f'{day} {reporting.TITLES[task]}已生成，涉及 {count} 项'
        else:
            raise ValueError('未知任务')
    except Exception as exc:
        error = exc
        traceback.print_exc()
        result = f'{type(exc).__name__} · {str(exc)[:200]}'
    with st.connect(True) as db:
        db.execute('UPDATE jobs SET status=?,message=?,stamp=? WHERE task=? AND slot=?',
                   ('failed' if error else 'done',result,st.stamp(),task,slot))
        st.log(db,task,result,not error)
    if error:
        raise error
    return result


LOCK = threading.Lock()


def start(task,slot=None,only=None):
    if not LOCK.acquire(False):
        return False
    def worker():
        try:
            perform(task,slot,only=only)
        except Exception:
            pass  # perform persisted the error and traceback
        finally:
            LOCK.release()
    threading.Thread(target=worker,name=task,daemon=True).start()
    return True


def scheduler():
    while True:
        try:
            if not LOCK.locked():
                with st.connect() as db:
                    s = st.config(db)
                    tasks = list(due(db,st.now(s),s))
                if tasks:
                    start(*tasks[0])
        except Exception:
            traceback.print_exc()
        time.sleep(12)


@contextlib.contextmanager
def exclusive():
    st.DATA.mkdir(parents=True,exist_ok=True,mode=0o700)
    with open(st.DATA/'instance.lock','a') as handle:
        try:
            fcntl.flock(handle,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            raise SystemExit('服务正在运行，请用网页操作或先停止服务。')
        yield
