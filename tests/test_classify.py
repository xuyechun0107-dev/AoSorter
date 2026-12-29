import json,plistlib,tempfile,unittest
from pathlib import Path
from unittest.mock import patch,AsyncMock
import classify,main

class Classification(unittest.TestCase):
 def test_priorities(self):
  for bid,folder,store,manual,want in [
    ('com.openai.chat','游戏',{'genre':6007},'摄影','摄影'),
    ('com.openai.chat','游戏',{'genre':6007},None,'AI 助手'),
    ('com.openai.chat.clone','游戏',{'genre':6015},None,'财务'),
    ('org.sample','银行金融',{},None,'财务'),
    ('org.sample','文件夹',{},None,'其他')]:
   self.assertEqual(classify.decide('Example',bid,folder,store,manual)['cat'],want)
 def test_purpose(self):
  r=classify.decide('Example','org.app',store=dict(genre=6007,description='A knowledge base to take notes and organize bookmarks'))
  self.assertEqual(r['cat'],'知识管理')
  self.assertEqual(classify.decide('Surge','org.other',store=dict(genre=6012,title='Dating & Chat'))['cat'],'社交')
  self.assertTrue(classify.decide('Example LAN Test','local.app')['review'])
 def test_filter_metadata(self):
  m=dict(genreId='6014',itemName='Game',private='private',softwareVersionBundleId='org.game')
  self.assertNotIn('private',classify.parse_store(plistlib.dumps(m),'org.game'))
  self.assertFalse(classify.parse_store(m,'org.other'))
  self.assertFalse(classify.parse_store(b'bad','org.app'))
 def test_verified_lookup(self):
  with patch('classify.urllib.request.urlopen') as url:
   url.return_value.__enter__.return_value.read.return_value=json.dumps({'results':[dict(trackId=42,bundleId='wrong')]}).encode()
   with self.assertRaises(ValueError):classify.lookup_description('org.example',42)
 def test_persistence(self):
  x=dict(bundleIdentifier='com.openai.chat',displayName='ChatGPT')
  y=dict(bundleIdentifier='example',displayName='Other')
  s=[[],[dict(listType='folder',displayName='游戏',iconLists=[[x,y]])]]
  with tempfile.TemporaryDirectory() as d,patch.object(main.device,'HOME',Path(d)/'Backups'),patch.object(main.device,'capture',new_callable=AsyncMock) as capture,patch.object(main.device,'store_metadata',new_callable=AsyncMock,side_effect=TimeoutError):
   capture.return_value=(s,'phoneA','18','build')
   a=main.API()
   old=a.load('USB')['data']
   self.assertTrue(old['storeError'])
   self.assertEqual(old['items']['1-0:1']['source'],'原文件夹')
   self.assertTrue(a.remember(old['token'],'1-0:0','办公')['ok'])
   capture.return_value=([[],[y,x]],'phoneA','18','build')
   b=main.API()
   fresh=b.load('Network')['data']
   self.assertEqual(fresh['items']['1-1']['cat'],'办公')
   self.assertFalse(b.remember(old['token'],'1-1','游戏')['ok'])
   self.assertFalse(b.remember(fresh['token'],'1-1','任意值')['ok'])
   capture.return_value=([[],[y,x]],'phoneB','18','build')
   self.assertEqual(main.API().load('USB')['data']['items']['1-1']['cat'],'AI 助手')
   self.assertTrue(b.remember(fresh['token'],'1-1',None)['ok'])
   capture.return_value=(s,'phoneA','18','build')
   self.assertEqual(main.API().load('USB')['data']['items']['1-0:0']['cat'],'AI 助手')
