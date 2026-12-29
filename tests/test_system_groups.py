from unittest import TestCase
import core,main,classify,scenes
from test_tablet import metrics

class SystemGroups(TestCase):
    def test_system_override(self):
        for bid,expected in [('com.apple.Magnifier','系统工具'),('com.apple.weather','系统生活'),
                ('com.apple.MobileMail','系统服务'),('com.apple.TestFlight','开发'),('com.apple.Pages','办公')]:
            d=classify.decide('Example',bid)
            self.assertEqual(d['cat'],expected)
            self.assertEqual(classify.decide('Example',bid,manual='社交')['sceneCat'],'社交')
        self.assertEqual(classify.decide('Example','third.party',manual='系统服务')['cat'],'系统服务')

    def test_tablet_groups(self):
        s=core.TabletLayout(main.demo(),core.tablet_metrics(metrics()))
        d=main.presentation(s)[0]
        d['1-1'].update(classify.decide('照片','com.apple.mobileslideshow',manual='办公'))
        d['2-0'].update(classify.decide('抖音','demo.20',manual='系统服务'))
        opts=dict(keep=False,folders=3,count=10,pins=['1-2'],fav=['1-3'],cats={},freq={'1-4':10},scenes=[dict(name='专页',keys=['1-5'])])
        for mode in ('compact','detailed'):
            for packing in ('rows','pairs','mixed'):
                plan=scenes.build(s,d,dict(opts,categoryMode=mode,packing=packing))
                home=plan['pages'][1]
                groups={x['autoName']:x['members'] for x in home if isinstance(x,dict)}
                self.assertEqual(set(groups),set(core.SYSTEM_CATEGORIES))
                self.assertIn('2-0',groups['系统服务'])
                self.assertIn('1-2',home)
                self.assertEqual(plan['pages'][-1],['1-5'])
                for cat,keys in groups.items():
                    self.assertTrue(set(keys).isdisjoint(['1-1','1-2','1-3','1-5']))
                    self.assertTrue(all(d[k]['sceneCat']==cat for k in keys))
                self.assertEqual(core.inventory(s),core.inventory(scenes.materialize_scene(s,plan)))
        for count in (0,1,2):
            plan=scenes.build(s,d,dict(opts,folders=count,packing='pairs'))
            self.assertEqual(sum(isinstance(x,dict) for x in plan['pages'][1]),count)

    def test_windows_priority_and_preservation(self):
        for tablet in (False,True):
            state=main.demo()
            if tablet:state=core.TabletLayout(state,core.tablet_metrics(metrics()))
            d=main.presentation(state)[0]
            d['1-1'].update(classify.decide('照片','com.apple.mobileslideshow',manual='办公'))
            d['2-0'].update(classify.decide('示例','demo.20',manual='系统服务'))
            original=core.layout(state)
            for mode in ('compact','detailed'):
                for packing in ('rows','pairs','mixed'):
                    opts=dict(categoryMode=mode,packing=packing,folders=3,count=10,cats={},freq={},scenes=[],pins=[],fav=[])
                    for flags in [dict(keep=True),dict(keep=False,locks=[dict(index=1,row=original[1])])]:
                        plan=scenes.build(state,d,dict(opts,**flags))
                        self.assertEqual(plan['pages'][1],original[1])
                        self.assertEqual(core.inventory(scenes.materialize_scene(state,plan)),core.inventory(state))
                    plan=scenes.build(state,d,dict(opts,keep=False,pins=['1-2'],fav=['1-3'],scenes=[dict(name='专页',keys=['1-5'])]))
                    home=plan['pages'][1]
                    groups={x['autoName']:x['members'] for x in home if isinstance(x,dict)}
                    self.assertEqual(set(groups),set(core.SYSTEM_CATEGORIES))
                    self.assertIn('1-2',home)
                    self.assertIn('2-0',groups['系统服务'])
                    self.assertIn('1-3',[x for page in plan['pages'] for x in page])
                    self.assertEqual(plan['pages'][-1],['1-5'])
                    for cat,keys in groups.items():
                        self.assertTrue(set(keys).isdisjoint(['1-1','1-2','1-3','1-5']))
                        self.assertTrue(all(d[k]['sceneCat']==cat for k in keys))
                    self.assertEqual(core.inventory(scenes.materialize_scene(state,plan)),core.inventory(state))
