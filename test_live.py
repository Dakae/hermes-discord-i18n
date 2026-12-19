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
            next(row for row in self.rows if row['id'] == cid).update(deepcopy(payload))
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

    def repair(self, **kwargs):
        return run(self.api, self.home, 'sync', None, self.packs,
                   expected='42', repair_missing=True, **kwargs)

    def test_repair_is_opt_in_and_reversible(self):
        self.call()
        row = self.api.rows[0]
        del row[LOC]['ko']
        row['options'][0][LOC] = None
        self.assertEqual(self.call('sync'), (0, 0, 2))
        before = self.state.read_bytes()
        self.assertEqual(self.repair(), (1, 2, 0))
        self.assertEqual(before, self.state.read_bytes())
        self.assertEqual(self.repair(dry=False), (1, 2, 0))
        self.assertEqual(self.repair(), (0, 0, 0))
        self.assertIn('fr', row[LOC])
        self.assertEqual(self.call('uninstall'), (2, 3, 0))
        self.assertNotIn('ko', row[LOC])

    def test_protect_manual_untracked_and_drift(self):
        self.api.rows[1][LOC] = {'ko': 'manual'}
        self.call()
        row = self.api.rows[0]
        row[LOC]['ko'] = 'direct edit'
        row['options'][0][LOC] = None
        row['options'][0]['description'] = 'changed'
        self.api.rows[1][LOC] = None
        self.assertEqual(self.repair(dry=False), (0, 0, 3))
        self.assertEqual(row[LOC]['ko'], 'direct edit')
        self.assertIsNone(self.api.rows[1][LOC])
        self.packs['en']['commands']['model']['options']['name'] = 'changed'
        self.assertEqual(self.repair(), (0, 0, 3))

    def test_recreated_id_and_lost_response(self):
        self.call()
        row = self.api.rows[1]
        row['id'] = '91'
        row.pop(LOC)
        state = read(self.state)
        state['owned']['1/new/ko'].pop('source')  # pre-upgrade state
        self.state.write_text(json.dumps(state))
        self.api.fail = 'after'
        with self.assertRaisesRegex(RuntimeError, 'lost response'):
            self.repair(dry=False)
        self.api.fail = None
        self.assertEqual(self.repair(dry=False), (0, 0, 0))
        state = read(self.state)
        self.assertNotIn('1/new/ko', state['owned'])
        self.assertIn('91/new/ko', state['owned'])
        self.assertEqual(self.call('uninstall'), (2, 3, 0))

    def test_ambiguous_orphan_requires_review(self):
        self.call()
        state = read(self.state)
        state['owned']['4/new/ko'] = dict(state['owned']['1/new/ko'], id='4', key='4/new/ko')
        self.state.write_text(json.dumps(state))
        row = self.api.rows[1]
        row['id'] = '91'
        row[LOC] = None
        self.assertEqual(self.repair(dry=False)[0], 0)
        self.assertIsNone(row[LOC])

    def test_after_hermes(self):
        from unittest.mock import patch
        self.call()
        self.api.rows[1][LOC] = None
        marker = self.home/'gateway/discord_command_sync_state.json'
        marker.parent.mkdir()
        with patch('live.time.time', return_value=1000):
            for state in [{}, {'last_attempt_at': 930, 'last_success_at': 920},
                          {'last_success_at': 999}, {'last_success_at': 900, 'retry_after_until': 1020}]:
                marker.write_text(json.dumps({'42': state}))
                self.assertEqual(self.repair(after_hermes=True, dry=False), (0, 0, 0))
            marker.write_text(json.dumps({'42': {'last_attempt_at': 800, 'last_success_at': 900}}))
            self.assertEqual(self.repair(after_hermes=True, dry=False), (1, 1, 0))

    def test_registration_race_blocks_write(self):
        from unittest.mock import patch
        self.call()
        self.api.rows[1][LOC] = None
        with patch('live.completed_sync', side_effect=[1, 1, None]):
            with self.assertRaisesRegex(RuntimeError, 'registration changed'):
                self.repair(after_hermes=True, dry=False)
        self.assertIsNone(self.api.rows[1][LOC])

    def test_once_per_success_and_no_api_on_defer(self):
        from unittest.mock import patch
        self.call()
        with patch.object(self.api, 'application', side_effect=AssertionError):
            self.assertEqual(self.repair(after_hermes=True, dry=False), (0, 0, 0))
        with patch('live.completed_sync', return_value=123):
            self.repair(after_hermes=True, dry=False)
            self.api.rows[1][LOC] = None
            with patch.object(self.api, 'application', side_effect=AssertionError):
                self.assertEqual(self.repair(after_hermes=True, dry=False), (0, 0, 0))
        with patch('live.completed_sync', return_value=124):
            self.assertEqual(self.repair(after_hermes=True, dry=False), (1, 1, 0))

    def test_repair_requires_matching_app_and_history(self):
        with self.assertRaisesRegex(ValueError, 'installation history'):
            self.repair()
        with self.assertRaisesRegex(ValueError, 'mismatch'):
            run(self.api, self.home, 'sync', None, self.packs, False, '43', repair_missing=True)
        self.assertFalse(self.api.sent)

    def test_recreated_manual_translation_is_not_claimed(self):
        self.call()
        row = self.api.rows[1]
        row['id'] = '91'
        row[LOC]['ko'] = 'edited'
        self.assertEqual(self.repair(dry=False)[0], 0)
        self.assertNotIn('91/new/ko', read(self.state)['owned'])
        self.assertEqual(row[LOC]['ko'], 'edited')

    def test_two_consecutive_recreations_retire_old_ids(self):
        self.call()
        row = self.api.rows[1]
        for cid in ('91', '92'):
            row['id'] = cid
            row[LOC] = None
            self.assertEqual(self.repair(dry=False), (1, 1, 0))
            keys = [k for k in read(self.state)['owned'] if k.endswith('/new/ko')]
            self.assertEqual(keys, [cid + '/new/ko'])
            self.assertEqual(self.repair(), (0, 0, 0))
        self.assertEqual(self.call('uninstall'), (2, 3, 0))
