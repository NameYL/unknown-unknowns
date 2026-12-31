"""User-selected history exports. No live browser access, network requests or URL retention."""
from __future__ import annotations
from collections import Counter
import contextlib
import datetime as dt
import ipaddress
from pathlib import Path
import re
import shutil
import sqlite3
import tempfile
import unicodedata
from urllib.parse import unquote, urlsplit

HISTORY_FILE=re.compile(r"(?:browser[ _-]?)?history(?:[ _.-][^/\\]{1,100})?\.json$",re.I)
HISTORY_PREFIX=re.compile(r'^\{\s*"(?:Browser History|history|visits|browsing_history)"\s*:\s*\[',re.I)
SQL_SUFFIXES={'sqlite','sqlite3','db'}
MAX_SQLITE=512*1024**2
DB_ERROR="没有找到可用的历史表。仅支持自己选择的 Chromium History 或 Firefox places.sqlite 独立副本。"
WIN_TO_UNIX=11644473600*10**6
_FIELDS={
    "url":("url","address","location","网址","地址","链接","页面地址","页面网址"),
    "title":("title","pagetitle","name","页面标题","网页标题","标题"),
    "date":("timeusec","timestamp","lastvisittime","visittime","visitdate","visitedat","lastvisited",
            "lastvisitdate","date","time","访问时间","上次访问时间","最后访问时间","访问日期","时间","日期"),
}
# The default filter is intentionally conservative. It cannot identify all sensitive pages.
_PRIVATE_HOST=re.compile(r"(?:^|\.)(?:localhost|local|internal|localdomain|lan|home|intranet|test|invalid|onion)$|"
        r"^(?:mail|webmail|calendar|myaccount|accounts?|accountsettings|auth|login|sso|id|passport|bank|pay|wallet|"
        r"cloud|drive|docs\.google|sheets|contacts|meet|teams|outlook|messages|admin|console|dashboard|inbox)\.|"
        r"(?:^|\.)(?:chatgpt\.com|chat\.openai\.com|claude\.ai|chat\.deepseek\.com|gemini\.google\.com|"
        r"web\.telegram\.org|web\.whatsapp\.com|icloud\.com|notion\.so|paypal\.com|alipay\.com|"
        r"dropbox\.com|onedrive\.live\.com|docs\.qq\.com|feishu\.cn|slack\.com|discord\.com)$")
_PRIVATE_PATH=re.compile(r"(?:^|/)(?:search|login|logout|signin|sign-in|signup|passwd|password|authenticate|"
        r"oauth2?|auth|account|settings|billing|checkout|myaccount|cart|inbox|mail|messages|payment|banking|"
        r"personal|admin|searchresults|private|profile|compose|verify|callback|token|reset|invite)(?:[./_-]|$)",re.I)
_PRIVATE_TITLE=re.compile(r"(?:https?://|file:|www\.|localhost|://|[?&](?:q|wd|code|token)=|"
        r"\b(?:sign in|log in|inbox|new tab|private browsing|incognito|history|password|checkout)\s*$|"
        r"(?:google|bing|yahoo|baidu|brave|github|duckduckgo) (?:web )?search|"
        r"(?:百度|搜狗|必应|谷歌|知乎|微信|哔哩哔哩).{0,3}搜索|搜索结果|百度一下|"
        r"隐私浏览|无痕窗口|收件箱|个人中心|登录|验证码|重置密码|支付成功|新标签页|新建标签页)",re.I)
_QUERY=re.compile(r"(?:^|[&;])(?:q|wd|query|keyword|keywords|search|search_query|password|access_token|"
                  r"auth|token|code|key|secret|signature|email|session|sid|otp|ticket)=",re.I)
SKIPS={"private":"私密、搜索、登录或非公开地址","empty":"标题或时间缺失","redirect":"重定向、刷新或子页面"}


def folded(row):
    return {re.sub(r'[\s_-]+','',str(k).casefold()):v for k,v in row.items() if k is not None}


def field(row,key):
    return next((row[k] for k in _FIELDS[key] if k in row and row[k] not in ('',None)),'')


def looks_like_history(row):
    if not isinstance(row,dict):
        return False
    data=folded(row)
    if any(k in data for k in ('sender','role','content','message','conversationid','password','username')):
        return False
    return bool(field(data,'url') and any(key in data for key in _FIELDS['date']))


def _site(address):
    """Return a public-looking hostname only. Never resolve, request or persist an address."""
    if not isinstance(address,str) or len(address)>16384 or re.search(r"[\x00-\x20\\]",address.strip()):
        return ""
    try:
        u=urlsplit(address.strip())
        if u.scheme not in ('http','https') or not u.hostname or u.username is not None or u.port not in (None,80,443):
            return ""
        host=u.hostname.rstrip('.').encode("idna").decode().lower().removeprefix("www.")
        if (len(host)>253 or '.' not in host or not re.fullmatch(r"[a-z0-9.-]+",host)
                or any(not part or len(part)>63 for part in host.split('.')) or
                host.split('.')[-1].isdigit() or _PRIVATE_HOST.search(host)):
            return ""
        try:
            ipaddress.ip_address(host)
            return ""
        except ValueError:
            pass
        if (_PRIVATE_PATH.search(unquote(u.path)) or _QUERY.search(unquote(u.query)) or
            _QUERY.search(unquote(u.fragment.lstrip("?")))):
            return ""
        return host
    except (ValueError,UnicodeError):
        return ""


def parse(row,zone,timestamp,skips: Counter):
    """Return only a host, a display title and the local visit date, or an exclusion reason."""
    row=folded(row)
    if any(k in row for k in ('password','otpauth','creditcard','cardnumber','密码')):
        raise ValueError("请选择仅含浏览历史的文件，避免选择密码、付款信息或其他个人数据。")
    site=_site(field(row,"url"))
    title=field(row,"title")
    if (not site or any(str(row.get(k)).casefold() in ("true","1","是") for k in
            ("incognito","isincognito","private","isprivate","hidden","隐私"))):
        skips["private"]+=1
        return
    if (row.get("destinationurl") or str(row.get("pagetransition","")).upper() in
        {"AUTO_SUBFRAME","MANUAL_SUBFRAME","RELOAD","SERVER_REDIRECT","CLIENT_REDIRECT"}):
        skips["redirect"]+=1
        return
    if not isinstance(title,str) or len(title)>2000 or not title.strip():
        skips["empty"]+=1
        return
    title=' '.join(unicodedata.normalize('NFKC',title).split())
    if _PRIVATE_TITLE.search(title) or title.casefold().strip('/').startswith(site):
        skips["private"]+=1
        return
    when=timestamp(field(row,"date"),zone)
    if not when:
        skips["empty"]+=1
        return
    day=dt.datetime.fromisoformat(when).astimezone(zone).date()
    if day.year<1990 or day>dt.datetime.now(zone).date()+dt.timedelta(days=1):
        skips["empty"]+=1
        return
    return site,title[:500],day.isoformat()


# Only these tables and columns from a standalone copy are read. No profile discovery and
# no arbitrary SQL, view, extension, user-provided filename, other table or external resource.
_DATABASES=[
    ({"urls":{"id","url","title"},"visits":{"url","visit_time"}},
     "SELECT u.title,u.url,v.visit_time FROM visits AS v JOIN urls AS u ON u.id=v.url",WIN_TO_UNIX),
    ({"moz_places":{"id","url","title"},"moz_historyvisits":{"place_id","visit_date"}},
     "SELECT u.title,u.url,v.visit_date FROM moz_historyvisits AS v JOIN moz_places AS u ON u.id=v.place_id",0),
]


def database(stream):
    """Open a size-bounded, private, immutable copy. Reject views and virtual tables."""
    stream.seek(0,2)
    size=stream.tell()
    stream.seek(0)
    if size>MAX_SQLITE or stream.read(16)!=b"SQLite format 3\0":
        raise ValueError("历史副本须为不超过 512 MiB 的 SQLite 文件。也可选择历史 JSON 或 CSV。")
    stream.seek(0)
    try:
        with tempfile.TemporaryDirectory(prefix="uu-browser-") as root:
            target=Path(root)/"copy.sqlite"
            with target.open("xb") as out:
                shutil.copyfileobj(stream,out,length=1024**2)
            target.chmod(0o600)
            with contextlib.closing(sqlite3.connect(target.as_uri()+"?mode=ro&immutable=1",uri=True)) as db:
                db.execute("PRAGMA trusted_schema=OFF")
                db.execute("PRAGMA query_only=ON")
                db.execute("PRAGMA temp_store=MEMORY")
                db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH,2*1024**2)
                db.setlimit(sqlite3.SQLITE_LIMIT_ATTACHED,0)
                db.setlimit(sqlite3.SQLITE_LIMIT_COLUMN,150)
                budget=iter(range(10000))
                db.set_progress_handler(lambda: int(next(budget,None) is None),10000)
                tables={r[1] for r in db.execute("PRAGMA main.table_list") if r[0]=="main" and r[2]=="table"}
                for allowed,query,offset in _DATABASES:
                    if not set(allowed)<=tables:
                        continue
                    def permit(action,table,column,db_name,source):
                        if not source and (action==sqlite3.SQLITE_SELECT or (
                            action==sqlite3.SQLITE_READ and db_name=="main" and column in allowed.get(table,()))):
                            return sqlite3.SQLITE_OK
                        return sqlite3.SQLITE_DENY
                    db.set_authorizer(permit)
                    for title,url,visit in db.execute(query):
                        if type(visit) is int:
                            yield dict(title=title,url=url,time_usec=visit-offset)
                    return
                raise ValueError(DB_ERROR)
    except sqlite3.Error:
        raise ValueError(DB_ERROR) from None
