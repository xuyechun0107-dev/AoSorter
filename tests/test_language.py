from html.parser import HTMLParser
import json, re, tempfile, unittest
from pathlib import Path
from unittest.mock import patch

import classify, device, main, scenes, settings
from i18n import LANGS, CATALOG, tr

class Template(HTMLParser):
    def __init__(self):
        super().__init__()
        self.labels=set()
    def handle_data(self,d):
        if re.search('[一-龥]',d):self.labels.add(d.strip())
    def handle_starttag(self,tag,attrs):
        for attr,value in attrs:
            if attr in ('title','placeholder','aria-label'):self.handle_data(value)

class Languages(unittest.TestCase):
    def test_catalog(self):
        expected=set()
        for path in (main.ROOT/'ui/locales').glob('*.json'):
            keys=json.loads(path.read_text(encoding='utf8'))
            self.assertFalse(expected.intersection(keys))
            expected.update(keys)
        slots=lambda text:sorted(re.findall(r'\{\d+\}',text))
        self.assertEqual(len(LANGS),9)
        for key,values in CATALOG.items():
            self.assertEqual(len(values),8,key)
            for i,value in enumerate(values):
                self.assertTrue(value.strip(),key)
                self.assertEqual(slots(key),slots(value),(key,i))
        source=(main.ROOT/'ui/index.html').read_text(encoding='utf8')
        self.assertNotIn('folderLanguage',source)
        parser=Template()
        parser.feed(source)
        self.assertFalse(parser.labels-expected-{'简体中文','繁體中文','日本語'})
        for path in (main.ROOT/'ui').glob('*.js'):
            for key in re.findall(r"\bt\('([^']+)'",path.read_text(encoding='utf8')):
                if re.search('[一-龥]',key):self.assertIn(key,expected)

    def test_restart_without_device(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(device,'HOME',Path(tmp)/'Backups'):
            api=main.API()
            self.assertEqual(api._language,'zh')
            for lang in LANGS:
                self.assertTrue(api.set_language(lang)['ok'])
                api=main.API()
                self.assertEqual(api._language,lang)
                self.assertEqual(api._settings.read('new',main.demo()),{})
            api._settings.save('old',main.demo(),dict(folderLanguage='en',target=2))
            self.assertNotIn('folderLanguage',api._settings.read('old',main.demo()))
            self.assertFalse(api.set_language('invalid')['ok'])
            self.assertEqual(main.API()._language,'ja')
            self.assertEqual(api._settings.read('old',main.demo())['target'],2)
    def test_groups_and_slots(self):
        state=main.demo()
        baseline=None
        for lang in LANGS:
            for category in classify.CATEGORIES:
                if category!='其他':
                    label=tr(lang,category)
                    self.assertEqual(classify.LOCALIZED_CATEGORIES[classify.norm(label)],category)
            options=dict(language=lang,keep=False,folders=3,count=20,pins=[],fav=[],freq={},cats={},scenes=[])
            plan=scenes.build(state,main.presentation(state)[0],options)
            groups=[x for page in plan['pages'] for x in page if isinstance(x,dict)]
            self.assertTrue(groups)
            self.assertNotIn('autoName',str(main.materialize(state,dict(style='scenes',**plan))))
            for group in groups:
                key=group['autoName']
                self.assertEqual(group.pop('name'),scenes.LABELS.get(key,key) if lang=='zh' else tr(lang,key))
            if baseline is None:baseline=plan
            self.assertEqual(baseline,plan)
