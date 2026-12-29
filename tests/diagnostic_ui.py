from tempfile import TemporaryDirectory
from pathlib import Path
from playwright.sync_api import sync_playwright
import main,device
from i18n import LANGS
with TemporaryDirectory() as tmp,sync_playwright() as pw:
    device.HOME=Path(tmp)/'Backups'
    d=main.API().load('demo')['data']
    d['mac']=False
    b=pw.chromium.launch(channel='msedge' if __import__('sys').platform=='win32' else 'chrome')
    p=b.new_page(viewport={'width':1010,'height':720})
    errors=[]
    p.on('pageerror',lambda error:errors.append(str(error)))
    p.set_default_timeout(2500)
    p.set_content(main.html())
    p.evaluate("""d=>{window.reads=0;window.pywebview={api:{load:(ch)=>{reads++;return window.result},pictures:()=>({ok:true,data:{icons:{},tones:{}}})}};return show(d)}""",d)
    for lang in LANGS:
        p.evaluate('l=>{locale=l;translateTemplate()}',lang)
        p.click('#connectionHelp')
        assert 'Wi-Fi' in p.inner_text('#connectionSteps')
        assert p.evaluate("document.querySelector('#connectionBox').scrollWidth<=document.querySelector('#connectionBox').clientWidth")
        p.click('#connectionClose')
    p.evaluate("locale='zh';translateTemplate()")
    for issue in ['missing','multiple','trust','locked','access','transport','timeout','service','read']:
        p.evaluate("i=>window.result={ok:false,error:'failed',issue:i}",issue)
        p.click('#load')
        p.wait_for_selector('#connectionBox')
        assert 'Apple 设备或 iTunes' in p.inner_text('#connectionSteps')
        assert p.inner_text('#connectionTitle')
        if issue!='read':p.click('#connectionClose')
    d.update(channel='USB',ios='18',libraryError=True)
    p.evaluate("d=>window.result={ok:true,data:d}",d)
    p.click('#connectionUSB')
    p.wait_for_selector('#connectionBox')
    assert '清单' in p.inner_text('#connectionTitle')
    before=p.evaluate('reads')
    p.evaluate("window.result.data.libraryError=false")
    p.click('#connectionRetry')
    p.wait_for_function("!$('connectionBox').open && data.libraryError===false")
    assert p.evaluate('reads')==before+1 and p.input_value('#channel')=='USB'
    p.evaluate('''async()=>{window.calls=[];window.retries=0;const api=window.pywebview.api;
      api.apple_service=x=>{calls.push(x);return 'running'};
      api.retry_storage=()=>++retries===1?{ok:false,issue:'storage',error:'failure'}:{ok:true,data:'zh'};
      api.load=ch=>({ok:true,data:{...data,channel:'demo',recovery:false}});
      await show({...data,channel:'demo',recovery:true})}''')
    p.click('#connectionRetry')
    p.wait_for_selector('#connectionBox')
    assert p.evaluate('retries===1 && !calls.length')
    p.click('#connectionRetry')
    p.wait_for_function("!data.recovery && calls.length===1 && !connectionBox.open")
    assert p.evaluate("retries===2 && calls[0]==='check'")
    assert not errors,errors
    b.close()
    print('9 languages, connection steps, USB fallback, partial inventory and retry OK')
