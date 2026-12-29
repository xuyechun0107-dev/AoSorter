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
 from test_widget_grid import pad,widget,icon
 from copy import deepcopy
 import json
 stack=widget('large')|dict(elements=[dict(elementType='files',configuration=b'fixture-a'),dict(containerBundleIdentifier='com.apple.reminders',configuration=b'fixture-b')],options={'rotate':True})
 first=widget('small')|dict(elementType='shortcuts',configuration=b'fixture-c')
 s=pad([[],[first,icon(1),stack,icon(2)],[icon(3),icon(4)],[icon(i) for i in range(10,35)]])
 snapshot=deepcopy(s)
 a._state=s;a._channel='USB:iPad';a._key='fixture';a._ios='27'
 ev('d=>show(d)',a._view())
 ev("scenePlan={keep:true,pages:plan,names:plan.map(()=>'')};switchView(true);render()")
 p.wait_for_timeout(300)
 def verify(expected):
  p.wait_for_function("$('busy').hidden")
  p.wait_for_timeout(200)
  assert not errors,errors
  assert ev('plan')==expected,(ev('plan'),p.inner_text('#note'))
  target=a._target(ev("({style:'scenes',keep:!!scenePlan.keep,pages:plan,...visibility()})"))
  assert core.inventory(target)==core.inventory(snapshot)
  for i,row in enumerate(expected):
   for j,k in enumerate(row):
    x,y=map(int,k.split('-'))
    assert core.raw(target[i][j])==core.raw(snapshot[x][y])
  assert ev('JSON.stringify(activeGrid())')==json.dumps(core.slot_maps(core.with_geometry(s,target)),separators=(',',':'))
 def drag(src,dest,blank=False):
  t=p.locator(dest)
  box=t.bounding_box()
  p.locator(src).drag_to(t,target_position={'x':int(box['width']*.86),'y':int(box['height']*.91)} if blank else None)
 expected=ev('plan')
 drag('[data-widget="1,0"]','[data-widget="1,2"]')
 expected[1][0],expected[1][2]=expected[1][2],expected[1][0]
 verify(expected)
 drag('[data-widget="1,0"]','[data-slot="1,1"]')
 expected[1][0],expected[1][1]=expected[1][1],expected[1][0]
 verify(expected)
 drag('[data-widget="1,1"]','.screen .grid[data-page="3"]',True)
 verify(expected)
 print('capacity rejection',p.inner_text('#note'),flush=True)
 drag('[data-widget="1,1"]','.screen .grid[data-page="2"]',True)
 expected[2].append(expected[1].pop(1))
 verify(expected)
 assert ev('pageColumns(2)===4')
 drag('[data-widget="1,1"]','[data-widget="2,2"]')
 expected[1][1],expected[2][2]=expected[2][2],expected[1][1]
 verify(expected)
 p.click('#undo')
 expected[1][1],expected[2][2]=expected[2][2],expected[1][1]
 verify(expected)
 p.click('#redo')
 expected[1][1],expected[2][2]=expected[2][2],expected[1][1]
 verify(expected)
 print('same and cross-page stack swaps, capacity, undo, redo and raw config PASS')
 browser.close()
