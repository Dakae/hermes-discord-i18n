"""Extract only command paths and descriptions from a local Discord backup."""
import json
import sys
from pathlib import Path


def extract(rows):
    if isinstance(rows, dict):
        rows = rows.get('commands', list(rows.values()))
    if not isinstance(rows, list) or not all(isinstance(x, dict) and 'name' in x for x in rows):
        raise SystemExit('Unsupported backup format; do not send the original file.')
    packs = {lang: {'locale': lang, 'language': label, 'commands': {}}
             for lang, label in [('en', 'English'), ('ko', '한국어')]}

    def visit(command, item, path=''):
        values = {'en': item.get('description'),
                  'ko': (item.get('description_localizations') or {}).get('ko')}
        for lang, text in values.items():
            if not isinstance(text, str) or not text.strip():
                continue
            spec = packs[lang]['commands'].setdefault(command, {})
            if path:
                spec.setdefault('options', {})[path] = text
            else:
                spec['description'] = text
        for opt in item.get('options') or []:
            visit(command, opt, path + '/' + opt['name'] if path else opt['name'])

    for row in rows:
        if row.get('type', 1) == 1 and not row.get('guild_id') and row['name'] != 'qwen':
            if row['name'] in packs['en']['commands']:
                raise SystemExit('Duplicate command')
            visit(row['name'], row)
    return packs


if __name__ == '__main__':
    packs = extract(json.loads(Path(sys.argv[1]).read_text(encoding='utf8')))
    for lang, pack in packs.items():
        commands = pack['commands']
        print(lang, 'commands:', len(commands), 'fields:', sum(
            ('description' in spec) + len(spec.get('options', {})) for spec in commands.values()))
    if not packs['en']['commands']:
        raise SystemExit('No source descriptions')
    with Path('preview-source.json').open('x', encoding='utf8') as out:
        json.dump(packs, out, ensure_ascii=False, indent=2)
