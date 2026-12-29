from unittest import TestCase
from unittest.mock import patch
from tempfile import TemporaryDirectory
from pathlib import Path
import device,main
from core import digest,raw

class Backups(TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        home=patch.object(device,'HOME',Path(tmp.name)/'Backups')
        home.start()
        self.addCleanup(home.stop)
        self.a=main.API()
        self.a._state=main.demo()
        self.a._key='test'
        self.token=digest(self.a._state)
        self.old=main.demo()
        self.old[1].reverse()

    def test_cleanup(self):
        hand=device.save('test',self.old)
        legacy=device.HOME/'test'/'2026-01-01 00-00-00_deadbeef.plist'
        legacy.write_bytes(raw(self.old))
        other=device.save('other',self.old,True)
        names=[device.save('test',self.old,True) for _ in range(12)]
        device.prune('test',names[-1])
        self.assertEqual(set(device.backups('test')),set(names[-10:]+[hand,legacy.name]))
        device.set_retention('test',0)
        device.prune('test',names[-1])
        self.assertEqual(len(device.backups('test')),12)
        device.set_retention('test',5)
        device.prune('test',names[-1])
        self.assertEqual(set(device.backups('test')),set(names[-5:]+[hand,legacy.name]))
        self.assertEqual(device.backups('other'),[other])
        with self.assertRaises(ValueError):device.delete_backups('test',['../other/'+other])

    def test_preview_gate(self):
        n=device.save('test',self.old)
        self.assertFalse(self.a.apply(self.token,None,n)['ok'])
        self.assertFalse(self.a.preview_backup(self.token,n)['data']['reason'])
        self.old[2].reverse()
        (device.HOME/'test'/n).write_bytes(raw(self.old))
        self.assertFalse(self.a.apply(self.token,None,n)['ok'])
        extra=self.old[2].pop()
        n=device.save('test',self.old)
        preview=self.a.preview_backup(self.token,n)['data']
        self.assertFalse(preview['reason'])
        self.assertTrue(preview['notice'])
        self.assertEqual(device.restore_target('test',n,self.a._state)[-1],[extra])
        self.old[2].append(dict(bundleIdentifier='unavailable.app'))
        n=device.save('test',self.old)
        preview=self.a.preview_backup(self.token,n)['data']
        self.assertFalse(preview['reason'])
        self.assertIn('跳过',preview['notice'])
        self.old[1].reverse()
        (device.HOME/'test'/n).write_bytes(raw(self.old))
        self.assertFalse(self.a.apply(self.token,None,n)['ok'])
        with patch.object(self.a,'_confirm',side_effect=ValueError('cancel')):
            self.assertFalse(self.a.remove_backups(self.token,[n])['ok'])
        self.assertIn(n,device.backups('test'))

    def test_reconcile_widgets_folder_and_duplicate(self):
        from core import inventory,TabletLayout
        from test_widget_grid import icon,widget,pad
        w=dict(widget('small'),userSelectedElementIdentifier='a')
        live=dict(w,userSelectedElementIdentifier='b')
        app=dict(icon(1),bundleVersion='2',iconModDate=4)
        before=[[],[w,dict(listType='folder',displayName='F',iconLists=[[icon(1),icon(2)]])]]
        state=pad([[],[icon(2),app,live,app,widget('medium'),widget('large')]])
        n=device.save('test',before)
        target=device.restore_target('test',n,state)
        self.assertIsInstance(target,TabletLayout)
        self.assertEqual(inventory(target),inventory(state))
        self.assertEqual(target[1][0],live)
        self.assertEqual(target[1][1]['iconLists'][0][0],app)
        self.assertEqual(target[2],[app,widget('medium'),widget('large')])
        self.assertEqual(device.read_backup('test',n),before)
        state[1][2]=widget('large')
        result=device.restore_target('test',n,state)
        self.assertEqual(inventory(result),inventory(state))
        self.assertNotIn(w,result[1])

    def test_widget_overflow_and_page_limit(self):
        from test_widget_grid import icon,widget
        base=[[],[icon(1)]]
        state=base+[[widget('large')],[widget('large')]]
        self.assertEqual(device._restore_with_live_records(state,base),state)
        with self.assertRaises(ValueError):
            device._restore_with_live_records(base+[[widget('large')]]*15,base)
        with self.assertRaises(ValueError):
            device._restore_with_live_records(base+[[widget('unknown')]],base)

    def test_reconciled_preview_mock_commit(self):
        from test_tablet import sample,Link,Board,icon
        from unittest.mock import AsyncMock
        import core,asyncio
        old=sample()
        n=device.save('test',old)
        link=Link('iPad')
        live=core.with_geometry(old,link.state)
        live[-1].extend([icon(10),icon(11),dict(gridSize='medium'),dict(gridSize='large')])
        self.a._state=live
        self.a._channel='Network'
        self.a._ios='27'
        token=digest(live)
        self.assertTrue(self.a.preview_backup(token,n)['data']['notice'])
        with patch.object(self.a,'_confirm'),patch.object(device,'connect',AsyncMock(return_value=(link,'test'))),patch.object(device,'Board',Board),patch.object(device.asyncio,'sleep',AsyncMock()):
            res=self.a.apply(token,None,n)
        self.assertTrue(res['ok'],res.get('error'))
        self.assertEqual(link.writes,1)
        self.assertEqual(core.inventory(link.state),core.inventory(live))
        self.assertEqual(link.state[:-1],old)
        self.assertEqual(len(device.backups('test')),3)

    def test_fill_missing_pages_folders_and_dock(self):
        from test_widget_grid import icon,widget
        folder=lambda *pages:dict(listType='folder',displayName='F',iconLists=list(pages))
        old=[[icon(0),icon(1)],[icon(2),folder([icon(3)]),widget('small')],[folder([icon(4),icon(5)],[icon(6)]),icon(7)],[icon(8)]]
        live=[[icon(1)],[icon(7),icon(6),icon(5),icon(8),icon(2)]]
        target=device._restore_with_live_records(live,old)
        self.assertEqual(target,[[icon(1)],[icon(2),folder([icon(5),icon(6)]),icon(7)],[icon(8)]])

    def test_recorded_deletion_and_live_versions(self):
        from test_widget_grid import widget,icon
        old=[[],[widget('small'),icon(1),icon(2)]]
        live=[[],[icon(2),icon(1)]]
        n=device.save('test',old,True,phase='before')
        (device.HOME/'test'/n).with_suffix('.visibility').write_text(digest(old)+device.inventory_id(live))
        stats={}
        result=device.restore_target('test',n,live,installed={},stats=stats)
        self.assertEqual(result,[[],[icon(1),icon(2)]])
        self.assertEqual(stats,dict(skipped=1,apps=0,widgets=0))
        live[1][1]['bundleVersion']='99'
        live[1].extend([icon(3),widget('medium')])
        result=device.restore_target('test',n,live,installed={},stats=stats)
        self.assertEqual(result[1][0]['bundleVersion'],'99')
        self.assertEqual(result[-1],live[1][2:])
        self.assertEqual(stats,dict(skipped=1,apps=1,widgets=1))
        self.assertEqual(device.inventory(result),device.inventory(live))

    def test_uninstalled_after_recorded_hide(self):
        from test_widget_grid import icon
        before=[[],[icon(1),icon(2),icon(3)]]
        live=[[],[icon(3),icon(1)]]
        n=device.save('test',before,True,phase='before')
        (device.HOME/'test'/n).with_suffix('.visibility').write_text(digest(before)+device.inventory_id(live))
        self.assertEqual(device.restore_target('test',n,live,installed={}),[[],[icon(1),icon(3)]])

    def test_backup_labels(self):
        api=self.a
        manual=api.backup(self.token,'  工作  ')['data'][0]
        self.assertEqual(api.backup_list(self.token)['data']['labels'],{manual:'工作'})
        n=device.save('test',self.old,True,phase='after')
        path=device.HOME/'test'/n
        original=path.read_bytes()
        self.assertTrue(api.preview_backup(self.token,n)['ok'])
        self.assertTrue(api.rename_backup(self.token,n,'游戏 / 周末')['ok'])
        self.assertEqual(path.read_bytes(),original)
        self.assertEqual(device.restore_target('test',n,self.a._state),self.old)
        self.assertFalse(api.rename_backup('old',n,'wrong')['ok'])
        self.assertFalse(api.rename_backup(self.token,'../x.plist','wrong')['ok'])
        self.assertFalse(api.rename_backup(self.token,n,'A'*49)['ok'])
        self.assertEqual(device.backup_labels('other'),{})
        device.set_retention('test',5)
        for _ in range(8):last=device.save('test',self.old,True)
        device.prune('test',last)
        self.assertIn(n,device.backups('test'))
        self.assertTrue(api.rename_backup(self.token,n,'')['ok'])
        device.prune('test',last)
        self.assertNotIn(n,device.backups('test'))
        device.delete_backups('test',[manual])
        self.assertFalse((device.HOME/'test'/manual).with_suffix('.label').exists())
