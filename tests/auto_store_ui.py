"""Click through authorization, incremental reads and opt-out with fake devices."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import AsyncMock, Mock, patch
from playwright.sync_api import sync_playwright
from i18n import LANGS
import device,main


with ExitStack() as ctx:
    temp=ctx.enter_context(TemporaryDirectory())
    ctx.enter_context(patch.object(device,'HOME',Path(temp)/'Backups'))
    def icon(i):
        return dict(bundleIdentifier=f'org.fake.app{i}',displayName=f'Demo {i}')
    state=[[icon(0)],[icon(1),icon(2)], [icon(3)]]
    ctx.enter_context(patch.object(device,'capture',AsyncMock(side_effect=lambda ch:(deepcopy(state),'test','18','build'))))
    ctx.enter_context(patch.object(device,'installed',AsyncMock(return_value={})))
    ctx.enter_context(patch.object(device,'store_metadata',AsyncMock(return_value={})))
    ctx.enter_context(patch('urllib.request.urlopen',side_effect=AssertionError('unexpected network')))
    api=main.API()
    api._confirm=Mock()
    api._apple.lookup=Mock(return_value=({'org.fake.app1':(6014,1)},False))
    executor=ctx.enter_context(ThreadPoolExecutor(max_workers=1))
    pw=ctx.enter_context(sync_playwright())
    browser=pw.chromium.launch(channel='msedge' if __import__('sys').platform=='win32' else 'chrome',headless=True)
    ctx.callback(browser.close)
    p=browser.new_page(viewport=dict(width=1010,height=720),offline=True)
    errors=[]
    p.on('pageerror',lambda e:errors.append(str(e)))
    p.set_default_timeout(5500)
    p.expose_function('readPhone',lambda *args:executor.submit(api.load,*args).result())
    p.expose_function('toggleAuto',api.set_store_auto)
    p.expose_function('markCategory',api.remember)
    p.expose_function('savePrefs',api.save_settings)
    p.set_content(main.html())
    p.evaluate("""d=>{
        window.pywebview={api:{load:readPhone,set_store_auto:toggleAuto,remember:markCategory,
           pictures:()=>({ok:true,data:{icons:{},tones:{}}}),save_settings:savePrefs}}
        return show(d)
    }""",api.load('demo')['data'])
    assert p.locator('#autoStore').is_hidden()
    def read(ch):
        p.select_option('#channel',ch)
        p.click('#load')
        p.wait_for_function("ch=>data.channel===ch && $('busy').hidden",arg=ch)
    read('USB')
    assert api._confirm.call_count==1
    assert p.get_attribute('#autoStore','aria-checked')=='true'
    assert p.locator('#completeStore').is_hidden()
    assert p.evaluate("app('1-0').cat==='游戏' && $('autoStoreStatus').textContent.includes('自动补全 1')")
    for lang in LANGS:
        p.select_option('#language',lang)
        assert p.evaluate("""()=>{const e=$('autoStore'), s=e.querySelector('span'), i=e.querySelector('i')
          return e.offsetHeight>0 && e.scrollWidth<=e.clientWidth+1 && s.getBoundingClientRect().right<i.getBoundingClientRect().left}"""),lang
    p.select_option('#language','zh')
    p.evaluate("choose(1,1)")
    p.select_option('#cat','其他')
    p.wait_for_function("app('1-1').source==='手动指定'")
    read('Network')
    api._apple.lookup.assert_called_with({'org.fake.app3':0})
    assert p.evaluate("app('1-1').source==='手动指定' && app('1-1').cat==='其他'")
    assert api._confirm.call_count==1
    p.click('#autoStore')
    p.wait_for_function("$('autoStore').getAttribute('aria-checked')==='false'")
    read('USB')
    assert api._apple.lookup.call_count==2 and api._confirm.call_count==1
    assert p.locator('#completeStore').is_visible()
    api._confirm.side_effect=ValueError('操作已取消')
    p.click('#autoStore')
    p.wait_for_function("$('note').textContent.includes('操作已取消')")
    assert api._apple.lookup.call_count==2
    api._confirm.side_effect=None
    api._apple.lookup.return_value=({'org.fake.app3':(6010,3)},False)
    p.click('#autoStore')
    p.wait_for_function("$('autoStore').getAttribute('aria-checked')==='true'")
    assert api._apple.lookup.call_count==3
    assert p.evaluate("app('2-0').cat==='出行' && pending && $('apply').disabled")
    read('Network')
    assert api._apple.lookup.call_count==3 and api._confirm.call_count==3
    assert p.locator('#autoStore').is_visible() and p.locator('#autoStoreStatus').is_hidden()
    assert not errors,errors
    print('Automatic consent, desktop reads, manual choice, re-enable, cache, nine switch translations passed')
