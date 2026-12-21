"""Build both self-contained Overleaf projects and the standalone study archive."""
from argparse import ArgumentParser
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from urllib.request import urlopen
from zipfile import ZipFile, ZIP_DEFLATED, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
URL = 'https://media.iclr.cc/Conferences/ICLR2027/iclr-2027-style-files.zip'
ZIP_HASH = '0d940dfa9398ae99a18f24a85a8a683f367204b6af6d17d2899e60a67102529e'
ASSETS = ('iclr2027_conference.sty', 'iclr2027_conference.bst')
PAPER_DATA = ('layouts.csv','choices.csv','averaged.csv','summary.json','paired.json',
              'margins.csv','crossed.csv','crossed.json')


def digest(content):
    return sha256(content).hexdigest()


def save(path, files):
    # Use a constant ZIP timestamp and an explicit order for repeatable packages.
    with ZipFile(path, 'w') as archive:
        for name, content in sorted(files.items()):
            info = ZipInfo(name, (2026, 12, 21, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, content, compress_type=ZIP_DEFLATED, compresslevel=8)
    with ZipFile(path) as archive:
        assert archive.testzip() is None
        assert all(archive.read(k)==v for k,v in files.items())
    print(path.name, len(files), 'files', digest(path.read_bytes()))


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
    study = {p.name:p.read_bytes() for p in (ROOT/'study').iterdir()
             if p.is_file() and not p.name.startswith('.') and p.suffix in
             ('.json','.jsonl','.csv','.py','.md')}
    study['SHA256SUMS.txt'] = ''.join(digest(v)+'  '+k+'\n' for k,v in sorted(study.items())).encode()
    save(out/'AI-Safety-Experiments-v3.zip', study)
    for lang in ('en','zh'):
        src = ROOT/'paper'/lang
        files = {p.relative_to(src).as_posix():p.read_bytes() for p in src.rglob('*')
                 if p.is_file() and p.suffix in ('.tex','.bib','.md') and not p.name.startswith('.')}
        files.update(styles)
        files.update({'data/'+k:study[k] for k in PAPER_DATA})
        save(out/f'AI-Safety-Overleaf-{lang.upper()}-v3.zip', files)


if __name__=='__main__':
    p = ArgumentParser(description=__doc__)
    p.add_argument('--template', type=Path, help='Local copy of the official ICLR 2027 style ZIP')
    p.add_argument('--out', type=Path, default=ROOT/'dist')
    args = p.parse_args()
    package(args.template, args.out)
