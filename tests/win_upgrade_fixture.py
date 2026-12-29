"""Build ONLY as a synthetic previous release for an isolated Windows regression."""
import os, sys, time, io, json, hashlib, base64
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
import main, updates, webview, device

root=Path(os.environ['LOCALAPPDATA']).parent
if not (root/'fixture-only').is_file() or not Path(sys.executable).is_relative_to(root):
    raise SystemExit('Requires isolated installation')
if any(a.startswith('--update-ready=') for a in sys.argv):
    (root/'restored').write_text('old started')
    sys.exit(0)

assert device.HOME==root/'LOCALAPPDATA'/'AoSorter'/'Backups'
main.VERSION='0.0.40'
api=main.API()
api._settings.set_language('en')
api._language='en'
device.save('fixture', main.demo())
setup=root/updates.windows_filename('0.0.41')
payload=setup.read_bytes()
key=Ed25519PrivateKey.generate()
updates.PUBLIC_KEY=key.public_key().public_bytes_raw()
entry=dict(platform='windows-x64',version='0.0.41',notes={'en':'Isolated release'},
           filename=setup.name,size=len(payload),sha256=hashlib.sha256(payload).hexdigest())
raw=json.dumps(entry).encode()
manifest=json.dumps(dict(payload=base64.b64encode(raw).decode(),
                         signature=base64.b64encode(key.sign(raw)).decode())).encode()
del key
def fake(path,*args,**kwargs):
    if path=='/updates/windows-x64.json':return io.BytesIO(manifest)
    if path=='/updates/'+setup.name:return io.BytesIO(payload)
    raise AssertionError('Unexpected URL')
updates.request=fake
def record(line):
    with (root/'events.txt').open('a',encoding='ascii') as f:f.write(line+'\n')
win=webview.create_window('AoSorter 0.0.40 (isolated)',html=main.html('en'),js_api=api,width=1330,height=850)
def test():
    ev=win.evaluate_js
    def wait(code):
        for _ in range(160):
            if ev('Boolean('+code+')'):return
            time.sleep(.1)
        raise RuntimeError(code)
    try:
        wait("data?.channel==='demo' && $('busy').hidden && $('checkRelease').classList.contains('hasUpdate')")
        assert ev("getComputedStyle($('checkRelease'),'::after').backgroundColor")== 'rgb(230, 62, 76)'
        record('red dot')
        wait("!$('releaseBox').hidden && $('releaseNotes').textContent==='Isolated release' && !checking")
        assert not api._updating
        record('automatic notes only')
        ev("$('installNow').click()")
        for _ in range(300):
            if api._updating:
                record('install button launched verified installer')
                return
            time.sleep(.1)
        raise RuntimeError('launch')
    except Exception as e:
        record('FAIL '+type(e).__name__+' '+str(e).encode('ascii','replace').decode()[:160])
        win.destroy()

webview.start(test,gui='edgechromium',private_mode=True)
record('old window closed normally')
