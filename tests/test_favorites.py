import unittest
from core import inventory,materialize,layout
from main import presentation
import scenes

def app(i):
    return dict(bundleIdentifier=f'org.example.{i}',displayName=str(i))

class Favorites(unittest.TestCase):
    def setUp(self):
        self.state=[[],[app('home')],[app(i) for i in range(16)]]
        self.desc=presentation(self.state)[0]
        self.keys=layout(self.state)[2]
        for k in self.keys:self.desc[k]['sceneCat']='游戏'

    def plan(self,stars,**changes):
        opts=dict(keep=True,folders=0,count=1,pins=[],fav=stars,freq={},cats={},scenes=[],packing='rows')
        r=scenes.build(self.state,self.desc,opts|changes)
        out=materialize(self.state,dict(style='scenes',**r))
        self.assertEqual(inventory(out),inventory(self.state))
        return r['pages']

    def test_three_per_page_and_tight_target(self):
        stars=self.keys[:7]
        pages=self.plan(stars,target=2)
        self.assertEqual(len(pages),5)
        for i,p in enumerate(pages[2:]):
            self.assertIsInstance(p[0],dict)
            self.assertEqual([k for k in p if k in stars],stars[i*3:i*3+3])
            self.assertEqual(p[-len(stars[i*3:i*3+3])],stars[i*3])

    def test_two_categories_same_page(self):
        for k in self.keys[8:]:self.desc[k]['sceneCat']='社交'
        pages=self.plan(self.keys[:4]+self.keys[8:12])
        self.assertEqual(pages[2][1:4],self.keys[:3])
        self.assertEqual(pages[2][5:8],self.keys[8:11])
        self.assertEqual(pages[3][3],self.keys[3])
        self.assertEqual(pages[3][-1],self.keys[11])

    def test_folder_then_stars_and_sort(self):
        a,b,c,d=self.keys[:4]
        for k,name in zip((a,b,c,d),('微信','Alipay','豆包','百度')):self.desc[k]['name']=name
        for k in (b,d):self.desc[k]['sceneCat']='办公'
        for order,expected in [('high',[c,b,a,d]),('low',[a,b,c,d]),('az',[b,d,c,a]),('za',[a,c,d,b]),('group',[c,a,b,d])]:
            with self.subTest(order=order):
                page=self.plan([a,b,c,d],packing='folders',favoriteOrder=order,freq={a:1,b:2,c:4})[2]
                self.assertTrue(all(isinstance(x,dict) for x in page[:-4]))
                self.assertEqual(page[-4:],expected)

    def test_pin_and_no_auto_home_for_stars(self):
        a,b,c=self.keys[:3]
        p=self.plan([a,b,c],pins=[a],keep=False,count=3,freq={b:100,c:40})
        self.assertIn(a,p[1])
        self.assertNotIn(b,p[1])
        self.assertEqual(p[2][2:4],[b,c])

    def test_all_starred_without_duplicate_anchors(self):
        pages=self.plan(self.keys)
        self.assertEqual([len(p) for p in pages[2:]],[3,3,3,3,3,1])

    def test_right_aligned_favorites(self):
        a,b,c=self.keys[:3]
        for n in (1,2,3):
            stars=[a,b,c][:n]
            for order,expected in [('high',stars[::-1]),('low',stars)]:
                p=self.plan(stars,favoriteOrder=order,freq={a:1,b:2,c:3})[2]
                self.assertIsInstance(p[0],dict)
                self.assertEqual(p[4-n:4],expected)

    def test_flat_stars(self):
        a,b,c=self.keys[:3]
        self.assertEqual(self.plan([a,b,c],packing='none',freq={b:8,c:2})[2][:3],[b,c,a])
