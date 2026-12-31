#!/usr/bin/env python3
"""Unknown Unknowns · a loopback-only local personal discovery service."""
import argparse
import contextlib
import datetime as dt
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import re
import threading
import traceback
import urllib.parse as up
import xml.etree.ElementTree as ET

import insights
import context_import
import signals
import jobs
import subscriptions
import models
import reporting as rp
import store as st

STATIC = Path(__file__).resolve().parent / 'static'


def settings_update(db,p):
    cfg = st.config(db)
    if p.keys()-st.DEFAULT.keys():
        raise ValueError('不支持的设置项')
    cfg.update(p)
    w = cfg['weights']
    if set(w)!=set(st.LANES) or any(type(v)!=int or not 0<=v<=100 for v in w.values()) or sum(w.values())!=100:
        raise ValueError('六项权重必须是总和 100 的非负整数')
    if cfg['strategy'] not in ('balanced','wide') or len(cfg['focus'])>4000:
        raise ValueError('请检查策略和项目描述')
    for k,lo,hi in [('interval',1,24),('weekday',0,6),('monthday',1,28)]:
        if type(cfg[k])!=int or not lo<=cfg[k]<=hi:
            raise ValueError('请检查时间和运行间隔')
    for k in ('daily','weekly','monthly'):
        if not re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d',cfg[k]):
            raise ValueError('请使用 24 小时时刻')
    try:
        st.ZoneInfo(cfg['tz'])
    except Exception:
        raise ValueError('无效的 IANA 时区')
    for k in ['budget_day','budget_month']:
        if not 0<=cfg[k]<=100000:
            raise ValueError('无效的预算')
    if set(cfg['models'])!=set(st.DEFAULT['models']):
        raise ValueError('模型配置不完整')
    for k,m in cfg['models'].items():
        if set(m)!=set(st.DEFAULT['models'][k]):
            raise ValueError('模型参数不完整')
        if not isinstance(m['model'],str) or len(m['model'])>180 or re.search(r'[?@#]',m['url']):
            raise ValueError('请勿把密钥放入模型名或 URL')
        models.validate(m)
    st.put(db,'settings',cfg)
    return cfg


def graph(db):
    return dict(nodes=st.nodes(db),edges=[dict(source=r[0],target=r[1],type=r[2],reason=r[3])
                            for r in db.execute('SELECT * FROM edges')])


def state(db):
    cfg = st.config(db)
    now = st.now(cfg)
    last = st.get(db,'last_collect','')
    next_at = dt.datetime.fromisoformat(last)+dt.timedelta(hours=cfg['interval']) if last else now
    nodes = graph(db)
    history = [dict(r) for r in db.execute('SELECT kind,day,title,created FROM reports ORDER BY day DESC,created DESC')]
    saved = [r[0] for r in db.execute("SELECT card_id FROM feedback WHERE action IN ('star','study','later') GROUP BY card_id ORDER BY MAX(id) DESC")]
    counts = db.execute('SELECT count(*) FROM items').fetchone()[0]
    logs = [dict(r)|dict(ok=bool(r['ok'])) for r in db.execute('SELECT * FROM log ORDER BY id DESC LIMIT 50')]
    status = dict(now=now.isoformat(),running=jobs.LOCK.locked(),timezone=cfg['tz'],last_collect=last,
                  folders=db.execute("SELECT count(*) FROM library").fetchone()[0],
                  next_collect=next_at.isoformat(),total_items=counts,total_nodes=len(nodes['nodes']),logs=logs)
    return nodes | dict(today=rp.report(db,'daily',st.iso(now)),reports=history,settings=cfg,sources=st.sources(db),
                        items=st.items(db)['items'],review=st.review_queue(db),saved=rp.cards(db,saved),feedback=rp.feedback(db),
                        status=status,metrics=rp.evaluation(db),usage=models.usage(db,cfg))


def rss(db):
    root = ET.Element('rss',version='2.0')
    channel = ET.SubElement(root,'channel')
    ET.SubElement(channel,'title').text=f'{st.PRODUCT_NAME} · Unknown Unknowns'
    ET.SubElement(channel,'link').text='http://127.0.0.1:8765/'
    ET.SubElement(channel,'description').text='仅供本人在本机阅读'
    for index,r in enumerate(insights.published(db)):
        if index>=60:
            break
        c = json.loads(r['data'])
        item = ET.SubElement(channel,'item')
        ET.SubElement(item,'guid',isPermaLink='false').text = c['id']
        ET.SubElement(item,'title').text = c['title']
        ET.SubElement(item,'link').text = c['url']
        ET.SubElement(item,'description').text = c['summary']
    return ET.tostring(root,encoding='utf-8',xml_declaration=True)


def export(db,kind,day,fmt):
    if kind=='knowledge':
        obj = graph(db)
        lines = ['# 个人知识模型','']
        for n in obj['nodes']:
            lines.extend([f"## {rp.safe(n['zh'])} · {rp.safe(n['en'])}",'',
             f"{rp.safe(n['domain'])} · L{n['level']} · 兴趣 {n['interest']}/5",
             rp.safe(n['description']),'',rp.safe(n['evidence']),rp.safe(n['applications']),rp.safe(n['url']),''])
        md = '\n'.join(lines)
    elif kind=='archive':
        obj = graph(db) | dict(feedback=rp.feedback(db),settings=st.config(db),
            reviews=[dict(r) for r in db.execute('SELECT * FROM reviews ORDER BY due,card')],
            sources=[{k:r.get(k) for k in ('id','name','enabled','url','custom')} for r in st.sources(db)],
            library=[json.loads(r[0]) for r in db.execute('SELECT i.data FROM items i JOIN library l ON i.id=l.item ORDER BY l.stamp DESC')],
            reports=[rp.report(db,r['kind'],r['day']) for r in db.execute('SELECT day,kind FROM reports')])
        if fmt!='json':
            raise ValueError('完整档案请使用 JSON')
        md = ''
    else:
        obj = rp.report(db,kind,day)
        if not obj:
            raise ValueError('找不到报告')
        md = rp.as_markdown(obj)
    return (st.dump(obj) if fmt=='json' else md).encode()


class LocalServer(ThreadingHTTPServer):
    def service_actions(self):
        context_import.reap()


class Handler(BaseHTTPRequestHandler):
    server_version='UnknownUnknowns/1'
    def log_message(self,*args):
        pass

    def send(self,data,media='application/json; charset=utf-8',status=200,filename=''):
        body = data if isinstance(data,bytes) else st.dump(data).encode()
        self.send_response(status)
        self.send_header('Content-Type',media)
        self.send_header('Content-Length',str(len(body)))
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Cross-Origin-Resource-Policy','same-origin')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'; form-action 'self'")
        if filename:
            self.send_header('Content-Disposition',f'attachment; filename="{filename}"')
        self.end_headers()
        self.wfile.write(body)

    def handle_method(self):
        host = self.headers.get('Host','')
        if host not in ('127.0.0.1:'+str(self.server.server_port),'localhost:'+str(self.server.server_port)):
            return self.send({'error':'仅限本机访问'},status=403)
        origin = self.headers.get('Origin')
        if (origin and origin!='http://'+host) or self.headers.get('Sec-Fetch-Site','')=='cross-site':
            return self.send({'error':'禁止跨站访问'},status=403)
        path = up.urlsplit(self.path)
        name = path.path
        q = dict(up.parse_qsl(path.query))
        if name.startswith('/api/context/'):
            return self.private_context(name.removeprefix('/api/context/'),q)
        if self.command=='GET':
            if name in ('/','/index.html','/app.js','/daily.js','/signals.js','/library.js','/insights.js','/context.js','/context.css','/style.css','/theme.css','/workspace.css','/favicon.svg'):
                asset = STATIC / (name[1:] or 'index.html')
                if asset.is_file():
                    mime = {'.html':'text/html','.js':'text/javascript','.css':'text/css','.svg':'image/svg+xml'}
                    return self.send(asset.read_bytes(),mime[asset.suffix]+'; charset=utf-8')
            with st.connect() as db:
                if name=='/api/state': return self.send(state(db))
                if name=='/api/signals': return self.send(signals.overview(db,int(q.get('days','7'))))
                if name=='/api/insights': return self.send(insights.overview(db,int(q.get('days','30'))))
                if name=='/api/metrics': return self.send(rp.evaluation(db,q.get('start','0000'),q.get('end','9999')))
                if name=='/api/items':
                    return self.send(st.items(db,q.get('q','')[:150],q.get('source',''),max(0,int(q.get('offset',0))),
                        mode=q.get('mode',''),kind=q.get('kind',''),lang=q.get('lang',''),domain=q.get('domain',''),
                        order=q.get('order',''),exact=q.get('exact')=='1',limit=int(q.get('limit',60))))
                if name=='/api/detour': return self.send(st.detour(db))
                if name=='/api/item':
                    return self.send(st.evidence(db,q['id']))
                if name=='/api/subscriptions.opml':
                    return self.send(subscriptions.opml(db),'text/x-opml; charset=utf-8',filename='discovery-feeds.opml')
                if name=='/api/report': return self.send(rp.report(db,q['kind'],q['day']))
                if name=='/api/rss': return self.send(rss(db),'application/rss+xml; charset=utf-8')
                if name=='/api/export':
                    kind,day,fmt = q.get('kind','daily'),q.get('day',''),q.get('format','json')
                    if fmt not in ('json','md') or (day and not re.fullmatch(r'\d{4}-\d\d-\d\d',day)):
                        raise ValueError('无效格式')
                    data = export(db,kind,day,fmt)
                    return self.send(data,'application/octet-stream',filename=f'uu-{kind}-{day or "local"}.{fmt}')
        if self.command=='POST':
            size = int(self.headers.get('Content-Length','0'))
            if self.headers.get_content_type()!='application/json' or size>100000 or size<2:
                return self.send({'error':'仅接受小于 100 KB 的 JSON'},status=400)
            p = json.loads(self.rfile.read(size))
            if not isinstance(p,dict):
                raise ValueError('请求格式应为 JSON 对象')
            if name=='/api/run':
                if p.get('task') not in {'collect','daily','weekly','monthly','backup'}:
                    raise ValueError('未知任务')
                only = None
                if p.get('source'):
                    with st.connect() as db:
                        record = db.execute("SELECT enabled FROM sources WHERE id=?",(p['source'],)).fetchone()
                        if p['task']!='collect' or not record or not record[0]:
                            raise ValueError('请先启用该来源')
                        only = [p['source']]
                if not jobs.start(p['task'],only=only):
                    return self.send({'error':'已有任务执行中'},status=409)
                return self.send({'ok':True})
            if name=='/api/subscription/preview':
                return self.send(subscriptions.preview(p))
            if name=='/api/audit':
                import engine
                with st.connect() as db:
                    a = rp.candidate_input(db,st.iso(st.now(st.config(db))))
                return self.send(dict(items=engine.audit(str(p['query'])[:2000],a['items'],a['nodes'])))
            result = {'ok':True}
            with st.connect(True) as db:
                if name=='/api/library':
                    result['saved']=st.save_item(db,p['id'],p['saved'])
                elif name=='/api/subscription/confirm':
                    result.update(subscriptions.confirm(db,p['token']))
                elif name=='/api/review':
                    result['due']=st.review(db,p['card_id'],p['result'])
                elif name=='/api/feedback':
                    result['actions']=st.feedback(db,p)
                elif name=='/api/node':
                    result['node']=st.edit_node(db,p)
                elif name=='/api/settings':
                    result['settings']=settings_update(db,p)
                elif name=='/api/source':
                    ids = p.get('ids') or [p.get('id')]
                    if type(p['enabled'])!=bool or not isinstance(ids,list) or len(ids)>250:
                        raise ValueError('请检查来源与开关')
                    for key in ids:
                        if not isinstance(key,str) or not db.execute('UPDATE sources SET enabled=? WHERE id=?',(p['enabled'],key)).rowcount:
                            raise ValueError('无效来源，未更改开关')
                else:
                    return self.send({'error':'不存在的接口'},status=404)
            return self.send(result)
        self.send({'error':'没有这个页面'},status=404)

    def private_context(self,action,q):
        # No file paths, identifiers or personal search terms in URLs. Custom header forces
        # cross-origin browser clients to preflight. This service never grants CORS access.
        if self.command!='POST' or self.headers.get("X-UU-Context")!='local-v1':
            return self.send({"error":"请打开本机的个人上下文页面"},status=403)
        if self.headers.get('Transfer-Encoding') or len(self.headers.get_all('Content-Length',[]))!=1:
            return self.send({"error":"请提交完整的本地文件或请求"},status=400)
        result=None
        try:
            size=int(self.headers.get("Content-Length","0"))
            media=self.headers.get_content_type()
            if action=="preview":
                if media!="application/octet-stream" or q.keys()-{"format","suffix"}:
                    raise ValueError("请提交本地导出文件")
                self.connection.settimeout(90)
                result=context_import.upload(self.rfile,size,q.get("suffix",""),q.get("format","auto"),
                                             self.headers.get("X-UU-Draft"))
            else:
                if media!="application/json" or size<2 or size>160000 or q:
                    raise ValueError("请使用本机上下文接口")
                self.connection.settimeout(60)
                raw=self.rfile.read(size)
                if len(raw)!=size:
                    raise ValueError("请求内容不完整")
                p=json.loads(raw)
                if not isinstance(p,dict):
                    raise ValueError("请求格式应为 JSON 对象")
                result=context_import.action(action,p)
            return self.send(result)
        except (BrokenPipeError,ConnectionResetError):
            if action in ('begin','preview') and result:
                context_import.discard(result.get('token'))
            return
        except (UnicodeError,json.JSONDecodeError,OverflowError,RecursionError,TypeError):
            return self.send({"error":"无法读取文件或请求，请检查格式与编码"},status=400)
        except ValueError as exc:
            msg=str(exc)
            # Do not reflect invalid field values, file names or raw conversation text.
            return self.send({"error":msg[:180] if re.match(r'^[一-鿿]|^(CSV|ZIP|JSON)',msg) else
                              "导入参数无效，请检查输入和选择范围"},status=400)
        except Exception:
            return self.send({"error":"本地处理未完成。请检查文件格式、磁盘空间或尝试分批导入。"},status=500)

    def do_GET(self):
        try:
            self.handle_method()
        except (BrokenPipeError,ConnectionResetError):
            return
        except (ValueError,KeyError,TypeError,AttributeError,OverflowError) as e:
            self.send({'error':str(e)[:200]},status=400)
        except Exception:
            traceback.print_exc()
            self.send({'error':'服务异常，请查看日志'},status=500)

    do_POST=do_GET


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument('command',nargs='?',default='serve',choices=['serve','collect','daily','weekly','monthly','backup','init','restore'])
    parser.add_argument('--from-file',type=Path)
    parser.add_argument('--port',type=int,default=8765)
    parser.add_argument('--no-schedule',action='store_true')
    args = parser.parse_args()
    with jobs.exclusive():
        if args.command=='restore':
            if not args.from_file:
                raise SystemExit('恢复需要 --from-file 备份路径')
            jobs.restore(args.from_file)
        st.init()
        if args.command in ('init','restore'):
            print(st.DATA)
        elif args.command!='serve':
            print(jobs.perform(args.command))
        else:
            with LocalServer(('127.0.0.1',args.port),Handler) as server:
                if not args.no_schedule:
                    threading.Thread(target=jobs.scheduler,name='schedule',daemon=True).start()
                print(f'http://127.0.0.1:{server.server_port}/',flush=True)
                server.serve_forever()


if __name__=='__main__':
    main()
