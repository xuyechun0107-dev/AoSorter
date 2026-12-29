import unittest
from core import layout, inventory, materialize
from main import presentation
import scenes


class Pairs(unittest.TestCase):
    def setUp(self):
        def icon(i):
            return dict(bundleIdentifier=f'org.test.{i}',displayName=str(i))
        self.state=[[],[icon('home')],[icon(i) for i in range(17)]]
        self.desc=presentation(self.state)[0]
        self.keys=layout(self.state)[2]
        for k,c in zip(self.keys,['游戏']*7+['开发']*5+['社交']*4+['购物']):
            self.desc[k]['sceneCat']=c

    def plan(self,stars,packing='pairs',**kw):
        opts=dict(keep=True,folders=0,count=1,pins=[],fav=stars,freq={},cats={},scenes=[],packing=packing)
        r=scenes.build(self.state,self.desc,opts|kw)
        out=materialize(self.state,dict(style='scenes',**r))
        self.assertEqual(inventory(out),inventory(self.state))
        self.assertEqual(r['packing'],packing)
        return r['pages'][2]

    def test_no_marks_and_odd_category(self):
        row=self.plan([])
        self.assertEqual(len(row),7)
        for i in (0,2,4):
            self.assertEqual(row[i]['directCount'],1)
            self.assertTrue(all(self.desc[k]['sceneCat']==self.desc[row[i+1]]['sceneCat'] for k in row[i]['members']))
        self.assertEqual(row[-1],self.keys[-1])

    def test_multiple_marks_and_sort(self):
        a,b,c=self.keys[:3]
        for order,pick in [('low',a),('high',c)]:
            row=self.plan([a,b,c],freq={a:1,b:2,c:3},favoriteOrder=order)
            self.assertEqual(row[1],pick)
            self.assertEqual(set(row[0]['members']),set(self.keys[:7])-{pick})
        self.assertEqual(len(self.plan(self.keys)),7)

    def test_mixed(self):
        keys=self.keys
        row=self.plan(keys[:4]+keys[7:9]+keys[12:13],'mixed',target=2)
        self.assertEqual([row[i]['directCount'] for i in [0,4,6]],[3,1,1])
        self.assertTrue(set(row[1:4])<=set(keys[:4]))
        self.assertEqual({row[5],row[7]}&{keys[12]},{keys[12]})
        self.assertEqual(self.plan(keys[12:15],'mixed')[0]['directCount'],1)
