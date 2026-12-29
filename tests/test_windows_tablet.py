"""Only simulated sessions. No live discovery, pairing, service or device access."""
import unittest, tempfile, asyncio
from types import SimpleNamespace
from pathlib import Path
from unittest.mock import AsyncMock,Mock,patch
from copy import deepcopy
import device,main,core
from test_tablet import Link,Board,sample,metrics

class Pictures(Board):
    async def get_icon_pngdata(self,key):
        return b'\x89PNG'+key.encode()

class WindowsTablet(unittest.TestCase):
    def setUp(self):
        tmp=self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(device,'HOME',Path(tmp)/'Backups'))
        self.enterContext(patch.object(device,'_bonjour_devices',AsyncMock()))
        self.pad=Link('iPad13,16')
        self.phone=Link('iPhone13,3')
        self.phone.state=main.demo()
        ds=[SimpleNamespace(connection_type=c,serial=s) for c in ('USB','Network') for s in ('phone','pad')]
        self.discover=self.enterContext(patch.object(device,'list_devices',AsyncMock(return_value=ds)))
        self.connect=self.enterContext(patch.object(device,'create_using_usbmux',AsyncMock(side_effect=lambda serial,**kw:getattr(self,serial))))
        self.enterContext(patch.object(device,'Board',Pictures))
        for name in ('installed','store_metadata'):
            self.enterContext(patch.object(device,name,AsyncMock(return_value={})))
        self.enterContext(patch.object(device.asyncio,'sleep',AsyncMock()))
        self.api=main.API()
    def test_normalized_restore_confirmation(self):
        from test_tablet import icon
        from test_widget_grid import widget
        before=[[],[widget('small'),icon(1),icon(1)]]
        self.pad.state=deepcopy(before)
        a=self.api
        token=a.load('USB:iPad')['data']['token']
        async def normalized(board,new):
            await Board.set_icon_state(board,[[],[icon(1),icon(2)]])
        plan=dict(style='scenes',pages=[[],['1-1']],hidden=['1-2'],deletedWidgets=['1-0'])
        with patch.object(Pictures,'set_icon_state',normalized),patch.object(a,'_confirm'):
            result=a.apply(token,plan,None)
        self.assertFalse(result['ok'])
        self.assertTrue(a._uncertain,result)
        name,=device.backups(a._key)
        self.assertEqual(device.read_backup(a._key,name),before)
        token=a.load('USB:iPad')['data']['token']
        link=(device.HOME/a._key/name).with_suffix('.visibility')
        marker=link.read_text()
        link.write_text('0'*64+marker[64:])
        self.assertTrue(a.preview_backup(token,name)['data']['reason'])
        with self.assertRaises(ValueError):device.restore_target(a._key,name,before)
        link.write_text(marker)
        with patch.object(a,'_confirm',side_effect=ValueError('cancel')) as confirm:
            self.assertFalse(a.apply(token,None,name)['ok'])
            confirm.assert_not_called()
            preview=a.preview_backup(token,name)['data']
            self.assertTrue(preview['notice'])
            self.assertFalse(preview['reason'])
            self.assertFalse(a.apply(token,None,name)['ok'])
            confirm.assert_called_once()
        self.assertEqual(self.pad.writes,1)
        with patch.object(a,'_confirm') as confirm:
            result=a.apply(token,None,name)
            self.assertTrue(result['ok'],result)
            confirm.assert_called_once()
        self.assertEqual(self.pad.writes,2)
        self.assertEqual(self.pad.state,[[],[icon(1)],[icon(2)]])

    def test_private_shelf_reload(self):
        from test_tablet import icon
        stack=dict(gridSize='small',iconType='custom',elements=[
            dict(elementType='files',configuration=b'private-test'),
            dict(elementType='shortcuts',configuration=b'other')])
        for hardware,model,other in [(self.pad,'iPad','iPhone'),(self.phone,'iPhone','iPad')]:
            hardware.state=[[],[deepcopy(stack),icon(1),icon(2)]]
            a=main.API()
            d=a.load('USB:'+model)['data']
            pages=core.layout(a._state)
            pages[1].pop(0)
            hide=dict(style='scenes',pages=pages,parkedWidgets=['1-0'])
            with patch.object(a,'_confirm'):
                result=a.apply(d['token'],hide,None)
            self.assertTrue(result['ok'],result.get('error'))
            self.assertEqual(hardware.writes,1)
            b=main.API()
            self.assertTrue(b.load('USB:'+other)['ok'])
            self.assertEqual(b._widget_shelf,{})
            d=b.load('Network:'+model)['data']
            key,=b._widget_shelf
            self.assertEqual(b._widget_shelf[key],stack)
            self.assertTrue(d['items'][key]['storedWidget'])
            pages=core.layout(b._state)
            pages[1].insert(0,key)
            with patch.object(b,'_confirm'):
                result=b.apply(d['token'],dict(style='scenes',pages=pages,restoredWidgets=[key]),None)
            self.assertTrue(result['ok'],result.get('error'))
            self.assertEqual(hardware.writes,2)
            self.assertEqual(hardware.state[1][0],stack)
            self.assertEqual(b._widget_shelf,{})
            self.assertEqual(len(device.backups(b._key)),4)
    def test_identical_devices_and_disconnection(self):
        import hashlib
        from test_tablet import icon
        self.second=Link('iPhone')
        self.second.udid='second'
        for link in (self.phone,self.second):
            link.all_values['DeviceName']='Same'
            link.state=[[],[icon(1),icon(2)]]
        ds=[SimpleNamespace(connection_type=c,serial=s) for c,s in
            [('USB','phone'),('USB','second'),('Network','phone')]]
        self.discover.return_value=ds
        def choice(c,s):
            return c+':'+hashlib.sha256(s.encode()).hexdigest()+':iPhone'
        a=self.api
        with patch.object(device,'_windows_choices',AsyncMock()):
            self.assertEqual({x['value'] for x in a.device_choices()},{choice(d.connection_type,d.serial) for d in ds})
        channel=choice('USB','phone')
        first=a.load(channel)['data']
        self.assertEqual(first['selection'],channel)
        self.assertEqual(first['deviceName'],'Same')
        plan=[[],['1-1','1-0']]
        name=device.save(a._key,[[],[icon(2),icon(1)]])
        self.assertFalse(a.preview_backup(first['token'],name)['data']['reason'])
        with patch.object(a,'_confirm') as confirm:
            for c,s in [('USB','second'),('Network','phone'),('USB','phone')]:
                current=a.load(choice(c,s))['data']
                self.assertNotEqual(first['token'],current['token'])
                self.assertFalse(a.apply(first['token'],plan,None)['ok'])
                self.assertFalse(a.apply(first['token'],None,name)['ok'])
            confirm.assert_not_called()
            token=current['token']
            self.assertFalse(a.apply(token,None,name)['ok'])
            self.assertFalse(a.preview_backup(token,name)['data']['reason'])
            self.discover.return_value=ds[1:]
            self.assertFalse(a.apply(token,None,name)['ok'])
            self.assertFalse(a.load(channel)['ok'])
            self.discover.return_value=ds
            self.assertFalse(a.apply(token,plan,None)['ok'])
        self.assertEqual(self.phone.writes+self.second.writes,0)

    def test_switch_and_images(self):
        for c in ('USB','Network'):
            self.assertEqual(self.api.load(c)['issue'],'multiple')
            d=self.api.load(c+':iPad')['data']
            self.assertEqual(d['channel'],c+':iPad')
            self.assertEqual(d['tablet']['dock'],20)
            images=self.api.pictures(d['token'])['data']['icons']
            self.assertTrue(all(k in images for k in ('0-5','1-15:18','2-0')))
            phone=self.api.load(c+':iPhone')['data']
            self.assertIsNone(phone['tablet'])
            self.assertFalse(self.api.apply(d['token'],core.layout(sample()),None)['ok'])
        self.assertEqual(self.phone.writes+self.pad.writes,0)
        self.assertTrue(all(call.kwargs['autopair'] is False for call in self.connect.await_args_list))
    def test_phone_grid_stack_restore(self):
        from test_tablet import icon
        stack=dict(iconType='custom',gridSize='medium',elements=[dict(widgetIdentifier='clock'),dict(widgetIdentifier='calendar')])
        original=[[],[stack]+[icon(i) for i in range(12)],[icon(12)]]
        self.phone.state=deepcopy(original)
        self.phone.metrics.update(homeScreenIconColumns=4,homeScreenIconRows=5)
        with patch.object(self.api,'_confirm'):
            d=self.api.load('USB:iPhone')['data']
            self.assertEqual(d['gridRows'],5)
            self.assertEqual(len(d['gridSlots'][1]),13)
            pages=core.layout(original)
            pages[1][1],pages[2][0]=pages[2][0],pages[1][1]
            plan=dict(style='scenes',pages=pages)
            self.phone.metrics['homeScreenIconRows']=6
            self.assertFalse(self.api.apply(d['token'],plan,None)['ok'])
            self.assertEqual(self.phone.writes,0)
            self.phone.metrics['homeScreenIconRows']=5
            v=self.api.apply(d['token'],plan,None)['data']
            self.assertEqual(self.phone.state[1][0],stack)
            backup=next(b for b in v['backups'] if '_before_' in b)
            preview=self.api.preview_backup(v['token'],backup)['data']
            self.assertEqual(preview['gridSlots'],d['gridSlots'])
            self.assertTrue(self.api.apply(v['token'],None,backup)['ok'])
            self.assertEqual(self.phone.state,original)
            self.assertEqual(self.phone.writes,2)
            self.assertEqual(self.pad.writes,0)
    def test_confirmation_and_cancel(self):
        d=self.api.load('USB:iPad')['data']
        pages=core.layout(sample())
        pages[2][0],pages[2][1]=pages[2][1],pages[2][0]
        dialog=Mock(return_value=False)
        with patch.object(main.webview,'windows',[SimpleNamespace(localization={},create_confirmation_dialog=dialog)]):
            for lang in main.LANGS:
                self.api._language=lang
                self.assertFalse(self.api.apply(d['token'],pages,None)['ok'])
                self.assertIn('iPad',dialog.call_args.args[0])
                self.assertNotIn('iPhone',dialog.call_args.args[1])
            self.assertEqual(dialog.call_count,9)
            self.assertFalse(device.backups(self.api._key))
            self.assertEqual(self.pad.writes,0)
            dialog.return_value=True
            self.assertTrue(self.api.apply(d['token'],pages,None)['ok'])
            self.assertEqual(self.pad.writes,1)
            self.assertEqual(self.phone.writes,0)
            self.assertEqual(len(device.backups(self.api._key)),2)
    def test_widget_and_grid(self):
        m=metrics()
        self.assertEqual(core.tablet_metrics({k:float(v) for k,v in m.items()}),sample().metrics)
        for v in (4.5,True,-1,1000):
            with self.assertRaises(ValueError):core.tablet_metrics(dict(m,homeScreenIconRows=v))
        s=sample()
        for i in (1,2):
            changed=deepcopy(s)
            if i==1:changed[1][0],changed[1][6]=changed[1][6],changed[1][0]
            else:changed[2].extend(changed[3][:2]);del changed[3][:2]
            with self.assertRaises(ValueError):device.check_restore(s,changed)
    def test_transport_and_model(self):
        self.discover.return_value=self.discover.return_value[1:2]
        self.assertIsNotNone(self.api.load('USB')['data']['tablet'])
        self.assertEqual(self.api.load('USB:iPhone')['issue'],'missing')
        self.pad.paired=False
        self.assertEqual(self.api.load('USB:iPad')['issue'],'trust')
        self.discover.side_effect=OSError()
        self.assertEqual(self.api.load('USB:iPad')['issue'],'transport')

class WindowsWidgetSlots(unittest.TestCase):
    def test_stack_and_backup_capacity(self):
        stack=dict(iconType='custom',gridSize='systemLarge',
                   elements=[dict(widgetIdentifier='weather'),dict(widgetIdentifier='calendar')])
        s=core.TabletLayout([[],[stack],[dict(bundleIdentifier=f'app{i}',displayName=str(i)) for i in range(27)]],sample().metrics)
        self.assertEqual(core.slot_map(s,1)[0],(0,0,2,2))
        self.assertEqual(len(core.slot_map(s,1)),21)
        self.assertEqual(core.slot_map(core.PhoneLayout(list(s),5),1)[0],(0,0,4,4))
        changed=deepcopy(s)
        for _ in range(20):changed[1].append(changed[2].pop())
        device.check_restore(s,changed)
        changed[1].append(changed[2].pop())
        with self.assertRaises(ValueError):device.check_restore(s,changed)
    def test_stack_without_grid_size_is_fixed(self):
        s=sample()
        s[1][0]=dict(iconType='custom',elements=[dict(widgetIdentifier='weather')])
        changed=deepcopy(s)
        changed[1][0],changed[1][5]=changed[1][5],changed[1][0]
        with self.assertRaises(ValueError):device.check_restore(s,changed)
