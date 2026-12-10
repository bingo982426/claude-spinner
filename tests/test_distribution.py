"""Integration tests run with a temporary HOME; never modify real dotfiles."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPINNER = ROOT / 'scripts' / 'claude-spinner.py'
CONFIG_DIR = '.config/claude-spinner'


class InstallTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='claude-spinner-test-')
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)
        self.env = os.environ.copy()
        self.env['HOME'] = str(self.home)
        self.env['SHELL'] = '/bin/zsh'
        self.env['PYTHONIOENCODING'] = 'utf-8'

    def run_cmd(self, cmd, expected=0, extra_env=None):
        env = dict(self.env)
        if extra_env:
            env.update(extra_env)
        p = subprocess.run(cmd, cwd=ROOT, env=env, text=True,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           input='')
        self.assertEqual(p.returncode, expected, p.stdout + '\n' + p.stderr)
        return p

    def fake_claude(self, extra=()):
        """A stand-in binary carrying an embedded verb table."""
        words = (['Baking', 'Cooking', 'Brewing', 'Smooshing', 'Razzle-dazzling',
                  'Tinkering'] + ['Filler%02d' % i for i in range(54)] + list(extra))
        stub = self.home / 'fake-bin' / 'claude'
        stub.parent.mkdir(exist_ok=True)
        # Same shape as the real bundle: a flat array next to the anchor word.
        stub.write_text('#!/bin/sh\nexec /bin/true\n/*' + json.dumps(words) + '*/\n')
        stub.chmod(0o755)
        return stub, words

    def install(self, stub, *args):
        env = {'PATH': str(stub.parent) + os.pathsep + os.environ['PATH']}
        return self.run_cmd([sys.executable, str(SPINNER), *args], extra_env=env)

    def settings(self):
        return json.loads((self.home / '.claude' / 'settings.json').read_text())

    def verbs(self):
        return self.settings()['spinnerVerbs']['verbs']

    def state(self):
        path = self.home / CONFIG_DIR / 'spinner-install-state.json'
        return json.loads(path.read_text())

    def test_english_install_keeps_other_settings_and_backs_up(self):
        settings = self.home / '.claude' / 'settings.json'
        settings.parent.mkdir()
        settings.write_text(json.dumps({'model': 'some-model', 'theme': 'dark'}))
        stub, words = self.fake_claude()
        p = self.install(stub, '--lang', 'en')
        self.assertIn('English (en)', p.stdout)
        applied = self.settings()
        self.assertEqual(applied['model'], 'some-model')
        self.assertEqual(applied['theme'], 'dark')
        verbs = self.verbs()
        self.assertIn('🥐 Baking', verbs)
        self.assertIn('🫠 Smooshing', verbs)
        self.assertIn('🎩 Conjuring', verbs)
        self.assertEqual(len(verbs), len(words) + 6)
        self.assertEqual(self.state()['language'], 'en')
        backups = list((self.home / CONFIG_DIR / 'backups').glob('spinner-*'))
        self.assertEqual(len(backups), 1)
        self.assertTrue((backups[0] / 'claude-settings.json').is_file())

    def test_chinese_install(self):
        stub, words = self.fake_claude()
        p = self.install(stub, '--lang', 'zh')
        self.assertIn('Chinese (zh)', p.stdout)
        verbs = self.verbs()
        self.assertIn('🥐 烘焙', verbs)
        self.assertIn('🍳 烹饪', verbs)
        self.assertIn('🎩 施法', verbs)
        self.assertNotIn('🥐 Baking', verbs)
        self.assertEqual(self.state()['language'], 'zh')

    def test_both_install(self):
        stub, words = self.fake_claude()
        self.install(stub, '--lang', 'both')
        verbs = self.verbs()
        self.assertIn('🥐 烘焙 · Baking', verbs)
        self.assertIn('🎩 施法 · Conjuring', verbs)
        self.assertEqual(self.state()['language'], 'both')

    def test_language_aliases(self):
        stub, _ = self.fake_claude()
        self.install(stub, '--lang', '中文')
        self.assertIn('🥐 烘焙', self.verbs())
        self.install(stub, '--lang', 'English')
        self.assertIn('🥐 Baking', self.verbs())
        self.install(stub, '--lang', '中英')
        self.assertIn('🥐 烘焙 · Baking', self.verbs())

    def test_reinstall_keeps_saved_language(self):
        stub, _ = self.fake_claude()
        self.install(stub, '--lang', 'zh')
        self.install(stub)  # no --lang
        self.assertIn('🥐 烘焙', self.verbs())
        self.assertEqual(self.state()['language'], 'zh')

    def test_reinstall_picks_up_new_native_verbs(self):
        stub, _ = self.fake_claude()
        self.install(stub, '--lang', 'zh')
        stub, _ = self.fake_claude(extra=['Zigzagging'])
        self.install(stub)  # keeps Chinese
        self.assertIn('🦓 蛇行', self.verbs())

    def test_unknown_verb_stays_english(self):
        stub, _ = self.fake_claude(extra=['Ferbling'])
        p = self.install(stub, '--lang', 'zh')
        self.assertTrue(any(v.endswith(' Ferbling') for v in self.verbs()))
        self.assertIn('no Chinese translation', p.stdout)

    def test_remove_restores_previous_value(self):
        settings = self.home / '.claude' / 'settings.json'
        settings.parent.mkdir()
        original = {'model': 'some-model',
                    'spinnerVerbs': {'mode': 'append', 'verbs': ['Mine']}}
        settings.write_text(json.dumps(original))
        stub, _ = self.fake_claude()
        self.install(stub, '--lang', 'both')
        p = self.run_cmd([sys.executable, str(SPINNER), '--remove'])
        self.assertIn('Removed the playful spinner', p.stdout)
        self.assertEqual(json.loads(settings.read_text()), original)
        self.assertFalse((self.home / CONFIG_DIR / 'spinner-install-state.json').exists())
        # A second remove leaves settings alone.
        p = self.run_cmd([sys.executable, str(SPINNER), '--remove'])
        self.assertIn('No spinner state recorded', p.stdout)
        self.assertEqual(json.loads(settings.read_text()), original)

    def test_translation_coverage(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location('claude_spinner', SPINNER)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        self.assertEqual(set(module.FALLBACK_VERBS), set(module.CHINESE))
        self.assertEqual(set(module.FALLBACK_VERBS), set(module.EMOJI))
        self.assertTrue(all(chinese for _, _, chinese in module.EXTRAS))

    def test_installer_default_and_language_modes(self):
        stub, words = self.fake_claude()
        env = {'PATH': str(stub.parent) + os.pathsep + os.environ['PATH']}
        target = self.home / CONFIG_DIR
        self.run_cmd(['bash', 'scripts/install.sh'], extra_env=env)
        self.assertIn('🥐 Baking', self.verbs())
        self.assertEqual(self.state()['language'], 'en')
        self.assertTrue((target / 'claude-spinner.py').is_file())
        self.assertFalse((self.home / '.zshrc').exists())
        self.run_cmd(['bash', 'scripts/install.sh', '--lang', 'zh'], extra_env=env)
        self.assertIn('🥐 烘焙', self.verbs())
        self.run_cmd(['bash', 'scripts/install.sh', '--lang=both'], extra_env=env)
        self.assertIn('🥐 烘焙 · Baking', self.verbs())
        # Re-running without --lang keeps the saved language.
        self.run_cmd(['bash', 'scripts/install.sh'], extra_env=env)
        self.assertEqual(self.state()['language'], 'both')

    def test_installer_rejects_removed_flags_and_bad_language(self):
        for args in (['--with-claude'], ['--with-spinner'], ['--lang', 'fr']):
            p = self.run_cmd(['bash', 'scripts/install.sh', *args], expected=2)
            self.assertTrue('Unknown' in p.stderr, p.stderr)

    def test_script_rejects_removed_options(self):
        stub, _ = self.fake_claude()
        env = {'PATH': str(stub.parent) + os.pathsep + os.environ['PATH']}
        for args in (['--check'], ['--list'], ['--dry-run'],
                     ['--claude', str(stub)], ['--install', '--remove']):
            self.run_cmd([sys.executable, str(SPINNER), *args],
                         expected=2, extra_env=env)

    def test_installer_help(self):
        p = self.run_cmd(['bash', 'scripts/install.sh', '--help'])
        self.assertIn('--lang zh|en|both', p.stdout)


if __name__ == '__main__':
    unittest.main()
