"""Canonical document keys and conservative event families; never dereference URLs."""
import re
import unicodedata
import urllib.parse as up

ARXIV = r"(?:\d{4}\.\d{4,5}|[a-z-]+(?:\.[a-z-]+)?/\d{7})"
REPO = re.compile(r"^/([a-z0-9-]+)/([\w.-]+?)(?:\.git)?(?:/)?$", re.I)


def canonical(url):
    try:
        p = up.urlsplit(url)
        host = (p.hostname or "").lower().removeprefix("www.")
    except ValueError:
        return ""
    path = p.path.rstrip("/")
    prefixes = {"arxiv.org": "abs|pdf|html", "export.arxiv.org":"abs|pdf|html",
                "huggingface.co":"papers", "doi.org":r"10\.48550/arxiv\.", "dx.doi.org":r"10\.48550/arxiv\."}
    if host in prefixes:
        decoded = up.unquote(path)
        m = re.fullmatch(r"/(?:" + prefixes[host] + r")/?(" + ARXIV + r")(?:v\d+)?(?:\.pdf)?",decoded,re.I)
        if m:
            return "paper:" + m[1].casefold()
        if host.endswith("doi.org") and re.fullmatch(r"/10\.\d{4,9}/.+",decoded):
            return "doi:" + decoded[1:].casefold()
    if host == "github.com":
        m = REPO.fullmatch(path)
        if m and m[1].lower() not in {"orgs","users","topics","collections","features","marketplace","sponsors"}:
            return "repo:" + m[1].lower() + "/" + m[2].lower()
        # Different files, issue pages and release tags are distinct documents.
        m = re.fullmatch(r"/([\w.-]+)/([\w.-]+)/(.+)",path)
        if m:
            path = "/" + m[1].lower() + "/" + m[2].lower() + "/" + m[3]
    if host == "blog.cloudflare.com":
        path = re.sub(r"^/(?:zh-cn|zh-tw|es-es|de-de|fr-fr|ja-jp)/", "/", path, flags=re.I)
    if host == "anthropic.com":
        path = re.sub(r"^/engineering/", "/research/", path)
    query = sorted((k,v) for k,v in up.parse_qsl(p.query) if not k.lower().startswith(
        ("utm_", "fbclid","gclid","mc_cid","mc_eid","spm")))
    return host + path + "?" + up.urlencode(query)


def release(url):
    match = re.match(r"https?://github\.com/([\w.-]+/[\w.-]+)/releases/tag/([^?#]+)",url,re.I)
    if not match:
        return "", ""
    return match[1].lower(), up.unquote(match[2]).strip("/")


def event(item):
    """Group related events at selection time, keeping every version in the archive."""
    repo, tag = release(item.get("url",""))
    if repo:
        version = re.search(r"(?<!\d)(\d+\.\d+(?:\.\d+)?)", tag)
        if version:
            return "release:" + repo + ":" + version[1]
    if item.get("repo_id"):
        return "github:" + str(item["repo_id"])
    title = unicodedata.normalize("NFKC",item.get("title","")).casefold()
    title = re.sub(r"\b(?:show hn|ask hn|arxiv|preprint)\s*:?\s*", "", title)
    words = re.findall(r"\w+",title)
    if len("".join(words))>=36 and (len(words)>=6 or re.search("[一-鿿]",title)):
        return "title:" + " ".join(words)
    return canonical(item.get("url",""))


def source_links(item):
    """Relationships are observations, not claims that two publishers verified a fact."""
    src = item.get("source")
    fields = {
        "hn": ("社区讨论", "相关链接"), "hn_branches": ("评论原文", "上级投稿"),
        "hf": ("论文讨论", "关联实现"), "npm": ("Express 清单", "Koa 清单"),
        "codex_deps": ("CLI 清单", "core 清单"), "github": ("README", "相关链接"),
        "hello": ("月刊原文", "相关链接"), "weekly": ("周刊原文", "相关链接"),
        "anthropic_research": ("研究目录", "相关链接"), "anthropic_eng": ("工程目录", "相关链接")
    }
    labels = fields.get(src, ("来源页面", "相关链接"))
    for name, label in zip(("via","extra"),labels):
        url = item.get(name)
        if url and url != item.get("url"):
            yield label,url
    repo, tag = release(item.get("url",""))
    if repo:
        yield "所属仓库", "https://github.com/"+repo
    for link in item.get("references",[])[:12]:
        if isinstance(link,str) and link and link != item.get("url"):
            yield "文中提及",link
