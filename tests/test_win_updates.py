import base64, hashlib, io, json, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import updates
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.exceptions import InvalidSignature


def envelope(key, item):
    raw=json.dumps(item,ensure_ascii=False).encode()
    return dict(payload=base64.b64encode(raw).decode(),
                signature=base64.b64encode(key.sign(raw)).decode())


class WindowsUpdates(unittest.TestCase):
    def setUp(self):
        self.key=Ed25519PrivateKey.generate()
        self.enterContext(patch.object(updates,'PUBLIC_KEY',self.key.public_key().public_bytes_raw()))
        self.item=dict(platform='windows-x64',version='0.0.35',size=3,
                       sha256=hashlib.sha256(b'abc').hexdigest(),notes={'en':'Example'},
                       filename='AoSorter-0.0.35-Windows-x64-Setup.exe')
        self.tmp=Path(self.enterContext(tempfile.TemporaryDirectory()))

    def test_verify_and_fixed_url(self):
        with patch.object(updates.sys,'platform','win32'),patch.object(updates,'request') as req:
            req.return_value=io.BytesIO(json.dumps(envelope(self.key,self.item)).encode())
            self.assertEqual(updates.latest(),self.item)
            req.assert_called_once_with('/updates/windows-x64.json')
            req.return_value=io.BytesIO(b'abc')
            self.assertEqual(updates.stage_windows(self.item,self.tmp).read_bytes(),b'abc')
            req.assert_called_with('/updates/'+self.item['filename'],timeout=45)

    def test_bad_signature(self):
        with self.assertRaises(InvalidSignature):
            updates.windows_release(envelope(Ed25519PrivateKey.generate(),self.item))

    def test_metadata(self):
        for field,v in [('platform','mac-arm64'),('platform','mac-x64'),('filename','../Setup.exe'),
                        ('filename','https://example.invalid/file'),('size',True),
                        ('size',updates.LIMIT+1),('notes','oops'),('version','0.0.35/other')]:
            with self.subTest(field=field),self.assertRaises(ValueError):
                updates.windows_release(envelope(self.key,dict(self.item,**{field:v})))

    def test_redirect(self):
        with self.assertRaises(ValueError):
            updates.NoRedirect().redirect_request(None,None,None,None,None,'https://example.invalid')

    def test_download_failure(self):
        for chunk in (b'a',b'abcd',b'abx',OSError('offline')):
            with patch.object(updates,'request') as req:
                if isinstance(chunk,bytes):req.return_value=io.BytesIO(chunk)
                else:req.side_effect=chunk
                with self.assertRaises((ValueError,OSError)):
                    updates.stage_windows(self.item,self.tmp)
                self.assertEqual(list(self.tmp.iterdir()),[])

    @unittest.skipUnless(updates.sys.platform=='win32','Windows')
    def test_downgrade_and_changed_release(self):
        with patch.dict(updates.os.environ,LOCALAPPDATA=str(self.tmp)), \
             patch.object(updates.sys,'executable',str(self.tmp/'Programs/AoSorter/AoSorter.exe')), \
             patch.object(updates.sys,'frozen',True,create=True), \
             patch.object(updates,'latest',return_value=self.item), \
             patch.object(updates.subprocess,'Popen') as run:
            for current,offer in [('0.0.35',self.item),('0.0.36',self.item),
                                  ('0.0.34',dict(self.item,sha256='0'*64))]:
                with self.assertRaises(ValueError):
                    updates.install_windows(current,offer)
            run.assert_not_called()
