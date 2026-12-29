"""Exercise the installed Windows UI with an isolated demo store, never a phone."""
from pathlib import Path
import tempfile
import time
import webview
import device
from i18n import LANGS, tr


def check_demo(api_class, html, version):
    with tempfile.TemporaryDirectory(prefix='AoSorter-Demo-') as tmp:
        device.HOME = Path(tmp)/'Backups'
        def offline(*args, **kwargs):
            raise RuntimeError('Demo only')
        device.connect = device.commit = device.save = offline
        api = api_class()
        window = webview.create_window('AoSorter '+version, html=html(), js_api=api,
                                       width=1520, height=870, min_size=(1010,720))
        checks=[]
        def run():
            ev=window.evaluate_js
            def wait(label,expr):
                for _ in range(150):
                    if ev('Boolean('+expr+')'):
                        checks.append('PASS '+label)
                        return
                    time.sleep(.1)
                raise RuntimeError(label)
            try:
                wait('WebView2 demo '+version,
                     "navigator.userAgent.includes('Edg/') && data?.channel==='demo' && $('apply').disabled && document.querySelector('.tile')")
                ev('''window.demoViewportPages=()=>{const b=overview.getBoundingClientRect();
                    return Array.from(overview.children).filter(c=>{const r=c.getBoundingClientRect();
                    return r.left>=b.left-1&&r.right<=b.right+1&&r.top>=b.top-1&&r.bottom<=b.bottom+1}).map(c=>+c.dataset.page).join(',')};
                    $('many').click()''')
                wait('four across', "demoViewportPages()==='1,2,3,4'")
                for delta,expected in [(120,'2,3,4,5'),(-120,'1,2,3,4')]:
                    ev("overview.dispatchEvent(new WheelEvent('wheel',{bubbles:true,cancelable:true,deltaY:%d}))"%delta)
                    wait('wheel '+expected,"demoViewportPages()==='%s'"%expected)
                for n in [5,8,12,15]:
                    ev("reset();while(plan.length<=%d)plan.push([]);$('many').click()"%n)
                    wait('four of '+str(n),"demoViewportPages()==='1,2,3,4'")
                    ev("for(let i=0;i<20;i++)scrollOverview(1)")
                    wait('end '+str(n),"demoViewportPages()==='%s'"%','.join(map(str,range(n-3,n+1))))
                    ev("$('allScreens').click()")
                    wait('all '+str(n),"demoViewportPages()==='%s' && overview.scrollWidth<=overview.clientWidth+1 && overview.scrollHeight<=overview.clientHeight+1"%','.join(map(str,range(1,n+1))))
                ev("reset();$('one').click()")
                ev("$('home').value='auto';$('home').dispatchEvent(new Event('change'));$('generate').click()")
                wait('default preview', "scenePlan && !pending && $('busy').hidden && plan.length>1")
                # Keep an unlocked third page after grouping built-in apps.
                ev("$('limit').value='6';$('limit').dispatchEvent(new Event('change'));$('generate').click()")
                wait('preview', "scenePlan && !pending && $('busy').hidden && plan.length>3")
                ev("document.querySelector('.screen[data-page=\"1\"] .lockControl button').click();document.querySelector('.screen[data-page=\"2\"] .lockControl button').click();window.keepRows=JSON.stringify(plan.slice(1,3))")
                ev("for(const [id,v] of [['packing','pairs'],['favoriteOrder','low']]){$(id).value=v;$(id).dispatchEvent(new Event('change'))};$('generate').click()")
                wait('two locked pages', "pageLocks.size===2 && !pending && $('busy').hidden && JSON.stringify(plan.slice(1,3))===window.keepRows")
                for lang in LANGS:
                    ev(f"$('language').value='{lang}';$('language').dispatchEvent(new Event('change'))")
                    wait(lang,f"locale==='{lang}' && !languagePicker.disabled && $('load').textContent==={tr(lang,'读取设备')!r}")
                checks.append('OK')
            except Exception as exc:
                checks.append('FAIL '+(str(exc) if type(exc) is RuntimeError else type(exc).__name__))
            finally:
                window.destroy()
        webview.start(run,gui='edgechromium',private_mode=True)
        with Path('AoSorter-check.txt').open('x',encoding='utf8') as f:
            f.write('\n'.join(checks)+'\n')
        return 0 if checks and checks[-1]=='OK' else 1
