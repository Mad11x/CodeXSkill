#!/usr/bin/env python3
"""Resolve a shared Mockup Generator only for requested image work (Python 3.9+)."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

NAME = 'mockup-generator'
REMOTES = ('ssh://git@ssh.github.com:443/Mad11x/CodeXSkill.git',
           'https://github.com/Mad11x/CodeXSkill.git')
FILES = ('SKILL.md', 'agents/openai.yaml', 'references/mockup.md',
         'references/prompts.md', 'scripts/utui_upload.swift')


def validate(folder):
    root = folder.resolve(strict=True)  # A top-level symlink to a local checkout is supported.
    for name in FILES:
        file = root / name
        if file.resolve() != file or not file.is_file() or not file.stat().st_size:
            raise ValueError(f'文件缺失或无效：{file}')
    if 'name: mockup-generator' not in (root / 'SKILL.md').read_text(encoding='utf-8').splitlines():
        raise ValueError(f'技能名称不匹配：{root}')
    return root


def install(target):
    target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    env = dict(os.environ, GIT_TERMINAL_PROMPT='0')
    env.setdefault('GIT_SSH_COMMAND', 'ssh -o BatchMode=yes -o ConnectTimeout=10')
    for url in REMOTES:
        with TemporaryDirectory(prefix='.mockup-install-', dir=target.parent) as tmp:
            repo = Path(tmp) / 'repo'

            def git(*args):
                return subprocess.run(['git', *args], stdin=subprocess.DEVNULL,
                                      stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                                      env=env, timeout=60).returncode

            try:
                if git('clone', '--depth=1', '--branch=main', '--single-branch',
                       '--no-checkout', '--no-tags', url, str(repo)):
                    continue
            except subprocess.TimeoutExpired:
                continue
            if git('-C', str(repo), 'checkout', 'HEAD', '--', NAME + '/'):
                raise ValueError('Git main 中无法检出 mockup-generator，请确认该目录已发布。')
            source = repo / NAME
            if source.is_symlink():
                raise ValueError('拒绝安装指向其他目录的技能。')
            validate(source)
            pending = Path(tmp) / NAME
            for name in FILES:
                dest = pending / name
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source / name, dest)
            validate(pending)
            if not os.path.lexists(target):
                try:
                    pending.rename(target)
                except OSError:
                    if not os.path.lexists(target):
                        raise
            return validate(target)
    raise ValueError('无法读取 CodeXSkill/main，请检查 Git、网络和仓库访问权限。')


def resolve():
    home = Path.home()
    target = home / '.agents/skills' / NAME
    codex = Path(os.environ.get('CODEX_HOME') or home / '.codex')
    locations = (target, codex / 'skills' / NAME, home / '.codex/skills' / NAME,
                 Path(__file__).resolve().parents[2] / NAME)
    for folder in locations:
        if os.path.lexists(folder):
            return validate(folder)
    return install(target)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--generate', action='store_true', help='Generate a mockup')
    parser.add_argument('--upload', action='store_true', help='Upload an image')
    args = parser.parse_args()
    if args.generate or args.upload:
        try:
            print(resolve())
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
            sys.exit(f'Mockup Generator 不可用：{exc}')
