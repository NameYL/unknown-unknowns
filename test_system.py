"""Offline tests of the persistence, budget and catch-up boundaries."""
import datetime as dt
from pathlib import Path
import tempfile
import unittest
import copy
from unittest.mock import patch
import os
import json
import sqlite3
import app
import store as st
import jobs
import models
import reporting as rp
import import_notes


class SystemTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.path=Path(self.tmp.name)
        pp=patch.multiple(st,DATA=self.path,DB=self.path/'test.db')
        pp.start()
        self.addCleanup(self.tmp.cleanup)
        self.addCleanup(pp.stop)
        st.init()

    def test_publication_no_inferred_knowledge(self):
        day='2026-12-30'
        rp.publish_daily(day)
        with st.connect(True) as db:
            report=rp.report(db,'daily',day)
            self.assertTrue(report['cards'])
            c=report['cards'][0]
            key=c['node_id']
            self.assertEqual(st.node(db,key)['level'],0)
            def mark(a,**kw):
                return st.feedback(db,dict(card_id=c['id'],action=a,**kw))
            mark('later')
            self.assertEqual(st.node(db,key)['level'],0)
            self.assertNotIn('later',mark('later'))
            mark('first')
            mark('valuable')
            mark('impact',note='切换方案')
            self.assertEqual(st.node(db,key)['level'],1)
            self.assertEqual(rp.evaluation(db)['valuable_novel'],1)
            mark('correct',level=3,note='自评')
            mark('dislike')
            self.assertEqual(st.node(db,key)['level'],3)
            self.assertIn('切换方案',st.node(db,key)['applications'])
            self.assertIn('推荐依据',app.export(db,'daily',day,'md').decode())
            self.assertTrue(json.loads(app.export(db,'archive','','json'))['feedback'])
        rp.aggregate('weekly',day)
        rp.aggregate('monthly','2027-01-01')
        with st.connect() as db:
            self.assertIn('理解程度',rp.report(db,'monthly','2027-01-01')['body'])

    def test_merge_growth_search(self):
        with st.connect(True) as db:
            item=dict(title='公开系统 Disk',kind='paper',url='https://arxiv.org/abs/2601.10000v1',metric=2)
            src=st.sources(db)[0]
            self.assertEqual(st.merge_items(db,src,[item],'2026-03-11'),(1,0))
            self.assertEqual(st.merge_items(db,src,[item|dict(metric=34)],'2026-03-12'),(0,1))
            self.assertEqual(st.merge_items(db,st.sources(db)[1],[item|dict(url='https://huggingface.co/papers/2601.10000')],'2026-03-13'),(0,0))
            self.assertEqual(len(st.items(db,'Disk')['items'][0]['sources']),2)
            self.assertEqual(st.items(db,'系统')['total'],1)
            self.assertEqual(st.merge_items(db,src,[item|dict(url='javascript:1')],'2026-03-14'),(0,0))

    def test_catchup_coalesces_and_no_duplicate(self):
        t=dt.datetime.fromisoformat('2026-12-30T09:30:00+08:00')
        with st.connect(True) as db:
            s=st.config(db)
            st.put(db,'installed',(t-dt.timedelta(days=60)).isoformat())
            due=list(jobs.due(db,t,s))
            self.assertEqual(len(due),5)
            self.assertIn(('daily','2026-12-30'),due)
            self.assertIn(('weekly','2026-12-27'),due)
            for task,slot in due:
                db.execute("INSERT INTO jobs VALUES(?,?,'done',?,'')",(task,slot,st.stamp()))
            self.assertFalse(list(jobs.due(db,t,s)))
            st.put(db,'last_collect',t.isoformat())
            self.assertEqual([k for k,v in jobs.due(db,t+dt.timedelta(hours=2),s)],['collect'])

    def test_migrations_preserve_edits(self):
        with st.connect(True) as db:
            n=next(n for n in st.nodes(db) if n['prereqs'])
            st.edit_node(db,dict(id=n['id'],prereqs=[],level=5,evidence='自评'))
        st.init()
        with st.connect() as db:
            self.assertEqual(st.node(db,n['id'])['level'],5)
            self.assertFalse(db.execute("SELECT 1 FROM edges WHERE a=? AND kind='prerequisite'",(n['id'],)).fetchone())

    def test_cloud_denied_by_default(self):
        s=copy.deepcopy(st.DEFAULT)
        s['models']['deep'].update(provider='compatible',url='https://example.org/v1',model='example',input_price=1,output_price=5)
        with patch.dict(os.environ,{},clear=True), patch.object(models.Inference,'post') as post:
            self.assertIsNone(models.Inference(s).run('deep',{'x':1}))
            post.assert_not_called()
        with patch.dict(os.environ,{'UU_ALLOW_CLOUD':'1','UU_API_KEY':'test','UU_API_BASE':'https://example.org/v1'}), patch.object(models.Inference,'post') as post:
            self.assertIsNone(models.Inference(s).run('deep',{'x':1}))
            post.assert_not_called()

    def test_cached_budget(self):
        s=copy.deepcopy(st.DEFAULT)
        s['models']['deep'].update(provider='compatible',url='https://example.org/v1',model='example',input_price=1,output_price=5)
        s.update(budget_day=.1,budget_month=.2)
        with patch.dict(os.environ,{'UU_ALLOW_CLOUD':'1','UU_API_KEY':'test','UU_API_BASE':'https://example.org/v1'}),patch.object(models.Inference,'post',return_value=dict(choices=[dict(message=dict(content='{"summary":"摘要"}'))],usage=dict(prompt_tokens=100,completion_tokens=100))) as post:
            inf=models.Inference(s)
            for _ in range(2): self.assertEqual(inf.run('deep',{'x':1})['summary'],'摘要')
            self.assertEqual(post.call_count,1)
        with st.connect() as db:
            row=models.usage(db,s)
            self.assertEqual(row['cache_hits'],1)
            self.assertAlmostEqual(row['today_usd'],.0006)

    def test_backup_restore_and_notes(self):
        with st.connect() as db:
            self.assertTrue(list(import_notes.detect('Rust and Tokio',st.nodes(db))))
            st.put(db,'test',123)
        path=jobs.backup()
        with st.connect() as db:
            st.put(db,'test',456)
        # Select a separate path so timestamped backup cannot replace the input.
        import shutil
        copy=shutil.copy(path,self.path/'input.db')
        jobs.restore(copy)
        with st.connect() as db:
            self.assertEqual(st.get(db,'test'),123)

    def test_weights(self):
        with st.connect() as db:
            with self.assertRaises(ValueError):
                app.settings_update(db,dict(weights={'x':120}))
            app.settings_update(db,dict(strategy='wide',interval=4))
            self.assertEqual(st.config(db)['interval'],4)


if __name__=='__main__':
    unittest.main()
