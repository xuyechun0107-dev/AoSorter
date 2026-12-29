"""Per-device choices. Snapshot slot keys never persist across reads."""
from contextlib import closing
import sqlite3, json
from i18n import LANGS
from classify import identity, CATEGORIES, custom_category
from core import identity_key
from scenes import pool_for, COMPACT, COLOR_BANDS

OPTIONS = dict(mode=range(4),firstColor=("auto",*(name for _,name in COLOR_BANDS)),colorPacking=("none","colors"),packing=('rows','pairs','mixed','folders','none'),home=('auto','keep'),
               tops=range(4),limit=range(1,101),target=range(16),categoryMode=('compact','detailed'),
               favoriteOrder=('high','low','az','za','group'),
               newPage=(*CATEGORIES,*COMPACT.values(),'VPN','自定义'))

def identities(state):
    result={}
    seen={}
    for k,x in pool_for(state,False,include_dock=True)[0].items():
        bid=identity_key(x)
        display=x.get('displayIdentifier') or bid
        base=identity(bid+'\0'+display)
        index=seen.get(base,0)
        result[k]=base+str(index)
        seen[base]=index+1
    return result

def translate(raw,lookup):
    output={k:raw[k] for k,allowed in OPTIONS.items() if raw.get(k) in allowed}
    custom=list(dict.fromkeys(c for c in raw.get('customCategories',[]) if custom_category(c)))
    if custom:
        output['customCategories']=custom
        if raw.get('newPage') in custom:output['newPage']=raw['newPage']
    used=set()
    def mapped(keys,claimed):
        result=[]
        for key in keys:
            if key in lookup and key not in claimed:
                claimed.add(key)
                result.append(lookup[key])
        return result
    assigned=set()
    for rule in raw.get('folderRules',[]):
        if not isinstance(rule,dict) or rule.get('layout') not in ('row','plain','row1','row2','row3','row4','row5'):continue
        name=rule.get('name')
        if not isinstance(name,str) or not 1<=len(name.strip())<=32:continue
        keys=mapped(rule.get('keys',[]),assigned)
        if len(keys)>=2:
            saved=dict(layout=rule['layout'],name=name,keys=keys)
            direct=[k for k in mapped(rule.get('direct',[]),set()) if k in keys][:5]
            if direct:saved['direct']=direct
            output.setdefault('folderRules',[]).append(saved)
    output['pins']=mapped(raw.get('pins',[]),used)
    # Stars affect ranking, so a starred app can also belong to a page.
    output['fav']=mapped(raw.get('fav',[]),used.copy())
    output['scenes']=[]
    for scene in raw.get('scenes',[]):
        name=scene.get('name')
        if not isinstance(name,str) or not 0<len(name)<=8:continue
        page=dict(name=name,keys=mapped(scene['keys'],used))
        if scene.get('custom'):page['custom']=True
        if 'excluded' in scene:page['excluded']=mapped(scene['excluded'],set())
        output['scenes'].append(page)
    return output

class Settings:
    def __init__(self,path):
        self.path=path

    # Keep consent separate from layout preferences. A normal save/restore
    # cannot opt a phone in, and an explicit refusal differs from no decision.
    def store_auto(self,device):
        if not device or not self.path.exists():return None
        with closing(sqlite3.connect(self.path,timeout=1)) as db:
            if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='store_consent'").fetchone():
                return None
            row=db.execute('SELECT enabled FROM store_consent WHERE device=?',(device,)).fetchone()
        return row[0]==1 if row else None

    def set_store_auto(self,device,enabled):
        if not device or type(enabled) is not bool:raise ValueError('自动补全设置未保存，请重试')
        self.path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
        with closing(sqlite3.connect(self.path,timeout=1)) as db,db:
            db.execute('CREATE TABLE IF NOT EXISTS store_consent(device TEXT PRIMARY KEY,enabled INTEGER NOT NULL CHECK(enabled IN (0,1)))')
            db.execute('INSERT OR REPLACE INTO store_consent VALUES(?,?)',(device,int(enabled)))

    def language(self):
        if not self.path.exists():return 'zh'
        with closing(sqlite3.connect(self.path)) as db:
            if not db.execute("SELECT 1 FROM sqlite_master WHERE name='preferences'").fetchone():return 'zh'
            row=db.execute("SELECT value FROM preferences WHERE key='language'").fetchone()
        return row[0] if row and row[0] in LANGS else 'zh'

    def set_language(self,lang):
        if lang not in LANGS:raise ValueError('Invalid language')
        self.path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute('CREATE TABLE IF NOT EXISTS preferences(key TEXT PRIMARY KEY,value TEXT)')
            db.execute("INSERT OR REPLACE INTO preferences VALUES('language',?)",(lang,))

    def read(self,device,state):
        if not device or not self.path.exists():return {}
        with closing(sqlite3.connect(self.path)) as db:
            if not db.execute("SELECT 1 FROM sqlite_master WHERE name='settings'").fetchone():return {}
            row=db.execute('SELECT value FROM settings WHERE device=?',(device,)).fetchone()
        if not row:return {}
        return translate(json.loads(row[0]),{v:k for k,v in identities(state).items()})

    def save(self,device,state,raw):
        lookup=identities(state)
        data=translate(raw,lookup)
        self.path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute('CREATE TABLE IF NOT EXISTS settings(device TEXT PRIMARY KEY,value TEXT)')
            row=db.execute('SELECT value FROM settings WHERE device=?',(device,)).fetchone()
            if row:
                # A temporary absence from the Home Screen must not erase a mark.
                old=json.loads(row[0])
                present=set(lookup.values())
                for key in ('fav','pins'):
                    data[key].extend(k for k in old[key] if k not in present)
                previous={(s['name'],bool(s.get('custom'))):s for s in old['scenes']}
                for s in data['scenes']:
                    prev=previous.get((s['name'],bool(s.get('custom'))),{})
                    for field in ('keys','excluded'):
                        if field in s:
                            s[field].extend(k for k in prev.get(field,[]) if k not in present)
            db.execute('INSERT OR REPLACE INTO settings VALUES(?,?)',(device,json.dumps(data)))
