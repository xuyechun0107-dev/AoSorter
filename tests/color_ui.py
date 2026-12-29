from pathlib import Path
from tempfile import TemporaryDirectory
from playwright.sync_api import sync_playwright
import main,sys
from core import inventory,materialize
with TemporaryDirectory() as tmp,sync_playwright() as pw:
 main.device.HOME=Path(tmp)/'Backups'
 a=main.API()
 from test_tablet import sample,icon
 b=pw.chromium.launch(channel='msedge' if sys.platform=='win32' else 'chrome')
 p=b.new_page(viewport={'width':1440,'height':860})
 p.set_default_timeout(4500)
 errors=[]
 p.on('pageerror',lambda e:errors.append(str(e)))
 p.expose_function('arrange',a.arrange)
 p.expose_function('savePrefs',a.save_settings)
 p.set_content(main.html())
 ev=p.evaluate
 for pad in (False,True):
  s=sample() if pad else []
  s[:]=[[icon(101)],[icon(102)],[icon(i) for i in range(17)]]
  a._channel='USB';a._key=str(pad);a._ios='18';a._state=s
  def read():
   ev("""d=>{window.pywebview={api:{pictures:()=>({ok:true,data:{icons:{},tones:Object.fromEntries(Array.from({length:16},(_,i)=>['2-'+i,i<10?[40,500]:[700,[750,500,270][Math.floor((i-10)/2)]]]))}}),arrange,save_settings:window.savePrefs}};return show(d)}""",a._view())
  read()
  assert p.input_value('#firstColor')=='auto' and p.input_value('#colorPacking')=='none'
  p.select_option('#packing','pairs')
  p.select_option('#favoriteOrder','za')
  p.click('#modes button:nth-child(4)')
  assert p.is_hidden('#packing') and p.is_visible('#colorPacking')
  assert p.is_hidden('#favoriteOrder') and p.is_visible('#firstColor')
  p.select_option('#firstColor','蓝色')
  p.select_option('#colorPacking','colors')
  assert p.is_disabled('#favoriteOrder')
  ev('saving')
  def verify():
   p.click('#generate')
   p.wait_for_function("scenePlan?.packing==='colors'&&!pending")
   assert ev('plan[2].map(k=>k.name||k)')==['浅蓝','正蓝','深蓝','大红','大红','2-16']
   assert inventory(materialize(s,ev("({style:'scenes',keep:true,pages:plan})")))==inventory(s)
  verify()
  ev("fav.add('2-1');fav.add('2-2')")
  ev('generate()')
  assert inventory(a._target(ev('writePlan()')))==inventory(s)
  assert ev('plan[2].map(k=>k.name||k)')==['浅蓝','正蓝','深蓝','大红','2-1','2-2','大红','2-16']
  read()
  assert p.input_value('#colorPacking')=='colors' and p.input_value('#firstColor')=='蓝色'
  verify()
  keys=ev("plan[2].map(k=>k.members||k)")
  for lang in main.LANGS:
   p.select_option('#language',lang)
   assert p.locator('#firstColor option').all_text_contents()==[main.tr(lang,k) for k in ['默认渐变']+[c+'色' for c in '红橙黄绿青蓝紫粉黑灰白']]
   assert p.locator('#colorPacking option').all_text_contents()==[main.tr(lang,k) for k in ('全部平铺','同色入夹')]
   labels=[main.tr(lang,k) for k in ('浅蓝','正蓝','深蓝','大红','大红')]
   assert ev('plan[2].map(k=>k.name||k)')==labels+['2-16']
   assert ev('plan[2].map(k=>k.members||k)')==keys
  p.select_option('#language','zh')
  p.select_option('#colorPacking','none')
  ev("fav.add('2-15')")
  ev('generate()')
  assert inventory(a._target(ev('writePlan()')))==inventory(s)
  assert ev("plan[2][0]==='2-10' && plan[2].at(-1)==='2-16'")
  assert ev('plan[2]')==[k for group in keys for k in ([group] if isinstance(group,str) else group)]
  assert ev("plan[2].length===17&&plan[2].every(k=>typeof k==='string')")
  p.click('#modes button:first-child')
  assert p.is_hidden('#firstColor')
  assert p.is_enabled('#favoriteOrder') and p.input_value('#favoriteOrder')=='za'
  assert p.input_value('#packing')=='pairs' and p.is_hidden('#colorPacking')
  ev('saving')
 assert not errors,errors
 print('Phone and tablet color packing, settings, flat layout and inventory OK')
