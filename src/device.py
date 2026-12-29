from diagnostics import ConnectionIssue
import re,asyncio,base64,hashlib,os,sys,uuid,datetime,plistlib
from pathlib import Path
from pymobiledevice3.usbmux import list_devices
from pymobiledevice3.exceptions import ConnectionFailedToUsbmuxdError
from contextlib import aclosing
from pymobiledevice3.lockdown import create_using_usbmux,create_using_mobdev2,get_mobdev2_lockdowns
from pymobiledevice3.services.springboard import SpringBoardServicesService as Board
from core import PhoneLayout,TabletLayout,tablet_metrics,geometry,raw,digest,inventory,validate_dock

def support_directory(root):
    # Keep upgrades on the existing store, including its recovery and backup files.
    current,legacy=root/'AoSorter',root/'IconGarden'
    if legacy.is_dir() and not current.exists():
        return legacy
    return current

_support_base=Path(os.environ['LOCALAPPDATA']) if sys.platform=='win32' else Path.home()/'Library/Application Support'
HOME=support_directory(_support_base)/'Backups'

# Only keep identifiers of authenticated devices and their last endpoint in memory.
_recent_wifi={}

def _paired_network_devices(family):
    import json,subprocess,tempfile
    if sys.platform!='darwin':return set()
    try:
        root=subprocess.check_output(['/usr/bin/xcode-select','-p'],stderr=subprocess.DEVNULL,timeout=1).decode().strip()
        tool=Path(root)/'usr/bin/devicectl'
        if not tool.is_file():return set()
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'devices.json'
            subprocess.run([str(tool),'list','devices','--timeout','5','--json-output',str(path)],
                           stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=6,check=True)
            devices=json.loads(path.read_bytes())['result']['devices']
        return {hw['udid']:(hw['productType'],d.get('deviceProperties',{}).get('name')) for d in devices for hw in [d.get('hardwareProperties',{})]
                for conn in [d.get('connectionProperties',{})]
                if conn.get('pairingState')=='paired' and conn.get('transportType')=='localNetwork'
                and hw.get('productType','').startswith(family) and hw.get('udid')}
    except (OSError,subprocess.SubprocessError,ValueError,KeyError,TypeError,AttributeError):
        return set()

async def _windows_wifi(family,expected):
    """Resolve a missing model via paired Bonjour services, never by address alone."""
    from pymobiledevice3.exceptions import PyMobileDevice3Exception
    cached=_recent_wifi.get(expected)
    serial=cached[0] if cached else None
    def identity(link):
        if not link.paired or not isinstance(link.udid,str) or not link.udid:
            return None
        product=link.all_values.get('ProductType') or ''
        if not product.startswith((family,) if family else ('iPad','iPhone')):
            return None
        key=hashlib.sha256(link.udid.encode()).hexdigest()
        if expected and key!=expected:return None
        return key,('iPad' if product.startswith('iPad') else 'iPhone')

    if cached and cached[2]:
        try:
            link=await asyncio.wait_for(create_using_mobdev2(hostname=cached[2],udid=serial),2)
        except (OSError,PyMobileDevice3Exception):
            pass  # Address may have changed. Resolve the same identity again.
        else:
            if identity(link):return link,expected
            await link.close()
            raise ConnectionIssue('trust')

    # Finish the browse before choosing a model. Several addresses can refer
    # to the same device. Never keep an open candidate on ambiguity or timeout.
    selected=None
    rejected=False
    try:
        async with asyncio.timeout(5):
            async with aclosing(get_mobdev2_lockdowns(udid=serial,only_paired=True,timeout=2)) as stream:
                async for endpoint,link in stream:
                    try:
                        match=identity(link)
                        if not match:
                            rejected|=not link.paired or bool(expected)
                            continue
                        key,kind=match
                        if selected:
                            if key!=selected[0]:raise ConnectionIssue('multiple')
                            continue
                        selected=(key,link,kind,endpoint)
                        link=None
                        if expected:break
                    finally:
                        if link is not None:await link.close()
        if not selected:raise ConnectionIssue('trust' if rejected else 'missing')
        key,link,kind,endpoint=selected
        _recent_wifi[key]=(link.udid,kind,endpoint)
        selected=None
        return link,key
    finally:
        if selected:await selected[1].close()
def _paired_network_ids(family):
    return set(_paired_network_devices(family))

def _label(name,family):
    return ' '.join(str(name or family).split())[:100] or family

async def _bonjour_devices(add):
    # A wired mux session can mask a reachable Wi-Fi endpoint.
    async with aclosing(get_mobdev2_lockdowns(udid=None,only_paired=True,timeout=2)) as stream:
        async for host,link in stream:
            try:
                if host and link.paired and isinstance(link.udid,str) and link.udid:
                    add(link.udid,'Network',link.all_values.get('ProductType',''),link.all_values.get('DeviceName'),host)
            finally:
                await link.close()

async def _windows_choices(add,timeout=5):
    try:await asyncio.wait_for(_bonjour_devices(add),timeout)
    except Exception:pass  # Missing Bonjour or denied access must leave USB usable.

async def choices():
    found={}
    def add(serial,channel,kind,name,host=None):
        family=next((f for f in ('iPhone','iPad') if (kind or '').startswith(f)),None)
        if not family:return
        key=hashlib.sha256(serial.encode()).hexdigest()
        if channel=='Network':
            _recent_wifi[key]=(serial,family,host or _recent_wifi.get(key,(None,None,None))[2])
        found[(channel,key)]=dict(value=f'{channel}:{key}:{family}',name=_label(name,family))
    async def inspect(d):
        try:
            probe=await asyncio.wait_for(create_using_usbmux(serial=d.serial,connection_type=d.connection_type,autopair=False),3)
            async with probe:
                if probe.paired and probe.udid==d.serial:
                    add(d.serial,d.connection_type,probe.all_values.get('ProductType',''),probe.all_values.get('DeviceName'))
        except Exception:pass
    async def mux():
        try:devices=await asyncio.wait_for(list_devices(),3)
        except (OSError,ConnectionFailedToUsbmuxdError):return
        await asyncio.gather(*(inspect(d) for d in devices if d.connection_type in ('USB','Network')))
    if sys.platform=='win32':
        await asyncio.gather(mux(),_windows_choices(add))
    else:
        await mux()
        for serial,(kind,name) in dict(await asyncio.to_thread(_paired_network_devices,('iPhone','iPad'))).items():
            add(serial,'Network',kind,name)
    # USB session negotiation can overlap the first Bonjour response.
    # Retry a missed route once, without manufacturing a Wi-Fi entry.
    if any(ch=='USB' and ('Network',key) not in found for ch,key in found):
        await _windows_choices(add,2.8)
    return [found[k] for k in sorted(found,key=lambda k:(k[0]!='USB',found[k]['name'],k[1]))]

async def _wireless(family,expected):
    if sys.platform=='win32':return await _windows_wifi(family,expected)
    from pymobiledevice3.exceptions import PyMobileDevice3Exception
    if expected:
        ids={serial for serial,kind,host in list(_recent_wifi.values())
             if hashlib.sha256(serial.encode()).hexdigest()==expected}
    else:
        ids=await asyncio.to_thread(_paired_network_ids,family)
        if not ids:
            ids={s for s,k,h in list(_recent_wifi.values()) if k==family}
    if len(ids)!=1:raise ConnectionIssue('multiple' if ids else 'missing')
    serial=ids.pop()
    key=hashlib.sha256(serial.encode()).hexdigest()
    if expected and key!=expected:raise ConnectionIssue('missing')
    host=_recent_wifi.get(key,(None,None,None))[2]
    for endpoint in ([host] if host else [])+[None,None]:
        try:
            if endpoint:
                link=await asyncio.wait_for(create_using_mobdev2(hostname=endpoint,udid=serial),2)
            else:
                async with aclosing(get_mobdev2_lockdowns(udid=serial,only_paired=True,timeout=2)) as stream:
                    endpoint,link=await asyncio.wait_for(anext(stream),4)
        except (StopAsyncIteration,OSError,PyMobileDevice3Exception):
            continue
        product=link.all_values.get('ProductType','')
        if not link.paired or link.udid!=serial or not product.startswith((family,) if family else ('iPad','iPhone')):
            await link.close()
            raise ConnectionIssue('trust')
        _recent_wifi[key]=(serial,'iPad' if product.startswith('iPad') else 'iPhone',endpoint)
        return link,key
    raise ConnectionIssue('missing')

async def connect(channel,expected=None):
    channel,sep,family=channel.partition(':')
    if ':' in family:
        selected,family=family.split(':',1)
        if not re.fullmatch('[0-9a-f]{64}',selected) or family not in ('iPad','iPhone') or expected and expected!=selected:
            raise ValueError('设备已更换，请重新读取')
        expected=selected
    if sep and family not in ('iPad','iPhone'):raise ValueError('通道错误')
    if channel not in ('USB','Network'):raise ValueError('通道错误')
    try:
        ds=[d for d in await list_devices() if d.connection_type==channel]
    except (PermissionError,TimeoutError):raise
    except (OSError,ConnectionFailedToUsbmuxdError) as exc:
        if sys.platform!='win32':raise
        raise ConnectionIssue('transport') from exc
    if expected and ds:
        ds=[d for d in ds if hashlib.sha256(d.serial.encode()).hexdigest()==expected]
        if not ds and channel=='Network' and (sys.platform=='win32' or expected in _recent_wifi):return await _wireless(family,expected)
        if not ds:raise ValueError('设备已更换，请重新读取')
    if family and ds and not expected:
        matches=[]
        for candidate in ds:
            try:
                probe=await create_using_usbmux(serial=candidate.serial,connection_type=channel,autopair=False)
                async with probe:
                    if not probe.paired and not probe.all_values.get('ProductType'):
                        raise ConnectionIssue('trust')
                    if probe.all_values.get('ProductType','').startswith(family):matches.append(candidate)
            except Exception:
                if len(ds)==1:raise
                raise ConnectionIssue('multiple')
        ds=matches
    if not ds and channel=='Network' and (expected or family in ('iPad','iPhone')):
        return await _wireless(family,expected)
    if len(ds)!=1:raise ConnectionIssue('multiple' if ds else 'missing')
    d=ds[0]
    key=hashlib.sha256(d.serial.encode()).hexdigest()
    if expected and expected!=key:raise ValueError('设备已更换，请重新读取')
    l=await create_using_usbmux(serial=d.serial,connection_type=channel,autopair=False)
    if not l.paired:
        await l.close()
        raise ConnectionIssue('trust')
    if not l.all_values.get('ProductType','').startswith((family,) if family else ('iPhone','iPad')):
        await l.close()
        raise ConnectionIssue('missing')
    actual=getattr(l,'udid',None)
    if actual!=d.serial:
        await l.close()
        raise ConnectionIssue('trust')
    if channel=='Network' or sys.platform=='darwin':
        _recent_wifi.setdefault(key,(d.serial,'iPad' if l.all_values['ProductType'].startswith('iPad') else 'iPhone',None))
    return l,key

async def read(l):
    async with Board(l) as s:return await s.get_icon_state()

class NamedLayout(list):
    """Phone layout without verified row metrics."""

async def capture(channel):
    if channel=='Network':
        routes=[d['value'] for d in await choices() if d['value'].startswith('Network:')]
        if len(routes)!=1:raise ConnectionIssue('multiple' if routes else 'missing')
        channel=routes[0]
    l,key=await connect(channel)
    async with l:
        state=await read(l)
        if not state or state!=await read(l):raise ValueError('布局不稳定，请解锁并退出编辑模式')
        if l.all_values.get('ProductType','').startswith('iPad'):
            async with Board(l) as board:
                state=TabletLayout(state,tablet_metrics(await board.get_homescreen_icon_metrics()))
        else:
            # Older services may omit the metrics request. Keep the standard
            # phone profile when no usable measurement is available.
            try:
                async with Board(l) as board:
                    metrics=await board.get_homescreen_icon_metrics()
                rows=metrics.get('homeScreenIconRows')
                if metrics.get('homeScreenIconColumns')==4 and rows in (4,5,6,7,8):
                    state=PhoneLayout(state,int(rows))
            except Exception:pass  # Optional geometry is unavailable on older phone services.
        family='iPad' if hasattr(state,'metrics') else 'iPhone'
        if not isinstance(state,(TabletLayout,PhoneLayout)):state=NamedLayout(state)
        state.device_name=_label(l.all_values.get('DeviceName'),family)
        return state,key,l.product_version,l.all_values.get('BuildVersion','')

async def icons(channel,key,ids):
    l,_=await connect(channel,key)
    async with l:
        result={}
        pending=list(dict.fromkeys(ids))
        # One bad icon must not lose the rest. Reopen the service after an
        # I/O error, and keep completed icons if the batch deadline nears.
        deadline=asyncio.get_running_loop().time()+43
        failures=0
        while pending:
            async with Board(l) as s:
                while pending:
                    left=deadline-asyncio.get_running_loop().time()
                    if left<=0:return result
                    bid=pending.pop(0)
                    try:
                        png=await asyncio.wait_for(s.get_icon_pngdata(bid),min(4,left))
                    except Exception:
                        failures+=1
                        if failures>=3:return result
                        break
                    failures=0
                    if isinstance(png,bytes) and png.startswith(b'\x89PNG') and len(png)<1000000:
                        result[bid]='data:image/png;base64,'+base64.b64encode(png).decode()
        return result

def save(key,state,automatic=False,*,phase=None):
    root=HOME/key
    root.mkdir(mode=0o700,parents=True,exist_ok=True)
    if root.is_symlink():raise ValueError('备份目录异常')
    stamp=datetime.datetime.now().strftime('%Y-%m-%d %H-%M-%S.%f')
    kind='auto' if automatic else 'manual'
    if phase in ('before','after') and automatic:kind+='_'+phase
    path=root/f'{stamp}_{kind}_{uuid.uuid4().hex[:8]}.plist'
    # Publish only complete snapshots, including when the disk fills up.
    temp=path.with_suffix('.tmp')
    try:
        with temp.open('xb') as f:
            f.write(raw(state));f.flush();os.fsync(f.fileno())
        if plistlib.loads(temp.read_bytes())!=state:raise ValueError('备份校验失败')
        os.replace(temp,path)
    finally:
        temp.unlink(missing_ok=True)
    return path.name

def backups(key):
    if not key or (HOME/key).is_symlink():return []
    return sorted([p.name for p in (HOME/key).glob('*.plist') if not p.is_symlink() and p.is_file()],reverse=True)

def automatic(name):
    return bool(re.fullmatch(r'\d{4}-\d{2}-\d{2} \d{2}-\d{2}-\d{2}\.\d{6}_auto_(?:(?:before|after)_)?[a-f0-9]{8}\.plist',name))

def retention(key):
    path=HOME/key/'retention.txt'
    if path.is_symlink():return 0
    try:value=int(path.read_text())
    except FileNotFoundError:return 10
    except (OSError,ValueError):return 0
    return value if value in (5,10,20) else 0

def set_retention(key,count):
    if count not in (0,5,10,20) or type(count)!=int:raise ValueError('无效的保留数量')
    root=HOME/key
    if root.is_symlink():raise ValueError('备份目录异常')
    root.mkdir(mode=0o700,parents=True,exist_ok=True)
    tmp=root/(uuid.uuid4().hex+'.tmp')
    with tmp.open('x') as f:f.write(str(count))
    os.replace(tmp,root/'retention.txt')

def clean_backup_label(label):
    if not isinstance(label,str) or len(label)>48 or any(ord(c)<32 for c in label):
        raise ValueError('备份名称最多 48 个字符，请勿换行。')
    return label.strip()

def backup_labels(key):
    result={}
    for name in backups(key):
        label=(HOME/key/name).with_suffix('.label')
        if label.is_symlink() or not label.is_file():continue
        try:
            with label.open(encoding='utf8') as f:value=clean_backup_label(f.read(49))
            if value:result[name]=value
        except (ValueError,OSError):continue
    return result

def set_backup_label(key,name,label):
    # The immutable plist filename also identifies visibility and restore checks.
    if name not in backups(key):raise ValueError('备份列表已变化，请重新打开')
    label=clean_backup_label(label)
    path=(HOME/key/name).with_suffix('.label')
    if not label:
        path.unlink(missing_ok=True)
        return
    temp=path.with_name(uuid.uuid4().hex+'.tmp')
    try:
        with temp.open('x',encoding='utf8') as f:
            f.write(label)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temp,path)
    finally:
        temp.unlink(missing_ok=True)

def delete_backups(key,names):
    if not names or not isinstance(names,list) or not set(names)<=set(backups(key)):
        raise ValueError('备份列表已变化，请重新打开')
    for name in set(names):
        path=HOME/key/name
        path.unlink()
        path.with_suffix('.visibility').unlink(missing_ok=True)
        path.with_suffix('.label').unlink(missing_ok=True)

def prune(key,latest):
    count=retention(key)
    if not count:return
    older=[n for n in backups(key) if automatic(n) and n<latest
           and not (HOME/key/n).with_suffix('.label').exists()]
    if len(older)>=count:delete_backups(key,older[count-1:])

def read_backup(key,name):
    if name not in backups(key):raise ValueError('备份不存在')
    try:return plistlib.loads((HOME/key/name).read_bytes())
    except (OSError,ValueError,plistlib.InvalidFileException):raise ValueError('备份损坏或无法读取')

def inventory_id(state):
    return digest(dict(inventory(state)))

def check_restore(state,a,key=None,name=None):
    validate_dock(state[0],a[0],geometry(state)['dock'])
    if getattr(state,'metrics',None):
        # A backup can predate a change of display mode. Validate against the live grid.
        from core import slot_map
        m=geometry(state)
        if len(a)>16:raise ValueError('无法确认 iPad 桌面规格，请重新读取')
        for i in range(1,max(len(state),len(a))):
            row=a[i] if i<len(a) else []
            old=state[i] if i<len(state) else []
            if len(row)>len(slot_map(state,i)):raise ValueError('无法确认 iPad 桌面规格，请重新读取')
            def widgets(items):
                return [(j,x) for j,x in enumerate(items) if isinstance(x,dict) and any(x.get(k) for k in ('gridSize','elements','widgetIdentifier','elementType'))]
            if widgets(row)!=widgets(old):raise ValueError('图标或组件已变化，不能直接恢复')
            for item in row:
                if isinstance(item,dict) and item.get('listType')=='folder' and any(len(pg)>m['fc']*m['fr'] for pg in item['iconLists']):
                    raise ValueError('无法确认 iPad 桌面规格，请重新读取')
    if inventory(a)==inventory(state):return
    # Only permit the precise inverse of a recorded visibility change.
    if key and name in backups(key):
        link=(HOME/key/name).with_suffix('.visibility')
        if link.is_file() and not link.is_symlink() and link.read_text()==digest(a)+inventory_id(state):return
    raise ValueError('图标或组件已变化，不能直接恢复')

def _restore_with_live_records(state,backup,stats=None):
    """Use the backup for placement only. Preserve every live leaf, including duplicates."""
    from core import identity_key,movable,is_widget,with_geometry,slot_map,widget_span
    error='图标或组件已变化，不能直接恢复'
    def key(x):
        if movable(x):
            return ('app',identity_key(x),x.get('webClipURL'))
        if is_widget(x):
            # A stack's visible card can change without changing its membership.
            return ('widget',digest({k:v for k,v in x.items() if k!='userSelectedElementIdentifier'}))
        raise ValueError(error)

    skipped=[]
    records=[]
    available={}
    def visit(x,collect=False,inside=False):
        if isinstance(x,dict) and x.get('listType')=='folder' and not inside:
            children=[visit(child,collect,True) for page in x['iconLists'] for child in page]
            children=[child for child in children if child is not None]
            if not children:return None
            pages=[]
            m=geometry(state)
            if any(len(pg)>m['fc']*m['fr'] for pg in x['iconLists']):raise ValueError(error)
            for page in x['iconLists']:
                if children and page:
                    pages.append(children[:len(page)])
                    del children[:len(page)]
            return dict(x,iconLists=pages)
        if inside and not movable(x):raise ValueError(error)
        group=available.setdefault(key(x),[])
        if collect:
            group.append(len(records))
            records.append(x)
            return
        if not group:
            skipped.append(x)
            return None
        # Prefer the same icon variant when there are several shortcuts for one app.
        i=next((i for i in group if records[i]==x),None)
        if i is None:
            i=next((i for i in group if records[i].get('displayIdentifier')==x.get('displayIdentifier')),group[0])
        group.remove(i)
        return records[i]

    for row in state:
        for x in row:visit(x,True)
    rows=[[v for x in row if (v:=visit(x)) is not None] for row in backup]
    result=with_geometry(state,[rows[0]])
    validate_dock(state[0],result[0],geometry(state)['dock'])
    def fits(i):
        return len(result[i])<=len(slot_map(result,i,strict=True))
    def fill(pool,limits):
        # Carry vacancies forward through pages, without drawing apps into the Dock.
        while pool:
            limit=next(limits,100)
            if not limit:continue
            result.append([])
            while pool and len(result[-1])<limit:
                result[-1].append(pool[0])
                if not fits(len(result)-1):
                    result[-1].pop()
                    break
                pool.pop(0)
            if not result[-1] or len(result)>16:raise ValueError(error)
    fill([x for row in rows[1:] for x in row],iter(map(len,backup[1:])))
    extra=[records[i] for i in sorted(i for group in available.values() for i in group)]
    if any(is_widget(x) and not widget_span(x,bool(getattr(state,'metrics',None))) for x in extra):
        raise ValueError(error)
    if stats is not None:
        widgets=sum(bool(is_widget(x)) for x in extra)
        stats.update(skipped=len(skipped),apps=len(extra)-widgets,widgets=widgets)
    fill(extra,iter(()))
    if len(result)<2 or len(result)>16 or any(not result[i] or not fits(i) for i in range(1,len(result))):
        raise ValueError(error)
    if inventory(result)!=inventory(state):raise ValueError(error)
    return result

def restore_target(key,name,state,*,installed=None,stats=None):
    a=read_backup(key,name)
    if automatic(name) and '_auto_before_' in name:
        marker=(HOME/key/name).with_suffix('.visibility')
        if marker.is_symlink() or (marker.exists() and (not marker.is_file() or
                not re.fullmatch(digest(a)+r'[0-9a-f]{64}',marker.read_text()))):
            raise ValueError('备份损坏或无法读取')
    try:check_restore(state,a,key,name)
    except ValueError:return _restore_with_live_records(state,a,stats)
    if installed is not None and inventory(a)!=inventory(state):
        # A recorded hide can be reversed only for apps still present.
        from core import identity_key,movable,is_widget
        from collections import Counter
        def widgets(rows):
            return Counter(digest(x) for row in rows for x in row if is_widget(x))
        # A visibility marker cannot prove a deleted widget is still available.
        if widgets(a)!=widgets(state):
            return _restore_with_live_records(state,a,stats)
        def ids(rows):
            for row in rows:
                for x in row:
                    if movable(x) and x.get('bundleIdentifier'):yield identity_key(x)
                    elif isinstance(x,dict) and x.get('listType')=='folder':yield from ids(x['iconLists'])
        if set(ids(a))-set(ids(state))-set(installed):
            return _restore_with_live_records(state,a,stats)
    return a

class UnconfirmedWrite(ValueError):
    pass

async def commit(channel,key,old,new,*,visibility=None):
    validate_dock(old[0],new[0],geometry(old)['dock'])
    changed=inventory(old)!=inventory(new)
    if changed and visibility!=(inventory_id(old),inventory_id(new)):raise ValueError('图标校验失败')
    l,_=await asyncio.wait_for(connect(channel,key),12)
    async with l:
        if await asyncio.wait_for(read(l),8)!=old:raise ValueError('手机布局已改变，请重新读取')
        if getattr(old,'metrics',None):
            async with Board(l) as board:
                if tablet_metrics(await board.get_homescreen_icon_metrics())!=old.metrics:
                    raise ValueError('设备已更换，请重新读取')
        if hasattr(old,'phone_rows'):
            async with Board(l) as board:
                metrics=await board.get_homescreen_icon_metrics()
                if metrics.get('homeScreenIconColumns')!=4 or metrics.get('homeScreenIconRows')!=old.phone_rows:
                    raise ValueError('设备已更换，请重新读取')
        if old==new:raise ValueError('没有变化')
        latest=save(key,old,automatic=True,phase='before')
        if changed:
            with (HOME/key/latest).with_suffix('.visibility').open('x') as f:
                f.write(digest(old)+inventory_id(new));f.flush();os.fsync(f.fileno())
        if await asyncio.wait_for(read(l),8)!=old:raise ValueError('备份期间布局改变，已取消')
        try:
            async with Board(l) as s:await asyncio.wait_for(s.set_icon_state(new),10)
            await asyncio.sleep(1.5)
            actual=await asyncio.wait_for(read(l),10)
            if actual!=new:raise RuntimeError()
        except Exception:
            raise UnconfirmedWrite('写入后未能确认一致，原布局已备份。请重新读取并核对，勿重复写入。')

    # The device has already committed. Never turn a backup failure into a retry.
    try:
        latest=save(key,actual,automatic=True,phase='after')
        if changed:
            with (HOME/key/latest).with_suffix('.visibility').open('x') as f:
                f.write(digest(actual)+inventory_id(old));f.flush();os.fsync(f.fileno())
    except Exception:
        return '已写入并核对，但写入后备份未完成。请手动备份，勿重复写入。'
    # Only prune once both snapshots are safe.
    try:prune(key,latest)
    except (OSError,ValueError):return '自动清理未完成，请检查备份列表'

async def store_metadata(channel,key,bids):
    from pymobiledevice3.services.installation_proxy import InstallationProxyService
    from classify import parse_store
    if not bids:return {}
    l,_=await connect(channel,key)
    async with l,InstallationProxyService(l) as service:
        response=await service.lookup(dict(BundleIDs=sorted(bids),ReturnAttributes=['iTunesMetadata']))
        return {bid:entry for bid,values in (response or {}).items() if bid in bids
                and (entry:=parse_store(values.get('iTunesMetadata'),bid))}


# System utilities with no user-launchable home screen icon.
INTERNAL={'com.apple.FTMInternal','com.apple.sidecar','com.apple.PreviewShell','com.apple.webapp'}

def available_icons(apps):
    records={}
    for bid,x in apps.items():
        if x.get('ApplicationType') not in ('User','System') or bid in INTERNAL:continue
        if x.get('IsHidden') or x.get('IsAppClip') or x.get('IsPlaceholder') or 'hidden' in (x.get('SBAppTags') or []):continue
        name=x.get('CFBundleDisplayName') or x.get('CFBundleName')
        if not name or not isinstance(name,str):continue
        records[bid]=dict(bundleIdentifier=bid,displayIdentifier=bid,displayName=name)
    return records

async def installed(channel,key):
    from pymobiledevice3.services.installation_proxy import InstallationProxyService
    l,_=await connect(channel,key)
    async with l,InstallationProxyService(l) as service:
        apps=await service.lookup(dict(ApplicationType='Any',ReturnAttributes=[
            'CFBundleIdentifier','CFBundleName','CFBundleDisplayName','ApplicationType',
            'SBAppTags','IsHidden','IsAppClip','IsPlaceholder']))
        if not apps:raise ValueError('未取得应用清单')
        return available_icons(apps)
