"""Offline cross-locale smoke test. No phone access or real preference writes."""
from tempfile import TemporaryDirectory
from pathlib import Path
import sys
from playwright.sync_api import sync_playwright
from i18n import LANGS,tr
import main

with TemporaryDirectory() as temp, sync_playwright() as pw:
 main.device.HOME=Path(temp)/'Backups'
 a=main.API()
 demo=a.load('demo')['data']
 b=pw.chromium.launch(channel='msedge' if sys.platform=='win32' else 'chrome',headless=True)
 p=b.new_page(viewport={'width':1520,'height':870})
 p.set_default_timeout(8000)
 errors=[]
 p.on('pageerror',lambda e:errors.append(str(e)))
 p.expose_function('arrange',a.arrange)
 p.expose_function('saveLang',a.set_language)
 p.expose_function('validateEdit',a.validate_edit)
 ev=p.evaluate
 def load():
    p.set_content(main.html(main.API()._language))
    ev('d=>{window.pywebview={api:{arrange,set_language:saveLang,validate_edit:validateEdit}};return show(d)}',demo)
 def switch(lang):
    p.select_option('#language',lang)
    p.wait_for_function('lang=>locale===lang&&!languagePicker.disabled',arg=lang)
    assert main.API()._language==lang
 def check():
    metrics=ev("""()=>{
     const box=e=>e.getBoundingClientRect()
     const top=['undo','redo','language','channel','load','apply'].map(k=>box($(k)))
     const controls=[...document.querySelectorAll('body>header button,body>header select, .setting select, #newPage,#modes button,#addScene,.tools button,#dockTools button,#newScreen, #configScroll,aside,#shelf,#builder,.marks button, .archiveSide, #freqDialog, #folderPanel')]
     return [new Set(top.map(r=>r.top)).size,new Set(top.map(r=>r.height)).size,
       top[5].right<=innerWidth, controls.filter(e=>e.clientWidth&&e.scrollWidth>e.clientWidth+1).map(e=>[e.id||e.tagName,e.scrollWidth,e.clientWidth]),
       $('undo').textContent+$('redo').textContent]
    }""")
    assert metrics==[1,1,True,[],''],(lang,metrics)
    assert not errors,errors
 load()
 assert not p.locator('#folderLanguage').count()
 assert p.locator('#language option').count()==9
 p.select_option('#home','auto')
 p.click('#generate')
 p.wait_for_function("scenePlan!==null && $('busy').hidden")
 groups=ev("plan.flat().filter(x=>x.autoName)")
 assert groups
 before=ev("[past.length,changed(),plan.flat().map(x=>x.members||x),draft]")
 for lang in LANGS:
    switch(lang)
    assert p.locator('#load').inner_text()==tr(lang,'读取设备')
    assert ev("[past.length,changed(),plan.flat().map(x=>x.members||x),draft]")==before
    names=ev("plan.flat().filter(x=>x.autoName).map(x=>x.name)")
    assert names==[x['name'] if lang=='zh' else tr(lang,x['autoName']) for x in groups],(lang,names)
    assert ev("JSON.stringify(plan)===JSON.stringify(scenePlan.pages)")
    assert ev("document.documentElement.lang")==('zh-CN' if lang=='zh' else lang)
    for w,h in ((1520,870),(1010,720)):
        p.set_viewport_size(dict(width=w,height=h))
        ev("shelfOpen=false;switchView(false)")
        check()
        ev("shelfOpen=true;switchView(true)")
        check()
        if w==1010:
            overflow=ev("""()=>{
             const canvas=document.createElement('canvas').getContext('2d'),result=[]
             for(let e of document.querySelectorAll('body>header select, #settings select, #bundleName, #cat')) {
              if(!e.clientWidth)continue
              const style=getComputedStyle(e), room=e.clientWidth-parseFloat(style.paddingLeft)-parseFloat(style.paddingRight)
              canvas.font=style.font
              for(const s of e.options?[...e.options].map(o=>o.textContent):[e.placeholder])if(canvas.measureText(s).width>room)result.push([e.id,s,Math.round(canvas.measureText(s).width-room)])
             }
             return result
            }""")
            assert not overflow,(lang,overflow)
        if (lang,w) in [('fr',1010),('ru',1010),('en',1520),('zh',1520),('ja',1010)]:p.screenshot(path=f'build/locale-{lang}.png')
    for dialog in ['freqDialog','archive']:
        ev("id=>$(id).showModal()",dialog)
        check()
        ev("id=>$(id).close()",dialog)
    ev("travel(true);travel(false)")
    assert ev("plan.flat().filter(x=>x.autoName).map(x=>x.name)")==names
    print(lang,'OK')
 ev("shelfOpen=false;render()")
 p.locator('[data-folder]').first.click()
 p.fill('#folderTitle','我的 Folder')
 p.press('#folderTitle','Enter')
 p.wait_for_function("plan.flat().some(x=>x.name==='我的 Folder')")
 switch('fr')
 assert ev("plan.flat().some(x=>x.name==='我的 Folder'&&!x.autoName)")
 ev("travel(true)")
 assert not ev("plan.flat().some(x=>x.name==='我的 Folder')")
 switch('ko')
 ev("travel(false)")
 assert ev("plan.flat().some(x=>x.name==='我的 Folder')")
 p.goto('about:blank')
 load()
 assert p.input_value('#language')=='ko' and p.locator('#apply').inner_text()==tr('ko','写入 iPhone')
 p.select_option('#newPage','自定义')
 p.fill('#sceneName','游戏')
 p.click('#addScene')
 switch('pt')
 assert p.locator('#pickName').inner_text().startswith('游戏')
 assert not errors,errors
 b.close()
 print('9 locales, original and translated groups, history, restart and sizing passed')
