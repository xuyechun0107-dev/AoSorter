"""Exercise Windows pictures -> JS -> arrange using simulated PNG responses."""
import base64,io,tempfile
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image
from playwright.sync_api import sync_playwright
import main,core,device
from test_tablet import sample,icon

def png(color):
    data=io.BytesIO()
    Image.new('RGB',(64,64),color).save(data,'PNG')
    return 'data:image/png;base64,'+base64.b64encode(data.getvalue()).decode()

colors=['#800000','#000080','#ffaaaa','#99ccff','#ff0000','#0055ff','#808080']
images={icon(i)['bundleIdentifier']:png(color) for i,color in enumerate(colors*2)}
async def icons(channel,key,ids):
    return {k:images[k] for k in ids if k in images}

with ThreadPoolExecutor(max_workers=1) as worker,tempfile.TemporaryDirectory() as tmp,patch.object(device,'HOME',Path(tmp)/'Backups'),patch.object(device,'icons',icons),sync_playwright() as pw:
    a=main.API()
    b=pw.chromium.launch(channel='msedge')
    p=b.new_page(offline=True)
    errors=[]
    p.on('pageerror',lambda err:errors.append(str(err)))
    # The native bridge runs synchronous APIs outside the browser event loop.
    p.expose_function('pictures',lambda token:worker.submit(a.pictures,token).result())
    for name in ('arrange','save_settings'):
        p.expose_function(name,getattr(a,name))
    p.set_content(main.html())
    ev=p.evaluate
    for pad in (False,True):
        state=sample() if pad else []
        state[:]=[[icon(101)],[icon(102)],[icon(i) for i in range(15)]]
        a._state=state
        a._key='png'+str(pad)
        a._channel='USB'
        a._ios='18'
        ev("d=>{window.pywebview={api:{pictures,arrange,save_settings}};return show(d)}",a._view())
        assert ev("Object.keys(pics).length===14 && Array.isArray(tones['2-0']) && tones['2-6']===1502")
        p.click('#modes button:nth-child(4)')
        p.select_option('#firstColor','蓝色')
        p.select_option('#colorPacking','colors')
        ev('generate()')
        # The dark ends neighbour gray; the light ends meet across the wrap.
        names=ev("plan[2].map(x=>x.name||x)")
        assert names==['浅蓝','正蓝','深蓝','中灰','深红','大红','粉红','2-14'],names
        order=ev('plan[2].flatMap(x=>x.members||[x])')
        assert core.inventory(a._target(ev('writePlan()')))==core.inventory(state)
        p.select_option('#colorPacking','none')
        ev('generate()')
        assert ev('plan[2]')==order
        assert core.inventory(a._target(ev('writePlan()')))==core.inventory(state)
        ev('saving')
        print('iPad' if pad else 'iPhone','PNG bridge OK',flush=True)
    assert not errors,errors
    b.close()
