"""All layout edits reference slots in a single immutable device snapshot."""
import hashlib, plistlib, re
from collections import Counter

SYSTEM_CATEGORIES=('系统工具','系统生活','系统服务')

# Built-in app identifiers are stable across languages. Apple developer and
# standalone productivity apps retain their functional category.
SYSTEM_APPS={('com.apple.'+suffix).casefold():category
             for category,suffixes in zip(SYSTEM_CATEGORIES,(
    'Preferences calculator mobiletimer compass measure Magnifier shortcuts Preview Translate VoiceMemos DocumentsApp mobilesafari tips level ruler',
    'weather Home Health Fitness Mind Music podcasts tv iBooks news Maps camera mobileslideshow journal games stocks sports Classical',
    'AppStore MobileStore Bridge findmy mobilemail mobilecal reminders mobilenotes freeform facetime mobilephone MobileSMS MobileAddressBook Passbook Passwords Invites supportapp store.Jolly FeedbackAssistant classroom',
)) for suffix in suffixes.split()}

RULES = {
    '社交':['微信','微博','小红书','qq','钉钉','飞书','信息','wechat','telegram','whatsapp','weixin','discord','通讯录','电话','facetime'],
    '影音':['视频','音乐','抖音','快手','优酷','爱奇艺','哔哩','bilibili','youtube','spotify','netflix','movie','播客','douyin','aweme','iqiyi','芒果'],
    '办公':['邮件','文档','表格','备忘录','日历','文件','会议','办公','提醒事项','office','mail','wps','excel','word','outlook','notion','chatgpt','pages','numbers','keynote'],
    '购物':['淘宝','京东','拼多多','美团','闲鱼','天猫','外卖','盒马','饿了么','taobao','amazon','shopping','aliexpress','ozon'],
    '出行':['地图','导航','打车','携程','铁路','航旅','12306','滴滴','高德','maps','amap','出行'],
    '财务':['银行','钱包','支付','证券','理财','金融','bank','alipay','wallet'],
    '摄影':['照片','相机','摄影','剪映','修图','photo','camera','capcut','美图'],
    '生活':['天气','健康','家庭','运动','健身','大众点评','咖啡','阅读','图书','新闻','weather','health','fitness'],
    '工具':['设置','密码','计算器','时钟','查找','工具','翻译','指南针','浏览器','录音','快捷指令','扫描','safari','chrome','vpn','shadowrocket','password','app store','aolinke','百度'],
    '其他':[]
}

def category(name,bid):
    for text in (name.lower(),bid.lower()):
        for group,words in RULES.items():
            if any(w in text for w in words):return group
    return '其他'

def raw(state):
    return plistlib.dumps(state,fmt=plistlib.FMT_BINARY)

def digest(state):
    return hashlib.sha256(raw(state)).hexdigest()

def identity_key(x):
    """Lookup key only. Never synthesize a bundle ID in the device record."""
    if not isinstance(x,dict):return ''
    bid=x.get('bundleIdentifier')
    if bid:return bid if isinstance(bid,str) else ''
    key=x.get('displayIdentifier')
    label=x.get('displayName')
    if not isinstance(key,str) or not isinstance(label,str) or not label.strip():return ''
    # Restored shortcuts may not appear in InstallationProxy. Restrict the
    # fallback to known leaf shapes, including Web Clips with an empty URL.
    fields={'displayName','displayIdentifier','iconModDate'}
    if 'webClipURL' in x:
        if set(x)<=fields|{'webClipURL'} and isinstance(x['webClipURL'],str) and re.fullmatch(r'[0-9a-zA-Z]{32}',key):
            return key
    elif set(x)<=fields and re.fullmatch(r'[a-zA-Z0-9_-]+(?:[.][a-zA-Z0-9_-]+)+',key):
        return key
    return ''

def movable(x):
    # Alternate home-screen icons may have a distinct displayIdentifier.
    # Move each complete record by slot, never deduplicate by bundle ID.
    if not isinstance(x,dict) or not identity_key(x):return False
    if x.get('listType') or x.get('elements') or x.get('gridSize'):return False
    if x.get('iconType')=='app':return x.get('iconLists',[])==[]
    return not x.get('iconType') and 'iconLists' not in x

def layout(state):
    if not isinstance(state,list) or len(state)<2 or not all(isinstance(p,list) for p in state):
        raise ValueError('无法识别此布局')
    return [[f'{p}-{i}' for i in range(len(page))] for p,page in enumerate(state)]

def items(state):
    return {f'{p}-{i}':x for p,page in enumerate(state) for i,x in enumerate(page)}

def materialize(state,plan):
    if isinstance(plan,dict) and plan.get('style')=='scenes':
        from scenes import materialize_scene
        return materialize_scene(state,plan)
    base=layout(state)
    pool=items(state)
    if not isinstance(plan,list) or len(plan)!=len(base):raise ValueError('页数不匹配')
    result=[]; used=[]
    for p,(old,new) in enumerate(zip(base,plan)):
        if not isinstance(new,list) or not new and old:raise ValueError('空页面')
        compact=len(new)!=len(old)
        if compact and (p<2 or len(new)>len(old) or not all(movable(pool[k]) for k in old)):
            raise ValueError('此页不支持合并')
        page=[]
        for j,k in enumerate(new):
            fixed=p==0 or not movable(pool[old[j]])
            if fixed and k!=old[j]:raise ValueError('保护项已改变')
            if isinstance(k,str):
                if k not in pool:raise ValueError('图标不存在')
                used.append(k);page.append(pool[k])
            else:
                if not compact or not isinstance(k,dict) or k.get('name') not in RULES:
                    raise ValueError('文件夹无效')
                members=k['members']
                if not 2<=len(members)<=9 or not all(m in pool and movable(pool[m]) for m in members):
                    raise ValueError('文件夹成员无效')
                used.extend(members)
                page.append(dict(displayName=k['name'],listType='folder',iconLists=[[pool[m] for m in members]]))
        result.append(page)
    if Counter(used)!=Counter(pool.keys()):raise ValueError('图标重复或缺失')
    return result

class TabletLayout(list):
    """Out-of-band device geometry, never included in SpringBoard records."""
    def __init__(self,pages,metrics):
        super().__init__(pages)
        self.metrics=metrics

def tablet_metrics(m):
    names=('Columns','Rows','DockMaxCount','FolderColumns','FolderRows')
    cols,rows,dock,fc,fr=(m.get('homeScreenIcon'+n) for n in names)
    cols,rows,dock,fc,fr=(int(v) if isinstance(v,float) and v.is_integer() else v for v in (cols,rows,dock,fc,fr))
    if not all(type(v) is int and a<=v<=b for v,a,b in
               [(cols,4,10),(rows,4,10),(dock,4,30),(fc,2,6),(fr,2,6)]):
        raise ValueError('无法确认 iPad 桌面规格，请重新读取')
    return dict(cols=int(cols),rows=int(rows),dock=int(dock),fc=int(fc),fr=int(fr))

class PhoneLayout(list):
    def __init__(self,pages,rows):
        super().__init__(pages)
        self.phone_rows=rows

def geometry(state):
    return getattr(state,'metrics',None) or dict(cols=4,rows=getattr(state,'phone_rows',6),dock=4,fc=3,fr=3)

def with_geometry(state,pages):
    if getattr(state,'metrics',None):return TabletLayout(pages,state.metrics)
    if hasattr(state,'phone_rows'):return PhoneLayout(pages,state.phone_rows)
    return pages

def footprint(x,pad):
    if not is_widget(x):return (1,1)
    size=re.sub('[^a-z0-9]','',str(x.get('gridSize','')).lower())
    for prefix in ('system','widget'):
        size=size.removeprefix(prefix)
    if pad:
        sizes={'small':(1,1),'medium':(2,1),'large':(2,2),'extralarge':(4,2)}
    else:
        sizes={'small':(2,2),'medium':(4,2),'large':(4,4)}
    return sizes.get(size,sizes['small'])

def widget_span(x,pad):
    if not is_widget(x):return None
    size=re.sub('[^a-z0-9]','',str(x.get('gridSize','')).lower())
    size=size.removeprefix('system').removeprefix('widget')
    if size in ('small','medium','large') or pad and size=='extralarge':
        return footprint(x,pad)

def slot_map(state,i,*,strict=False):
    """Map immutable SpringBoard ordinals to grid cells, including unused app slots."""
    m=geometry(state)
    cols,rows=m['cols'],m['rows']
    pad=bool(getattr(state,'metrics',None))
    page=state[i] if i<len(state) else []
    # iPadOS reports the normal grid globally. In portrait, a five-column
    # Home Screen switches to four columns on pages containing widgets.
    if pad and cols==5 and rows>=cols and any(is_widget(item) for item in page):
        compact=_place(page,4,rows,pad)
        if strict or len(compact)>=len(page):return compact
    return _place(page,cols,rows,pad)

def is_widget(x):
    return isinstance(x,dict) and x.get('listType')!='folder' and bool(
        x.get('gridSize') or x.get('elements') or x.get('widgetIdentifier') or x.get('elementType'))

def _place(page,cols,rows,pad):
    taken=set()
    slots=[]
    for j in range(rows*cols):
        w,h=footprint(page[j],pad) if j<len(page) else (1,1)
        for cell in range(cols*rows):
            if cell in taken:continue
            y,x=divmod(cell,cols)
            if x+w>cols or y+h>rows:continue
            block={cell+r*cols+c for r in range(h) for c in range(w)}
            if not taken.isdisjoint(block):continue
            slots.append((x,y,w,h))
            taken.update(block)
            break
        else:break
    return slots

def landscape_slots(state,i,portrait):
    """Reflow the same SpringBoard ordinals. Never increase write capacity."""
    cols=geometry(state)['rows']
    rows=max((x+w for x,y,w,h in portrait),default=geometry(state)['cols'])
    page=state[i] if i<len(state) else []
    rotated=_place(page,cols,rows,True)
    if len(rotated)==len(portrait):return rotated
    # A late wide widget can be stranded by row wrapping. Preserve every
    # slot, even on an unusual grid where the original footprint cannot fit.
    return [(y,x,h,w) for x,y,w,h in portrait]

def preview_grids(state):
    grids=slot_maps(state)
    if grids and getattr(state,'metrics',None):
        grids['landscape']={i:landscape_slots(state,i,g) for i,g in grids.items()}
    return grids

def slot_maps(state):
    return {i:slot_map(state,i) for i in range(1,len(state))
            if any(is_widget(x) for x in state[i])}

def validate_dock(old,new,limit=4):
    if len(new)>limit and limit!=4:raise ValueError('底栏已满')
    if len(new)>limit:raise ValueError('底栏最多放四个应用')
    for i in range(max(len(old),len(new))):
        a=old[i] if i<len(old) else None
        b=new[i] if i<len(new) else None
        if a!=b and any(x is not None and not movable(x) for x in (a,b)):
            raise ValueError('请保留底栏特殊项目的位置')

def inventory(state):
    def walk(x):
        if isinstance(x,dict) and x.get('listType')=='folder':
            for pg in x['iconLists']:
                for child in pg:yield from walk(child)
        else:yield digest(x)
    return Counter(key for page in state for x in page for key in walk(x))

def bump(version,level='patch'):
    if not re.fullmatch(r'\d+\.\d{1,2}\.\d{1,2}',version):raise ValueError(version)
    a,b,c=map(int,version.split('.'))
    if level=='major':return f'{a+1}.0.0'
    if level=='minor':b,c=b+1,0
    elif level=='patch':c+=1
    else:raise ValueError(level)
    b,c=b+c//100,c%100
    return f'{a+b//100}.{b%100}.{c}'
