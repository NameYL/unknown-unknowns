"""Synthetic fixtures only. The tests never access an installed browser or its profile."""
import contextlib
import datetime as dt
from pathlib import Path
import sqlite3
from unittest.mock import patch
import unittest

import context_browser as browser
import context_import as bridge
import context_store as private
import store as st
import reporting
from test_context import ContextCase,conversation,encode,zip_bytes


def visit(host='learning.example.org',day=20,title='Rust 入门',**more):
    instant=dt.datetime(2026,12,day,16,20,tzinfo=dt.timezone.utc)
    return dict(url='https://'+host+'/unretained-path?utm_medium=rare-token',title=title,
                time_usec=int(instant.timestamp()*1e6),client_id="discard-this-id")|more


def history_zip():
    return zip_bytes({"Takeout/Chrome/History.json":{"Browser History":[
        visit(),visit(),visit(day=21),visit('course.example.org',day=22),
        visit("sites.example.org",day=22,title="WebAssembly on the server"),
        visit('docs.example.org',day=23,title="WebAssembly for systems"),
        visit('learning.example.org',day=24,title='和先前问题无关的标题'),
        visit('mail.example.org',title='mail private'),
        visit('s.example.org',page_transition='RELOAD'),
        visit('127.0.0.1'),visit(title=''),visit(url="file:///home/private"),
        visit(url="https://host.example.org/search?q=very-sensitive",title="sensitive search"),
        visit(url="https://host.example.org/?access_token=very-sensitive",title="sensitive params")
    ]},"Takeout/Chrome/Passwords.csv":"Password,Avoid","Takeout/Chrome/Bookmarks.html":"<html>unknown",
        "Takeout/Chrome/Autofill.json":["card information"]})


def history_database(kind):
    with contextlib.closing(sqlite3.connect(":memory:")) as db:
        db.executescript("CREATE TABLE unused (contents TEXT); INSERT INTO unused VALUES ('must-never-surface');")
        row=visit()
        if kind=="chromium":
            db.executescript("""CREATE TABLE urls(id INTEGER PRIMARY KEY,title TEXT,url TEXT);
                             CREATE TABLE visits(id INTEGER PRIMARY KEY,url INTEGER,visit_time INTEGER);""")
            db.execute("INSERT INTO urls VALUES(1,?,?)",(row["title"],row["url"]))
            db.execute("INSERT INTO visits VALUES(1,1,?)",(row["time_usec"]+browser.WIN_TO_UNIX,))
        elif kind=="firefox":
            db.executescript("""CREATE TABLE moz_places(id INTEGER PRIMARY KEY,title TEXT,url TEXT);
                             CREATE TABLE moz_historyvisits(id INTEGER PRIMARY KEY,place_id INTEGER,visit_date INTEGER);""")
            db.execute("INSERT INTO moz_places VALUES(1,?,?)",(row["title"],row["url"]))
            db.execute("INSERT INTO moz_historyvisits VALUES(1,1,?)",(row["time_usec"],))
        elif kind=="view":
            db.executescript("""CREATE TABLE visits(url,visit_time);
                             CREATE VIEW urls AS SELECT 1 id,contents title,contents url FROM unused;""")
        db.commit()
        return db.serialize()


class BrowserContext(ContextCase):
    def test_readme_walkthrough_works_offline_and_can_be_undone(self):
        samples=Path(__file__).resolve().parent/'examples'
        batches=[]
        for name,kind,count in [('demo-note.md','notes',1),('demo-visits.csv','browser',4)]:
            path=samples/name
            preview=self.open(path.read_bytes(),path.suffix[1:],kind)
            result=self.confirm(preview,self.review(preview))
            self.assertEqual(result['added'],count)
            batches.append(result['id'])
        view=private.overview()
        self.assertEqual(view['totals']['retained'],0)
        self.assertEqual(view['totals']['web_retained'],0)
        topics={row['name']:row for row in view['topics']}
        self.assertEqual((topics['WebAssembly']['days'],topics['WebAssembly']['count']),(2,0))
        self.assertEqual((topics['Rust 语言']['days'],topics['Rust 语言']['count']),(2,1))
        for batch in reversed(batches):
            private.undo(dict(id=batch,confirm=True))
        self.assertEqual(private.overview()['totals']['messages'],0)

    def test_import_filter_and_distinguish_from_personal_statements(self):
        with st.connect() as db:
            before=reporting.candidate_input(db,'2026-12-29')
        d=self.open(history_zip(),'zip')
        self.assertEqual(d["platform"],"browser")
        self.assertEqual(d['counts']['visits'],6)
        self.assertEqual((d['counts']['own'],d['duplicates'],d['ignored_files']),(0,1,3))
        self.assertEqual(d['browser_skips'],{'private':5,'redirect':1,'empty':1})
        with self.assertRaises(ValueError):
            self.review(d,mode="text",replies=True)
        r=self.review(d)
        self.assertEqual(r['counts']['added'],5)
        self.assertEqual(r['counts']['omitted'],1)
        for val in ["unretained-path","rare-token","very-sensitive","discard-this-id","Password","mail private"]:
            self.assertNotIn(val,st.dump(r)+st.dump(d))
        batch=self.confirm(d,r)
        v=private.overview()
        topics={x['name']:x for x in v['topics']}
        self.assertEqual((v['totals']['own'],v['totals']['threads'],v['totals']['visits']),(0,0,5))
        self.assertEqual((v['totals']['sites'],v['totals']['visit_days']),(4,4))
        self.assertEqual((topics["Rust 语言"]["days"],topics["Rust 语言"]["sites"]),(3,2))
        self.assertEqual(topics["WebAssembly"]["days"],2)
        self.assertEqual(topics['WebAssembly']['count'],0)
        self.assertFalse(v["recent"] or v['intents'])
        self.assertFalse(private.search({"q":"Rust"})["total"])
        self.assertEqual(private.search({"role":"visit","topic":"rust"})["total"],3)
        with self.assertRaises(ValueError):
            private.handoff({})
        with private.connect() as db:
            dumped=' '.join(db.iterdump())
        for val in ("example.org","Rust 入门","16:20","utm_medium"):
            self.assertNotIn(val,dumped)
        with st.connect() as db:
            self.assertEqual(before,reporting.candidate_input(db,'2026-12-29'))
        private.undo({"id":batch['id'],"confirm":True})
        self.assertFalse(private.overview()['totals']['visits'])

    def test_visit_day_and_site_filters_titles_only_and_cross_platform(self):
        self.save([conversation()])
        raw=zip_bytes({"History - Home.json":dict(history=[
            visit(),visit(day=21),visit(day=22),visit('course.example.org',day=23),
            visit('ignored.example.org',destination_url="https://example.org")])})
        d=self.open(raw,'zip','browser')
        r=self.review(d,mode="text",query="learning",after="2026-12-21",before="2026-12-22")
        self.assertEqual((r["counts"]["added"],r["total"]),(2,1))
        self.confirm(d,r)
        v=private.overview()
        rust=next(t for t in v['topics'] if t["id"]=="rust")
        self.assertEqual((rust['threads'],rust['count'],rust['visits'],rust['days']),(1,1,2,2))
        public=private.search(dict(role="visit",q="Rust"))
        self.assertEqual(public["total"],2)
        for record in public['items']:
            self.assertTrue(record["at"].endswith("T16:00:00+00:00"))
            self.assertEqual(record['title'],"learning.example.org")
            self.assertNotIn("unretained-path",st.dump(record))
        self.assertNotIn("Rust 入门",st.dump(private.handoff({})))
        self.assertNotIn("learning.example.org",st.dump(private.handoff({})))
        with self.assertRaises(ValueError):
            private.handoff({"platform":"browser"})

    def test_csv_jsonl_and_native_history_copies(self):
        csv="标题,网址,访问时间\nRust 入门,https://learning.example.org/a,2026-12-21 00:20:00"
        for suffix,data in [('csv',csv),("jsonl",encode(visit())),('sqlite',history_database('firefox')),
                            ('db',history_database('chromium'))]:
            with self.subTest(suffix=suffix):
                d=self.open(data,suffix,"browser")
                self.assertEqual(d["counts"]["visits"],1)
                v=self.review(d,mode="text")
                self.assertEqual((v["counts"]["added"],v["counts"]["duplicates"]),
                                 (1,0) if suffix=="csv" else (0,1))
                self.assertNotIn("must-never-surface",st.dump(v))
                self.confirm(d,v)
        self.assertEqual(private.overview()['totals']['visits'],1)
        with self.assertRaises(ValueError):
            self.open(history_database('view'),'db','browser')
        with self.assertRaises(ValueError):
            self.open(history_database('firefox'),'sqlite','auto')
        with self.assertRaises(ValueError):
            self.open("Title,URL,password,username\nRust,https://example.org/,example,user","csv","browser")

    def test_sensitive_unsupported_and_invalid_records(self):
        for url in ["file:///a","https://admin.example.org", "http://localhost:8000", "https://192.168.1.3/a",
                    "http://host.local/home","https://sub.domain.org/oauth/callback",
                    "https://test@host.example.org/","https://test.example.org/?%71=secret",
                    "https://notion.so/private","https://chatgpt.com/c/id","https://example.org/#token=foo"]:
            with self.subTest(url=url),self.assertRaises(ValueError):
                self.open([visit(url=url)],"json","browser")
        for row in [visit(title='private - Google Search'),visit(title='https://another.example.org/private'),
                    visit(incognito=True),visit(time_usec=""),visit(time_usec=0)]:
            with self.assertRaises(ValueError):
                self.open({"history":[row]},"json","browser")
        self.assertFalse(private.path().exists() or bridge.SESSIONS)

    def test_stream_large_wrapper_and_malformed_tail(self):
        data=encode({"Browser History":[visit(day=1+i%25,title="Rust #"+str(i)) for i in range(1000)]})
        with patch("context_formats.MAX_RECORD",70000):
            d=self.open(data,"json","browser")
            self.assertEqual(d["counts"]["visits"],1000)
        bridge.action("discard",dict(token=d["token"]))
        with self.assertRaises(ValueError):
            self.open(data[:-1],"json","browser")
        self.assertFalse(bridge.SESSIONS or private.path().exists())


if __name__=="__main__":
    unittest.main()
