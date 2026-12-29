"""Read-only backup viewer regression with synthetic device profiles."""
from pathlib import Path
from tempfile import TemporaryDirectory
from playwright.sync_api import sync_playwright
from test_tablet import sample,icon
import main,device,core,sys

with TemporaryDirectory() as tmp,sync_playwright() as pw:
 device.HOME=Path(tmp)/'Backups'
 a=main.API()
 browser=pw.chromium.launch(channel='msedge' if sys.platform=='win32' else 'chrome')
 p=browser.new_page(viewport={'width':1520,'height':870})
 p.set_default_timeout(3500)
 errors=[]
 p.on('pageerror',lambda e:errors.append(str(e)))
 for method in ('backup_list','preview_backup'):p.expose_function(method,getattr(a,method))
 p.set_content(main.html())
 ev=p.evaluate
 for key,dock,rows in [('pad',6,6),('wide',20,6),('landscape',6,6),('landscape-wide',20,6),('phone',4,5),('phone7',4,7)]:
  state=sample()
  if dock==4:
   state=core.PhoneLayout([state[0][:4],[state[1][0]]+[icon(n) for n in range(rows*4-4)],[icon(n+50) for n in range(rows*4)]],rows)
  else:state[0]=[icon(n+200) for n in range(dock)]
  state.extend([[icon(n)] for n in range(300,304)])
  a._state=state;a._key=key;a._channel='USB';a._ios='27'
  ev("c=>$('channel').value=c",a._channel)
  device.save(key,state,True)
  ev("d=>{window.pywebview={api:{pictures:()=>({ok:true,data:{icons:{},tones:{}}}),backup_list,preview_backup}};return show(d)}",a._view())
  horizontal=key.startswith('landscape')
  if horizontal!=ev('landscape()'):p.click('#rotatePad')
  p.click('#history')
  p.wait_for_selector('.backupScreen')
  assert ev('archiveStrip.childElementCount')==len(state)-1
  for w,h,zoom in [(1520,870,1),(1010,720,1),(1200,800,1),(1520,870,1.25),(1200,800,.9)]:
   ev('z=>archive.style.zoom=z',zoom)
   p.set_viewport_size(dict(width=w,height=h))
   p.wait_for_timeout(180)
   for i,screen in enumerate(ev("""()=>[...archiveStrip.children].map(card=>{
     const grid=card.children[1],dock=card.children[2],r=x=>x.getBoundingClientRect()
     return [getComputedStyle(grid).gridTemplateColumns.split(' ').length,getComputedStyle(grid).gridTemplateRows.split(' ').length,
       dock.children.length,new Set([...dock.children].map(x=>r(x).y)).size,
       r(card).width/r(card).height, r(card).height<=r(archiveStrip).height && card.offsetHeight<=archiveStrip.clientHeight,
       [...card.querySelectorAll('.backupTile')].every(x=>r(x).bottom<=r(x.parentNode).bottom+1&&r(x.firstChild).bottom<=r(x).bottom+1&&r(x.firstChild).right<=r(x).right+1&&r(x.firstChild).width>5)]
   })""")):
    expected=[6,4 if i==0 else 5] if horizontal else [4 if i==0 or dock==4 else 5,rows]
    assert screen[:4]==expected+[dock,1],screen
    ratio=1/.72 if horizontal else .505 if dock==4 else .72
    assert abs(screen[4]-ratio)<(.012 if horizontal else .005) and all(screen[5:]),(w,zoom,key,i,screen)
   if horizontal:
    width,available,limit=ev("""()=>[archiveStrip.firstChild.offsetWidth,archiveStrip.clientWidth,(archiveStrip.clientHeight-6)/.72]""")
    assert min(440,available,limit)-1<=width<=available,(key,w,zoom,width,available,limit)
    print(key,w,zoom,width,flush=True)
   if w==1010:
    p.hover('#archivePages')
    p.mouse.wheel(0,260)
    p.wait_for_function('archiveStrip.scrollLeft>0')
    p.mouse.wheel(0,4000)
    p.wait_for_function('archiveStrip.scrollLeft+archiveStrip.clientWidth>=archiveStrip.scrollWidth-1')
    p.mouse.wheel(0,-4000)
    p.wait_for_function('archiveStrip.scrollLeft===0')
  ev("archive.style.zoom=''")
  p.click('#archiveClose')
  if dock!=4:
   for rotated in [not horizontal,horizontal]:
    p.click('#rotatePad')
    p.click('#history')
    p.wait_for_selector('.backupScreen')
    sizes=ev("""()=>[...archiveStrip.children].map(card=>{
     const grid=getComputedStyle(card.children[1])
     return [grid.gridTemplateColumns.split(' ').length,grid.gridTemplateRows.split(' ').length,
      new Set([...card.children[2].children].map(x=>x.getBoundingClientRect().y)).size]
    })""")
    for i,size in enumerate(sizes):
     cols=5 if i else 4
     assert size==([6,cols,1] if rotated else [cols,6,1]),sizes
    p.click('#archiveClose')
  print(key,'OK')
 state=sample()
 a._state=state;a._key='extras'
 device.save(a._key,state)
 state[-1].extend([icon(10),icon(11),dict(gridSize='medium'),dict(gridSize='large')])
 ev("d=>show(d)",a._view())
 p.click('#history')
 p.wait_for_function("archiveStrip.children.length===4 && !$('restore').disabled")
 assert '2' in p.inner_text('#archiveStatus')
 assert not errors,errors
 browser.close()
