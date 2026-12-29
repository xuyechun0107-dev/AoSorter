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
 from test_tablet import icon
 a._key='mock';a._channel='USB:iPhone';a._ios='27'
 first=dict(gridSize='small',iconType='custom',elements=[dict(elementType='files')])
 second=dict(gridSize='small',iconType='custom',elements=[dict(elementType='shortcuts')])
 a._state=core.PhoneLayout([[],[second]+[icon(i) for i in range(16)]],6)
 key='widget-'+'a'*32
 a._widget_shelf={key:first}
 p.select_option('#channel',a._channel)
 ev("d=>show(d)",a._view())
 if not p.locator('#shelf').is_visible():p.click('#shelfToggle')
 p.locator(f'[data-parked="{key}"]').click()
 p.wait_for_function("$('busy').hidden")
 p.wait_for_timeout(200)
 row=ev('plan[1]')
 print(row.index(key),p.inner_text('#note'))
 assert len(row)==18 and row.index(key)<17 and ev('screenSlots(1)')==18
 out=a._target(ev("({style:'scenes',keep:!!scenePlan.keep,pages:plan,...visibility()})"))
 assert out[1][row.index(key)]==first and len(out)==2
 p.click('#undo')
 assert ev("k=>parked.has(k)",key)
 p.click('#redo')
 assert ev("plan[1]")==row
 assert not errors,errors
 print('iPhone 4x6 full page nearby placement and undo redo PASS')
 browser.close()
