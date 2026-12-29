import unittest, tempfile, plistlib, asyncio, hashlib
from types import SimpleNamespace
from unittest.mock import patch, AsyncMock
from pathlib import Path
import device, scenes, core, main

def icon(i):
    return dict(displayName=f'App {i}',bundleIdentifier=f'test.app{i}')
def metrics():
    return dict(homeScreenIconColumns=5,homeScreenIconRows=6,homeScreenIconFolderColumns=4,
                homeScreenIconFolderRows=4,homeScreenIconDockMaxCount=20)
def sample():
    folder=dict(listType='folder',displayName='Apps',iconLists=[[icon(i) for i in range(60,75)],[icon(i) for i in range(75,79)]])
    return core.TabletLayout([[icon(i) for i in range(6)],
        [dict(gridSize=size,iconType='custom') for size in ('small','small','small','medium','large')]+[icon(i) for i in range(6,16)]+[folder],
        [icon(i) for i in range(16,45)],[icon(i) for i in range(45,56)]],core.tablet_metrics(metrics()))
class Board:
    def __init__(self,l):self.l=l
    async def __aenter__(self):return self
    async def __aexit__(self,*args):pass
    async def get_homescreen_icon_metrics(self):return self.l.metrics
    async def get_icon_state(self):return self.l.state
    async def set_icon_state(self,new):
        self.l.writes+=1
        if not self.l.ignore:self.l.state=new
class Link:
    paired=True
    product_version='27.2'
    def __init__(self,name):
        self.udid='pad' if name.startswith('iPad') else 'phone'
        self.all_values={'ProductType':name}
        self.metrics=metrics()
        self.state=list(sample())
        self.writes=0
        self.ignore=False
    async def __aenter__(self):return self
    async def __aexit__(self,*args):pass
    async def close(self):pass
class TabletTests(unittest.TestCase):
    def setUp(self):
        tmp=self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(device,'HOME',Path(tmp)/'Backups'))
        self.enterContext(patch.object(device,'_recent_wifi',{}))
        async def no_wireless(**kwargs):
            for item in ():yield item
        self.enterContext(patch.object(device,'get_mobdev2_lockdowns',no_wireless))
        self.pad=Link('iPad13,16')
        self.phone=Link('iPhone13,3')
        self.ds=[SimpleNamespace(connection_type='Network',serial=s) for s in ('phone','pad')]
        self.enterContext(patch.object(device,'list_devices',return_value=self.ds))
        self.enterContext(patch.object(device,'create_using_usbmux',AsyncMock(side_effect=lambda serial,**kw:getattr(self,serial))))
        self.enterContext(patch.object(device,'Board',Board))
        self.enterContext(patch.object(device,'installed',return_value={}))
        self.enterContext(patch.object(device,'store_metadata',return_value={}))
        self.api=main.API()
        self.enterContext(patch.object(self.api,'_confirm'))
        self.d=self.api.load('Network:iPad')['data']
    def test_selection(self):
        self.assertEqual(self.d['tablet']['cols'],5)
        self.assertEqual(self.api.load('Network')['issue'],'multiple')
        self.assertIsNone(self.api.load('Network:iPhone')['data']['tablet'])
        self.ds.append(self.ds[-1])
        self.assertEqual(self.api.load('Network:iPad')['issue'],'multiple')
    def test_geometry(self):
        s=sample()
        self.assertEqual(plistlib.loads(core.raw(s)),list(s))
        with self.assertRaises(ValueError):core.tablet_metrics({})
        plan=core.layout(s)
        plan[2].append(plan[3].pop())
        scenes.materialize_scene(s,dict(pages=plan))
        plan[2].append(plan[3].pop())
        with self.assertRaises(ValueError):scenes.materialize_scene(s,dict(pages=plan))
    def test_folder_pages(self):
        s=sample()
        p=core.layout(s)
        group=[f'1-15:{i}' for i in range(19)]
        p[1][-1]=dict(name='Tests',members=group[::-1],origin='1-15')
        out=scenes.materialize_scene(s,dict(pages=p))
        self.assertEqual([len(x) for x in out[1][-1]['iconLists']],[16,3])
        self.assertEqual(core.inventory(out),core.inventory(s))
    def test_dock(self):
        s=sample()
        p=core.layout(s)
        for n in range(14):p[0].append(p[2].pop())
        scenes.materialize_scene(s,dict(pages=p))
        p[0].append(p[2].pop())
        with self.assertRaises(ValueError):scenes.materialize_scene(s,dict(pages=p))
        with self.assertRaises(ValueError):core.validate_dock([],s[0])
    def edit(self):
        p=core.layout(sample())
        p[0][5],p[2][8]=p[2][8],p[0][5]
        return self.api.apply(self.d['token'],dict(style='scenes',pages=p),None)
    def test_device_changed(self):
        self.ds.pop()
        self.assertFalse(self.edit()['ok'])
        self.assertEqual(self.phone.writes,0)
    def test_geometry_changed(self):
        self.pad.metrics['homeScreenIconRows']=5
        self.assertFalse(self.edit()['ok'])
        self.assertEqual(self.pad.writes,0)
    def test_readback(self):
        self.pad.ignore=True
        self.assertFalse(self.edit()['ok'])
        self.assertEqual(self.pad.writes,1)
        self.assertEqual(len(device.backups(self.api._key)),1)
    def test_commit_restore(self):
        v=self.edit()['data']
        self.assertEqual(v['tablet'],self.d['tablet'])
        after,before=v['backups']
        self.assertIn('_before_',before)
        self.assertIn('_after_',after)
        self.assertFalse(self.api.apply(v['token'],None,before)['ok'])
        self.assertTrue(self.api.preview_backup(v['token'],before)['ok'])
        r=self.api.apply(v['token'],None,before)
        self.assertTrue(r['ok'],r)
        self.assertEqual(self.pad.state,sample())
        self.assertEqual(self.phone.writes,0)
