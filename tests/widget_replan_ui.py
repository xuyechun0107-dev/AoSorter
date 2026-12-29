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
 from test_widget_grid import pad,icon,widget
 for tablet in (True,False):
  folder=dict(listType='folder',displayName='Test',iconLists=[[icon(1),icon(2)]])
  s=[[],[widget('small'),folder,icon(3),icon(4)],[icon(i) for i in range(5,22)]]
  a._state=pad(s) if tablet else s
  a._channel='USB';a._key='test';a._ios='27'
  ev('d=>show(d)',a._view())
  p.click('#many')
  def drag(x,y):
   p.locator(x).drag_to(p.locator(y))
   p.wait_for_function("$('busy').hidden")
   p.wait_for_timeout(200)
  drag('[data-widget="1,0"]','[data-folder="1,1"]')
  assert ev('plan[1][1]')=='1-0',ev("$('note').textContent")
  p.click('#undo')
  assert ev('plan[1][0]')=='1-0'
  p.click('#redo')
  assert ev('plan[1][1]')=='1-0'
  drag('[data-folder="1,0"]','[data-widget="1,1"]')
  assert ev('plan[1][0]')=='1-0'
  drag('[data-widget="1,0"]','[data-slot="2,2"]')
  assert ev("plan[2][2]")=='1-0'
  ev('generate()')
  assert ev("plan[2][2]")=='1-0',ev("$('note').textContent")
  assert ev("plan.flat().filter(x=>x==='1-0').length===1")
  ev('reset()')
  ev("parkIcons(['1-2'])")
  def folder_check(n):
   req=ev('writePlan()')
   assert req['pages'][-1][-1]['name']=='需手动隐藏'
   assert not req['hidden']
   assert p.locator('[data-manual-hide]').count()==1
   target=a._target(req)
   assert core.inventory(target)==core.inventory(a._state)
   assert len(target[-1][-1]['iconLists'][0])==n
  folder_check(1)
  ev("parkIcons(['1-3'])")
  folder_check(2)
  ev("pageLocks.add(plan.length-1);render()")
  assert ev("visiblePages().length===plan.length+1")
  folder_check(2)
  ev("pageLocks.clear();render()")
  ev('generate()')
  folder_check(2)
  capacity=30 if tablet else 24
  s=[[],[widget('small'),icon(1),icon(1),icon(2)],[icon(i+5) for i in range(capacity)]]
  a._state=pad(s) if tablet else s
  a._installed={'org.test.99':icon(99)}
  ev('d=>show(d)',a._view())
  assert ev('libraryKeys.length')==1
  ev("editWidget('1-0','park')")
  ev("parkIcons(['1-2','1-3'])")
  req=ev('writePlan()')
  assert req['parkedWidgets']==['1-0'] and req['hidden']==['1-2'],req
  assert len(req['pages'])==4 and len(req['pages'][2])==capacity
  assert req['pages'][3][0]['members']==['1-3']
  assert len(a._target(req))==4
  a._installed={}
  assert not errors,errors
  print('widget and shelf OK',tablet)
 browser.close()
