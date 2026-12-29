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
 from test_tablet import sample,icon
 for pad in (False,True):
  a._key='fixture';a._channel='USB:iPad' if pad else 'USB:iPhone';a._ios='27'
  s=sample() if pad else core.PhoneLayout([[],[dict(gridSize='small',iconType='custom'),icon(0),icon(1)],[],[icon(2)]],5)
  s[2]=[dict(listType='folder',displayName='Tools',iconLists=[[icon(i) for i in range(101,104)]]),icon(105)]
  a._state=s
  ev("d=>show(d)",a._view())
  ev("scenePlan={keep:true,pages:plan,names:plan.map(()=>'')};switchView(true);render()")
  p.wait_for_timeout(300)
  before=ev('plan')
  for locked in (True,False):
   p.click('.screen[data-page="1"] .lockControl button')
   assert ev('pageLocks.has(1)')==locked
   p.click('[data-folder="2,0"]')
   box=p.locator('.screen .grid[data-page="1"]').bounding_box()
   x,y=box['x']+box['width']*.88,box['y']+box['height']*.92
   panel=p.locator('#folderPanel').bounding_box()
   p.hover('[data-member="0"]')
   p.mouse.down()
   p.mouse.move(panel['x']-24,y,steps=12)
   p.mouse.move(x,y,steps=12)
   assert ev("$('folderLayer').classList.contains('outside')")
   p.mouse.up()
   p.wait_for_function("$('busy').hidden")
   p.wait_for_timeout(220)
   assert not errors,errors
   print(a._channel,locked,ev("[scenePlan.keep,$('note').textContent,plan[1].at(-1)]"),flush=True)
   if locked:
    assert ev("scenePlan.keep && $('note').textContent.includes('解锁')") and ev('plan')==before
    ev('closeFolder()')
   else:
    assert ev("!scenePlan.keep && plan[1].at(-1)==='2-0:0' && membersOf(plan[2][0]).length===2")
    assert ev('plan[1].slice(0,-1)')==before[1]
    target=a._target(ev("({style:'scenes',keep:scenePlan.keep,pages:plan,...visibility()})"))
    assert core.inventory(target)==core.inventory(s)
    assert target[1][:-1]==s[1] and target[1][-1]==icon(101)
 browser.close()
