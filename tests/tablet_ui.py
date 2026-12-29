from pathlib import Path
from tempfile import TemporaryDirectory
from playwright.sync_api import sync_playwright
from test_tablet import sample,icon
import main,device,core
with TemporaryDirectory() as tmp,sync_playwright() as pw:
 device.HOME=Path(tmp)/'Backups'
 a=main.API()
 d=a.load('demo')['data']
 a._state=sample()
 a._ios='27.2'
 a._channel='USB'
 a._key='test'
 m=a._view()
 b=pw.chromium.launch(channel='msedge' if __import__('sys').platform=='win32' else 'chrome')
 p=b.new_page(viewport={'width':1460,'height':870})
 errors=[]
 p.on('pageerror',lambda exc:errors.append(str(exc)))
 p.set_content(main.html())
 p.set_default_timeout(6000)
 p.expose_function('validate',a.validate_edit)
 p.expose_function('arrange',a.arrange)
 p.expose_function('save_settings',a.save_settings)
 ev=p.evaluate
 ev("d=>{window.pywebview={api:{pictures:()=>({ok:true,data:{icons:{},tones:{}}}),arrange,save_settings,validate_edit:window.validate}};return show(d)}",m)
 p.click('#many')
 assert ev("tablet().cols===5 && $('apply').innerText.includes('iPad') && $('systemDock').hidden")
 def check_sizes():
  for w,h in [(1460,870),(1010,720),(1640,990)]:
   p.set_viewport_size(dict(width=w,height=h))
   for mode in ('many','one'):
    p.click('#'+mode)
    p.wait_for_timeout(120)
    metrics=ev("""()=>[...document.querySelectorAll('.phone')].filter(el=>el.clientWidth).map(el=>{
      const rect=x=>x.getBoundingClientRect()
      const grid=el.querySelector('.grid'),dock=el.querySelector('.dock')
      return [grid.children.length,dock.querySelectorAll('.tile').length,
      Math.max(...[...grid.children].map(x=>rect(x).bottom))-rect(dock).top,rect(dock).bottom-rect(el).bottom]})""")
    print(w,mode,metrics)
    assert metrics and all(x[1]==6 and x[2]<=1 and x[3]<=1 for x in metrics)
 check_sizes()
 def check_labels(target,packing):
  for lang in main.LANGS:
   labels=ev("""l=>{locale=l;translateTemplate();render()
    return [$('rotatePad').title,$('rotatePad').getAttribute('aria-label'),$('packing').querySelector('[value=rows]').textContent]}""",lang)
   assert labels==[main.tr(lang,target)]*2+[main.tr(lang,packing)],(lang,labels)
  ev("locale='zh';translateTemplate();render()")
 check_labels('切换到横屏','左夹右四')
 previous=ev("JSON.stringify(plan)")
 p.click('#rotatePad')
 check_labels('切换到竖屏','左夹右五')
 assert all(x in p.inner_text('#status') for x in ['6×4','6×5']),p.inner_text('#status')
 assert ev("landscape()&&gridColumns()===6&&gridRows()===5&&pageRows(1)===4&&screenSlots(2)===30")
 assert ev("$('packing').querySelector('[value=rows]').textContent==='左夹右五'")
 assert ev("$('rotatePad').previousElementSibling.classList.contains('views')")
 check_sizes()
 p.click('#next')
 p.wait_for_timeout(100)
 assert ev("Array.from($('grid').children).filter(x=>x.offsetTop===$('grid').firstChild.offsetTop).length===6")
 assert ev("JSON.stringify(plan)") == previous
 p.click('#rotatePad')
 assert ev("JSON.stringify(plan)") == previous
 assert ev("gridColumns()===5&&gridRows()===6")
 ev("page=1;render()")
 ev("openFolder(1,15)")
 assert ev("$('folderGrid').childElementCount===15")
 ev("turnFolderPage(1)")
 assert ev("$('folderGrid').childElementCount===4")
 ev("closeFolder()")
 p.click('#rotatePad')
 for mode in ['rows','mixed','pairs','folders','none']:
  ev("mode=>{$('packing').value=mode;return generate()}",mode)
  assert ev("!!scenePlan&&!pending&&plan[0].length===6"),ev("$('note').textContent")
 # Check real grouping, drag handles and folder shortcuts against fixed categories.
 a._state[0]=[icon(100+i) for i in range(6)]
 a._state[1:]=[[icon(40)],[icon(i) for i in range(28)]]
 desc=main.presentation(a._state)[0]
 for i in range(28):
  desc[f'2-{i}']['sceneCat']=['开发','社交','影音','游戏'][i//7]
 a._classified=lambda:desc
 ev("d=>show(d)",a._view())
 for packing,width in [('rows',6),('pairs',3)]:
  ev("p=>{categoryMode='detail';$('home').value='keep';$('packing').value=p;return generate()}",packing)
  assert ev("blockWidth(2,0)")==width,ev("$('note').textContent")
  assert ev("blockWidth(2,"+str(width)+")")==width
  ev("page=2;render();openFolder(2,0)")
  assert ev("$('quickSlots').childElementCount")==width-1
  member,direct=ev("[plan[2][0].members[0],plan[2]["+str(width-1)+"]]")
  p.locator('#folderGrid .member').first.click()
  p.locator('#quickSlots button').last.click()
  p.wait_for_function("$('folderLayer').hidden")
  assert ev("[plan[2][0].members[0],plan[2]["+str(width-1)+"]]")==[direct,member]
  assert core.inventory(a._target(ev("writePlan()")))==core.inventory(a._state)
  before=ev("writePlan()")
  p.click('#rotatePad')
  assert ev("writePlan()")==before
  p.click('#rotatePad')
  assert ev("writePlan()")==before
 ev("d=>show(d)",d)
 assert ev("!tablet()&&dockLimit()===4&&folderSize()===9&&!$('systemDock').hidden")
 assert ev("gridColumns()===4&&!landscape()")
 assert not p.is_visible('#rotatePad')
 assert not errors,errors
 b.close()
