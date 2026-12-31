"""Offline, synthetic end-to-end import benchmark with an isolated, self-cleaning data directory."""
import argparse
import json
import os
from pathlib import Path
import resource
import sys
import tempfile
from time import monotonic
import zipfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))


def generate_archive(fd,count):
    # Include a deliberately much larger assistant response and a file pointer as in a real conversation.
    with zipfile.ZipFile(fd,"w",compression=zipfile.ZIP_DEFLATED) as z:
        for part in range(2):
            with z.open(f"conversations-{part:03}.json","w") as stream:
                stream.write(b"[")
                for i in range(part,count,2):
                    if i!=part:
                        stream.write(b",")
                    messages={}
                    for j in range(10):
                        msgs="我想学习 Rust 和 MCP，如何验证？" if not j%2 else "作为示例，可以查阅参考资料。"*24
                        messages[str(j+1)]=dict(parent=str(j) if j else None,message=dict(
                            id=f"m-{i}-{j}",author=dict(role="user" if not j%2 else "assistant"),
                            content=dict(content_type="text",parts=[msgs+" 编号 "+str(i)]),
                            create_time=1698450000+i*10+j))
                    data=dict(id=str(i),title="合成会话 "+str(i),mapping=messages,current_node="10")
                    stream.write(json.dumps(data,ensure_ascii=False).encode())
                stream.write(b"]")
    return "zip","chatgpt",count*5


def generate_browser(fd,count):
    fd.write(b'{"Browser History":[')
    for i in range(count):
        if i:
            fd.write(b",")
        row=dict(title=f"Study Rust and WebAssembly {i}",url=f"https://learn{i%501}.example.org/article/{i}",
                 time_usec=(1698450000+i*100)*1000000)
        fd.write(json.dumps(row).encode())
    fd.write(b"]}")
    return "json","browser",count


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--source",choices=("browser","chatgpt"),default="browser")
    parser.add_argument("--count",type=int,default=10000,help="浏览记录数或 ChatGPT 会话数（每个会话 10 条）")
    parser.add_argument("--mode",choices=("topics","text"),default="topics")
    args=parser.parse_args()
    if not 0<args.count<=(50000 if args.source=="chatgpt" else 500000):
        parser.error("超出单次合成测试范围")
    with tempfile.TemporaryDirectory(prefix='uu-synthetic-') as root, tempfile.TemporaryFile() as source:
        os.environ['UU_DATA']=root
        import store as st
        import context_import as api
        import context_store as ctx
        if Path(root).resolve()!=st.DATA.resolve():
            raise RuntimeError("benchmark requires its own temporary data directory")
        st.init()
        suffix,platform,num=(generate_archive if args.source=="chatgpt" else generate_browser)(source,args.count)
        size=source.tell()
        source.seek(0)
        stats=dict(source=platform,mode=args.mode,input_bytes=size,expected=num)
        start=monotonic()
        def checkpoint(name):
            nonlocal start
            stats[name]=round(monotonic()-start,3)
            start=monotonic()
        data=api.upload(source,size,suffix,platform)
        checkpoint('preview_s')
        p=dict(token=data["token"],mode=args.mode)
        review=api.action("review",p)
        checkpoint("review_s")
        assert review["counts"]["added"]==num
        result=api.action("confirm",dict(token=p["token"],review=review["review"],confirm=True))
        checkpoint("confirm_s")
        assert result["added"]==num
        overview=ctx.overview()
        checkpoint("overview_s")
        assert overview["totals"]["messages"]==num
        assert ctx.search({"topic":"rust"})["total"]==num
        checkpoint("search_s")
        stats["private_bytes"]=ctx.path().stat().st_size
        ctx.undo(dict(id=result["id"],confirm=True))
        assert not ctx.search({"q":"rust"})["total"] and not ctx.overview()["totals"]["messages"]
        checkpoint("undo_s")
        stats["peak_rss_mib"]=round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/(1024**2 if sys.platform=="darwin" else 1024),1)
        print(json.dumps(stats,sort_keys=True))


if __name__=="__main__":
    main()
