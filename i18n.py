"""Offline Discord description localization preview."""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CODES = set('id da de en-GB en-US es-ES es-419 fr hr it lt hu nl no pl pt-BR ro fi sv-SE vi tr cs el bg ru uk hi th zh-CN ja zh-TW ko'.split())


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f'duplicate key: {key}')
        result[key] = value
    return result


def read(path):
    try:
        return json.loads(path.read_text(encoding='utf8'), object_pairs_hook=unique)
    except ValueError as exc:
        raise ValueError(f'{path.name}: {exc}') from exc


def require(condition, message):
    if not condition:
        raise ValueError(message)


def fields(pack, code):
    require(code == 'en' or code in CODES, f'unsupported locale: {code}')
    require(isinstance(pack, dict) and set(pack) == {'locale','language','commands'}
            and pack['locale'] == code and isinstance(pack['language'], str)
            and pack['language'].strip() and isinstance(pack['commands'], dict), f'{code}: invalid pack')
    paths = set()
    for name, spec in pack['commands'].items():
        label = f'{code}: /{name}'
        require(name.strip() and '/' not in name and isinstance(spec, dict)
                and set(spec) <= {'description','options'}, label)
        options = spec.get('options', {})
        require(isinstance(options, dict), label)
        values = []

        def collect(items, prefix):
            for key, value in items.items():
                require(isinstance(key, str) and all(part.strip() for part in key.split('/')), label)
                path = prefix + '/' + key
                if isinstance(value, str):
                    values.append((path, value))
                elif isinstance(value, dict):
                    require(set(value) <= {'description','options'}, f'{code}: /{path}')
                    if 'description' in value:
                        values.append((path, value['description']))
                    if 'options' in value:
                        require(isinstance(value['options'], dict), f'{code}: /{path}')
                        if not value['options'] and 'description' not in value:
                            raise ValueError(f'{code}: /{path}: expected 1–100 characters')
                        collect(value['options'], path)
                    elif not value:
                        raise ValueError(f'{code}: /{path}: expected 1–100 characters')
                else:
                    raise ValueError(f'{code}: /{path}: expected 1–100 characters')

        collect(options, name)
        if 'description' in spec:
            values.append((name, spec['description']))
        elif code == 'en':
            raise ValueError(f'{label}: missing source')
        for path, text in values:
            require(isinstance(text, str) and text.strip() and len(text) <= 100,
                    f'{code}: /{path}: expected 1–100 characters')
            paths.add(path)
    return paths


def read_commands(path):
    data = read(path)
    require(isinstance(data, list) and all(isinstance(c, dict) and isinstance(c.get('name'), str) for c in data), 'expected command array')
    return data


def status(commands, template, pack):
    """Count eligible registered fields by localization status for one pack."""
    from merge import merge, _build_template_map, _flatten_pack_options, _collect_options
    _, changes, warnings = merge(commands, template, [pack])
    template_map = _build_template_map(template)
    pack_commands = pack.get('commands') if isinstance(pack, dict) else {}
    if not isinstance(pack_commands, dict):
        pack_commands = {}
    eligible = untranslated = 0
    for command in commands if isinstance(commands, list) else []:
        if not isinstance(command, dict):
            continue
        if command.get('type', 1) != 1 or command.get('guild_id') is not None:
            continue
        name = command.get('name')
        if not isinstance(name, str):
            continue
        template_fields = template_map.get(name)
        if not isinstance(template_fields, dict):
            continue
        entry = pack_commands.get(name)
        pack_fields = {}
        if isinstance(entry, dict):
            description = entry.get('description')
            if isinstance(description, str):
                pack_fields[()] = description
            pack_fields.update(_flatten_pack_options(entry.get('options'), ()))
        if () in template_fields:
            eligible += 1
            if () not in pack_fields:
                untranslated += 1
        for path in _collect_options(command.get('options')):
            if path in template_fields:
                eligible += 1
                if path not in pack_fields:
                    untranslated += 1
    pending = len(changes)
    drift = sum(' source drift:' in warning for warning in warnings)
    conflicts = sum(' conflict:' in warning for warning in warnings)
    return {
        'eligible': eligible,
        'matching': eligible - pending - untranslated - conflicts - drift,
        'pending': pending,
        'untranslated': untranslated,
        'conflicts': conflicts,
        'drift': drift,
    }


def load(folder):
    packs = {p.stem: read(p) for p in sorted(folder.glob('*.json'))}
    require('en' in packs, 'missing en.json')
    source = fields(packs['en'], 'en')
    for code, pack in packs.items():
        unknown = fields(pack, code) - source
        require(not unknown, f'{code}: unknown paths: {sorted(unknown)}')
    return packs


def main():
    import os
    parser = argparse.ArgumentParser(description='Hermes Discord localization')
    parser.add_argument('--hermes-home', type=Path, default=Path(os.getenv('HERMES_HOME') or Path.home()/'.hermes'))
    parser.add_argument('--locales', type=Path, default=ROOT/'locales')
    sub = parser.add_subparsers(dest='action', required=True)
    sub.add_parser('list')
    for action in ('install', 'sync', 'remove', 'uninstall'):
        op = sub.add_parser(action)
        if action in ('install', 'remove'):
            op.add_argument('code')
        op.add_argument('--dry-run', action='store_true')
        op.add_argument('--app-id')
        if action == 'sync':
            op.add_argument('--repair-missing', action='store_true',
                            help='only restore missing previously installed translations')
            op.add_argument('--after-hermes', action='store_true',
                            help='defer until Hermes safe registration has succeeded')
    cmd = sub.add_parser('status')
    cmd.add_argument('code')
    source_mode = cmd.add_mutually_exclusive_group()
    source_mode.add_argument('--input', type=Path, default=ROOT/'examples/commands.json')
    source_mode.add_argument('--live', action='store_true')
    for action in ('check', 'preview'):
        cmd = sub.add_parser(action)
        cmd.add_argument('--input', type=Path, default=ROOT/'examples/commands.json')
        if action == 'preview':
            cmd.add_argument('codes', nargs='+')
            cmd.add_argument('--output', type=Path, help='new JSON file; never overwritten')
    args = parser.parse_args()
    try:
        if hasattr(args, 'dry_run'):
            if not args.dry_run and not args.app_id:
                parser.error('use --dry-run or confirm target with --app-id ID')
            from live import run, token
            from discord_api import DiscordAPI
            packs = {} if args.action in ('remove', 'uninstall') else load(args.locales)
            home = args.hermes_home.expanduser()
            client = DiscordAPI(token(home))
            _, _, problems = run(client, home, args.action, getattr(args, 'code', None),
                                 packs, args.dry_run, args.app_id,
                                 repair_missing=getattr(args, 'repair_missing', False),
                                 after_hermes=getattr(args, 'after_hermes', False))
            if problems:
                raise SystemExit(1)
            return
        packs = load(args.locales)
        template = packs.pop('en')
        source = fields(template, 'en')
        if args.action == 'status':
            require(args.code in packs, f'unknown translation pack: {args.code}')
            if args.live:
                from live import token
                from discord_api import DiscordAPI
                client = DiscordAPI(token(args.hermes_home.expanduser()))
                app = client.application()
                print('application:', app.get('name', ''), app['id'])
                rows = client.commands(str(app['id']))
            else:
                rows = read_commands(args.input)
            counts = status(rows, template, packs[args.code])
            print(args.code, packs[args.code]['language'])
            for key in ('eligible', 'matching', 'pending', 'untranslated', 'conflicts', 'drift'):
                print(f'{key}: {counts[key]}')
            return
        if args.action != 'preview':
            for code, pack in packs.items():
                present = fields(pack, code)
                print(code, pack['language'], f'{len(present)}/{len(source)}')
                if args.action == 'check':
                    for path in sorted(source - present):
                        print(f'{code}: missing /{path}')
            if args.action == 'list':
                return
        from merge import merge
        selected = list(dict.fromkeys(getattr(args, 'codes', packs)))
        require(set(selected) <= packs.keys(), 'unknown translation pack')
        before = read_commands(args.input)
        after, changes, warnings = merge(before, template, [packs[c] for c in selected])
        for warning in warnings:
            print('warning:', warning)
        if args.action == 'preview':
            for change in changes:
                print(change)
            print('commands:', sum(a != b for a,b in zip(before, after)), 'fields:', len(changes))
            if args.output:
                data = json.dumps(after, ensure_ascii=False, indent=2, allow_nan=False) + '\n'
                with args.output.open('x', encoding='utf8') as out:
                    out.write(data)
    except (OSError, RuntimeError, ValueError, KeyError, TypeError, AttributeError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
