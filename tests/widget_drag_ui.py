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
 for ch in ['USB:iPad','Network:iPhone']:
  from test_tablet import sample,icon
  a._state=sample() if ch.endswith("iPad") else [[],[dict(gridSize="small",iconType="custom")]*2+[icon(i) for i in range(16)],[icon(i) for i in range(16,40)],[icon(41)]]
  a._channel=ch;a._key="test";a._ios="27";d=a._view();s=a._state
  ev('d=>show(d)',d)
  p.click('#many')
  p.wait_for_timeout(400)
  print(ch,ev("[$('packing').options[0].textContent,screenSlots(1),plan[1].length]"),flush=True)
  assert ev("$('packing').options[0].textContent")==('左夹右四' if d['tablet'] else '左夹右三')
  if d['tablet']:
   assert ev('[pageColumns(1),pageColumns(2),screenSlots(1)]')==[4,5,20]
   assert ev('Array.from(document.querySelectorAll(".screen .grid"),el=>getComputedStyle(el).gridTemplateColumns.split(" ").length)')==[4,5,5]
  def check():
   p.wait_for_function("$('busy').hidden")
   p.wait_for_timeout(180)
   assert not errors,errors
   out=a._target(ev("({style:'scenes',keep:!!scenePlan?.keep,pages:plan,...visibility()})"))
   assert core.inventory(out)==core.inventory(s)
   state=core.with_geometry(s,out)
   portrait=core.slot_maps(state)
   assert ev('JSON.stringify(activeGrid())')==__import__('json').dumps(core.preview_grids(state),separators=(',',':'))
   for page,grid in portrait.items():
    assert ev('i=>pageSlots(i)',page)==[list(c) for c in grid]
   if d['tablet']:
    p.click('#rotatePad')
    for page,grid in portrait.items():
     assert ev('i=>pageSlots(i)',page)==[list(c) for c in core.landscape_slots(state,page,grid)]
    p.click('#rotatePad')
  def blank(i,j,to):
   el=p.locator(f'[data-app-slot="{i},{j}"]')
   dest=p.locator(f'.screen .grid[data-page="{to}"]')
   box=dest.bounding_box()
   el.drag_to(dest,target_position={'x':int(box['width']*.88),'y':int(box['height']*.92)})
   check()
  ev("scenePlan={keep:true,pages:plan,names:plan.map(()=>'' )};render()")
  initial=ev('plan')
  j=ev("plan[2].findIndex(k=>app(k).canDock)")
  k=ev("plan[1].findIndex(k=>app(k).canDock)")
  if not d['tablet']:
   p.locator(f'[data-slot="2,{j}"]').drag_to(p.locator(f'[data-slot="1,{k}"]'))
   check()
   assert ev('plan[1]')[k]==initial[2][j],ev("$('note').textContent")
   blank(1,k,3)
   assert len(ev('plan[1]'))==len(initial[1])-1,ev("$('note').textContent")
  blank(2,j,1)
  assert ev('plan[1].at(-1)')==(initial[2][j] if d['tablet'] else initial[1][k]),ev("$('note').textContent")
  print('drag pass',ch,flush=True)
  # Reproduce a trailing widget at the last snapshot ordinal. No prior import.
  if d['tablet']:
   s[1].append(s[1].pop(4))
   d=a._view()
   ev('d=>show(d)',d)
   ev("scenePlan={keep:true,pages:plan,names:plan.map(()=>'' )};render()")
   check()
   for n in range(3):
    blank(1,4,3)
    assert ev("plan[1].length")==15-n,ev("$('note').textContent")
  def widgetDrop(selector,to):
   dest=p.locator(f'.screen .grid[data-page="{to}"]')
   box=dest.bounding_box()
   p.locator(selector).drag_to(dest,target_position={'x':int(box['width']*.88),'y':int(box['height']*.92)})
   check()
  end=ev("plan[1].findLastIndex(k=>!!app(k).widgetSpan)")
  key=ev('plan[1]')[end]
  ev("pageLocks.add(1);render()")
  widgetDrop(f'[data-widget="1,{end}"]',3)
  assert key in ev('plan[1]')
  ev("pageLocks.clear();render()")
  widgetDrop(f'[data-widget="1,{end}"]',3)
  assert ev('plan[3].at(-1)')==key,ev("$('note').textContent")
  if d['tablet']:assert ev("pageColumns(3)")==4
  p.click('#undo')
  assert key in ev('plan[1]')
  if d['tablet']:assert ev("pageColumns(3)")==5
  p.click('#redo')
  assert key in ev('plan[3]')
  p.locator('[data-widget="1,0"]').drag_to(p.locator('[data-slot="3,0"]'))
  check()
  assert ev("plan[3][0]")=='1-0'
  print("widget transfer, locks, history and swap pass",ch)
 browser.close()
