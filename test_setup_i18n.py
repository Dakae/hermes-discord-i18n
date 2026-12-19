import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch, Mock

import setup_i18n as setup
from test_live import MockDiscord


class WizardTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.home = self.base / '.hermes'
        self.home.mkdir()
        (self.home / '.env').write_text('DISCORD_BOT_TOKEN=test-only\n')
        self.api = MockDiscord()
        self.log = self.enterContext(redirect_stdout(io.StringIO()))
        self.enterContext(patch.dict('os.environ', {}, clear=True))
        self.enterContext(patch.object(setup, 'DiscordAPI', return_value=self.api))
        self.system = self.enterContext(patch.object(setup, 'systemctl', return_value=Mock(returncode=0)))
        self.enterContext(patch('setup_i18n.shutil.which', return_value='/usr/bin/systemctl'))
        self.enterContext(patch('setup_i18n.subprocess.run', return_value=Mock(returncode=0)))

    def invoke(self, action, *answers):
        with patch('builtins.input', side_effect=answers):
            return setup.wizard(action, self.home, self.base)

    def test_cancel_is_read_only(self):
        self.invoke('install', '1', 'y', '')
        self.assertFalse(self.api.sent)
        self.assertFalse((self.base / '.config').exists())
        self.assertFalse((self.home / 'discord-i18n').exists())
        self.assertNotIn('test-only', self.log.getvalue())

    def test_full_flow(self):
        self.assertEqual(self.invoke('install', 'ko', 'y', 'y'), 0)
        self.assertIn('3/3', self.log.getvalue())
        self.assertTrue((self.base / '.local/share/hermes-discord-i18n/locales/ko.json').is_file())
        self.system.assert_any_call('enable', '--now', 'hermes-discord-i18n@42.timer')
        self.assertEqual(self.invoke('install', '1', 'y', 'y'), 0)
        self.assertEqual(len(self.api.sent), 2)
        self.api.rows[1].pop('description_localizations')
        self.assertEqual(self.invoke('sync', 'yes'), 0)
        self.assertEqual(len(self.api.sent), 3)
        self.invoke('disable', 'y')
        self.system.assert_called_with('disable', '--now', 'hermes-discord-i18n@42.timer')
        self.invoke('uninstall', 'n')
        self.assertEqual(len(self.api.sent), 3)
        self.assertEqual(self.invoke('uninstall', 'y'), 0)
        self.assertEqual(len(self.api.sent), 5)
        self.assertIn('fr', self.api.rows[0]['description_localizations'])

    def test_manual_install_without_systemd(self):
        with patch('setup_i18n.shutil.which', return_value=None):
            self.assertEqual(self.invoke('install', 'ja', 'y'), 0)
        self.assertEqual(self.api.sent, ['0'])
        self.system.assert_not_called()

    def test_exported_token_mismatch(self):
        with patch.dict('os.environ', {'DISCORD_BOT_TOKEN': 'another'}):
            self.invoke('install', 'ko', 'n')
        self.assertIn('same bot token', self.log.getvalue())
        self.assertFalse(self.api.sent)

    def test_bad_selection_no_changes(self):
        with self.assertRaises(ValueError):
            self.invoke('install', '0')
        self.assertFalse(self.api.sent)

    def test_refuse_overwrite_edited_unit(self):
        setup.copy_runtime(self.base)
        unit = self.base / '.config/systemd/user/hermes-discord-i18n@.timer'
        unit.write_text('customized')
        with self.assertRaisesRegex(ValueError, 'Existing unit differs'):
            setup.copy_runtime(self.base)
        self.assertEqual(unit.read_text(), 'customized')
