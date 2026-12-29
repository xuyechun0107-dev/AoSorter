import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import device
import frequency
import main
from i18n import LANGS, tr


class Branding(unittest.TestCase):
    def test_new_and_existing_stores(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            self.assertEqual(device.support_directory(base), base/'AoSorter')
            old = base/'IconGarden'
            old.mkdir()
            (old/'Backups').mkdir()
            (old/'Settings.sqlite3').touch()
            self.assertEqual(device.support_directory(base), old)
            self.assertFalse((base/'AoSorter').exists())
            (base/'AoSorter').mkdir()
            self.assertEqual(device.support_directory(base), base/'AoSorter')
            self.assertTrue((old/'Settings.sqlite3').exists())

    def test_display_name_and_permission_errors(self):
        doc = main.html()
        self.assertIn('<title>AoSorter</title>', doc)
        self.assertIn('</svg>AoSorter', doc)
        self.assertNotRegex(doc, r'(?i)icon ?garden|[栖棲]屏')
        with patch.object(frequency, 'read_activity', side_effect=PermissionError()):
            with self.assertRaises(ValueError) as failure:
                frequency.estimate('demo', set())
        key = str(failure.exception)
        for lang in LANGS:
            message = tr(lang, key)
            self.assertIn('AoSorter', message)
            if lang != 'zh':
                self.assertNotEqual(message, key)
