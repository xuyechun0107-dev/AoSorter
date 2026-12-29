import main,device,sys,tempfile,core
from playwright.sync_api import sync_playwright
from pathlib import Path
with tempfile.TemporaryDirectory() as tmp,sync_playwright() as pw:
 device.HOME=Path(tmp)/'Backups'
 def fail(*a,**kw):raise AssertionError('read only')
 device.commit=fail
 a=main.API()
 a._auto_on_read=lambda *x:None
 browser=pw.chromium.launch(channel='msedge' if sys.platform=='win32' else 'chrome')
 p=browser.new_page(viewport=dict(width=1700,height=920))
 ev=p.evaluate
 p.set_default_timeout(5000)
 errors=[]
 p.on('pageerror',lambda x:errors.append(str(x)))
 p.expose_function('validate',a.validate_edit)
 p.expose_function('savePrefs',a.save_settings)
 p.expose_function('arrange',a.arrange)
 p.set_content(main.html())
 ev("window.pywebview={api:{pictures:()=>({ok:true,data:{icons:{},tones:{}}}),arrange,validate_edit:window.validate,save_settings:window.savePrefs}};true")
 from test_tablet import sample
 from copy import deepcopy
 a._state=s=sample()
 s[1],s[2]=s[2],s[1]
 a._key='fixture';a._channel='Network';a._ios='27'
 device.save('fixture',sample(),True)
 for method in ('backup_list','backup_limit','preview_backup'):
  p.expose_function(method,getattr(a,method))
 ev("d=>{Object.assign(window.pywebview.api,{backup_list,backup_limit,preview_backup});$('channel').value='Network';return show(d)}",a._view())
 ev("scenePlan={keep:true,pages:plan,names:plan.map(()=>'')};switchView(true);render()")
 p.wait_for_timeout(300)
 def widths(selector):
  return ev("sel=>[...document.querySelectorAll(sel)].map(el=>getComputedStyle(el).gridTemplateColumns.split(' ').length)",selector)
 assert widths('.screen .grid')==[5,4,5]
 assert ev("[screenSlots(1),screenSlots(2),screenSlots(3)]")==[30,20,30]
 assert all(x in p.inner_text('#status') for x in ['Wi-Fi','4×6','5×6'])
 before=ev('plan')
 for locked in (True,False):
  p.click('.screen[data-page="2"] .lockControl button')
  assert ev('pageLocks.has(2)')==locked
  dest=p.locator('.screen .grid[data-page="2"]')
  box=dest.bounding_box()
  p.locator('[data-app-slot="3,0"]').drag_to(dest,target_position={'x':int(box['width']*.88),'y':int(box['height']*.92)})
  p.wait_for_function("$('busy').hidden")
  p.wait_for_timeout(250)
  print(locked,p.inner_text('#note'),flush=True)
  if locked:assert ev('plan')==before
  else:
   assert ev('plan[2]')==before[2]+[before[3][0]]
   assert ev('plan[3]')==before[3][1:]
   assert widths('.screen .grid')==[5,4,5]
   out=a._target(ev("({style:'scenes',keep:scenePlan.keep,pages:plan,...visibility()})"))
   assert out[2][:5]==s[2][:5] and core.inventory(out)==core.inventory(s)
 p.click('#history')
 p.wait_for_selector('.backupScreen')
 assert widths('.backupGrid')==[4,5,5],widths('.backupGrid')
 assert p.is_enabled('#restore')
 target=device.restore_target('fixture',device.backups('fixture')[0],s)
 assert core.inventory(target)==core.inventory(s) and target==sample()
 assert a._previewed_backup[1]==core.digest(target)
 assert not errors,errors
 print('live 5/4/5, backup 4/5/5, reconciled grid and inventory verified')
 browser.close()
