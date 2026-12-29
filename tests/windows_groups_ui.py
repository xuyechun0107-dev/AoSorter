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
 from test_widget_grid import icon,pad,widget
 import scenes
 a._channel='USB:iPad';a._key='fixture';a._ios='27'
 for mode,groups in [('rows',[(0,5)]),('pairs',[(0,2),(2,3)])]:
  a._state=s=pad([[],[icon(42)],[icon(i) for i in range(24)]])
  d=a._view()
  keys=core.layout(s)[2]
  for j,k in enumerate(keys):d['items'][k]['sceneCat']=['开发','社交','影音','游戏'][j//6]
  opts=dict(keep=True,packing=mode,fav=keys[:4]+keys[6:8],freq={},cats={},scenes=[],pins=[])
  r=scenes.build(s,d['items'],opts)
  ev('d=>show(d)',d)
  ev("r=>{scenePlan=r;plan=r.pages;switchView(true);render()}",r)
  p.wait_for_timeout(300)
  for j,width in groups:
   expected=ev('plan')
   row=expected[2]
   row[j:j+width],row[j+5:j+5+width]=row[j+5:j+5+width],row[j:j+width]
   def loc(i):return p.locator(f'[data-folder="2,{i}"]')
   loc(j).drag_to(loc(j+5))
   p.wait_for_function("$('busy').hidden")
   p.wait_for_timeout(180)
   assert ev('plan')==expected,(errors,ev("$('note').textContent"))
   assert core.inventory(scenes.materialize_scene(s,dict(pages=expected)))==core.inventory(s)
   print(mode,width,'drag OK')
 stack=widget('large')|dict(elements=[dict(widgetIdentifier='weather'),dict(widgetIdentifier='calendar')])
 a._state=s=pad([[],[widget('small'),widget('medium'),stack]+[icon(i) for i in range(17)],[icon(i) for i in range(17,47)]])
 ev("d=>show(d)",a._view())
 ev("scenePlan={keep:true,pages:plan,names:plan.map(()=>'')};switchView(true);render()")
 p.wait_for_timeout(300)
 assert ev("screenSlots(1)===20 && screenSlots(2)===30")
 expected=ev('plan')
 expected[1][3],expected[2][0]=expected[2][0],expected[1][3]
 p.locator('[data-slot="2,0"]').drag_to(p.locator('[data-slot="1,3"]'))
 p.wait_for_function("$('busy').hidden")
 p.wait_for_timeout(200)
 assert ev('plan')==expected,ev("$('note').textContent")
 assert scenes.materialize_scene(s,dict(pages=expected))[1][:3]==s[1][:3]
 assert not errors,errors
 print('full iPad stack exchange OK')
 browser.close()
