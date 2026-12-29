"""Exercise the opt-in store button with temporary preferences and mock Apple data."""
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest.mock import patch, Mock
from playwright.sync_api import sync_playwright
import main,device

with TemporaryDirectory() as tmp, patch.object(device,'HOME',Path(tmp)/'Backups'), sync_playwright() as pw:
    api=main.API()
    api._state=main.demo()
    api._state[2][1]=dict(bundleIdentifier='org.example.trial',displayName='XYZ')
    api._channel='USB'
    api._key='test'
    api._ios='18'
    api._confirm=Mock(side_effect=ValueError('操作已取消'))
    api._apple.lookup=Mock(return_value=({'org.example.trial':(6014,42)}, False))
    browser=pw.chromium.launch(channel='msedge' if __import__('sys').platform=='win32' else 'chrome',headless=True)
    page=browser.new_page(viewport={'width':1010,'height':720})
    page.set_default_timeout(5000)
    errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.expose_function('complete',api.complete_store)
    page.expose_function('prefs',api.save_settings)
    page.expose_function('arrange',api.arrange)
    page.set_content(main.html())
    page.evaluate("""d=>{
        window.pywebview={api:{pictures:()=>({ok:true,data:{icons:{},tones:{}}}),
           complete_store:complete, save_settings:prefs, arrange}}
        return show(d)
    }""",api._view())
    assert page.evaluate("app('2-1').source==='未识别'&&$('completeStore').offsetWidth>0")
    page.click('#completeStore')
    page.wait_for_function("$('note').textContent.includes('操作已取消')")
    api._apple.lookup.assert_not_called()
    api._confirm.side_effect=None
    page.click('#completeStore')
    page.wait_for_function("app('2-1').source==='商店分类' && $('note').textContent.includes('补全 1 款')")
    assert page.evaluate("pending && $('apply').disabled && groupFor('2-1')==='影音娱乐'")
    page.click('#generate')
    page.wait_for_function("!pending && !!scenePlan")
    assert not errors,errors
    assert api._apple.lookup.call_count==1
    browser.close()
    print('Store completion, cancellation, pending preview and compact grouping passed')
