"""Drive only the private WebView2 demo, without global mouse events or a phone."""
import sys, json, time, tempfile, traceback
from pathlib import Path
import main, device, webview

sys.argv.append('--check-demo')
with tempfile.TemporaryDirectory() as tmp:
    device.HOME=Path(tmp)/'Backups'
    def offline(*args,**kwargs):
        raise AssertionError('offline demo')
    device.connect=device.save=device.commit=offline
    demo=main.demo()
    demo[1][1:11]=[dict(listType='folder',displayName='Demo',iconLists=[demo[1][1:10],demo[1][10:11]])]
    main.demo=lambda:demo
    w=webview.create_window('AoSorter WebView2 demo',html=main.html(),js_api=main.API(),width=1440,height=860)
    passed=False
    def run():
        global passed
        try:
            from System import Func,Object
            ev=w.evaluate_js
            def wait(expr):
                for _ in range(100):
                    if ev('Boolean('+expr+')'):return
                    time.sleep(.08)
                raise AssertionError(expr)
            wait("data?.channel==='demo' && document.querySelector('.tile') && navigator.userAgent.includes('Edg/')")
            view=w.native.browser.webview
            def mouse(kind,x,y,**kw):
                params=json.dumps(dict(type=kind,x=x,y=y,**kw))
                job=view.Invoke(Func[Object](lambda:view.CoreWebView2.CallDevToolsProtocolMethodAsync('Input.dispatchMouseEvent',params)))
                if not job.Wait(5000):raise TimeoutError(kind)
            def center(sel):
                return ev("(()=>{let b=document.querySelector("+json.dumps(sel)+").getBoundingClientRect();return [b.x+b.width/2,b.y+b.height/2]})()")
            def wheel(sel,delta):
                mouse('mouseWheel',*center(sel),deltaX=0,deltaY=delta)
                time.sleep(.3)
            ev("$('many').click();window.before=clone(plan)")
            wait("overview.children.length===5 && overview.scrollLeft===0")
            wheel('#overview',120)
            wait('overview.scrollLeft>0 && page===2')
            wheel('#overview',-120)
            wait('overview.scrollLeft===0 && page===1')
            print('WebView2 wheel OK',flush=True)
            ev("document.querySelector('[data-folder=\"1,1\"]').click()")
            wait('folderView && folderView.index===0')
            wheel('#folderPages',120)
            wait('folderView.index===1 && page===1 && overview.scrollLeft===0')
            wheel('#folderPages',-120)
            wait('folderView.index===0')
            ev('closeFolder()')
            print('WebView2 folder wheel OK',flush=True)
            a,b=[center('.screen[data-page="'+str(i)+'"] > button') for i in (2,3)]
            mouse('mouseMoved',*a)
            mouse('mousePressed',*a,button='left',buttons=1,clickCount=1)
            for i in range(1,9):
                mouse('mouseMoved',a[0]+(b[0]-a[0])*i/8,b[1],button='left',buttons=1)
            wait("drag && document.querySelector('.pageHint')")
            mouse('mouseReleased',*b,button='left',buttons=0,clickCount=1)
            wait('!drag && page===3 && JSON.stringify(plan[2])===JSON.stringify(before[3]) && JSON.stringify(plan[3])===JSON.stringify(before[2])')
            print('WebView2 page drag OK',flush=True)
            passed=True
        except Exception:
            traceback.print_exc()
        finally:
            w.destroy()
    webview.start(run,gui='edgechromium',private_mode=True)
    if not passed:raise SystemExit(1)
