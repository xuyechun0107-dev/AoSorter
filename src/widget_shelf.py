"""Private per-device widget shelf. Never export these records with source."""
import os, plistlib, tempfile, uuid
from core import digest, items, widget_span

def path(root,key):
    if not key or not key.replace('-','').replace('_','').isalnum():raise ValueError('请读取当前设备')
    return root.parent/'WidgetShelf'/(key+'.plist')

def read(root,key,state):
    if not key:return {}
    file=path(root,key)
    if not file.exists():return {}
    with file.open('rb') as f:record=plistlib.load(f)
    entries=record['after'] if record.get('target')==digest(state) else {**record['before'],**record['after']}
    # A restored device backup can bring a previously shelved widget back.
    live={digest(x) for x in items(state).values()}
    return {k:x for k,x in entries.items() if k.startswith('widget-') and digest(x) not in live
            and widget_span(x,bool(getattr(state,'metrics',None)))}

def save(root,key,before,after,target):
    file=path(root,key)
    file.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    tmp=None
    try:
        with tempfile.NamedTemporaryFile(dir=file.parent,delete=False) as f:
            tmp=f.name
            plistlib.dump(dict(before=before,after=after,target=digest(target)),f,fmt=plistlib.FMT_BINARY)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp,file)
        tmp=None
    finally:
        if tmp:os.unlink(tmp)

def updated(saved,request,edited):
    result=saved.copy()
    for k in request.get('restoredWidgets',[]):result.pop(k)
    for k in request.get('parkedWidgets',[]):result['widget-'+uuid.uuid4().hex]=edited[k]
    return result
