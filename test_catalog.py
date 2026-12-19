import unittest
from i18n import ROOT, fields, load, read
from merge import merge


class CatalogTest(unittest.TestCase):
    def test_full_korean_roundtrip(self):
        packs = load(ROOT / 'locales')
        en, ko = packs['en'], packs['ko']
        paths = fields(en, 'en')
        self.assertEqual(paths, fields(ko, 'ko'))
        rows = []
        for name, spec in en['commands'].items():
            row = {'name': name, 'description': spec['description']}
            rows.append(row)
            for path, text in spec.get('options', {}).items():
                node = row
                for key in path.split('/'):
                    options = node.setdefault('options', [])
                    child = next((o for o in options if o['name'] == key), None)
                    if child is None:
                        child = {'name': key}
                        options.insert(0, child)
                    node = child
                node['description'] = text
        merged, changes, warnings = merge(rows, en, [ko])
        self.assertFalse(warnings)
        self.assertEqual(len(changes), len(paths))
        self.assertEqual(merge(merged, en, [ko]), (merged, [], []))

    def test_registered_model(self):
        packs = load(ROOT / 'locales')
        rows = read(ROOT / 'examples/commands.json')
        out, _, warnings = merge(rows, packs['en'], [packs['ko']])
        self.assertFalse(warnings)
        model = next(row for row in out if row['name'] == 'model')
        self.assertEqual(model['description'], 'Show or change the model')
        self.assertEqual(model['description_localizations']['ko'], '현재 AI 모델 확인 또는 변경')
        self.assertEqual(model['description_localizations']['fr'], rows[0]['description_localizations']['fr'])
        self.assertEqual(out[-1], rows[-1])
