import unittest,tempfile,plistlib
from pathlib import Path
from unittest.mock import patch,AsyncMock
import device
from core import *

def icon(n):return dict(bundleIdentifier=str(n),displayName='样例'+str(n))
class LayoutTests(unittest.TestCase):
 def setUp(self):
  self.s=[[icon(0)],[{'iconType':'custom'},icon(1)],[icon(2),icon(3),icon(4)]]
  self.p=layout(self.s)
 def test_identity(self):self.assertEqual(self.s,materialize(self.s,self.p))
 def test_versions(self):
  for v,w in [('0.0.1','0.0.2'),('0.0.99','0.1.0'),('0.99.99','1.0.0')]:self.assertEqual(bump(v),w)
  self.assertEqual(bump('0.0.1','major'),'1.0.0')
 def test_swap(self):
  self.p[2].reverse()
  self.assertEqual(materialize(self.s,self.p)[2],self.s[2][::-1])
 def test_protection(self):
  for i,j in [(0,0),(1,0)]:
   a=layout(self.s)
   a[i][j],a[2][0]=a[2][0],a[i][j]
   with self.assertRaises(ValueError):materialize(self.s,a)
 def test_duplicate(self):
  self.p[2][0]=self.p[2][1]
  with self.assertRaises(ValueError):materialize(self.s,self.p)
 def test_folder(self):
  self.p[2]=[dict(name='影音',members=['2-0','2-1']),'2-2']
  a=materialize(self.s,self.p)
  self.assertEqual(inventory(a),inventory(self.s))
  with tempfile.TemporaryDirectory() as d,patch.object(device,'HOME',Path(d)):
   n=device.save('a',self.s)
   self.assertEqual(device.restore_target('a',n,a),self.s)
   with self.assertRaises(ValueError):device.restore_target('b',n,a)
   a[2].pop()
   with self.assertRaises(ValueError):device.restore_target('a',n,a)
 def test_category(self):
  self.assertEqual(category('微信',''),'社交')
  self.assertEqual(category('爱奇艺',''),'影音')

class FakeBoard:
 def __init__(self,l):self.l=l
 async def __aenter__(self):return self
 async def __aexit__(self,*a):pass
 async def set_icon_state(self,s):self.l.append(s)
 async def get_icon_state(self):return self.l[-1]
class Session(list):
 async def __aenter__(self):return self
 async def __aexit__(self,*a):pass
class Writes(unittest.IsolatedAsyncioTestCase):
 async def test_verified_write(self):
  a=[[icon(0)],[icon(1),icon(2)]]
  b=[a[0],a[1][::-1]]
  l=Session([a])
  with tempfile.TemporaryDirectory() as d,patch.object(device,'HOME',Path(d)),patch.object(device,'Board',FakeBoard),patch.object(device,'connect',AsyncMock(return_value=(l,'a'))):
   await device.commit('Network','a',a,b)
   self.assertEqual(l,[a,b])
   with self.assertRaises(ValueError):await device.commit('Network','a',a,b)
   self.assertEqual(l,[a,b])
   self.assertEqual(device.restore_target('a',device.backups('a')[1],b),a)
   self.assertEqual(device.read_backup('a',device.backups('a')[0]),b)
   await device.commit('Network','a',b,a)
   self.assertEqual(l,[a,b,a])

 async def test_prune_only_after_success(self):
  a=[[icon(0)],[icon(1),icon(2)]]
  b=[a[0],a[1][::-1]]
  l=Session([a])
  with tempfile.TemporaryDirectory() as d,patch.object(device,'HOME',Path(d)),patch.object(device,'Board',FakeBoard),patch.object(device,'connect',AsyncMock(return_value=(l,'a'))),patch.object(device.asyncio,'sleep',AsyncMock()):
   device.set_retention('a',5)
   for _ in range(6):device.save('a',a,True)
   with patch.object(FakeBoard,'set_icon_state',AsyncMock(side_effect=RuntimeError())):
    with self.assertRaises(ValueError):await device.commit('USB','a',a,b)
   self.assertEqual(len(device.backups('a')),7)
   await device.commit('USB','a',a,b)
   self.assertEqual(len(device.backups('a')),5)
   self.assertEqual(device.restore_target('a',device.backups('a')[1],b),a)
   self.assertEqual(device.read_backup('a',device.backups('a')[0]),b)

class DockWrites(unittest.IsolatedAsyncioTestCase):
 async def test_dock_change_backup_and_restore(self):
  old=[[icon(i) for i in range(4)],[icon(5),icon(6)]]
  pages=layout(old)
  pages[0][1],pages[1][0]=pages[1][0],pages[0][1]
  new=materialize(old,dict(style='scenes',pages=pages))
  self.assertEqual(new[0][1],icon(5))
  session=Session([old])
  with tempfile.TemporaryDirectory() as d,patch.object(device,'HOME',Path(d)),patch.object(device,'Board',FakeBoard),patch.object(device,'connect',AsyncMock(return_value=(session,'a'))),patch.object(device.asyncio,'sleep',AsyncMock()):
   await device.commit('USB','a',old,new)
   restored=device.restore_target('a',device.backups('a')[1],new)
   await device.commit('USB','a',new,restored)
   self.assertEqual(session,[old,new,old])

 def test_invalid_dock(self):
  state=[[icon(i) for i in range(4)],[icon(5),icon(6),icon(7)]]
  for pages in [[['0-0','0-1','0-2','0-3','1-0'],['1-1','1-2']],
                [['0-0','0-1','0-2',dict(name='Group',members=['0-3','1-0'])],['1-1','1-2']]]:
   with self.assertRaises(ValueError):materialize(state,dict(style='scenes',pages=pages))

 def test_dock_may_shrink(self):
  state=[[icon(i) for i in range(4)],[icon(5)]]
  for n in range(5):
   dock,home=layout(state)
   new=materialize(state,dict(style='scenes',pages=[dock[:n],home+dock[n:]]))
   self.assertEqual(len(new[0]),n)
   self.assertEqual(inventory(new),inventory(state))
   validate_dock(new[0],state[0])

class BackupPhases(unittest.IsolatedAsyncioTestCase):
 async def test_pair_and_restore_visibility(self):
  a=[[icon(1)],[icon(2),icon(3)]]
  b=[[icon(1)],[icon(2)]]
  session=Session([a])
  with tempfile.TemporaryDirectory() as d,patch.object(device,'HOME',Path(d)),patch.object(device,'Board',FakeBoard),patch.object(device,'connect',AsyncMock(return_value=(session,'a'))),patch.object(device.asyncio,'sleep',AsyncMock()):
   await device.commit('USB','a',a,b,visibility=(device.inventory_id(a),device.inventory_id(b)))
   after,before=device.backups('a')
   self.assertIn('_auto_after_',after)
   self.assertIn('_auto_before_',before)
   self.assertTrue(all(device.automatic(n) for n in [after,before]))
   self.assertEqual(device.restore_target('a',before,b),a)
   self.assertEqual(device.restore_target('a',after,a),b)
   await device.commit('USB','a',b,a,visibility=(device.inventory_id(b),device.inventory_id(a)))
   self.assertEqual([device.read_backup('a',n) for n in device.backups('a')],[a,b,b,a])

 async def test_write_failures(self):
  a=[[icon(0)],[icon(1),icon(2)]]
  b=[a[0],a[1][::-1]]
  session=Session([a])
  with tempfile.TemporaryDirectory() as d,patch.object(device,'HOME',Path(d)),patch.object(device,'Board',FakeBoard),patch.object(device,'connect',AsyncMock(return_value=(session,'a'))),patch.object(device.asyncio,'sleep',AsyncMock()):
   with patch.object(device,'save',side_effect=OSError()):
    with self.assertRaises(OSError):await device.commit('USB','a',a,b)
   self.assertEqual(session,[a])
   with patch.object(device,'read',AsyncMock(side_effect=[a,a,a])):
    with self.assertRaises(ValueError):await device.commit('USB','a',a,b)
   self.assertEqual(len(device.backups('a')),1)
   original=device.save
   def save(*args,**kwargs):
    if kwargs.get('phase')=='after':raise OSError('full')
    return original(*args,**kwargs)
   with patch.object(device,'save',save),patch.object(device,'prune') as prune:
    msg=await device.commit('USB','a',b,a)
    self.assertIn('勿重复写入',msg)
    prune.assert_not_called()
   self.assertEqual(session,[a,b,a])
   self.assertTrue(all('_auto_before_' in n for n in device.backups('a')))
