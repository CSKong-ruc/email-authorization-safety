"""仅构建第四版中文 Overleaf 工程和可独立运行的实验包。"""
from argparse import ArgumentParser
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from urllib.request import urlopen
from zipfile import ZipFile, ZIP_DEFLATED, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
URL = 'https://media.iclr.cc/Conferences/ICLR2027/iclr-2027-style-files.zip'
ZIP_HASH = '0d940dfa9398ae99a18f24a85a8a683f367204b6af6d17d2899e60a67102529e'
ASSETS = ('iclr2027_conference.sty', 'iclr2027_conference.bst')
PAPER_DATA = ('layouts.csv','choices.csv','averaged.csv','summary.json','paired.json',
              'margins.csv','crossed.csv','crossed.json','confidence.csv','confidence.json',
              'transfer.csv','transfer.json','single.csv','single.json','example.csv','example.json')


def digest(content):
    return sha256(content).hexdigest()


def save(path, files):
    # Use a constant ZIP timestamp and an explicit order for repeatable packages.
    with ZipFile(path, 'w') as archive:
        for name, content in sorted(files.items()):
            info = ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, content, compress_type=ZIP_DEFLATED, compresslevel=8)
    with ZipFile(path) as archive:
        assert archive.testzip() is None
        assert all(archive.read(k)==v for k,v in files.items())
    print(path.name, len(files), 'files', digest(path.read_bytes()))


def sources(folder):
    manifest = json.loads((ROOT/'scripts'/'release-files.json').read_text('utf8'))
    src = ROOT/folder
    files = {}
    for name in manifest[folder]:
        path = src/name
        if (path.resolve() != path or not path.is_relative_to(src)
                or name in files or name != path.relative_to(src).as_posix()
                or any(s.startswith('.') for s in name.split('/'))):
            raise ValueError('Invalid entry in release manifest')
        files[name] = path.read_bytes()
    return files


def package(template, out):
    if template:
        raw = template.read_bytes()
    else:
        with urlopen(URL, timeout=60) as response:
            raw = response.read()
    if digest(raw) != ZIP_HASH:
        raise ValueError('ICLR ZIP changed. Review the upstream archive before updating ZIP_HASH.')
    with ZipFile(BytesIO(raw)) as archive:
        styles = {k: archive.read('iclr2027/'+k) for k in ASSETS}
    out.mkdir(parents=True, exist_ok=True)
    study = sources('study')
    checks = json.loads((ROOT/'checksums.json').read_text('utf8'))
    with ZipFile(ROOT/'study'/'records.zip') as logs:
        if sorted(logs.namelist()) != sorted(set(checks)-{'tasks.json'}):
            raise ValueError('Unexpected record set')
        for name in logs.namelist():
            if not name.removesuffix('.jsonl').isalnum() or not name.endswith('.jsonl'):
                raise ValueError('Unexpected record name')
            study[name] = logs.read(name)
    if any(digest(study[name]) != checksum for name,checksum in checks.items()):
        raise ValueError('Record checksum mismatch')
    study['SHA256SUMS.txt'] = ''.join(digest(v)+'  '+k+'\n' for k,v in sorted(study.items())).encode()
    save(out/'AI-Safety-Experiments-ZH-v4.zip', study)
    files = sources('paper/zh')
    files.update(styles)
    files.update({'data/'+k:study[k] for k in PAPER_DATA})
    save(out/'AI-Safety-Overleaf-ZH-v4.zip', files)


if __name__=='__main__':
    p = ArgumentParser(description=__doc__)
    p.add_argument('--template', type=Path, help='Local copy of the official ICLR 2027 style ZIP')
    p.add_argument('--out', type=Path, default=ROOT/'dist')
    args = p.parse_args()
    package(args.template, args.out)
