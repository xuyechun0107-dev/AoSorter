import hashlib
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock,patch
import device


class WifiDiscovery(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.enterContext(patch.object(device,'_recent_wifi',{}))
        self.enterContext(patch.object(device,'list_devices',return_value=[]))
        self.ids=self.enterContext(patch.object(device,'_paired_network_ids',return_value={'pad'}))
        self.pad=SimpleNamespace(paired=True,udid='pad',all_values={'ProductType':'iPad13,16'},close=AsyncMock())
        async def discover(**kwargs):
            self.assertEqual(kwargs['udid'],None if device.sys.platform=='win32' else 'pad')
            self.assertTrue(kwargs['only_paired'])
            yield 'endpoint',self.pad
        self.enterContext(patch.object(device,'get_mobdev2_lockdowns',discover))

    async def test_missing_pad_and_reconnect(self):
        link,key=await device.connect('Network:iPad')
        self.assertIs(link,self.pad)
        self.assertEqual(key,hashlib.sha256(b'pad').hexdigest())
        with patch.object(device,'create_using_mobdev2',return_value=self.pad) as reconnect:
            self.assertEqual(await device.connect('Network',key),(link,key))
            reconnect.assert_awaited_once_with(hostname='endpoint',udid='pad')
            self.pad.udid='other'
            with self.assertRaises(device.ConnectionIssue):await device.connect('Network',key)
            self.pad.close.assert_awaited_once()

    async def test_no_guessing(self):
        for channel in ['USB:iPad','Network']:
            with self.assertRaises(device.ConnectionIssue):await device.connect(channel)
        self.ids.assert_not_called()
        if device.sys.platform=='win32':
            async def two(**kwargs):
                yield 'first',self.pad
                yield 'second',SimpleNamespace(paired=True,udid='other',all_values=self.pad.all_values,close=AsyncMock())
            self.enterContext(patch.object(device,'get_mobdev2_lockdowns',two))
        self.ids.return_value={'pad','other'}
        with self.assertRaises(device.ConnectionIssue):await device.connect('Network:iPad')

    async def test_wrong_family_and_unpaired(self):
        with self.assertRaises(device.ConnectionIssue):await device.connect('Network:iPhone')
        self.pad.paired=False
        with self.assertRaises(device.ConnectionIssue):await device.connect('Network:iPad')
        self.assertFalse(device._recent_wifi)
