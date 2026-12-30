"""Public discovery feeds. Ranks only have meaning within one feed."""
import base64
from datetime import timedelta
from html import unescape
import re


def _clean(value, limit=1000):
    text = re.sub(r"</?[A-Za-z][^<>]{0,499}>", " ", value or "")
    text = " ".join(unescape(text).split())
    return text if len(text) <= limit else text[:limit - 1].rstrip() + "…"


def papers(day, get):
    rows = []
    for item in get("https://huggingface.co/api/daily_papers", date=day.isoformat()):
        paper = item["paper"]
        title = _clean(paper.get("title") or item.get("title"))
        note = _clean(paper.get("summary") or item.get("summary"))
        if not (title and note and paper.get("id")):
            continue
        votes = int(paper.get("upvotes") or 0)
        repo = paper.get("githubRepo") or ""
        linked = repo.startswith("https://github.com/")
        row = dict(title=title, url=f"https://arxiv.org/abs/{paper['id']}", note=note,
                   signal=f"HF Daily Papers · {votes} 票" + (" · 附仓库" if linked else ""),
                   rank=votes)
        if linked:
            row["extra"] = repo
        rows.append(row)
    # Keep papers with linked implementations ahead of the rest even on quiet days.
    bonus = 1 + max((row["rank"] for row in rows), default=0)
    for row in rows:
        if "extra" in row:
            row["rank"] += bonus
    return rows


# Rotate fields independently of user feedback so smaller fields get a turn.
_FIELDS = [(18, "决策科学"), (31, "物理与天文"), (12, "艺术与人文"),
           (21, "能源"), (32, "心理学"), (23, "环境科学"), (25, "材料科学"),
           (33, "社会科学"), (26, "数学"), (19, "地球与行星科学"), (22, "工程")]


def outside(day, get):
    field, label = _FIELDS[day.toordinal() % len(_FIELDS)]
    since = day - timedelta(days=29)
    response = get("https://api.openalex.org/works", sample=20, seed=int(day.strftime("%Y%m%d")),
                   filter=f"primary_topic.field.id:{field},has_abstract:true,"
                          f"from_publication_date:{since},to_publication_date:{day}",
                   select="id,doi,title,abstract_inverted_index,publication_date")
    rows = []
    for work in response["results"]:
        date = work.get("publication_date") or ""
        if not since.isoformat() <= date <= day.isoformat():
            continue
        index = work.get("abstract_inverted_index") or {}
        words = sorted((i, w) for w, positions in index.items() for i in positions)
        note = _clean(" ".join(w for _, w in words))
        title = _clean(work.get("title"))
        if not title or len(note) < 120:
            continue
        rows.append(dict(title=title, url=work.get("doi") or work["id"], note=note,
                         signal=f"OpenAlex · {label} · 随机抽样 · {date}",
                         rank=20 - len(rows)))
    return rows


def _readme(name, get):
    try:
        data = get(f"https://api.github.com/repos/{name}/readme")
        text = base64.b64decode(data["content"]).decode("utf-8", "replace")[:10000]
    except (OSError, ValueError, KeyError, TypeError, RuntimeError):
        return ""
    text = re.sub(r"```.*?```|<!--.*?-->", " ", text, flags=re.S)
    text = re.sub(r"!?\[!\[.*?\]\(.*?\)\]\(.*?\)|!\[.*?\]\(.*?\)", " ", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    return _clean(re.sub(r"[#*`|]+", " ", text))


def repos(day, get):
    result = get("https://api.github.com/search/repositories",
                 q=f"created:{day} fork:false archived:false", sort="stars", per_page=30)
    rows = []
    remaining = 4
    for repo in result["items"]:
        lang, name = repo.get("language"), repo["full_name"]
        if not lang or not repo.get("size"):
            continue
        if lang == "HTML" and not repo.get("forks_count"):
            continue
        note = _clean(repo.get("description"))
        if remaining:
            remaining -= 1
            readme = _readme(name, get)
            if readme and note not in readme:
                note = _clean(f"{note} {readme}")
            elif readme:
                note = readme
        if not note:
            continue
        stars = int(repo["stargazers_count"])
        rows.append(dict(title=name, url=repo["html_url"], note=note,
                         signal=f"GitHub · {lang} · {stars} 星 · {day} 创建", rank=stars))
    return rows
