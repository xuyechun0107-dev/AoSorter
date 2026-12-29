import unittest
from main import demo
from core import layout,materialize
from scenes import ENGLISH
from classify import CATEGORIES

class Names(unittest.TestCase):
    def test_dictionary(self):
        self.assertFalse(set(CATEGORIES)-ENGLISH.keys())
        self.assertEqual(len(set(ENGLISH.values())),len(ENGLISH))
        self.assertTrue(all(v.isascii() and len(v)<=16 for v in ENGLISH.values()))

    def test_rename(self):
        state=demo()
        folder=dict(listType='folder',displayName='测试',iconLists=[state[1][:3],state[1][3:6]],extra=1)
        state[1][:6]=[folder]
        plan=dict(style='scenes',pages=layout(state))
        item=dict(origin='1-0',members=['1-0:'+str(i) for i in range(6)],name='Dev Tools')
        plan['pages'][1][0]=item
        self.assertEqual(materialize(state,plan)[1][0],dict(folder,displayName='Dev Tools'))
        for name in ['  ','x'*33,'a\nb']:
            item['name']=name
            with self.assertRaises(ValueError):materialize(state,plan)
