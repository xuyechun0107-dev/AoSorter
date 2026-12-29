"""One local catalog for the desktop UI, native prompts and folder planner."""
import json
from pathlib import Path

LANGS=('zh','en','zh-Hant','fr','ru','es','pt','ko','ja')
CATALOG={}
for path in sorted((Path(__file__).parent/'ui'/'locales').glob('*.json')):
    CATALOG.update(json.loads(path.read_text(encoding='utf8')))

def tr(lang,key,*args):
    label=key
    if lang in LANGS[1:] and key in CATALOG:
        label=CATALOG[key][LANGS.index(lang)-1]
    return label.format(*args) if args else label
