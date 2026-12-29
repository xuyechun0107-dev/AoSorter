from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch,AsyncMock
import device,main
from core import digest,layout
from test_core import FakeBoard,Session

class Shelf(TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root=patch.object(device,'HOME',Path(tmp.name)/'Backups')
        root.start()
        self.addCleanup(root.stop)
        a=self.api=main.API()
        a._state=main.demo()[:3]
        a._key='phone';a._ios='18';a._channel='USB'
        a._installed=device.available_icons({
            'extra':dict(ApplicationType='User',CFBundleName='Extra'),
            'system':dict(ApplicationType='System',CFBundleDisplayName='System',SBAppTags=['hidden']),
            'demo.4':dict(ApplicationType='User',CFBundleName='Visible')
        })
        self.token=digest(a._state)
        self.plan=dict(style='scenes',pages=layout(a._state))

    def test_visibility(self):
        a=self.api
        self.assertEqual(len(a._library()),1)
        key=next(iter(a._library()))
        row=self.plan['pages'][1]
        missing=row.pop()
        for hidden in ([],['0-0'],[missing,missing],['fake']):
            self.assertFalse(a.validate_edit(self.token,dict(self.plan,hidden=hidden))['ok'])
        self.plan['hidden']=[missing]
        self.assertTrue(a.validate_edit(self.token,self.plan)['ok'])
        row.append(key)
        self.assertFalse(a.validate_edit(self.token,self.plan)['ok'])
        self.plan['added']=[key]
        self.assertTrue(a.validate_edit(self.token,self.plan)['ok'])
        row.append(key)
        self.assertFalse(a.validate_edit(self.token,self.plan)['ok'])

    def test_backup_after_hiding(self):
        a=self.api
        old=a._state
        self.plan['hidden']=[self.plan['pages'][1].pop()]
        session=Session([old])
        with patch.object(device,'Board',FakeBoard),patch.object(device,'connect',AsyncMock(return_value=(session,'phone'))),patch.object(device.asyncio,'sleep',AsyncMock()),patch.object(a,'_confirm'),patch.object(device,'installed',AsyncMock(return_value={old[1][-1]['bundleIdentifier']:old[1][-1]})):
            out=a.apply(self.token,self.plan,None)
            self.assertTrue(out['ok'],out.get('error'))
            after,saved=out['data']['backups']
            token=out['data']['token']
            self.assertNotEqual(self.token,token)
            self.assertTrue(a.preview_backup(token,after)['data']['reason'])
            self.assertFalse(a.preview_backup(token,saved)['data']['reason'])
            result=a.apply(token,None,saved)
            self.assertTrue(result['ok'],result.get('error'))
            self.assertEqual(session[-1],old)
            self.assertEqual(len(device.backups('phone')),4)

    def test_widget_shelf_and_restore(self):
        import widget_shelf
        a=self.api
        stack=dict(iconType='custom',gridSize='small',userSelectedElementIdentifier='b',
            elements=[dict(uniqueIdentifier=x,elementType='widget',widgetIdentifier='example.'+x) for x in 'abc'])
        a._state[1].insert(0,stack)
        old=a._state
        pages=layout(old)
        pages[1].pop(0)
        hide=dict(style='scenes',pages=pages,parkedWidgets=['1-0'],widgetCuts={'1-0':[1]})
        self.assertFalse(a.validate_edit(digest(old),dict(hide,widgetCuts={'1-0':[0,1,2]}))['ok'])
        self.assertFalse(a.validate_edit(digest(old),dict(hide,parkedWidgets=['1-1']))['ok'])
        self.assertFalse(a.validate_edit(digest(old),dict(hide,widgetCuts={'1-0':[-1]}))['ok'])
        self.assertEqual(stack['userSelectedElementIdentifier'],'b')
        session=Session([old])
        with patch.object(device,'Board',FakeBoard),patch.object(device,'connect',AsyncMock(return_value=(session,'phone'))),patch.object(device.asyncio,'sleep',AsyncMock()),patch.object(a,'_confirm'):
            out=a.apply(digest(old),hide,None)
            self.assertTrue(out['ok'],out.get('error'))
            saved=widget_shelf.read(device.HOME,'phone',a._state)
            self.assertEqual(len(saved),1)
            self.assertFalse(widget_shelf.read(device.HOME,'other',a._state))
            key,record=next(iter(saved.items()))
            self.assertTrue(out['data']['items'][key]['storedWidget'])
            self.assertEqual(record['elements'],stack['elements'][::2])
            self.assertNotIn('userSelectedElementIdentifier',record)
            rows=layout(a._state)
            rows[1].insert(0,key)
            req=dict(style='scenes',pages=rows,restoredWidgets=[key])
            out=a.apply(digest(a._state),req,None)
            self.assertTrue(out['ok'],out.get('error'))
            self.assertEqual(a._state[1][0],record)
            self.assertFalse(widget_shelf.read(device.HOME,'phone',a._state))
            self.assertEqual(len(device.backups('phone')),4)

    def test_delete_widget_and_failure(self):
        import widget_shelf
        a=self.api
        old=a._state
        old[1].insert(0,dict(iconType='custom',gridSize='small'))
        rows=layout(old)
        rows[1].pop(0)
        plan=dict(style='scenes',pages=rows,deletedWidgets=['1-0'])
        with patch.object(a,'_confirm'),patch.object(device,'commit',AsyncMock(side_effect=ValueError('fail'))):
            self.assertFalse(a.apply(digest(old),dict(plan,parkedWidgets=['1-0'],deletedWidgets=[]),None)['ok'])
            self.assertFalse(widget_shelf.read(device.HOME,'phone',old))
        with patch.object(a,'_confirm'),patch.object(device,'commit',AsyncMock(return_value=None)):
            out=a.apply(digest(old),plan,None)
            self.assertTrue(out['ok'],out.get('error'))
            self.assertEqual(a._state[1],old[1][1:])
            self.assertFalse(a._widget_shelf)

    def test_full_phone_widget_reinsert(self):
        a=self.api
        first=dict(gridSize='small',iconType='custom',elements=[dict(elementType='files')])
        second=dict(gridSize='small',iconType='custom',elements=[dict(elementType='shortcuts')])
        a._state=[[],[first,second]+main.demo()[1][:16]]
        self.assertEqual(len(a._state[1]),18)
        rows=layout(a._state)
        rows[1].append(rows[1].pop(0))
        req=dict(style='scenes',pages=rows,widgetPlacement=[1,17])
        result=a.validate_edit(digest(a._state),req)
        self.assertTrue(result['ok'],result)
        n=result['data']['placement']
        self.assertLess(n,17)
        self.assertEqual(len(result['data']['gridSlots'][1]),18)
        self.assertEqual(a._state[1][0],first)

class Recovery(TestCase):
    def test_normalized_readback(self):
        from test_widget_grid import pad,icon,widget
        with TemporaryDirectory() as tmp,patch.object(device,'HOME',Path(tmp)/'Backups'):
            a=main.API()
            a._key='test'
            before=pad([[],[widget('small'),icon(1),icon(1)]])
            a._state=pad([[],[icon(1),icon(2)]])
            name=device.save(a._key,before,automatic=True,phase='before')
            token=digest(a._state)
            self.assertTrue(a.preview_backup(token,name)['data']['notice'])
            link=(device.HOME/a._key/name).with_suffix('.visibility')
            link.write_text(digest(before)+device.inventory_id([[],[icon(1)]]))
            out=a.preview_backup(token,name)['data']
            self.assertFalse(out['reason'])
            self.assertTrue(out['notice'])
            self.assertEqual(device.restore_target(a._key,name,a._state),[[],[icon(1)],[icon(2)]])
            self.assertEqual(a._previewed_backup,(name,digest([[],[icon(1)],[icon(2)]])))
            for state in (pad([[],[icon(2)]]),pad([[],[icon(1),widget('large')]])):
                self.assertEqual(device.inventory(device.restore_target(a._key,name,state)),device.inventory(state))
            with patch.object(device,'commit',AsyncMock()) as write:
                self.assertFalse(a.apply(token,dict(style='scenes',pages=[[],['1-0']],hidden=['1-1']),None)['ok'])
                write.assert_not_called()
