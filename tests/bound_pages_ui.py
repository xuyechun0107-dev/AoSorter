"""Exercise category-linked pages on an isolated, simulated phone."""
from pathlib import Path
from tempfile import TemporaryDirectory
from playwright.sync_api import sync_playwright
from unittest.mock import patch
import main, classify, device

with TemporaryDirectory() as tmp, patch.object(device,'HOME',Path(tmp)/'Backups'),sync_playwright() as pw:
    phone='test-page-device'
    state=main.demo()
    entries=state[2]
    api=main.API()
    for i,c in enumerate(['开发','开发','办公','开发','开发','游戏']):
        api._prefs.set(phone,entries[i]['bundleIdentifier'],c)
    api._settings.save(phone,state,dict(pins=['2-0'],fav=['2-1'],home='auto',categoryMode='compact',
                                       scenes=[dict(name='开发',keys=['2-3'])]))
    browser=pw.chromium.launch(channel='msedge' if __import__('sys').platform=='win32' else 'chrome')
    errors=[]
    def start():
        api=main.API()
        api._channel='USB';api._key=phone;api._state=state;api._ios='18'
        api._manual=api._prefs.get(phone)
        p=browser.new_page(offline=True,viewport=dict(width=1010,height=720))
        p.on('pageerror',lambda e:errors.append(str(e)))
        p.set_default_timeout(5000)
        for name in ('remember','save_settings','arrange','set_language'):
            p.expose_function('mock_'+name,getattr(api,name))
        p.set_content(main.html(api._language))
        p.evaluate("""d=>{window.pywebview={api:{pictures:()=>({ok:true,data:{icons:{},tones:{}}}),remember:mock_remember,
           save_settings:mock_save_settings,arrange:mock_arrange,set_language:mock_set_language}};return show(d)}""",api._view())
        return p,p.evaluate
    def pages():
        return {s['name']:s['keys'] for s in ev('sceneMembers(sceneCandidates())')}
    def add(category):
        p.select_option('#newPage',category)
        p.click('#addScene')
        p.click('#finish')
    def remember(k,c):
        ev("k=>{let i=Number(k.split('-')[0]);choose(i,plan[i].indexOf(k))}",k)
        p.select_option('#cat',c)
        p.wait_for_function('([k,c])=>app(k).cat===c&&$("busy").hidden',arg=[k,c])
        ev('saving')
    p,ev=start()
    assert set(classify.CATEGORIES)<=set(ev("Array.from($('newPage').options,o=>o.value)"))
    assert '2-0' not in pages()['开发'] and {'2-1','2-3','2-4'}<=set(pages()['开发'])
    add('工作效率')
    assert '2-2' in pages()['工作效率'] and '2-1' not in pages()['工作效率']
    ev("setSceneMember(1,'2-1',true)")
    assert '2-1' in pages()['工作效率']
    ev("setSceneMember(0,'2-1',true)")
    assert '2-1' in pages()['开发']
    add('游戏')
    assert '2-5' in pages()['游戏']
    p.select_option('#newPage','自定义')
    p.fill('#sceneName','现场巡检')
    p.press('#sceneName','Enter')
    p.click('#finish')
    custom='custom:现场巡检'
    remember('2-1',custom)
    assert '2-1' not in pages()['开发'] and pages()['现场巡检']==['2-1'] and ev("fav.has('2-1')")
    p.click('#categoryMode button[data-mode=detailed]')
    remember('2-2',custom)
    assert set(pages()['现场巡检'])=={'2-1','2-2'}
    p.locator('#targets button').last.click()
    p.locator('#choices button[title="京东"]').first.click()
    assert '2-2' not in pages()['现场巡检']
    ev('saving')
    p.close()
    p,ev=start()
    assert pages()['现场巡检']==['2-1'] and ev("app('2-2').cat") == custom
    assert ev("fav.has('2-1')")
    p.locator('#targets button').last.click()
    p.fill('#search','现场巡检')
    assert p.locator('#choices button').count()==2
    p.locator('#choices button:not(.active)').first.click()
    p.fill('#search','支付宝')
    p.locator('#choices button').first.click()
    p.wait_for_function("app('2-3').cat==='custom:现场巡检' && $('busy').hidden")
    p.click('#finish')
    ev('generate()')
    assert ev("scenePlan.names.at(-1)==='现场巡检' && plan.at(-1).length===3")
    p.select_option('#language','en')
    p.wait_for_function("locale==='en'")
    assert '现场巡检' in p.locator('#targets').inner_text()
    p.locator('#targets button').last.click()
    p.click('#remove')
    ev('saving')
    p.close()
    p,ev=start()
    assert '现场巡检' not in pages() and ev("customKeys().includes('custom:现场巡检')")
    assert ev("app('2-1').cat") == custom
    add(custom)
    assert len(pages()['现场巡检'])==3
    remember('2-1','开发')
    assert '2-1' in pages()['开发'] and '2-1' not in pages()['现场巡检']
    ev("generate()")
    assert ev("plan[scenePlan.names.indexOf('开发')].includes('2-1')")
    assert not errors,errors
    browser.close()
    print('Old preset, detailed and broad pages, custom categories, overrides, favorites and reload OK')
