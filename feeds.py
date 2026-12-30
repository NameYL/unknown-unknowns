"""公共元数据采集。只使用标准库。外部文本始终是资料，不是可执行指令。"""
import channels
import contextlib
import datetime as dt
import email.utils
import hashlib
import gzip
import io
import html
import http.client
import ipaddress
import json
import os
from pathlib import Path
import random
import re
import socket
import sqlite3
import ssl
import threading
import time
import functools
from urllib import parse
import xml.etree.ElementTree as ET

UTC = dt.timezone.utc
MAX_BYTES = 4_000_000
_SERIAL = {host:threading.Lock() for host in ("api.crossref.org","rss.arxiv.org","api.openalex.org","api.github.com")}


def _source(key, name, kind, domain, url, description, enabled=True, *, adapter=None):
    return dict(id=key, name=name, kind=kind, domain=domain, url=url, enabled=enabled,
                type=adapter or key, description=description)


def _feed(key, name, domain, url, enabled=False, kind="news"):
    return _source(key, name, kind, domain, url, f"{domain} · RSS / Atom 公开订阅",
                   enabled, adapter="rss")


SOURCES = [
    _source("github", "GitHub 新项目", "project", "软件工程", "https://api.github.com/search/repositories",
            "最近七天新建的公开仓库，持续复查星数。公开不等于开放许可。"),
    _source("github_old", "GitHub 低曝光项目", "project", "软件工程", "https://api.github.com/search/repositories",
            "建仓超过三年、近期更新、星数 20–500 的仓库，按语言轮换。"),
    _source("deepseek", "DeepSeek 公开仓库", "project", "人工智能", "https://api.github.com/search/repositories",
            "DeepSeek 组织最近更新的仓库。更新时间不能当作首次发布日期。", False),
    _source("hn", "Hacker News", "news", "软件工程", "https://hn.algolia.com/api/v1/search_by_date",
            "经 Algolia 检索投稿，单独保留低票 Show HN 和仓库直链。"),
    _source("hn_branches", "Hacker News 评论发现", "project", "软件工程", "https://hn.algolia.com/api/v1/search_by_date",
            "跟进活跃 GitHub 投稿与 Show HN 的一级评论，优先保留作者自述和其他仓库。只记录外链。"),
    _source("arxiv", "arXiv 预印本", "paper", "计算机科学", "https://export.arxiv.org/api/query",
            "编程语言、系统、逻辑、网络与人工智能等分类的最新投稿。"),
    _source("hf", "Hugging Face Daily Papers", "paper", "人工智能", "https://huggingface.co/api/daily_papers",
            "入选社区论文，保留关联实现链接和投票快照。"),
    _source("openalex", "OpenAlex 跨学科", "explore", "跨学科", "https://api.openalex.org/works",
            "按日期轮换学科并随机抽取有摘要的论文，不使用兴趣和点击。"),
    _source("classics", "OpenAlex 早期文献", "paper", "跨学科", "https://api.openalex.org/works",
            "按学科回看十年以上且有引文的论文及综述。引用量只是筛选线索。"),
    _source("openstax", "OpenStax 开放教材", "foundation", "基础学科",
            "https://openstax.org/apps/cms/api/v2/pages/", "从莱斯大学公开教材目录按日期取样，保留教材页简介。"),
    _source("mit", "MIT OpenCourseWare", "foundation", "计算机科学",
            "https://github.com/mitocwcontent", "轮换读取麻省理工开放课程的公开目录文件，包含数据库、编译、系统等。"),
    _source("npm", "npm 共同依赖", "foundation", "软件工程", "https://registry.npmjs.org/",
            "对比 Express 与 Koa 最新版公开清单，仅统计 dependencies 直接交集。"),
    _source("postmortems", "工程故障复盘", "counter", "安全工程",
            "https://raw.githubusercontent.com/danluu/post-mortems/master/README.md",
            "从 Dan Luu 等人维护的复盘索引中轮换抽样，附事故原文链接。"),
    _source("crates", "crates.io 新包", "project", "软件工程", "https://crates.io/api/v1/crates",
            "Rust 包元数据。自动访问前在 UU_CRATES_CONTACT 中指定可公开联系方式。", False),
    _source("wiki", "Wikipedia 与 Wikidata", "foundation", "基础学科", "https://en.wikipedia.org/w/api.php",
            "英文百科简介与 Wikidata 编号。自动访问前在 UU_WIKIMEDIA_CONTACT 中指定可公开联系方式。", False),
    _source("crossref", "Crossref 期刊论文", "paper", "安全工程", "https://api.crossref.org/works",
            "分主题检索故障、组织学习等议题，有摘要的期刊文章优先。", False),
    _source("awesome", "Awesome 社区目录", "foundation", "软件工程",
            "https://raw.githubusercontent.com/sindresorhus/awesome/main/readme.md",
            "抽取社区维护的资料目录和简述，未经逐项核验。", False),
    _source("ossu", "OSSU 计算机课程体系", "foundation", "计算机科学",
            "https://raw.githubusercontent.com/ossu/computer-science/master/README.md",
            "社区的自学路径、课程投入和建议先修课，不是官方学位。", False),
    _source("rustbook", "Rust 官方书", "foundation", "编程语言",
            "https://raw.githubusercontent.com/rust-lang/book/main/src/SUMMARY.md",
            "从 The Rust Programming Language 实时目录选取章节。", False),
    _source("explore", "GitHub Explore", "foundation", "软件工程",
            "https://raw.githubusercontent.com/github/explore/main/collections/learn-to-code/index.md",
            "取自社区整理的 Learn to Code 集合。", False),
    _feed("lobsters", "Lobsters", "软件工程", "https://lobste.rs/rss", True),
    _feed("pypi", "PyPI 最新包", "软件工程", "https://pypi.org/rss/packages.xml", kind="project"),
    _feed("codex", "GitHub Releases · Codex", "软件工程", "https://github.com/openai/codex/releases.atom", True),
    _feed("claude", "GitHub Releases · Claude Code", "软件工程", "https://github.com/anthropics/claude-code/releases.atom"),
    _feed("rust", "Rust 官方博客", "编程语言", "https://blog.rust-lang.org/feed.xml", True),
    _feed("openai", "OpenAI", "人工智能", "https://openai.com/news/rss.xml", True),
    _feed("deepmind", "Google DeepMind", "人工智能", "https://deepmind.google/blog/rss.xml"),
    _feed("msr", "Microsoft Research", "计算机科学", "https://www.microsoft.com/en-us/research/feed/"),
    _feed("apple", "Apple Machine Learning Research", "人工智能", "https://machinelearning.apple.com/rss.xml"),
    _feed("nvidia", "NVIDIA", "计算机体系结构", "https://blogs.nvidia.com/feed/"),
    _feed("meta", "Engineering at Meta", "软件工程", "https://engineering.fb.com/feed/"),
    _feed("cloudflare", "Cloudflare", "网络工程", "https://blog.cloudflare.com/rss/"),
    _feed("willison", "Simon Willison", "软件工程", "https://simonwillison.net/atom/everything/"),
    _feed("nature", "Nature", "自然科学", "https://www.nature.com/nature.rss", kind="news"),
    _feed("usenix", "USENIX", "操作系统", "https://www.usenix.org/rss.xml"),
]
channels.register(SOURCES, _source)
_BY_ID = {s["id"]: s for s in SOURCES}
ALLOWED_HOSTS = frozenset(parse.urlsplit(s["url"]).hostname for s in SOURCES)


def _public_socket(address, timeout, *args, custom_host=None, fakeip=False, **kwargs):
    """Resolve once and connect to that address. TLS still verifies the original hostname."""
    host, port = address
    if (host not in ALLOWED_HOSTS and host != custom_host) or port != 443:
        raise ValueError("禁止连接未列入来源白名单的主机")
    last = None
    proxy = False
    deadline = time.monotonic() + timeout
    for family, socktype, proto, _, target in socket.getaddrinfo(host, port, type=socket.SOCK_STREAM):
        ip = ipaddress.ip_address(target[0])
        # macOS 上的 TUN 代理可能用 RFC 2544 Fake-IP 映射公网域名。
        proxy_range = ip in ipaddress.ip_network("198.18.0.0/15")
        proxy = proxy or proxy_range
        fake_ip = proxy_range and (host in ALLOWED_HOSTS or (fakeip and custom_host==host))
        if ip.version == 6 and (ip.ipv4_mapped or ip.sixtofour or ip.teredo or
                                ip in ipaddress.ip_network("64:ff9b::/96")):
            continue
        if (not ip.is_global and not fake_ip) or ip.is_multicast:
            continue
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("来源连接超时")
        sock = socket.socket(family, socktype, proto)
        try:
            sock.settimeout(remaining)
            sock.connect(target)
            return sock
        except OSError as exc:
            last = exc
            sock.close()
    if proxy and not last:
        raise ValueError("域名映射到了 198.18.0.0/15，请核实网络是否使用代理的 Fake-IP，并检查代理网络选项")
    raise last or ValueError("来源解析到非公网地址")


def _request(url, headers, timeout=8, *, custom_host=None, fakeip=False):
    p = parse.urlsplit(url)
    if (p.scheme != "https" or (p.hostname not in ALLOWED_HOSTS and p.hostname != custom_host) or p.port not in (443, None)
            or p.username is not None or p.fragment or re.search(r'[\s\\\x00-\x1f]', url)):
        raise ValueError("仅允许白名单内的 HTTPS 来源，禁止携带凭据或跳转到其他主机")
    with contextlib.closing(http.client.HTTPSConnection(p.hostname, timeout=timeout)) as conn:
        conn._create_connection = functools.partial(_public_socket, custom_host=custom_host, fakeip=fakeip)
        conn.request("GET", parse.urlunsplit(("", "", p.path or "/", p.query, "")), headers=headers)
        with conn.getresponse() as res:
            body = res.read(MAX_BYTES + 1)
            if len(body) > MAX_BYTES:
                raise ValueError("单次响应超过 4 MB")
            return res.status, res.headers, body


class FetchError(RuntimeError):
    def __init__(self,url,status,retry=""):
        self.status = status
        self.wait = 0
        if retry:
            try:
                if str(retry).isdigit():
                    self.wait = int(retry)
                else:
                    self.wait = max(0,int(email.utils.parsedate_to_datetime(retry).timestamp()-time.time()))
            except (TypeError, ValueError, OverflowError, OSError):
                pass
        reason = " · 站点要求跳转，未跟随重定向" if 300<=status<400 else ""
        super().__init__(f"{parse.urlsplit(url).hostname} HTTP {status}"+reason)


def _decode(body):
    """Bound expanded bytes too. Some feeds gzip even after 'identity' was requested."""
    if body.startswith(b"\x1f\x8b"):
        with gzip.GzipFile(fileobj=io.BytesIO(body)) as stream:
            body=stream.read(MAX_BYTES+1)
    if len(body)>MAX_BYTES:
        raise ValueError("单次响应展开后超过 4 MB")
    return body


def custom_url(url):
    url = str(url or "").strip()
    parts = parse.urlsplit(url)
    host = parts.hostname or ""
    if (not re.fullmatch(r"https://[a-zA-Z0-9.-]+(?:/[^\s?#\\<>\x00-\x1f]*)?",url)
            or not url.isascii() or len(url)>650 or len(host)>253 or not re.fullmatch(
                r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}",host)
            or host.endswith((".internal",".localhost",".local",".onion",".arpa",".home",".lan",".test",".invalid"))
            or re.search(r"\b(?:access[-_]?token|api[-_]?key|secret|password|auth)\b",parse.unquote(url),re.I)):
        raise ValueError("只接受不含账号、密钥、查询参数或端口的公开 HTTPS 订阅地址")
    if host in {"crates.io","en.wikipedia.org"}:
        raise ValueError("该站点需要单独配置公开联系信息，请使用内置入口")
    return "https://"+host+(parts.path or "/")


def _fetch(url, *, ttl=600, custom=False, fakeip=False, **params):
    """Small bounded cache. No cookies, redirects, credentials or stale data on failure."""
    if custom:
        url = custom_url(url)
    if params:
        url += ("&" if "?" in url else "?") + parse.urlencode(params)
    key = hashlib.sha256((("rss:"+str(fakeip)+":" if custom else "")+url).encode()).hexdigest()
    root = Path(os.environ.get("UU_DATA", Path(__file__).resolve().parent / "data")) / "cache"
    root.mkdir(parents=True, exist_ok=True)
    now = time.time()
    with contextlib.closing(sqlite3.connect(root / "http.sqlite3", isolation_level=None)) as db:
        db.execute("CREATE TABLE IF NOT EXISTS responses(key TEXT PRIMARY KEY, at REAL, etag TEXT, modified TEXT, body BLOB)")
        row = db.execute("SELECT at,etag,modified,body FROM responses WHERE key=?", (key,)).fetchone()
        if row and 0 <= now - row[0] < ttl:
            return _decode(row[3])
        agent = "UnknownUnknowns/1.0 (personal, read-only metadata reader)"
        policy = {"en.wikipedia.org": "UU_WIKIMEDIA_CONTACT", "crates.io": "UU_CRATES_CONTACT"}
        contact_var = policy.get(parse.urlsplit(url).hostname)
        if contact_var:
            contact = os.getenv(contact_var, "").strip()
            if not re.fullmatch(r"[ -~]{3,180}", contact):
                raise ValueError(f"请在 {contact_var} 设置可公开的联系页或邮箱，自动访问时仅随请求发给对应站点")
            agent = f"UnknownUnknownsBot/1.0 ({contact})"
        headers = {"User-Agent": agent,
                   "Accept-Encoding": "identity", "Accept": "*/*"}
        if row:
            if row[1] and re.fullmatch(r"[ -~]{1,512}",row[1]):
                headers["If-None-Match"] = row[1]
            if row[2] and re.fullmatch(r"[ -~]{1,512}",row[2]):
                headers["If-Modified-Since"] = row[2]
        for attempt in range(2):
            try:
                if custom:
                    status, response, body = _request(url,headers,custom_host=parse.urlsplit(url).hostname,fakeip=fakeip)
                else:
                    host=parse.urlsplit(url).hostname
                    with _SERIAL.get(host,contextlib.nullcontext()):
                        if host=="api.crossref.org":
                            status,response,body=_request(url,headers,timeout=18)
                        else:
                            status, response, body = _request(url, headers)
            except ssl.SSLCertVerificationError:
                raise
            except (OSError, http.client.HTTPException):
                if attempt:
                    raise
            else:
                if status == 304 and row:
                    db.execute("UPDATE responses SET at=? WHERE key=?", (now, key))
                    return _decode(row[3])
                if status == 200:
                    body=_decode(body)
                    break
                if attempt or status not in (408, 500, 502, 503, 504) or response.get("Retry-After"):
                    raise FetchError(url,status,response.get("Retry-After",""))
            time.sleep(3.1 if "arxiv.org" in url else 1)
        db.execute("DELETE FROM responses WHERE at<?", (now - 3 * 86400,))
        if "no-store" not in response.get("Cache-Control", "").lower():
            db.execute("INSERT OR REPLACE INTO responses VALUES(?,?,?,?,?)",
                       (key, now, response.get("ETag"), response.get("Last-Modified"), body))
        return body


def _json(url, **params):
    return json.loads(_fetch(url, **params))


def _text(value, limit=1200):
    text = re.sub(r"</?[a-zA-Z][^<>]{0,2000}>", " ", str(value or ""))
    text = " ".join(html.unescape(text).split())
    return text if len(text) <= limit else text[:limit - 1].rstrip() + "…"


def _link(value):
    value = str(value or "").strip()
    if not re.fullmatch(r'https?://[^\s<>"\\]+', value, re.I):
        return ""
    try:
        p = parse.urlsplit(value)
        if not p.hostname or p.username is not None or p.port not in (None, 80, 443):
            return ""
        if "." not in p.hostname or p.hostname.endswith((".local", ".localhost", ".internal")):
            return ""
        if re.fullmatch(r"[\d.]+", p.hostname):
            return ""
        return value
    except ValueError:
        return ""


def _date(raw):
    if not raw:
        return ""
    try:
        if len(raw) == 10:
            return dt.date.fromisoformat(raw).isoformat()
        value = dt.datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except (ValueError, TypeError):
        try:
            value = email.utils.parsedate_to_datetime(raw)
        except (ValueError, TypeError, OverflowError):
            return ""
    if value.tzinfo is None:
        return ""
    return value.astimezone(UTC).isoformat(timespec="seconds")


def _item(s, title, url, note, published="", *, signal="", metric=0, extra="", via="", kind="", domain=""):
    return dict(title=_text(title, 320), url=_link(url), note=_text(note), published=_date(published),
                kind=kind or s["kind"], domain=domain or s["domain"], signal=signal or s["name"],
                metric=int(metric or 0), extra=_link(extra), via=_link(via))


def _pick(rows, day, limit):
    return random.Random(day.isoformat()).sample(rows, min(limit, len(rows)))


def _references(text, skip=""):
    # Extract links only. Do not request or resolve any of these addresses.
    text = html.unescape(str(text or "")[:60000])
    out = {}
    for m in re.finditer(r"https://(?:github\.com/[\w.-]+/[\w.-]+|(?:arxiv\.org/(?:abs|pdf)|huggingface\.co/papers)/[\d.v]+|doi\.org/10\.[^ <>\x22\x27]+)",text,re.I):
        url = _link(m[0].rstrip(".,;)]"))
        if url and url!=skip:
            out[url] = None
        if len(out)>=8:
            break
    return list(out)


def _entries(raw, s, since, limit):
    # RSS 2.0 / RDF RSS 1.0 / Atom. Never resolve entities, fetch links or embed content.
    xml = raw.decode("utf-8-sig").lstrip()
    if "\x00" in xml or re.search(r"<!\s*(?:DOCTYPE|ENTITY)", xml, re.I):
        raise ValueError("拒绝 XML 实体或 DTD")
    root = ET.fromstring(xml)
    if root.tag.rsplit("}", 1)[-1] not in ("feed", "rss", "RDF"):
        raise ValueError("响应不是 RSS 或 Atom")
    for node in root.findall(".//{*}entry") + root.findall(".//{*}item"):
        def field(*names):
            for key in names:
                child = node.find("{*}" + key)
                if child is not None:
                    return "".join(child.itertext()).strip()
            return ""
        url = next((tag.get("href") or tag.text for tag in node.findall("{*}link")
                    if tag.get("rel", "alternate") == "alternate"), "") or field("guid")
        if not url.strip():
            continue
        try:
            url = parse.urljoin(s["url"], url.strip())
        except ValueError:
            continue
        published = _date(field("published", "pubDate", "date", "updated"))
        if since and published and published[:10] < (since - dt.timedelta(days=1)).date().isoformat():
            continue
        title, note = field("title"), field("summary", "description", "content", "encoded")
        signal = f"{s['name']} · 公开订阅"
        if s["id"].startswith("ax_"):
            prefix, sep, body = note.partition("Abstract:")
            change = re.search(r"Announce Type:\s*([\w-]+)",prefix)
            label = {"new":"新稿","replace":"修订","cross":"跨类收录","replace-cross":"跨类修订"}
            event = label.get(change[1],"公告") if change else "公告"
            if sep:
                note = body.lstrip()
            signal = s["name"]+" · 预印本 · "+event+" · 公告日期"
        if s["type"] == "arxiv":
            url = url.replace("http://arxiv.org/", "https://arxiv.org/")
            tag = node.find("{*}primary_category")
            cat = tag.get("term") if tag is not None else ""
            signal = f"arXiv · {cat} · 预印本"
        if "releases.atom" in s["url"]:
            name = s["name"].split(" · ")[-1]
            tag = parse.unquote(parse.urlsplit(url).path.split("/")[-1])
            signal = f"{name} · 版本 {tag}" + (" · 测试构建" if re.search(r"alpha|beta|nightly|test|preview|[-.]rc",tag+" "+title,re.I) else "")
            if not title.lower().startswith(name.lower()):
                title = name + " " + title
        if title and _link(url):
            row = _item(s, title, url, note, published, signal=signal, via=s["url"])
            row["references"] = _references(note,url)
            yield row
            limit -= 1
            if not limit:
                break


def _readme(repo):
    # Optional enrichment. Never follow links in the README or fetch executable files.
    name, branch = repo["full_name"], repo.get("default_branch") or "HEAD"
    if not (re.fullmatch(r"[\w.-]+/[\w.-]+", name) and re.fullmatch(r"[\w.-]+", branch)):
        return "", ""
    url = f"https://raw.githubusercontent.com/{name}/{branch}/README.md"
    try:
        text = _fetch(url, ttl=86400)[:20000].decode("utf-8", "replace")
    except (OSError, RuntimeError, ValueError, http.client.HTTPException):
        return "", ""
    text = re.sub(r"```.*?```|<!--.*?-->", " ", text, flags=re.S)
    text = re.sub(r"!?\[!\[.*?\]\(.*?\)\]\(.*?\)|!\[.*?\]\(.*?\)", " ", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    return _text(re.sub(r"[#*`|]+", " ", text)), url


def _github(s, day):
    key = s["type"]
    if key == "github":
        q = f"created:>={day - dt.timedelta(days=7)} fork:false archived:false"
    elif key == "github_old":
        lang = ("Rust", "C", "Go", "Python", "C++", "Zig", "Julia")[day.toordinal() % 7]
        q = (f"created:<{day - dt.timedelta(days=1096)} pushed:>={day - dt.timedelta(days=30)} "
             f"stars:20..500 language:{lang} fork:false archived:false")
    else:
        q = "org:deepseek-ai archived:false"
    result = _json(s["url"], q=q, sort="stars" if key == "github" else "updated", per_page=32)
    if result.get("incomplete_results"):
        raise RuntimeError("GitHub 搜索超时，未得到完整的一页")
    budget = 2
    for repo in result["items"]:
        desc, lang = repo.get("description"), repo.get("language")
        if not (lang and repo.get("size")):
            continue
        via = ""
        if not desc and budget:
            desc, via = _readme(repo)
            budget -= 1
        if not desc:
            desc = f"{lang} · 仓库未提供项目简介，需核对源码与文档。"
        if re.search(r"\b(?:cheats?|wallhack|aimbot|cracked|keygen)\b", desc, re.I):
            continue
        stars = repo["stargazers_count"]
        tags = ", ".join((repo.get("topics") or [])[:8])
        spdx = (repo.get("license") or {}).get("spdx_id")
        if not spdx or spdx in ("NOASSERTION", "NONE"):
            spdx = ""
        label = f"许可 {spdx}" if spdx else "许可待查"
        signal = f"{s['name']} · {lang} · {stars} 星" + (" · README 摘录" if via else "")
        row = _item(s, repo["full_name"], repo["html_url"], desc + (f" · {tags}" if tags else ""),
                    repo["created_at"], signal=f"{signal} · {label}", metric=stars, via=via)
        if type(repo.get("id")) is int and repo["id"] > 0:
            row["repo_id"] = repo["id"]
        yield dict(row, license=spdx)


def _hn(s, now, since):
    # Revisit recent submissions to observe changing vote counts. Bound catch-up on long outages.
    cutoff = max((since or now - dt.timedelta(hours=22)) - dt.timedelta(hours=2), now - dt.timedelta(days=3))
    data = _json(s["url"], tags="story", hitsPerPage=500,
                 numericFilters=f"created_at_i>={int(cutoff.timestamp())}",
                 attributesToRetrieve="objectID,title,url,created_at,points,story_text,num_comments")
    projects, stories = [], []
    for h in data["hits"]:
        title, points = h.get("title") or "", h.get("points") or 0
        discussion = f"https://news.ycombinator.com/item?id={int(h['objectID'])}"
        url = _link(h.get("url")) or discussion
        is_project = title.lower().startswith("show hn:") or parse.urlsplit(url).hostname == "github.com"
        comments = int(h.get("num_comments") or 0)
        if not title or (not is_project and points < 3 and not comments):
            continue
        signal = f"HN · {points} 分 · {comments} 条讨论"
        if is_project and points <= 10:
            signal += " · 低票作品"
        row = _item(s, title, url, h.get("story_text"), h.get("created_at"), metric=points,
                    signal=signal, via=discussion, kind="project" if is_project else "news")
        (projects if is_project else stories).append(row)
    return projects[:60] + sorted(stories, key=lambda r: -r["metric"])[:25]


def _branches(s, now):
    # Look across UTC midnight. Keep at most three repository threads and two other demos.
    start = int((now - dt.timedelta(hours=30)).timestamp()) // 3600 * 3600
    posts = _json(s["url"], tags="story", numericFilters=f"created_at_i>={start},num_comments>0",
                  hitsPerPage=500, attributesToRetrieve="objectID,title,url,author,num_comments")["hits"]
    repos, demos = {}, {}
    for p in sorted(posts, key=lambda x: -(x.get("num_comments") or 0)):
        url = _link(p.get("url"))
        if not url:
            continue
        host = parse.urlsplit(url).hostname
        if host == "github.com" and len(repos) < 3:
            repos[str(p["objectID"])] = p
        elif (p.get("title", "").lower().startswith("show hn:") or host in ("x.com", "twitter.com")) and len(demos) < 2:
            demos[str(p["objectID"])] = p
    parents = repos | demos
    if not parents:
        return []
    stories = ",".join(f"story_{int(k)}" for k in parents)
    children = _json(s["url"], tags=f"comment,({stories})", hitsPerPage=500,
                     attributesToRetrieve="objectID,parent_id,author,comment_text,created_at",
                     attributesToHighlight="")["hits"]
    links = {}
    for c in children:
        parent = parents.get(str(c.get("parent_id")))
        if not parent:
            continue
        raw = c.get("comment_text") or ""
        note = _text(raw)
        same = c.get("author") and c["author"] == parent.get("author")
        claim = re.search(r"\b(?:I|we)(?:'ve| have)? (?:also |just |recently )?(?:built|made|wrote|released|"
                          r"launched|created|developed|published)\b|\b(?:my|our) (?:own )?"
                          r"(?:project|tool|library|implementation)\b", note, re.I)
        for href in re.findall(r'<a\b[^>]*?href="([^"]+)"', raw, re.I):
            url = _link(html.unescape(href))
            host = parse.urlsplit(url).hostname
            if not url or host in ("news.ycombinator.com", "x.com", "twitter.com"):
                continue
            if url.lower().rstrip("/").split("#")[0] == parent["url"].lower().rstrip("/"):
                continue
            path = parse.urlsplit(url).path.strip("/").split("/")
            repo = host == "github.com" and len(path) >= 2
            if repo and parse.urlsplit(parent["url"]).hostname == "github.com":
                prior = parse.urlsplit(parent["url"]).path.strip("/").split("/")
                if "/".join(path[:2]).lower() == "/".join(prior[:2]).lower():
                    continue
            if not (repo or claim or same):
                continue
            label = "投稿者补充" if same else "含自述线索" if claim else "仓库外链"
            name = "/".join(path[:2]) if repo else host
            rank = 2 * bool(claim) + bool(same) + bool(repo)
            if url in links and links[url][0] >= rank:
                continue
            row = _item(s, f"{name} · {parent['title']}", url, note, c.get("created_at"),
                        signal=f"HN 一级评论 · {label} · 时间为评论发布",
                        via=f"https://news.ycombinator.com/item?id={int(c['objectID'])}",
                        extra=f"https://news.ycombinator.com/item?id={int(parent['objectID'])}")
            links[url] = (rank, row)
    return [row for _, row in sorted(links.values(), key=lambda x: -x[0])[:12]]


def _hf(s, day):
    results=[]
    for offset in range(3):
        date = day - dt.timedelta(days=offset)
        try:
            results = _json(s["url"], date=date.isoformat())
        except FetchError as exc:
            # At the beginning of the UTC day, the newest accepted date may still be yesterday.
            if exc.status!=400 or offset:
                raise
            continue
        if results:
            break
    for item in results[:50]:
        p = item["paper"]
        votes = int(p.get("upvotes") or 0)
        repo = _link(p.get("githubRepo"))
        yield _item(s, p["title"], f"https://arxiv.org/abs/{p['id']}", p.get("summary"), p.get("publishedAt"),
                    metric=votes, signal=f"HF · {date} 入选 · {votes} 票" + (" · 附仓库" if repo else ""),
                    via=f"https://huggingface.co/papers/{p['id']}", extra=repo)


# OpenAlex field / subfield / topic IDs. A search phrase is used where the classification
# has no sufficiently specific category. Additional fields can be appended without changing ranking.
DISCIPLINES = [
    ("数学", "field", "26"), ("物理学", "field", "31"),
    ("控制理论", "subfield", "2207"), ("博弈论", "topic", "T11031|T10991|T11252"),
    ("系统工程", "topic", "T12000|T13295"), ("安全工程", "subfield", "2213"),
    ("复杂系统", "topic", "T11270|T11810|T14299"), ("信息论", "search", '"information theory"'),
    ("认知科学", "subfield", "3205"), ("神经科学", "field", "28"),
    ("心理学", "field", "32"), ("经济学", "subfield", "2002"),
    ("管理学", "subfield", "1408"), ("组织行为学", "subfield", "1407"),
    ("哲学", "subfield", "1211"), ("科学史", "subfield", "1207"),
    ("生物学", "subfield", "1105"), ("工业设计", "search", '"industrial design"'),
    ("社会学", "subfield", "3312"), ("地球与行星科学", "field", "19"),
    ("能源", "field", "21"), ("材料科学", "field", "25"), ("人因工程", "subfield", "3307"),
]


def _disciplines():
    # This optional local file grants permission for public numeric field IDs only.
    # User-supplied labels never become query text.
    root = os.getenv("UU_DATA")
    path = Path(root) / "disciplines.json" if root else None
    if path is None or not path.exists():
        return DISCIPLINES
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 16384:
        raise ValueError("disciplines.json 必须是 16 KB 以内的普通文件")
    additions = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(additions, list):
        raise ValueError("disciplines.json 顶层必须是列表")
    result = list(DISCIPLINES)
    for row in additions:
        label, level, value = row["label"], row["level"], str(row["id"])
        patterns = {"field": r"[0-9]{2}", "subfield": r"[0-9]{4}", "topic": r"T[0-9]{3,8}"}
        if (not isinstance(label, str) or not 1 <= len(label.strip()) <= 32 or level not in patterns
                or not re.fullmatch(patterns[level], value)):
            raise ValueError("学科条目需要中文 label、层级 level 和对应的 OpenAlex 编号 id")
        if all(d[1:] != (level, value) for d in result):
            result.append((label.strip(), level, value))
    return result


def _openalex(s, day):
    old = s["type"] == "classics"
    choices = _disciplines()
    label, level, value = choices[(day.toordinal() + (9 if old else 0)) % len(choices)]
    filters = ["has_abstract:true", "is_retracted:false", "type:article|review"]
    params = {}
    if level == "search":
        params["search"] = value
    elif level == "topic":
        filters.append("topics.id:" + value)
    else:
        filters.append("primary_topic." + level + ".id:" + value)
    if old:
        filters.extend([f"to_publication_date:{day.year-10}-01-01", "cited_by_count:>50"])
    else:
        filters.extend([f"from_publication_date:{day - dt.timedelta(days=90)}", f"to_publication_date:{day}"])
    result = _json(s["url"], filter=",".join(filters), sample=20, seed=int(day.strftime("%Y%m%d")),
                   select="id,doi,title,abstract_inverted_index,publication_date,cited_by_count,type",
                   ttl=20 * 3600, **params)
    for work in result["results"]:
        date = _date(work.get("publication_date"))
        if not date or date > day.isoformat() or (old and int(date[:4]) > day.year - 10):
            continue
        index = work.get("abstract_inverted_index") or {}
        words = sorted((i, w) for w, positions in index.items() for i in positions)
        note = " ".join(w for _, w in words)
        if len(note) < 120:
            continue
        cites = int(work.get("cited_by_count") or 0)
        category = "综述" if work.get("type") == "review" else "论文"
        signal = f"OpenAlex · {label} · {category} · " + ("历史回溯" if old else "独立抽样")
        yield _item(s, work["title"], work.get("doi") or work["id"], note, date, domain=label,
                    metric=cites, signal=f"{signal} · {cites} 次引用", via=work["id"])


def _openstax(s, day):
    data = _json(s["url"], type="books.Book", fields="search_description", limit=150, ttl=86400)
    books = [b for b in data["items"] if b["meta"].get("locale") == "en" and b["meta"].get("search_description")]
    for book in _pick(books, day, 8):
        meta = book["meta"]
        yield _item(s, book["title"], meta["html_url"], meta["search_description"],
                    meta.get("first_published_at"), signal="OpenStax · 教材页面首次发布", via=meta["detail_url"])


_COURSES = [
    ("6.006-spring-2020", "算法"), ("6.830-fall-2010", "数据库"), ("6.035-spring-2010", "编译原理"),
    ("6.828-fall-2012", "操作系统"), ("6.004-spring-2017", "计算机体系结构"), ("6.033-spring-2018", "系统工程"),
    ("9.00sc-fall-2011", "心理学"), ("6.003-fall-2011", "信号与系统"), ("18.06-spring-2010", "数学"),
    ("6.02-fall-2012", "通信工程"), ("6.042j-spring-2015", "离散数学"), ("6.251j-fall-2009", "运筹学"),
]


def _mit(s, day):
    for offset in range(2):
        slug, domain = _COURSES[(day.toordinal() * 2 + offset) % len(_COURSES)]
        raw = f"https://raw.githubusercontent.com/mitocwcontent/{slug}/main/data/course.json"
        data = _json(raw, ttl=86400)
        path = data["course_image"]["website"]
        if not re.fullmatch(r"[a-zA-Z0-9-]+", path):
            raise ValueError("MIT 课程路径无效")
        yield _item(s, data["course_title"], f"https://ocw.mit.edu/courses/{path}/", data["course_description"],
                    domain=domain, signal=f"MIT OCW · {data['year']} 开课 · {domain}", via=raw)


def _npm(s):
    a, b = [_json(s["url"] + name + "/latest", ttl=86400) for name in ("express", "koa")]
    for name in sorted(a["dependencies"].keys() & b["dependencies"].keys()):
        chains = [f"{p['name']} {p['version']} → {name} {p['dependencies'][name]}" for p in (a, b)]
        yield _item(s, name, f"https://www.npmjs.com/package/{name}", "；".join(chains),
                    signal="npm · 同时被两个 Web 框架直接依赖",
                    via=s["url"] + "express/latest", extra=s["url"] + "koa/latest")


def _incidents(s, day):
    content = _fetch(s["url"], ttl=86400).decode("utf-8")
    rows, topic = [], ""
    for line in content.splitlines():
        if line.startswith("## "):
            topic = line[3:].strip()
        match = re.match(r"^\[([^\]]+)\]\((https?://[^)]+)\)\.?\s+(.{75,})", line)
        if match and topic not in ("Contributors", "Analysis", "Other lists of postmortems"):
            name, url, note = match.groups()
            rows.append(_item(s, f"{name} · {topic}", url, note, signal="工程事故 · 二手索引摘要，需核对原文",
                              via="https://github.com/danluu/post-mortems"))
    if not rows:
        raise ValueError("复盘索引格式发生变化")
    return _pick(rows, day, 8)


def _crates(s):
    for c in _json(s["url"], sort="new", page=1, per_page=20)["crates"]:
        if c.get("yanked") or not c.get("description"):
            continue
        yield _item(s, c["name"], f"https://crates.io/crates/{c['name']}", c["description"],
                    c["created_at"], signal=f"crates.io · {c['downloads']} 次下载",
                    metric=c["downloads"], extra=c.get("repository"))


def _directory(s, day):
    raw = _fetch(s["url"], ttl=86400).decode("utf-8")
    key = s["type"]
    rows = []
    if key == "explore":
        for name in re.findall(r"^ +- ([\w.-]+/[\w.-]+)\s*$", raw, re.M):
            rows.append(_item(s, name, "https://github.com/" + name, "GitHub Explore · Learn to Code 合集收录",
                              via=s["url"]))
    elif key == "rustbook":
        for title, file in re.findall(r"^[ \t]*- \[([^\]]+)\]\((ch[\w-]+)\.md\)", raw, re.M):
            rows.append(_item(s, title, f"https://doc.rust-lang.org/book/{file}.html",
                              "The Rust Programming Language · " + file, via=s["url"]))
    elif key == "awesome":
        for title, url, note in re.findall(r"^[ \t]*- \[([^\]]+)\]\((https://github\.com/[^)]+)\) - (.+)$", raw, re.M):
            rows.append(_item(s, title, url, note, via=s["url"]))
    else:
        columns = []
        for line in raw.splitlines():
            fields = [x.strip() for x in line.split("|")]
            if fields[0] == "Courses":
                columns = fields
                continue
            if len(fields) != len(columns) or "Prerequisites" not in columns:
                continue
            match = re.match(r"^\[([^\]]+)\]\(([^)]+)\)", fields[0])
            if not match:
                continue
            title, path = match.groups()
            url = parse.urljoin("https://github.com/ossu/computer-science/blob/master/", path)
            prereq = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", fields[columns.index("Prerequisites")])
            note = f"OSSU · {fields[1]} · {fields[2]} · 建议先修 {prereq}"
            rows.append(_item(s, title, url, note, via=s["url"]))
    if not rows:
        raise ValueError(f"{s['name']} 目录结构发生变化")
    return _pick(rows, day, 6)


def _wiki(s, day):
    subjects = ["Compiler", "Deadlock", "Database transaction", "Ownership (computer science)",
                "Information theory", "Operating system", "Cognitive science", "Scientific method",
                "Queueing theory", "Cybernetics", "Fault tree analysis", "Mechanism design",
                "Partial equilibrium", "Philosophy of science", "Design thinking", "Human factors"]
    pages = _json(s["url"], action="query", format="json", formatversion=2,
                  prop="extracts|info|pageprops", exintro=1, explaintext=1, exlimit=4, inprop="url",
                  titles="|".join(_pick(subjects, day, 4)), redirects=1, ttl=86400)["query"]["pages"]
    for p in pages:
        props = p.get("pageprops", {})
        if not p.get("extract") or "disambiguation" in props:
            continue
        qid = props.get("wikibase_item")
        yield _item(s, p["title"], p["fullurl"], p["extract"], signal="Wikipedia 贡献者 · 英文简介 · CC BY-SA",
                    extra=f"https://www.wikidata.org/wiki/{qid}" if qid else "",
                    via=f"https://en.wikipedia.org/w/index.php?oldid={int(p['lastrevid'])}")


def _journal(s, day):
    result=_json(s["url"],rows=12,sort="published",order="desc",
                 select="title,URL,DOI,published,subject,abstract,container-title,type",
                 filter="until-pub-date:"+day.isoformat(),ttl=86400)
    for paper in result["message"]["items"]:
        parts=paper.get("published",{}).get("date-parts",[[]])[0]
        doi=paper.get("DOI","")
        if not paper.get("title") or not re.fullmatch(r"10\.\d{4,9}/[^\s<>?#]+",doi):
            continue
        pub=dt.date(*parts) if len(parts)==3 else None
        if pub and pub>day:
            continue
        journal=(paper.get("container-title") or [s["name"]])[0]
        abstract=_text(paper.get("abstract"))
        label="附作者摘要" if abstract else "仅题录 · 未提供摘要"
        row=_item(s,paper["title"][0],"https://doi.org/"+doi,abstract,pub.isoformat() if pub else "",
                  via=s["url"],signal=f"Crossref · {journal} · {label}")
        yield row | dict(metadata_only=not abstract)


def _crossref(s, day):
    topics = ["system failures", "organizational learning", "human factors", "fire safety", "incident analysis"]
    topic = topics[day.toordinal() % len(topics)]
    result = _json(s["url"], **{"query.title": topic}, filter="type:journal-article,has-abstract:true",
                   rows=12, select="DOI,title,abstract,published,is-referenced-by-count", ttl=86400)
    for paper in result["message"]["items"]:
        parts = paper.get("published", {}).get("date-parts", [[]])[0]
        if parts and parts[0] and tuple(parts) > (day.year, day.month, day.day):
            continue
        if not paper.get("title") or not paper.get("abstract"):
            continue
        date = dt.date(*parts).isoformat() if len(parts) == 3 else ""
        cites = int(paper.get("is-referenced-by-count") or 0)
        yield _item(s, paper["title"][0], "https://doi.org/" + paper["DOI"], paper["abstract"], date,
                    metric=cites, signal=f"Crossref · 标题检索 {topic} · {cites} 次引用")


def collect(source, since=None):
    """One source per call. Only successful calls advance the caller's persisted cursor."""
    s = {**_BY_ID.get(source["id"], {}), **source}
    if not s.get("enabled", True):
        return []
    now = dt.datetime.now(UTC)
    day = now.date()
    kind = s["type"]
    s.setdefault("domain", "综合")
    if kind == "rss":
        body = _fetch(s["url"],custom=True,fakeip=s.get("fakeip",False)) if s.get("custom") else _fetch(s["url"])
        rows = _entries(body, s, since, 25)
    elif kind == "arxiv":
        raw = _fetch(s["url"], search_query="cat:cs.PL OR cat:cs.LO OR cat:cs.OS OR cat:cs.DC OR cat:cs.AI OR cat:cs.NI",
                     start=0, max_results=36, sortBy="submittedDate", sortOrder="descending", ttl=7200)
        rows = _entries(raw, s, None, 36)
    elif kind in ("github", "github_old", "deepseek"):
        rows = _github(s, day)
    elif kind in ("openalex", "classics"):
        rows = _openalex(s, day)
    elif kind == "hn":
        rows = _hn(s, now, since)
    elif kind == "hn_branches":
        rows = _branches(s, now)
    elif kind in ("mit", "openstax", "hf", "postmortems"):
        rows = {"mit": _mit, "openstax": _openstax, "hf": _hf, "postmortems": _incidents}[kind](s, day)
    elif kind in ("npm", "crates"):
        rows = {"npm": _npm, "crates": _crates}[kind](s)
    elif kind in ("awesome", "ossu", "explore", "rustbook"):
        rows = _directory(s, day)
    elif kind in ("wiki", "crossref", "journal"):
        rows = {"wiki": _wiki, "crossref": _crossref, "journal": _journal}[kind](s, day)
    else:
        import adapters
        if kind not in adapters.METHODS:
            raise ValueError(f"不支持的数据源类型 {kind}")
        rows = adapters.read(s,day)
    return [row for row in rows if row["title"] and row["url"]]
