from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from playwright.sync_api import sync_playwright
import main

with TemporaryDirectory() as tmp,sync_playwright() as pw:
    main.device.HOME=Path(tmp)/'Backups'
    a=main.API()
    a._channel='USB';a._key='mock';a._ios='18';a._state=main.demo();a._build='test'
    d=a._view()
    d['mac']=True
    with patch.object(main.sys,'platform','darwin'),patch.object(a,'_confirm'),patch('frequency.read_activity',side_effect=PermissionError()):
        denied=a.frequency(d['token'])
    assert denied['data']=={'permissionRequired':True}
    b=pw.chromium.launch(channel='msedge' if __import__('sys').platform=='win32' else 'chrome')
    p=b.new_page(viewport={'width':1200,'height':780})
    p.set_default_timeout(3000)
    p.set_content(main.html())
    p.evaluate("""([d,denied])=>{
      window.opened=0
      window.pywebview={api:{pictures:()=>({ok:true,data:{icons:{},tones:{}}}),frequency:()=>denied,open_frequency_settings:()=>{opened++;return {ok:true,data:true}}}}
      return show(d)
    }""",[d,denied])
    before=p.evaluate('plan')
    p.click('#freq')
    assert p.is_visible('#freqDialog') and p.evaluate('opened')==0
    p.click('#freqSkip')
    assert not p.is_visible('#freqDialog') and p.evaluate('opened')==0
    p.click('#freqHelp')
    p.click('#freqSettings')
    assert p.evaluate('opened')==1 and p.evaluate('plan')==before
    assert not p.is_visible('#freqDialog')
    b.close()
    print('Permission dialog, cancel, reopen, simulated settings action, layout OK')
