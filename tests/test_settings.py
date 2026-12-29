import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from main import demo
from settings import Settings
from core import layout,materialize

class Remember(unittest.TestCase):
    def test_reload(self):
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/'test.sqlite3'
            state=demo()
            prefs=dict(pins=['1-0'],fav=['2-1'],mode=1,packing='folders',home='auto',
                       target=3,tops=1,limit=10,newPage='开发',favoriteOrder='za',
                       scenes=[dict(name='测试',keys=['1-2'])])
            Settings(path).save('one',state,prefs)
            store=Settings(path)
            self.assertEqual(store.read('two',state),{})
            self.assertEqual(store.read('one',state),prefs)
            app=state[1].pop(0)
            visible=store.read('one',state)
            self.assertEqual(visible['pins'],[])
            visible['fav']=[]
            store.save('one',state,visible)
            state[1][:2]=[dict(listType='folder',iconLists=[[state[1][0],app,state[1][1]]])]
            restored=store.read('one',state)
            self.assertEqual(restored['pins'],['1-0:1'])
            self.assertEqual(restored['fav'],[])
            self.assertEqual(restored['scenes'][0]['keys'],['1-0:2'])

    def test_folder_validation(self):
        state=demo()
        state[1][:10]=[dict(listType='folder',displayName='测试',extra=1,
                            iconLists=[state[1][:9],state[1][9:10]])]
        plan=dict(style='scenes',pages=layout(state))
        self.assertEqual(materialize(state,plan),state)
        keys=['1-0:'+str(i) for i in reversed(range(10))]
        plan['pages'][1][0]=dict(origin='1-0',members=keys)
        edited=materialize(state,plan)[1][0]
        self.assertEqual(edited['extra'],1)
        self.assertEqual(list(map(len,edited['iconLists'])),[9,1])
        keys[0]=keys[1]
        with self.assertRaises(ValueError):materialize(state,plan)

    def test_marks_follow_dock_apps_after_write(self):
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/'preferences.sqlite3'
            state=demo()
            prefs=dict(pins=['0-1'],fav=['0-0'],scenes=[])
            Settings(path).save('phone',state,prefs)
            self.assertEqual(Settings(path).read('phone',state),prefs)
            state[1][:0]=state[0][:2]
            del state[0][:2]
            self.assertEqual(Settings(path).read('phone',state),
                             dict(pins=['1-1'],fav=['1-0'],scenes=[]))
