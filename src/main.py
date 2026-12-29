import os
import diagnostics, tempfile, widget_shelf
import asyncio,threading,sys,json,functools,re,sqlite3
from i18n import tr, LANGS, CATALOG
from pathlib import Path
import updates
import webview,device,scenes,classify,settings,store_genres
import colorsys,io,base64
from PIL import Image

def tone(url):
    try:
        with Image.open(io.BytesIO(base64.b64decode(url.split(',')[1]))) as im:
            im=im.convert('RGB').resize((24,24)).crop((2,2,22,22))
            swatch=im.quantize(colors=6).convert('RGB')
            samples=swatch.getcolors()
            def weight(pair):
                n,(r,g,b)=pair
                return n*(1+(max(r,g,b)-min(r,g,b))/160)
            r,g,b=max(samples,key=weight)[1]
            h,s,v=colorsys.rgb_to_hsv(r/255,g/255,b/255)
            if s<0.14 or v<0.12:return 1000+round(v*1000)
            # HSL lightness distinguishes tints from saturated colors at equal HSV value.
            return [round(((h+0.04)%1)*1000)%1000,round(v*(1-s/2)*1000)]
    except Exception:
        return 3000
from core import SYSTEM_CATEGORIES,is_widget,widget_span,preview_grids,geometry,with_geometry,identity_key,category,layout,items,movable,materialize,RULES,digest
ROOT=Path(__file__).parent
VERSION=(ROOT/'VERSION').read_text().strip()

def demo():
    names='电话 信息 Safari 音乐 微信 照片 地图 日历 备忘录 相机 钱包 设置 天气 时钟 提醒事项 健康 文件 查找 计算器 家庭 抖音 腾讯视频 京东 支付宝 网易云音乐 WPS办公 微信读书 美团 百度地图 飞书 哔哩哔哩 携程旅行 QQ 银行 淘宝 邮件 爱奇艺 钉钉 拼多多 铁路12306 小红书 优酷视频 会议 翻译'.split()
    names+=' TestFlight GitHub Developer Termius Outlook Excel Word 原神 王者荣耀 Steam Roblox Netflix Instagram Telegram YouTube Shadowrocket 指南针 快捷指令 语音备忘录 股市 提示 播客 图书 邮箱 浦发银行 宁波银行 京东金融 招商银行 中国银行 盒马 闲鱼 叮咚买菜 飞猪旅行 高德地图 滴滴出行 航旅纵横 Chrome 夸克 百度网盘 云盘 Firefox 多邻国 词典 有道翻译 学习通 新闻 阅读 快手 相册 剪映 修图 美图'.split()
    names.extend(['星球手账','随身小站'])
    a=[dict(displayName=n,bundleIdentifier='demo.'+str(i)) for i,n in enumerate(names)]
    identifiers={
        0:'mobilephone MobileSMS mobilesafari Music',
        5:'mobileslideshow Maps mobilecal mobilenotes camera Passbook Preferences weather mobiletimer reminders Health DocumentsApp findmy calculator Home',
        60:'compass shortcuts VoiceMemos stocks tips podcasts iBooks',
    }
    for offset,values in identifiers.items():
        for i,bid in enumerate(values.split(),offset):a[i]['bundleIdentifier']='com.apple.'+bid
    return [a[:4],a[4:20],*[a[i:i+24] for i in range(20,len(a),24)]]

def error_message(lang,exc):
    # Translate the two parameterized errors emitted by lower-level modules.
    text=str(exc)
    if text=='Invalid language':return tr(lang,'语言设置无效')
    for key,pattern in (
        ('首屏最多可指定 {0} 个应用',r'首屏最多可指定 (\d+) 个应用'),
        ('本机活动数据库读取失败（{0}），请检查读取权限或稍后重试。',
         r'本机活动数据库读取失败（(\w+)），请检查读取权限或稍后重试。'),
    ):
        match=re.fullmatch(pattern,text)
        if match:return tr(lang,key,match[1])
    return tr(lang,text[:140])

def safe(fn):
    @functools.wraps(fn)
    def inner(self,*args,**kw):
        try:
            with self._lock:
                if self._updating:raise ValueError('正在更新，请稍候…')
                return {'ok':True,'data':fn(self,*args,**kw)}
        except ValueError as e:return {'ok':False,'error':error_message(self._language,e)}
        except Exception as e:
            if fn.__name__ in ('load','pictures','apply'):
                return dict(ok=False,issue=diagnostics.classify_error(e),error=tr(self._language,'读取设备失败'),detail=type(e).__name__)
            if isinstance(e,(sqlite3.Error, PermissionError)) and fn.__name__ in ('backup','backup_limit','save_settings','remove_backups','rename_backup'):
                return dict(ok=False,issue='storage',error=tr(self._language,'本地数据无法读写'))
            return {'ok':False,'error':tr(self._language,'操作失败，请检查连接或权限 · {0}',type(e).__name__)}
    return inner

SYSTEM_NAMES={
    'com.apple.calculator':'计算器','com.apple.Translate':'翻译',
    'com.apple.mobiletimer':'时钟','com.apple.weather':'天气','com.apple.Maps':'地图',
    'com.apple.mobilenotes':'备忘录','com.apple.mobilecal':'日历',
    'com.apple.mobileslideshow':'照片','com.apple.reminders':'提醒事项',
    'com.apple.DocumentsApp':'文件','com.apple.shortcuts':'快捷指令',
}

WIDGET_TYPES={
    'com.apple.mobiletimer.datetime':'日期与时间',
    'com.apple.mobilenotes.FolderWidget':'备忘录文件夹',
    'com.apple.CalendarWidget.CalendarUpNextWidget':'接下来的日程',
    'com.apple.mobileslideshow.PhotosReliveWidget':'照片回忆',
}
def presentation(state):
    """Separate visual size from edit permission. Keep all original slot IDs."""
    desc,images={},{}
    for key,raw_item in items(state).items():
        x=raw_item if isinstance(raw_item,dict) else {}
        bid=identity_key(x)
        group=x.get('listType')=='folder'
        single=movable(x) or (x.get('iconType')=='app' and bid and not x.get('elements'))
        kind='folder' if group else 'app' if single else 'widget'
        members=[]
        if group:
            members=[child for pg in x.get('iconLists',[]) for child in pg if isinstance(child,dict)]
        elif kind=='widget':
            members=[child for child in x.get('elements',[]) if isinstance(child,dict)]
            if not members and x.get('containerBundleIdentifier'):members=[x]
            if not members and (x.get('elementType') or x.get('widgetIdentifier')):members=[x]
        elif bid:
            images[key]=bid
        names=[];thumbs=[]
        expand=not key.startswith('0-') and bool(scenes.children(x))
        for i,child in enumerate(members):
            appid=child.get('containerBundleIdentifier') or identity_key(child) or ''
            if kind=='widget' and not appid:
                identifier=child.get('widgetIdentifier','')
                providers={'com.apple.CalendarWidget.CalendarUpNextWidget':'com.apple.mobilecal',
                           'com.apple.mobileslideshow.PhotosReliveWidget':'com.apple.mobileslideshow'}
                appid=providers.get(identifier) or next((k for k in SYSTEM_NAMES if identifier==k or identifier.startswith(k+'.')),None)
                appid=appid or {'files':'com.apple.DocumentsApp','shortcuts':'com.apple.shortcuts'}.get(child.get('elementType'),'')
            fallback_name=appid.split('.')[-1] or '应用'
            if kind=='widget' and not appid:fallback_name=child.get('widgetIdentifier','').split('.')[-1] or '小组件'
            name=child.get('displayName') or SYSTEM_NAMES.get(appid) or fallback_name
            names.append(name)
            if group and appid:images[f"{key}:{i}"]=appid
            if expand:
                ref=f'{key}:{i}'
                images[ref]=appid
                desc[ref]=dict(name=name,cat=category(name,appid),parent=key,fixed=False,kind='app',**scenes.metadata(name,appid))
                if not child.get('displayName') and name in CATALOG:desc[ref]['nameKey']=name
            if i<(len(x['iconLists'][0]) if group and x.get('iconLists') else 4) and i<9:
                ref=f'{key}:{i}'
                thumbs.append(ref)
                if appid:images[ref]=appid
        fallback=SYSTEM_NAMES.get(bid) or bid.split('.')[-1] or '应用'
        if kind=='widget':fallback='组件堆栈' if len(names)>1 else (names[0] if names else '小组件')
        if group:fallback='文件夹'
        label=x.get('displayName') or fallback
        desc[key]=dict(name=label,cat=category(label,bid),fixed=not movable(x),
                       kind=kind,children=names,thumbs=thumbs,size=x.get('gridSize','small'),**scenes.metadata(label,bid))
        if kind=='widget':
            desc[key]['widgetSpan']=widget_span(x,bool(getattr(state,'metrics',None)))
            desc[key]['widgetTypes']=[WIDGET_TYPES.get(c.get('widgetIdentifier'),'') for c in members]
        if group and getattr(state,'metrics',None):
            desc[key]['pageSizes']=[len(pg) for pg in x['iconLists']]
        if not x.get('displayName') and fallback in CATALOG and not (kind=='widget' and len(names)==1 and members[0].get('displayName')):
            desc[key]['nameKey']=fallback
    system=('com.apple.mobilephone','com.apple.mobilesafari','com.apple.mobilesms','com.apple.music')
    for k,x in desc.items():
        x['canDock']=not x['fixed']
        if x['canDock']:
            bid=images[k].lower()
            if bid in system:x['systemSlot']=system.index(bid)
    return desc,images

class API:
    def __init__(self,preview_path=None):
        self._preview_path=preview_path
        self._lock=threading.Lock()
        self._updating=False
        self._uncertain=False
        self._offer=None
        self._first_after_update=any(arg.startswith('--update-ready=') for arg in sys.argv)
        self._key=None
        self._recovery=None
        try:
            self._open_stores(device.HOME.parent)
        except (OSError,sqlite3.Error,ValueError):
            self._recovery=tempfile.TemporaryDirectory(prefix='AoSorter-safe-')
            self._open_stores(Path(self._recovery.name), temporary=True)
        self._store={}
        self._apple=store_genres.Store()
        self._store_auto=False
        self._store_error=False
        self._manual={}
        self._widget_shelf={}
        self._installed={}
        self._list_error=False
    def _open_stores(self,root,temporary=False):
        if not temporary:diagnostics.check_stores(root)
        options=settings.Settings(root/'Settings.sqlite3')
        language='zh' if temporary else options.language()
        self._settings,self._language=options,language
        self._prefs=classify.Preferences(root/'Categories.sqlite3')
        self._genres=store_genres.Cache(root/'StoreGenres.sqlite3')
    @safe
    def retry_storage(self):
        if self._recovery:
            try:self._open_stores(device.HOME.parent)
            except (OSError,sqlite3.Error,ValueError):
                raise ValueError('本地数据无法读写') from None
            self._recovery.cleanup()
            self._recovery=None
        return self._language
    def apple_service(self, action='check'):
        if sys.platform!='win32' or '--check-demo' in sys.argv or self._updating or self._recovery:
            return 'skip'
        try:
            import apple_service
            return apple_service.ensure(action)
        except Exception:
            return 'failed'
    def usb_driver(self,action='check'):
        if sys.platform!='win32' or '--check-demo' in sys.argv or not getattr(sys,'frozen',False):
            return dict(status='unavailable')
        if not self._lock.acquire(blocking=False):
            return dict(status='unavailable')
        try:
            if self._updating or self._recovery:
                return dict(status='unavailable')
            import usb_driver
            return usb_driver.handle(self,action)
        except Exception:
            return dict(status='failed')
        finally:
            self._lock.release()
    def window_ready(self):
        updates.ready()
    def release_info(self):
        if self._first_after_update:
            self._first_after_update=False
            return None
        if sys.platform not in ('win32','darwin') or not getattr(sys,'frozen',False) or '--check-demo' in sys.argv:return None
        try:
            item=updates.latest()
            if sys.platform=='win32':self._offer=item
            return dict(version=item['version'],notes=item['notes'],newer=updates.version(item['version'])>updates.version(VERSION))
        except Exception:return None
    def install_release(self,expected):
        if not self._lock.acquire(blocking=False):return False
        try:
            if self._updating:return False
            if sys.platform=='win32':
                if not self._offer or self._offer['version']!=expected:return False
                updates.install_windows(VERSION,self._offer)
            else:
                updates.install(VERSION,expected)
            self._updating=True
            threading.Timer(.5,webview.windows[0].destroy).start()
            return True
        except Exception:return False
        finally:self._lock.release()
    def send_feedback(self,text):
        try:return updates.feedback(text)
        except Exception:return False
    def _confirm(self,title,body,*title_args,prefix=()):
        title=tr(self._language,title,*title_args)
        body='\n'.join([*prefix,tr(self._language,body)])
        if getattr(getattr(self,'_state',None),'metrics',None):
            title=title.replace('iPhone','iPad')
            body=body.replace('iPhone','iPad').replace('iOS','iPadOS')
        window=webview.windows[0]
        # The Cocoa backend reads these labels from the live window on every prompt.
        window.localization.update({'global.ok':tr(self._language,'确定'),'global.cancel':tr(self._language,'取消')})
        if not window.create_confirmation_dialog(title,title+'\n\n'+body):raise ValueError('操作已取消')
    def _library(self):
        visible=set()
        def collect(x):
            if not isinstance(x,dict):return
            if bid:=identity_key(x):visible.add(bid)
            for row in x.get('iconLists',[]):
                for child in row:collect(child)
        for x in items(self._state).values():collect(x)
        return {'lib-'+classify.identity(bid):x for bid,x in self._installed.items() if bid not in visible}

    def _extras(self,plan):
        keys=plan.get('added',[])
        library=self._library()
        if not isinstance(keys,list) or len(set(keys))!=len(keys) or not set(keys)<=library.keys():
            raise ValueError('已安装应用清单已变化，请重新读取')
        return {k:library[k] for k in keys}

    def _target(self,plan):
        if isinstance(plan,dict) and plan.get('style')=='scenes':
            return scenes.materialize_scene(self._state,plan,self._extras(plan),self._widget_shelf)
        return materialize(self._state,plan)

    def _presentation(self):
        desc,images=presentation(self._state)
        for k,record in self._widget_shelf.items():
            more,refs=presentation(with_geometry(self._state,[[],[record]]))
            entry=more['1-0']
            entry['storedWidget']=True
            entry['thumbs']=[r.replace('1-0:',k+':') for r in entry['thumbs']]
            images.update({r.replace('1-0:',k+':'):bid for r,bid in refs.items()})
            desc[k]=entry
        return desc,images
    def _classified(self):
        desc,images=self._presentation()
        for k,entry in self._library().items():
            images[k]=bid=identity_key(entry)
            name=entry['displayName']
            desc[k]=dict(name=name,kind='app',fixed=False,canDock=True,library=True,children=[],thumbs=[],**scenes.metadata(name,bid))
        for k,x in desc.items():
            if x['fixed']:continue
            bid=images[k]
            parent=desc.get(x.get('parent'),{}).get('name','')
            store=self._store.get(bid,{})
            x.update(classify.decide(x['name'],bid,parent,store,self._manual.get(classify.identity(bid))))
            if self._channel=='demo' and x['name'] in CATALOG:x['nameKey']=x['name']
            if self._channel=='demo' and x['source']!='手动指定' and x['cat']!='其他':
                x.update(source='示例分类',review=False)
            x['canLookup']=bool(store.get('item'))
            x['canComplete']=bool(self._key) and store_genres.eligible(bid) and (x['review'] or x['source']=='未识别')
            if x['sceneCat'] in ('开发','游戏','办公') and not x['hint']:x['hint']=x['sceneCat']
        return desc
    def _view(self):
        desc=self._classified()
        groups={}
        for k,x in scenes.pool_for(self._state,False,include_dock=True)[0].items():
            groups.setdefault(identity_key(x),[]).append(k)
        duplicates=[ks for ks in groups.values() if len(ks)>1]
        family='iPad' if getattr(self._state,'metrics',None) else 'iPhone'
        transport=self._channel.partition(':')[0]
        selection=f'{transport}:{self._key}:{family}' if self._key and re.fullmatch('[a-f0-9]{64}',self._key) else ''
        return dict(deviceName=getattr(self,'_device_name',''),selection=selection,recovery=bool(self._recovery),storeAuto=self._store_auto,storeReport=None,storeWarning='',
                    duplicates=duplicates,libraryError=self._list_error,version=VERSION,settings=self._settings.read(self._key,self._state),groups=classify.CATEGORIES,storeError=self._store_error,pages=layout(self._state),items=desc,channel=self._channel,
                    gridSlots=preview_grids(self._state),gridRows=geometry(self._state)['rows'],tablet=getattr(self._state,'metrics',None),ios=self._ios,token=self._token(),backups=device.backups(self._key),mac=sys.platform=='darwin')
    def device_choices(self):
        if self._recovery or '--check-demo' in sys.argv or self._updating:return []
        try:return asyncio.run(asyncio.wait_for(device.choices(),9))
        except Exception:return []

    @safe
    def load(self,channel,offer_store=False):
        # Invalidate even if the next read fails or both phones have identical pages.
        self._read_id=os.urandom(16).hex()
        self._previewed_backup=None
        if channel!='demo' and self._recovery:raise diagnostics.ConnectionIssue('storage')
        if channel=='demo':state,key,ios,build=demo(),None,'',''
        elif re.fullmatch(r'(USB|Network)(?::(?:[a-f0-9]{64}:)?(?:iPad|iPhone))?',channel):
            try:state,key,ios,build=asyncio.run(asyncio.wait_for(device.capture(channel),18))
            except ValueError as exc:
                if str(exc)=='布局不稳定，请解锁并退出编辑模式':raise
                raise diagnostics.ConnectionIssue('read') from exc
        else:raise ValueError('通道错误')
        layout(state)
        prefs=self._prefs.get(key) if key else {}
        store={};unavailable=False
        installed={};list_error=False
        if key:
            try:installed=asyncio.run(asyncio.wait_for(device.installed(channel,key),10))
            except Exception:list_error=True
        self._installed,self._list_error=installed,list_error
        if key:
            ids={identity_key(x) for x in scenes.pool_for(state,False,include_dock=True)[0].values()}
            ids.update(installed)
            try:store=asyncio.run(asyncio.wait_for(device.store_metadata(channel,key,ids),8))
            except Exception:unavailable=True
            for bid,genre in self._genres.read(key,ids,store).items():
                if store.get(bid,{}).get('genre') not in classify.GENRES:
                    store.setdefault(bid,{})['genre']=genre
        self._store,self._store_error,self._manual=store,unavailable,prefs
        self._previewed_backup=None
        self._uncertain=False
        self._device_name=getattr(state,'device_name','')
        self._state,self._key,self._ios,self._build,self._channel=state,key,ios,build,channel
        self._store_auto=False
        self._widget_shelf=widget_shelf.read(device.HOME,key,state)
        view=self._view()
        if key:self._auto_on_read(view,offer_store)
        if key and self._preview_path:
            path,self._preview_path=self._preview_path,None
            # Only resume a local preview against its exact original device layout.
            try:
                saved=json.loads(Path(path).read_text(encoding='utf8'))
                if saved.get('device')!=key or saved['token']!=digest(state):raise ValueError()
                plan=saved['plan']
                materialize(state,dict(style='scenes',pages=plan['pages'],keep=plan.get('keep',False)))
                view['preview']=dict(pages=plan['pages'],names=plan['names'],keep=bool(plan.get('keep')))
            except (OSError,ValueError,TypeError,KeyError,IndexError,AttributeError):
                view['previewUnavailable']=True
        return view
    def _token(self):
        read_id=getattr(self,'_read_id',None)
        if not read_id or not self._key:return digest(self._state)
        return digest([read_id,self._key,self._channel,self._state])
    def _check(self,token):
        if self._uncertain:raise ValueError("请重新读取当前桌面")
        if not self._key or self._token()!=token:raise ValueError('请读取当前设备')
    def _app_id(self,token,k):
        if self._token()!=token:raise ValueError('请重新读取当前桌面')
        pool,_=scenes.pool_for(self._state,False,include_dock=True)
        pool.update(self._library())
        if k not in pool:raise ValueError('请选择普通应用')
        return identity_key(pool[k])
    @safe
    def remember(self,token,k,cat):
        bid=self._app_id(token,k)
        if cat is not None and not classify.valid_category(cat):raise ValueError('分类无效')
        if self._key:self._prefs.set(self._key,bid,cat)
        self._manual[classify.identity(bid)]=cat
        return self._classified()
    @safe
    def supplement(self,token,k):
        bid=self._app_id(token,k)
        item=self._store.get(bid,{}).get('item')
        if not item:raise ValueError('此应用没有商店编号')
        self._confirm('查询 App Store 介绍？','仅向 Apple 发送所选应用的公开商店编号，查询中国或美国商店。介绍仅在本次读取中用于分类。')
        entry=classify.lookup_description(bid,item,before_request=self._apple.throttle)
        self._store[bid].update({k:v for k,v in entry.items() if v})
        return self._classified()
    def _store_candidates(self,current,keys=None):
        # Automatic requests use only the freshly read Home Screen, including
        # ordinary folder contents. The optional one-time action uses the preview.
        pool=scenes.pool_for(self._state,False,include_dock=keys is not None)[0]
        if keys is not None:pool.update(self._library())
        requested={}
        for k in pool if keys is None else keys:
            if k not in pool or not current[k].get('canComplete'):continue
            bid=identity_key(pool[k])
            if self._manual.get(classify.identity(bid)) is not None:continue
            requested[bid]=self._store.get(bid,{}).get('item') or 0
        return requested

    def _query_store(self,requested):
        try:
            matches,offline=self._apple.lookup(requested)
        except (OSError,ValueError):
            matches,offline={},True
        matches={bid:value for bid,value in matches.items() if bid in requested}
        for bid,(genre,_) in matches.items():
            self._store.setdefault(bid,{})['genre']=genre
        saved=self._genres.save(self._key,matches)
        return dict(matched=len(matches),kept=len(requested)-len(matches),offline=offline,cacheError=not saved)

    def _change_store_auto(self,enabled):
        if enabled:
            try:
                self._confirm('为这台 iPhone 开启 App Store 自动补全？',
                              '每次读取这台 iPhone 时，仅将桌面上待确认或未识别应用的标识符发送给 Apple，查询中国和美国商店。Apple 可据此知道这些应用。手动指定的分类会保留。匹配结果在本机缓存 30 天。可随时在「应用分类」中关闭。')
            except ValueError as exc:
                if str(exc)!='操作已取消':raise
                enabled=False
        # Do not make any requests unless explicit consent has been saved.
        try:self._settings.set_store_auto(self._key,enabled)
        except (OSError,sqlite3.Error) as exc:raise ValueError('自动补全设置未保存，请重试') from exc
        self._store_auto=enabled

    def _auto_on_read(self,view,offer_store):
        try:choice=self._settings.store_auto(self._key)
        except (OSError,sqlite3.Error):
            view['storeWarning']='无法读取自动补全设置，本次未联网'
            return
        if choice is False or (choice is None and offer_store is not True):return
        requested=self._store_candidates(view['items'])
        if choice is None:
            if not requested:return
            try:self._change_store_auto(True)
            except ValueError as exc:
                view['storeWarning']=str(exc)
                return
        else:self._store_auto=choice is True
        view['storeAuto']=self._store_auto
        if self._store_auto and requested:
            view['storeReport']=self._query_store(requested)
            if view['storeReport']['matched']:view['items']=self._classified()

    @safe
    def set_store_auto(self,token,enabled):
        self._check(token)
        if type(enabled) is not bool:raise ValueError('自动补全设置未保存，请重试')
        if enabled!=self._store_auto or not enabled:self._change_store_auto(enabled)
        current=self._classified()
        requested=self._store_candidates(current) if self._store_auto else {}
        report=self._query_store(requested) if requested else None
        return dict(recovery=bool(self._recovery),storeAuto=self._store_auto,storeReport=report,
                    items=self._classified() if report and report['matched'] else current)

    @safe
    def complete_store(self,token,keys):
        self._check(token)
        requested=self._store_candidates(self._classified(),keys)
        if not requested:raise ValueError('无需补全')
        self._confirm('向 Apple 查询 {0} 款应用？',
                      '仅发送待确认或未识别应用的标识符，查询中国和美国商店。Apple 可据此知道这些应用。匹配的分类在本机缓存 30 天，不发送设备信息、桌面布局或使用记录。',
                      len(requested))
        report=self._query_store(requested)
        return dict(items=self._classified(),**report)
    @safe
    def set_language(self,lang):
        self._settings.set_language(lang)
        self._language=lang
        return True
    @safe
    def save_settings(self,token,options):
        self._check(token)
        self._settings.save(self._key,self._state,options)
        return True
    @safe
    def validate_edit(self,token,plan):
        if self._token()!=token:raise ValueError('请重新读取当前桌面')
        # Tall widgets may not fit at the requested trailing ordinal even
        # when there is enough space. Try nearby ordinals on this page only.
        placement=plan.get('widgetPlacement') if isinstance(plan,dict) else None
        if placement:
            i,j=placement
            row=plan['pages'][i]
            key=row[j]
            if not 0<i<=15 or not 0<=j<len(row) or not isinstance(key,str) or not widget_span(
                    self._widget_shelf.get(key) or items(self._state).get(key),bool(getattr(self._state,'metrics',None))):
                raise ValueError('图标校验失败')
            for n in sorted(range(len(row)),key=lambda pos:abs(pos-j)):
                trial=row.copy()
                trial.insert(n,trial.pop(j))
                pages=plan['pages'].copy()
                pages[i]=trial
                try:target=self._target(dict(plan,pages=pages))
                except ValueError as exc:
                    if str(exc)!='超出屏幕容量':raise
                    continue
                return dict(gridSlots=preview_grids(with_geometry(self._state,target)),placement=n)
            raise ValueError('超出屏幕容量')
        target=self._target(plan)
        return dict(gridSlots=preview_grids(with_geometry(self._state,target)))
    @safe
    def arrange(self,token,opts):
        if self._token()!=token:raise ValueError('桌面已更新，请重新读取')
        result=scenes.build(self._state,self._classified(),dict(opts,language=opts.get('language',self._language),cats={},_extras=self._extras(opts),_saved=self._widget_shelf))
        target=scenes.materialize_scene(self._state,{**opts,**result},self._extras(opts),self._widget_shelf)
        result['gridSlots']=preview_grids(with_geometry(self._state,target))
        return result
    @safe
    def pictures(self,token):
        self._check(token)
        _,ids=self._presentation()
        ids.update({k:identity_key(x) for k,x in self._library().items()})
        data=asyncio.run(asyncio.wait_for(device.icons(self._channel,self._key,list(dict.fromkeys(ids.values()))),48))
        return {'icons':{k:data[v] for k,v in ids.items() if v in data},
                'tones':{k:tone(data[v]) for k,v in ids.items() if v in data}}
    @safe
    def open_frequency_settings(self):
        if sys.platform!='darwin':raise ValueError('仅 Mac 支持此操作')
        import subprocess
        bundle=next((p for p in Path(sys.executable).parents if p.suffix=='.app'),None)
        if bundle and getattr(sys,'frozen',False):
            subprocess.run(['/usr/bin/open','-R',str(bundle)],check=True,timeout=8)
        subprocess.run(['/usr/bin/open','x-apple.systempreferences:com.apple.preference.security?Privacy_AllFiles'],check=True,timeout=8)
        return True
    @safe
    def frequency(self,token):
        if sys.platform!="darwin":raise ValueError("仅 Mac 支持此操作")
        self._check(token)
        self._confirm('读取 28 天前台活动估算？','仅在本 Mac 处理。按系统构建号匹配同步来源，可能对应其他设备。缺失不代表不常用。需 Mac 读取权限。')
        from frequency import estimate
        ids={k:identity_key(x) for k,x in scenes.pool_for(self._state,False,include_dock=True)[0].items()}
        try:counts=estimate(self._build,set(ids.values()))
        except ValueError as exc:
            if isinstance(exc.__cause__,PermissionError):return {'permissionRequired':True}
            raise
        if not counts:raise ValueError('未匹配到记录，请手动标记常用')
        return {k:counts[v] for k,v in ids.items() if v in counts}
    @safe
    def backup(self,token,label=''):
        self._check(token)
        label=device.clean_backup_label(label)
        name=device.save(self._key,self._state)
        if label:device.set_backup_label(self._key,name,label)
        return device.backups(self._key)
    @safe
    def backup_list(self,token):
        self._check(token)
        names=device.backups(self._key)
        return dict(names=names,limit=device.retention(self._key),labels=device.backup_labels(self._key))

    @safe
    def rename_backup(self,token,name,label):
        self._check(token)
        device.set_backup_label(self._key,name,label)
        return device.backup_labels(self._key)

    @safe
    def backup_limit(self,token,count):
        self._check(token)
        device.set_retention(self._key,count)
        return True

    @safe
    def remove_backups(self,token,names):
        self._check(token)
        if not isinstance(names,list) or not names or not set(names)<=set(device.backups(self._key)):
            raise ValueError('请重新选择备份')
        self._confirm('永久删除 {0} 份布局备份？','仅删除本机所选备份，无法撤销。不会修改手机桌面。',len(names))
        device.delete_backups(self._key,names)
        self._previewed_backup=None
        return device.backups(self._key)

    @safe
    def preview_backup(self,token,name):
        self._check(token)
        self._previewed_backup=None
        state=with_geometry(self._state,device.read_backup(self._key,name))
        reason=notice=''
        try:
            stats={}
            target=device.restore_target(self._key,name,self._state,installed=self._installed,stats=stats)
            if stats.get('skipped'):
                notice=tr(self._language,'已跳过 {0} 个缺失项，后续图标已前移。',stats['skipped'])
            if stats.get('apps') or stats.get('widgets'):
                notice+=tr(self._language,'末尾新增 {0} 个图标、{1} 个组件。请核对后恢复。',stats['apps'],stats['widgets'])
            state=with_geometry(self._state,target)
        except ValueError as exc:reason=error_message(self._language,exc)
        pages=layout(state)
        desc,images=presentation(state)
        current={bid:k for k,bid in presentation(self._state)[1].items()}
        if state==self._state:reason=tr(self._language,'与当前读取的桌面相同，无需恢复')
        if not reason:self._previewed_backup=(name,digest(state))
        return dict(gridSlots=preview_grids(state),pages=pages,items=desc,refs={k:current[v] for k,v in images.items() if v in current},
                    reason=reason,notice=notice,dockChanged=state[0]!=self._state[0])

    @safe
    def apply(self,token,plan,restore):
        self._check(token)
        target=device.restore_target(self._key,restore,self._state,installed=self._installed) if restore else self._target(plan)
        if restore and getattr(self,'_previewed_backup',None)!=(restore,digest(target)):
            raise ValueError('请先重新预览这份备份')
        notices=[]
        if not restore and getattr(self._state,'metrics',None):
            def visible(rows):
                return {identity_key(x) for x in scenes.pool_for(rows,False,include_dock=True)[0].values()}
            if visible(self._state)-visible(target):
                raise ValueError('请重新生成预览，核对「需手动隐藏」文件夹。')
        if not restore and isinstance(plan,dict) and any(isinstance(k,dict) and k.get('manualHide') for row in plan.get('pages',[]) for k in row):
            notices.append(tr(self._language,'写入后请在设备上打开「需手动隐藏」，逐个选择「从主屏幕移除」。'))
        if target[0]!=self._state[0]:notices.append(tr(self._language,'底栏也将更改。'))
        kwargs={}
        old,new=device.inventory(self._state),device.inventory(target)
        if old!=new:
            removed,added=sum((old-new).values()),sum((new-old).values())
            if not restore and isinstance(plan,dict):
                counts=[len(plan.get(k,[])) for k in ('parkedWidgets','deletedWidgets','restoredWidgets')]
                cuts=plan.get('widgetCuts',{})
                if any(counts) or cuts:
                    notices.append(tr(self._language,'组件移入回收区 {0} 个，删除 {1} 个，放回 {2} 个，移出堆栈 {3} 项。不卸载应用。',*counts,sum(map(len,cuts.values()))))
                    removed=len(plan.get('hidden',[]))
                    added=len(plan.get('added',[]))
            if removed or added:
                notices.append(tr(self._language,'从桌面移除 {0} 个图标，添加 {1} 个图标。不会卸载应用。',removed,added))
            kwargs['visibility']=(device.inventory_id(self._state),device.inventory_id(target))
        title=('恢复 {0} 的布局？',restore[:19]) if restore else ('写入 iPhone 桌面？',)
        self._confirm(title[0],'写入前和写入核对成功后各自动备份一份。此功能为实验版，iOS 可能重新排列留白和小组件。请保持解锁和连接。备份不包含 App 数据。',*title[1:],prefix=notices)
        if kwargs and added:
            old_ids={identity_key(x) for x in scenes.pool_for(self._state,False,include_dock=True)[0].values()}
            new_ids={identity_key(x) for x in scenes.pool_for(target,False,include_dock=True)[0].values()}
            if new_ids-old_ids:
                current=asyncio.run(asyncio.wait_for(device.installed(self._channel,self._key),10))
                missing=new_ids-old_ids-current.keys()
                if missing:
                    # Only previously captured display-only leaves may be
                    # absent from the install list. Require a live icon too.
                    leaves=scenes.pool_for(target,False,include_dock=True)[0].values()
                    fallback={identity_key(x) for x in leaves if not x.get('bundleIdentifier')}
                    if not missing<=fallback:raise ValueError('应用清单已变化，请重新读取')
                    found=asyncio.run(asyncio.wait_for(device.icons(self._channel,self._key,sorted(missing)),12))
                    if not missing<=found.keys():raise ValueError('应用清单已变化，请重新读取')
        shelf=self._widget_shelf
        if not restore and isinstance(plan,dict):
            edited,_=scenes.edited_widgets(self._state,plan,shelf)
            shelf=widget_shelf.updated(shelf,plan,edited)
        save_shelf=shelf!=self._widget_shelf or widget_shelf.path(device.HOME,self._key).exists()
        if save_shelf:
            widget_shelf.save(device.HOME,self._key,self._widget_shelf,shelf,target)
        try:
            warning=asyncio.run(device.commit(self._channel,self._key,self._state,target,**kwargs))
        except device.UnconfirmedWrite:
            self._uncertain=True
            raise
        if kwargs:
            for x in scenes.pool_for(self._state,False,include_dock=True)[0].values():
                self._installed[identity_key(x)]=x
        self._state=with_geometry(self._state,target)
        if save_shelf:
            try:widget_shelf.save(device.HOME,self._key,shelf,shelf,target)
            except OSError:warning='组件暂存未完成，请重新读取'
        self._widget_shelf=widget_shelf.read(device.HOME,self._key,self._state)
        self._previewed_backup=None
        return dict(self._view(),cleanupWarning=warning)

def html(language='zh'):
    folder=ROOT/'ui'
    config=json.dumps([LANGS,language,CATALOG,scenes.LABELS,scenes.COMPACT,SYSTEM_CATEGORIES],ensure_ascii=False).replace('<','\\u003c')
    scripts=['let [localeKeys,locale,lexicon,zhFolders,compactLabels,systemCategories]='+config+';']
    scripts.extend((folder/n).read_text(encoding='utf8') for n in ['i18n.js','app.js','scenes.js','folders.js','backups.js','workspace.js','service.js','diagnostics.js','apple.js','usb.js'])
    return ((folder/'index.html').read_text(encoding='utf8')
            .replace('/*STYLE*/',(folder/'style.css').read_text(encoding='utf8'))
            .replace('/*APP*/','\n'.join(scripts)))

if __name__=='__main__':
    if sys.platform=='win32' and '--check-demo' in sys.argv:
        from win_demo import check_demo
        sys.exit(check_demo(API,html,VERSION))
    preview_path=next((arg.split('=',1)[1] for arg in sys.argv if arg.startswith('--preview-file=')),None)
    api=API(preview_path)
    window=webview.create_window('AoSorter '+VERSION,html=html(api._language),js_api=api,width=1520,height=870,min_size=(1010,720),background_color='#F5F6F8')
    if '--check-demo' in sys.argv or '--check-read' in sys.argv:
        def check():
            import time
            try:
                for _ in range(80):
                    if window.evaluate_js("document.querySelectorAll('.tile').length") == 20:
                        window.evaluate_js("document.getElementById('generate').click()")
                        for _ in range(60):
                            if window.evaluate_js("!!scenePlan && $('busy').hidden"):break
                            time.sleep(.1)
                        else:
                            print('DEMO_FAILED',flush=True)
                            return
                        print('DEMO_OK',VERSION,flush=True)
                        if '--check-read' in sys.argv:
                            window.evaluate_js("document.getElementById('load').click()")
                            for _ in range(300):
                                if window.evaluate_js("data.channel==='Network' && $('busy').hidden"):
                                    window.evaluate_js("document.querySelectorAll('#modes button')[3].click();$('generate').click()")
                                    print('READ_OK',window.evaluate_js("Object.keys(pics).length"),window.evaluate_js("Object.keys(tones).length"),flush=True)
                                    return
                                time.sleep(.2)
                            print('READ_FAILED',window.evaluate_js("$('note').textContent"),flush=True)
                        return
                    time.sleep(.1)
                print('DEMO_FAILED',flush=True)
            finally:
                window.destroy()
        webview.start(check,private_mode=True)
    elif '--preview-usb' in sys.argv:
        def preview():
            import time
            for _ in range(100):
                if window.evaluate_js("typeof data !== 'undefined' && data?.channel==='demo' && $('busy').hidden"):
                    window.evaluate_js("$('channel').value='USB';$('load').click()")
                    return
                time.sleep(.1)
        webview.start(preview,private_mode=True)
    else:
        if sys.platform=='win32':
            webview.start(gui='edgechromium',private_mode=True)
        else:
            webview.start(private_mode=True)
