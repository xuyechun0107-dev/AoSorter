import unittest
import core,main,scenes

def icon(i):
    return dict(displayName='App'+str(i),bundleIdentifier='org.test.'+str(i))
def widget(size):
    return dict(iconType='custom',gridSize=size)
def pad(pages):
    return core.TabletLayout(pages,dict(cols=5,rows=6,fc=4,fr=4,dock=20))

class WidgetGrid(unittest.TestCase):
    def test_measured_phone(self):
        s=core.PhoneLayout([[],[widget('small'),widget('small')]],5)
        self.assertEqual(core.slot_map(s,1)[:3],[(0,0,2,2),(2,0,2,2),(0,2,1,1)])
        self.assertEqual(len(core.slot_map(s,1)),14)
        self.assertEqual(len(core.slot_map([[],[widget('medium'),widget('large')]],1)),2)
    def test_pad_space_and_boundary(self):
        s=pad([[],[widget('small'),widget('medium'),widget('large')],[icon(i) for i in range(25)]])
        grid=core.slot_map(s,1)
        self.assertEqual(len(grid),20)
        self.assertEqual([v[2:] for v in grid[:3]],[(1,1),(2,1),(2,2)])
        cells=[(x+i,y+j) for x,y,w,h in grid for i in range(w) for j in range(h)]
        self.assertEqual(len(set(cells)),len(cells))
        p=core.layout(s)
        for _ in range(17):p[1].append(p[2].pop())
        out=scenes.materialize_scene(s,dict(pages=p))
        self.assertEqual(s[1],out[1][:3])
        p[1].append(p[2].pop())
        with self.assertRaises(ValueError):scenes.materialize_scene(s,dict(pages=p))
    def test_four_column_widget_page_and_five_column_normal_page(self):
        page=[icon(i) for i in range(16)]
        for j,size in [(0,'small'),(1,'small'),(4,'small'),(8,'medium'),(15,'large')]:
            page[j]=widget(size)
        s=pad([[],page,[icon(i) for i in range(29)],[widget('small')]])
        grid=core.slot_maps(s)
        self.assertEqual([grid[1][n] for n in (4,8,15)],[(0,1,1,1),(0,2,2,1),(0,4,2,2)])
        self.assertEqual([len(core.slot_map(s,n)) for n in (1,2,3,4)],[20,30,24,30])
        self.assertEqual(grid[3][4],(0,1,1,1))
    def test_groups(self):
        s=pad([[],[icon(42)],[icon(i) for i in range(24)]])
        d=main.presentation(s)[0]
        keys=core.layout(s)[2]
        for j,k in enumerate(keys):d[k]['sceneCat']=['开发','社交','影音','游戏'][j//6]
        for mode,counts in [('rows',{0:4,5:4}),('pairs',{0:1,2:2,5:1,7:2}),('mixed',{0:4,5:1,7:2})]:
            opts=dict(keep=True,packing=mode,fav=keys[:4]+keys[6:8],freq={},cats={},scenes=[],pins=[])
            r=scenes.build(s,d,opts)
            page=r['pages'][2]
            for i,n in counts.items():self.assertEqual(page[i]['directCount'],n)
            self.assertEqual(page[3:5] if mode=='pairs' else page[1:3],keys[:2])
            if mode in ('pairs','mixed'):self.assertEqual(page[8:10],keys[6:8])
            self.assertEqual(core.inventory(s),core.inventory(scenes.materialize_scene(s,r)))
    def test_widget_names(self):
        d,img=main.presentation([[],[widget('medium')|dict(containerBundleIdentifier='com.apple.mobilecal'),
                                     widget('small')|dict(elementType='shortcuts')]])
        self.assertEqual(d['1-0']['name'],'日历')
        self.assertEqual(img['1-1:0'],'com.apple.shortcuts')

    def test_widget_transfer_and_unlocked_home(self):
        stack=widget('large')|dict(elements=[dict(elementType='files'),dict(containerBundleIdentifier='com.apple.reminders')])
        state=pad([[],[icon(i) for i in range(15)]+[stack],[icon(40)]])
        d,_=main.presentation(state)
        self.assertEqual(d['1-15']['children'],['文件','提醒事项'])
        pages=core.layout(state)
        for _ in range(4):
            pages[2].append(pages[1].pop(0))
            out=scenes.materialize_scene(state,dict(pages=pages))
            self.assertEqual(out[1][-1],stack)
        pages[2].insert(0,pages[1].pop())
        out=scenes.materialize_scene(state,dict(pages=pages))
        self.assertIs(out[2][0],stack)
        self.assertEqual(core.inventory(out),core.inventory(state))
        self.assertEqual(list(core.slot_maps(core.with_geometry(state,out))),[2])
        pages[2].append('1-15')
        with self.assertRaises(ValueError):scenes.materialize_scene(state,dict(pages=pages))

    def test_widget_capacity_and_prohibited_destinations(self):
        state=pad([[],[widget('large'),icon(30)],[icon(i) for i in range(25)]])
        for dest in ('full','dock','folder'):
            pages=core.layout(state)
            key=pages[1].pop(0)
            if dest=='folder':pages[1]=[dict(name='Test',members=[key,'1-1'])]
            else:pages[0 if dest=='dock' else 2].append(key)
            with self.assertRaises(ValueError):scenes.materialize_scene(state,dict(pages=pages))

    def test_locked_moved_widget(self):
        state=pad([[],[widget('small')]+[icon(i) for i in range(10)],[icon(i) for i in range(10,28)]])
        opts=dict(keep=True,folders=0,count=8,locks=[dict(index=2,row=['1-0','2-0'])],packing='rows',fav=[],freq={},cats={},scenes=[],pins=[])
        r=scenes.build(state,main.presentation(state)[0],opts)
        self.assertEqual(r['pages'][2],['1-0','2-0'])
        self.assertEqual(core.inventory(scenes.materialize_scene(state,r)),core.inventory(state))

    def test_replan_widget_ordinal(self):
        for state in [pad([[],[widget('small'),icon(1)],[icon(i) for i in range(2,18)]]),
                      [[],[widget('small'),icon(1)],[icon(i) for i in range(2,18)]]]:
            opts=dict(keep=False,folders=0,count=5,packing='pairs',fav=[],freq={},cats={},scenes=[],pins=[],widgetPositions={'1-0':[2,2]})
            r=scenes.build(state,main.presentation(state)[0],opts)
            self.assertEqual(r['pages'][2][2],'1-0')
            self.assertEqual(core.inventory(scenes.materialize_scene(state,r)),core.inventory(state))
            with self.assertRaises(ValueError):
                scenes.build(state,main.presentation(state)[0],dict(opts,widgetPositions={'1-1':[2,2]}))

class LandscapeGrid(unittest.TestCase):
    def test_six_column_groups(self):
        state=pad([[],[icon(45)],[icon(i) for i in range(28)]])
        d=main.presentation(state)[0]
        keys=core.layout(state)[2]
        for j,k in enumerate(keys):d[k]['sceneCat']=['开发','社交','影音','游戏'][j//7]
        for mode,counts in [('rows',{0:5,6:5}),('pairs',{0:2,3:2,6:2,9:2}),('mixed',{0:5,6:2,9:2})]:
            opts=dict(keep=True,packing=mode,landscape=True,fav=keys[:5]+keys[7:9],freq={},cats={},scenes=[],pins=[])
            r=scenes.build(state,d,opts)
            page=r['pages'][2]
            for i,n in counts.items():self.assertEqual(page[i]['directCount'],n)
            self.assertEqual(page[1:3],keys[:2])
            self.assertEqual(core.inventory(state),core.inventory(scenes.materialize_scene(state,r)))
        self.assertEqual(state.metrics['cols'],5)

    def test_landscape_widget_capacity(self):
        state=pad([[],[widget('medium'),widget('large')],[icon(i) for i in range(30)]])
        grids=core.preview_grids(state)
        self.assertEqual(len(grids[1]),len(grids['landscape'][1]))
        cells=[(x+i,y+j) for x,y,w,h in grids['landscape'][1] for i in range(w) for j in range(h)]
        self.assertEqual(set(cells),{(i,j) for i in range(6) for j in range(4)})
        self.assertEqual(len(cells),24)
        self.assertNotIn('landscape',core.preview_grids(list(state)))

    def test_late_widget_preserves_landscape_groups(self):
        state=pad([[],[icon(40)],[icon(i) for i in range(16)],
                   [icon(i) for i in range(16,28)],[icon(30),widget('large')]])
        d=main.presentation(state)[0]
        for n,key in enumerate(core.layout(state)[2]+core.layout(state)[3]+['4-0']):
            d[key]['sceneCat']=['开发','社交','影音','游戏','工具'][n//7]
        for mode,count in [('pairs',2),('mixed',2),('rows',5)]:
            r=scenes.build(state,d,dict(keep=True,packing=mode,landscape=True,
                fav=[],freq={},cats={},scenes=[],pins=[]))
            out=scenes.materialize_scene(state,r)
            self.assertEqual(core.inventory(state),core.inventory(out))
            self.assertEqual(r['pages'][4][1],'4-1')
            self.assertEqual(r['pages'][2][0]['directCount'],count)
            if count==2:self.assertEqual(r['pages'][2][3]['directCount'],2)
