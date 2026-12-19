import json
import tempfile
import unittest
from pathlib import Path
from i18n import ROOT, load


class PackTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=ROOT)
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        (self.folder/'en.json').write_bytes((ROOT/'locales/en.json').read_bytes())
        self.path = self.folder/'fr.json'

    def put(self, text):
        self.path.write_text(json.dumps({'locale':'fr', 'language':'Français', 'commands':{'new':{'description':text}}}))

    def test_discovery(self):
        self.put('Nouvelle conversation')
        self.assertIn('fr', load(self.folder))

    def test_invalid_descriptions(self):
        for value in [' ', '', None, 'x'*101, 1]:
            self.put(value)
            with self.assertRaises(ValueError):
                load(self.folder)

    def test_parse(self):
        for data, reason in [('{', 'fr.json'), ('{"x":{"a":1,"a":2}}','duplicate key')]:
            self.path.write_text(data)
            with self.assertRaisesRegex(ValueError, reason):
                load(self.folder)

    def test_bad_code(self):
        self.put('Test')
        self.path.rename(self.folder/'xx.json')
        with self.assertRaisesRegex(ValueError, 'unsupported locale'):
            load(self.folder)
