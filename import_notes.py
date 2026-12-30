"""Only inspect files named explicitly. Record mentions without inferring mastery."""
import argparse
import os
from pathlib import Path
import re
import store as st


def detect(text,nodes):
    for n in nodes:
        names = [n['zh'],n['en']]+n.get('aliases',[])
        for word in filter(None,names):
            if len(word)<2: continue
            term = re.escape(word) if re.search('[一-鿿]',word) else r'(?<![a-z0-9])'+re.escape(word)+r'(?![a-z0-9])'
            if re.search(term,text,re.I):
                yield n['id'],word
                break


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('file',type=Path,nargs='+')
    parser.add_argument('--apply',action='store_true')
    args=parser.parse_args()
    os.umask(0o077)
    st.init()
    for path in args.file:
        if (not path.is_file() or path.is_symlink() or path.stat().st_size>5_000_000
                or path.suffix.lower() not in {'.txt','.md','.json','.toml','.rst','.org'}):
            raise SystemExit('仅支持本人指定的普通 UTF-8 文本、Markdown、JSON、TOML、RST 或 Org 文件，单个最大 5 MB')
        text=path.read_text(encoding='utf-8')
        with st.connect(True) as db:
            for key,term in detect(text,st.nodes(db)):
                print(path.name,key,term)
                if args.apply:
                    prev=st.node(db,key)
                    evidence=f'指定文件 {path.name} 出现「{term}」，未推断掌握程度。'
                    if evidence in prev['evidence']: continue
                    n=prev.copy()
                    n['evidence']=(n['evidence']+' '+evidence).strip()
                    if n['level']==0: n['confidence']=max(n['confidence'],0.2)
                    st.save_node(db,n,'mention',prev)
    if not args.apply:
        print('仅预览，未录入个人证据。')


if __name__=='__main__':
    main()
