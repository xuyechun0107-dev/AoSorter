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
 for ch in ['test:iPad','test:iPhone']:
  from test_tablet import icon
  from test_tablet import metrics
  stack=dict(gridSize='small',iconType='custom',elements=[dict(containerBundleIdentifier='com.apple.'+k) for k in ('weather','reminders','Maps')])
  s=[[],[stack]+[icon(i) for i in range(9)],[icon(i) for i in range(10,30)]]
  if ch.endswith('iPad'):s=core.TabletLayout(s,core.tablet_metrics(metrics()))
  a._state=s
  a._channel=ch.replace('test','Network');a._key=ch.split(':')[1];a._ios='27'
  d=a._view()
  p.select_option('#channel',d['channel'])
  ev('d=>show(d)',d)
  p.click('#many')
  p.wait_for_timeout(400)
  print(ch,ev("[$('packing').options[0].textContent,screenSlots(1),plan[1].length]"),flush=True)
  assert ev("$('packing').options[0].textContent")==('左夹右四' if d['tablet'] else '左夹右三')
  def checked():
   p.wait_for_function("$('busy').hidden")
   p.wait_for_timeout(150)
   assert not errors,errors
   return a._target(ev("({style:'scenes',keep:!!scenePlan?.keep,pages:plan,...visibility()})"))
  stack=ev("plan[1].find(k=>app(k).children.length>1&&app(k).widgetSpan)")
  assert stack
  j=ev("k=>plan[1].indexOf(k)",stack)
  original_stack=s[1][j]
  widget=p.locator(f'[data-widget="1,{j}"]')
  widget.click()
  p.locator('.cutWidget').first.click()
  assert checked()[1][j]['elements']==original_stack['elements'][1:]
  assert not p.locator('#apply').is_disabled()
  p.click('#undo')
  assert checked()==s
  p.click('#redo')
  assert len(checked()[1][j]['elements'])==len(original_stack['elements'])-1
  p.click('#undo')
  if not p.locator('#shelf').is_visible():p.click('#shelfToggle')
  widget.drag_to(p.locator('#shelf'))
  assert original_stack not in checked()[1],ev("$('note').textContent")
  assert ev("k=>parked.has(k)",stack)
  if d['tablet'] and len(ev("plan[1].filter(k=>app(k).widgetSpan)"))==0:assert ev("pageColumns(1)")==5
  dest=p.locator('.screen .grid[data-page="1"]')
  box=dest.bounding_box()
  p.locator(f'[data-parked="{stack}"]').drag_to(dest,target_position={'x':int(box['width']*.87),'y':int(box['height']*.92)})
  assert original_stack in checked()[1],ev("$('note').textContent")
  assert not ev("k=>parked.has(k)",stack)
  ev("reset()")
  widget.click()
  p.click('#deleteWidget')
  assert original_stack not in checked()[1]
  assert not ev("k=>parked.has(k)",stack)
  p.click('#undo')
  assert checked()==s
  ev("pageLocks.add(1);render()")
  widget.click()
  assert not p.locator('#deleteWidget,.cutWidget,#parkWidget').count()
  ev("pageLocks.clear();render()")
  for key in ev("plan[1].filter(k=>app(k).widgetSpan)"):
   ev("k=>editWidget(k,'park')",key)
   checked()
  if d['tablet']:assert ev("pageColumns(1)")==5
  ev("generate()")
  assert not any(core.is_widget(x) for row in checked() for x in row)
  assert not errors
  print('shelf, stack cut, undo, redo, drag back, delete, locks, reflow OK',ch,flush=True)
 browser.close()
