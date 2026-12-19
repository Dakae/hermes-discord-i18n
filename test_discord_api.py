import json
import unittest

from discord_api import DiscordAPI


class FakeClock:
    def __init__(self, start=100.0):
        self.now = start
        self.sleeps = []

    def clock(self):
        return self.now

    def sleep(self, seconds):
        self.sleeps.append(seconds)
        self.now += seconds


class FakeTransport:
    def __init__(self, *responses):
        self.responses = list(responses)
        self.calls = []

    def __call__(self, method, path, body, headers):
        self.calls.append((method, path, body, dict(headers)))
        if not self.responses:
            raise AssertionError('unexpected transport call')
        response = self.responses.pop(0)
        if isinstance(response, BaseException):
            raise response
        return response


def reply(status, payload=None, headers=None):
    if isinstance(payload, bytes):
        data = payload
    else:
        data = json.dumps(payload).encode('utf8') if payload is not None else b''
    return status, headers or {}, data


class DiscordAPITest(unittest.TestCase):
    def setUp(self):
        self.token = 'test-token-secret'
        self.clock = FakeClock()

    def make_api(self, *responses, **kwargs):
        transport = FakeTransport(*responses)
        kwargs.setdefault('clock', self.clock.clock)
        kwargs.setdefault('sleep', self.clock.sleep)
        api = DiscordAPI(self.token, transport=transport, **kwargs)
        return api, transport

    def test_application_get(self):
        api, transport = self.make_api(reply(200, {'id': '123', 'name': 'Hermes'}))
        result = api.application()
        self.assertEqual(result, {'id': '123', 'name': 'Hermes'})
        method, path, body, headers = transport.calls[0]
        self.assertEqual(method, 'GET')
        self.assertEqual(path, '/api/v10/oauth2/applications/@me')
        self.assertIsNone(body)
        self.assertEqual(headers['Authorization'], f'Bot {self.token}')
        self.assertEqual(headers['Accept'], 'application/json')
        self.assertNotIn('Content-Type', headers)

    def test_commands_get_with_localizations(self):
        rows = [{'id': '1', 'name': 'model'}]
        api, transport = self.make_api(reply(200, rows))
        result = api.commands('123456789')
        self.assertEqual(result, rows)
        method, path, body, headers = transport.calls[0]
        self.assertEqual(method, 'GET')
        self.assertEqual(path, '/api/v10/applications/123456789/commands?with_localizations=true')
        self.assertIsNone(body)
        self.assertEqual(headers['Authorization'], f'Bot {self.token}')

    def test_patch_sends_json_body(self):
        payload = {'description_localizations': {'ko': '현재 모델'}}
        api, transport = self.make_api(reply(200, {'id': '456', 'name': 'model'}))
        result = api.patch(123, '456', payload)
        self.assertEqual(result, {'id': '456', 'name': 'model'})
        method, path, body, headers = transport.calls[0]
        self.assertEqual(method, 'PATCH')
        self.assertEqual(path, '/api/v10/applications/123/commands/456')
        self.assertEqual(json.loads(body.decode('utf8')), payload)
        self.assertEqual(headers['Content-Type'], 'application/json')
        self.assertEqual(headers['Authorization'], f'Bot {self.token}')

    def test_redirects_are_not_followed(self):
        api, transport = self.make_api(reply(302, headers={'Location': 'https://example.test/'}))
        with self.assertRaises(RuntimeError) as caught:
            api.application()
        self.assertIn('redirect', str(caught.exception).lower())
        self.assertEqual(len(transport.calls), 1)
        self.assertEqual(self.clock.sleeps, [])

    def test_429_honors_json_retry_after(self):
        api, transport = self.make_api(
            reply(429, {'message': 'rate limited', 'retry_after': 1.25, 'global': False}),
            reply(200, {'id': '123'}),
        )
        self.assertEqual(api.application(), {'id': '123'})
        self.assertEqual(len(transport.calls), 2)
        self.assertEqual(self.clock.sleeps, [1.25])

    def test_429_falls_back_to_retry_after_header(self):
        api, transport = self.make_api(
            reply(429, {}, headers={'Retry-After': '2'}),
            reply(200, {'id': '123'}),
        )
        self.assertEqual(api.application(), {'id': '123'})
        self.assertEqual(len(transport.calls), 2)
        self.assertEqual(self.clock.sleeps, [2.0])

    def test_429_retries_are_bounded(self):
        api, transport = self.make_api(
            reply(429, {'retry_after': 0.5}),
            reply(429, {'retry_after': 0.5}),
            reply(429, {'retry_after': 0.5}),
            max_attempts=3,
        )
        with self.assertRaises(RuntimeError) as caught:
            api.application()
        self.assertEqual(len(transport.calls), 3)
        self.assertEqual(self.clock.sleeps, [0.5, 0.5])
        self.assertNotIn(self.token, str(caught.exception))
        self.assertIn('HTTP 429', str(caught.exception))
        self.assertIn('rate limited', str(caught.exception))

    def test_patch_retries_only_on_429(self):
        api, transport = self.make_api(
            reply(429, {'retry_after': 0.75}),
            reply(200, {'id': '456'}),
        )
        self.assertEqual(api.patch('1', '456', {'description': 'x'}), {'id': '456'})
        self.assertEqual(len(transport.calls), 2)
        self.assertEqual(self.clock.sleeps, [0.75])

    def test_patch_does_not_retry_server_error(self):
        api, transport = self.make_api(
            reply(500, {'message': 'server error', 'code': 0}),
            reply(200, {'id': '456'}),
        )
        with self.assertRaises(RuntimeError) as caught:
            api.patch('1', '456', {'description': 'x'})
        self.assertEqual(len(transport.calls), 1)
        self.assertEqual(self.clock.sleeps, [])
        message = str(caught.exception)
        self.assertIn('HTTP 500', message)
        self.assertIn('server error', message)
        self.assertNotIn(self.token, message)

    def test_patch_does_not_retry_transport_error(self):
        api, transport = self.make_api(
            TimeoutError(f'timed out with {self.token}'),
            reply(200, {'id': '456'}),
        )
        with self.assertRaises(RuntimeError) as caught:
            api.patch('1', '456', {'description': 'x'})
        self.assertEqual(len(transport.calls), 1)
        self.assertEqual(self.clock.sleeps, [])
        self.assertNotIn(self.token, str(caught.exception))
        self.assertIn('[redacted]', str(caught.exception))

    def test_get_retries_transport_error_then_succeeds(self):
        api, transport = self.make_api(
            TimeoutError(f'slow {self.token}'),
            reply(200, {'id': '123'}),
        )
        self.assertEqual(api.application(), {'id': '123'})
        self.assertEqual(len(transport.calls), 2)
        self.assertEqual(len(self.clock.sleeps), 1)

    def test_get_5xx_retries_are_bounded(self):
        api, transport = self.make_api(
            reply(503, {'message': 'unavailable'}),
            reply(503, {'message': 'unavailable'}),
            max_attempts=2,
        )
        with self.assertRaises(RuntimeError) as caught:
            api.commands('1')
        self.assertEqual(len(transport.calls), 2)
        self.assertEqual(self.clock.sleeps, [0.5])
        self.assertIn('HTTP 503', str(caught.exception))

    def test_proactively_waits_on_exhausted_bucket(self):
        exhausted = {
            'X-RateLimit-Bucket': 'bucket-hash',
            'X-RateLimit-Remaining': '0',
            'X-RateLimit-Reset-After': '2.5',
        }
        api, transport = self.make_api(
            reply(200, {'id': '1'}, headers=exhausted),
            reply(200, {'id': '2'}, headers={'X-RateLimit-Remaining': '4'}),
            reply(200, {'id': '3'}),
        )
        self.assertEqual(api.application(), {'id': '1'})
        self.assertEqual(self.clock.sleeps, [])
        self.assertEqual(api.application(), {'id': '2'})
        self.assertEqual(self.clock.sleeps, [2.5])
        self.assertEqual(self.clock.now, 102.5)
        self.assertEqual(api.application(), {'id': '3'})
        self.assertEqual(self.clock.sleeps, [2.5])
        self.assertEqual(len(transport.calls), 3)

    def test_error_body_is_sanitized(self):
        api, transport = self.make_api(
            reply(400, {'message': f'bad header {self.token}\nmore', 'code': 50035}),
        )
        with self.assertRaises(RuntimeError) as caught:
            api.application()
        message = str(caught.exception)
        self.assertNotIn(self.token, message)
        self.assertIn('[redacted]', message)
        self.assertIn('HTTP 400', message)
        self.assertIn('50035', message)
        self.assertNotIn('\n', message)
        self.assertEqual(len(transport.calls), 1)

    def test_invalid_token_and_arguments_rejected(self):
        for token in ('', '   ', 'a b', 'a\nb', None, 123):
            with self.assertRaises(ValueError):
                DiscordAPI(token, transport=FakeTransport())
        with self.assertRaises(ValueError):
            DiscordAPI(self.token, transport=FakeTransport(), max_attempts=0)
        api, transport = self.make_api()
        with self.assertRaises(ValueError):
            api.commands('../other')
        with self.assertRaises(ValueError):
            api.patch('1', '../2', {})
        with self.assertRaises(ValueError):
            api.patch('1', '2', 'not a dict')
        with self.assertRaises(ValueError):
            api.patch('1', '2', {'x': float('nan')})
        self.assertEqual(transport.calls, [])

    def test_invalid_payload_types_rejected(self):
        api, _ = self.make_api(reply(200, ['not', 'a', 'dict']))
        with self.assertRaises(RuntimeError):
            api.application()
        api, _ = self.make_api(reply(200, {'not': 'a list'}))
        with self.assertRaises(RuntimeError):
            api.commands('1')
        api, _ = self.make_api(reply(200, b'not json'))
        with self.assertRaises(RuntimeError):
            api.application()


if __name__ == '__main__':
    unittest.main()
