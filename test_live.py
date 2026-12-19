import contextlib
import io
import json
import tempfile
import unittest
from copy import deepcopy
from i18n import ROOT, load, read
from live import run, LOC


class MockDiscord:
    def __init__(self):
        self.rows = read(ROOT/'examples/commands.json')
        for i, row in enumerate(self.rows):
            row['id'] = str(i)
        self.sent = []
        self.fail = None

    def application(self):
        return {'id': '42', 'name': 'demo'}

    def commands(self, app):
        return deepcopy(self.rows)

    def patch(self, app, cid, payload):
        self.sent.append(cid)
        if self.fail == 'before' and cid == '1':
            raise RuntimeError('disconnected')
        if self.fail != 'ignored':
            self.rows[int(cid)].update(deepcopy(payload))
        if self.fail == 'after':
            raise RuntimeError('lost response')


class LiveTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=ROOT)
        self.addCleanup(tmp.cleanup)
        self.home = ROOT/tmp.name
        self.packs = load(ROOT/'locales')
        self.api = MockDiscord()
        self.state = self.home/'discord-i18n/42.json'
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))

    def call(self, action='install', code='ko', dry=False, aid='42'):
        return run(self.api, self.home, action, code, self.packs, dry, aid)

    def test_preview_and_guard(self):
        self.assertEqual(self.call(dry=True), (2, 3, 0))
        for bad in (None, '7'):
            with self.assertRaises(ValueError):
                self.call(aid=bad)
        self.assertFalse(list(self.home.iterdir()))
        self.assertFalse(self.api.sent)

    def test_multiple_and_manual(self):
        model, new, private = self.api.rows
        new[LOC] = {'ko': '직접 작성'}
        self.assertEqual(self.call(), (1, 2, 1))
        self.call(code='ja')
        self.assertEqual(self.call('sync'), (0, 0, 1))
        model[LOC]['ko'] = '수동 변경'
        self.assertEqual(self.call('remove'), (1, 1, 1))
        self.assertIn('ja', model[LOC])
        self.call('uninstall')
        self.assertEqual(model[LOC]['ko'], '수동 변경')
        self.assertNotIn('ja', model[LOC])
        self.assertIn('fr', model[LOC])
        self.assertEqual(new[LOC]['ko'], '직접 작성')
        self.assertNotIn(LOC, private)
        self.assertFalse(read(self.state)['owned'])

    def test_resume(self):
        self.api.fail = 'before'
        with self.assertRaises(RuntimeError):
            self.call()
        self.api.fail = None
        self.assertEqual(self.call('sync'), (1, 1, 0))
        self.assertEqual(self.api.sent, ['0', '1', '1'])

    def test_lost_response(self):
        self.api.fail = 'after'
        with self.assertRaises(RuntimeError):
            self.call()
        self.api.fail = None
        self.call()
        self.assertEqual(self.api.sent, ['0', '1'])
        self.assertEqual(self.call('uninstall'), (2, 3, 0))

    def test_no_false_success(self):
        self.api.fail = 'ignored'
        with self.assertRaisesRegex(RuntimeError, 'verification'):
            self.call()
        self.assertTrue(read(self.state)['pending'])

    def test_update_and_drift(self):
        self.call()
        self.packs['ko']['commands']['model']['description'] = '개정판'
        self.assertEqual(self.call('sync'), (1, 1, 0))
        self.api.rows[0]['description'] = 'Changed'
        self.assertEqual(self.call('sync'), (0, 0, 1))
        self.assertEqual(self.call('remove'), (2, 3, 0))
        self.assertEqual(self.api.rows[0]['description'], 'Changed')
        self.assertEqual(self.state.stat().st_mode & 0o777, 0o600)
