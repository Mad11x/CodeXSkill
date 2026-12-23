"""Offline checks for the release builder. Run python3 scripts/test_build.py."""
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import re
import shutil
import unittest

import os
import subprocess
import sys

from build import ROOT, GENERATOR_FILES, FILES, build


class BundleTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.out = self.root / 'dist'
        for skill, files in FILES.items():
            for name in files:
                dst = self.root / skill / name
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / skill / name, dst)

    def test_standalone(self):
        (self.root / 'comment-template' / 'local.png').write_bytes(b'private')
        build(self.root, self.out)
        for skill in FILES:
            isolated = self.root / ('only-' + skill)
            with ZipFile(self.out / (skill + '.zip')) as z:
                z.extractall(isolated)
            base = isolated / skill
            self.assertEqual(list(isolated.iterdir()), [base])
            self.assertEqual(list(base.rglob('SKILL.md')), [base / 'SKILL.md'])
            self.assertFalse((base / 'local.png').exists())
            for name in GENERATOR_FILES:
                self.assertEqual((base / name).exists(), skill == 'mockup-generator')
            self.assertEqual((base / 'scripts/ensure_mockup.py').exists(),
                             skill != 'mockup-generator')
            for path in [base / 'SKILL.md', *base.glob('references/*.md')]:
                text = re.sub(r'`[^`]*`', '', path.read_text(encoding='utf-8'))
                for url in re.findall(r'\]\(([^)]+)\)', text):
                    if url.startswith('https://') or url in ('SCREENSHOT_URL', 'MOCKUP_URL', '工单链接'):
                        continue
                    ref = (path.parent / url).resolve()
                    self.assertIn(base, ref.parents)
                    self.assertTrue(ref.is_file(), str(ref))

    def test_rt_owns_apply_and_creation(self):
        build(self.root, self.out)
        for skill in ('rt-operation', 'comment-template'):
            with ZipFile(self.out / (skill + '.zip')) as z:
                text = z.read(skill + '/SKILL.md').decode()
                for token in ('Done on sm flutter test environment', 'Title: SeniorMatch-',
                              'Content: {SUGGESTION}', 'ChatGPT mockup screenshot:', '--create'):
                    self.assertEqual(token in text, skill == 'rt-operation', token)
                for name in ('rt_work_item.py', 'todo.py',
                             'created_count.py', 'detail.py', 'comments.py'):
                    self.assertEqual(skill+'/scripts/'+name in z.namelist(), skill == 'rt-operation')
                self.assertEqual(skill+'/scripts/review_compare.swift' in z.namelist(),
                                 skill == 'comment-template')
                self.assertEqual(text.count('Before: XXX\n\nAfter: XXX'), 1)
                self.assertIn('Prompts: {STYLED_PROMPT}', text)
                if skill == 'rt-operation':
                    for obsolete in ('rt_work_item.js', 'rt_work_item.swift'):
                        self.assertNotIn(skill+'/scripts/'+obsolete, z.namelist())
                    template = text.split('Done on sm flutter test environment,', 1)[1]
                    paragraphs = template.split('\n## ', 1)[0].strip().split('\n\n')
                    self.assertEqual(len(paragraphs), 4)
                    self.assertTrue(paragraphs[-1].endswith('[MOCKUP_URL](MOCKUP_URL)'))
                else:
                    self.assertIn('Prompts: {NEUTRAL_PROMPT}', text)

    def test_copy_replacement_mentor_link(self):
        build(self.root, self.out)
        with ZipFile(self.out / 'comment-template.zip') as z:
            text = z.read('comment-template/SKILL.md').decode()
        self.assertEqual(text.count('Check with the AI Mentor chatgpt:'), 1)
        pair = text.split('### Copy-replacement comment', 1)[1].split('### ', 1)[0]
        url = 'https://s.utui.cc/u/example'
        for mentor in (f'[{url}]({url})', 'xxx'):
            with self.subTest(mentor=mentor):
                rendered = pair.strip().format(ORIGINAL_TEXT='Filter', NEW_TEXT='Filters',
                                               REASON='Review', AI_MENTOR_URL=mentor)
                self.assertEqual(rendered.splitlines()[-2:], [
                    'Before: XXX<br>', 'Check with the AI Mentor chatgpt: ' + mentor])
                self.assertNotIn('After:', rendered)

    def test_no_mockup_sync(self):
        build(self.root, self.out)
        before = {s:(self.out / (s + '.zip')).read_bytes() for s in FILES}
        src = self.root / 'mockup-generator/references/prompts.md'
        src.write_bytes(src.read_bytes() + b' Updated')
        build(self.root, self.out)
        for s in FILES:
            self.assertEqual(before[s] != (self.out / (s + '.zip')).read_bytes(),
                             s == 'mockup-generator')
        self.assertEqual((self.root / 'comment-template/scripts/ensure_mockup.py').read_bytes(),
                         (self.root / 'rt-operation/scripts/ensure_mockup.py').read_bytes())

    def run_helper(self, skill, *flags, git=False, success=True):
        app = self.root / 'users' / skill
        tool = app / 'scripts/ensure_mockup.py'
        tool.parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(self.root / skill / 'scripts/ensure_mockup.py', tool)
        # All Git traffic is restricted to a temporary local fixture.
        env = dict(HOME=str(self.root / 'home'), PATH=os.environ['PATH'] if git else '',
                   GIT_CONFIG_NOSYSTEM='1', GIT_ALLOW_PROTOCOL='file',
                   GIT_CONFIG_COUNT='1', GIT_CONFIG_KEY_0='url.' + self.root.as_uri() + '.insteadOf',
                   GIT_CONFIG_VALUE_0='ssh://git@ssh.github.com:443/Mad11x/CodeXSkill.git')
        proc = subprocess.run([sys.executable, '-B', str(tool), *flags],
                              env=env, text=True, capture_output=True)
        self.assertEqual(proc.returncode == 0, success, proc.stderr)
        return proc.stdout.strip()

    def test_install_once_and_reuse_across_skills(self):
        for skill in ('comment-template', 'rt-operation'):
            self.assertEqual(self.run_helper(skill), '')
        self.assertFalse((self.root / 'home').exists())
        # Only the temporary test fixture receives a commit. No remote is added.
        for args in (['init','-q','-b','main'], ['add','mockup-generator'],
                     ['-c','user.name=Fixture','-c','user.email=fixture@example.invalid',
                      'commit','-qm','test fixture']):
            subprocess.run(['git','-C',str(self.root),'-c','core.hooksPath=/dev/null',
                            '-c','commit.gpgsign=false',*args], check=True)
        shared = self.root / 'home/.agents/skills/mockup-generator'
        self.assertEqual(self.run_helper('comment-template','--upload',git=True), str(shared))
        self.assertFalse((shared / '.git').exists())
        self.assertEqual({str(x.relative_to(shared)) for x in shared.rglob('*') if x.is_file()},
                         set(FILES['mockup-generator']))
        rules = shared / 'references/mockup.md'
        rules.write_text('Local edit', encoding='utf-8')
        self.assertEqual(self.run_helper('rt-operation','--generate'), str(shared))
        self.assertEqual(self.run_helper('comment-template','--generate','--upload'), str(shared))
        self.assertEqual(rules.read_text(), 'Local edit')

    def test_missing_and_incomplete_install(self):
        target = self.root / 'home/.agents/skills/mockup-generator'
        self.run_helper('rt-operation','--generate',git=True,success=False)
        self.assertFalse(target.exists())
        target.mkdir(parents=True, exist_ok=True)
        entry = target / 'SKILL.md'
        entry.write_text('local work')
        self.assertEqual(self.run_helper('comment-template'), '')
        self.run_helper('comment-template','--upload',success=False)
        self.assertEqual(entry.read_text(), 'local work')

    def test_symlink_and_codex_install(self):
        real = self.root / 'mockup-generator'
        path = self.root / 'home/.codex/skills/mockup-generator'
        path.parent.mkdir(parents=True)
        path.symlink_to(real, target_is_directory=True)
        self.assertEqual(self.run_helper('rt-operation','--upload'), str(real))


if __name__ == '__main__':
    unittest.main()
