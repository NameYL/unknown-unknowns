"""Offline fixtures. Never write inside the user's data folder, request real sources, or spend tokens."""
import contextlib
import datetime as dt
import gzip
import io
import json
import socket
import sqlite3
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET

import adapters
import app
import channels
import engine
import feeds
import identity
import insights
import jobs
import reporting
import signals
import store as st
import subscriptions

S=feeds._BY_ID
DAY=dt.date(2026,12,30)
WHEN='2026-12-30T00:01:00+00:00'
NOW=dt.datetime.fromisoformat(WHEN)
RSS=b"""<rss version="2.0"><channel><item><title>A &amp; B</title><link>/first</link>
<description>Maps https://github.com/org/lib and https://arxiv.org/abs/2612.12345.</description>
</item></channel></rss>"""


def material(title="Example",url="https://example.org/first",**extra):
    return dict(title=title,url=url,note="Public example",metric=1,domain="软件工程")|extra


class Isolated(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root=Path(tmp.name)
        self.enterContext(patch.multiple(st,DATA=root,DB=root/"test.db"))
        self.enterContext(patch.dict("os.environ",UU_DATA=str(root)))
        self.enterContext(patch.object(socket,"getaddrinfo",side_effect=AssertionError("offline test")))
        st.init()


class IdentityAndArchive(Isolated):
    def test_paper_versions_and_distinct_release_events(self):
        forms=["https://arxiv.org/abs/2601.00033v2","https://arxiv.org/pdf/2601.00033v1.pdf",
               "https://doi.org/10.48550/arXiv.2601.00033","https://huggingface.co/papers/2601.00033",
               "http://export.arxiv.org/html/2601.00033v3"]
        self.assertEqual({identity.canonical(url) for url in forms},{"paper:2601.00033"})
        self.assertEqual(identity.canonical("https://arxiv.org/pdf/math.GT/0309136v1.pdf"),"paper:math.gt/0309136")
        root="https://github.com/A/B"
        self.assertEqual(identity.canonical(root+".git"),identity.canonical(root.lower()+"/?utm_source=test"))
        self.assertNotEqual(identity.canonical(root+"/blob/main/a"),identity.canonical(root+"/blob/main/b"))
        def evt(v):
            return identity.event(dict(url=root+"/releases/tag/"+v))
        self.assertEqual(evt("v1.1.0-rc1"),evt("1.1.0"))
        self.assertNotEqual(evt("v1.1.0"),evt("v1.1.1"))

    def test_repo_rename_then_reused_url(self):
        first=material("Org/Old","https://github.com/Org/Old",repo_id=12)
        moved=material("New/Name","https://github.com/New/Name",repo_id=12)
        with st.connect(True) as db:
            st.merge_items(db,S["github"],[first],WHEN)
            stable=st.items(db)["items"][0]["id"]
            self.assertEqual(st.merge_items(db,S["github"],[moved],WHEN)[0],0)
            self.assertEqual(st.item_key(db,first['url']),stable)
            self.assertEqual(st.item_key(db,moved['url']),stable)
            self.assertEqual(st.merge_items(db,S["github"],[first|dict(repo_id=77)],WHEN)[0],1)
            self.assertNotEqual(st.item_key(db,first['url']),stable)
            self.assertEqual(st.item_key(db,moved['url']),stable)
            self.assertEqual(st.evidence(db,stable)['item']['title'],"New/Name")

    def test_rename_with_earlier_community_copy_preserves_bookmark(self):
        moved="https://github.com/new/name"
        with st.connect(True) as db:
            st.merge_items(db,S['weekly'],[material("TwinBridge",moved)],"2026-11-11")
            earlier=st.item_key(db,moved)
            st.save_item(db,earlier,True)
            st.merge_items(db,S["github"],[material("Original","https://github.com/org/a",repo_id=1)],"2026-11-12")
            key=st.item_key(db,"https://github.com/org/a")
            st.merge_items(db,S["github"],[material("Example",moved,repo_id=1)],WHEN)
            self.assertEqual(st.items(db)["total"],1)
            self.assertEqual(st.evidence(db,earlier)['item']['id'],key)
            self.assertEqual(st.evidence(db,key)['item']['seen'],"2026-11-11")
            self.assertTrue(st.evidence(db,key)['saved'])
            self.assertEqual(st.items(db,"TwinBridge",mode='multiple')['total'],1)
            self.assertEqual(len(st.evidence(db,key)['history']),2)

    def test_version_migration_is_idempotent_and_preserves_feedback(self):
        reporting.publish_daily(DAY.isoformat())
        with st.connect(True) as db:
            card=reporting.report(db,'daily',DAY.isoformat())['cards'][0]
            st.feedback(db,dict(card_id=card['id'],action='first'))
            db.execute("UPDATE sources SET enabled=0 WHERE id='weekly'")
            st.put(db,'settings',{'daily':'08:19'})
            st.merge_items(db,S['hn'],[material(note='机器学习的异常检测')],WHEN)
            k=st.items(db)['items'][0]['id']
            db.execute("INSERT INTO observations VALUES(?,?,?,?)",(k,'weekly',WHEN,1))
            for name in ("search","origins","aliases","doc_numbers"):
                db.execute("DELETE FROM "+name)
            st.put(db,'index.version',0)
            snapshot={name:db.execute('SELECT * FROM '+name).fetchall() for name in ('feedback','reports','nodes','cards')}
        st.init()
        st.init()
        with st.connect() as db:
            self.assertEqual(st.items(db,"异常检测",mode="multiple")["total"],1)
            self.assertEqual(st.config(db)['daily'],'08:19')
            self.assertFalse(next(s for s in st.sources(db) if s['id']=='weekly')['enabled'])
            for name,rows in snapshot.items():
                self.assertEqual(db.execute('SELECT * FROM '+name).fetchall(),rows)
            self.assertEqual(db.execute("PRAGMA integrity_check").fetchone()[0],"ok")

    def test_upgrades_preserve_local_records_and_require_opt_in_for_new_sources(self):
        with st.connect(True) as db:
            enabled={r[0] for r in db.execute("SELECT id FROM sources WHERE enabled=1")}
            self.assertEqual(enabled,{s['id'] for s in S.values() if s['enabled']})
            key=next(iter(enabled))
            db.execute("DELETE FROM sources WHERE id=?",(key,))
            db.execute("UPDATE nodes SET data=json_set(data,'$.published','')")
            original=dict(db.execute("SELECT id,data FROM nodes"))
        st.init()
        with st.connect() as db:
            self.assertEqual({r[0] for r in db.execute("SELECT id FROM sources WHERE enabled=1")},enabled-{key})
            self.assertEqual(dict(db.execute("SELECT id,data FROM nodes")),original)

    def test_search_cjk_english_literal_and_user_alias(self):
        with st.connect(True) as db:
            st.merge_items(db,S["weekly"],[material('Cache layers',note='面向数据库的细粒度并发控制')],WHEN)
            self.assertEqual(st.items(db,'数据库',lang="中文")['total'],1)
            self.assertEqual(st.items(db,'缓存')['total'],1)
            self.assertEqual(st.items(db,'缓存',exact=True)['total'],0)
            self.assertEqual(st.items(db,'细粒度并发',exact=True)['total'],1)
            st.edit_node(db,dict(zh="雪山",en="Cache layers",aliases=['玉龙']))
            self.assertEqual(st.items(db,"玉龙")['total'],1)
            for q in ('"+"',") OR *","-- AND title:!!!",'😄'):
                self.assertIn('total',st.items(db,q))

    def test_origin_evidence_incoming_and_provenance(self):
        github="https://github.com/org/lib"
        p=material("Paper",url="https://arxiv.org/abs/2612.12345",extra=github)
        with st.connect(True) as db:
            st.merge_items(db,S['hf'],[p],WHEN)
            st.merge_items(db,S["ax_lo"],[p|dict(note="算法依据")],WHEN)
            st.merge_items(db,S["github"],[material("Code",github,repo_id=2)],WHEN)
            self.assertEqual(st.items(db,mode="links")["total"],1)
            self.assertEqual(st.items(db,mode="cited")["total"],1)
            edge=st.evidence(db,st.item_key(db,github))['incoming'][0]
            self.assertEqual(edge['label'],'关联实现')
            self.assertEqual(st.items(db,'算法依据',source='ax_lo')['total'],1)
            db.execute("UPDATE sources SET enabled=0 WHERE id='hf'")
            item=next(i for i in reporting.candidate_input(db,DAY.isoformat())['items'] if i['title']=='Paper')
            self.assertEqual(item['sources'],['ax_lo'])
            self.assertEqual(item['source'],'ax_lo')
            db.execute("UPDATE sources SET enabled=0 WHERE id='ax_lo'")
            self.assertFalse(any(i['title']=='Paper' for i in reporting.candidate_input(db,DAY.isoformat())['items']))
            self.assertEqual(st.items(db,source='hf')['total'],1)

    def test_source_metrics_compare_same_discussion_only(self):
        a=material(via='https://news.ycombinator.com/item?id=7')
        with st.connect(True) as db:
            st.merge_items(db,S['hn'],[a],WHEN)
            b=a|dict(metric=200,via='https://news.ycombinator.com/item?id=8')
            self.assertEqual(st.merge_items(db,S['hn'],[b],"2026-12-31"),(0,0))
            self.assertEqual(st.merge_items(db,S['hn'],[b|dict(metric=301)],"2027-01-01"),(0,1))
            i=st.items(db,mode="growth")["items"][0]
            self.assertEqual(i["growth"],101)
            self.assertEqual(len(i["discussions"]),2)

    def test_invalid_links_and_unsafe_repo_id(self):
        with st.connect(True) as db:
            invalid=['javascript:1','file:///etc','https://user:pwd@demo.org','http://localhost/a',
                     'https://127.0.0.1','https://10.3.4.5/','http://[::1]/','https://b.org:abc/',
                     'https://demo.org/a\nz','https://demo.org/'+('a'*2049)]
            self.assertFalse(any(st.clean_url(url) for url in invalid))
            self.assertEqual(st.merge_items(db,S["hn"],[material(url=u) for u in invalid],WHEN),(0,0))
            a=material(url="https://github.com/a/b",repo_id=88)
            st.merge_items(db,S["hn"],[a],WHEN)
            self.assertFalse(db.execute("SELECT 1 FROM aliases WHERE alias='github:88'").fetchone())


class SourceTests(Isolated):
    def test_subscribe_preview_confirm_once_and_export(self):
        with patch("feeds._fetch",return_value=RSS) as fetch:
            preview=subscriptions.preview(dict(url="https://news.example.org/rss.xml",lang="中文",name="A & B"))
        self.assertEqual(fetch.call_args.kwargs,dict(custom=True,fakeip=False))
        with st.connect(True) as db:
            self.assertEqual(st.items(db)["total"],0)
            self.assertEqual(preview['count'],1)
            result=subscriptions.confirm(db,preview['token'])
            self.assertEqual(result['added'],1)
            with self.assertRaises(ValueError):
                subscriptions.confirm(db,preview['token'])
            exported=ET.fromstring(subscriptions.opml(db))
            links=[el.attrib["xmlUrl"] for el in exported.findall('.//outline[@xmlUrl]')]
            self.assertIn("https://news.example.org/rss.xml",links)
            self.assertNotIn(S['github']['url'],links)
            self.assertEqual(st.items(db,mode="links")['items'][0]['url'],'https://news.example.org/first')
            self.assertEqual(len(st.items(db)['items'][0]['references']),2)
            uid=result['source']['id']
        st.init()
        with st.connect() as db:
            self.assertIn(uid,{s['id'] for s in st.sources(db) if s['enabled']})
        with self.assertRaises(ValueError):
            subscriptions.preview(dict(url="https://news.example.org/rss.xml"))

    def test_expired_tokens_do_not_add_sources(self):
        with patch("feeds._fetch",return_value=RSS):
            token=subscriptions.preview(dict(url="https://news.example.org/rss"))["token"]
        with st.connect(True) as db:
            db.execute("UPDATE cache SET at='2020-01-01'")
            with self.assertRaises(ValueError):
                subscriptions.confirm(db,token)
            self.assertFalse(st.items(db)["total"])

    def test_custom_url_public_tls_and_per_host_proxy(self):
        for url in ['https://localhost/','https://[::1]/','http://outside.org/rss','https://user@host.org',
                    'https://outside.org:8443','https://domain.com/key?token=123','https://domain.com/%73ecret',
                    'https://outside.lan','https://outside.org/#private','https://outside.org/\npath']:
            with self.subTest(url=url),self.assertRaises(ValueError):
                feeds.custom_url(url)
        for address in ['127.0.0.1','::1','fe80::1','::ffff:127.0.0.1','192.168.10.2','198.18.2.3','224.0.0.1']:
            answer=[(socket.AF_INET,socket.SOCK_STREAM,6,"",(address,443))]
            with patch("socket.getaddrinfo",return_value=answer),patch('socket.socket') as net:
                with self.assertRaises(ValueError):
                    feeds._public_socket(("outside.org",443),1,custom_host="outside.org")
                net.assert_not_called()
                if address=='198.18.2.3':
                    feeds._public_socket(("outside.org",443),1,custom_host="outside.org",fakeip=True)
                    net.return_value.connect.assert_called_once_with((address,443))
                    with self.assertRaises(ValueError):
                        feeds._public_socket(("elsewhere.org",443),1,custom_host="outside.org",fakeip=True)

    def test_block_oversized_gzip_malformed_xml_or_redirects(self):
        self.assertEqual(feeds._decode(gzip.compress(RSS)),RSS)
        with patch.object(feeds,"MAX_BYTES",15),self.assertRaises(ValueError):
            feeds._decode(gzip.compress(RSS))
        for body in (b"<html/>",b'<!DOCTYPE xml><rss/>',b'<!ENTITY b "c"><rss/>'):
            with patch('feeds._fetch',return_value=body),self.assertRaises(ValueError):
                subscriptions.preview(dict(url='https://reader.example.org/'))
        with patch("feeds._request",return_value=(303,{"Location":"https://other.example/"},b'')) as req:
            with self.assertRaises(feeds.FetchError):
                feeds._fetch("https://site.example.org/feed",custom=True)
            req.assert_called_once()

    def test_hf_wrong_date_tries_previous_day_but_respects_limits(self):
        paper=dict(id='2612.00162',title='Trial',summary='Observation',publishedAt='2026-12-24')
        with patch('feeds._json',side_effect=[feeds.FetchError('https://example.org/',400),[{'paper':paper}]]):
            one,=feeds._hf(S['hf'],DAY)
            self.assertIn('2026-12-29',one['signal'])
            self.assertEqual(one['published'],'2026-12-24')
        with patch('feeds._json',side_effect=feeds.FetchError('https://example.org/',429)) as fn:
            with self.assertRaises(feeds.FetchError):
                list(feeds._hf(S['hf'],DAY))
            fn.assert_called_once()

    def test_public_manifests_only_common_direct_workspace_dependencies(self):
        top='[workspace.dependencies]\nbase="2"\nlocal={path="other"}\noptional="3"\nunused="1"'
        left='[dependencies]\nbase.workspace=true\nlocal.workspace=true\noptional="3"'
        right='[dependencies]\nbase.workspace=true\nlocal.workspace=true\noptional.workspace=true'
        with patch('adapters._file',side_effect=[top,left,right]):
            row,=adapters._dependencies(S['codex_deps'],DAY)
            self.assertEqual(row['title'],'Codex → base')
            self.assertIn('/core/',row['extra'])
            self.assertIn('/cli/',row['via'])

    def test_journal_metadata_only_not_a_summarized_paper(self):
        paper=dict(title=["Observation"],DOI="10.1055/example",published={'date-parts':[[2026,12]]})
        with patch('feeds._json',return_value={'message':{'items':[paper,paper|dict(DOI='invalid')]}}):
            row,=feeds._journal(S['j_safety'],DAY)
            self.assertTrue(row["metadata_only"])
            self.assertEqual((row["published"],row["note"]),("",""))
            self.assertIn("仅题录",row["signal"])
        self.assertEqual(engine.recommend(str(DAY),[row],[],[],{'weights':{'frontier':100}},[]),[])

    def test_hf_and_release_adapters(self):
        example=dict(id='public/asset',likes=13,tags=['license:apache-2.0','region:fr'])
        with patch('feeds._json',return_value=[example,example|dict(private=True),example|dict(gated=True)]):
            item,=adapters._hf_assets(S['hf_models'],DAY)
            self.assertEqual(item['url'],"https://huggingface.co/public/asset")
            self.assertNotIn('region:',item['note'])
        atom=b"""<feed><entry><title>v1.0.0-rc</title>
              <link href="https://github.com/org/name/releases/tag/v1.0.0-rc"/></entry></feed>"""
        item,=feeds._entries(atom,S['fds_release'],None,5)
        self.assertIn('测试构建',item['signal'])
        self.assertTrue(item['title'].startswith('FDS'))

    def test_weekly_digest_is_structured_and_untrusted(self):
        text="## 工具\n1、[Project](https://repo.example.org/a)\n\n中文资料描述\n## 随笔\n2、[Ignore](https://example.org/b)\n其他"
        with patch('adapters._latest',return_value=(123,'https://via.example.org/',text)):
            item,=adapters._digests(S['weekly'],DAY)
        self.assertEqual(item['kind'],'project')
        self.assertEqual(item['title'],'Project')
        self.assertEqual(item['via'],'https://via.example.org/')

    def test_backoff_precedes_manual_and_runs_are_independent(self):
        src=S['j_fire']|dict(last_ok=WHEN,retry_at="")
        self.assertFalse(jobs.eligible_source(src,NOW+dt.timedelta(hours=6)))
        self.assertTrue(jobs.eligible_source(src,NOW+dt.timedelta(hours=24)))
        self.assertTrue(jobs.eligible_source(src,NOW,manual=True))
        self.assertFalse(jobs.eligible_source(src|dict(retry_at='2026-12-31T00:00:00+00:00'),NOW,manual=True))
        limited=feeds.FetchError("https://foo.org/",429,"30000")
        self.assertGreaterEqual(jobs._retry_after(limited,0),30000)
        def read(src,since):
            if src['id']=='hf':
                raise limited
            return [material()]
        with patch('feeds.collect',side_effect=read),contextlib.redirect_stdout(io.StringIO()):
            jobs.collect(only=['hn','hf'])
        with st.connect() as db:
            states={s['id']:s for s in st.sources(db)}
            self.assertEqual(states['hn']['check']['added'],1)
            self.assertEqual(states['hf']['check']['ok'],0)
            self.assertTrue(states['hf']['retry_at'])
            self.assertFalse(states['hf']['last_ok'])
            self.assertIsNone(st.get(db,'last_collect'))
            self.assertIsNone(states['weekly']['recent'])


class SignalAndOutcomeTests(Isolated):
    def test_display_name_on_new_exports_preserves_archived_titles(self):
        day=str(DAY)
        reporting.publish_daily(day)
        for kind in ('weekly','monthly'):
            reporting.aggregate(kind,day)
        with st.connect(True) as db:
            rss=ET.fromstring(app.rss(db))
            self.assertEqual(rss.findtext('channel/title'),'另见 · Unknown Unknowns')
            self.assertEqual(rss.findtext('channel/link'),'http://127.0.0.1:8765/')
            self.assertEqual(ET.fromstring(subscriptions.opml(db)).findtext('head/title'),'另见 · 已启用的 RSS 与 Atom')
            for kind,title in [('daily','另见日报'),('weekly','另见周报'),('monthly','另见月报')]:
                self.assertEqual(app.export(db,kind,day,'md').decode().splitlines()[0],f'# {day} · {title}')
            db.execute("UPDATE reports SET title='归档原题' WHERE kind='daily'")
        st.init()
        with st.connect() as db:
            self.assertEqual(app.export(db,'daily',day,'md').decode().splitlines()[0],f'# {day} · 归档原题')

    def test_multiple_desks_same_publisher_reprints_and_mention_excerpts(self):
        a=material("Wasm and pipelines",id="a",source="ax_lo",sources=['ax_lo','github'])
        b=material("WebAssembly in compilers",id="b",source="ax_pl",url="https://example.org/b")
        self.assertEqual(signals.detect([a,b],[]),[])
        c=b|dict(source="github",title="Wasm and pipelines")
        self.assertEqual(signals.detect([a,c],[]),[])
        c=c|dict(title="Project update",note="Testing WebAssembly on devices")
        result=signals.detect([a,c],[])
        g=next(g for g in result if g['name']=='WebAssembly')
        self.assertEqual((g["count"],g["families"],g['status']),(2,2,'outside'))
        self.assertEqual({e['excerpt']['word'] for e in g['examples']},{'Wasm','WebAssembly'})
        n=st.blank("user-1")|dict(zh="用户别名",aliases=["Wasm"])
        self.assertEqual(signals.detect([a,c],[n])[0]['status'],'unrated')
        self.assertEqual(signals.detect([a,c],[n|dict(level=3)])[0]['status'],'known')
        self.assertEqual(channels.feed_family('news.example.org',feeds.SOURCES),
                         channels.feed_family('www.news.example.org',feeds.SOURCES))

    def test_active_secondary_does_not_disappear_when_primary_paused(self):
        with st.connect(True) as db:
            a=material("Wasm in cloud")
            st.merge_items(db,S['github'],[a|dict(repo_id=3)],WHEN)
            st.merge_items(db,S['weekly'],[a],WHEN)
            st.merge_items(db,S['hn'],[a|dict(url='https://example.org/b',title="Wasm in games")],WHEN)
            db.execute("UPDATE sources SET enabled=0 WHERE id='github'")
            with patch.object(st,'now',return_value=NOW):
                result=signals.overview(db,7)
            self.assertEqual(result['docs'],2)
            self.assertEqual({e['source'] for e in result['groups'][0]['examples']},{'weekly','hn'})

    def test_birth_window_latency_and_outcome_denominators(self):
        reporting.publish_daily(str(DAY))
        with st.connect(True) as db:
            cards=reporting.report(db,'daily',str(DAY))['cards']
            def vote(i,action):
                return st.feedback(db,dict(card_id=cards[i]['id'],action=action,selected=True))
            for action in ('first','unexpected','valuable','read'):
                vote(0,action)
            vote(1,'first')
            vote(2,'heard')
            vote(2,'not_now')
            vote(3,'star')
            metrics=insights.evaluation(db)
            self.assertEqual(metrics['rates']['novel'],insights.fraction(2,3))
            self.assertEqual(metrics['rates']['discovery'],insights.fraction(1,2))
            self.assertEqual(metrics['rates']['novel_value'],insights.fraction(1,1))
            self.assertEqual(metrics['rates']['serendipity'],insights.fraction(1,1))
            self.assertEqual(metrics['rates']['link'],insights.fraction(0,0))
            self.assertIsNone(metrics['link_validity'])
            self.assertEqual(metrics['read'],1)
            vote(0,'not_now')
            self.assertNotIn('valuable',st.actions(db,cards[0]['id']))
            self.assertEqual(insights.evaluation(db)['rates']['serendipity'],insights.fraction(0,1))
            self.assertIn('unexpected',st.actions(db,cards[0]['id']))

    def test_edition_replacement_keeps_actions_out_of_current_statistics(self):
        reporting.publish_daily(str(DAY))
        with st.connect(True) as db:
            ids=[r['id'] for r in insights.published(db)]
            st.feedback(db,dict(card_id=ids[-1],action='valuable'))
            db.execute("UPDATE reports SET ids=? WHERE kind='daily'",(st.dump(ids[:1]),))
            metrics=insights.evaluation(db)
            self.assertEqual(metrics['total'],1)
            self.assertIsNone(metrics['accuracy'])
            self.assertIn('valuable',st.actions(db,ids[-1]))
            self.assertEqual(len(ET.fromstring(app.rss(db)).findall(".//item")),1)

    def test_cross_midnight_in_local_timezone_and_no_preinstall_zeros(self):
        with st.connect(True) as db,patch.object(st,'now',return_value=NOW):
            st.put(db,'installed','2026-12-29T16:00:00+00:00')
            st.merge_items(db,S['weekly'],[material()],"2026-12-29T16:23:00+00:00")
            overview=insights.overview(db,7)
            self.assertEqual(overview['days_available'],1)
            self.assertEqual(overview['history'][-1]['added'],1)
            self.assertFalse(overview['history'][-2]['available'])
            self.assertIsNone(overview['history'][-1]['valuable'])
            self.assertIsNone(overview['prior'])
            self.assertEqual(overview['sources'][0]['exclusive'],1)
            with self.assertRaises(ValueError):
                insights.overview(db,0)

    def test_wilson_empty_and_small_sample(self):
        self.assertEqual(insights.fraction(0,0),dict(yes=0,n=0,rate=None,interval=None))
        self.assertEqual(insights.fraction(0,1)['interval'],[0.,.7935])
        self.assertEqual(insights.fraction(1,1)['interval'],[.2065,1.])
        self.assertEqual(insights.fraction(5,10)['interval'],[.2366,.7634])

    def test_ratings_reversible_manual_edits_win_and_review_is_independent(self):
        reporting.publish_daily(str(DAY))
        with st.connect(True) as db:
            c=reporting.report(db,'daily',str(DAY))['cards'][0]
            key=c['node_id']
            original=st.node(db,key)
            def vote(action,selected=True,**kw):
                st.feedback(db,dict(action=action,selected=selected,card_id=c['id'],**kw))
            vote('master')
            vote('first')
            self.assertEqual(st.node(db,key)['level'],1)
            vote('first',False)
            self.assertEqual(st.node(db,key),original)
            vote('impact',note='Changed requirements')
            vote('impact',False)
            self.assertEqual(st.node(db,key),original)
            vote('first')
            st.edit_node(db,dict(id=key,level=5,evidence="本人调整"))
            vote('first',False)
            self.assertEqual(st.node(db,key)['level'],5)
            with self.assertRaises(ValueError):
                st.review(db,c['id'],'again')
            vote('study')
            st.review(db,c['id'],'apply')
            st.review(db,c['id'],'apply')
            self.assertEqual(st.review_queue(db)[0]['stage'],2)
            st.review(db,c['id'],'again')
            self.assertEqual(st.review_queue(db)[0]['stage'],0)
            self.assertEqual(st.node(db,key)['level'],5)
            vote('study',False)
            self.assertFalse(st.review_queue(db))

    def test_independent_rotation_without_external_data(self):
        with st.connect() as db:
            nodes=st.nodes(db)
        altered=[n|dict(zh="changed",level=5,interest=5,description="private",url="https://example.org/x") for n in nodes]
        for weight in [engine.DEFAULT,dict(explore=100)]:
            days=[]
            for i in range(8):
                day=str(DAY+dt.timedelta(days=i))
                settings=dict(weights=weight)
                left=[c for c in engine.recommend(day,[],nodes,[],settings,[]) if c["lane"]=='explore']
                less=[dict(action='dislike',node_id=c['node_id'],domain=c['domain']) for c in left]
                right=engine.recommend(day,[],altered,left,settings|dict(focus='private',strategy='wide'),less)
                self.assertEqual(left,[c for c in right if c['lane']=='explore'])
                self.assertFalse({c['url'] for c in left}&set(days))
                days.extend(c['url'] for c in left)

    def test_feedback_arm_silence_and_same_card_weights(self):
        v=dict(day="2026-12-29",card_id='c1',node_id='x',domain="测试",action="valuable")
        def score(flags):
            return engine._feedback(str(DAY),flags)[0]("测试","x")
        self.assertEqual(score([]),score([v|dict(action=x) for x in ('read','later','star','expected')]))
        self.assertEqual(score([v]),score([v]*500))
        self.assertEqual(score([v]),score([v,v|dict(action="impact")]))
        self.assertEqual(score([v|dict(card_id=str(i)) for i in range(2)]),
                         score([v|dict(card_id=str(i)) for i in range(4)]))
        self.assertEqual(score([v|dict(day="2027-01-02")]),0.)
