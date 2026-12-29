from tempfile import TemporaryDirectory
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch, AsyncMock, MagicMock
from types import SimpleNamespace
import main,device,updates
from pymobiledevice3.exceptions import StartServiceError,PasswordRequiredError,UserDeniedPairingError

class Diagnostics(TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.enterContext(patch.object(device,'HOME',self.root/'Backups'))
        self.api=main.API()

    def test_discovery_and_retry(self):
        self.enterContext(patch.object(device,'_bonjour_devices',AsyncMock()))
        self.enterContext(patch.object(device,'_paired_network_devices',return_value={}))
        d=SimpleNamespace(connection_type='USB',serial='fixture')
        l=MagicMock(paired=False,close=AsyncMock())
        l.__aenter__.return_value=l
        with patch.object(device,'list_devices',return_value=[d]) as ls,patch.object(device,'create_using_usbmux',return_value=l) as pair,patch.object(device,'read') as read,patch.object(device,'installed',side_effect=PermissionError()),patch.object(device,'store_metadata',side_effect=ConnectionError()):
            self.assertEqual(self.api.load('Network')['issue'],'missing')
            ls.return_value=[d,d]
            self.assertEqual(self.api.load('USB')['issue'],'multiple')
            ls.return_value=[d]
            self.assertEqual(self.api.load('USB')['issue'],'trust')
            for error,code in [(PasswordRequiredError(),'locked'),(UserDeniedPairingError(),'trust'),(TimeoutError(),'timeout'),(ConnectionRefusedError(),'transport'),(PermissionError(),'access')]:
                pair.side_effect=error
                self.assertEqual(self.api.load('USB')['issue'],code)
            pair.side_effect=None
            l.paired=True;l.udid=d.serial;l.all_values={'ProductType':'iPhone15,1'};l.product_version='18'
            read.side_effect=StartServiceError('com.apple.springboardservices','ServiceProhibited')
            self.assertEqual(self.api.load('USB')['issue'],'service')
            read.side_effect=None;read.return_value=main.demo()
            r=self.api.load('USB')['data']
            self.assertTrue(r['libraryError'] and r['storeError'])

    def test_recovery_preserves_files(self):
        for name in ['Settings','Categories','StoreGenres']:
            p=self.root/(name+'.sqlite3')
            contents=b'bad file'*200
            p.write_bytes(contents)
            a=main.API()
            self.assertTrue(a.load('demo')['data']['recovery'])
            with patch.object(device,'capture') as read:
                self.assertEqual(a.load('USB')['issue'],'storage')
                read.assert_not_called()
            self.assertFalse(a.retry_storage()['ok'])
            self.assertEqual(p.read_bytes(),contents)
            p.unlink()
            self.assertTrue(a.retry_storage()['ok'])
            self.assertFalse(a.load('demo')['data']['recovery'])

    def test_architecture(self):
        for cpu,arch,other in [('arm64','arm64','x64'),('x86_64','x64','arm64')]:
            with patch.object(updates.platform,'machine',return_value=cpu):
                self.assertEqual(updates.mac_arch(),arch)
                updates.check_channel({'platform':'mac-'+arch})
                for wrong in ('windows-x64','mac-'+other):
                    with self.assertRaises(ValueError):updates.check_channel({'platform':wrong})
