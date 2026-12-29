from tempfile import TemporaryDirectory
from pathlib import Path
from playwright.sync_api import sync_playwright
import main,device
with TemporaryDirectory() as tmp,sync_playwright() as pw:
 device.HOME=Path(tmp)/'Backups'
 a=main.API()
 b=pw.chromium.launch(channel='msedge' if __import__('sys').platform=='win32' else 'chrome')
 p=b.new_page(viewport={'width':1520,'height':870})
 errors=[]
 p.on('pageerror',lambda e:errors.append(str(e)))
 p.set_default_timeout(2200)
 p.set_content(main.html())
 ev=p.evaluate
 ev("d=>{window.pywebview={api:{}};return show(d)}",a.load('demo')['data'])
 p.click('#many')
 p.hover('#overview')
 visible="""()=>{const box=overview.getBoundingClientRect();return [...overview.children].filter(x=>{const r=x.getBoundingClientRect();return r.left>=box.left-1&&r.right<=box.right+1&&r.top>=box.top-1&&r.bottom<=box.bottom+1}).map(x=>+x.dataset.page)}"""
 print('before',ev(visible))
 p.mouse.wheel(0,100);p.wait_for_timeout(260)
 print('after',ev(visible))
 assert ev(visible)==[2,3,4,5]
 p.mouse.wheel(0,-100);p.wait_for_timeout(250)
 assert ev(visible)==[1,2,3,4]
 for n in [5,8,12,15]:
  ev("""n=>{plan=clone(data.pages);while(plan.length<=n)plan.push([]);page=1;$('many').click()}""",n)
  for width,height in [(1010,720),(1440,860),(1920,1080)]:
   p.set_viewport_size(dict(width=width,height=height))
   p.click('#many')
   p.wait_for_timeout(80)
   assert len(ev(visible))==4,(width,n,ev(visible))
   ev("""()=>{for(let i=0;i<30;i++)scrollOverview(1)}""")
   assert ev(visible)==list(range(n-3,n+1)),(width,n,ev(visible))
   p.click('#allScreens')
   p.wait_for_timeout(80)
   print(width,n,ev("overview.style.getPropertyValue('--width')"),len(ev(visible)))
   assert len(ev(visible))==n,(width,height,n,ev(visible))
   assert ev("overview.scrollWidth<=overview.clientWidth+1&&overview.scrollHeight<=overview.clientHeight+1")
   p.click('#many')
   assert ev("page") in ev(visible)
   ev("page=1;render()")
 p.click('#allScreens')
 p.click('.screen:nth-child(5)>button')
 assert ev('!multi && page===5')
 p.click('#many')
 assert 5 in ev(visible)
 p.click('#compare')
 assert ev('original&&overview.children.length===5')
 assert not errors,errors
 b.close()
