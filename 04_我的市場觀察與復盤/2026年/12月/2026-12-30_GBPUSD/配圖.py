from pathlib import Path
import re
from zipfile import ZipFile
from hashlib import sha256

def files(folder):
    for f in folder.iterdir():
        if f.is_symlink() or not f.is_file() or f.stat().st_size > 24*1024**2:
            continue
        if f.suffix.lower() == '.zip':
            with ZipFile(f) as z:
                if len(z.filelist)>300 or sum(i.file_size for i in z.filelist)>128*1024**2:
                    raise ValueError("ZIP 過大")
                for i in z.filelist:
                    p=Path(i.filename)
                    if not any(x.startswith('.') or x=='__MACOSX' for x in p.parts) and i.file_size<=24*1024**2:
                        yield p, z.read(i)
        else:
            yield f, f.read_bytes()

def pair(root):
    note=root/'README.md'
    folder=root/'待上傳'
    out=root/'圖表'
    if any(p.is_symlink() for p in [root,*root.parents,note,folder,out]):
        raise ValueError("請使用一般目錄")
    body=note.read_text(encoding='utf8')
    found={}
    for p,data in files(folder):
        ext='.png' if data.startswith(b'\x89PNG\r\n\x1a\n') else '.jpg' if data.startswith(b'\xff\xd8\xff') else None
        if not ext: continue
        for time,n in re.findall(r'待補原圖 (\d\d:\d\d:\d\d)<br>圖 (\d\d)',body):
            h,m,s=time.split(':')
            if p.stem==n or re.fullmatch(rf'.*2026-12-30\s*(?:下午\s*0?{int(h)-12}|晚上\s*0?{int(h)-12}|{h})[.:]{m}[.:]{s}',p.stem):
                found.setdefault((time,n),{})[sha256(data).hexdigest()]=(ext,data)
    for (time,n),matches in found.items():
        if len(matches)!=1: continue
        ext,data=next(iter(matches.values()))
        out.mkdir(exist_ok=True)
        dest=out/(n+ext)
        if dest.is_symlink() or (dest.exists() and dest.read_bytes()!=data):
            raise ValueError("圖號衝突")
        dest.write_bytes(data)
        link=dest.as_posix().split('/')[-1]
        body=body.replace('待補原圖 '+time,f'[<img src="圖表/{link}" width="580" alt="圖 {n}">](圖表/{link})')
    note.write_text(body,encoding='utf8')
    print('待補原圖',body.count('待補原圖'))

if __name__=='__main__':
    pair(Path(__file__).resolve().parent)

