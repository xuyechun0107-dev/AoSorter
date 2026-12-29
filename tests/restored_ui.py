"""Synthetic restored folders, including a protected one. No Apple services."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from playwright.sync_api import sync_playwright
import main,core,device,io,base64
from PIL import Image

def folder(i,protected=False):
    row=[dict(displayIdentifier=f'org.example.app{i}_{j}',displayName=f'Test {i}-{j}') for j in range(10)]
    row[1]=dict(displayName='Site',displayIdentifier=f'{i:032d}',webClipURL='',iconModDate=123)
    row[2]=dict(displayName='App',bundleIdentifier=f'org.example.normal{i}')
    if protected:row[3]['unknown']=True
    return dict(listType='folder',displayName='Folder',iconLists=[row[:9],row[9:]])
with TemporaryDirectory() as tmp:
    device.HOME=Path(tmp)/'Backups'
    a=main.API()
    a._channel='USB';a._key='example';a._ios='26'
    a._state=[[folder(0)],[folder(1,True),folder(2)],*[ [folder(i),folder(i+1)] for i in range(3,11,2)]]
    token=core.digest(a._state)
    for i,cat in enumerate(['开发','游戏','办公','购物','出行','财务','影音','摄影']):
        assert a.remember(token,f'{2+i//2}-{i%2}:0',cat)['ok'],cat
        for n in range(1,10):
            a._manual[main.classify.identity(a._app_id(token,f'{2+i//2}-{i%2}:{n}'))]=cat
    assert a.save_settings(token,dict(pins=['3-0:1'],fav=['2-0:0','2-0:1','2-0:2']))['ok']
    d=a._view()
    im=io.BytesIO()
    Image.new('RGB',(16,16),'green').save(im,format='PNG')
    uri='data:image/png;base64,'+base64.b64encode(im.getvalue()).decode()
    async def images(ch,key,ids):return dict.fromkeys(ids,uri)
    with patch.object(device,'icons',images):photos=a.pictures(token)
    assert len(photos['data']['icons'])==109
    with sync_playwright() as pw:
        b=pw.chromium.launch(channel='msedge')
        p=b.new_page(viewport=dict(width=1520,height=870),offline=True)
        p.set_default_timeout(5000)
        errors=[]
        p.on('pageerror',lambda e:errors.append(str(e)))
        p.expose_function('sortTest',a.arrange)
        p.expose_function('saveTest',a.save_settings)
        p.expose_function('validateTest',a.validate_edit)
        p.set_content(main.html())
        ev=p.evaluate
        ev("([d,photos])=>{window.pywebview={api:{pictures:()=>photos,arrange:sortTest,save_settings:saveTest,validate_edit:validateTest}};return show(d)}",[d,photos])
        p.click('#many')
        for orig in (False,True):
            if orig:p.click('#compare')
            for i,j in [(1,0),(1,1),(2,0),(2,1)]:
                tile=p.locator(f'.screen[data-page="{i}"] .tile').nth(j)
                assert tile.evaluate("e=>getComputedStyle(e).cursor")== 'pointer'
                tile.locator('.label' if j else '.mini').click()
                assert ev('!folderLayer.hidden && folderGrid.children.length===9')
                assert ev('folderTitle.readOnly')==(orig or (i,j)==(1,0))
                assert ev("folderGrid.querySelectorAll('img').length")==(8 if (i,j)==(1,0) else 9)
                ev('turnFolderPage(1)')
                p.wait_for_function("folderGrid.children.length===1 && folderGrid.querySelector('img')?.naturalWidth===16")
                p.keyboard.press('Escape')
        p.click('#compare')
        assert ev("draft.pins.includes('3-0:1') && keepHome()")
        for lock in (False,True):
            if lock:
                p.select_option('#home','auto')
                p.click('.screen[data-page="1"] .lockControl button')
                assert ev('pageLocks.has(1)')
            assert ev("""()=>{const old=draft.scenes;try{
                draft.scenes=[{name:'Test',keys:['3-0:1']}]
                return sceneMembers(['3-0:1'])[0]?.keys.includes('3-0:1')
            }finally{draft.scenes=old}}""")
        p.click('.screen[data-page="1"] .lockControl button')
        p.select_option('#home','keep')
        plans={}
        for pack in ['rows','pairs','mixed']:
            p.select_option('#packing',pack)
            p.click('#generate')
            p.wait_for_function("scenePlan && !pending && $('busy').hidden")
            result=ev("({style:'scenes',...scenePlan})")
            assert core.inventory(a._target(result))==core.inventory(a._state)
            plans[pack]=result['pages']
            print(pack,[''.join('F' if isinstance(x,dict) else '.' for x in row) for row in plans[pack][2:]])
            p.locator('.screen[data-page="2"] .tile.folder').first.click()
            assert ev("!folderLayer.hidden && folderGrid.querySelectorAll('img').length>0")
            if pack=='rows':
                assert ev("scenePlan.keep && $('target').value==='0' && $('quickSlots').children.length===3")
                page,j=ev('[folderView.i,folderView.j]')
                left=plans[pack][page][j]['members'][0]
                right=plans[pack][page][j+2]
                p.click('#folderGrid [data-member="0"]')
                p.click('#quickSlots button:nth-child(2)')
                p.wait_for_function("!folderView && $('busy').hidden")
                swapped=ev("({style:'scenes',...scenePlan})")
                assert swapped['pages'][page][j]['members'][0]==right
                assert swapped['pages'][page][j+2]==left
                assert core.inventory(a._target(swapped))==core.inventory(a._state)
                print('dormant home pins, 3 shortcuts and swap OK')
            p.keyboard.press('Escape')
        counts=lambda mode:{x['directCount'] for row in plans[mode][2:] for x in row if isinstance(x,dict) and 'directCount' in x}
        assert counts('mixed')=={1,3} and counts('pairs')=={1}
        assert plans['rows']!=plans['pairs'] and not errors,errors
        assert token==core.digest(a._state)
        print('109 images, restored folder clicks, protected and original, preview inventory OK')
        b.close()
