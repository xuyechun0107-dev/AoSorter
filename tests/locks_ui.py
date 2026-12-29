from tempfile import TemporaryDirectory
from pathlib import Path
import sys
from playwright.sync_api import sync_playwright
import main,device
with TemporaryDirectory() as tmp,sync_playwright() as pw:
 device.HOME=Path(tmp)/'Backups'
 a=main.API()
 a._state=main.demo();a._channel='USB';a._key='mock';a._ios='18'
 b=pw.chromium.launch(channel='msedge' if sys.platform=='win32' else 'chrome')
 p=b.new_page(viewport={'width':1530,'height':860})
 p.set_default_timeout(3500)
 errors=[]
 p.on('pageerror',lambda e:errors.append(str(e)))
 for fn in ['validate_edit','save_settings','arrange']:p.expose_function(fn,getattr(a,fn))
 p.set_content(main.html())
 ev=p.evaluate
 ev("d=>{window.pywebview={api:{pictures:()=>({ok:true,data:{icons:{},tones:{}}}),validate_edit,save_settings,arrange}};return show(d)}",a._view())
 def generate():
    p.click('#generate')
    p.wait_for_function("$('busy').hidden")
    assert not errors,errors
    assert not ev('pending'),p.inner_text('#note')
    a._target(ev("({style:'scenes',pages:plan,keep:!!scenePlan?.keep,...visibility()})"))
 p.select_option('#home','auto')
 # Leave an unlocked third page after grouping system apps.
 p.select_option('#limit','6')
 generate()
 p.click('#one')
 p.click('.stage .lockControl button')
 assert ev('pageLocks.has(1)')
 p.click('#many')
 p.click('.screen[data-page="2"] .lockControl button')
 before=ev('plan')
 p.select_option('#packing','pairs')
 p.select_option('#favoriteOrder','low')
 generate()
 assert ev('plan.slice(1,3)')==before[1:3]
 assert ev('plan.slice(3)')!=before[3:]
 p.screenshot(path='build/locks.png')
 p.click('#compare')
 assert not p.locator('.lockControl button').count()
 p.click('#compare')
 p.click('.screen[data-page="2"] .lockControl button')
 p.click('#undo')
 assert ev('pageLocks.has(2)')
 p.click('#redo')
 assert not ev('pageLocks.has(2)')
 p.click('#modes button:nth-child(4)')
 generate()
 assert ev('plan[1]')==before[1]
 p.click('#reset')
 assert not ev('pageLocks.size')
 assert not errors,errors
 print('LOCK_OK')
