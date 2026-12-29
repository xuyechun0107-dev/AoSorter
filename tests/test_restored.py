"""Synthetic restored phone leaves, without personal or installed app data."""
import asyncio
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch,AsyncMock
import core,main,device,scenes
from test_core import FakeBoard,Session


class Restored(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        p=patch.object(device,'HOME',Path(tmp.name)/'Backups')
        p.start()
        self.addCleanup(p.stop)
        self.short=dict(displayIdentifier='org.example.one',displayName='One')
        self.clip=dict(displayIdentifier='A'*32,displayName='Site',webClipURL='')
        self.a=main.API()
        self.a._key='example'
        self.a._channel='USB'
        self.a._ios='26'
        self.a._state=[[],[dict(bundleIdentifier='keep')],[dict(listType='folder',displayName='test',
            iconLists=[[self.short,self.clip]+[dict(bundleIdentifier='sample.'+str(i)) for i in range(12)]])]]
        self.token=core.digest(self.a._state)

    def test_only_recognized_leaves(self):
        for record in (self.short,self.clip,dict(self.clip,webClipURL='https://example.org')):
            self.assertTrue(core.movable(record))
        for change in [dict(iconType='custom'),dict(gridSize='small'),dict(elements=[]),dict(displayIdentifier=''),dict(iconLists=[]),dict(webClipURL='bad'),dict(unknown=1)]:
            self.assertFalse(core.movable(self.short|change))
        self.assertFalse(core.movable(dict(displayIdentifier='example.app')))

    def test_all_layouts_keep_raw_records(self):
        s=self.a._state
        desc,ids=main.presentation(s)
        self.assertEqual(ids['2-0:0'],'org.example.one')
        self.assertEqual(ids['2-0:1'],'A'*32)
        for i in range(14):desc['2-0:'+str(i)]['sceneCat']='开发' if i<7 else '游戏'
        for pack in ['rows','pairs','mixed','folders','none']:
            opts=dict(keep=True,folders=0,count=1,pins=[],fav=[],freq={},cats={},scenes=[],packing=pack)
            r=scenes.build(s,desc,opts)
            out=core.materialize(s,dict(style='scenes',**r))
            self.assertEqual(core.inventory(s),core.inventory(out))
            if pack in ('rows','pairs','mixed'):
                self.assertIsInstance(out[2][0],dict)
                self.assertEqual(out[2][0]['listType'],'folder')
                self.assertEqual(out[2][2].get('listType')=='folder',pack!='rows')
        self.assertEqual(core.digest(s),self.token)

    def test_library_marks_and_category(self):
        a=self.a
        a._installed={'org.example.one':dict(bundleIdentifier='org.example.one',displayName='One')}
        self.assertFalse(a._library())
        self.assertTrue(a.remember(self.token,'2-0:0','开发')['ok'])
        self.assertEqual(a._classified()['2-0:0']['cat'],'开发')
        self.assertTrue(a.save_settings(self.token,dict(pins=['2-0:0'],fav=['2-0:1']))['ok'])
        self.short['bundleIdentifier']='org.example.one'
        self.assertEqual(a._view()['settings']['pins'],['2-0:0'])
        self.assertEqual(a._view()['settings']['fav'],['2-0:1'])

    def test_partial_failure(self):
        class Board(FakeBoard):
            async def get_icon_pngdata(self,key):
                if key=='bad':raise OSError()
                return b'\x89PNG...'
        with patch.object(device,'connect',AsyncMock(return_value=(Session(),'example'))),patch.object(device,'Board',Board):
            self.assertEqual(set(asyncio.run(device.icons('USB','example',['one','bad','two']))),{'one','two'})

    def test_hidden_leaf_restore_needs_live_match(self):
        a=self.a
        old=a._state
        session=Session([old])
        plan=dict(style='scenes',pages=[[],['1-0'],['2-0:'+str(i) for i in range(1,14)]],hidden=['2-0:0'])
        with patch.object(device,'Board',FakeBoard),patch.object(device,'connect',AsyncMock(return_value=(session,'example'))),patch.object(device.asyncio,'sleep',AsyncMock()),patch.object(a,'_confirm'),patch.object(device,'installed',AsyncMock(return_value={})),patch.object(device,'icons',AsyncMock(return_value={})) as icons:
            view=a.apply(self.token,plan,None)['data']
            self.assertEqual(len(a._library()),1)
            name=view['backups'][-1]
            token=view['token']
            self.assertFalse(a.preview_backup(token,name)['data']['reason'])
            self.assertFalse(a.apply(token,None,name)['ok'])
            icons.return_value={'org.example.one':'png'}
            self.assertTrue(a.apply(token,None,name)['ok'])
            self.assertEqual(session[-1],old)

    def test_dormant_pins_do_not_remove_icons(self):
        s=self.a._state
        desc,_=main.presentation(s)
        for k,v in desc.items():v['sceneCat']='办公'
        for lock in [False,True]:
            opts=dict(keep=not lock,locks=[dict(index=1,row=['1-0'])] if lock else [],
                      folders=0,count=1,pins=['2-0:0'],fav=[],freq={},cats={},scenes=[],packing='rows')
            r=scenes.build(s,desc,opts)
            self.assertEqual(r['pages'][2][0]['directCount'],3)
            out=core.materialize(s,dict(style='scenes',**r))
            self.assertEqual(core.inventory(s),core.inventory(out))
            self.assertEqual(s[1],out[1])

    def test_automatic_page_count_preserves_rows(self):
        s=self.a._state
        apps=[dict(bundleIdentifier='app.'+str(i)) for i in range(40)]
        s[2]=[dict(listType='folder',iconLists=[apps[i:i+5]]) for i in range(0,40,5)]
        desc,_=main.presentation(s)
        for i in range(40):desc[f'2-{i//5}:{i%5}']['sceneCat']='custom:group'+str(i//5)
        opts=dict(keep=True,folders=0,count=1,pins=[],fav=[],freq={},cats={},scenes=[],
                  packing='rows',autoCompact=True,categoryMode='detailed')
        self.assertEqual(scenes.build(s,desc,opts)['packing'],'rows')
        self.assertEqual(len(scenes.build(s,desc,opts|dict(target=2))['pages']),3)
