import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from playwright.sync_api import sync_playwright
import main,device
with TemporaryDirectory() as tmp,sync_playwright() as pw:
 device.HOME=Path(tmp)/'Backups'
 a=main.API()
 a._state=main.demo();a._channel='USB';a._key='test';a._ios='18'
 old=main.demo()
 old[1].pop()
 device.save('test',old,True)
 old=main.demo()
 old[1][:3]=[dict(listType='folder',displayName='测试',iconLists=[old[1][:3]])]
 n=device.save('test',old,True)
 errors=[]
 b=pw.chromium.launch(channel='msedge' if __import__('sys').platform=='win32' else 'chrome')
 p=b.new_page(viewport={'width':1160,'height':760})
 p.set_default_timeout(3300)
 p.on('pageerror',lambda e:errors.append(str(e)))
 for method in ('backup','rename_backup','backup_list','backup_limit','preview_backup','remove_backups'):
    p.expose_function(method,getattr(a,method))
 async def apply(*args):return await asyncio.to_thread(a.apply,*args)
 p.expose_function('apply',apply)
 p.set_content(main.html())
 p.select_option('#channel','USB')
 ev=p.evaluate
 ev("""d=>{window.pywebview={api:{pictures:()=>({ok:true,data:{icons:{},tones:{}}}),backup,rename_backup,backup_list,backup_limit,preview_backup,remove_backups,apply:window.apply}};return show(d)}""",a._view())
 ev("plan[1].reverse();render()")
 before=ev('plan')
 p.click('#history')
 p.wait_for_selector('.backupScreen')
 assert p.locator('.backupScreen').count()==len(old)-1
 p.fill('#archiveLabel','通勤 <周一>')
 p.click('#archiveRename')
 p.wait_for_function('!archiveBusy')
 assert '通勤 <周一>' in p.inner_text('#archiveList')
 p.click('.backupTile[role=button]')
 assert '测试' in p.inner_text('#archiveChildren')
 p.screenshot(path='build/archive019.png')
 assert not p.is_disabled('#restore')
 p.locator('#archiveList button').last.click()
 p.wait_for_function("!archiveBusy")
 assert not p.is_disabled('#restore')
 assert '1' in p.inner_text('#archiveStatus')
 p.select_option('#archiveLimit','5')
 p.wait_for_function("!archiveBusy")
 assert device.retention('test')==5
 p.click('#archiveOlder')
 with patch.object(a,'_confirm',return_value=None):
    p.click('#archiveDelete')
    p.wait_for_function("!archiveBusy")
 assert device.backups('test')==[n]
 p.click('#archiveClose')
 assert ev('plan')==before
 p.click('#history')
 p.wait_for_selector('.backupScreen')
 assert p.input_value('#archiveLabel')=='通勤 <周一>'
 async def commit(channel,key,original,target):
    assert target==old
    device.save(key,original,True,phase='before');device.save(key,target,True,phase='after')
 with patch.object(a,'_confirm',return_value=None),patch.object(device,'commit',commit):
    p.click('#restore')
    p.wait_for_function("!archiveBusy")
 assert a._state==old and len(device.backups('test'))==3 and not errors,errors
 p.fill('#backupLabel','度假')
 p.click('#save')
 p.wait_for_function("!$('backupLabel').value")
 p.click('#history')
 p.wait_for_selector('.backupScreen')
 assert p.input_value('#archiveLabel')=='度假'
 p.click('#archiveOlder')
 assert n not in ev('checkedBackups()')
 p.locator('#archiveList button').filter(has_text='通勤').click()
 p.wait_for_function('!archiveBusy')
 p.fill('#archiveLabel','')
 p.click('#archiveRename')
 p.wait_for_function('!archiveBusy')
 assert n not in device.backup_labels('test')
 p.click('#archiveOlder')
 assert n in ev('checkedBackups()')
 assert not errors,errors
 print('Archive UI OK')
 b.close()
