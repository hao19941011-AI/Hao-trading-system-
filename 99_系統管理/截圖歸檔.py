import re
from pathlib import Path
from hashlib import sha256
from zipfile import ZipFile
import stat

LIMIT = 24 * 1024**2
FORMATS = {'.png': b'\x89PNG\r\n\x1a\n', '.jpg': b'\xff\xd8\xff', '.jpeg': b'\xff\xd8\xff'}
ROOT = Path('03_我的交易計畫與紀錄')


def images(source):
    if source.stat().st_size > LIMIT:
        raise ValueError('單檔超過 24 MiB')
    if source.suffix.lower() != '.zip':
        yield source.suffix.lower(), source.read_bytes()
        return
    with ZipFile(source) as z:
        if len(z.filelist) > 300 or sum(i.file_size for i in z.filelist) > 128 * 1024**2:
            raise ValueError('ZIP 過大')
        for i in z.filelist:
            p = Path(i.filename)
            if p.is_absolute() or '..' in p.parts or stat.S_ISLNK(i.external_attr >> 16):
                raise ValueError('ZIP 路徑不安全')
            if i.is_dir() or any(s.startswith('.') or s == '__MACOSX' for s in p.parts):
                continue
            if p.suffix.lower() not in FORMATS or i.file_size > LIMIT:
                raise ValueError('ZIP 請只放 PNG、JPEG')
            yield p.suffix.lower(), z.read(i)


def archive(box):
    note = box.parent / '交易紀錄.md'
    output = box.parent / '交易截圖'
    if any(p.is_symlink() for p in [box, *box.parents, note, output]) or not note.is_file():
        raise ValueError('請確認交易紀錄與目錄')
    body = note.read_text(encoding='utf8')
    for source in sorted(box.iterdir()):
        if source.is_symlink() or not source.is_file() or source.suffix.lower() not in (*FORMATS, '.zip'):
            continue
        batch = list(images(source))
        if not batch or any(not data.startswith(FORMATS[ext]) for ext, data in batch):
            raise ValueError('找不到圖片或檔案格式不符')
        output.mkdir(exist_ok=True)
        for ext, data in batch:
            filename = '截圖-' + sha256(data).hexdigest()[:20] + ('.jpg' if ext == '.jpeg' else ext)
            dest = output / filename
            if dest.is_symlink() or (dest.exists() and dest.read_bytes() != data):
                raise ValueError('檔名衝突')
            if not dest.exists():
                dest.write_bytes(data)
            link = f'![交易截圖](交易截圖/{filename})'
            if link in body:
                continue
            # 僅依紀錄中指定的日期、時間或明確檔名配圖。
            slots = re.findall(r'<!-- chart:(\d{4}-\d\d-\d\d):(\d\d):(\d\d):(\d\d):(\w+) -->\n\*待補[^\n]*', body)
            matches = []
            for day, hour, minute, second, label in slots:
                period = "下午" if int(hour) >= 12 else "上午"
                local_hour = int(hour) % 12 or 12
                pattern = rf'.*{day}\s*(?:{period}\s*0?{local_hour}|{hour})[.:]{minute}[.:]{second}'
                if source.stem == label or re.fullmatch(pattern, source.stem):
                    matches.append(f'<!-- chart:{day}:{hour}:{minute}:{second}:{label} -->')
            if len(batch) == 1 and len(matches) == 1:
                start = body.index(matches[0])
                end = body.find('\n', start + len(matches[0]) + 1)
                body = body[:start] + link + (body[end:] if end >= 0 else '\n')
            else:
                if '## 交易截圖原檔' not in body:
                    body = body.rstrip() + '\n\n## 交易截圖原檔\n'
                body += '\n' + link + '\n'
        if body.count('![交易截圖](交易截圖/') >= 5:
            body = body.replace('五張截圖原檔待附。', '截圖原檔見下方，排列依匯入順序。')
        note.write_text(body, encoding='utf8')
        source.unlink()


if __name__ == '__main__':
    for box in ROOT.glob('*/*/*/待上傳'):
        archive(box)
