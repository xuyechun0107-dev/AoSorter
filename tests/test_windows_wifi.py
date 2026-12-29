"""Windows wireless fallback tests. Only synthetic endpoints and device sessions."""
import hashlib
import unittest
from types import SimpleNamespace
from unittest.mock import patch, AsyncMock
import device
from test_tablet import Link, Board

class Pictures(Board):
    async def get_icon_pngdata(self,bid):
        return b'\x89PNG'+self.l.udid.encode()

class Apps(Board):
    async def lookup(self,query):
        return {'test.app':dict(ApplicationType='User',CFBundleName=self.l.udid)}

class WindowsDiscovery(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.pad=Link('iPad13,16')
        self.phone=Link('iPhone13,3')
        self.ds=[SimpleNamespace(connection_type='Network',serial='phone')]
        self.seen=[]
        self.answers=[('phone-address',self.phone),('pad-address',self.pad)]
        async def browse(**kw):
            self.assertTrue(kw['only_paired'])
            self.seen.append(kw['udid'])
            for pair in self.answers:yield pair
        self.enterContext(patch.object(device,'_recent_wifi',{}))
        self.enterContext(patch.object(device,'list_devices',return_value=self.ds))
        self.mux=self.enterContext(patch.object(device,'create_using_usbmux',return_value=self.phone))
        self.enterContext(patch.object(device,'get_mobdev2_lockdowns',browse))
        self.direct=self.enterContext(patch.object(device,'create_using_mobdev2',return_value=self.pad))
        self.enterContext(patch.object(device,'_paired_network_ids',side_effect=AssertionError('Mac only')))
        self.enterContext(patch.object(device,'Board',Pictures))
        self.enterContext(patch('pymobiledevice3.services.installation_proxy.InstallationProxyService',Apps))

    async def test_picker_bonjour_usb_and_repeated_endpoints(self):
        self.ds.append(SimpleNamespace(connection_type='USB',serial='phone'))
        self.answers.append(('second-pad-address',self.pad))
        for link in (self.pad,self.phone):link.all_values['DeviceName']='Same'
        choices=await device.choices()
        self.assertEqual(len(choices),3)
        self.assertTrue(all(d['name']=='Same' for d in choices))
        self.assertTrue(choices[0]['value'].startswith('USB:'))
        selected=next(d['value'] for d in choices if d['value'].endswith(':iPad'))
        link,key=await device.connect(selected)
        self.assertIs(link,self.pad)
        self.assertIn(key,selected)

    async def test_wired_discovery_retries_and_rejects_unpaired(self):
        self.ds[:]=[SimpleNamespace(connection_type='USB',serial='phone')]
        calls=[]
        async def delayed(**kw):
            calls.append(kw)
            if len(calls)==2:yield 'reachable',self.phone
        with patch.object(device,'get_mobdev2_lockdowns',delayed):
            choices=await device.choices()
        self.assertEqual(len(calls),2)
        self.assertTrue(all(c['only_paired'] for c in calls))
        self.assertEqual([x['value'].split(':')[0] for x in choices],['USB','Network'])
        self.pad.paired=False
        self.answers=[('unpaired',self.pad)]
        self.assertEqual(await device.choices(),choices[:1])
        with self.assertRaisesRegex(device.ConnectionIssue,'missing'):
            await device.capture('Network')
        self.assertEqual(self.direct.await_count,0)
        self.phone.paired=False
        self.assertEqual(await device.choices(),[])
        with self.assertRaisesRegex(device.ConnectionIssue,'trust'):
            await device.capture('USB')

    async def test_ambiguous_mux_and_bonjour_never_read(self):
        with patch.object(device,'read',AsyncMock()) as read:
            with self.assertRaisesRegex(device.ConnectionIssue,'multiple'):
                await device.capture('Network')
            read.assert_not_awaited()

    async def test_missing_pad_capture_icons_and_apps(self):
        state,key,*_=await device.capture('Network:iPad')
        self.assertEqual(state.metrics['cols'],5)
        self.assertEqual(key,hashlib.sha256(b'pad').hexdigest())
        self.assertIn('test.app',await device.icons('Network:iPad',key,['test.app']))
        self.assertEqual((await device.installed('Network',key))['test.app']['displayName'],'pad')
        self.assertEqual(self.direct.await_count,2)
        self.direct.assert_awaited_with(hostname='pad-address',udid='pad')
        self.assertEqual(self.seen,[None])
        self.mux.assert_awaited_once_with(serial='phone',connection_type='Network',autopair=False)
        self.assertFalse(self.pad.writes or self.phone.writes)

    async def test_iphone_missing_duplicate_addresses_and_relocation(self):
        self.ds.clear()
        self.answers.append(('phone-other',self.phone))
        link,key=await device.connect('Network:iPhone')
        self.assertIs(link,self.phone)
        self.direct.side_effect=ConnectionRefusedError()
        self.answers=[('moved',self.phone)]
        self.assertEqual(await device.connect('Network',key),(link,key))
        self.assertEqual(self.seen,[None,'phone'])
        self.assertEqual(device._recent_wifi[key][2],'moved')

    async def test_multiple_close_both(self):
        other=Link('iPad14,1')
        other.udid='other'
        self.pad.close=AsyncMock()
        other.close=AsyncMock()
        self.answers.append(('another',other))
        with self.assertRaisesRegex(device.ConnectionIssue,'multiple'):
            await device.connect('Network:iPad')
        self.pad.close.assert_awaited_once()
        other.close.assert_awaited_once()
        self.assertFalse(device._recent_wifi)

    async def test_wrong_identity_and_usb_never_falls_back(self):
        key=hashlib.sha256(b'elsewhere').hexdigest()
        with self.assertRaises(device.ConnectionIssue):await device.connect('USB:iPad',key)
        self.assertEqual(self.seen,[])
        with self.assertRaises(device.ConnectionIssue):await device.connect('Network:iPad',key)
        self.mux.return_value=self.pad
        with self.assertRaisesRegex(device.ConnectionIssue,'trust'):
            await device.connect('Network',hashlib.sha256(b'phone').hexdigest())
        self.assertFalse(device._recent_wifi)

    async def test_lost_mux_and_unpaired(self):
        self.ds.clear()
        self.pad.paired=False
        with self.assertRaisesRegex(device.ConnectionIssue,'trust'):await device.connect('Network:iPad')
        with patch.object(device,'list_devices',side_effect=ConnectionRefusedError()):
            with self.assertRaisesRegex(device.ConnectionIssue,'transport'):await device.connect('Network:iPad')
        self.assertEqual(self.seen,[None])
