from pathlib import Path
from tempfile import TemporaryDirectory
from playwright.sync_api import sync_playwright
import main
from core import inventory,materialize
with TemporaryDirectory() as tmp, sync_playwright() as pw:
 main.device.HOME=Path(tmp)/'Backups'
 a=main.API()
 s=main.demo()[:3]
 s[1][1:11]=[dict(listType='folder',displayName='测试',iconLists=[s[1][1:10],s[1][10:11]])]
 s[1][2:4]=[dict(listType='folder',displayName='双项',iconLists=[s[1][2:4]])]
 a._channel='USB';a._key='test';a._ios='18';a._state=s
 b=pw.chromium.launch(channel='msedge' if __import__('sys').platform=='win32' else 'chrome')
 p=b.new_page(viewport={'width':1440,'height':860})
 p.set_default_timeout(3500)
 errors=[]
 p.on('pageerror',lambda e:errors.append(str(e)))
 p.expose_function('validate',a.validate_edit)
 p.expose_function('savePrefs',a.save_settings)
 p.set_content(main.html())
 p.evaluate("d=>{window.pywebview={api:{pictures:()=>({ok:true,data:{icons:{},tones:{}}}),validate_edit:window.validate,save_settings:window.savePrefs}};return show(d)}",a._view())
 ev=p.evaluate
 def drag(start,end):
    def center(sel):
        r=p.locator(sel).bounding_box()
        return r['x']+r['width']/2,r['y']+r['height']/2
    p.mouse.move(*center(start));p.mouse.down()
    p.mouse.move(*center(end),steps=15);p.mouse.up()
    p.wait_for_function("$('busy').hidden")
    print(ev("$('note').textContent"),errors,flush=True)
    result=materialize(s,ev("({style:'scenes',keep:false,pages:plan})"))
    assert inventory(result)==inventory(s)
 p.click('#one')
 p.hover('#phone')
 p.mouse.wheel(0,100)
 p.wait_for_function("page===2 && $('phone').dataset.page==='2'")
 p.mouse.wheel(0,-100)
 p.wait_for_function("page===1")
 assert ev("""!$('dots').dispatchEvent(new WheelEvent('wheel',{bubbles:true,cancelable:true,deltaY:-100})) && page===1""")
 p.click('[data-folder="1,1"]')
 p.hover('#folderPages')
 p.mouse.wheel(0,120)
 p.wait_for_function("folderView.index===1")
 assert ev('page===1')
 p.keyboard.press('Escape')
 p.click('#many')
 assert ev("""$('overview').dispatchEvent(new WheelEvent('wheel',{bubbles:true,cancelable:true,deltaY:100})) && page===1""")
 drag('[data-slot="1,0"]','[data-folder="1,1"]')
 assert ev('plan[1][0].members.length')==11
 p.click('[data-folder="1,0"]')
 p.click('[data-member="1"]')
 assert ev('focused')=='1-1:1'
 saved=ev('plan')
 p.fill('#folderTitle','改名中')
 p.hover('[data-member="1"]')
 p.mouse.wheel(0,100)
 p.wait_for_selector('[data-member="9"]')
 assert ev("folderView.index===1 && $('folderPages').lastChild.matches('.current')")
 assert ev("$('folderTitle').value==='改名中'")
 p.hover('#folderPages')
 p.mouse.wheel(0,120)
 p.mouse.wheel(0,-120)
 p.wait_for_selector('[data-member="0"]')
 assert ev("folderView.index===0 && $('folderPages').firstChild.matches('.current')")
 assert ev("""!$('folderPanel').dispatchEvent(new WheelEvent('wheel',{deltaY:-1,deltaMode:1,cancelable:true,bubbles:true}))""")
 assert ev('folderView.index===0')
 p.click('[data-folder-page="1"]')
 assert ev('folderView.index===1')
 p.click('[data-folder-page="0"]')
 assert ev('plan')==saved
 p.fill('#folderTitle','测试')
 r0,r1,r5=[p.locator(f'[data-member="{i}"]').bounding_box() for i in (0,1,5)]
 p.mouse.move(r5['x']+r5['width']/2,r5['y']+30);p.mouse.down()
 p.mouse.move((r0['x']+r0['width']+r1['x'])/2,r1['y']+30,steps=8)
 assert p.locator('.insertLine').count()==1
 p.mouse.up();p.wait_for_function("$('busy').hidden")
 assert ev('plan[1][0].members[1]')==saved[1][0]['members'][5]
 p.keyboard.press('Control+z')
 assert ev('plan')==saved
 p.click('[data-folder="1,0"]')
 drag('[data-member="1"]','[data-member="2"]')
 assert ev('plan[1][0].members[2]')=='1-1:1'
 drag('[data-member="2"]','[data-folder-page="1"]')
 assert ev('plan[1][0].members[9]')=='1-1:1'
 p.click('#folderLayer',position={'x':10,'y':10})
 assert ev('$("folderLayer").hidden')
 p.click('[data-folder="1,1"]')
 # Leave the panel, then return over a desktop slot beneath its original bounds.
 rect=p.locator('#folderPanel').bounding_box()
 slot=ev("""()=>{
   const r=$('folderPanel').getBoundingClientRect()
   for(const e of document.querySelectorAll('[data-slot^="2,"]')){
    const b=e.getBoundingClientRect(),x=b.left+b.width/2,y=b.top+b.height/2
    if(x>r.left&&x<r.right&&y>r.top&&y<r.bottom)return [x,y,Number(e.dataset.slot.split(',')[1])]
   }
 }""")
 assert slot,rect
 before=ev('plan')
 p.hover('[data-member="0"]');p.mouse.down()
 p.mouse.move(rect['x']-20,slot[1],steps=10)
 p.keyboard.press('Escape');p.mouse.up()
 assert ev("!drag && $('folderLayer').hidden && !$('folderLayer').classList.contains('outside')")
 assert ev('plan')==before
 p.click('[data-folder="1,1"]')
 p.hover('[data-member="0"]');p.mouse.down()
 p.mouse.move(rect['x']-20,slot[1],steps=12)
 assert ev("$('folderLayer').classList.contains('outside')")
 p.mouse.move(*slot[:2],steps=12)
 assert ev("$('folderLayer').classList.contains('outside')"),'folder reopened on return'
 action=ev("drag.ghost.dataset.action")
 p.mouse.up()
 p.wait_for_function("$('busy').hidden")
 expected=ev('data.pages[2]').copy()
 old=expected[slot[2]]
 expected[slot[2]]='1-2:0'
 assert ev('plan[2]')==expected and ev('plan.length')==len(before),'center must swap, never spill'
 assert ev('plan[1][1].members')==[old,'1-2:1']
 assert action=='交换图标',action
 assert ev("$('folderLayer').hidden")
 p.click('#undo')
 assert ev('plan')==before
 p.click('#redo')
 assert ev('plan[2]')==expected
 p.click('#undo')
 # Same source, but release between neighbours on the full desktop.
 p.click('[data-folder="1,1"]')
 p.hover('[data-member="0"]');p.mouse.down()
 p.mouse.move(rect['x']-20,slot[1],steps=10)
 n=slot[2] if slot[2]%4 else slot[2]+1
 box=p.locator(f'[data-slot="2,{n}"]').bounding_box()
 p.mouse.move(box['x'],box['y']+20,steps=12)
 assert ev("drag.ghost.dataset.action==='插入此处' && !!drag.line")
 p.mouse.up()
 assert ev("$('folderLayer').hidden")
 p.wait_for_function("$('busy').hidden")
 assert inventory(materialize(s,ev("({style:'scenes',keep:false,pages:plan})")))==inventory(s)
 assert ev('plan[2]['+str(n)+']==="1-2:0"&&plan[1][1]==="1-2:1"&&plan[3].length===1')
 p.click('[data-slot="1,1"]');p.click('#pin')
 p.click('[data-folder="1,0"]');p.click('[data-member="0"]');p.click('#fav')
 p.select_option('#target','3');p.select_option('#favoriteOrder','group')
 ev('saving')
 d=a._view()
 assert d['settings']['pins']==['1-2:1'] and d['settings']['fav']==['1-1:0'],d['settings']
 p.evaluate('d=>show(d)',d)
 assert ev('fav.size===1&&draft.pins.length===1&&$("target").value==="3"&&$("favoriteOrder").value==="group"')
 ev("plan[1].splice(3,2,{name:'合并',members:plan[1].slice(3,5)});render()")
 drag('[data-slot="1,0"]','[data-folder="1,3"]')
 assert ev('plan[1][2].members.length===3')
 p.click('[data-folder="1,2"]')
 p.keyboard.press('Escape')
 assert ev('$("folderLayer").hidden')
 assert not errors,errors
 b.close()
 print('Folders passed')
