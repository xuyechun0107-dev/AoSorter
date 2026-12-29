from unittest import TestCase
from test_scenes import arrange
from main import demo
from core import materialize,inventory,layout

class Locks(TestCase):
    def test_all_packings(self):
        state=demo()
        first=arrange(state,count=9,packing='pairs')
        for subset in ([1],[2],[1,2],range(1,len(first['pages']))):
            locks=[dict(index=i,row=first['pages'][i],name=first['names'][i]) for i in subset]
            for packing in ('rows','pairs','mixed','none','folders'):
                out=arrange(state,locks=locks,keep=True,packing=packing,favoriteOrder='low',fav=['1-0','2-1'],target=1)
                self.assertEqual(inventory(state),inventory(materialize(state,out)))
                for i in subset:
                    self.assertEqual(first['pages'][i],out['pages'][i])
                    self.assertEqual(first['names'][i],out['names'][i])
    def test_last_and_original_folder(self):
        s=demo()
        s[-1][:3]=[dict(listType='folder',displayName='测试',iconLists=[s[-1][:3]])]
        out=arrange(s,keep=True,packing='folders',locks=[dict(index=len(s)-1,row=layout(s)[-1])])
        self.assertEqual(materialize(s,out)[len(s)-1],s[-1])
    def test_duplicated_key(self):
        with self.assertRaises(ValueError):
            arrange(demo(),locks=[dict(index=2,row=['2-1','2-1'])])
