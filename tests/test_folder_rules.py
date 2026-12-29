import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from settings import Settings
from core import inventory,materialize
from test_tablet import icon,sample
from test_scenes import arrange

class FolderRules(unittest.TestCase):
    def setUp(self):
        self.state=[[icon(100)],[icon(99)],[icon(i) for i in range(14)]]
        self.rules=[dict(name='同名',layout=mode,keys=[f'2-{j}' for j in range(i,i+7)]) for i,mode in [(0,'row'),(7,'plain')]]
    def result(self,state,**kw):
        r=arrange(state,**(dict(keep=True,folderRules=self.rules,packing='rows',target=2)|kw))
        self.assertEqual(inventory(materialize(state,r)),inventory(state))
        return r['pages']
    def test_phone(self):
        for cat in ('compact','detailed'):
            row=self.result(self.state,categoryMode=cat,fav=['2-6','2-5','2-7'],favoriteOrder='low',freq={'2-6':8,'2-5':1})[2]
            self.assertEqual(row[0]['directCount'],3)
            self.assertEqual(row[1:3],['2-5','2-6'])
            self.assertEqual(row[4]['members'],self.rules[1]['keys'])
            self.assertNotIn('directCount',row[4])
    def test_tablet(self):
        tablet=sample()
        tablet[:]=self.state
        for land,n in ((False,4),(True,5)):
            row=self.result(tablet,landscape=land)[2]
            self.assertEqual(row[0]['directCount'],n)
            self.assertEqual(len(row[0]['members']),7-n)
            self.assertEqual(row[n+1]['folderRule'],'plain')
    def test_inactive(self):
        self.assertEqual(self.result(self.state,packing='none'),self.result(self.state,packing='none',folderRules=[]))
        self.assertEqual(self.result(self.state,locks=[dict(index=2,row=[f'2-{i}' for i in range(14)])])[2],[f'2-{i}' for i in range(14)])
    def test_persist(self):
        with TemporaryDirectory() as tmp:
            db=Settings(Path(tmp)/'db')
            db.save('one',self.state,dict(folderRules=self.rules))
            self.state[2].reverse()
            self.assertEqual(db.read('one',self.state)['folderRules'][0]['keys'][0],'2-13')
            self.assertNotIn('folderRules',db.read('two',self.state))

    def grouped(self,counts,pad=True,land=False,widget=False):
        state=sample() if pad else []
        icons=[dict(iconType='custom',gridSize='extraLarge')] if widget else []
        state[:]=[[icon(999)],[icon(998)],icons]
        rules=[]
        for n in counts:
            start=len(icons)
            icons.extend(icon(i) for i in range(start,start+n+2))
            rules.append(dict(name='夹',layout=f'row{n}' if n else 'plain',
                              keys=[f'2-{j}' for j in range(start,len(icons))]))
        rows=self.result(state,packing='pairs',landscape=land,folderRules=rules)
        return [(j,item.get('directCount',0)) for row in rows[2:] for j,item in enumerate(row) if isinstance(item,dict)]

    def test_aligned(self):
        self.assertEqual(self.grouped([3,1,0,1,1,1],False),[(0,1),(2,1),(4,1),(6,1),(8,3),(12,0)])
        self.assertEqual(self.grouped([1,2,2,1,4]),[(0,4),(5,1),(7,2),(10,1),(12,2)])
        self.assertEqual(self.grouped([2,3,1,2,3,1],land=True),[(0,3),(4,1),(6,3),(10,1),(12,2),(15,2)])
        self.assertEqual(self.grouped([1,1,1,5],land=True),[(0,5),(6,1),(8,1),(10,1)])
        self.assertEqual(self.grouped([5]),[(0,4)])
        self.assertEqual(self.grouped([3],widget=True),[(1,3)])

    def test_binding(self):
        self.rules[0]['direct']=['2-5','2-2','2-3']
        self.assertEqual(self.result(self.state,fav=['2-0'])[2][1:4],self.rules[0]['direct'])
        with TemporaryDirectory() as tmp:
            db=Settings(Path(tmp)/'db')
            db.save('one',self.state,dict(folderRules=self.rules))
            self.state[2].reverse()
            self.assertEqual(db.read('one',self.state)['folderRules'][0]['direct'],['2-8','2-11','2-10'])

    def test_phone_two_with_filler(self):
        self.assertEqual(self.grouped([2,0],False),[(0,0),(1,2)])
        self.assertEqual(self.grouped([2,1,3,1,0],False),[(0,1),(2,1),(4,3),(8,0),(9,2)])
        self.rules[0]['layout']='row2'
        row=self.result(self.state,folderRules=self.rules[:1],packing='pairs')[2]
        j=next(i for i,item in enumerate(row) if isinstance(item,dict) and item.get('folderRule')=='row2')
        self.assertEqual(j%4,1)
        self.assertTrue(all(k in self.rules[0]['keys'] for k in row[j+1:j+3]))

    def test_tablet_leading_filler(self):
        for land,n in [(False,3),(True,4)]:
            self.assertEqual(self.grouped([n,0,n,0],land=land),[(0,0),(1,n),(n+2,0),(n+3,n)])
            state=sample()
            state[:]=[self.state[0],self.state[1],self.state[2][:8]]
            rule=dict(self.rules[0],layout='row'+str(n))
            row=self.result(state,folderRules=[rule],landscape=land)[2]
            self.assertEqual(row[0],'2-7')
            self.assertEqual(row[1]['directCount'],n)
            self.assertEqual(len(row),n+2)
        self.assertEqual(self.grouped([3,0],widget=True),[(1,3),(5,0)])
