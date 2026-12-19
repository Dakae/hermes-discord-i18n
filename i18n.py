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
        values = list(options.items())
        require(all(all(part.strip() for part in key.split('/')) for key in options), label)
        if 'description' in spec:
            values.append(('', spec['description']))
        elif code == 'en':
            raise ValueError(f'{label}: missing source')
        for key, text in values:
            path = name + ('/' + key if key else '')
            require(isinstance(text, str) and text.strip() and len(text) <= 100,
                    f'{code}: /{path}: expected 1–100 characters')
            paths.add(path)
    return paths


def load(folder):
    packs = {p.stem: read(p) for p in sorted(folder.glob('*.json'))}
    require('en' in packs, 'missing en.json')
    source = fields(packs['en'], 'en')
    for code, pack in packs.items():
        unknown = fields(pack, code) - source
        require(not unknown, f'{code}: unknown paths: {sorted(unknown)}')
    return packs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--locales', type=Path, default=ROOT/'locales')
    sub = parser.add_subparsers(dest='action', required=True)
    sub.add_parser('list')
    for action in ('check', 'preview'):
        cmd = sub.add_parser(action)
        cmd.add_argument('--input', type=Path, default=ROOT/'examples/commands.json')
        if action == 'preview':
            cmd.add_argument('codes', nargs='+')
            cmd.add_argument('--output', type=Path, help='new JSON file; never overwritten')
    args = parser.parse_args()
    try:
        packs = load(args.locales)
        template = packs.pop('en')
        source = fields(template, 'en')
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
        before = read(args.input)
        require(isinstance(before, list) and all(isinstance(c, dict) and isinstance(c.get('name'), str) for c in before), 'expected command array')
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
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
