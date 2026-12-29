"""Windows USB and Wi-Fi selectors with synthetic iPad and iPhone views."""
from pathlib import Path
from tempfile import TemporaryDirectory
from playwright.sync_api import sync_playwright
from test_tablet import sample
import main,device

with TemporaryDirectory() as tmp,sync_playwright() as pw:
    device.HOME=Path(tmp)/'Backups'
    a=main.API()
    d=a.load('demo')['data']
    a._state=sample()
    a._ios='27.2'
    a._channel='USB:iPad'
    a._key='test'
    m=a._view()
    b=pw.chromium.launch(channel='msedge')
    p=b.new_page(viewport={'width':1440,'height':870},offline=True)
    p.set_default_timeout(6000)
    errors=[]
    p.on('pageerror',lambda exc:errors.append(str(exc)))
    p.set_content(main.html())
    ev=p.evaluate
    ev("""([d,m])=>{
      window.calls=[]; window.applies=0;window.usbCount=0
      window.pywebview={api:{
        apple_service:()=>{calls.push('service');return 'running'},
        usb_driver:()=>{usbCount++;return {status:'none'}},
        load:channel=>{calls.push(channel);return {ok:true,data:{...(channel.endsWith('iPad')?m:d),channel}}},
        pictures:()=>({ok:true,data:{icons:{},tones:{}}}),
        apply:()=>{applies++;return {ok:false,error:'cancelled'}}
      }}
      return show(d)
    }""",[d,m])
    for transport in ['USB','Network']:
        channel=transport+':iPad'
        p.select_option('#channel',channel)
        p.click('#load')
        p.wait_for_function("v=>data.channel===v&&$('busy').hidden",arg=channel)
        assert ev("calls.slice(-2)") == ['service',channel]
        assert ev("tablet().cols===5 && !$('save').disabled && !$('history').disabled")
        assert not p.is_visible('#systemDock')
        assert ('Wi-Fi' if transport=='Network' else 'USB') in p.inner_text('#status')
        p.click('#connectionHelp')
        assert ev("connectionTitle.innerText.includes('iPad') && !usbCount")
        p.click('#connectionClose')
        ev("""()=>{const key=plan[1][15];plan[1][15]={name:'Test',origin:key,members:membersOf(key).reverse()};render();openFolder(1,15)}""")
        assert ev("folderGrid.childElementCount===16 && getComputedStyle(folderGrid).gridTemplateColumns.split(' ').length===4")
        ev('turnFolderPage(1)')
        assert ev('folderGrid.childElementCount===3')
        ev('closeFolder()')
        labels=set()
        for lang in main.LANGS:
            ev('v=>{locale=v;translateTemplate();render()}',lang)
            assert ev("$('apply').textContent.includes('iPad') && !$('apply').disabled")
            labels.add(p.inner_text('#tabletHint'))
        assert len(labels)==9
        n=ev('applies')
        p.click('#apply')
        p.wait_for_function('n=>applies===n+1',arg=n)
        p.select_option('#channel',transport+':iPhone')
        assert ev("$('apply').disabled && $('save').disabled && $('history').disabled")
        assert not ev('write(null)') and ev('applies')==n+1
        p.click('#load')
        p.wait_for_function("!tablet() && data.channel.endsWith('iPhone')")
        assert ev("folderSize()===9 && dockLimit()===4 && $('apply').textContent.includes('iPhone')")
    assert not errors,errors
    b.close()
    print('PASS service precheck, USB/Wi-Fi model selection, iPad 16+3, 9 languages, switch guard, iPhone reset')
