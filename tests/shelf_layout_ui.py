from tempfile import TemporaryDirectory
from pathlib import Path
from playwright.sync_api import sync_playwright
from copy import deepcopy
import main,device
with TemporaryDirectory() as tmp,sync_playwright() as pw:
 device.HOME=Path(tmp)/'Backups'
 a=main.API()
 s=main.demo()
 s[2][0:2]=[dict(listType='folder',displayName='文件夹',iconLists=[s[2][:2]+[deepcopy(s[2][3])]])]
 a._channel='USB';a._key='mock';a._state=s;a._ios='18'
 a._installed={k:dict(displayName=k,bundleIdentifier=k,displayIdentifier=k) for k in (f'test{i}' for i in range(13))}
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
 ev("()=>{$('packing').value='pairs';return generate()}")
 p.wait_for_timeout(180)
 assert ev('parked.size===14 && shelfOpen && scenePlan!==null')
 def check():
  p.wait_for_timeout(110)
  bounds=ev("""()=>{
   const rect=s=>document.querySelector(s).getBoundingClientRect()
   const limit=rect('footer').top
   const list=$('shelfList')
   return {overflow:document.querySelector('main').scrollHeight-document.querySelector('main').clientHeight,
     bottom:Math.max(...['#builder','.pager','#dockTools','main>section','#dropRail','.right'].map(s=>rect(s).bottom))-limit,
     clipped:[...document.querySelectorAll('.screen,.stage:not([hidden]) .phone')].some(x=>x.getBoundingClientRect().bottom>rect('#dockTools').top+1),
     scrollable:list.scrollHeight>list.clientHeight}
  }""")
  assert bounds['overflow']<=1 and bounds['bottom']<=1 and not bounds['clipped'],bounds
  assert not errors,errors
  return bounds
 assert check()['scrollable']
 # Reproduce the four visible phones and the Windows 125% logical viewport.
 ev("()=>{while(plan.length<5)plan.push([]);render()}")
 for width,height in [(1506,834),(1884,1042),(1010,720),(1440,870)]:
  p.set_viewport_size(dict(width=width,height=height))
  for mode in ['one','many']:
   p.click('#'+mode)
   check()
   ev("()=>{$('shelfList').scrollTop=10000}")
   assert ev("$('shelfList').scrollTop>0 && document.querySelector('main').scrollTop===0")
   ev("$('shelfToggle').click()")
   check()
   ev("$('shelfToggle').click()")
   assert check()['scrollable']
  print(width,height,'OK')
 ev("()=>{while(plan.length<10)plan.push([]);render()}")
 p.click('#allScreens')
 check()
 b.close()
