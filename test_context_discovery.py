"""End-to-end offline matching against public fixtures. No private terms go into the normal catalog."""
import datetime as dt
import json
import unittest
from unittest.mock import patch

import context_discovery as discovery
import context_import as bridge
import context_store as private
import store as st
from test_context import ContextCase,conversation
from test_browser_context import visit

AS_OF=dt.datetime(2026,12,31,12,tzinfo=dt.timezone.utc)


def library():
    """Only insert into the caller's temporary test database."""
    with st.connect(True) as db:
        def add(source,title,number,when,description=""):
            data=json.loads(db.execute("SELECT info FROM sources WHERE id=?",(source,)).fetchone()[0])
            url=f"https://public.example.org/story-{number}"
            st.merge_items(db,data,[dict(url=url,title=title,note=description,published="2026-08-01")],when)
        db.execute("UPDATE sources SET enabled=1 WHERE id IN ('hn','github')")
        add("hn","Rust 和 WebAssembly 的模块边界",1,"2026-12-30T16:01:00+00:00",
            "研究 Rust 工具链中的 Wasm 模块接口和实际部署。")
        add("github","Rust 入门教程",2,"2026-12-27T10:15:00+00:00")
        add("github","MCP token budgets",3,"2026-12-29T07:30:00+00:00")
        add("hn","OrbitCanvas runs offline",4,"2026-12-29T07:30:00+00:00")
        add("github","OrbitCanvas for notebooks",5,"2026-12-28T07:30:00+00:00")
        add("hn","QuietWidget turns notes into maps",6,"2026-12-28T07:30:00+00:00")
        add("github","Working with QuietWidget",7,"2026-12-29T07:30:00+00:00")


class Matching(ContextCase):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.object(st,"now",return_value=AS_OF))
        library()

    def test_context_discovery_requires_time_support_and_active_sources(self):
        self.save([conversation(prompt="我想用 OrbitCanvas 接 MCP。本人私有标记 ZZ386。",title="QuietWidget")])
        result=bridge.action('discover',{"days":7})
        self.assertNotIn('ZZ386',st.dump(result))
        names={x["topic"]:x for x in result['matches']}
        self.assertTrue(names["rust"]["later"])
        self.assertEqual(names["rust"]["seen"],"2026-12-31")
        self.assertEqual(names["rust"]["item"]["published"],"2026-08-01")
        self.assertTrue(any(t["name"]=="WebAssembly" for t in names["rust"]["adjacent"]))
        self.assertFalse(names["mcp"]["later"])
        self.assertEqual([x["name"] for x in result["intersections"]],["OrbitCanvas"])
        self.assertEqual(result['intersections'][0]['families'],2)
        self.assertEqual(private.search({"body_only":True,"q":"QuietWidget","exact":True})['total'],0)
        with st.connect(True) as db:
            db.execute("UPDATE sources SET enabled=0 WHERE id='hn'")
        result=discovery.discover({})
        self.assertFalse(result["intersections"])
        self.assertFalse(any(r['later'] for r in result['matches']))
        with self.assertRaises(ValueError):
            discovery.discover({'days':1000})

    def test_weak_browser_evidence_needs_two_days_and_no_assistant_evidence(self):
        row=conversation(prompt="I want to read about Rust.")
        row["mapping"]["a1"]["message"]["content"]["parts"]=["I use QuietWidget"]
        self.save([row],replies=True)
        self.save([visit(title="OrbitCanvas and MCP",day=1),visit("other.example.org",day=1,title="OrbitCanvas demos")])
        self.assertFalse(discovery.discover({})["intersections"])
        self.save([visit(title="OrbitCanvas tutorial",day=2)])
        result=discovery.discover({})
        self.assertEqual([(x["name"],x["days"],x["threads"]) for x in result['intersections']],[("OrbitCanvas",2,0)])
        private.undo(dict(id=private.overview()['batches'][0]['id'],confirm=True))
        self.assertFalse(discovery.discover({})["intersections"])

    def test_match_existing_labels_after_creation_and_relabel_without_text(self):
        draft=self.open([dict(role='user',text="开始学习 WebAssembly")])
        self.confirm(draft,self.review(draft))
        old=next(t["id"] for t in private.overview()['topics'] if t["name"]=="WebAssembly")
        self.assertTrue(old.startswith("vocab-"))
        with st.connect(True) as db:
            node=st.edit_node(db,dict(zh="网页汇编",aliases=["Wasm"],level=0,interest=0))
        self.assertEqual(private.overview()['topics'][0].get('link'),node['id'])
        with self.assertRaises(ValueError):
            private.reindex({})
        r=private.reindex(dict(confirm=True,link=old))
        self.assertEqual(r["linked"],1)
        topic=private.overview()['topics'][0]
        self.assertEqual(topic["id"],node['id'])
        self.assertFalse(private.overview()['totals']['retained'])
        private.follow({"id":topic['id'],"enabled":True})
        self.assertEqual(private.followed(),{topic['id']})

    def test_reindex_updates_new_terms_but_excludes_assistants(self):
        row=conversation(prompt="我想用 OrbitCanvas",title="QuietWidget")
        row["mapping"]["a1"]["message"]["content"]["parts"]=["Use OrbitCanvas and QuietWidget"]
        self.save([row],replies=True)
        self.save([visit(title="OrbitCanvas manual",day=2)])
        with st.connect(True) as db:
            key=st.edit_node(db,dict(zh="轨道画布",aliases=["OrbitCanvas"],level=0,interest=0))["id"]
            st.edit_node(db,dict(zh="QuietWidget"))
        self.assertEqual(private.reindex(dict(confirm=True))['updated'],2)
        self.assertEqual(private.reindex(dict(confirm=True))['updated'],0)
        result=private.search(dict(topic=key))
        self.assertEqual(sorted(r['role'] for r in result['items']),['me','visit'])
        self.assertFalse(any(t['name']=="QuietWidget" for t in private.overview()['topics']))
        with st.connect() as db:
            self.assertEqual(st.node(db,key)['level'],0)
        self.assertFalse(private.followed())
