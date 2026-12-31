"""Offline acceptance fixtures for local chat import. Every write is inside a fresh UU_DATA."""
import contextlib
import datetime as dt
import io
import json
import os
from pathlib import Path
import socket
import sqlite3
import tempfile
import time
import unittest
from unittest.mock import patch
import zipfile

import app
import context_formats as fmt
import context_import as bridge
import context_store as private
import engine
import jobs
import reporting
import store as st

DATE="2026-12-28T20:01:00+00:00"


def encode(data):
    return json.dumps(data,ensure_ascii=False).encode()


def zip_bytes(records):
    out=io.BytesIO()
    with zipfile.ZipFile(out,"w",zipfile.ZIP_DEFLATED) as z:
        for name,data in records.items():
            z.writestr(name,data if isinstance(data,(bytes,str)) else encode(data))
    return out.getvalue()


def conversation(key="one",title="测试 · 系统设计",prompt="我想学会多智能体协作，怎么正确使用 MCP？"):
    mapping={"root":{"id":"root","parent":None,"message":None}}
    for i,parent,role,text in [
        ("sys","root","system","hidden system command"),
        ("u1","sys","user",prompt),
        ("a1","u1","assistant","我的建议仅为示例。assistant-only-foreign"),
        ("abandoned","a1","user","This was replaced. wrong-branch"),
        ("u2","a1","user","我决定用 Rust 实现原型。我的邮箱 visible@example.org，手机 13912345678。"),
        ("hidden","u2","user","hidden-custom-context"),
        ("tool","hidden","tool","SEARCH TOOL OUTPUT"),
        ("a2","tool","assistant","试着画一张概念图。"),
    ]:
        message=dict(id=key+i,author=dict(role=role),content=dict(content_type="text",parts=[text]),
                     create_time=DATE,metadata={})
        if i=="hidden":
            message["metadata"]["is_visually_hidden_from_conversation"]=True
        mapping[i]=dict(id=i,parent=parent,message=message)
    mapping["u1"]["message"]["content"]["parts"].append({"content_type":"image_asset_pointer",
        "asset_pointer":"file-service://private-image-ref"})
    return dict(title=title,conversation_id=key,current_node="a2",mapping=mapping)


def gpt_zip():
    return zip_bytes({"archive/conversations-000.json":[conversation()],
                  "archive/conversations-001.json":[conversation("two","测试 · 形式化方法","如何把形式化验证应用到 Rattle？")],
                  "user.json":{"name":"account-information"},"audio.mp3":b"\x00",
                  "../conversations-999.json":[conversation("escape")],"chat.html":"<script>no()</script>"})


class ContextCase(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root=Path(folder.name)
        self.enterContext(patch.multiple(st,DATA=root,DB=root/"discovery.db"))
        self.enterContext(patch.dict(os.environ,UU_DATA=str(root)))
        self.enterContext(patch.object(socket,"getaddrinfo",side_effect=AssertionError("network access")))
        st.init()
        self.addCleanup(self.close)

    def close(self):
        for draft in list(bridge.SESSIONS.values()):
            bridge._forget(draft)

    def open(self,obj,suffix="json",kind="auto",token=None):
        raw=obj if isinstance(obj,bytes) else encode(obj) if not isinstance(obj,str) else obj.encode()
        return bridge.upload(io.BytesIO(raw),len(raw),suffix,kind,token)

    def review(self,d,**params):
        return bridge.action("review",{"token":d["token"]}|params)

    def confirm(self,d,v):
        return bridge.action("confirm",dict(token=d["token"],review=v["review"],confirm=True))

    def save(self,data,**opts):
        d=self.open(data)
        return self.confirm(d,self.review(d,mode="text",**opts))


class LocalContext(ContextCase):
    def test_chatgpt_numbered_zip_visible_branch_and_masked_messages(self):
        d=self.open(gpt_zip(),"zip","chatgpt")
        self.assertEqual(d["counts"]["threads"],2)
        self.assertEqual(d["counts"]["messages"],8)
        self.assertEqual(d["ignored_files"],4)
        v=self.review(d,mode="text")
        self.assertEqual((v["counts"]["added"],v["counts"]["masked"]),(4,2))
        serialized=st.dump(v)
        for name in ["visible@example.org","13912345678","assistant-only-foreign","wrong-branch",
                     "hidden-custom-context","private-image-ref","TOOL OUTPUT","hidden system","account-information"]:
            self.assertNotIn(name,serialized)
        self.assertIn("已隐藏邮箱",serialized)
        self.assertFalse(private.path().exists())
        self.confirm(d,v)
        self.assertEqual(private.overview()["totals"]["threads"],2)
        self.assertEqual(private.search(dict(q="rust"))["total"],2)
        self.assertEqual(private.search(dict(q="MCP"))["total"],1)

    def test_scope_date_timezone_and_unknown_dates(self):
        d=self.open(gpt_zip(),"zip")
        self.assertFalse(self.review(d,before="2026-12-28")["review"])
        v=self.review(d,after="2026-12-29",before="2026-12-29",query="Rattle",mode='text')
        self.assertEqual(v['total'],1)
        self.assertEqual(v["counts"]["messages"],2)
        remaining=self.review(d,ids=[v["threads"][0]["thread"]])
        self.assertEqual(remaining["counts"]["messages"],2)
        self.assertTrue(all(r["thread"]!=v["threads"][0]["thread"] for r in remaining["items"]))
        with self.assertRaises(ValueError):
            self.review(d,after="2026-01-01",before="2025-12-31")
        e=self.open([dict(role="user",content="MCP question")])
        self.assertEqual(e['missing_dates'],1)
        self.assertFalse(self.review(e,after="2024-01-01")["review"])

    def test_exclude_selected_threads_and_prevent_confirmation_after_changed_scope(self):
        d=self.open(gpt_zip(),"zip")
        all_=self.review(d,mode="text",replies=True)
        k=all_["threads"][0]["thread"]
        only=self.review(d,mode="text",selection="include",ids=[k])
        self.assertEqual(only['counts']['added'],2)
        self.assertTrue(all(s["thread"]==k for s in only["items"]))
        with self.assertRaises(ValueError):
            self.confirm(d,all_)
        with self.assertRaises(ValueError):
            bridge.action('confirm',dict(token=d['token'],review=only['review']))
        self.assertFalse(private.path().exists())
        self.confirm(d,only)
        with self.assertRaises(ValueError):
            self.confirm(d,only)

    def test_minimal_mode_and_reversible_text_upgrade(self):
        raw=[conversation()]
        d=self.open(raw)
        minimal=self.review(d)
        self.assertEqual(minimal["counts"]["added"],2)
        first=self.confirm(d,minimal)
        with private.connect() as db:
            self.assertEqual(db.execute("SELECT count(*) FROM private_fts").fetchone()[0],0)
            self.assertEqual(db.execute("SELECT count(*) FROM entries WHERE body!='' OR title!=''").fetchone()[0],0)
        self.assertNotIn("系统设计",st.dump(private.search({})))
        self.assertFalse(private.search({'q':'MCP'})["total"])
        self.assertEqual(private.search({'topic':'mcp'})["total"],1)
        self.assertEqual(private.overview()['totals']['retained'],0)
        d=self.open(raw)
        v=self.review(d,mode="text",replies=True)
        self.assertEqual(v["counts"]["upgraded"],2)
        second=self.confirm(d,v)
        self.assertEqual(private.overview()["totals"]["messages"],4)
        self.assertEqual(private.search({'q':'MCP'})["total"],1)
        res=self.save(raw,replies=True)
        self.assertEqual((res['added'],res['duplicates'],res['id']),(0,4,""))
        self.assertEqual(len(private.overview()["batches"]),2)
        private.undo(dict(id=second['id'],confirm=True))
        self.assertEqual(private.overview()["totals"]["retained"],0)
        self.assertEqual(private.search({"topic":"mcp"})["total"],1)
        with private.connect() as db:
            self.assertFalse(db.execute("SELECT 1 FROM private_fts").fetchone())
        private.undo(dict(id=first['id'],confirm=True))
        self.assertEqual(private.overview()['totals']['messages'],0)

    def test_cancellation_expiration_and_unparseable_payload_never_create_user_file(self):
        d=self.open([conversation()])
        bridge.action("discard",{"token":d["token"]})
        with self.assertRaises(ValueError):
            self.review(d)
        e=self.open([conversation()])
        bridge.SESSIONS[e["token"]].expires=time.monotonic()-1
        bridge.reap()
        with self.assertRaises(ValueError):
            self.review(e)
        for raw,suffix in [(b"<script>",'json'),(b"SQLite format 3\x00sample",'txt'),
                           (b"PKinvalid","zip"),(zip_bytes({"chat.html":"<h1>hello</h1>"}),"zip")]:
            with self.subTest(suffix=suffix),self.assertRaises(ValueError):
                self.open(raw,suffix)
        self.assertFalse(bridge.SESSIONS)
        self.assertFalse(private.path().exists())

    def test_large_stream_boundaries_and_strict_fail_closed(self):
        rows=[dict(role='user',text=("一"*66000 if i==1 else "Agent memory"),id=i) for i in range(3)]
        self.assertEqual(self.open(rows)['counts']['messages'],3)
        with patch.object(fmt,'MAX_RECORD',100),self.assertRaises(ValueError):
            self.open(rows)
        with self.assertRaises(ValueError):
            self.open(encode(rows)[:-1])
        with self.assertRaises(ValueError):
            self.open([dict(mapping={"u":{"parent":"u","message":{"content":"a"}}},current_node="u")])

    def test_multiple_json_files_same_session_and_invalid_addition(self):
        d=self.open([conversation()])
        d=self.open([conversation("more")],token=d["token"])
        self.assertEqual(d['files'],2)
        self.assertEqual(self.review(d,mode='text')['counts']['added'],4)
        with self.assertRaises(ValueError):
            self.open(b"not-a-file",token=d['token'])
        with self.assertRaises(ValueError):
            self.review(d)

    def test_zip_and_http_limits(self):
        with patch.object(fmt,"MAX_EXPANDED",50),self.assertRaises(ValueError):
            self.open(gpt_zip(),"zip")
        with self.assertRaises(ValueError):
            bridge.upload(io.BytesIO(b''),fmt.MAX_FILE+1,'zip','auto')
        with self.assertRaises(ValueError):
            bridge.upload(io.BytesIO(b''),1234,'zip','auto')
        self.assertFalse(bridge.SESSIONS)

    def test_chatlab_qq_jsonl_requires_sender_and_excludes_everyone_else(self):
        rows=[dict(_type="header",chatlab={"version":"0.0.2"},meta={"platform":"qq","name":"组","ownerId":"100101"}),
              dict(_type="member",platformId="100101",accountName="A"),
              dict(_type="member",platformId="200202",accountName="B"),
              dict(_type="message",sender="100101",timestamp=1798440010,type=0,content="我有一个 Rust 问题"),
              dict(_type="message",sender="200202",timestamp=1798440011,type=0,content="other-person-only MCP"),
              dict(_type="message",sender="100101",timestamp=1798440012,type=1,content="image-payload")]
        d=self.open(b'\n'.join(map(encode,rows)),"jsonl")
        self.assertEqual(d['platform'],"qq")
        self.assertTrue(d['actors'][0]['owner'])
        for sender in ("","A","100101"):
            with self.assertRaises(ValueError):
                self.review(d,sender=sender)
        v=self.review(d,sender=d['actors'][0]['who'],mode='text')
        self.assertEqual(v['counts']['added'],1)
        self.assertNotIn('other-person-only',st.dump(v))
        self.confirm(d,v)
        self.assertNotIn('other-person-only',st.dump(private.search({})))
        self.assertEqual([t['id'] for t in private.overview()['topics']],['rust'])

    def test_qq_legacy_gb18030_and_quoted_multiline(self):
        text="""消息分组:我的好友
消息对象:测试会话
2025-1-1 8:10:22 小甲(100001)
学习 Rust
补充内容

2025-1-1 9:10:30 小乙(100002)
其他人的发言"""
        d=self.open(text.encode('gb18030'),"txt")
        self.assertEqual(d['platform'],"qq")
        self.assertEqual(len(d["actors"]),2)
        key=next(v['who'] for v in d["actors"] if v['label']=="小甲")
        v=self.review(d,mode="text",sender=key)
        self.assertEqual(v['counts']['added'],1)
        self.assertIn("补充内容",v["items"][0]["excerpt"])
        self.assertEqual(v['items'][0]["at"],"2025-01-01T00:10:22+00:00")

    def test_wechat_csv_text_and_chatlab(self):
        csv="会话,时间,发送者,内容\n组,2024-02-28 09:33:00,甲,如何理解 MCP？\n组,2024-02-28 09:34:00,乙,他人话题"
        text="2024-02-28 09:33 甲：我想了解 MCP\n2024-02-28 09:34 乙：他人话题"
        lab={"chatlab":{"version":"0.0.2"},"meta":{"platform":"wechat","groupId":"abc","name":"组"},
             "messages":[dict(sender="甲",content="MCP",timestamp=1770000000,type=0),
                         dict(sender="乙",content="他人话题",timestamp=1770000030,type=0)]}
        for doc,suffix in [(csv,"csv"),(text,"txt"),(lab,"json")]:
            d=self.open(doc,suffix,'wechat')
            key=next(i["who"] for i in d["actors"] if i['label'].split(" · ")[0]=="甲")
            v=self.review(d,sender=key,mode='text')
            self.assertNotIn("他人话题",st.dump(v))
            self.assertIn("MCP",st.dump(v))
            self.assertEqual(v["counts"]["added"],1)
            bridge.action("discard",{"token":d["token"]})

    def test_claude_telegram_and_codex(self):
        claude=[dict(name="A",uuid="C",chat_messages=[
            dict(uuid="u",sender="human",text="I prefer Rust",created_at=DATE),
            dict(uuid="a",sender="assistant",content=[{"type":"text","text":"answer"}]),
            dict(uuid="tool",sender="tool",text="tool")])]
        d=self.open(claude)
        self.assertEqual(d["platform"],"claude")
        self.assertEqual(self.review(d,mode="text",replies=True)["counts"]["added"],2)
        telegram={"personal_information":{"user_id":14},"chats":{"list":[dict(type="personal_chat",id=2,name="unit",messages=[
            dict(id=11,type="message",from_id="user14",date_unixtime="1798440010",text=["如何",{"type":"bold","text":"审计"}]),
            dict(id=12,type="message",from_id="user14",forwarded_from="other",text="forwarded")])]}}
        d=self.open(telegram)
        self.assertEqual(d['platform'],"telegram")
        self.assertTrue(d["actors"][0]['owner'])
        v=self.review(d,sender=d["actors"][0]["who"],mode="text")
        self.assertEqual(v["items"][0]["excerpt"],"如何审计")
        rows=[dict(type="session_meta",payload={"id":"session"}),
            dict(type="response_item",payload={"role":"user","content":"hidden-container"}),
            dict(type="event_msg",payload={"type":"user_message","message":"如何理解 Rust？"}),
            dict(type="event_msg",payload={"type":"agent_message","message":"reply"})]
        d=self.open(b'\n'.join(map(encode,rows)),'jsonl')
        self.assertEqual(d["platform"],"codex")
        self.assertEqual(self.review(d,mode="text")["counts"]["added"],1)

    def test_handoff_only_self_fts_and_no_raw_data_in_public_archive(self):
        phrase="PRIVATE-EXAMPLE-77"
        self.save([conversation(title="personal subject",prompt="我希望研究 "+phrase+" 与 KV cache")],replies=True)
        records=private.search({"q":"键值缓存"})
        self.assertEqual(records["total"],1)
        detail=private.around(dict(id=records["items"][0]['id']))
        self.assertIn("assistant-only-foreign",st.dump(detail))
        note=st.dump(private.handoff({}))
        self.assertIn(phrase,note)
        self.assertNotIn("assistant-only-foreign",note)
        reporting.publish_daily("2026-12-30")
        with st.connect() as db:
            for text in [st.dump(app.state(db)),app.rss(db).decode(),app.export(db,"archive","","json").decode(),
                         st.dump(reporting.candidate_input(db,"2026-12-31"))]:
                self.assertNotIn(phrase,text)
                self.assertNotIn("personal subject",text)
                self.assertNotIn("assistant-only-foreign",text)
        with contextlib.closing(sqlite3.connect(jobs.backup())) as db:
            self.assertNotIn(phrase,' '.join(db.iterdump()))

    def test_follow_opt_in_ranking_and_undo_isolation(self):
        day="2026-12-30"
        with st.connect() as db:
            before=reporting.candidate_input(db,day)
        saved=self.save([conversation()])
        with st.connect() as db:
            self.assertEqual(before,reporting.candidate_input(db,day))
        private.follow(dict(id="multi",enabled=True))
        with st.connect() as db:
            after=reporting.candidate_input(db,day)
            old=st.node(db,"multi")
            self.assertEqual(old["level"],0)
            self.assertNotIn("context_followed",old)
        self.assertTrue(next(n for n in after["nodes"] if n["id"]=="multi")["context_followed"])
        self.assertEqual([c for c in engine.recommend(**before) if c['lane']=='explore'],
                         [c for c in engine.recommend(**after) if c['lane']=='explore'])
        self.assertTrue(any(g["source"]=="multi" for g in private.overview()["suggestions"]))
        private.undo(dict(id=saved['id'],confirm=True))
        self.assertFalse(private.followed())
        with st.connect() as db:
            self.assertEqual(before,reporting.candidate_input(db,day))

    def test_secret_mask_and_note_selection(self):
        raw="sk-testabcdefghijklmn\ntest@example.org\n13911112222\npassword=hunter2\nhttps://example.org?a=secret"
        masked,n=private.mask(raw)
        self.assertEqual(n,5)
        for s in ('sk-test','test@','1391111','hunter2','a=secret'):
            self.assertNotIn(s,masked)
        d=self.open("# My study sheet\n今天学习控制理论。","md")
        self.assertEqual(d['platform'],'notes')
        self.assertIn("控制理论",st.dump(self.review(d)["topics"]))
        with self.assertRaises(ValueError):
            self.open("这是没有发言人的文字，不能默认算作本人内容","txt")

    def test_deepseek_v3_and_legacy_omit_tools_thoughts_and_siblings(self):
        rows=[dict(id=1,parent_id=None,role='USER',inserted_at=DATE,fragments=[
            dict(type='FILE',file_name="private attachment"),dict(type="REQUEST",content="如何学习 Rust？")]),
            dict(id=2,parent_id=1,role="ASSISTANT",inserted_at=DATE,fragments=[
                dict(type="THINK",content="private thoughts"),dict(type="RESPONSE",content="visible answer")]),
            dict(id=3,parent_id=1,role="ASSISTANT",fragments=[dict(type="RESPONSE",content="alternative path")])]
        session=dict(id='demo',title='DeepSeek',current_message_id=2,messages=rows)
        legacy=dict(id='demo',title='DeepSeek',mapping={
            str(m['id']):dict(message=dict(fragments=m['fragments'],inserted_at=DATE),parent=m['parent_id'])
            for m in rows[:2]})
        files={"manifest.json":{"export_format_version":3},"chat_sessions/demo.json":session,
               "chat_sessions/demo_files/1_image.json":session,"user.json":dict(name="other")}
        for obj,suffix in [(zip_bytes(files),"zip"),([legacy],"json")]:
            d=self.open(obj,suffix)
            self.assertEqual(d["platform"],'deepseek')
            v=self.review(d,mode="text",replies=True)
            self.assertEqual(v["counts"]["messages"],2)
            self.assertIn("visible answer",st.dump(v))
            for label in ["alternative path","private thoughts","private attachment"]:
                self.assertNotIn(label,st.dump(v))
            self.assertEqual(v["counts"]["duplicates"],0 if suffix=="zip" else 2)
            self.confirm(d,v)
        with self.assertRaises(ValueError):
            self.open(zip_bytes({"conversations.json":[dict(role="user",text="not a conversation tree")]}),"zip")

    def test_omit_personal_messages_on_different_pages_and_masked(self):
        records=[dict(role="user",text=f"Rust 记录 NOTE{i}",id=i+1,conversation_id="a") for i in range(24)]
        records[20]["text"]+=" contact@example.org"
        d=self.open(records)
        with self.assertRaises(ValueError):
            bridge.action("samples",dict(token=d['token']))
        v=self.review(d,mode="text")
        def page(n):
            return bridge.action('samples',dict(token=d['token'],thread=v['threads'][0]['thread'],offset=n))
        self.assertEqual([len(page(n)['items']) for n in (0,10,20)],[10,10,4])
        excluded=[page(n)['items'][1]['mid'] for n in (0,10,20)]
        final=self.review(d,mode="text",omit=excluded,skip_masked=True)
        self.assertEqual([final['counts'][k] for k in ('added','manual','skipped_masked')],[20,3,1])
        self.assertEqual(page(20)['items'][0]["reason"],"masked")
        self.assertEqual(page(20)['items'][1]["reason"],"manual")
        with self.assertRaises(ValueError):
            self.confirm(d,v)
        self.confirm(d,final)
        for name in ["NOTE1","NOTE11","NOTE20","NOTE21"]:
            self.assertEqual(private.search({"q":name})["total"],0)
        self.assertEqual(private.search({"q":"NOTE22"})["total"],1)

    def test_clock_only_transcript_is_not_a_date_and_actor_cannot_read_others(self):
        doc="我 09:16\n想了解 Rust\n小李 09:17\n不保存的私人发言\n12:30 我：继续学习 MCP\n小明撤回了一条消息\n其他文本"
        d=self.open(doc,"txt","wechat")
        self.assertEqual(len(d["actors"]),2)
        who=next(a['who'] for a in d["actors"] if a["label"]=="我")
        v=self.review(d,sender=who,mode="text")
        self.assertEqual((v["counts"]["added"],d["missing_dates"]),(2,3))
        s=bridge.action("samples",dict(token=d["token"],thread=v["threads"][0]["thread"]))
        self.assertNotIn("私人发言",st.dump(s))
        self.assertNotIn("其他文本",st.dump(s))
        self.assertFalse(self.review(d,sender=who,before="2026-12-31")["review"])
        self.assertEqual(bridge.action("samples",dict(token=d["token"],thread=s["items"][0]["thread"]))["total"],0)
        with self.assertRaises(ValueError):
            self.review(d,sender='bad')
        with self.assertRaises(ValueError):
            bridge.action("samples",dict(token=d["token"],thread=v["threads"][0]["thread"]))

    def test_incremental_short_transcripts_and_no_tool_messages(self):
        raw="我：Rust\n另一个人：其他文字"
        for doc in [raw,raw+"\n我：MCP"]:
            d=self.open(doc,'txt','qq')
            me=next(a['who'] for a in d['actors'] if a["label"]=="我")
            v=self.review(d,sender=me,mode="text")
            self.assertEqual(v['counts']['added'],1)
            self.confirm(d,v)
        self.assertEqual(private.overview()['totals']['threads'],1)
        data=[dict(role="tool",sender="fake",text="never import"),dict(role="user",text="Rust")]
        self.assertEqual(self.open(data)["actor_count"],0)
        masked,_=private.mask("Cookie: sid=first; other=qwerty\nAuthorization: Basic xyz\n中文sk-abcdefghijklmno")
        for txt in ("sid","qwerty","xyz","abcdefgh"):
            self.assertNotIn(txt,masked)

if __name__=="__main__":
    unittest.main()
