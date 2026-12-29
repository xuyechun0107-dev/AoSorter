from tempfile import TemporaryDirectory
from pathlib import Path
import sys
from playwright.sync_api import sync_playwright
import main
from core import inventory,materialize
with TemporaryDirectory() as tmp, sync_playwright() as pw:
 main.device.HOME=Path(tmp)/'Backups'
 a=main.API()
 s=main.demo()[:3]
 def folder(icons):
    return dict(listType='folder',displayName='测试',iconLists=[icons])
 for row in s[1:]:
    row[0:2]=[folder(row[:2])]
    row[4:6]=[folder(row[4:6])]
    row[9:11]=[folder(row[9:11])]
 a._channel='USB';a._key='test';a._ios='18';a._state=s
 b=pw.chromium.launch(channel='msedge' if sys.platform=='win32' else 'chrome')
 p=b.new_page(viewport={'width':1440,'height':860})
 p.set_default_timeout(4000)
 errors=[]
 p.on('pageerror',lambda e:errors.append(str(e)))
 p.expose_function('validate',a.validate_edit)
 p.expose_function('savePrefs',a.save_settings)
 p.expose_function('arrange',a.arrange)
 p.expose_function('remember',a.remember)
 p.set_content(main.html())
 p.evaluate("d=>{window.pywebview={api:{pictures:()=>({ok:true,data:{icons:{},tones:{}}}),arrange,remember,validate_edit:window.validate,save_settings:window.savePrefs}};return show(d)}",a._view())
 ev=p.evaluate
 def result():
    p.wait_for_function("$('busy').hidden")
    out=materialize(s,ev("({style:'scenes',keep:!!scenePlan?.keep,pages:plan})"))
    assert inventory(out)==inventory(s)
    assert not errors,errors
    return out
 def drag(i,j,k,n,count,shift=False):
    before=ev('plan')
    if shift:p.keyboard.down('Shift')
    def loc(x,y):return p.locator(f'[data-folder="{x},{y}"],[data-slot="{x},{y}"]')
    loc(i,j).drag_to(loc(k,n))
    if shift:p.keyboard.up('Shift')
    result()
    if count==4:n-=n%4
    for t in range(count):
        before[i][j+t],before[k][n+t]=before[k][n+t],before[i][j+t]
    assert ev('plan')==before,ev("$('note').textContent")
 # Page headers swap entire pages, without navigating after the drag.
 p.click('#many')
 ev("scenePlan={pages:plan,names:['Dock','首页','开发']};render()")
 # Four ordinary folders above a two-cell shortcut group.
 ev("""()=>{
   const a=plan[1],b=plan[2]
   const plain=k=>({name:app(k).name,members:membersOf(k),folderRule:'plain'})
   const pair=k=>({...plain(k),folderRule:'row1',directCount:1})
   plan[1]=[plain(a[0]),plain(a[9]),plain(b[0]),plain(b[9]),pair(a[4]),a[5]]
   plan[2]=[pair(b[4]),b[5],...a.filter((_,n)=>![0,4,5,9].includes(n)),...b.filter((_,n)=>![0,4,5,9].includes(n))]
   if(plan[2].length>24){plan.push(plan[2].splice(24));scenePlan.names.push("其他")}
   render()
 }""")
 def swap_pair(i,j,k,n,start):
    before=ev('plan')
    def center(x,y):
        r=p.locator(f'[data-folder="{x},{y}"]').bounding_box()
        return r['x']+r['width']/2,r['y']+r['height']/2
    p.mouse.move(*center(i,j));p.mouse.down()
    p.mouse.move(*center(k,n),steps=10)
    assert ev("drag.ghost.dataset.action")== "交换两组",ev("drag.ghost.dataset.action")
    assert p.locator('.grid .exchange').count()==4
    p.mouse.up()
    result()
    expected=[r[:] for r in before]
    expected[i][j:j+2],expected[k][start:start+2]=before[k][start:start+2],before[i][j:j+2]
    assert ev('plan')==expected
    p.click('#undo')
    assert ev('plan')==before
 swap_pair(1,4,1,0,0)
 swap_pair(1,4,1,3,2)
 swap_pair(2,0,1,1,1)
 swap_pair(1,4,2,0,0)
 swap_pair(1,0,1,4,4)
 p.click('#reset')
 ev("scenePlan={pages:plan,names:['Dock','首页','开发']};render()")
 def tab_drag(i,j,tip):
    def point(k):
        r=p.locator(f'.screen[data-page="{k}"] > button').bounding_box()
        return r['x']+r['width']/2,r['y']+r['height']/2
    p.mouse.move(*point(i));p.mouse.down();p.mouse.move(*point(j),steps=8)
    assert tip in p.locator('.pageHint').inner_text()
    p.mouse.up()
    result()
    assert ev("multi && !drag && !document.querySelector('.pageHint')")
 p.locator('[data-slot="2,12"]').drag_to(p.locator('#newScreen'))
 result()
 ev("scenePlan.names[3]='办公';render()")
 old=ev('plan')
 tab_drag(1,2,'首屏固定')
 tab_drag(2,1,'首屏固定')
 assert ev('plan')==old
 tab_drag(2,3,'松开交换第 2 屏与第 3 屏')
 assert ev('plan')==[old[0],old[1],old[3],old[2]]
 assert ev("page===3 && scenePlan.names[3]==='开发' && scenePlan.names[2]==='办公'")
 p.click('#undo');assert ev('plan')==old
 p.click('#redo');assert ev('plan[2]')==old[3]
 p.click('#reset')
 def gap_drag(start, left, right):
    def box(selector):
        return p.locator(selector).first.bounding_box()
    s,l,r=map(box,(start,left,right))
    x=(l['x']+l['width']+r['x'])/2
    y=r['y']+r['height']*.4
    p.mouse.move(s['x']+s['width']/2,s['y']+s['height']/2)
    p.mouse.down()
    p.mouse.move(x,y,steps=6)
    assert p.locator('.insertLine').count()==1,(start,left,right,ev('drag?.ghost?.dataset.action'))
    p.mouse.up()
    assert not p.locator('.insertLine').count()
    result()
 def slot(i,j):
    return f'[data-slot="{i},{j}"],[data-folder="{i},{j}"]'
 def inserted(i,j,k,n,width=1):
    before=ev('plan')
    gap_drag(slot(i,j),slot(k,n-1),slot(k,n))
    block=before[i][j:j+width]
    del before[i][j:j+width]
    if i==k and j<n:n-=width
    before[k][n:n]=block
    if len(before[k])>24:
        before.append(before[k][24:]);del before[k][24:]
    assert ev('plan')==before,ev("$('note').textContent")
    p.click('#undo')
    assert ev('plan')==ev('data.pages')
 inserted(1,7,1,2)
 inserted(1,1,1,7)
 inserted(1,9,2,1)
 inserted(1,0,2,6,4)
 inserted(1,6,2,9)
 inserted(0,3,0,1)
 inserted(0,2,1,3)
 p.click(slot(1,9))
 gap_drag('[data-member="1"]',slot(1,1),slot(1,2))
 assert ev('plan[1][2]')==ev('membersOf(data.pages[1][9])[1]')
 p.click('#undo')
 drag(1,0,1,4,4)
 drag(1,4,2,2,4)
 drag(1,4,2,0,4,True)
 drag(1,9,2,0,0)
 drag(1,9,2,10,1)
 drag(2,10,1,9,1)
 def move(start,end):
    p.locator(start).first.drag_to(p.locator(end).first)
    return result()
 def drop_blank(sel,page):
    target=p.locator(f'.grid[data-page="{page}"]')
    p.locator(sel).first.drag_to(target,target_position={'x':20,'y':target.bounding_box()['height']-4})
    return result()
 before=ev('plan')
 drop_blank('[data-slot="1,12"]',2)
 assert ev('plan[2].at(-1)')==before[1][-1]
 drop_blank('[data-folder="2,9"]',1)
 assert ev('plan[1].at(-1)')==before[2][9]
 move('[data-folder="1,12"]','#newScreen')
 assert ev('plan[3]')==[before[2][9]]
 drop_blank('[data-folder="3,0"]',2)
 assert ev('plan.length')==3
 move('[data-slot="1,10"]','#newScreen')
 assert ev('plan[3]')==[before[1][10]]
 p.click('#reset')
 before=ev("plan")
 move('[data-folder="2,0"]','[data-slot="1,10"]')
 assert ev("plan[1].slice(8,12)")==before[2][:4]
 assert ev("plan[2]")==before[1][8:12]+before[2][4:]
 move('[data-folder="1,8"]','#newScreen')
 assert ev("plan[3]")==before[2][:4]
 p.click('#reset')
 # Partial trailing row, then a blank area instead of an occupied row.
 prior=ev('plan')
 move('[data-folder="2,0"]','[data-slot="1,12"]')
 assert ev('plan[1].slice(12)')==prior[2][:4]
 assert ev('plan[2].slice(0,4)')==prior[2][4:8]
 assert ev('plan[2].at(-1)')==prior[1][-1]
 p.click('#reset')
 grid=p.locator('.grid[data-page="1"]')
 p.locator('[data-folder="2,0"]').drag_to(grid,target_position={'x':35,'y':grid.bounding_box()['height']-6})
 result()
 assert ev('plan[1].length')==len(prior[1])+4
 assert ev('plan[2]')==prior[2][4:]
 p.click('#reset')
 for n in range(4):
    src=p.locator('[data-slot="0,0"]').first
    src.drag_to(p.locator('.grid[data-page="1"]'),target_position={'x':35,'y':p.locator('.grid[data-page="1"]').bounding_box()['height']-6})
    result()
    assert ev("plan[0].length")==3-n,ev("$('note').textContent")
    assert ev("plan[1].at(-1)")=='0-'+str(n)
 assert not p.is_disabled('#readDock')
 move('[data-slot="1,13"]','.dockHole')
 assert ev('plan[0]')==['0-0']
 p.click('#readDock')
 result()
 assert ev("JSON.stringify(plan)===JSON.stringify(data.pages)")
 move('[data-slot="0,0"]','[data-folder="1,0"]')
 assert ev('plan[0].length===3 && plan[1][0].members.includes("0-0")')
 p.click('#systemDock')
 result()
 assert ev('plan[0].map(k=>app(k).systemSlot)')==[0,1,2,3]
 p.click('#reset')
 move('[data-slot="0,0"]','[data-slot="0,2"]')
 assert ev('plan[0]')==['0-2','0-1','0-0','0-3']
 move('[data-slot="0,2"]','[data-slot="1,1"]')
 assert ev('plan[1][1]')=='0-0'
 move('[data-slot="1,2"]','[data-slot="0,1"]')
 assert ev('plan[1][2]')=='0-1'
 p.click('#systemDock')
 result()
 assert ev('plan[0]')==['0-0','0-2','0-1','0-3']
 p.click('#readDock')
 result()
 assert ev('plan[0]')==ev('data.pages[0]')
 p.click('#reset')
 def rename(sel,name):
    p.click(sel)
    p.fill('#folderTitle',name)
    p.press('#folderTitle','Enter')
    out=result()
    p.keyboard.press('Escape')
    return out
 assert rename('[data-folder="1,0"]','工作 Tools')[1][0]['displayName']=='工作 Tools'
 p.select_option('#home','auto')
 p.select_option('#language','en')
 ev('saving')
 assert ev("locale")=='en' 
 p.click('#generate')
 out=result()
 assert all(x['displayName'].isascii() for row in out[1:] for x in row if x.get('listType')=='folder')
 out=rename('[data-folder] >> nth=0','自定义')
 assert any(x.get('displayName')=='自定义' for row in out for x in row)
 p.select_option('#language','zh')
 # Full-page insertion with a preserved first screen and system apps inside folders.
 s[:]=main.demo()[:3]
 s[1],s[2]=s[2],s[1]
 s[2][:2]=[folder(s[2][:2])]
 s[1][2],s[0][2]=s[0][2],s[1][2]
 s[2][0]['iconLists'][0][1],s[0][3]=s[0][3],s[2][0]['iconLists'][0][1]
 p.evaluate('d=>show(d)',a._view())
 ev("scenePlan={keep:true,names:['Dock','原首屏','分组'],pages:plan}; render()")
 before=ev('plan')
 move('[data-folder="2,0"]','[data-app-slot="1,6"]')
 assert ev('plan[1].slice(4,8)')==before[2][:4]
 assert ev('plan[2].slice(0,4)')==before[1][4:8]
 p.click('#systemDock')
 result()
 assert ev('plan[0].map(k=>app(k).systemSlot)')==[0,1,2,3]
 p.click('#readDock')
 result()
 assert ev('plan[0]')==before[0]
 assert ev('plan[1].slice(4,8)')==before[2][:4]
 p.click('#reset')
 drop_blank('[data-slot="0,1"]',2)
 p.click('[data-slot="2,15"]')
 assert ev("!!$('cat') && !!$('fav') && !!$('pin') && !!$('swap') && !$('details').textContent.includes('底栏可调整')")
 p.select_option('#cat',label='社交')
 result()
 p.click('#fav');ev('saving')
 assert a._view()['settings']['fav']==['0-1']
 assert ev("ids().includes('0-1') && candidates().includes('0-1')")
 p.click('#generate');result()
 assert '0-1' not in ev('plan[0]')
 assert ev("plan.flat().includes('0-1')")
 ev("let const3=plan.findIndex(p=>p.includes('0-1')); choose(const3,plan[const3].indexOf('0-1'))")
 p.click('#pin');ev('saving')
 assert a._view()['settings']['pins']==['0-1']
 p.click('#generate');result()
 assert ev("plan[1].includes('0-1') && plan[0].length===3")
 p.click('#reset')
 p.locator('[data-slot="0,1"]').first.click()
 assert ev("!$('pin') && !$('fav')")
 s=main.demo()
 a._state=s;a._key='pairs'
 ev('d=>show(d)',a._view())
 p.select_option('#packing','pairs')
 p.click('#generate');result();ev('saving')
 assert a._view()['settings']['packing']=='pairs'
 before=ev('plan')
 assert before[2][0]['directCount']==before[2][2]['directCount']==1
 p.click('[data-folder="2,0"]')
 p.click('#folderGrid [data-member="0"]')
 p.click('#quickSlots button')
 result()
 assert ev('plan[2][1]')==before[2][0]['members'][0]
 assert ev('plan[2][0].members[0]')==before[2][1]
 drag(2,0,2,2,2)
 block=ev('plan[2].slice(0,2)')
 move('[data-folder="2,0"]','#newScreen')
 assert ev('plan.at(-1)')==block
 p.select_option('#packing','mixed')
 p.click('#generate');result();ev('saving')
 assert a._view()['settings']['packing']=='mixed'
 # Inserting a member into a full page must not displace the next widget.
 def sample(i):return dict(bundleIdentifier=f'org.test.{i}',displayName=str(i))
 s[:]=[[],[folder([sample(100),sample(101),sample(102)])]+[sample(i) for i in range(23)],
       [dict(iconType='custom',gridSize='medium')]+[sample(i) for i in range(23,39)],[sample(39)]]
 ev('d=>show(d)',a._view())
 ev("async()=>{await insertBetween({i:1,j:0,pos:0},'1-0:0',{p:1,q:2})}")
 result()
 assert ev("plan[1][2]==='1-0:0'&&plan[2][0]==='2-0'&&plan[2][1]==='1-23'&&plan[3][0]==='2-16'")
 ev("async()=>{reset();pageLocks.add(2);await insertBetween({i:1,j:0,pos:0},'1-0:0',{p:1,q:2})}")
 result()
 assert ev("plan[1][2]==='1-0:0'&&plan[3][0]==='1-23'&&JSON.stringify(plan[2])===JSON.stringify(data.pages[2])")
 b.close()
 print('Row, single, rename, English OK')
