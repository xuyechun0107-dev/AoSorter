from tempfile import TemporaryDirectory
from pathlib import Path
from playwright.sync_api import sync_playwright
import main,sys
from core import inventory,materialize
with TemporaryDirectory() as tmp, sync_playwright() as pw:
 main.device.HOME=Path(tmp)/'Backups'
 a=main.API()
 def folder(icons):
    return dict(listType='folder',displayName='测试',iconLists=[icons])
 a._channel='USB';a._key='test';a._ios='18'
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
 ev=p.evaluate
 from test_tablet import sample,icon
 total=0
 for cols in (4,5,6):
    s=sample() if cols>4 else []
    row=[icon(n) for n in range(2*cols)]
    for n in [0,cols]:
        row[n]=folder([icon(100+n),icon(200+n)])
    s[:]=[[icon(88)],row]
    a._state=s;a._key='board'+str(cols)
    ev("d=>{window.pywebview={api:{pictures:()=>({ok:true,data:{icons:{},tones:{}}}),arrange,remember,validate_edit:window.validate,save_settings:window.savePrefs}};return show(d)}",a._view())
    p.click('#one')
    if cols==6:p.click('#rotatePad')
    def box(n):
        return p.locator(f'[data-folder="1,{n}"],[data-slot="1,{n}"]').first.bounding_box()
    def highlighted():
        return ev("""Array.from(document.querySelectorAll('.grid .exchange'),el=>el.dataset.folder||el.dataset.slot)""")
    def run(width,other,gap=False,edge=False):
        j=cols*2-width
        ev("""([c,w,v])=>{
          const r=clone(data.pages[1])
          function folder(k,n){return {name:app(k).name,members:membersOf(k),folderRule:n?'row'+n:'plain',directCount:n}}
          r[0]=folder(r[0],v)
          r.splice(2*c-w,0,folder(r.splice(c,1)[0],w-1))
          plan=[clone(data.pages[0]),r]
          scenePlan={pages:plan,names:['Dock','Test']};render()
        }""",[cols,width,other])
        if edge:
            ev('c=>{const r=plan[1];r.splice(c-1,0,r.shift());render()}',cols)
        before=ev('plan[1]')
        source,target=box(j),box(cols-1 if edge else 0)
        x=target['x']+target['width']/2
        if gap:x=(target['x']+target['width']+box(1)['x'])/2
        p.mouse.move(source['x']+source['width']/2,source['y']+source['height']*.4)
        p.mouse.down()
        p.mouse.move(x,target['y']+target['height']*.4,steps=5)
        full=width==cols or other and width!=other+1
        start=cols if full else j
        size=cols if full else width
        label='插入此处' if gap else '交换整行' if full else '交换两组'
        assert ev('drag.ghost.dataset.action')==label,(cols,width,other,gap,ev('drag.ghost.dataset.action'),label)
        if gap:
            expected=before[:1]+before[j:]+before[1:j]
        else:
            left=cols-size if edge else 0
            indices=[*range(left,left+size),*range(start,start+size)]
            assert highlighted()==[f'1,{n}' for n in indices],(cols,width,other,edge,highlighted(),indices)
            expected=before.copy()
            expected[left:left+size],expected[start:start+size]=before[start:start+size],before[left:left+size]
        p.mouse.up()
        p.wait_for_function("$('busy').hidden")
        assert ev('plan[1]')==expected,(cols,width,other,gap,ev("$('note').textContent"))
        assert inventory(materialize(s,ev("({style:'scenes',keep:false,pages:plan})")))==inventory(s)
        assert ev("j=>blockWidth(1,j)",1 if gap else left+(j-start))==width
        assert not errors,errors
    for width in range(2,cols+1):
        for other in range(cols):
            run(width,other)
            total+=1
        run(width,0,edge=True)
        total+=1
        run(width,0,True)
        total+=1
    # The last row contains only a folder and one shortcut. Exchange
    # with a full row, then drag the wrapped full group back.
    ev("""c=>{
      const r=clone(data.pages[1])
      for(const j of [0,c])r[j]={name:'Test',members:membersOf(r[j]),directCount:j?1:c-1}
      plan=[clone(data.pages[0]),r.slice(0,c+2),r.slice(c+2)]
      scenePlan={pages:plan,names:['Dock','Test','Other']};render()
    }""",cols)
    initial=ev('plan[1]')
    for n in (cols,2):
        start,end=box(n),box(0)
        p.mouse.move(start['x']+start['width']/2,start['y']+start['height']*.4)
        p.mouse.down()
        p.mouse.move(end['x']+end['width']/2,end['y']+end['height']*.4,steps=6)
        assert ev('drag.ghost.dataset.action')=='交换整行'
        assert highlighted()==[f'1,{k}' for k in range(cols+2)]
        p.mouse.up()
        p.wait_for_function("$('busy').hidden")
        assert ev('plan[1]')==(initial[cols:]+initial[:cols] if n==cols else initial)
        assert inventory(materialize(s,ev("({style:'scenes',keep:false,pages:plan})")))==inventory(s)
        total+=1
    print(cols,total,flush=True)
 b.close()
