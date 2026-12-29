PUBLIC_KEY=bytes.fromhex('6fecef93bdf45ceff1eaec91c7b931f5eb97aa38d1a18e1f15d96c230fe36ba3')
import base64,hashlib,json,os,platform,plistlib,re,shutil,ssl,subprocess,sys,tempfile
from pathlib import Path
from urllib.request import Request,build_opener,HTTPSHandler,HTTPRedirectHandler
import certifi
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

BASE='https://sorter.aoke.work'
TEAM='4C8W5C5C3N'
BUNDLE='local.icongarden.desktop'
LIMIT=180*1024*1024

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        raise ValueError('redirect refused')

def request(path,body=None,timeout=10):
    data=None if body is None else json.dumps(body,ensure_ascii=False).encode()
    req=Request(BASE+path,data=data,headers={'Content-Type':'application/json','User-Agent':'AoSorter'})
    handler=HTTPSHandler(context=ssl.create_default_context(cafile=certifi.where()))
    return build_opener(NoRedirect(),handler).open(req,timeout=timeout)

def version(v):
    if not re.fullmatch(r'[0-9]{1,4}\.[0-9]{1,2}\.[0-9]{1,2}',v):raise ValueError('version')
    return tuple(map(int,v.split('.')))

def unique_object(pairs):
    obj=dict(pairs)
    if len(obj)!=len(pairs):raise ValueError('duplicate field')
    return obj

def verify(envelope):
    raw=base64.b64decode(envelope['payload'],validate=True)
    Ed25519PublicKey.from_public_bytes(PUBLIC_KEY).verify(base64.b64decode(envelope['signature'],validate=True),raw)
    item=json.loads(raw,object_pairs_hook=unique_object)
    version(item['version'])
    if not 0<item['size']<=LIMIT or not re.fullmatch('[a-f0-9]{64}',item['sha256']):raise ValueError('metadata')
    return item

def mac_arch():
    return {'arm64':'arm64','x86_64':'x64'}[platform.machine()]

def check_channel(item):
    arch=mac_arch()
    # Only the historical Apple Silicon feed predates the platform field.
    if item.get('platform','mac-arm64')!='mac-'+arch:raise ValueError('platform')
    return item

def windows_filename(v):
    if '.'.join(map(str,version(v)))!=v:raise ValueError('noncanonical version')
    return f'AoSorter-{v}-Windows-x64-Setup.exe'

def windows_release(envelope):
    item=verify(envelope)
    if item['platform']!='windows-x64' or item['filename']!=windows_filename(item['version']):
        raise ValueError('platform or filename')
    if type(item['size']) is not int:raise ValueError('size')
    notes=item['notes']
    if not isinstance(notes,dict) or not notes or not all(isinstance(n,str) for n in notes.values()):
        raise ValueError('notes')
    return item

def latest():
    if sys.platform=='win32':
        with request('/updates/windows-x64.json') as r:
            raw=r.read(65537)
        if len(raw)>65536:raise ValueError('manifest too large')
        return windows_release(json.loads(raw,object_pairs_hook=unique_object))
    with request(f'/updates/mac-{mac_arch()}.json') as r:
        return check_channel(verify(json.loads(r.read(65536))))

def feedback(text):
    if not isinstance(text,str) or not 10<=len(text.strip())<=2000:return False
    with request('/api/feedback',{'text':text.strip()}) as r:
        return r.status==201 and json.loads(r.read(1024)).get('ok') is True

def check_bundle(bundle,v):
    info=plistlib.loads((bundle/'Contents/Info.plist').read_bytes())
    if (info['CFBundleIdentifier'],info['CFBundleShortVersionString'],info['CFBundleExecutable'])!=(BUNDLE,v,'AoSorter'):
        raise ValueError('bundle')
    with (bundle/'Contents/MacOS/AoSorter').open('rb') as binary:
        header=binary.read(8)
    if header[:4]!=bytes.fromhex('cffaedfe') or int.from_bytes(header[4:],'little')!={'arm64':0x100000c,'x64':0x1000007}[mac_arch()]:
        raise ValueError('architecture')
    req=f'anchor apple generic and identifier "{BUNDLE}" and certificate leaf[subject.OU] = "{TEAM}" and certificate leaf[field.1.2.840.113635.100.6.1.13] exists'
    subprocess.run(['/usr/bin/codesign','--verify','--strict','--deep','-R='+req,bundle],check=True,timeout=60)

def stage(dest,item):
    v=check_channel(item)['version']
    work=Path(tempfile.mkdtemp(prefix='.AoSorter-update-',dir=dest.parent))
    try:
        archive=work/'package.zip'
        digest=hashlib.sha256()
        with request(f'/updates/AoSorter-{v}-Mac-{mac_arch()}.zip',timeout=45) as src,archive.open('xb') as out:
            while chunk:=src.read(262144):
                if out.tell()+len(chunk)>item['size']:raise ValueError('size')
                digest.update(chunk)
                out.write(chunk)
        if archive.stat().st_size!=item['size'] or digest.hexdigest()!=item['sha256']:raise ValueError('checksum')
        subprocess.run(['/usr/bin/ditto','-x','-k',archive,work],check=True,timeout=90)
        check_bundle(work/'AoSorter.app',v)
        archive.unlink()
        return work
    except Exception:
        shutil.rmtree(work,ignore_errors=True)
        raise

# The helper survives normal quit, reopens the previous copy if startup fails.
HELPER=r"""
set -eu
pid=$1; dest=$2; work=$3
for n in {1..300}; do
    if ! kill -0 "$pid" 2>/dev/null; then break; fi
    sleep .1
done
if kill -0 "$pid" 2>/dev/null; then exit 1; fi
cd "$work"
mv "$dest" previous.app || { /usr/bin/open "$dest"; exit 1; }
if mv AoSorter.app "$dest"; then
    if /usr/bin/open -n "$dest" --args "--update-ready=${work##*/}"; then
        for n in {1..90}; do
            if [ -f ready ]; then
                rm -rf previous.app
                rm -f ready
                cd ..; rmdir "$work" || true; exit 0
            fi
            sleep 1
        done
        # Never replace an app that's still running.
        if /usr/bin/pgrep -x AoSorter >/dev/null; then exit 1; fi
    fi
    mv "$dest" failed.app
fi
mv previous.app "$dest"
/usr/bin/open -n "$dest"
"""

def ready():
    if sys.platform=='win32':
        for arg in sys.argv[1:]:
            if re.fullmatch(r'--update-ready=[0-9a-f]{32}',arg):
                path=Path(sys.executable).parent/('.ready-'+arg.split('=',1)[1])
                path.touch(exist_ok=True)
        return
    for arg in sys.argv[1:]:
        if re.fullmatch(r'--update-ready=\.AoSorter-update-[a-z0-9_]{8,16}',arg):
            folder=Path(sys.executable).parents[3]/arg.split('=',1)[1]
            if folder.is_dir() and not folder.is_symlink() and (folder/'previous.app').is_dir():
                (folder/'ready').touch(exist_ok=False)

def install(current,expected):
    if sys.platform!='darwin' or platform.machine() not in ('arm64','x86_64') or not getattr(sys,'frozen',False):raise ValueError('platform')
    dest=Path(sys.executable).parents[2]
    if dest.name!='AoSorter.app' or not os.access(dest.parent,os.W_OK):raise ValueError('location')
    item=latest()
    if item['version']!=expected or version(expected)<=version(current):raise ValueError('release changed')
    work=stage(dest,item)
    subprocess.Popen(['/bin/bash','-c',HELPER,'aosorter',str(os.getpid()),dest,work],
                     start_new_session=True,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
def stage_windows(item,root):
    filename=windows_filename(item['version'])
    if item['filename']!=filename or item['platform']!='windows-x64':raise ValueError('wrong release')
    work=Path(tempfile.mkdtemp(prefix='AoSorter-',dir=root))
    setup=work/filename
    try:
        digest=hashlib.sha256()
        with request('/updates/'+filename,timeout=45) as src,setup.open('xb') as out:
            while chunk:=src.read(262144):
                if out.tell()+len(chunk)>item['size']:raise ValueError('size')
                digest.update(chunk)
                out.write(chunk)
        if setup.stat().st_size!=item['size'] or digest.hexdigest()!=item['sha256']:
            raise ValueError('checksum')
        return setup
    except Exception:
        shutil.rmtree(work,ignore_errors=True)
        raise

def install_windows(current,offer):
    if sys.platform!='win32' or not getattr(sys,'frozen',False) or platform.machine().lower() not in ('amd64','x86_64'):
        raise ValueError('platform')
    parent=Path(os.environ['LOCALAPPDATA'])/'Programs'
    if Path(sys.executable).resolve()!=(parent/'AoSorter'/'AoSorter.exe').resolve():
        raise ValueError('install for current user first')
    item=latest()
    if item!=offer or version(item['version'])<=version(current):raise ValueError('release changed')
    setup=stage_windows(item,parent)
    try:
        # PyInstaller changes DLL search paths. Do not pass the old bundle to Setup.
        import ctypes
        set_dir=ctypes.windll.kernel32.SetDllDirectoryW
        if not set_dir(None):raise OSError('DLL directory')
        try:
            env={k:v for k,v in os.environ.items() if not k.startswith('_PYI_')}
            env['PYINSTALLER_RESET_ENVIRONMENT']='1'
            subprocess.Popen([str(setup),'--update',str(os.getpid())],cwd=setup.parent,env=env,
                             stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        finally:
            if hasattr(sys,'_MEIPASS'):set_dir(str(sys._MEIPASS))
    except Exception:
        shutil.rmtree(setup.parent,ignore_errors=True)
        raise
