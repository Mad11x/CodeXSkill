#!/usr/bin/env python3
"""Package the three skills separately. No dependency is installed or synced."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
GENERATOR_FILES = ('references/mockup.md', 'references/prompts.md', 'scripts/utui_upload.swift')
COMMON = ('SKILL.md', 'agents/openai.yaml')
CONSUMER = COMMON + ('scripts/ensure_mockup.py',)
# Package only runtime files. Never ship screenshots, caches or login data.
FILES = {
    'mockup-generator': COMMON + GENERATOR_FILES,
    'comment-template': CONSUMER + ('USAGE.md', 'manifest.json', 'prompts/telemetry.md',
                                  'scripts/review_compare.swift'),
    'rt-operation': CONSUMER + ('USAGE.md', 'scripts/todo.py', 'scripts/created_count.py',
                              'scripts/detail.py', 'scripts/comments.py',
                              'scripts/rt_work_item.py'),
}


def build(root, out, check=False):
    for skill, names in FILES.items():
        for name in names:
            path = root / skill / name
            if path.resolve() != path or not path.is_file() or not path.stat().st_size:
                raise SystemExit(f'Missing or invalid resource: {path}')
        if skill != 'mockup-generator':
            text = (root / skill / 'SKILL.md').read_text(encoding='utf-8')
            if '](scripts/ensure_mockup.py)' not in text:
                raise SystemExit(f'Missing on-demand installer reference in {skill}')
    if check:
        print('Package sources verified.')
        return

    out.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out) as tmp:
        for skill, names in FILES.items():
            archive = Path(tmp) / (skill + '.zip')
            with ZipFile(archive, 'w') as z:
                for name in sorted(names):
                    entry = ZipInfo(f'{skill}/{name}')
                    entry.external_attr = 0o100644 << 16
                    z.writestr(entry, (root / skill / name).read_bytes(), compress_type=ZIP_DEFLATED)
            with ZipFile(archive) as z:
                if z.testzip() is not None:
                    raise SystemExit(f'Invalid archive: {archive}')
        for skill in FILES:
            path = out / (skill + '.zip')
            (Path(tmp) / path.name).replace(path)
            print(path)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out-dir', type=Path, default=ROOT / 'dist')
    parser.add_argument('--check', action='store_true', help='verify package inputs without writing')
    args = parser.parse_args()
    build(ROOT, args.out_dir, args.check)
