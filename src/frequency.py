"""Optional Mac-only local activity estimate, never persisted."""
from pathlib import Path
from contextlib import closing
import struct,sqlite3,re,time
from collections import Counter

def estimate(build,apps):
 try:
  return read_activity(Path.home()/'Library/Biome',build,apps)
 except PermissionError as exc:
  raise ValueError('macOS 拒绝读取本机活动记录。请检查 AoSorter 的完全磁盘访问权限，授权后重启 AoSorter。') from exc
 except FileNotFoundError:
  raise ValueError('本机未找到对应的活动记录，请检查设备同步状态。') from None
 except sqlite3.Error as exc:
  code=getattr(exc,'sqlite_errorname','SQLite')
  raise ValueError(f'本机活动数据库读取失败（{code}），请检查读取权限或稍后重试。') from None

def read_activity(root,build,apps):
 # Check read access separately so SQLite cannot mask a permission error.
 with (root/'sync/sync.db').open('rb'):pass
 with closing(sqlite3.connect((root/'sync/sync.db').as_uri()+'?mode=ro',uri=True)) as db:
  peers=db.execute('select device_identifier from DevicePeer where platform=2 and model=?',(build,)).fetchall()
 if not peers:raise ValueError('未找到对应系统版本的同步设备。')
 if len(peers)!=1:raise ValueError('无法区分同步来源，请改用手动常用标记')
 events=set(); total=0
 for p in (root/'streams/restricted/App.InFocus/remote'/peers[0][0]).iterdir():
  if not p.is_file():continue
  b=p.read_bytes()
  if b[:4]!=b'SEGB':continue
  a=0
  for n in range(1,len(b)//16):
   j,flag,t=struct.unpack_from('<IId',b,-16*n)
   if j<=a or j+32>len(b)-16*n:break
   v=b[40+a:32+j];a=(j+3)//4*4
   if flag!=1:continue
   total+=1
   m=re.search(rb'\x10\x01\x18([\x00\x01])\x21(.{8})\x32(.)',v,re.S)
   if not m or abs(struct.unpack('<d',m[2])[0]-t)>0.01:continue
   key=v[m.end():m.end()+m[3][0]].decode('utf8','ignore')
   if key in apps:events.add((t+978307200,key,m[1][0]))
 cutoff=time.time()-28*86400
 return Counter(key for t,key,on in events if on and cutoff<=t<=time.time())
