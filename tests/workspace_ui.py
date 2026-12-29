from tempfile import TemporaryDirectory
from pathlib import Path
from playwright.sync_api import sync_playwright
from copy import deepcopy
import main,device
with TemporaryDirectory() as tmp,sync_playwright() as pw:
 device.HOME=Path(tmp)/'Backups'
 a=main.API()
 s=main.demo()[:3]
 s[1][0:2]=[dict(listType='folder',displayName='文件夹',iconLists=[s[1][:2]+[deepcopy(s[1][3])]])]
 a._channel='USB';a._key='mock';a._state=s;a._ios='18'
 a._installed={'foo':dict(displayName='测试',bundleIdentifier='foo',displayIdentifier='foo')}
 d=a._view()
 b=pw.chromium.launch(channel='msedge' if __import__('sys').platform=='win32' else 'chrome')
 p=b.new_page(viewport={'width':1440,'height':870})
 p.set_default_timeout(3000)
 errors=[]
 p.on('pageerror',lambda e:errors.append(str(e)))
 for fn in ['validate_edit','save_settings','arrange']:p.expose_function(fn,getattr(a,fn))
 p.set_content(main.html())
 ev=p.evaluate
 ev("d=>{window.pywebview={api:{pictures:()=>({ok:true,data:{icons:{},tones:{}}}),validate_edit,save_settings,arrange}};return show(d)}",d)
 def wait():
    p.wait_for_function("$('busy').hidden")
    assert not errors,errors
    a._target(ev("({style:'scenes',pages:plan,keep:!!scenePlan?.keep,...visibility()})"))
 def move(src,dst):
    p.locator(src).first.drag_to(p.locator(dst).first)
    wait()
 assert ev('parked.size===1&&duplicateKeys().length===1')
 before=ev('plan')
 p.click('#dedupe');wait()
 assert ev('parked.size===2&&duplicateKeys().length===0'),ev("$('note').textContent")
 p.keyboard.press('Meta+z')
 assert ev('plan')==before
 p.keyboard.press('Meta+Shift+z')
 assert ev('parked.size')==2
 p.click('#undo');p.click('#redo')
 p.click('#shelfToggle')
 def check_shelf():
    left,rail,preview,right=[p.locator(sel).bounding_box() for sel in ('main>aside:first-child','#shelf','main>section','main>.right')]
    assert left['x']+left['width']<=rail['x'] and rail['x']+rail['width']<=preview['x']
    builder=p.locator('#builder').bounding_box()
    assert builder['x']==rail['x'] and builder['width']==rail['width']==builder['height']
    assert rail['y']+rail['height']+10==builder['y']
    assert builder['y']+builder['height']==preview['y']+preview['height']-8
    assert preview['x']+preview['width']<=right['x']+1
 panel=p.locator('main>aside:first-child').bounding_box()
 builder_box=p.locator('#builder').bounding_box()
 p.click('#bundleIcon')
 assert p.is_visible('#bundleName')
 p.press('#bundleName','Escape')
 assert p.is_hidden('#bundleEditor')
 original_box=p.locator('main>section').bounding_box()
 p.hover('[data-slot="1,1"]');p.mouse.down()
 r=p.locator('[data-slot="1,1"]').bounding_box()
 p.mouse.move(r['x']+30,r['y']+50,steps=6)
 p.wait_for_selector('#shelf')
 check_shelf()
 assert p.locator('main>section').bounding_box()==original_box
 assert p.locator('main>aside:first-child').bounding_box()==panel
 assert p.locator('#builder').bounding_box()==builder_box
 r=p.locator('#shelf').bounding_box()
 p.mouse.move(r['x']+25,r['y']+80,steps=20);p.mouse.up();wait()
 assert ev("parked.has('1-1')"),ev("$('note').textContent")
 check_shelf()
 for width in (1010,1440):
    p.set_viewport_size({'width':width,'height':760})
    for mode in ('#one','#many'):
        p.click(mode)
        check_shelf()
        assert ev("document.body.scrollWidth<=innerWidth && $('shelf').scrollHeight<=$('shelf').clientHeight")
 p.screenshot(path='build/workspace022.png')
 move('[data-parked="1-1"]','#newScreen')
 assert ev("plan.at(-1).includes('1-1')")
 move('[data-parked^="lib-"]','[data-folder="1,0"]')
 assert ev('visibility().added.length')==1
 p.click('[data-folder="1,0"]')
 move('[data-member="0"]','#shelf')
 assert ev("parked.has('1-0:0')")
 p.keyboard.press('Control+z')
 assert not ev("parked.has('1-0:0')")
 p.keyboard.press('Control+y')
 assert ev("parked.has('1-0:0')")
 p.click('#undo');p.click('#reset');wait()
 assert ev('plan')==before and p.is_disabled('#redo')
 p.click('#generate');wait()
 p.click('#undo')
 assert ev('plan')==before
 ev('d=>show(d)',d)
 assert p.is_disabled('#undo') and p.is_disabled('#redo')
 # Whole original folder, including a duplicate shortcut, round-trips intact.
 p.click('#shelfToggle')
 move('[data-folder="1,0"]','#shelf')
 assert ev('parkedFolders.length===1 && parked.size===4 && $("shelfList").children.length===2'),ev("$('note').textContent")
 move('[data-parked-folder]','[data-slot="1,0"]')
 assert ev('plan')==before
 assert ev('parkedFolders.length===0 && parked.size===1')
 p.click('#shelfToggle')
 ev("$('configScroll').scrollTop=400")
 p.wait_for_function("$('configScroll').classList.contains('scrolling')")
 p.wait_for_function("!$('configScroll').classList.contains('scrolling')")
 assert ev("getComputedStyle($('configScroll'),'::-webkit-scrollbar').width")=='5px'
 assert ev("$('builder').getBoundingClientRect().bottom<=document.querySelector('main').getBoundingClientRect().bottom")
 move('[data-slot="1,1"]','#builder')
 assert ev("bundle.members.length===1 && $('apply').disabled"),ev("$('note').textContent")
 move('[data-slot="1,1"]','#builder')
 assert p.inner_text('#bundleCount')=='2'
 p.click('#bundleIcon')
 p.fill('#bundleName','出差常用')
 p.press('#bundleName','Enter')
 assert p.is_hidden('#bundleEditor')
 assert ev('bundle.members.length===2 && parked.size===3')
 p.screenshot(path='build/builder022.png')
 move('#bundleIcon','#newScreen')
 assert ev("plan.at(-1)[0].name==='出差常用' && !bundle.members.length && parked.size===1 && !$('bundleName').value"),ev("$('note').textContent")
 p.click('#undo')
 assert ev("bundle.members.length===2 && $('bundleName').value==='出差常用'")
 p.click('#redo')
 p.hover('[data-folder="3,0"]');p.mouse.down()
 p.mouse.move(510,320,steps=12)
 p.wait_for_selector('#shelf')
 p.hover('#shelf');p.mouse.up();wait()
 assert ev("parkedFolders[0].name==='出差常用' && plan.length===3")
 move('[data-parked-folder]','#newScreen')
 assert ev("plan.at(-1)[0].name==='出差常用' && plan.at(-1)[0].members.join(',')==='1-1,1-2'")
 p.click('[data-folder="1,0"]')
 move('[data-member="0"]','#builder')
 move('[data-parked^="lib-"]','#builder')
 assert ev("bundle.members.length===2 && bundle.members[0]==='1-0:0'")
 move('#bundleIcon','[data-slot="1,1"]')
 assert ev("plan[1][1].members.length===2 && !bundle.members.length && visibility().added.length===1")
 p.click('#reset');wait()
 assert ev('plan')==before
 print('Shelf, dedupe, undo/redo, drag, history reset OK')
 b.close()
