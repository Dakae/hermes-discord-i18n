"""Discord HTTP transport for global application command localization.

Standard library only. Requests go to the fixed Discord API v10 HTTPS host,
redirects are never followed, 429 responses are retried within a bounded
budget while honoring retry_after, and exhausted rate-limit buckets are
waited out proactively before the next request. Ambiguous failures are
retried only for reads; PATCH is retried solely on HTTP 429. Every failure
is raised as a sanitized RuntimeError that never exposes the bot token.
"""
import functools
import http.client
import json
import math
import ssl
import time

HOST = 'discord.com'
API_PREFIX = '/api/v10'
MAX_BODY = 8 * 1024 * 1024


def default_transport(method, path, body, headers, timeout=30.0):
    """Perform one HTTPS request to the fixed host; return (status, headers, bytes)."""
    connection = http.client.HTTPSConnection(
        HOST, timeout=timeout, context=ssl.create_default_context())
    try:
        connection.request(method, path, body=body, headers=headers)
        response = connection.getresponse()
        data = response.read(MAX_BODY + 1)
        if len(data) > MAX_BODY:
            raise RuntimeError('response body too large')
        merged = {name.lower(): value for name, value in response.getheaders()}
        return response.status, merged, data
    finally:
        connection.close()


class DiscordAPI:
    """Minimal Discord application-command client with injectable transport."""

    def __init__(self, token, *, transport=None, sleep=time.sleep, clock=time.monotonic,
                 max_attempts=4, timeout=30.0):
        if (not isinstance(token, str) or not token or token != token.strip()
                or any(ch.isspace() or not ch.isprintable() for ch in token)):
            raise ValueError('invalid token')
        if isinstance(max_attempts, bool) or not isinstance(max_attempts, int) or max_attempts < 1:
            raise ValueError('max_attempts must be a positive integer')
        if not callable(sleep) or not callable(clock):
            raise ValueError('sleep and clock must be callable')
        if transport is not None and not callable(transport):
            raise ValueError('transport must be callable')
        if (isinstance(timeout, bool) or not isinstance(timeout, (int, float))
                or not math.isfinite(timeout) or timeout <= 0):
            raise ValueError('timeout must be positive')
        self._token = token
        self.transport = transport or functools.partial(default_transport, timeout=float(timeout))
        self.sleep = sleep
        self.clock = clock
        self.max_attempts = max_attempts
        self._exhausted = {}
        self._route_buckets = {}

    def __repr__(self):
        return f'DiscordAPI({HOST!r})'

    def application(self):
        data = self._request('GET', f'{API_PREFIX}/oauth2/applications/@me', allow_retry=True)
        if not isinstance(data, dict):
            raise RuntimeError('GET /oauth2/applications/@me returned an invalid payload')
        return data

    def commands(self, app_id):
        app = _snowflake(app_id, 'app_id')
        path = f'{API_PREFIX}/applications/{app}/commands?with_localizations=true'
        data = self._request('GET', path, allow_retry=True)
        if not isinstance(data, list):
            raise RuntimeError(self._sanitize(f'GET {path} returned an invalid payload'))
        return data

    def patch(self, app_id, command_id, payload):
        app = _snowflake(app_id, 'app_id')
        command = _snowflake(command_id, 'command_id')
        if not isinstance(payload, dict):
            raise ValueError('payload must be a JSON object')
        path = f'{API_PREFIX}/applications/{app}/commands/{command}'
        data = self._request('PATCH', path, payload=payload, allow_retry=False)
        if not isinstance(data, dict):
            raise RuntimeError(self._sanitize(f'PATCH {path} returned an invalid payload'))
        return data

    def _request(self, method, path, *, payload=None, allow_retry=False):
        route = f'{method} {path}'
        body = None
        if payload is not None:
            try:
                body = json.dumps(
                    payload, ensure_ascii=False, separators=(',', ':'), allow_nan=False,
                ).encode('utf8')
            except (TypeError, ValueError) as exc:
                raise ValueError(self._sanitize(f'invalid payload: {exc}')) from None
        headers = {
            'Authorization': f'Bot {self._token}',
            'Accept': 'application/json',
            'User-Agent': 'hermes-discord-i18n',
        }
        if body is not None:
            headers['Content-Type'] = 'application/json'
        attempts = self.max_attempts
        for attempt in range(attempts):
            self._wait_for_bucket(route)
            try:
                status, response_headers, data = self.transport(method, path, body, headers)
            except Exception as exc:
                if method == 'PATCH' or not allow_retry or attempt == attempts - 1:
                    raise RuntimeError(self._sanitize(
                        f'{route} request failed: {type(exc).__name__}: {exc}'
                    )) from None
                self.sleep(_backoff(attempt))
                continue
            status = _status_code(status)
            response_headers = _normalize_headers(response_headers)
            if status == 429:
                wait = _retry_after(response_headers, data)
                if attempt == attempts - 1:
                    raise RuntimeError(self._sanitize(
                        f'{route} rate limited (HTTP 429) after {attempts} attempts'
                    )) from None
                self.sleep(wait)
                continue
            self._remember_bucket(route, response_headers)
            if 200 <= status < 300:
                return self._decode(route, data)
            if 300 <= status < 400:
                raise RuntimeError(self._sanitize(
                    f'{route} unexpected redirect (HTTP {status})'
                ))
            if (allow_retry and method != 'PATCH'
                    and (status >= 500 or status == 408) and attempt < attempts - 1):
                self.sleep(_backoff(attempt))
                continue
            raise RuntimeError(self._sanitize(self._error_detail(route, status, data)))
        raise RuntimeError(self._sanitize(f'{route} failed after {attempts} attempts'))

    def _wait_for_bucket(self, route):
        key = self._route_buckets.get(route, route)
        deadline = self._exhausted.pop(key, None)
        if deadline is None:
            return
        delay = deadline - self.clock()
        if delay > 0:
            self.sleep(delay)

    def _remember_bucket(self, route, headers):
        bucket = headers.get('x-ratelimit-bucket')
        if bucket:
            key = f'bucket:{bucket}'
            self._route_buckets[route] = key
        else:
            key = self._route_buckets.get(route, route)
        remaining = _seconds(headers.get('x-ratelimit-remaining'))
        reset_after = _seconds(headers.get('x-ratelimit-reset-after'))
        if remaining == 0 and reset_after is not None:
            deadline = self.clock() + reset_after
            current = self._exhausted.get(key)
            self._exhausted[key] = deadline if current is None else max(current, deadline)

    def _decode(self, route, data):
        try:
            if isinstance(data, str):
                data = data.encode('utf8')
            return json.loads(data.decode('utf8')) if data else None
        except (AttributeError, UnicodeDecodeError, ValueError, TypeError):
            raise RuntimeError(self._sanitize(f'{route} returned invalid JSON')) from None

    def _error_detail(self, route, status, data):
        detail = ''
        try:
            if isinstance(data, (bytes, bytearray)):
                raw = data.decode('utf8')
            elif isinstance(data, str):
                raw = data
            else:
                raw = ''
            parsed = json.loads(raw) if raw else None
            if isinstance(parsed, dict):
                message = parsed.get('message')
                code = parsed.get('code')
                if isinstance(message, str) and message.strip():
                    detail = message.strip()
                if isinstance(code, int) and not isinstance(code, bool):
                    detail = f'{detail} (code {code})' if detail else f'code {code}'
        except (UnicodeDecodeError, ValueError, TypeError):
            pass
        suffix = f': {detail}' if detail else ''
        return f'{route} failed with HTTP {status}{suffix}'

    def _sanitize(self, message):
        text = str(message).replace(self._token, '[redacted]')
        text = ''.join(ch if ch.isprintable() else ' ' for ch in text).strip()
        return text[:300]


def _snowflake(value, name):
    if isinstance(value, bool):
        raise ValueError(f'invalid {name}')
    if isinstance(value, int):
        if value <= 0:
            raise ValueError(f'invalid {name}')
        text = str(value)
    elif isinstance(value, str) and value and value.isascii() and value.isdigit():
        text = value
    else:
        raise ValueError(f'invalid {name}')
    if len(text) > 30:
        raise ValueError(f'invalid {name}')
    return text


def _seconds(value):
    if value is None or isinstance(value, bool):
        return None
    try:
        seconds = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(seconds) or seconds < 0:
        return None
    return seconds


def _retry_after(headers, data):
    try:
        if isinstance(data, (bytes, bytearray)):
            raw = data.decode('utf8')
        elif isinstance(data, str):
            raw = data
        else:
            raw = ''
        parsed = json.loads(raw) if raw else None
    except (UnicodeDecodeError, ValueError, TypeError):
        parsed = None
    if isinstance(parsed, dict):
        value = _seconds(parsed.get('retry_after'))
        if value is not None:
            return value
    for name in ('retry-after', 'x-ratelimit-reset-after'):
        value = _seconds(headers.get(name))
        if value is not None:
            return value
    return 1.0


def _normalize_headers(headers):
    if headers is None:
        return {}
    try:
        items = headers.items()
    except AttributeError:
        return {}
    return {str(key).lower(): str(value) for key, value in items}


def _status_code(status):
    if isinstance(status, bool):
        raise RuntimeError('transport returned an invalid HTTP status')
    try:
        code = int(status)
    except (TypeError, ValueError):
        raise RuntimeError('transport returned an invalid HTTP status') from None
    if code < 100 or code > 599:
        raise RuntimeError('transport returned an invalid HTTP status')
    return code


def _backoff(attempt):
    return min(30.0, 0.5 * (2 ** attempt))
