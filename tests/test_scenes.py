import unittest
from copy import deepcopy
from main import demo,presentation
from core import inventory,materialize
from scenes import build

def arrange(state,**changes):
    options=dict(keep=False,folders=3,count=20,pins=[],fav=[],freq={},cats={},scenes=[])
    r=build(state,presentation(state)[0],options|changes)
    return dict(style='scenes',**r)

class Scenes(unittest.TestCase):
    def test_pins_and_rows(self):
        state=demo()
        r=arrange(state,pins=['2-1'],scenes=[dict(name='专用',keys=['1-0'])])
        self.assertEqual(r['pages'][1][-1],'2-1')
        self.assertEqual(r['pages'][-1],['1-0'])
        self.assertEqual(len([m for m in r['pages'][1] if isinstance(m,dict)]),3)
        for j,label in enumerate(r['names']):
            if label=='分类直达':
                line=r['pages'][j][:4]
                self.assertIsInstance(line[0],dict)
                self.assertEqual(len(line),4)
                self.assertTrue(all(isinstance(k,str) for k in line[1:]))
        self.assertIn('分类直达',r['names'])
        self.assertEqual(inventory(materialize(state,r)),inventory(state))

    def test_nested_and_fixed(self):
        s=demo()
        s[1][:2]=[dict(iconType='custom',gridSize='medium')]
        s[2][:10]=[dict(listType='folder',iconLists=[s[2][:8],s[2][8:10]])]
        r=arrange(s,scenes=[dict(name='专用',keys=['2-0:9'])])
        self.assertEqual(materialize(s,r)[-1],s[2][0]['iconLists'][1][-1:])
        self.assertEqual(r['pages'][1][0],'1-0')
        for pos in [(1,0),(0,0),(-1,0)]:
            copy=deepcopy(r)
            copy['pages'][pos[0]][pos[1]]='2-0:8'
            with self.assertRaises(ValueError):materialize(s,copy)

    def test_keep_and_capacity(self):
        s=demo()
        r=arrange(s,keep=True,scenes=[dict(name='专用',keys=['1-2','2-1'])])
        self.assertEqual(materialize(s,r)[1],s[1])
        r['pages'][1].reverse()
        with self.assertRaises(ValueError):materialize(s,r)
        r=arrange(s)
        r['pages'][1].extend(r['pages'].pop(2))
        with self.assertRaises(ValueError):materialize(s,r)

    def test_compact(self):
        s=demo()
        r=arrange(s,keep=True,target=2)
        self.assertEqual(len(r['pages']),3)
        self.assertEqual(materialize(s,r)[1],s[1])
        r=arrange(s,keep=True,target=2,scenes=[dict(name='测试',keys=['2-2'])])
        self.assertEqual(r['pages'][-1],['2-2'])
        self.assertEqual(r['dedicated'],1)
        self.assertEqual(inventory(materialize(s,r)),inventory(s))

    def test_anchored_floor(self):
        s=demo()
        s[3][13:17]=[dict(iconType='custom',gridSize='small',elements=[])]
        r=arrange(s,target=2)
        self.assertEqual(r['anchor'],3)
        self.assertEqual(materialize(s,r)[3][13],s[3][13])

    def test_one_screen(self):
        s=demo()[:2]
        s.append(s[1][8:])
        del s[1][8:]
        r=arrange(s,count=4,target=1)
        self.assertEqual(len(r['pages']),2)
        self.assertEqual(inventory(materialize(s,r)),inventory(s))

    def test_independent_icons_in_folders_and_across_screens(self):
        normal=dict(bundleIdentifier='com.apple.Translate',displayIdentifier='com.apple.Translate')
        extra=normal|dict(displayIdentifier='separate',iconType='app',iconLists=[])
        calc=dict(bundleIdentifier='com.apple.calculator',displayIdentifier='other',iconType='app',iconLists=[])
        s=[[],[normal],[calc],[extra]]
        folder=dict(name='学习翻译',members=['1-0','3-0'])
        plan=dict(style='scenes',keep=False,pages=[[],['2-0'],[folder]])
        result=materialize(s,plan)
        self.assertEqual(result[1],[calc])
        self.assertEqual(result[2][0]['iconLists'],[[normal,extra]])
        self.assertEqual(inventory(s),inventory(result))
        self.assertEqual(materialize(result,dict(style='scenes',keep=False,
                         pages=[[],['2-0:0'],['1-0'],['2-0:1']])),s)
        with self.assertRaises(ValueError):materialize(s,plan|dict(keep=True))
        folder['members']=['1-0','1-0']
        with self.assertRaises(ValueError):materialize(s,plan)

    def test_preview_dock_is_reserved(self):
        s=demo()
        dock=['1-0','2-0','0-2','0-3']
        r=arrange(s,dock=dock,pins=['0-0'],fav=['0-1'],keep=True)
        self.assertEqual(r['pages'][0],dock)
        self.assertIn('0-0',r['pages'][1])
        self.assertTrue(any('0-1' in row for row in r['pages'][2:]))
        self.assertEqual(inventory(materialize(s,r)),inventory(s))
        with self.assertRaises(ValueError):arrange(s,dock=['0-0','0-0'])
