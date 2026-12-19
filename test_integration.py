"""Exercise the CLI and real serializer together, without an external bot."""
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

import i18n


class Integration(unittest.TestCase):
    def test_roundtrip(self):
        with tempfile.TemporaryDirectory(dir=i18n.ROOT) as home:
            rows = i18n.read(i18n.ROOT/'examples/commands.json')
            for i, row in enumerate(rows, 1):
                row['id'] = str(i)
            original = json.loads(json.dumps(rows))
            writes = []

            def transport(method, path, body, headers, timeout):
                prefix = '/api/v10/applications/42/commands'
                if path.endswith('/oauth2/applications/@me'):
                    result = {'id': '42'}
                elif method == 'GET':
                    self.assertEqual(path, prefix + '?with_localizations=true')
                    result = rows
                else:
                    self.assertEqual(method, 'PATCH')
                    self.assertIn(path, (prefix + '/1', prefix + '/2'))
                    changes = json.loads(body)
                    self.assertLessEqual(set(changes), {'description_localizations', 'options'})
                    writes.append(path)
                    result = rows[int(path.split('/')[-1])-1]
                    result.update(changes)
                return 200, {}, json.dumps(result).encode()

            def cli(*args):
                out = io.StringIO()
                with patch('sys.argv', ['i18n.py', '--hermes-home', home, *args]), redirect_stdout(out):
                    i18n.main()
                return out.getvalue()

            with patch.dict('os.environ', {'DISCORD_BOT_TOKEN': 'test-only'}, clear=True), patch('discord_api.default_transport', transport):
                cli('install', 'ko', '--dry-run')
                self.assertFalse(writes)
                cli('install', 'ko', '--app-id', '42')
                self.assertIn('matching: 3', cli('status', 'ko', '--live'))
                cli('sync', '--app-id', '42')
                self.assertEqual(len(writes), 2)
                rows[0]['description_localizations'].pop('ko')
                self.assertIn('repair ko /model', cli('sync', '--repair-missing', '--dry-run'))
                self.assertEqual(len(writes), 2)
                cli('sync', '--repair-missing', '--app-id', '42')
                self.assertIn('matching: 3', cli('status', 'ko', '--live'))
                self.assertEqual(len(writes), 3)
                cli('uninstall', '--app-id', '42')
                self.assertEqual(len(writes), 5)
                for row in rows:
                    for item in [row, *row.get('options', [])]:
                        if item.get('description_localizations') is None:
                            item.pop('description_localizations', None)
                self.assertEqual(rows, original)
