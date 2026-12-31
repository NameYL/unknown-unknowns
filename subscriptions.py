"""Opt-in public RSS feeds. Built-in records and previously collected data are retained."""
import datetime as dt
import json
import secrets
from urllib.parse import urlsplit
import xml.etree.ElementTree as ET
import feeds
import store as st
import channels


def preview(p):
    url = feeds.custom_url(p.get("url"))
    host = urlsplit(url).hostname
    with st.connect() as db:
        existing = db.execute("SELECT id FROM sources WHERE json_extract(info,'$.url')=?",(url,)).fetchone()
    if existing:
        raise ValueError("这个入口已经在来源列表里，可直接搜索或启用")
    name = feeds._text(p.get('name') or host,50)
    domain = feeds._text(p.get('domain') or "综合",32)
    lang = p.get('lang','多语')
    kind = p.get("kind","news")
    if not name or not domain or lang not in ('中文','英文','多语') or kind not in (
        'news','project','paper','foundation','counter'):
        raise ValueError("请检查订阅名称、学科、类别和语言")
    src = feeds._source('rss-'+st.uid(url),name,kind,domain,url,
                        domain+" · 自定义公开订阅",True,adapter='rss')
    src.update(custom=True,fakeip=p.get('fakeip')=='yes',lang=lang,group="自定义",
               family=channels.feed_family(host,feeds.SOURCES),interval=6)
    try:
        feed = feeds._fetch(url,custom=True,fakeip=src["fakeip"])
        rows = list(feeds._entries(feed,src,None,25))
    except (ValueError,ET.ParseError,RuntimeError,OSError,feeds.http.client.HTTPException) as e:
        raise ValueError("无法读取公开订阅。"+str(e)[:140]) from e
    if not rows:
        raise ValueError("未找到含标题与公开链接的条目，请检查是否为 RSS / Atom 地址")
    token = secrets.token_urlsafe(20)
    with st.connect(True) as db:
        cutoff = (dt.datetime.now(dt.timezone.utc)-dt.timedelta(minutes=15)).isoformat()
        db.execute("DELETE FROM cache WHERE k LIKE 'preview/%' AND at<?",(cutoff,))
        db.execute('INSERT INTO cache VALUES(?,?,?)',("preview/"+token,st.stamp(),st.dump(dict(source=src,rows=rows))))
    return dict(source=src,count=len(rows),sample=rows[:3],token=token)


def confirm(db,token):
    cutoff = (dt.datetime.now(dt.timezone.utc)-dt.timedelta(minutes=15)).isoformat()
    row = db.execute('SELECT data FROM cache WHERE k=? AND at>=?',("preview/"+token,cutoff)).fetchone()
    if not row:
        raise ValueError("预览已失效，请重新预览")
    obj = json.loads(row[0])
    s = obj['source']
    if db.execute('SELECT 1 FROM sources WHERE id=?',(s['id'],)).fetchone():
        raise ValueError("已添加该来源")
    when = st.stamp()
    added,_ = st.merge_items(db,s,obj['rows'],when)
    db.execute("""INSERT INTO sources(id,info,enabled,last_ok,count) VALUES(?,?,1,?,
        (SELECT count(*) FROM origins WHERE source=?))""",(s["id"],st.dump(s),when,s["id"]))
    db.execute("DELETE FROM cache WHERE k=?",("preview/"+token,))
    st.log(db,"source",s["name"]+f" · 确认添加，首次新增 {added} 条")
    return dict(source=s,added=added)


def opml(db):
    root = ET.Element('opml',version='2.0')
    ET.SubElement(ET.SubElement(root,'head'),'title').text=f'{st.PRODUCT_NAME} · 已启用的 RSS 与 Atom'
    body = ET.SubElement(root,'body')
    groups = {}
    for s in st.sources(db):
        if s['type']!='rss' or not s['enabled']:
            continue
        if s['group'] not in groups:
            groups[s['group']] = ET.SubElement(body,'outline',text=s['group'])
        ET.SubElement(groups[s['group']],'outline',type='rss',text=s['name'],title=s['name'],xmlUrl=s['url'])
    return ET.tostring(root,encoding='utf-8',xml_declaration=True)
