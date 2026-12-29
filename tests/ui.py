import main,webview,sys,traceback,time,tempfile
from pathlib import Path
_test_dir=tempfile.TemporaryDirectory()
main.device.HOME=Path(_test_dir.name)/'Backups'
sys.argv.append('--check-demo')
api=main.API()
w=webview.create_window('AoSorter test',html=main.html(),js_api=api,width=1180,height=810)
passed=False
def smoke():
 global passed
 try:
  ev=w.evaluate_js
  def wait(expr):
   for _ in range(250):
    if ev(expr):return
    time.sleep(.15)
   raise RuntimeError(ev('document.body.innerText.slice(-220)'))
  wait("document.querySelectorAll('.tile').length>0")
  ev("$('one').click()")
  for delta,expected in [(100,2),(-100,1)]:
   ev(f"$('phone').dispatchEvent(new WheelEvent('wheel',{{bubbles:true,cancelable:true,deltaY:{delta}}}))")
   assert ev("page")==expected
  print('WebView2 desktop wheel OK')
  ev("$('many').click()")
  for delta,expected in [(100,True),(-100,False)]:
   ev(f"overview.dispatchEvent(new WheelEvent('wheel',{{bubbles:true,cancelable:true,deltaY:{delta}}}))")
   assert ev('overview.scrollLeft>0')==expected
  ev("$('allScreens').click()")
  assert ev("overview.scrollWidth<=overview.clientWidth+1 && overview.scrollHeight<=overview.clientHeight+1 && overview.children.length===5")
  ev("$('many').click();$('one').click()")
  print('WebView2 four across, wheel and all pages OK')
  def check_width():
   widths=ev('''[document.querySelector('#phone').clientWidth,document.querySelector('#phone').clientHeight,document.querySelector('#grid .tile.app .art').clientWidth,document.querySelector('#dock .tile .art').clientWidth]''')
   print('actual frame and app widths',widths)
   w,h,a,b=widths
   assert w>=210 and .46<w/h<.53 and a>=30 and b>=30
  check_width()
  print('demo',ev("document.querySelectorAll('.tile').length"))
  def generate():
   ev("$('generate').click()")
   wait("$('busy').hidden")
   assert not ev("pending"),ev("$('note').textContent")
   api._target(ev("scenePlan?({style:'scenes',...scenePlan,...visibility()}):plan"))
   print(ev("$('note').textContent"))
  generate()
  assert ev("document.querySelectorAll('.tile.folder').length>0")
  if '--device' in sys.argv:
   channel='USB' if '--usb' in sys.argv else 'Network'
   ev(f"$('channel').value='{channel}';$('load').click()")
   wait(f"data.channel==='{channel}' && $('busy').hidden")
   print(channel, 'icons',ev("Object.keys(pics).length"))
   if len(api._state)>2:
    wait("document.querySelectorAll('.screen').length===data.pages.length-1")
    sizes=ev("""Array.from(document.querySelectorAll('.screen .phone'),el=>[el.clientWidth,el.scrollHeight-el.clientHeight,el.querySelectorAll('.grid>.tile').length,el.querySelectorAll('.dock>.tile').length])""")
    print('overview',sizes)
    assert all(x[0]>=180 and x[1]<=1 and x[2]==len(api._state[i]) and x[3]==len(api._state[0]) for i,x in enumerate(sizes,1))
    ev("$('next').click();$('one').click()")
    wait("$('phone').clientWidth>200")
   for i in range(1,len(api._state)):
    ev(f"page={i};render()")
    wait("Array.from(document.images).every(img=>img.complete && img.naturalWidth>0)")
    dims=ev("""(()=>{const phone=$('phone'), dock=$('dock')
     return [phone.scrollHeight-phone.clientHeight,
       Math.round(dock.getBoundingClientRect().bottom-phone.getBoundingClientRect().bottom),
       document.querySelectorAll('#grid>.tile').length,
       document.querySelectorAll('#grid>.widget').length]})()""")
    check_width()
    print('page',i,dims)
    assert dims[0]<=1 and dims[1]<=0 and dims[2]==len(api._state[i])
  for i in range(4):
   ev(f"$('modes').children[{i}].click()")
   generate()
   ev("page=plan.length-1;render();$('compare').click();$('compare').click()")
   assert ev("page<plan.length && !original")
  ev("""$('modes').children[1].click();$('packing').value='rows';$('home').value='auto';$('home').onchange();
    $('reset').click();document.querySelector('.screen .grid .tile[data-slot]').click();$('fav').click()""")
  assert ev("fav.size===1 && !$('pins') && $('picker').hidden")
  ev("$('pin').click();$('target').value='2';$('target').onchange()")
  assert ev("fav.size===0 && draft.pins.length===1 && $('favoriteOrder').length===5")
  generate()
  assert ev("plan[1].includes(draft.pins[0])")
  ev("""$('newPage').value='自定义';$('newPage').onchange();$('sceneName').value='旅行';$('addScene').click();$('choices').children[1].click()""")
  wait("$('busy').hidden && sceneMembers(sceneCandidates())[0].keys.length>0")
  generate()
  assert ev("scenePlan.names.at(-1)==='旅行'")
  ev("$('targets').children[0].click();$('remove').click()")
  generate()
  assert ev("!scenePlan.names.includes('旅行')")
  passed=True
 except Exception:traceback.print_exc()
 finally:w.destroy()
webview.start(smoke,gui='edgechromium',private_mode=True)
sys.exit(0 if passed else 1)
