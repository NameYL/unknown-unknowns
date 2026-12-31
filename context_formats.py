"""Local, read-only chat adapters. No browser sessions, accounts, API calls or database access.

Parsers emit only visible text with its role, stable identifier, conversation and time.
An IM sender always needs a manual selection in the preview, even if an owner is suggested.
"""
from __future__ import annotations
import csv
from collections import Counter
import datetime as dt
import hashlib
import io
import json
import math
import re
import zlib
from pathlib import PurePosixPath
from zoneinfo import ZoneInfo
import zipfile

import context_browser as browser

MIB = 1024 * 1024
MAX_FILE = 4 * 1024 * MIB
MAX_EXPANDED = 1024 * MIB
MAX_RECORD = 32 * MIB
MAX_TEXT = 96_000
FORMATS = {"auto", "chatgpt", "claude", "deepseek", "codex", "qq", "wechat", "telegram",
           "chatlab", "generic", "notes", "browser"}
SUFFIXES = {"zip","json","jsonl","ndjson","csv","tsv","txt","md","markdown","org","rst"}|browser.SQL_SUFFIXES
CONVERSATIONS = re.compile(r"conversations?(?:[-_. ]?\d+)?\.jsonl?$",re.I)
UTC=dt.timezone.utc
INCOMPATIBLE = "仅支持可阅读的导出文件。请选对话 JSON、明文记录或支持的 ZIP，不能读取客户端数据库和迁移备份。"


class FormatError(ValueError):
    """Public, content-free parser error."""


def digest(*values):
    data=json.dumps(values,ensure_ascii=True,separators=(',',':')).encode()
    return hashlib.sha256(data).hexdigest()[:40]


def string(value):
    return str(value).strip() if isinstance(value,(str,int,float)) and not isinstance(value,bool) else ""


def lines(value):
    """Do not stringify tool payloads, internal instructions, images or attachments."""
    if isinstance(value,str):
        return value
    if isinstance(value,list):
        parts=[]
        for part in value:
            if isinstance(part,str):
                parts.append(part)
            elif isinstance(part,dict) and part.get("type") in ("text","input_text","output_text","plain"):
                parts.append(string(part.get("text")))
        return "\n".join(parts)
    if isinstance(value,dict) and value.get("content_type","text") in ("text","multimodal_text"):
        return lines(value.get("parts",value.get("text","")))
    return ""


def timestamp(value,zone):
    raw=string(value)
    if not raw:
        return ""
    try:
        if re.fullmatch(r'-?\d{1,17}(?:\.\d+)?',raw):
            n=float(raw)
            if not math.isfinite(n):
                return ""
            if abs(n)>=1e14:
                n/=1e6
            elif abs(n)>=1e11:
                n/=1e3
            when=dt.datetime.fromtimestamp(n,UTC)
        else:
            raw=raw.replace("/","-").replace("年","-").replace("月","-").replace("日"," ")
            raw=re.sub(r"\s+"," ",raw.strip())
            raw=re.sub(r"(?<=-)(\d)(?=-| |T|$)",r"0\1",raw)
            raw=re.sub(r"(?<= )(\d)(?=:)",r"0\1",raw)
            when=dt.datetime.fromisoformat(raw.replace("Z","+00:00"))
            if when.tzinfo is None:
                when=when.replace(tzinfo=zone)
        return when.astimezone(UTC).isoformat(timespec="seconds")
    except (ValueError,OverflowError,OSError):
        return ""


def _read_json(reader):
    """Stream a top-level array, bounding a single conversation or standalone object."""
    decoder=json.JSONDecoder()
    buf=reader.read(65536).lstrip()
    if not buf:
        raise FormatError("没有找到 JSON 数据")
    wrapper=browser.HISTORY_PREFIX.match(buf)
    array=bool(wrapper) or buf.startswith("[")
    buf=buf[wrapper.end():] if wrapper else buf[1:] if array else buf
    need_comma=False
    while True:
        buf=buf.lstrip()
        while not buf:
            chunk=reader.read(65536)
            if not chunk:
                if not array and need_comma:
                    return
                raise FormatError("JSON 结尾不完整，请使用原始导出文件")
            buf=chunk.lstrip()
        if array and buf.startswith(']'):
            tail=buf[1:].lstrip()
            if wrapper:
                while not tail:
                    chunk=reader.read(65536)
                    if not chunk:
                        break
                    tail=chunk.lstrip()
                if not tail.startswith('}'):
                    raise FormatError("浏览历史 JSON 格式不完整，请使用原始的历史文件")
                tail=tail[1:]
            if tail.strip() or any(t.strip() for t in iter(lambda:reader.read(65536),"")):
                raise FormatError("JSON 末尾存在额外内容")
            return
        if need_comma:
            if not array or buf[0]!=',':
                raise FormatError("JSON 结构不完整。逐行记录请使用 JSONL")
            buf=buf[1:].lstrip()
            while not buf:
                chunk=reader.read(65536)
                if not chunk:
                    raise FormatError("JSON 结尾不完整")
                buf=chunk.lstrip()
        if not buf.startswith("{"):
            if wrapper:
                raise FormatError("浏览历史中有不可读条目，请检查导出文件是否包含明文历史记录")
            raise FormatError("需要包含会话或消息对象的 JSON")
        while True:
            try:
                row,pos=decoder.raw_decode(buf)
                break
            except json.JSONDecodeError:
                if len(buf)>=MAX_RECORD:
                    raise FormatError("单个会话或 JSON 对象超过 32 Mi 字符，请拆分或使用 JSONL")
                chunk=reader.read(min(MAX_RECORD-len(buf),max(65536,len(buf))))
                if not chunk:
                    raise FormatError("JSON 解析失败，请选择完整的原始导出文件") from None
                buf+=chunk
        if pos>MAX_RECORD:
            raise FormatError("单个会话过大，请拆分或使用 JSONL")
        if wrapper:
            yield {"__history_entry__":row}
        else:
            yield row
        need_comma=True
        buf=buf[pos:]


def _json_lines(reader):
    number=0
    while True:
        line=reader.readline(MAX_RECORD+1)
        if not line:
            return
        number+=1
        if len(line)>MAX_RECORD:
            raise FormatError(f"第 {number} 行过大，请拆分后再试")
        if not line.strip():
            continue
        try:
            obj=json.loads(line)
        except (ValueError,RecursionError):
            raise FormatError(f"第 {number} 行 JSON 解析失败，请检查导出格式") from None
        if not isinstance(obj,dict):
            raise FormatError(f"第 {number} 行不是消息对象")
        yield obj


def _active_path(mapping,current):
    """Discard regenerated and edited siblings. Do not treat ambiguous leaves as one dialogue."""
    if not isinstance(mapping,dict) or not mapping:
        return []
    if not current:
        parents={string(v.get("parent")) for v in mapping.values() if isinstance(v,dict)}
        leaves=[k for k,v in mapping.items() if k not in parents and isinstance(v,dict)]
        def order(k):
            message=mapping[k].get("message")
            message=message if isinstance(message,dict) else {}
            return (timestamp(_value(message,"create_time","inserted_at","created_at"),UTC),
                    int(k) if k.isdigit() and len(k)<20 else 0,k)
        if not leaves:
            return []
        current=max(leaves,key=order)
    path,seen=[],set()
    while current:
        if current in seen or current not in mapping or not isinstance(mapping[current],dict):
            return []
        seen.add(current)
        node=mapping[current]
        m=node.get("message")
        if isinstance(m,dict):
            path.append((current,m))
        current=string(node.get("parent"))
    return path[::-1]


def _value(d,*names):
    for name in names:
        if name in d and d[name] not in ('',None):
            return d[name]
    return ""


def _chat_platform(value):
    return {"qq":"qq","wechat":"wechat","weixin":"wechat","wx":"wechat","telegram":"telegram",
            "微信":"wechat"}.get(string(value).casefold(),"chatlab")


def _participant(raw):
    m=re.match(r"^(.*?)[(<（]([^()<>（）]{1,100})[)>）]$",raw.strip())
    if m and (m[2].isdigit() or "@" in m[2]):
        return m[2],m[1].strip() or m[2]
    return raw.strip(),raw.strip()


_CLOCK=r"(?:[01]?\d|2[0-3]):[0-5]\d(?::[0-5]\d)?"
_DATE=r"(?:(?:20|19)\d\d[-/年]\d{1,2}[-/月]\d{1,2}日?\s+)?"+_CLOCK
DATE_FIRST=re.compile(r"^\[?("+_DATE+r")\]?\s+(.{1,120}?)(?:[：:]\s*(.*))?$")
NAME_FIRST=re.compile(r"^(.{1,120}?)\s+\[?("+_DATE+r")\]?\s*(?:[：:]\s*(.*))?$")
DATE_ONLY=re.compile(r"^\[?("+_DATE+r")\]?$")
NAME_ONLY=re.compile(r"^([^\s：:/]{1,45})[：:]\s*(.*)$")
PLACEHOLDER=re.compile(r"^\[(?:图片|动画表情|语音|视频|文件|表情|消息记录|链接|红包|转账|image|video|audio)\]$",re.I)
SEPARATOR=re.compile(r"^(?:[-=─]{5,}|(?:今天|昨天|前天|星期[一二三四五六日天]|昨天[上下]午)(?:\s*"+_CLOCK+r")?|"
                     r"(?:以上是|以下为|以下是|以下内容是).{0,100}聊天记录.{0,20}|.{0,60}撤回了一条消息)$")


class Reader:
    def __init__(self,emit,kind,zone):
        self.emit=emit
        self.kind=kind
        self.zone=ZoneInfo(zone)
        self.skipped=0
        self.ignored_files=0
        self.browser_skips=Counter()
        self.fallbacks=0
        self.invalid_threads=0
        self.missing_dates=0
        self.truncated=0
        self.text_size=0
        self.count=0
        self.platform=""
        self.thread=""
        self.title=""
        self.members={}
        self.owner=""
        self.file_key=""
        self.archive=""
        self.positions=Counter()
        self.repeat={}

    def start(self,platform,thread,title):
        valid_zip={"dialogue":{"chatgpt","claude","deepseek"},"session":{"deepseek"},
                   "telegram":{"telegram"},"browser":{"browser"}}
        if self.archive and platform not in valid_zip[self.archive]:
            raise FormatError("压缩包内未识别出对应平台的会话。通用消息请单独选择明文文件。")
        if self.kind in ("qq","wechat","telegram") and platform in ("generic","chatlab"):
            platform=self.kind
        if self.kind not in ("auto",platform) and not (
                self.kind=="chatlab" and platform in ("qq","wechat","telegram")):
            raise FormatError("文件结构与所选平台不匹配，请改用自动识别或检查导出格式")
        if self.platform and self.platform!=platform:
            raise FormatError("一个批次只支持同一平台，请分开导入")
        self.platform=platform
        self.title=string(title)[:200]
        if len(string(thread))>1024:
            raise FormatError("会话标识过长")
        self.thread=digest(platform,string(thread) or self.title or self.file_key)

    def add(self,role,text,at="",mid="",sender="",label=""):
        if not isinstance(text,str) or not text.strip() or PLACEHOLDER.fullmatch(text.strip()):
            self.skipped+=1
            return
        if role not in ("me","assistant","participant","visit") or (role=="participant" and not string(sender)):
            self.skipped+=1
            return
        if len(string(sender))>512 or len(string(mid))>2048:
            raise FormatError("消息或发言人标识过长")
        if self.count>=500_000:
            raise FormatError("单批最多解析 50 万条文字，请分批导入")
        self.text_size+=len(text)
        if self.text_size>180*MIB:
            raise FormatError("单批可读消息超过 180 Mi 字符，请分批导入")
        self.count+=1
        self.positions[self.thread]+=1
        when=timestamp(at,self.zone)
        if not when:
            self.missing_dates+=1
        if len(text)>MAX_TEXT:
            self.truncated+=1
        raw=string(sender) if role=="participant" else role
        who=digest(self.platform,role,raw)
        if string(mid):
            key=digest(self.thread,who,"id",string(mid))
        else:
            fp=digest(self.thread,who,when,text.strip())
            # Distinct same-second utterances are preserved during an incremental import.
            n=self.repeat.get(fp,0)
            self.repeat[fp]=n+1
            key=digest(fp,n)
        self.emit(key,self.platform,self.thread,self.title,self.positions[self.thread],when,role,who,
                  (string(label) or raw)[:100],raw[-4:] if raw.isdigit() and len(raw)>4 else "",
                  bool(raw and raw==self.owner),text[:MAX_TEXT])

    def session(self,row):
        """DeepSeek v3 uses a per-chat array of nodes with parent_id and current_message_id."""
        mapping={}
        for m in row['messages']:
            if not isinstance(m,dict) or 'parent_id' not in m:
                self.invalid_threads+=1
                return
            key=string(_value(m,"id","message_id"))
            if not key or key in mapping:
                self.invalid_threads+=1
                return
            mapping[key]=dict(message=m,parent=string(m.get("parent_id")))
        if not string(row.get('id')) or not string(row.get('current_message_id')):
            self.invalid_threads+=1
            return
        self.tree(dict(id=row['id'],title=row.get("title"),mapping=mapping,
                       current_node=row['current_message_id']),deepseek=True)

    def tree(self,row,deepseek=False):
        mapping=row["mapping"]
        path=_active_path(mapping,string(row.get("current_node")))
        if not path:
            self.invalid_threads+=1
            return
        if not row.get("current_node"):
            self.fallbacks+=1
        platform="deepseek" if deepseek or any("fragments" in m for k,m in path) else "chatgpt"
        self.start(platform,_value(row,"conversation_id","id","uuid") or path[0][0],
                   row.get("title"))
        self.skipped+=max(0,len(mapping)-len(path)-sum(1 for n in mapping.values()
            if isinstance(n,dict) and not n.get('message')))
        for node_id,msg in path:
            meta=msg.get("metadata") or {}
            author=msg.get("author") or {}
            role=author.get("role") if isinstance(author,dict) else author
            if platform=="deepseek":
                role=string(role or msg.get('role')).casefold()
                fragments=[f for f in (msg.get("fragments") or []) if isinstance(f,dict)
                           and f.get("type") in ("REQUEST","RESPONSE")]
                # Some legacy exports omit role. Mixed roles cannot be attributed safely.
                kinds={f["type"] for f in fragments}
                inferred="user" if kinds=={"REQUEST"} else "assistant" if kinds=={"RESPONSE"} else ""
                if not inferred or (role and role!=inferred):
                    self.skipped+=1
                    continue
                role=inferred
            if (role not in ("user","assistant") or msg.get("recipient") not in (None,"","all")
                    or meta.get("is_visually_hidden_from_conversation") or msg.get("channel") in ("analysis","commentary")
                    or msg.get("is_visually_hidden_from_conversation")):
                self.skipped+=1
                continue
            if platform=="deepseek":
                text="\n".join(string(f.get("content","")) for f in fragments)
            else:
                text=lines(msg.get("content"))
            self.add("me" if role=="user" else "assistant",text,
                     _value(msg,"create_time","inserted_at","created_at"),msg.get("id") or node_id)

    def claude(self,row):
        self.start("claude",_value(row,"uuid","id"),_value(row,"name","title"))
        for m in row['chat_messages']:
            if not isinstance(m,dict) or m.get("sender") not in ("human","assistant"):
                self.skipped+=1
                continue
            self.add("me" if m["sender"]=="human" else "assistant",
                     lines(m.get("text")) or lines(m.get("content")),m.get("created_at"),m.get("uuid"))

    def lab_header(self,row):
        meta=row.get("meta") or {}
        self.owner=string(meta.get("ownerId"))
        self.members={}
        self.start(_chat_platform(meta.get("platform")),_value(meta,"groupId","id","name"),meta.get("name"))

    def lab_message(self,m):
        if str(m.get("type")) not in ("0","TEXT","text"):
            self.skipped+=1
            return
        sender=string(m.get("sender"))
        name=self.members.get(sender) or _value(m,"groupNickname","accountName","senderName")
        self.add("participant",lines(m.get("content")),m.get("timestamp"),m.get("platformMessageId"),sender,name)

    def telegram(self,row,owner=""):
        self.start("telegram",row.get("id"),row.get("name"))
        self.owner="user"+owner if owner else ""
        for m in row.get("messages",[]):
            if not isinstance(m,dict) or m.get("type")!="message" or m.get("forwarded_from"):
                self.skipped+=1
                continue
            chunks=m.get("text","")
            if isinstance(chunks,list):
                chunks="".join(string(v.get('text')) if isinstance(v,dict) else string(v) for v in chunks)
            self.add("participant",lines(chunks),_value(m,"date_unixtime","date"),m.get("id"),
                     _value(m,"from_id","from"),m.get("from"))

    def visit(self,row):
        result=browser.parse(row,self.zone,timestamp,self.browser_skips)
        if result:
            site,title,day=result
            self.start("browser",site,site)
            self.add("visit",title,day,digest(day,title.casefold()))

    def flat(self,m,parent=None):
        if self.kind=="browser" or self.archive=="browser" or (
                self.kind=="auto" and not parent and browser.looks_like_history(m)):
            self.visit(m)
            return
        name=parent or {}
        row={str(k).strip().casefold().replace("_",""):v for k,v in m.items() if k is not None}
        platform=self.kind if self.kind in ("qq","wechat","telegram","chatgpt","deepseek","claude") else "generic"
        title=_value(row,"conversation","chat","title","会话","会话名称","群名","聊天对象","对话") or _value(name,'title','name')
        tid=_value(row,"conversationid","chatid","threadid","roomid","strtalker","talker","talkerid","会话id") or _value(
            name,"id","uuid","conversation_id") or title
        role=string(row.get("role")).lower()
        sender=_value(row,"senderid","realsenderid","发送人id","发送者id","发送者账号","发送方id","账号")
        label=_value(row,"sender","author","nickname","sendername","name","发送者","发言人","发送方","发送人","昵称","用户名")
        sent=string(_value(row,"issender","issend","isme","是否发送","是否本人")).lower()
        if isinstance(_value(row,"issender","issend","isme"),bool):
            sent="1" if _value(row,"issender","issend","isme") else "0"
        if sent in ("1","true","是"):
            sender,label="self_flag","我（文件标记为发出）"
        elif sent in ("0","false","否"):
            self.skipped+=1
            return
        if role in ("system","tool","developer","function","model_context","analysis") or any(
                row.get(k) in (True,1,"1","true") for k in ("hidden","isvisuallyhiddenfromconversation")):
            self.skipped+=1
            return
        body=lines(_value(row,"text","content","strcontent","message","body","内容","消息","消息内容","聊天内容","正文","文本"))
        at=_value(row,"timestamp","time","date","createdat","createtime","dateunixtime","时间","发送时间","日期","消息时间")
        mid=_value(row,"id","messageid","msgid","msgsvrid","消息id")
        if not tid:
            if not self.file_key:
                self.file_key=digest("flat",role,sender or label,at,mid,body)
            tid="flat-"+self.file_key
        self.start(platform,tid,title)
        if string(_value(row,"type","消息类型","msgtype")).lower() not in ("","0","1","text","message","文本","文字","文本消息"):
            self.skipped+=1
            return
        if role in ("user","human","assistant","me") and platform not in ("qq","wechat","telegram") and not (sender or label):
            self.add("assistant" if role=="assistant" else "me",body,at,mid)
        elif sender or label:
            if not sender:
                # A display name is not a global account ID. Do not silently merge across groups.
                sender=digest("nickname",self.thread,label)
                if title:
                    label=f"{label} · {string(title)[:40]}"
            self.add("participant",body,at,mid,sender,label)
        else:
            self.skipped+=1

    def objects(self,rows):
        active_lab=False
        codex=False
        for row in rows:
            if not isinstance(row,dict):
                self.skipped+=1
                continue
            if isinstance(row.get('__history_entry__'),dict):
                self.visit(row['__history_entry__'])
            elif isinstance(_value(row,'history','Browser History','visits','browsing_history'),list):
                for visit in _value(row,'history','Browser History','visits','browsing_history'):
                    if isinstance(visit,dict):
                        self.visit(visit)
            elif 'mapping' in row:
                self.tree(row)
            elif isinstance(row.get("messages"),list) and 'current_message_id' in row:
                self.session(row)
            elif isinstance(row.get("chat_messages"),list):
                self.claude(row)
            elif row.get('type')=="session_meta" and isinstance(row.get("payload"),dict):
                self.start("codex",row["payload"].get("id"),"Codex 会话")
                codex=True
            elif codex:
                # event_msg contains the user-visible event once. Ignore duplicate response items and tools.
                payload=row.get("payload") or {}
                if row.get("type")=="event_msg" and payload.get("type") in ("user_message","agent_message"):
                    self.add("me" if payload["type"]=="user_message" else "assistant",
                             lines(payload.get("message")),row.get("timestamp"),payload.get("id"))
                else:
                    self.skipped+=1
            elif row.get("_type")=="header" and row.get("chatlab"):
                self.lab_header(row)
                active_lab=True
            elif active_lab:
                if row.get("_type")=="member":
                    self.members[string(row.get("platformId"))]=_value(row,"groupNickname","accountName")
                elif row.get("_type")=="message":
                    self.lab_message(row)
            elif row.get("chatlab") and "messages" in row:
                self.lab_header(row)
                self.members={string(m.get("platformId")):_value(m,"groupNickname","accountName")
                              for m in row.get("members",[]) if isinstance(m,dict)}
                for m in row["messages"]:
                    self.lab_message(m)
            elif isinstance(row.get('chats'),dict) and isinstance(row['chats'].get("list"),list):
                owner=string((row.get("personal_information") or {}).get("user_id"))
                for chat in row["chats"]["list"]:
                    self.telegram(chat,owner)
            elif "messages" in row and (row.get("type") in ("personal_chat","private_group","public_group",
                    "private_supergroup","public_supergroup","saved_messages","bot_chat") or
                    any(isinstance(m,dict) and "from_id" in m for m in row["messages"][:10])):
                self.telegram(row)
            elif isinstance(row.get("conversations"),list):
                self.objects(row["conversations"])
            elif isinstance(row.get("messages"),list):
                for m in row["messages"]:
                    if isinstance(m,dict):
                        self.flat(m,row)
            else:
                self.flat(row)


    def transcript(self,reader):
        title=""
        who=label=when=""
        current_time=""
        body=[]
        size=0
        used=False

        def flush():
            nonlocal body,size
            if who and body:
                self.add("participant","\n".join(body),when,sender=who,label=label)
            body=[]
            size=0

        def begin():
            platform=self.kind if self.kind in ("wechat","qq","generic") else "qq" if used else "generic"
            self.start(platform,title or self.file_key,title)

        for line in reader:
            text=line.strip()
            if not text and not who:
                continue
            qq_header=re.match(r"^消息(?:分组|对象)[：:]\s*(.{1,180})$",text)
            if qq_header:
                flush()
                who=""
                current_time=""
                used=True
                if text.startswith("消息对象"):
                    title=qq_header[1]
                continue
            if SEPARATOR.fullmatch(text):
                flush()
                who=current_time=""
                continue
            m=DATE_FIRST.match(text)
            n=NAME_FIRST.match(text) if not m else None
            d=DATE_ONLY.match(text) if not (m or n) else None
            assignment=NAME_ONLY.match(text) if not (m or n or d) and self.kind in ('auto','wechat','generic','qq') else None
            if assignment and assignment[1].casefold() in ("http","https","file","mailto","ftp"):
                assignment=None
            if d:
                flush()
                who=""
                current_time=d[1]
                continue
            if m or n or assignment:
                flush()
                if assignment:
                    sender,first=assignment.groups()
                    when=current_time
                elif m:
                    when,sender,first=m.groups()
                else:
                    sender,when,first=n.groups()
                if not self.file_key:
                    self.file_key=digest("transcript",sender,when,first)
                begin()
                who,label=_participant(sender)
                if who==label and not who.isdigit() and "@" not in who:
                    who=digest("nickname",self.thread,who)
                    if title:
                        label=f"{label} · {title[:40]}"
                if first:
                    body=[first]
                    size=len(first)
            elif who:
                size+=len(line)
                if size<=MAX_TEXT+1:
                    body.append(line.rstrip())
                elif len(body) and not body[-1].endswith("…"):
                    body.append("…")
                    self.truncated+=1
        flush()

    def read_file(self,stream,suffix,archive=""):
        self.repeat={}
        self.positions.clear()
        self.members={}
        self.owner=""
        self.archive=archive
        self.file_key=""
        if suffix in browser.SQL_SUFFIXES:
            if self.kind!="browser" or archive:
                raise FormatError("仅在明确选择「浏览历史」时支持读取浏览器历史数据库副本")
            for row in browser.database(stream):
                self.visit(row)
            return
        enc="utf-8-sig"
        if suffix in ("csv","tsv","txt","md","markdown","org","rst"):
            head=stream.read(65536)
            stream.seek(0)
            if head.startswith((b"\xff\xfe",b"\xfe\xff")):
                enc="utf-16"
            elif b"\0" in head:
                raise FormatError(INCOMPATIBLE)
            else:
                try:
                    import codecs
                    codecs.getincrementaldecoder("utf-8")().decode(head,final=False)
                except UnicodeDecodeError:
                    enc="gb18030"
        reader=io.TextIOWrapper(stream,encoding=enc,newline=None)
        try:
            if suffix in ("md","markdown","org","rst") or (suffix=="txt" and self.kind=="notes"):
                if self.kind not in ("auto","notes"):
                    raise FormatError("笔记请选择「个人笔记」格式")
                text=reader.read(MAX_RECORD+1)
                if len(text)>MAX_RECORD:
                    raise FormatError("单篇笔记过大，请先拆分")
                title=next((l.lstrip("# *") for l in text.splitlines() if l.strip()),"个人笔记")
                self.start("notes",digest(text),title[:90])
                for i in range(0,len(text),MAX_TEXT):
                    self.add("me",text[i:i+MAX_TEXT],mid=str(i))
            elif suffix=="txt":
                self.transcript(reader)
            elif suffix in ("csv","tsv"):
                table=csv.DictReader(reader,delimiter="\t" if suffix=="tsv" else ",")
                if not table.fieldnames or len(set(table.fieldnames))!=len(table.fieldnames):
                    raise FormatError("需要一行不重复的 CSV 列名")
                for row in table:
                    if None in row:
                        raise FormatError("CSV 有多余的列，请检查逗号和双引号")
                    self.flat(row)
            elif suffix in ("jsonl","ndjson"):
                self.objects(_json_lines(reader))
            elif suffix=="json":
                self.objects(_read_json(reader))
            else:
                raise FormatError(INCOMPATIBLE)
        finally:
            reader.detach()

    def read(self,source,suffix):
        """Never extract a ZIP to disk or follow a name/path supplied by its contents."""
        if self.kind not in FORMATS or suffix not in SUFFIXES:
            raise FormatError(INCOMPATIBLE)
        initial=self.count
        try:
            if suffix=="zip":
                with zipfile.ZipFile(source) as archive:
                    if len(archive.filelist)>100_000:
                        raise FormatError("压缩包中的文件太多，请只选择对话 JSON")
                    matches=[]
                    for member in archive.infolist():
                        path=PurePosixPath(member.filename.replace("\\","/"))
                        archive_type=""
                        if CONVERSATIONS.fullmatch(path.name) and self.kind in ("auto","chatgpt","claude","deepseek"):
                            archive_type="dialogue"
                        elif path.name.lower()=="result.json" and self.kind in ("auto","telegram"):
                            archive_type="telegram"
                        elif browser.HISTORY_FILE.fullmatch(path.name) and self.kind in ("auto","browser"):
                            archive_type="browser"
                        elif (path.parent.name=="chat_sessions" and self.kind in ("auto","deepseek")
                              and re.fullmatch(r"[a-zA-Z0-9_-]{1,120}\.json",path.name)):
                            archive_type="session"
                        if (member.is_dir() or path.is_absolute() or '..' in path.parts or
                                '__MACOSX' in path.parts or len(path.parts)>5 or not archive_type):
                            self.ignored_files+=1
                            continue
                        if member.flag_bits&1 or (member.external_attr>>16)&0o170000==0o120000:
                            raise FormatError("仅支持未加密的普通对话 JSON 文件")
                        matches.append((member,archive_type))
                    if self.kind=="auto" and any(t!="browser" for _,t in matches):
                        self.ignored_files+=sum(t=="browser" for _,t in matches)
                        matches=[(m,t) for m,t in matches if t!="browser"]
                    if not matches:
                        if self.kind=="browser":
                            raise FormatError("ZIP 里没有 History.json 或 BrowserHistory.json。请选择只含历史记录的导出文件。")
                        raise FormatError("ZIP 中未找到支持的对话 JSON。请检查文件来源与所选平台，或直接选择明文文件。")
                    if sum(typ!="session" for _,typ in matches)>512 or len(matches)>50_000 or sum(
                            m.file_size for m,_ in matches)>MAX_EXPANDED:
                        raise FormatError("对话数据展开后超出 1 GiB 或分卷过多，请分批选择对话 JSON")
                    for member,archive_type in sorted(matches,key=lambda r:r[0].filename):
                        with archive.open(member) as stream:
                            self.read_file(stream,PurePosixPath(member.filename).suffix.lower()[1:],archive_type)
            else:
                self.read_file(source,suffix)
        except FormatError:
            raise
        except (UnicodeError,csv.Error):
            raise FormatError("文字编码或表格格式无法识别，请转换为 UTF-8 再试") from None
        except (zipfile.BadZipFile,zipfile.LargeZipFile,RuntimeError,EOFError,OSError,NotImplementedError,zlib.error):
            raise FormatError("文件无法完整读取，请检查大小、压缩方式和导出是否完整") from None
        except (TypeError,ValueError,KeyError,AttributeError,IndexError,OverflowError):
            raise FormatError("消息字段与支持的格式不匹配，请检查导出文件") from None
        if self.count==initial:
            if self.kind=="browser" or self.browser_skips:
                raise FormatError("未找到可用的网页记录。需要同时提供标题、公开网页地址和有效访问时间。部分敏感页面会自动跳过。")
            raise FormatError("没有可读取的文字消息。可使用含发言人和内容的 CSV 或选择对应平台的明文格式。")
