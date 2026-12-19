"""Linux: guarded global-command localization and per-application recovery."""
import fcntl
import json
import os
import tempfile
import time
from copy import deepcopy
from pathlib import Path

from merge import _build_template_map, _collect_options

LOC = 'description_localizations'


def token(home):
    value = os.environ.get('DISCORD_BOT_TOKEN', '').strip()
    if not value and (home / '.env').is_file():
        for line in (home / '.env').read_text(encoding='utf8').splitlines():
            key, _, val = line.partition('=')
            if key.strip().removeprefix('export ') == 'DISCORD_BOT_TOKEN':
                value = val.strip().strip('\"\'')
    if not value or any(c.isspace() for c in value):
        raise ValueError('Set DISCORD_BOT_TOKEN in environment or Hermes .env')
    return value


def save(path, state):
    with tempfile.NamedTemporaryFile(dir=path.parent, mode='w', delete=False) as out:
        json.dump(state, out, ensure_ascii=False)
        out.flush()
        os.fsync(out.fileno())
    os.replace(out.name, path)
    fd = os.open(path.parent, os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def index(rows):
    result = {}
    for row in rows:
        if row.get('type', 1) != 1 or row.get('guild_id') is not None:
            continue
        cid = str(row['id'])
        if not cid.isdecimal() or cid in result:
            raise ValueError('invalid command ID')
        result[cid] = row
    return result


def nodes(row):
    return {(): row, **_collect_options(row.get('options'))}


def check(before, after):
    # Missing and null localization dictionaries are equivalent on Discord.
    def normalize(obj):
        obj = deepcopy(obj)
        obj.pop('version', None)
        for node in nodes(obj).values():
            if not node.get(LOC):
                node.pop(LOC, None)
        return obj
    return normalize(before) == normalize(after)


def completed_sync(home, aid):
    """Use Hermes safe sync's success marker, never a fixed startup delay."""
    path = home / 'gateway' / 'discord_command_sync_state.json'
    if not path.exists():
        return None
    entry = json.loads(path.read_text()).get(aid, {})
    success = entry.get('last_success_at', 0)
    now = time.time()
    if (success and entry.get('last_attempt_at', 0) <= success <= now - 60
            and entry.get('retry_after_until', 0) <= now):
        return success
    return None


def commit_edit(owned, item):
    if item.get('replaces'):
        owned.pop(item['replaces'], None)
    if item['to'] is None:
        owned.pop(item['key'], None)
    else:
        owned[item['key']] = item


def run(api, home, action, code, packs, dry=True, expected=None, *,
        repair_missing=False, after_hermes=False):
    if repair_missing and action != 'sync':
        raise ValueError('repair requires sync')
    if after_hermes:
        if not repair_missing or not expected or not expected.isascii() or not expected.isdecimal():
            raise ValueError('--after-hermes requires --repair-missing and --app-id')
        ready = completed_sync(home, expected)
        if not ready:
            print('deferred: no completed Hermes safe sync for this app')
            return 0, 0, 0
        previous = home / 'discord-i18n' / (expected + '.json')
        if not dry and previous.exists():
            last = json.loads(previous.read_text())
            if last.get('last_repair') == ready and not last.get('pending'):
                print('already checked this Hermes registration')
                return 0, 0, 0
    app = api.application()
    aid = str(app['id'])
    if not aid.isascii() or not aid.isdecimal() or (expected and expected != aid):
        raise ValueError('application ID mismatch')
    print('application:', app.get('name', ''), aid, 'preview' if dry else 'write')
    if not dry and expected != aid:
        raise ValueError('run --dry-run first, then supply --app-id ID')
    directory = home / 'discord-i18n'
    if not dry:
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = directory / (aid + '.json')
    if dry:
        return process(api, aid, path, action, code, packs, dry, repair_missing, after_hermes)
    # Lock the directory inode, not the atomically replaced state file.
    fd = os.open(directory, os.O_DIRECTORY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return process(api, aid, path, action, code, packs, dry, repair_missing, after_hermes)
    finally:
        os.close(fd)


def process(api, aid, path, action, code, packs, dry, repair_missing=False, after_hermes=False):
    marker = completed_sync(path.parent.parent, aid) if after_hermes else None
    if after_hermes and not marker:
        raise RuntimeError('Hermes registration changed; retry later')
    if repair_missing and not path.exists():
        raise ValueError('repair requires existing installation history')
    state = json.loads(path.read_text()) if path.exists() else {
        'app': aid, 'installed': [], 'owned': {}, 'pending': None}
    if state['app'] != aid:
        raise ValueError('wrong state file')
    if after_hermes and not dry and not state['pending'] and state.get('last_repair') == marker:
        print('already checked this Hermes registration')
        return 0, 0, 0
    rows = index(api.commands(aid))
    owned = state['owned']
    # Reconcile an interrupted PATCH from live values before planning again.
    for item in state['pending'] or []:
        row = rows.get(item['id'])
        if row is None or row['name'] != item['name']:
            raise RuntimeError('pending command unavailable; inspect state')
        node = nodes(row).get(tuple(item['path']))
        if node is None:
            raise RuntimeError('pending field unavailable; inspect state')
        current = (node.get(LOC) or {}).get(item['locale'])
        if current == item['to']:
            commit_edit(owned, item)
        elif current != item['from']:
            print('conflict after interruption:', item['key'])
    state['pending'] = None
    installed = set(state['installed'])
    removing = action in ('remove', 'uninstall')
    if action == 'install':
        installed.add(code)
    targets = installed.copy() if action in ('sync', 'uninstall') else {code}
    if removing:
        targets &= installed
    elif any(k not in packs or k == 'en' for k in targets):
        raise ValueError('unknown or missing language pack')
    catalog = _build_template_map(packs.get('en', {}))
    translations = {} if removing else {k: _build_template_map(packs[k]) for k in targets}
    state['installed'] = sorted(installed)
    if not dry:
        save(path, state)
    # Only migrate a unique orphan with the same command, locale and option path.
    orphans = {}
    if repair_missing:
        for old_key, entry in owned.items():
            if entry['id'] not in rows:
                identity = (entry['name'], entry['locale'], tuple(entry['path']))
                orphans.setdefault(identity, []).append(old_key)
    seen = set()
    modified = count = problems = 0
    for cid, original in rows.items():
        name = original['name']
        updated = deepcopy(original)
        edits = []
        for parts, node in nodes(updated).items():
            for lang in sorted(targets):
                key = '/'.join((cid, name, lang, *parts))
                seen.add(key)
                prior = owned.get(key)
                replaces = None
                if repair_missing and not prior:
                    candidates = orphans.get((name, lang, parts), [])
                    if len(candidates) == 1:
                        replaces = candidates[0]
                        prior = owned[replaces]
                if removing and not prior:
                    continue
                if not removing:
                    target = translations[lang].get(name, {}).get(parts)
                    if target is None or parts not in catalog.get(name, {}):
                        if repair_missing:
                            print('uncatalogued' if parts not in catalog.get(name, {}) else 'untranslated',
                                  lang, '/' + '/'.join((name, *parts)))
                            if prior or parts in catalog.get(name, {}):
                                problems += 1
                        continue
                    if (node.get('description') != catalog[name][parts] or
                            (repair_missing and prior and prior.get('source', catalog[name][parts]) != catalog[name][parts])):
                        print('source drift:', key)
                        problems += 1
                        continue
                else:
                    target = prior['original']
                loc = node.get(LOC) or {}
                current = loc.get(lang)
                if repair_missing:
                    if not prior:
                        if current != target:
                            print('untracked; review:', key)
                            problems += 1
                        continue
                    if current is not None:
                        if current != prior['to']:
                            print('conflict:', key)
                            problems += 1
                        elif current != target:
                            print('pack update available:', key)
                        continue
                elif prior and current != prior['to']:
                    # Re-registration can clear all translations. A manually
                    # cleared value is indistinguishable: require human review.
                    print('conflict:', key)
                    problems += 1
                    if removing:
                        owned.pop(key)
                    continue
                if current == target:
                    continue  # never claim an identical manual translation
                if not prior and current is not None:
                    print('manual translation:', key)
                    problems += 1
                    continue
                if target is None:
                    loc.pop(lang, None)
                else:
                    loc[lang] = target
                node[LOC] = loc or None
                edits.append({'key': key, 'id': cid, 'name': name, 'path': list(parts),
                              'locale': lang, 'from': current, 'to': target,
                              'original': prior['original'] if prior else current})
                if not removing:
                    edits[-1]['source'] = node['description']
                if replaces:
                    edits[-1]['replaces'] = replaces
                    seen.add(replaces)
                verb = 'repair' if repair_missing else 'restore' if removing else 'apply'
                print(verb, lang, '/' + '/'.join((name, *parts)))
        if not edits:
            continue
        count += len(edits)
        modified += 1
        if dry:
            continue
        # Options are replaced as a whole. Refuse stale snapshots before PATCH.
        fresh = index(api.commands(aid)).get(cid)
        if fresh != original:
            raise RuntimeError('command changed during planning; rerun')
        payload = {}
        if any(not e['path'] for e in edits):
            payload[LOC] = updated[LOC]
        if any(e['path'] for e in edits):
            payload['options'] = updated['options']
        if after_hermes and completed_sync(path.parent.parent, aid) != marker:
            raise RuntimeError('Hermes registration changed; retry later')
        state['pending'] = edits
        save(path, state)
        api.patch(aid, cid, payload)
        confirmed = index(api.commands(aid)).get(cid)
        if confirmed is None or not check(updated, confirmed):
            raise RuntimeError('verification failed; inspect status before retry')
        for item in edits:
            if removing:
                owned.pop(item['key'])
            else:
                owned[item['key']] = item
        state['pending'] = None
        save(path, state)
    missing = {v['locale'] for k, v in owned.items() if k not in seen and v['locale'] in targets}
    if missing:
        if repair_missing:
            for key in sorted(k for k, v in owned.items() if k not in seen and v['locale'] in targets):
                print('no live match:', key)
        print('tracked commands/options missing; history retained:', sorted(missing))
        problems += 1
    if after_hermes:
        state['last_repair'] = marker
    if removing:
        state['installed'] = sorted(installed - (targets - missing))
    if not dry:
        save(path, state)
    print('commands:', modified, 'fields:', count, 'warnings:', problems)
    return modified, count, problems
