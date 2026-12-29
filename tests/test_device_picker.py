import hashlib,unittest
from types import SimpleNamespace
from unittest.mock import patch,AsyncMock
from test_tablet import Link
import device

class Picker(unittest.IsolatedAsyncioTestCase):
    async def test_same_name_two_phones(self):
        mux=[SimpleNamespace(serial=s,connection_type='USB') for s in ('a','b')]
        async def open_device(serial,connection_type,autopair):
            self.assertFalse(autopair)
            link=Link('iPhone')
            link.all_values['DeviceName']='My phone'
            link.udid=serial
            return link
        with patch.object(device,'_bonjour_devices',AsyncMock()),patch.object(device,'_recent_wifi',{}),patch.object(device,'_paired_network_devices',return_value={}),patch.object(device,'list_devices',AsyncMock(return_value=mux)),patch.object(device,'create_using_usbmux',open_device):
            choices=await device.choices()
            self.assertEqual([d['name'] for d in choices],['My phone']*2)
            self.assertNotEqual(choices[0]['value'],choices[1]['value'])
            for d in choices:
                link,key=await device.connect(d['value'])
                self.assertEqual(hashlib.sha256(link.udid.encode()).hexdigest(),key)
                self.assertIn(key,d['value'])
            mux[:]=[m for m in mux if m.serial!=link.udid]
            with self.assertRaises(ValueError):await device.connect(d['value'])

    async def test_bonjour_while_usb_connected(self):
        phone=Link('iPhone')
        phone.all_values['DeviceName']='Phone'
        phone.udid='abc'
        phone.close=AsyncMock()
        async def stream(**kwargs):
            self.assertTrue(kwargs['only_paired'])
            yield 'host',phone
            yield 'host',phone
        ds=[SimpleNamespace(serial='abc',connection_type='USB')]
        with patch.object(device,'_recent_wifi',{}),patch.object(device,'list_devices',AsyncMock(return_value=ds)),patch.object(device,'create_using_usbmux',AsyncMock(return_value=phone)),patch.object(device,'get_mobdev2_lockdowns',stream),patch.object(device,'_paired_network_devices',return_value={}):
            found=await device.choices()
            self.assertEqual([x['value'].split(':')[0] for x in found],['USB','Network'])
            self.assertEqual(found[0]['value'].split(':')[1],found[1]['value'].split(':')[1])
            self.assertEqual(phone.close.await_count,2)
            with patch.object(device,'create_using_mobdev2',AsyncMock(return_value=phone)) as wifi:
                await device.connect(found[1]['value'])
                wifi.assert_awaited_once_with(hostname='host',udid='abc')
            with patch.object(device,'_bonjour_devices',AsyncMock(side_effect=PermissionError)):
                self.assertEqual(await device.choices(),found[:1])

    async def test_ambiguous_generic_wifi(self):
        with patch.object(device,'choices',AsyncMock(return_value=[dict(value='Network:a'),dict(value='Network:b')])) as discover:
            with self.assertRaisesRegex(device.ConnectionIssue,'multiple'):
                await device.capture('Network')
