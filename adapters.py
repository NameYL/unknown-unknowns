"""Small read-only adapters for structured public lists. No content-provided URL is fetched."""
import datetime as dt
from html.parser import HTMLParser
import re
from urllib import parse
import feeds as f


def _file(url):
    return f._fetch(url, ttl=18 * 3600).decode("utf-8-sig")


def _latest(s):
    hello = s["id"] == "hello"
    pattern = r"/content/HelloGitHub(\d{1,5})\.md" if hello else r"docs/issue-(\d{1,5})\.md"
    editions = re.findall(pattern, _file(s["url"]))
    if not editions:
        raise ValueError("没有在公开目录中找到期号")
    num = max(map(int, editions))
    tail = f"content/HelloGitHub{num}.md" if hello else f"docs/issue-{num}.md"
    raw = s["url"].removesuffix("README.md") + tail
    via = raw.replace("raw.githubusercontent.com", "github.com").replace("/master/", "/blob/master/")
    return num, via, _file(raw)


def _digests(s, day):
    num, via, text = _latest(s)
    section = ""
    if s["id"] == "hello":
        for line in text.splitlines():
            if line.startswith("### "):
                section = line[4:].strip()[:40]
            match = re.match(r"^\d+、\[([^\]]+)\]\((https://[^)\s]+)\)[：:](.+)$", line)
            if not match:
                continue
            name, url, note = match.groups()
            if url.startswith("https://hellogithub.com/periodical/statistics/click?"):
                url = parse.parse_qs(parse.urlsplit(url).query).get("target", [""])[0]
            if not re.fullmatch(r"https://github\.com/[\w.-]+/[\w.-]+/?", url, re.I):
                continue
            yield f._item(s, name, url, note, signal=f"HelloGitHub 第 {num} 期 · {section}", via=via)
        return
    for block in re.split(r"(?m)(?=^## |^\d+、\[)", text):
        if block.startswith("## "):
            section = block.splitlines()[0][3:].strip()
            continue
        if section not in ("工具", "文章", "资源", "教程", "软件", "科技动态"):
            continue
        match = re.match(r"^\d+、\[([^\]]+)\]\((https?://[^\s)]+)\)", block)
        if not match:
            continue
        title, url = match.groups()
        notes = [x for x in block.splitlines()[1:] if x and not x.startswith(("![", "<", ">", "#"))]
        if not notes or not f._link(url):
            continue
        note = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", notes[0])
        kind = "project" if section in ("工具","软件") else "foundation" if section in ("资源","教程") else "news"
        yield f._item(s, title, url, note, signal=f"科技爱好者周刊 第 {num} 期 · {section}", via=via, kind=kind)


def _courses(s, day):
    rows = []
    raw = _file(s["url"])
    if s["id"] == "csdiy":
        for title, file in re.findall(r'(?m)^ {4,}- "?([^"\n]{2,140})"?: "([^"\n]+)\.md"', raw):
            if not re.match(r"(?:[A-Z][A-Za-z.-]* *\d|[A-Z]{2,}[ /]|[\w ]+ CS\d)",title) or ".." in file:
                continue
            label = file.split("/")[0]
            url = "https://csdiy.wiki/" + parse.quote(file) + "/"
            rows.append(f._item(s, title, url, f"CS 自学指南 · {label} · 中文课程导读、学习资源与自学建议。",
                                signal=f"社区课程索引 · {label}", via=s["url"]))
    elif s["id"] == "rustcn":
        for title, file in re.findall(r"(?m)^[ \t]*- \[([^\]\n]+)\]\(([\w/-]+\.md)\)", raw):
            if file.startswith(("first-try/","appendix/")) or "/index." in file:
                continue
            url = "https://github.com/sunface/rust-course/blob/main/src/" + parse.quote(file)
            rows.append(f._item(s, "Rust · " + title, url, "《Rust 语言圣经》中文章节 · " + file,
                                signal="Rust 社区教程 · 中文", via=s["url"]))
    else:
        chapters = re.findall(r"(?m)^ +chapter(\d{1,2})/index[ \t]*$", raw)
        if not chapters:
            return []
        for num in [chapters[(day.toordinal() * 2 + n) % len(chapters)] for n in range(min(2,len(chapters)))]:
            url = s["url"].removesuffix("index.rst") + "chapter" + num + "/index.rst"
            chapter = _file(url)
            title = re.search(r"(?m)^([^\n]+)\n={5,}",chapter)
            if not title:
                continue
            steps = re.findall(r"(?m)^ +(\d[\w-]+)[ \t]*$",chapter)
            url = f"https://rcore-os.cn/rCore-Tutorial-Book-v3/chapter{num}/index.html"
            note = "用 Rust 在 RISC-V 上实现操作系统。章节目录含 " + "、".join(steps[:7]) + "。"
            rows.append(f._item(s, "rCore · " + title[1], url, note, signal="操作系统 · 课程实验", via=s["url"]))
    return f._pick(rows,day,6)


def _books(s, day):
    raw = _file(s["url"])
    if s["id"]=="rattle_docs":
        root = "https://github.com/anthropics/rattle/"
        for file,info in re.findall(r"(?m)^\| \[[^\n]+?\]\(([a-z0-9-]+/README\.md)\) \| ([^|\n]+) \|",raw):
            name = file.split("/")[0]
            yield f._item(s, "Rattle · "+name,root+"blob/main/"+file, info,
                          signal="官方 README · 组件说明",via=root)
        for name,file,note in re.findall(r"(?m)^- \[([^\]]+)\]\((rattle/examples/[\w-]+/README\.md)\)([^\n]*)",raw):
            yield f._item(s, "Rattle · "+name,root+"blob/main/"+file,name+note,
                          signal="官方 README · 作者示例，未经复验",via=root)
        return
    parts = re.findall(r'<a href="([\w-]+/#[-\w]+)"[^>]*>([^<]+)</a>',raw)
    for href, title in dict(parts).items():
        if title not in ("Introduction","Acknowledgments","Next Steps"):
            yield f._item(s,"Lean · "+title,s["url"]+href,s["name"]+" · "+title,
                          signal="Lean 官方教材 · 章节目录",via=s["url"])


def _dependencies(s, day):
    import tomllib
    root = s["url"].removesuffix("Cargo.toml")
    workspace = tomllib.loads(_file(s["url"]))["workspace"]["dependencies"]
    cli, core = [tomllib.loads(_file(root + folder + "/Cargo.toml"))["dependencies"] for folder in ("cli","core")]
    link = "https://github.com/openai/codex/blob/main/codex-rs/"
    candidates = []
    for k in sorted(cli.keys() & core.keys() & workspace.keys()):
        if not re.fullmatch(r"[a-zA-Z0-9_-]{1,80}", k):
            continue
        if not all(isinstance(d[k],dict) and d[k].get("workspace") is True for d in (cli,core)):
            continue
        desc = workspace[k]
        if isinstance(desc, dict) and {"path","package","git","registry"} & desc.keys():
            continue
        version = desc if isinstance(desc,str) else desc.get("version")
        if not version:
            continue
        note = f"Codex 的 cli 与 core 在 dependencies 中均声明 {k}，工作区版本约束为 {version}。这只说明存在直接依赖声明，具体使用位置要看源码。"
        candidates.append(f._item(s, f"Codex → {k}", f"https://docs.rs/{k}/", note,
                                  via=link+"cli/Cargo.toml", extra=link+"core/Cargo.toml",
                                  signal="Codex CLI 与 core 共同依赖 · Cargo 清单"))
    return f._pick(candidates,day,6)


def _hf_assets(s, day):
    group = s["id"][3:]
    for asset in f._json(s["url"], sort="trendingScore", limit=12):
        key = asset.get("id", "")
        if not re.fullmatch(r"[\w-][\w.-]*/[\w-][\w.-]*",key) or any(
                asset.get(k) for k in ("private","disabled","gated")):
            continue
        url = "https://huggingface.co/" + ("" if group == "models" else group + "/") + key
        tags = [x for x in asset.get("tags",[]) if x not in (asset.get("sdk"), asset.get("pipeline_tag")) and not x.startswith(("region:", "base_model:", "arxiv:"))]
        label = {"spaces":"应用","datasets":"数据集","models":"模型"}[group]
        info = [asset.get("pipeline_tag") or asset.get("sdk") or "", asset.get("description") or "",
                " · ".join(tags[:8])]
        likes = int(asset.get("likes",0))
        yield f._item(s, key, url, " · ".join(filter(None,info)) or label+"，公开条目未提供详细介绍。",
                      asset.get("createdAt"), signal=f"HF {label} · 平台趋势 · {likes} 赞", metric=likes,
                      via="https://huggingface.co/"+group+"?sort=trending")


class _Directory(HTMLParser):
    """Only inspect article headings, dates and paragraph text in known official listings."""
    def __init__(self, conference):
        super().__init__()
        self.conf = conference
        self.entries = []
        self.entry = None
        self.field = self.skip = ""
        self.abstract = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in ("script","style"):
            self.skip = tag
        if self.skip:
            return
        if tag == "article":
            self.abstract = False
            self.entry = dict(url="",title="",note="",date="")
            self.field = ""
        if self.entry is None:
            return
        if tag == "time":
            self.field = "date"
        if tag == "div" and "field-name-field-paper-description-long" in (a.get("class") or "").split():
            self.abstract = True
        if tag == "p" and not self.entry["note"] and (
                self.abstract if self.conf else self.entry["title"]):
            self.field = "note"
        if tag == "a" and not self.entry["title"]:
            href = a.get("href") or ""
            pattern = (r"/conference/"+self.conf+r"/presentation/[\w.-]+" if self.conf else
                       r"/(?:research|engineering)/[a-z0-9-]+")
            if re.fullmatch(pattern, href):
                self.entry["url"] = href
                self.field = "title"

    def handle_endtag(self, tag):
        if self.skip:
            if tag == self.skip:
                self.skip = ""
            return
        if tag == "article" and self.entry is not None:
            if self.entry["title"].strip() and self.entry["url"]:
                self.entries.append(self.entry)
            self.entry = None
        if tag in ("p", "time", "a", "article"):
            self.field = ""

    def handle_data(self, text):
        if self.entry is not None and self.field and not self.skip and len(self.entry[self.field])<1500:
            self.entry[self.field] += text


def _articles(s, day):
    raw = _file(s["url"])
    conference = s["url"].split("/")[4] if "usenix.org" in s["url"] else ""
    parser = _Directory(conference)
    parser.feed(raw)
    rows = {}
    for x in parser.entries:
        url = parse.urljoin(s["url"], x["url"])
        date = ""
        if conference:
            if "keynote" in x["url"] or len(x["note"]) < 90:
                continue
        elif x["date"]:
            try:
                date = dt.datetime.strptime(x["date"].strip(), "%b %d, %Y").date().isoformat()
            except ValueError:
                pass
        label = "USENIX 会议程序 · 论文摘要" if conference else "官方目录" + (" · 含简介" if x["note"] else " · 仅标题")
        rows[url] = f._item(s,x["title"],url,x["note"],date,signal=s["name"]+" · "+label,via=s["url"])
    return f._pick(list(rows.values()),day,8) if conference else list(rows.values())[:24]


METHODS = {**{k:_books for k in ("leanbook","leanfp","rattle_docs")},
           **{k:_courses for k in ("csdiy","rustcn","rcore")},
           **{k:_digests for k in ("weekly","hello")},
           **{k:_articles for k in ("osdi","nsdi","fast","atc","anthropic_eng","anthropic_research")},
           **{k:_hf_assets for k in ("hf_spaces","hf_models","hf_datasets")}, "codex_deps":_dependencies}


def read(s, day):
    rows = [r for r in METHODS[s["type"]](s,day) if r["url"] and r["title"]]
    if not rows and not s["type"].startswith("hf_"):
        raise ValueError(s["name"] + " 没有解析到有效条目，请核对目录格式")
    return rows[:60]
