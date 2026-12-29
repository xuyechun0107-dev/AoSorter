from playwright.sync_api import sync_playwright
from tempfile import TemporaryDirectory
from pathlib import Path
import main, device

with TemporaryDirectory() as tmp,sync_playwright() as pw:
    device.HOME=Path(tmp)/'Backups'
    b=pw.chromium.launch(channel='msedge')
    p=b.new_page(viewport={'width':1010,'height':720})
    errors=[]
    p.on('pageerror',lambda err:errors.append(str(err)))
    p.set_default_timeout(5000)
    p.set_content(main.html())
    ev=p.evaluate
    ev("""async d=>{
      window.calls=[];window.answer='cancelled';window.statusCheck='conflict'
      window.pywebview={api:{usb_driver:async a=>{
        calls.push(a)
        return {status:a==='check'?statusCheck:answer,service:'libusb0',version:'552.0.0.0',reboot:answer==='connected'}
      }}}
      await show(d)
    }""",main.API().load('demo')['data'])
    p.click('#connectionHelp')
    assert ev('calls.length')==0
    p.click('#connectionClose')
    p.select_option('#channel','USB')
    for lang in main.LANGS:
        ev('l=>{locale=l;translateTemplate()}',lang)
        p.click('#connectionHelp')
        p.wait_for_selector('#usbAction')
        assert '552.0.0.0' in p.inner_text('#usbText') and 'libusb0' in p.inner_text('#usbText')
        assert ev('connectionBox.scrollWidth<=connectionBox.clientWidth && connectionBox.getBoundingClientRect().bottom<=innerHeight')
        p.click('#connectionClose')
    assert ev("calls.every(a=>a==='check') && calls.length===9")
    ev("locale='zh';translateTemplate();explainConnection('missing')")
    p.click('#usbAction')
    assert '取消' in p.inner_text('#usbText') and not p.is_visible('#usbAction')
    p.click('#connectionClose')
    ev("answer='connected';explainConnection('missing')")
    p.click('#usbAction')
    assert '重启' in p.inner_text('#usbText') and '已连接' in p.inner_text('#usbText')
    assert not p.is_visible('#usbAction')
    p.click('#connectionClose')
    ev("statusCheck='missing';answer='missing';explainConnection('transport')")
    assert '安装' in p.inner_text('#usbAction')
    p.click('#usbAction')
    assert ev("calls.at(-1)==='store'")
    p.click('#connectionClose')
    for status in ['unknown','multiple','normal','none']:
        ev("s=>{statusCheck=s;explainConnection('missing')}",status)
        assert not p.is_visible('#usbAction')
        p.click('#connectionClose')
    assert not errors,errors
    b.close()
    print('USB UI OK')
