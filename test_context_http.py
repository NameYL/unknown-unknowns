"""Exercise the real request handler with in-memory HTTP streams and offline import fixtures."""
import io
import json
from types import SimpleNamespace
import threading
import unittest
import app
import context_import as bridge
import context_store as private
import store as st
from test_context import ContextCase,encode,gpt_zip


class Request:
    def __init__(self,raw):
        self.input=io.BytesIO(raw)
        self.output=io.BytesIO()

    def makefile(self,*args):
        return self.input

    def settimeout(self,timeout):
        pass

    def sendall(self,body):
        self.output.write(body)


class ContextHTTP(ContextCase):
    def request(self,action,body=b'{}',*,headers=None,method="POST",length=None,mime="application/json"):
        ordinary={"Host":"127.0.0.1:8876","Origin":"http://127.0.0.1:8876","X-UU-Context":"local-v1",
                  "Content-Type":mime,"Content-Length":str(len(body)) if length is None else length}
        lines=[method+" /api/context/"+action+" HTTP/1.1"]+[
            f"{k}: {v}" for k,v in (ordinary|(headers or {})).items() if v is not None]
        req=Request(("\r\n".join(lines)+"\r\n\r\n").encode()+body)
        app.Handler(req,("127.0.0.1",31337),SimpleNamespace(server_port=8876))
        response,data=req.output.getvalue().split(b"\r\n\r\n",1)
        self.assertIn(b"Cache-Control: no-store",response)
        self.assertNotIn(b"Access-Control-Allow-Origin",response)
        return int(response.split()[1]), json.loads(data)

    def test_reject_other_origins_get_url_secrets_and_non_json(self):
        for headers in [{"X-UU-Context":None},{"Origin":"https://other.example.org"},{"Origin":"null"},
                        {"Host":"other.example.org:8876"},{"Sec-Fetch-Site":"cross-site"}]:
            self.assertEqual(self.request("overview",headers=headers)[0],403)
        self.assertEqual(self.request("overview",method="GET")[0],403)
        self.assertEqual(self.request("search?q=do-not-log")[0],400)
        self.assertEqual(self.request("subpath/overview")[0],400)
        self.assertEqual(self.request("preview?path=private",mime='application/octet-stream')[0],400)
        self.assertEqual(self.request("overview",mime='text/plain')[0],400)
        self.assertEqual(self.request("overview",length=7)[0],400)
        self.assertEqual(self.request("overview",headers={'Transfer-Encoding':'chunked'})[0],400)
        self.assertFalse(private.path().exists())

    def test_post_preview_review_and_confirmation_exactly_once(self):
        code,opened=self.request('begin',encode({"format":"chatgpt"}))
        self.assertEqual(code,200)
        code,draft=self.request("preview?format=chatgpt&suffix=zip",gpt_zip(),headers={"X-UU-Draft":opened['token']},
                                mime="application/octet-stream")
        self.assertEqual(code,200)
        self.assertEqual(draft['counts']['threads'],2)
        code,preview=self.request("review",encode(dict(token=draft['token'],mode="text")))
        self.assertEqual(code,200)
        self.assertEqual(preview['counts']['added'],4)
        request=dict(token=draft['token'],review=preview['review'])
        self.assertEqual(self.request("confirm",encode(request))[0],400)
        self.assertFalse(private.path().exists())
        data=encode(request|{"confirm":True})
        code,result=self.request("confirm",data)
        self.assertEqual(code,200)
        self.assertEqual(self.request("confirm",data)[0],400)
        code,result2=self.request("undo",encode(dict(id=result["id"],confirm=True)))
        self.assertEqual((code,result2['removed']),(200,4))

    def test_invalid_body_and_file_errors_do_not_reflect_private_values(self):
        secret=b"ZZ-private-011223"
        for path,body,mime in [('review',b'{"token":'+secret,'application/json'),
                               ('preview?format=auto&suffix=json',secret,'application/octet-stream'),
                               ('preview?format=chatgpt&suffix=zip',secret,'application/octet-stream')]:
            code,result=self.request(path,body,mime=mime)
            self.assertEqual(code,400)
            self.assertNotIn(secret,encode(result))
        self.assertFalse(bridge.SESSIONS or private.path().exists())

    def test_cancel_during_processing_frees_slot_and_drops_temporary_data(self):
        key=bridge.begin('auto')['token']
        reached=threading.Event()
        resume=threading.Event()
        data=gpt_zip()
        errors=[]
        class SlowInput(io.BytesIO):
            def read(self,*a):
                reached.set()
                resume.wait(2)
                return super().read(*a)
        def read():
            try:
                bridge.upload(SlowInput(data),len(data),"zip","auto",key)
            except ValueError as ex:
                errors.append(str(ex))
        worker=threading.Thread(target=read)
        worker.start()
        self.assertTrue(reached.wait(2))
        self.assertTrue(bridge.action("discard",{"token":key})['ok'])
        resume.set()
        worker.join(3)
        self.assertFalse(worker.is_alive())
        self.assertIn("取消",errors[0])
        self.assertFalse(bridge.SESSIONS or private.path().exists())
        again=self.open(data,"zip")
        self.assertTrue(self.review(again)["review"])
        bridge.discard(again['token'])
        self.assertFalse(bridge.SESSIONS)

    def test_same_display_name_different_groups_are_separate_identities(self):
        d=self.open("会话,昵称,消息\n群一,同名,学习 Rust\n群二,同名,不是我的发言","csv","wechat")
        self.assertEqual(d['actor_count'],2)
        who=next(a['who'] for a in d['actors'] if '群一' in a['label'])
        result=self.review(d,sender=who,mode="text")
        self.assertNotIn("不是我的发言",st.dump(result))
        self.assertEqual(result["counts"]["added"],1)

if __name__=="__main__":
    unittest.main()
