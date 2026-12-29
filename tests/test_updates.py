import io,tempfile,json,unittest
from pathlib import Path
from unittest.mock import patch
import updates

class Updates(unittest.TestCase):
    def test_order(self):
        self.assertGreater(updates.version('0.1.0'),updates.version('0.0.99'))
        with self.assertRaises(ValueError):updates.version('0.0.30/other')
    def test_unsigned(self):
        with self.assertRaises(Exception):
            updates.verify(dict(payload='e30=',signature='AAAA'))
    def test_tampered(self):
        with patch.object(updates.platform,'machine',return_value='arm64'),tempfile.TemporaryDirectory() as d,patch.object(updates,'request',return_value=io.BytesIO(b'fake')):
            with self.assertRaisesRegex(ValueError,'checksum'):
                updates.stage(Path(d)/'AoSorter.app',dict(platform='mac-'+updates.mac_arch(),version='0.0.31',size=4,sha256='a'*64))
            self.assertFalse(list(Path(d).iterdir()))
    def test_feedback(self):
        with patch.object(updates,'request') as request:
            for text in [' '*30,' 123456789 ','x'*2001,None]:
                self.assertFalse(updates.feedback(text))
            request.assert_not_called()
