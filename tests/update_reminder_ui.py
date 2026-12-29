import main,sys
from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
 b=pw.chromium.launch(channel='msedge' if sys.platform=='win32' else 'chrome')
 for new in [True,False,True]:
  p=b.new_page(viewport=dict(width=1010,height=720))
  p.set_default_timeout(4000)
  p.set_content(main.html())
  ev=p.evaluate
  ev("""newer=>{
   window.hasNew=newer;window.installs=0;window.ready=false
   window.pywebview={api:{release_info:()=>({version:'0.0.42',newer:hasNew,notes:{zh:'更新内容'}}),
    install_release:()=>{installs++;return false}}}
   data={version:'0.0.41'};$('busy').hidden=true
   feedbackBox.showModal()
  }""",new)
  ev('refreshRelease()')
  assert p.is_hidden('#releaseBox')
  ev('feedbackBox.close()')
  if not new:
   p.wait_for_timeout(600)
   assert p.is_hidden('#releaseBox')
   ev('hasNew=true;refreshRelease()')
  p.wait_for_selector('#releaseBox')
  assert p.inner_text('#releaseNotes')=='更新内容'
  p.click('#later')
  ev('refreshRelease()')
  assert p.is_hidden('#releaseBox') and ev("updateButton.classList.contains('hasUpdate')")
  p.click('#checkRelease')
  p.wait_for_selector('#releaseBox')
  p.keyboard.press('Escape')
  ev('refreshRelease()')
  assert p.is_hidden('#releaseBox') and ev('installs')==0
  p.click('#checkRelease')
  p.wait_for_selector('#installNow')
  p.click('#checkRelease')
  assert p.is_hidden('#releaseBox') and ev('installs')==0
  p.click('#checkRelease')
  p.click('#installNow')
  assert ev('installs')==1
  p.close()
 for mode in ('offline','current','busy','new','new'):
  p=b.new_page()
  p.set_default_timeout(6000)
  p.set_content(main.html())
  ev=p.evaluate
  ev("""mode=>{
   window.calls=0;window.installs=[];window.mode=mode;
   window.setInterval=(fn,t)=>{if(t===21600000)window.tick=fn};
   window.pywebview={api:{load:async()=>({ok:true,data:null}),release_info:async()=>{
    calls++;if(window.mode==='offline')throw Error('offline')
    return {newer:window.mode!=='current',version:'0.0.42',notes:{zh:'内容'}}
   },install_release:v=>{installs.push(v);return false}}}
   window.dispatchEvent(new Event('pywebviewready'))
  }""",mode)
  p.wait_for_function("calls===1&&!checking&&$('busy').hidden")
  ev("data={version:'0.0.41'}; $('busy').hidden=window.mode!=='busy'")
  if mode in ('offline','current'):
   p.wait_for_timeout(650)
   assert p.is_hidden('#releaseBox')
   p.click('#checkRelease')
   assert ('连接失败' if mode=='offline' else '已是最新版本') in p.inner_text('#releaseVersion')
   assert p.is_hidden('#installNow')
   p.click('#later')
   ev("window.mode='new';tick()")
  if mode=='busy':
   p.wait_for_timeout(650)
   assert p.is_hidden('#releaseBox')
   ev("$('busy').hidden=true")
  p.wait_for_selector('#releaseBox')
  p.click('#later')
  n=ev('calls')
  ev('tick()')
  p.wait_for_function('n=>calls===n+1&&!checking',arg=n)
  assert p.is_hidden('#releaseBox') and ev('installs')==[]
  p.click('#checkRelease')
  p.click('#installNow')
  assert ev('installs')==['0.0.42']
  print(mode,'startup/interval/explicit install PASS')
  p.close()
 b.close()
 print('startup, defer, later update, dismiss, repeat, manual reopen and relaunch OK')
