import main
from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
 b=pw.chromium.launch(channel='msedge' if __import__('sys').platform=='win32' else 'chrome')
 p=b.new_page(viewport={'width':1520,'height':870})
 errors=[]
 p.on('pageerror',lambda e:errors.append(str(e)))
 p.set_default_timeout(5000)
 p.set_content(main.html())
 a=main.API()
 d=a.load('demo')['data']
 ids=['USB:'+'a'*64+':iPhone','USB:'+'b'*64+':iPhone','Network:'+'a'*64+':iPhone']
 p.evaluate("""async ids=>{
  window.writes=0
  window.pywebview={api:{apply:()=>{writes++;return {ok:false}},device_choices:()=>ids.map(value=>({value,name:'Phone'})),pictures:()=>({ok:true,data:{icons:{},tones:{}}})}}
  await refreshDevices()
 }""",ids)
 assert p.locator('#channel option').all_text_contents()[:3]==['Phone · aaaaaa · USB','Phone · bbbbbb · USB','Phone · aaaaaa · Wi-Fi']
 d.update(selection=ids[0],deviceName='Phone',channel='USB',ios='27')
 p.evaluate('d=>show(d)',d)
 assert p.inner_text('#status')=='Phone · aaaaaa · USB'
 assert p.is_enabled('#history')
 p.select_option('#channel',ids[1])
 assert all(p.is_disabled('#'+k) for k in ('history','save','apply'))
 assert not p.evaluate('write(null)') and not p.evaluate("write('old.plist')")
 assert p.evaluate('writes')==0
 p.select_option('#channel',ids[0])
 assert p.is_enabled('#history')
 p.select_option('#channel',ids[2])
 d.update(selection=ids[2],channel='Network')
 p.evaluate('d=>show(d)',d)
 assert p.inner_text('#status')=='Phone · aaaaaa · Wi-Fi'
 assert p.eval_on_selector_all('#channel option:not([hidden])','os=>os.map(o=>o.value)')==ids+['Network','USB','demo','refresh']
 assert p.locator('#channel option:disabled').count()==0
 assert p.locator('#channel').bounding_box()['width']<220
 for ch in ('USB','Network'):
  p.select_option('#channel',ch)
  p.evaluate('refreshDevices()')
  assert p.input_value('#channel')==ch
 p.select_option('#channel',ids[2])
 p.evaluate("async id=>{window.pywebview.api.device_choices=()=>[{value:id,name:'Other'}];await refreshDevices()}",ids[1])
 assert p.input_value('#channel')==ids[1]
 assert p.locator('#channel [data-device]').count()==1
 assert p.is_disabled('#history') and p.is_disabled('#apply')
 p.evaluate("async()=>{window.pywebview.api.device_choices=()=>[];await refreshDevices()}")
 assert p.locator('#channel [data-device]').count()==0 and p.is_disabled('#history')
 assert p.input_value('#channel')=='Network'
 assert all(p.is_disabled('#'+k) for k in ('history','save','apply'))
 assert not p.evaluate('write(null)')
 assert p.evaluate("Array.from(channelPicker.options).filter(o=>!o.hidden&&!o.disabled).map(o=>o.value)")==['Network','USB','demo','refresh']
 # A disconnected phone returning on the same channel must be read again.
 p.evaluate("async id=>{window.pywebview.api.device_choices=()=>[{value:id,name:'Phone'}];await refreshDevices()}",ids[2])
 assert p.input_value('#channel')==ids[2] and p.is_disabled('#history')
 assert not p.evaluate("write('old.plist')") and p.evaluate('writes')==0
 p.evaluate("async()=>{window.pywebview.api.device_choices=()=>[];await refreshDevices()}")
 p.select_option('#channel','USB')
 d.update(selection=ids[0],channel=ids[0])
 p.evaluate("d=>{window.reads=[];window.pywebview.api.load=ch=>{reads.push(ch);return {ok:true,data:d}}}",d)
 p.click('#load')
 p.wait_for_function("data.selection===channelPicker.value&&!wrongDevice()")
 assert p.evaluate('reads')==['USB'] and p.is_enabled('#history')
 assert p.eval_on_selector_all('#channel option:not([hidden])','os=>os.map(o=>o.value)')==[ids[0],'Network','USB','demo','refresh']
 # Refresh via the user entry and test short-label collisions.
 twins=[ids[0],'USB:'+'a'*6+'b'*58+':iPhone']
 p.evaluate("ids=>{window.pywebview.api.device_choices=()=>ids.map(value=>({value,name:'Phone'}))}",twins)
 p.select_option('#channel','refresh')
 p.wait_for_function("channelPicker.querySelectorAll('[data-device]').length===2")
 assert len(set(p.locator('#channel [data-device]').all_text_contents()))==2
 # Switching from Wi-Fi to USB must never silently choose the other phone.
 d.update(selection=ids[2],channel=ids[2])
 p.evaluate('d=>show(d)',d)
 p.evaluate("id=>{window.pywebview.api.device_choices=()=>[{value:id,name:'Other'}]}",ids[1])
 p.click('#connectionHelp')
 p.click('#connectionUSB')
 p.wait_for_function("!scanning&&channelPicker.querySelectorAll('[data-device]').length===1")
 assert p.evaluate('reads')==['USB'] and p.input_value('#channel')==ids[1]
 assert not p.evaluate('write(null)') and p.evaluate('writes')==0
 # A focus refresh with no devices restores both generic transports.
 p.evaluate("()=>{window.pywebview.api.device_choices=()=>[];window.dispatchEvent(new Event('focus'))}")
 p.wait_for_function("!scanning&&!channelPicker.querySelector('[data-device]')")
 assert p.input_value('#channel')=='Network'
 d.update(selection=ids[2],channel=ids[2])
 p.evaluate("d=>{window.pywebview.api.load=ch=>{reads.push(ch);return {ok:true,data:d}}}",d)
 p.click('#load')
 p.wait_for_function("data.selection===channelPicker.value&&!wrongDevice()")
 assert p.evaluate('reads')==['USB','Network']
 assert p.is_enabled('#history') and p.evaluate('writes')==0
 # Independently measure the live control for short and long labels.
 for width in (1010,1520):
  p.set_viewport_size(dict(width=width,height=800))
  sizes=[]
  for name in ('A','Office Phone','测试设备很长的名称'*8):
   p.evaluate("async ([id,name])=>{window.pywebview.api.device_choices=()=>[{value:id,name}];await refreshDevices()}",[ids[2],name])
   size=p.locator('#channel').bounding_box()['width']
   sizes.append(size)
   assert p.get_attribute('#channel','title')==name+' · Wi-Fi'
   assert p.evaluate("channelPicker.getBoundingClientRect().right<=innerWidth && document.documentElement.scrollWidth<=innerWidth")
  assert 110<=sizes[0]<sizes[1]<=sizes[2]<=min(260,width*.16)+1,sizes
  print(width,sizes)
 for lang in main.LANGS:
  p.evaluate("l=>{locale=l;translateTemplate();explainConnection('multiple')}",lang)
  assert p.inner_text('#connectionTitle')==main.tr(lang,'检测到多台设备，请按名称选择后读取')
  assert p.inner_text('#connectionSteps').strip()
  p.click('#connectionClose')
  assert p.eval_on_selector_all('#channel option:not([hidden]):not(:disabled)','os=>os.map(o=>o.value)')==[ids[2],'Network','USB','demo','refresh']
 assert not errors,errors
 b.close()
 print('picker OK')
