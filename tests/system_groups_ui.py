"""System categories in the inspector, saved preferences and folder planning."""
from pathlib import Path
from tempfile import TemporaryDirectory
from playwright.sync_api import sync_playwright
import main,device,core
from test_tablet import metrics

with TemporaryDirectory() as tmp,sync_playwright() as pw:
 device.HOME=Path(tmp)/'Backups'
 browser=pw.chromium.launch(channel='msedge' if __import__('sys').platform=='win32' else 'chrome',headless=True)
 for tablet in [False,True]:
  a=main.API()
  a._auto_on_read=lambda *x:None
  state=main.demo()
  if tablet:
   state=core.TabletLayout(state,core.tablet_metrics(metrics()))
   state[1].insert(0,dict(gridSize='small',iconType='custom'))
  a._key='ipad' if tablet else 'iphone'
  a._channel='Network'
  a._state=state
  a._ios='27'
  d=a._view()
  p=browser.new_page(viewport=dict(width=1500,height=900))
  p.set_default_timeout(6000)
  errors=[]
  p.on('pageerror',lambda e:errors.append(str(e)))
  p.set_content(main.html())
  for k in ['save_settings','arrange','remember','validate_edit']:
   p.expose_function(k,getattr(a,k))
  ev=p.evaluate
  ev("d=>{window.pywebview={api:{save_settings,arrange,remember,validate_edit,pictures:()=>({ok:true,data:{icons:{},tones:{}}})}};return show(d)}",d)
  assert ev("$('home').value==='keep'")
  for mode in ('compact','detailed'):
   p.click(f'[data-mode="{mode}"]')
   assert ev("systemCategories.every(c=>[...$('groups').children].some(e=>e.innerText.includes(c)))")
   ev("choose(2,0)")
   assert ev("systemCategories.every(c=>[...$('cat').options].some(o=>o.value===c))")
   for choice in (*core.SYSTEM_CATEGORIES,'办公'):
    p.select_option('#cat',choice)
    p.wait_for_function("c=>app('2-0').cat===c&&$('busy').hidden",arg=choice)
    saved=main.API()._prefs.get(a._key)
    assert saved[main.classify.identity(core.identity_key(state[2][0]))]==choice
   photo=2 if tablet else 1
   ev(f"choose(1,{photo})")
   p.select_option('#cat','办公')
   p.wait_for_function("n=>app('1-'+n).cat==='办公'&&$('busy').hidden",arg=photo)
   assert main.API()._prefs.get(a._key)[main.classify.identity(core.identity_key(state[1][photo]))]=='办公'
   ev("choose(2,0)")
  p.select_option('#cat','系统工具')
  p.wait_for_function("app('2-0').cat==='系统工具'&&$('busy').hidden")
  saved=main.API()._prefs.get(a._key)
  assert saved[main.classify.identity(core.identity_key(state[2][0]))]=='系统工具'
  for packing in ('pairs','rows','mixed'):
   p.select_option('#packing',packing)
   p.select_option('#home','keep')
   p.click('#groupSystem')
   p.wait_for_function("scenePlan&&!pending&&$('busy').hidden")
   plan=ev('plan')
   top={x['autoName']:x['members'] for x in plan[1] if isinstance(x,dict)}
   assert set(top)==set(core.SYSTEM_CATEGORIES),top
   assert '2-0' in top['系统工具']
   assert all(f'1-{photo}' not in keys for keys in top.values())
   for category,keys in top.items():
    assert ev("ks=>ks.map(k=>app(k).cat)",keys)==[category]*len(keys)
   target=a._target(ev("({style:'scenes',keep:scenePlan.keep,pages:plan,...visibility()})"))
   assert core.inventory(target)==core.inventory(state)
  p.click('#modes button:nth-child(4)')
  p.select_option('#home','keep')
  p.click('#groupSystem')
  p.wait_for_function("scenePlan&&!pending&&$('busy').hidden")
  assert p.is_visible('#tops')
  for packing in ('colors','none'):
   p.select_option('#colorPacking',packing)
   for n in (3,0,1,2):
    p.select_option('#tops',str(n))
    ev("generate()")
    plan=ev('plan')
    assert [x['autoName'] for x in plan[1] if isinstance(x,dict) and x.get('autoName') in core.SYSTEM_CATEGORIES]==list(core.SYSTEM_CATEGORIES[:n]),plan[1]
    assert core.inventory(a._target(ev("({style:'scenes',keep:false,pages:plan,...visibility()})")))==core.inventory(state)
  assert not errors,errors
  print(a._key,'system categories, manual assignment, stored choice, three layouts passed')
  p.close()
 browser.close()
