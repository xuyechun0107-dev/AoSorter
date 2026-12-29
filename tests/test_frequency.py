import sqlite3
from contextlib import closing
import struct
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch
import frequency


class Activity(unittest.TestCase):
    def test_source_and_counts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/'sync').mkdir()
            stream=root/'streams/restricted/App.InFocus/remote/example'
            stream.mkdir(parents=True)
            with closing(sqlite3.connect(root/'sync/sync.db')) as db, db:
                db.execute('create table DevicePeer(device_identifier text,platform int,model text)')
                db.execute("insert into DevicePeer values('example',2,'build')")
            now=time.time()-978307200-1
            for i,(t,on) in enumerate([(now,1),(now,1),(now-2,0),(now-29*86400,1)]):
                event=b'\x10\x01\x18'+bytes([on])+b'\x21'+struct.pack('<d',t)+b'\x32\x03app'
                (stream/str(i)).write_bytes(b'SEGB'+bytes(36)+event+struct.pack('<IId',8+len(event),1,t))
            self.assertEqual(frequency.read_activity(root,'build',{'app'}),{'app':1})
            with self.assertRaisesRegex(ValueError,'未找到'):
                frequency.read_activity(root,'other',{'app'})

    def test_access_errors(self):
        for error,reason in [(PermissionError(),'拒绝'),(sqlite3.OperationalError(),'数据库')]:
            with patch.object(frequency,'read_activity',side_effect=error):
                with self.assertRaisesRegex(ValueError,reason):
                    frequency.estimate('build',set())
