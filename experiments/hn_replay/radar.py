"""按 UTC 日期生成五条可追溯的阅读线索。只依赖 Python 3.10+ 标准库。"""
import argparse
import datetime as dt
import hashlib
import html
import json
import re
import sqlite3
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib import parse, request

ROOT = Path(__file__).resolve().parent
ALGOLIA = 'https://hn.algolia.com/api/v1/'
HN = 'https://news.ycombinator.com/item?id='
QUIET = '低热度作品'


def get(url, **params):
    if params:
        url += ('&' if '?' in url else '?') + parse.urlencode(params)
    req = request.Request(url, headers={'User-Agent': 'PersonalDiscoveryReader/0.1'})
    for attempt in range(2):
        try:
            with request.urlopen(req, timeout=10) as stream:
                return json.load(stream)
        except (OSError, ValueError) as e:
            if attempt or getattr(e, 'code', 0) in (400, 403, 404, 429):
                raise
            time.sleep(0.8 * (attempt + 1))


def link(value):
    raw = (value or '').strip()
    if not re.fullmatch(r'https?://[^\s<>\[\]"\\]+', raw, re.I):
        return ''
    try:
        parts = parse.urlsplit(raw)
        if not parts.hostname or parts.username is not None:
            return ''
    except ValueError:
        return ''
    return raw.replace('(', '%28').replace(')', '%29')


def identity(url):
    p = parse.urlsplit(url)
    host = (p.hostname or '').removeprefix('www.')
    if host == 'github.com':
        repo = '/'.join(p.path.strip('/').lower().split('/')[:2])
        return 'gh/' + repo.removesuffix('.git')
    if host in {'huggingface.co', 'arxiv.org', 'export.arxiv.org'}:
        m = re.match(r'/(?:abs|pdf|papers)/(\d{4}\.\d{4,5})', p.path)
        if m:
            return 'paper/' + m.group(1)
    query = [(k, v) for k, v in parse.parse_qsl(p.query) if not k.startswith('utm_')]
    return host + p.path.rstrip('/') + '?' + parse.urlencode(query)


def plain(value):
    return ' '.join(html.unescape(re.sub('<[^>]+>', ' ', value or '')).split())


def hn_stories(day, fetch):
    def window(start, stop):
        result = fetch(ALGOLIA + 'search_by_date', tags='story', hitsPerPage=1000,
                       numericFilters=f'created_at_i>={start},created_at_i<{stop}')
        if result['nbHits'] > len(result['hits']) and stop - start > 1:
            mid = (start + stop) // 2
            return window(start, mid) + window(mid, stop)
        return result['hits']

    start = int(dt.datetime.combine(day, dt.time(), dt.timezone.utc).timestamp())
    stories = window(start, start + 43200) + window(start + 43200, start + 86400)
    print(f'HN 投稿 {len(stories)} 条')
    return stories


def quiet(day, stories):
    for s in stories:
        url, title = link(s.get('url')), s.get('title') or ''
        points = s.get('points') or 0
        if not url or not title or not 1 <= points <= 10:
            continue
        if not (title.lower().startswith('show hn:') or identity(url).startswith('gh/')):
            continue
        # 低分组单独抽样，不按票数二次排序。同一日期使用相同种子。
        seed = hashlib.sha256(f"{day}/{s['objectID']}".encode()).hexdigest()
        yield dict(title=title, url=url, note=plain(s.get('story_text'))[:1000],
                   via=HN + str(s['objectID']), signal=f'HN · {points} 分 · 低分组抽样',
                   author=s.get('author'), rank=int(seed[:7], 16))


def boost_repeats(rows, earlier):
    """同一个链接在不同日期被不同账号提交，是值得复查的线索。"""
    authors = {}
    for row in earlier:
        if row.get('author'):
            authors.setdefault(identity(row['url']), set()).add(row['author'])
    for row in rows:
        others = authors.get(identity(row['url']), set()) - {row.get('author')}
        if row.get('author') and others:
            row['rank'] += 2**28 * len(others)
            row['signal'] += f' · 过去 7 天另有 {len(others)} 个账号提交'
    rows.sort(key=lambda r: -r['rank'])


def branches(stories, fetch):
    repos = [s for s in stories if link(s.get('url')) and identity(s['url']).startswith('gh/')]
    visited = set()
    for s in sorted(repos, key=lambda x: x.get('num_comments') or 0, reverse=True):
        key = identity(s['url'])
        if key in visited or not s.get('num_comments'):
            continue
        if len(visited) >= 3:
            break
        visited.add(key)
        thread = fetch(ALGOLIA + 'items/' + str(int(s['objectID'])))
        for c in thread['children']:
            raw = c.get('text') or ''
            note = plain(raw)
            # 第一人称项目介绍优先，其次看回复。只记录链接，不访问评论中的网站。
            own = re.search(r"\b(?:I|we)(?:'ve| have)? (?:just |also |recently )?"
                            r"(?:built|made|wrote|released|announced|created|developed|published|launched)\b"
                            r"|\bmy (?:own )?(?:project|tool|library|implementation)\b", note, re.I)
            for href in re.findall(r'<a\b[^>]*?href="([^"]+)"', raw, re.I):
                url = link(html.unescape(href))
                if not url or identity(url) == key or parse.urlsplit(url).hostname == 'news.ycombinator.com':
                    continue
                replies = len(c.get('children') or [])
                signal = '含作者自述线索' if own else '含外部链接'
                yield dict(title=f"{s['title']} → {parse.urlsplit(url).hostname}", url=url,
                           via=HN + str(c['id']), parent=HN + str(s['objectID']), note=note[:1000],
                           signal=f'HN 一级评论 · {signal} · {replies} 条直接回复',
                           rank=(10000 if own else 0) + replies)


def collect(day, fetch=get):
    import sources
    groups, warnings = {}, []

    def add(name, fn):
        groups[name] = []
        try:
            for item in fn():
                if link(item.get('url')) and item.get('title'):
                    groups[name].append(item)
        except Exception as e:
            warnings.append(f'{name} 采集异常，结果可能不完整（{type(e).__name__} {e}）')
        groups[name].sort(key=lambda item: -item['rank'])
        print(name, len(groups[name]), flush=True)

    with ThreadPoolExecutor(max_workers=3) as pool:
        jobs = {name: pool.submit(fn, day, fetch) for name, fn in [
            ('GitHub 新仓库', sources.repos), ('论文与实现', sources.papers), ('轮换学科', sources.outside)]}
        stories = []
        try:
            stories = hn_stories(day, fetch)
        except Exception as e:
            warnings.append(f'HN 投稿采集失败（{e}）')
        add('评论里发现的项目', lambda: branches(stories, fetch))
        add(QUIET, lambda: quiet(day, stories))
        for name, job in jobs.items():
            add(name, job.result)
    return groups, warnings


def keys(item):
    return {identity(url) for url in (link(item['url']), link(item.get('extra'))) if url}


def choose(groups, used):
    results = []
    for lane, rows in groups.items():
        for row in rows:
            if not keys(row) & used:
                used.update(keys(row))
                results.append({'lane': lane, **row})
                break
    return results


def md(value):
    text = ' '.join(str(value).split())
    return re.sub(r'([\\*_`\[\]<>!|])', r'\\\1', text)


def render(day, groups, picks, warnings):
    now = dt.datetime.now(dt.timezone.utc)
    lines = [f'# 发现候选 · {day} UTC', '',
             '按投稿、建仓和上榜日期筛选。轮换学科回看近 30 天。互动数取自抓取时，历史日期会包含后来的讨论。',
             '', '本页按规则抽样。原文片段和外链来自第三方，内容及性能主张均待核实。', '']
    if day >= now.date():
        lines += ['> 本日尚未结束，采样不完整。', '']
    lines += [f'> {md(w)}\n' for w in warnings]
    for i, p in enumerate(picks, 1):
        lines += [f"## {i}. {p['lane']} · {md(p['title'])}", '',
                  f"{md(p['signal'])} · 同组候选 {len(groups[p['lane']])} 条", '']
        if p['note']:
            lines += ['> ' + md(p['note'][:260]) + ('…' if len(p['note']) > 260 else ''), '']
        urls = [('原文', 'url'), ('关联项目', 'extra'), ('讨论', 'via'), ('主帖', 'parent')]
        lines += [' · '.join(f'[{label}]({link(p[k])})' for label, k in urls if link(p.get(k))), '']
    for lane in groups.keys() - {p['lane'] for p in picks}:
        lines += [f'- {lane} 没有可用的新候选。']
    return '\n'.join(lines) + '\n'


def run(day, folder, fetch=get):
    folder.mkdir(exist_ok=True, parents=True)
    with sqlite3.connect(folder / 'radar.sqlite3') as db:
        db.execute('CREATE TABLE IF NOT EXISTS runs(day TEXT PRIMARY KEY, fetched TEXT, data TEXT)')
        previous = db.execute('SELECT day, data FROM runs WHERE day < ? AND day >= ?',
                              (str(day), str(day - dt.timedelta(days=90))))
        seen, earlier = set(), []
        for stamp, data in previous:
            last = json.loads(data)
            seen.update(k for p in last['picks'] for k in keys(p))
            if dt.date.fromisoformat(stamp) >= day - dt.timedelta(days=7):
                earlier.extend(last['groups'].get(QUIET, []))
        groups, warnings = collect(day, fetch)
        boost_repeats(groups[QUIET], earlier)
        picks = choose(groups, seen)
        for warning in warnings:
            print(warning)
        if not picks:
            raise SystemExit('没有得到新候选，未覆盖已有记录。')
        if warnings and db.execute('SELECT 1 FROM runs WHERE day=?', (str(day),)).fetchone():
            raise SystemExit('本次部分接口失败，保留同一天已有结果。')
        snapshot = dict(groups=groups, picks=picks, warnings=warnings)
        db.execute('INSERT OR REPLACE INTO runs VALUES (?,?,?)',
                   (str(day), dt.datetime.now(dt.timezone.utc).isoformat(),
                    json.dumps(snapshot, ensure_ascii=False)))
        report = folder / f'{day}.md'
        report.write_text(render(day, groups, picks, warnings), encoding='utf-8')
        print(report)


def feedback(folder, day, rate):
    path = folder / 'radar.sqlite3'
    if not path.is_file():
        raise SystemExit('先生成一份候选清单。')
    labels = ('新且有用', '已知', '无关', '待验证')
    with sqlite3.connect(path) as db:
        db.execute('CREATE TABLE IF NOT EXISTS ratings(day TEXT, url TEXT, lane TEXT, label TEXT, '
                   'PRIMARY KEY(day, url))')
        if rate:
            row = db.execute('SELECT data FROM runs WHERE day=?', (str(day),)).fetchone()
            picks = json.loads(row[0])['picks'] if row else []
            number, label = rate
            if not number.isdecimal() or not 1 <= int(number) <= len(picks) or label not in labels:
                raise SystemExit('请核对日期、序号和评价。可选 ' + ' / '.join(labels))
            pick = picks[int(number) - 1]
            db.execute('INSERT OR REPLACE INTO ratings VALUES(?,?,?,?)',
                       (str(day), pick['url'], pick['lane'], label))
            print(pick['title'], '→', label)
        print('各组新且有用 / 已评价（不计待验证）')
        for lane, useful, total in db.execute(
                'SELECT lane, SUM(label=?), COUNT(*) FROM ratings WHERE label!=? GROUP BY lane',
                ('新且有用', '待验证')):
            print(f'{lane}  {useful}/{total}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    yesterday = dt.datetime.now(dt.timezone.utc).date() - dt.timedelta(days=1)
    parser.add_argument('--date', type=dt.date.fromisoformat, default=yesterday, help='UTC 日期 YYYY-MM-DD，默认上一完整日')
    parser.add_argument('--out', type=Path, default=ROOT / 'reports')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--rate', nargs=2, metavar=('序号', '评价'), help='记录 新且有用 / 已知 / 无关 / 待验证')
    mode.add_argument('--stats', action='store_true', help='查看本地评价统计')
    args = parser.parse_args()
    if args.rate or args.stats:
        feedback(args.out, args.date, args.rate)
    else:
        run(args.date, args.out)
