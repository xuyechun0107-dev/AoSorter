"""Scene planning against immutable snapshot keys. No device I/O."""
from collections import defaultdict, Counter
from functools import lru_cache
from itertools import product
from pypinyin import lazy_pinyin
import unicodedata
from i18n import tr
from core import SYSTEM_APPS, SYSTEM_CATEGORIES, layout, items, movable, inventory, category, validate_dock, geometry, slot_map, landscape_slots, with_geometry, widget_span

HINTS = {
    '开发':['testflight','developer','github','gitlab','termius','aolinke','ssh','app store connect','working copy','pythonista','xcode','postman','swift playgrounds','远程桌面'],
    '办公':['wps','word','excel','outlook','teams','office','notes','notion','keynote','pages','numbers','mail','钉钉','飞书','会议','文档','备忘录','邮件','表格','企业微信','dingtalk','onenote'],
    '游戏':['游戏','王者','原神','和平精英','honor of kings','roblox','minecraft','steam','clash of clans','game','星穹铁道','绝区零','部落冲突','英雄联盟','植物大战僵尸'],
    'VPN':['shadowrocket','netflix','instagram','telegram','reddit','youtube','facebook','whatsapp','snapchat','chatgpt','claude','openvpn','wireguard','gemini','grok','外面的世界']
}
EXTRA = {
    '工具':['passwords','calculator','shortcuts','compass','measure','magnifier','find my','settings','clock','watch','preview'],
    '阅读':['books','journal','小说','dreame','highlights','读书','阅读'],
    '社交':['contacts','messages','phone','allink','dingtone','rednote','linkedin','pinterest','lemon8'],
    '生活':['reminders','home','tips','fitness'],
    '摄影':['醒图','dji fly'],
    '财务':['paypal','stocks','hsbc'],
    '浏览网盘':['浏览器','safari','chrome','夸克','网盘','云盘','dropbox','onedrive','firefox','百度','drive'],
    '学习翻译':['翻译','translate','duolingo','多邻国','词典','学习','有道'],
    '智能生活':['米家','xiaomi home','joolink','homekit','智能','huawei health'],
    '出行':['旅行','飞猪','klook','uber','grab','航班'],
    '购物':['1688','菜鸟','阿里巴巴','叮咚','pinduoduo','jd.com'],
    '影音':['短剧','videos','podcast','kwai','kuaishou','drama','tiktok','红果','music','快手'],
    '办公':HINTS['办公']+['files','calendar','freeform','voice memos','mymind','journal'],'游戏':HINTS['游戏'],'开发':HINTS['开发']
}
FOLDER_KEYS=('社交', '影音', '办公', '购物', '出行', '财务', '摄影', '生活', '工具', '智能生活', '知识管理', '金融交易', '海外社交', 'AI 助手', '浏览网盘', '阅读', '开发', '游戏', '网络工具', '安全隐私', '学习翻译', '跨境电商', '政务服务', '医疗健康', '其他', '系统工具', '系统生活', '系统服务')
ENGLISH={key:tr("en",key) for key in FOLDER_KEYS}
LABELS={'财务':'银行金融','工具':'实用工具','出行':'出行必备','购物':'外卖购物','摄影':'照片视频','生活':'日常生活','影音':'影音视听','办公':'办公协同','社交':'社交通讯'}

# A display / planning projection only. Keep per-app decisions at full precision.
COMPACT={detail:label for label,details in {
    '社交通讯':('社交','海外社交'),
    '影音娱乐':('影音','摄影','游戏'),
    '工作效率':('办公','开发','AI 助手'),
    '阅读学习':('阅读','学习翻译','知识管理'),
    '购物消费':('购物','跨境电商'),
    '财务金融':('财务','金融交易'),
    '生活服务':('生活','出行','智能生活','政务服务','医疗健康'),
    '实用工具':('工具','浏览网盘','网络工具','安全隐私'),
    **{name:(name,) for name in SYSTEM_CATEGORIES},
    '其他':('其他',),
}.items() for detail in details}

def metadata(name,bid):
    text=name.casefold()
    def matches(words):
        return any(w in text for w in words)
    hint=next((key for key,words in HINTS.items() if matches(words)),None)
    if text in ('x','google'):hint='VPN'
    cat=next((key for key,words in EXTRA.items() if matches(words)),category(name,bid))
    return dict(hint=hint,sceneCat=SYSTEM_APPS.get(bid.casefold(),cat),system=bid.casefold() in SYSTEM_APPS)

def children(x):
    if not isinstance(x,dict) or x.get('listType')!='folder':return []
    flat=[c for page in x['iconLists'] for c in page]
    return flat if all(map(movable,flat)) else []

def pool_for(state,keep,*,include_dock=False):
    pool={}; fixed={}
    for k,x in items(state).items():
        if (k.startswith('0-') and not (include_dock and movable(x))) or (keep and k.startswith('1-')) or not movable(x) and not children(x):
            fixed[k]=x
        elif movable(x):pool[k]=x
        else:
            for i,c in enumerate(children(x)):pool[f'{k}:{i}']=c
    return pool,fixed

def visible_pool(state,keep,hidden,extras):
    pool,fixed=pool_for(state,keep,include_dock=True)
    if not isinstance(hidden,list) or len(set(hidden))!=len(hidden) or not set(hidden)<=pool.keys():
        raise ValueError('回收区包含无效或固定项目')
    removed=[pool.pop(k) for k in hidden]
    pool.update(extras)
    expected=inventory(state)-inventory([removed])+inventory([list(extras.values())])
    return pool,fixed,expected

def edited_widgets(state,request,saved=None):
    """Accept only snapshot keys and member indexes, never client widget records."""
    source=items(state)
    pad=bool(getattr(state,'metrics',None))
    restored=request.get('restoredWidgets',[])
    parked=request.get('parkedWidgets',[])
    deleted=request.get('deletedWidgets',[])
    cuts=request.get('widgetCuts',{})
    if not isinstance(cuts,dict) or not all(isinstance(v,list) and all(isinstance(k,str) for k in v)
                                             for v in (restored,parked,deleted)):
        raise ValueError('图标校验失败')
    removed=parked+deleted
    if len(set(removed+restored))!=len(removed+restored) or set(deleted)&cuts.keys():
        raise ValueError('图标重复或缺失')
    edited={}
    for k in set(removed+restored)|cuts.keys():
        record=(saved or {}).get(k) if k in restored or k in cuts and k not in removed and k.startswith('widget-') else source.get(k)
        if not record or k.startswith('0-') or not widget_span(record,pad):
            raise ValueError('图标校验失败')
        if k in cuts:
            children=record.get('elements',[])
            indexes=cuts[k]
            if not isinstance(indexes,list) or not indexes or not all(type(i) is int and 0<=i<len(children) for i in indexes) or len(set(indexes))!=len(indexes) or len(indexes)>=len(children):
                raise ValueError('图标校验失败')
            remaining=[v for n,v in enumerate(children) if n not in indexes]
            record=dict(record,elements=remaining)
            if record.get('userSelectedElementIdentifier') not in [v.get('uniqueIdentifier') for v in remaining]:
                record.pop('userSelectedElementIdentifier',None)
        if k in source or k in restored:edited[k]=record
    return edited,set(removed)

def materialize_scene(state,request,extras=None,saved=None):
    m=geometry(state)
    per=m['fc']*m['fr']
    pages=request.get('pages')
    keep=request.get('keep') is True
    pool,fixed,expected=visible_pool(state,keep,request.get('hidden',[]),extras or {})
    edited,removed=edited_widgets(state,request,saved)
    for key,record in edited.items():
        if key in fixed:
            expected-=inventory([[fixed.pop(key)]])
        if key not in removed:
            fixed[key]=record
            expected+=inventory([[record]])
    base=layout(state)
    if not isinstance(pages,list) or not 2<=len(pages)<=16 or keep and pages[1]!=base[1]:
        raise ValueError('请保留受保护的首屏并限制在 15 屏内')
    result=[]; used=[]
    originals={k:x for k,x in items(state).items() if k not in fixed and children(x)}
    origins=set()
    for i,row in enumerate(pages):
        if not isinstance(row,list) or i and not row:raise ValueError('不能生成空屏')
        out=[]
        for j,k in enumerate(row):
            if isinstance(k,str) and k in fixed and (k==f'{i}-{j}' or (
                    i and not k.startswith('0-') and widget_span(fixed[k],bool(getattr(state,'metrics',None))))):
                out.append(fixed[k]);used.append(k)
            elif isinstance(k,str) and k in pool:
                out.append(pool[k]);used.append(k)
            elif isinstance(k,str) and k in originals and k not in origins:
                origins.add(k)
                out.append(originals[k])
                used.extend(f'{k}:{n}' for n in range(len(children(originals[k]))))
            elif isinstance(k,dict):
                group=k.get('members')
                if not isinstance(group,list) or not 1<=len(group)<=per*15 or any(not isinstance(c,str) or c not in pool for c in group):
                    raise ValueError('文件夹成员无效')
                origin=k.get('origin')
                if origin is not None:
                    if origin not in originals or origin in origins:raise ValueError('文件夹来源无效')
                    origins.add(origin)
                    folder=dict(originals[origin])
                else:
                    folder=dict(listType='folder')
                name=k.get('name',folder.get('displayName') or '文件夹') if origin else k.get('name')
                if origin is None or name!=(folder.get('displayName') or '文件夹'):
                    if not isinstance(name,str) or not 1<=len(name.strip())<=32 or any(ord(c)<32 for c in name):
                        raise ValueError('文件夹名称无效')
                    folder['displayName']=name.strip()
                if origin is None or group!=[f'{origin}:{n}' for n in range(len(children(folder)))]:
                    if len(group)<2 and not (k.get('manualHide') is True and not origin):raise ValueError('文件夹成员无效')
                    folder['iconLists']=[[pool[c] for c in group[n:n+per]] for n in range(0,len(group),per)]
                out.append(folder)
                used.extend(group)
            else:raise ValueError('固定位置已改变或图标无效')
        result.append(out)
        if i and not (keep and i==1):
            # Validate the destination geometry, including widgets that changed pages.
            old=state[i] if i<len(state) else []
            limit=slot_map(with_geometry(state,result),i,strict=out!=old)
            if len(out)>len(limit):raise ValueError('超出屏幕容量')
    validate_dock(state[0],result[0],m['dock'])
    if Counter(used)!=Counter([*pool,*fixed]) or inventory(result)!=expected:
        raise ValueError('图标重复或缺失')
    return result

def build(state,desc,opts):
    # Try the most open arrangement first. Only fold more when it saves a screen.
    target=int(opts.get('target',0))
    attempts=[opts.get('packing','rows')]
    # Automatic page count should not silently disable the chosen row layout.
    # A numerical target still opts into denser alternatives.
    if not target and opts.get('autoCompact') and attempts[0]!='rows':target=max(1,len(state)-2)
    if target and opts.get('categoryMode')=='compact' and opts.get('autoCompact'):
        target=min(target,len(state)-1)
    if target and attempts[0] not in ('none','pairs','mixed','colors'):
        if attempts[0]=='rows':attempts.extend(['four','three','two','one','folders'])
        attempts.append('dense')
    best=None
    for packing in attempts:
        try:
            candidate=arrange(state,desc,opts,packing)
        except ValueError as exc:
            failure=exc
            continue
        if best is None or len(candidate['pages'])<len(best['pages']):
            best=candidate
        if not target or len(best['pages'])-1<=target:break
    if best is None:raise failure
    return best

@lru_cache(maxsize=2048)
def alphabet(name):
    clean=''.join(c for c in unicodedata.normalize('NFKC',name) if unicodedata.category(c)!='Cf')
    return ''.join(lazy_pinyin(clean.strip().casefold())).casefold()

def sort_favorites(keys,desc,cat,freq,order):
    if order in ('az','za'):
        return sorted(keys,key=lambda k:alphabet(desc[k]['name']),reverse=order=='za')
    # Missing estimates are not zero. Preserve input order for ties.
    direction=1 if order=='low' else -1
    ranked=sorted(keys,key=lambda k:(k not in freq,direction*freq.get(k,0)))
    if order=='group':
        groups=defaultdict(list)
        for k in ranked:groups[cat(k)].append(k)
        return [k for group in groups.values() for k in group]
    return ranked

def favorite_rows(stars,groups,cat,folder,direct=3,per=9):
    """One chunk per category per screen. Each anchor consumes real apps only."""
    grouped=defaultdict(list)
    for k in stars:grouped[cat(k)].append(k)
    lines=[]
    for name,marked in grouped.items():
        others=groups[name]
        for offset in range(0,len(marked),direct):
            chunk=marked[offset:offset+direct]
            future=(len(marked)-offset-1)//direct
            size=min(per,max(2,len(others)-2*future-max(0,direct-len(chunk))))
            if len(others)>=2:
                anchor=folder(name,others[:size])
                del others[:size]
            else:
                anchor=others.pop(0) if others else None
            while len(chunk)<direct and others:chunk.append(others.pop(0))
            lines.append((name,[anchor]+chunk))
    return lines

def paired_rows(stars,remaining,cat,folder,packing,priority,compact=False,width=4,limit=135):
    # Marked apps arrive in the chosen favorite order, others by usage and layout.
    groups=defaultdict(list)
    for key in stars+remaining:groups[cat(key)].append(key)
    marked=Counter(cat(k) for k in stars)
    names=list(groups)
    if priority=='category':
        names=[n for n in names if marked[n]]+sorted(n for n in names if not marked[n])
    rows=[]; pairs=[]; loose=[]
    def block(name,count):
        keys=groups[name]
        hidden=keys[count:]
        anchor=folder(name,hidden[:limit])
        anchor['directCount']=count
        extra=hidden[limit:]
        while compact and len(extra)>1:
            size=limit-1 if len(extra)==limit+1 else limit
            loose.append(folder(name,extra[:size]))
            extra=extra[size:]
        loose.extend(extra)
        return [anchor,*keys[:count]]
    for name in names:
        keys=groups[name]
        if name in SYSTEM_CATEGORIES and len(keys)==2 and not marked[name]:
            loose.append(folder(name,keys))
        elif width==6 and len(keys)==3:
            loose.append(folder(name,keys[1:]))
            loose.append(keys[0])
        elif len(keys)<3:
            loose.extend(keys)
        elif packing=='mixed' and marked[name]>=width-1 and len(keys)>=width+1:
            rows.append(block(name,width-1))
        else:pairs.append(name)
    while len(pairs)>=2:
        # Prefer a category with two favorites for the wider half.
        if width==5:
            eligible=[n for n in pairs if len(groups[n])>=4]
            if not eligible:break
            right=max(eligible,key=lambda n:min(2,marked[n]))
            pairs.remove(right)
            # Leave the next double favorite available for another wide block.
            left=min(pairs,key=lambda n:(len(groups[n])>=4 and marked[n]>=2,len(groups[n])>=4))
            pairs.remove(left)
            rows.append(block(left,1)+block(right,2))
        else:
            count=2 if width==6 else 1
            rows.append(block(pairs.pop(0),count)+block(pairs.pop(0),count))
    for name in pairs:
        last=block(name,2 if width in (5,6) and len(groups[name])>=4 else 1)
        need=width-len(last)
        if len(loose)>=need:
            rows.append(loose[:need]+last if width==5 and len(last)==3 else last+loose[:need])
            del loose[:need]
        else:loose=last+loose
    return rows,loose

def fit_blocks(groups, space, page_width, phone, used, reserve_four=False, previous=()):
    """Bounded packing over contiguous cells. Never split a folder and its shortcuts."""
    # Groups of the same width compete in stable order, manual before automatic.
    choices={}
    for i,(line,category) in enumerate(groups):
        size=len(line)
        if size>space or category in used:continue
        if reserve_four and size==4 and line[0].get('folderRule'):continue
        choices.setdefault(size,[]).append(i)
    patterns={4:((2,2),(4,)) if phone else ((4,),(2,2)),
              5:((5,),(2,3),(4,),(2,2)),6:((4,2),(6,),(3,3),(2,2,2),(5,),(2,3))}
    prefs=patterns.get(page_width,())
    best=()
    best_score=()
    def visit(pick,sizes,total,seen):
        nonlocal best,best_score
        if pick:
            manual=sum(len(groups[i][0]) for i in pick if groups[i][0][0].get('folderRule'))
            rank=len(prefs)-prefs.index(sizes) if sizes in prefs else 0
            anchors=tuple(sum(sizes[:n]) for n in range(1,len(sizes)))
            aligned=bool(anchors and anchors==previous)
            score=(total==space, bool(manual), total, aligned, rank, manual, -pick[0])
            if score>best_score:best_score,best=score,pick
        for size,indices in choices.items():
            if size+total>space:continue
            for i in indices:
                cat=groups[i][1]
                if i in pick or cat in seen:continue
                visit(pick+(i,),sizes+(size,),total+size,seen|({cat} if cat else set()))
                break
    visit((),(),0,set())
    return best


def place_blocks(grid,slots,groups,entries,phone,reserve_four=False,layout_width=4):
    """Fill consecutive free slots in ordinal order, leaving widgets intact."""
    cols=max((x+w for x,y,w,h in grid),default=0)
    used=set()
    last=max((i for i,k in enumerate(slots) if k is not None),default=-1)
    previous=()
    j=0
    while j<len(grid):
        if slots[j] is not None:
            j+=1
            continue
        x,y,_,_=grid[j]
        stop=j+1
        while stop<len(grid) and slots[stop] is None and grid[stop]==(x+stop-j,y,1,1):
            stop+=1
        space=stop-j
        pick=fit_blocks(groups,space,cols,phone,used,reserve_four,previous)
        if not pick and reserve_four and not entries and (j<=last or not j):
            pick=fit_blocks(groups,space,cols,phone,used)
        if pick and not x:
            previous=tuple(sum(len(groups[k][0]) for k in pick[:n]) for n in range(1,len(pick)))
        # Right-align a single block one cell short of a full device row.
        # Do not split another bound group or consume space occupied by a widget.
        if x==0 and space==layout_width and len(pick)==1 and len(groups[pick[0]][0])==space-1:
            if not entries:
                # A spare app from an automatic folder can avoid an extra page.
                heads=[line[0] for line,_ in groups]+slots[:j]
                spare=next((h for h in heads if isinstance(h,dict) and
                            not h.get('folderRule') and len(h.get('members',[]))>2),None)
                if spare:entries.append(spare['members'].pop())
            if entries:
                slots[j]=entries.pop(0)
                j+=1
        for i in pick:
            line,category=groups[i]
            slots[j:j+len(line)]=line
            j+=len(line)
            if category:used.add(category)
        for i in sorted(pick,reverse=True):groups.pop(i)
        while j<stop:
            if not entries:
                if j>last:return
                # Only borrow from an automatic folder to reach a later widget.
                spare=next((k for k in slots[:j] if isinstance(k,dict) and
                            not k.get('folderRule') and len(k['members'])>2),None)
                if spare:entries.append(spare['members'].pop())
                else:return
            slots[j]=entries.pop(0)
            j+=1


def flex_groups(forced,rows,marked_rows,rest):
    """Turn the existing automatic rows and paired layouts into atomic blocks."""
    groups=[(line,None) for line in forced]
    loose=[]
    def split(line,category=None):
        i=0
        while i<len(line):
            head=line[i]
            if isinstance(head,dict):
                n=head.get('directCount',len(line)-i-1)
                if n and i+n<len(line) and all(isinstance(x,str) for x in line[i+1:i+n+1]):
                    head['directCount']=n
                    groups.append((line[i:i+n+1],category))
                    i+=n+1
                    continue
            if head is not None:loose.append(head)
            i+=1
    for category,line in marked_rows:split(line,category)
    for line in rows:split(line)
    for entry in rest:
        if isinstance(entry,dict) and entry.get('directCount'):
            # A last unmatched half in paired mode can be in the loose tail.
            break
    else:return groups,loose+rest
    i=0
    while i<len(rest):
        entry=rest[i]
        n=entry.get('directCount',0) if isinstance(entry,dict) else 0
        if n:split(rest[i:i+n+1])
        else:loose.append(entry)
        i+=n+1
    return groups,loose


# main.tone rotates HSV hue by .04 so reds straddle neither end.
# Neutral swatches use 1000 + brightness, missing icons use 3000.
COLOR_BANDS=((85,'红色'),(165,'橙色'),(235,'黄色'),(465,'绿色'),(570,'青色'),
             (745,'蓝色'),(885,'紫色'),(1000,'粉色'),(1270,'黑色'),(1830,'灰色'),(2001,'白色'))

def tone_name(tone):
    if isinstance(tone,(int,float)) and 0<=tone<=2000:
        return next(name for limit,name in COLOR_BANDS if tone<limit)

def color_cycle(first):
    names=[name for _,name in COLOR_BANDS]
    start=names.index(first) if first in names else 0
    return names[start:]+names[:start]

SHADES={
    '红色':('粉红','大红','深红'), '橙色':('浅橙','橙色','深橙'),
    '黄色':('浅黄','明黄','深黄'), '绿色':('浅绿','正绿','深绿'),
    '青色':('浅青','青色','深青'), '蓝色':('浅蓝','正蓝','深蓝'),
    '紫色':('浅紫','紫色','深紫'), '粉色':('浅粉','玫粉','深粉'),
    '黑色':('墨黑','黑色','炭黑'), '灰色':('深灰','中灰','浅灰'),
    '白色':('灰白','乳白','纯白')
}

def color_detail(value,cycle):
    # Older snapshots only contain hue. Keep their hue order within the base shade.
    light=500
    if isinstance(value,(list,tuple)) and len(value)==2:
        value,light=value
    name=tone_name(value)
    if not name or not isinstance(light,(int,float)) or not 0<=light<=1000:
        return (len(cycle),0,0),None
    if value>=1000:
        # Neutrals continue the original black-to-white ramp.
        low,high={'黑色':(1080,1180),'灰色':(1450,1650),'白色':(1900,1970)}[name]
        index=int(value>=low)+int(value>=high)
        order=(cycle.index(name),value,0)
    else:
        index=0 if light>=650 else 2 if light<365 else 1
        order=(cycle.index(name),-light,value)
    return order,SHADES[name][index]

def color_folders(keys,details,folder,cycle,favorites):
    """Choose the smoothest circular sequence of folder covers, then rotate.

    Keep the hue wheel fixed. For each chromatic family try both lightness
    directions. With eight families there are at most 256 combinations.
    """
    buckets=defaultdict(list)
    for key in sorted(keys,key=lambda k:details[k][0]):
        order,shade=details[key]
        buckets[order[0],shade].append(key)
    families=defaultdict(list)
    unknown=[]
    for (family,shade),members in buckets.items():
        if shade is None:
            unknown.extend(members)
            continue
        group=families[family]
        at=0
        while at<len(members):
            size=8 if len(members)-at==10 else 9
            part=members[at:at+size]
            # Every member is visible in the 3x3 cover. For neutral colors
            # the second sort component is 1000 + brightness.
            levels=[details[k][0][1] for k in part]
            level=round(sum(v-1000 if v>=1000 else -v for v in levels)/len(part))
            group.append((level,shade,part))
            at+=size
    if not families:return unknown

    # Use a fixed tie-break order independent of the selected first color.
    order=[cycle.index(name) for _,name in COLOR_BANDS if cycle.index(name) in families]
    choices=[]
    for family in order:
        group=families[family]
        choices.append((False,True) if cycle[family] not in ('黑色','灰色','白色') and group[0][0]!=group[-1][0] else (False,))
    def cost(directions):
        ends=[(families[f][-1 if reverse else 0][0],families[f][0 if reverse else -1][0])
              for f,reverse in zip(order,directions)]
        jumps=[abs(ends[i-1][1]-start) for i,(start,_) in enumerate(ends)]
        return sum(j*j for j in jumps),sum(directions)
    reverse_by_family=dict(zip(order,min(product(*choices),key=cost)))
    result=[]
    for family in sorted(families):
        reverse=reverse_by_family[family]
        group=families[family]
        for _,shade,part in reversed(group) if reverse else group:
            if reverse:
                part=sorted(part,key=lambda k:details[k][0][1],reverse=True)
            # Split after sorting/chunking so marking a favorite never assigns
            # it to a different cover or changes the gradient's direction.
            inside=[key for key in part if key not in favorites]
            if len(inside)>1:result.append(folder(shade,inside))
            else:result.extend(inside)
            result.extend(key for key in part if key in favorites)
    return result+unknown


def arrange(state,desc,opts,packing):
    m=geometry(state)
    pad=getattr(state,'metrics',None)
    cells=m['cols']*m['rows']
    landscape=bool(pad and opts.get('landscape') is True)
    columns=m['rows'] if landscape else m['cols']
    width=6 if landscape and columns==6 else 5 if pad and columns>=5 else 4
    right=width-1
    per=m['fc']*m['fr']
    keep=opts['keep']
    base=layout(state)
    dock=opts.get('dock',base[0])
    if not isinstance(dock,list) or len(dock)>m['dock'] or any(not isinstance(k,str) for k in dock):
        raise ValueError('底栏图标无效')
    # Use snapshot keys for identity, but reserve only the current Dock.
    if any(k.startswith('1-') for k in dock):keep=False
    hidden=opts.get('hidden',[])
    extras=opts.get('_extras',{})
    if any(k.startswith('1-') for k in hidden):keep=False
    # Reserve the current preview, including generated folders and library items.
    frozen={}
    for item in opts.get('locks',[]):
        i=item['index']
        if not 1<=i<=15 or i in frozen or not item['row']:
            raise ValueError('不能生成空屏')
        frozen[i]=item
    def identities(row):
        for entry in row:
            if isinstance(entry,dict):
                yield from entry['members']
            else:
                yield entry
    if 1 in frozen or any(k.startswith('1-') for item in frozen.values() for k in identities(item['row'])):
        keep=False
    edited,removed=edited_widgets(state,opts,opts.get('_saved'))
    if any(k.startswith('1-') for k in removed):keep=False
    positions=opts.get('widgetPositions',{})
    if not isinstance(positions,dict):raise ValueError('图标重复或缺失')
    if any(k.startswith('1-') or pos[0]==1 for k,pos in positions.items()):keep=False
    pool,fixed,_=visible_pool(state,keep,hidden,extras)
    for k in removed:fixed.pop(k)
    base=[[k for k in row if k not in removed] for row in base]
    original=items(state)
    for item in frozen.values():
        for key in identities(item['row']):
            if key in opts.get('restoredWidgets',[]):continue
            if key in fixed:
                if widget_span(fixed[key],bool(pad)):fixed.pop(key)
                continue
            if key in pool:pool.pop(key)
            elif children(original.get(key)):
                for n in range(len(children(original[key]))):
                    if pool.pop(f'{key}:{n}',None) is None:raise ValueError('图标重复或缺失')
            else:raise ValueError('图标重复或缺失')
    # Rebuild the grid from preview ordinals, retaining snapshot keys for materialization.
    for row in base:
        for j,k in enumerate(row):
            if k in positions or k not in fixed and widget_span(original[k],bool(pad)):
                row[j]=None
    for k,pos in positions.items():
        if (k not in fixed or not widget_span(fixed[k],bool(pad)) or not isinstance(pos,list)
                or len(pos)!=2 or not all(type(v) is int for v in pos)):
            raise ValueError('固定位置已改变或图标无效')
        i,j=pos
        if not 1<=i<=15 or not 0<=j<cells or i in frozen:raise ValueError('超出屏幕容量')
        while len(base)<=i:base.append([])
        row=base[i]
        row.extend([None]*max(0,j+1-len(row)))
        if row[j] in fixed:raise ValueError('固定位置已改变或图标无效')
        row[j]=k
    geometry_state=with_geometry(state,[[original.get(k,{}) for k in row] for row in base])
    for n,k in enumerate(dock):
        if k in pool:pool.pop(k)
        elif k!=f'0-{n}' or k not in fixed:raise ValueError('底栏图标重复或无效')
    names=['Dock']; pages=[list(dock)]
    fav=set(opts['fav']); freq=opts['freq']; cats=opts['cats']
    priority=opts.get('priority','frequent')
    if priority=='color':
        fav=set()
        cycle=color_cycle(opts.get('firstColor'))
        details={k:color_detail(opts.get('tones',{}).get(k),cycle) for k in pool}
    def score(k):
        if priority=='color':return tuple(-n for n in details[k][0])
        return (k in fav,freq.get(k,0),":" not in k)
    compact=opts.get('categoryMode')=='compact'
    def detail(k):return cats.get(k,desc[k]['sceneCat'])
    def cat(k):
        key=detail(k)
        return COMPACT.get(key,'其他') if compact and not key.startswith('custom:') else key
    lang=opts.get('language','zh')
    def folder(name,keys):
        if name.startswith('custom:'):return dict(name=name[7:],members=keys)
        label=LABELS.get(name,name) if lang=='zh' else tr(lang,name)
        return dict(name=label,autoName=name,members=keys)
    def pack(keys):
        out=[]
        while len(keys)>1:
            limit=per*15 if compact else per
            n=limit-1 if len(keys)==limit+1 else limit
            out.append(folder(cat(keys[0]),keys[:n]))
            keys=keys[n:]
        return out+keys
    marked_rows=[]
    forced=[]
    blocks=[]
    plain=[]
    def append_locks():
        while len(pages) in frozen:
            entry=frozen[len(pages)]
            pages.append(entry['row'])
            names.append(entry.get('name',''))
    def screen(name,entries,rows=None):
        append_locks()
        i=len(pages)
        old=base[i] if i<len(base) else []
        slots=[k if k in fixed else None for k in old]
        grid=slot_map(geometry_state,i)
        if landscape:grid=landscape_slots(geometry_state,i,grid)
        room=len(grid)
        slots+=[None]*(room-len(slots))
        if room<len(slots):raise ValueError('此屏含未知尺寸的组件，请尝试保留首屏')
        # Only anchor groups on actual contiguous cells in a single grid row.
        starts=[j for j,(x,y,_,_) in enumerate(grid) if x==0 and
                grid[j:j+width]==[(c,y,1,1) for c in range(width)]]
        if rows is not None and taken:
            reserve_four=bool(pad and not landscape and columns==5 and
                len(grid)==cells and any(n not in frozen and
                max((x+w for x,y,w,h in slot_map(geometry_state,n)),default=0)==4
                for n in range(i+1,len(base))))
            place_blocks(grid,slots,blocks,entries,not pad,reserve_four,columns)
        elif rows is not None:
            used_categories=set()
            for j in starts:
                if any(slots[j:j+width]):continue
                index=next((n for n,(group,_) in enumerate(marked_rows) if group not in used_categories),None)
                if index is None and not rows:break
                if None in slots[:j]:
                    # Fill gaps around components before placing the next group.
                    for gap in range(j):
                        if slots[gap] is not None:continue
                        if entries:
                            slots[gap]=entries.pop(0)
                        else:
                            spare=next((x for x in slots[:gap] if isinstance(x,dict) and not x.get('folderRule') and len(x.get('members',[]))>2),None)
                            if not spare:break
                            slots[gap]=spare['members'].pop()
                    if None in slots[:j]:break
                if index is None:
                    if rows:slots[j:j+width]=rows.pop(0)
                    continue
                group,line=marked_rows.pop(index)
                used_categories.add(group)
                # A small category may have no folder. Use a spare entry on
                # the left, never duplicate an icon or invent a placeholder.
                if line[0] is None:
                    if not entries and rows:entries.extend(rows.pop())
                    if entries:line[0]=entries.pop(0)
                    else:line=line[1:]
                # Complete sparse rows immediately so later rows stay aligned.
                if len(line)<width and not entries and rows:entries.extend(rows.pop())
                while len(line)<width and entries:
                    pos=next((n for n,x in enumerate(entries) if isinstance(x,str)),0)
                    line.append(entries.pop(pos))
                if len(line)<width and any(c not in used_categories for c,_ in marked_rows):
                    # When two short categories would otherwise force an extra
                    # page, expose spare apps from their folders as fillers.
                    anchors=[line]+[r for c,r in marked_rows if c not in used_categories]
                    for other in anchors:
                        if len(line)==width:break
                        if not isinstance(other[0],dict):continue
                        members=other[0]['members']
                        while len(line)<width and len(members)>1:line.append(members.pop())
                        if len(members)==1:other[0]=members[0]
                # Fill from the left, leaving the easiest-to-reach end for stars.
                # Stable partition preserves the selected order among favorites.
                line.sort(key=lambda k:isinstance(k,str) and k in fav)
                slots[j:j+len(line)]=line
                if len(line)<width:break
        for j,k in enumerate(slots):
            if k is None and entries:slots[j]=entries.pop(0)
        while slots and slots[-1] is None:slots.pop()
        if None in slots:raise ValueError('应用不足以保留组件位置，请增加常用数量或改用保留首屏')
        if rows is not None and use_rows and not taken:
            for j in starts:
                if j+width>len(slots):break
                head=slots[j]
                if isinstance(head,dict) and not head.get('folderRule') and all(isinstance(x,str) and x in pool for x in slots[j+1:j+width]):
                    if all(cat(x)==cat(head['members'][0]) for x in slots[j+1:j+width]):
                        head['directCount']=right
        if slots:pages.append(slots);names.append(name)

    scenes=[]
    claimed=set()
    for scene in opts['scenes']:
        keys=[k for k in scene['keys'] if k in pool and k not in claimed]
        claimed.update(keys)
        if keys:scenes.append((scene['name'],sorted(keys,key=score,reverse=True)))
    # A saved pin is dormant while the original home is kept or locked.
    # Such icons on other screens must remain in the normal sorting pool.
    pins=[] if keep or 1 in frozen else [k for k in opts['pins'] if k in pool and k not in claimed]
    available=[k for k in pool if k not in claimed and k not in pins]
    order=opts.get('favoriteOrder','high')
    stars=sort_favorites([k for k in available if k in fav],desc,cat,freq,order)
    remaining=sorted((k for k in available if k not in fav),key=score,reverse=True)
    use_rows=opts.get('packing','rows')=='rows'
    paired=packing in ('pairs','mixed')
    # Reserve exact members before automatic home filling or category grouping.
    # Explicit pins, dedicated pages, excluded apps and locks take precedence.
    taken=set()
    if use_rows or paired:
        eligible=set(available)
        for rule in opts.get('folderRules',[]):
            keys=[k for k in rule.get('keys',[]) if k in eligible and k not in taken]
            if not 2<=len(keys)<=per*15 or len(set(keys))!=len(keys):continue
            label=rule.get('name')
            if not isinstance(label,str) or not 1<=len(label.strip())<=32:continue
            layout_name=rule.get('layout')
            sizes={'row':right,'row1':1,'row2':2,'row3':3,'plain':0}
            if pad:sizes.update(row4=4,row5=5)
            if layout_name not in sizes:continue
            # Remember the requested width across rotations. Temporarily tuck
            # excess shortcuts inside if this orientation has fewer columns.
            direct_n=min(sizes[layout_name],columns-1,len(keys)-2)
            head=dict(name=label,folderRule=layout_name)
            if direct_n>0:
                chosen=sort_favorites([k for k in keys if k in fav],desc,cat,freq,order)
                chosen.extend(sorted((k for k in keys if k not in fav),key=score,reverse=True))
                bound=[k for k in rule.get('direct',[]) if k in keys]
                visible=list(dict.fromkeys(bound+chosen))[:direct_n]
                head.update(members=[k for k in keys if k not in visible],directCount=direct_n)
                forced.append([head,*visible])
            else:
                head.update(members=keys,folderRule='plain')
                plain.append(head)
            taken.update(keys)
        stars=[k for k in stars if k not in taken]
        remaining=[k for k in remaining if k not in taken]
    system=set()
    if not keep and 1 not in frozen:
        capacity=len(slot_map(geometry_state,1))-sum(k in fixed for k in base[1])
        if len(pins)>capacity:raise ValueError(f'首屏最多可指定 {capacity} 个应用')
        # System folders use the same effective category as the inspector.
        # Reserve these before paired rows, never borrow from another category.
        top=[]
        last=max((j for j,k in enumerate(base[1]) if k in fixed),default=-1)
        needed=sum(k not in fixed for k in base[1][:last+1])
        savings=max(0,len(remaining)+len(pins)-needed)
        limit=min(opts['folders'],capacity-len(pins))
        protected=set(opts['fav']) if priority=='color' else set()
        candidates=[]
        for name in SYSTEM_CATEGORIES:
            keys=[k for k in remaining if k not in protected and detail(k)==name]
            keys.sort(key=lambda k:(desc[k].get('source')!='手动指定',freq.get(k,0)))
            if len(keys)>=2:candidates.append((name,keys))
        candidates=candidates[:min(limit,savings)]
        for index,(name,keys) in enumerate(candidates):
            # Leave enough entries to reach a trailing widget on a sparse page.
            budget=savings-(len(candidates)-index-1)
            members=keys[:min(per*15,budget+1)]
            top.append(folder(name,members))
            system.update(members)
            savings-=len(members)-1
    by_color=priority=='color' and packing=='colors'
    if priority=='color' and packing in ('none','colors'):
        color_items=color_folders([k for k in available if k not in system],details,folder,cycle,set(opts['fav']) if by_color else set())
        remaining=[] if by_color else [
            key for item in color_items
            for key in (item['members'] if isinstance(item,dict) else [item])
        ]
    if 1 in frozen:
        append_locks()
    elif keep:
        pages.append(base[1]);names.append('原首屏')
    elif by_color:
        need=max(0,needed-len(top))
        while len(color_items)+len(pins)<need:
            idx=next((i for i,x in enumerate(color_items) if isinstance(x,dict)),None)
            if idx is None:break
            color_items[idx:idx+1]=color_items[idx]['members']
        n=max(0,min(capacity-len(top),max(opts['count'],need))-len(pins))
        home=top+color_items[:n]+pins
        del color_items[:n]
        screen('色彩渐变',home)
    else:
        # Fill the home screen from other categories first so the matching
        # folder still has children when a marked app heads a category row.
        reserve=set()
        if use_rows:
            for name,nstars in Counter(cat(k) for k in stars).items():
                peers=[k for k in remaining if cat(k)==name]
                reserve.update(peers[-2:] if compact else peers[-2*((nstars+right-1)//right):])
        if paired:
            # Keep enough peers for a real folder after filling the home screen.
            marked=Counter(cat(k) for k in stars)
            peers=defaultdict(list)
            for k in remaining:peers[cat(k)].append(k)
            for name,keys in peers.items():
                total=len(keys)+marked[name]
                if total<3:continue
                size=width+1 if packing=='mixed' and marked[name]>=right and total>=width+1 else min(total,width-1)
                need=max(0,size-marked[name])
                if need:reserve.update(keys[-need:])
        n=len(top)
        remaining=[k for k in remaining if k not in system]
        count=min(capacity-n,max(len(pins),opts['count']))
        if len(base)>1:
            # Refill slots preceding a pinned widget even with a low home target.
            last=max((i for i,k in enumerate(base[1]) if k in fixed),default=-1)
            count=max(count,sum(k not in fixed for k in base[1][:last])-n if last>=0 else 0)
        auto=sorted(remaining,key=lambda k:k in reserve)[:count-len(pins)]
        remaining=[k for k in remaining if k not in auto]
        if not (top or auto or pins or capacity<cells or stars or taken):raise ValueError('请至少留一个应用在首屏')
        home=top+(auto if priority=='color' else list(reversed(auto)))+pins
        screen('随手常用',home)
    groups=defaultdict(list)
    for k in remaining:groups[cat(k)].append(k)
    if use_rows and not compact:
        marked_rows=favorite_rows(stars,groups,cat,folder,right,per)
    direct=[] if use_rows or paired else stars
    rows=[]; loose=[]; storage=[]
    if use_rows and compact:
        # Give a category one anchor. Extra starred apps stay visible on the
        # same screen. Short tails from different groups can share a row.
        marked=defaultdict(list)
        for k in stars:marked[cat(k)].append(k)
        for name,keys in marked.items():
            peers=groups.pop(name,[])
            if packing=='dense' and len(keys)<right:
                # Avoid opening a whole extra screen just to fill the right
                # side of a row with unmarked apps.
                direct.extend(pack(peers)+keys)
                continue
            if len(keys)+len(peers)>=width+1 and len(peers)>=2:
                take=max(0,right-len(keys))
                visible=keys[:right]+peers[:take]
                stash=pack(peers[take:])
                rows.append([stash[0],*visible])
                storage.extend(stash[1:])
                direct.extend(keys[right:])
            else:
                direct.extend(keys+peers)
    ordered=list(groups.items())
    if priority=='category':ordered.sort(key=lambda pair:pair[0])
    row_limit={'rows':len(ordered),'four':4,'three':3,'two':2,'one':1}.get(packing,0)
    if paired:
        rows,loose=paired_rows(stars,remaining,cat,folder,packing,priority,compact,width,per*15)
        ordered=[]
    for name,keys in ordered:
        if packing=='none' or (name=='其他' and packing!='dense' and not compact):loose.extend(keys)
        elif len(rows)<row_limit and len(keys)>=width+1:
            n=min(len(keys),per*15+right if compact else per+right)
            if len(keys)==n+1:n-=1
            rows.append([folder(name,keys[right:n])]+keys[:right])
            storage.extend(pack(keys[n:]))
        elif len(keys)>1:storage.extend(pack(keys))
        else:loose.extend(keys)
    if packing=='none' and priority!='category':loose=remaining
    folders=[x for x in storage if isinstance(x,dict)]
    singles=[x for x in storage if isinstance(x,str)]+loose
    fill=min(len(singles),(-len(folders))%columns) if direct else 0
    rest=direct+folders+singles if compact and use_rows else folders+singles[:fill]+direct+singles[fill:]
    if by_color:rest=color_items
    if taken:
        blocks,rest=flex_groups(forced,rows,marked_rows,rest)
        # Use loose apps first, then ordinary folders. No synthetic placeholders.
        rest.sort(key=lambda k:isinstance(k,dict))
        rest.extend(plain)
        rows=[];marked_rows=[]
    lastfixed=max((i for i,row in enumerate(base) if i not in frozen and any(k in fixed for k in row)),default=0)
    # A trailing widget requires its own ordinal, not full earlier pages.
    # Set aside fillers for later pages before consuming complete groups.
    deferred={}
    if (landscape or taken) and (paired or use_rows) and lastfixed>len(pages):
        for i in range(lastfixed,len(pages)-1,-1):
            if i in frozen:continue
            last=max((j for j,k in enumerate(base[i]) if k in fixed),default=-1)
            need=sum(k not in fixed for k in base[i][:last+1])
            empty=last<0
            if empty and (rows or i==len(pages) and (marked_rows or blocks)):
                # On an otherwise empty screen a complete group can stand alone.
                if i>len(pages) and not rest:
                    deferred[i]=([], [rows.pop()])
                elif i>len(pages):
                    deferred[i]=([rest.pop()], [])
                continue
            if empty:need=1
            while len(rest)<need:
                spare=next((v for v in rest if isinstance(v,dict) and not v.get('folderRule') and len(v['members'])>2),None)
                if spare:
                    rest.append(spare['members'].pop())
                elif rows:
                    for item in rows.pop():
                        rest.extend(item['members'] if isinstance(item,dict) else [item])
                else:
                    group=next((v for v in rest if isinstance(v,dict) and not v.get('folderRule')),None)
                    if not group:break
                    rest.remove(group)
                    rest.extend(group['members'])
            if need and i>len(pages):
                deferred[i]=(rest[-need:],[])
                del rest[-need:]
    else:
        # Reserve enough cells before anchored records, even when folders are dense.
        required=0
        for i in range(len(pages),lastfixed+1):
            if i in frozen:continue
            last=max((j for j,k in enumerate(base[i]) if k in fixed),default=-1)
            if i==lastfixed:required+=sum(k not in fixed for k in base[i][:last+1])
            else:required+=len(slot_map(geometry_state,i))-sum(k in fixed for k in base[i])
        reserved=sum(sum(x is not None for x in line) for _,line in marked_rows)
        while reserved+len(rest)+width*len(rows)<required:
            group=next((x for x in rest if isinstance(x,dict) and not x.get('folderRule')),None)
            if group:
                if by_color:
                    idx=rest.index(group)
                    rest[idx:idx+1]=group['members']
                else:
                    rest.remove(group)
                    rest.extend(group['members'])
            elif rows:
                line=rows.pop()
                for entry in line:
                    if isinstance(entry,dict):rest.extend(entry['members'])
                    else:rest.append(entry)
            else:break
    # Use spare home slots only when a screen target calls for it.
    dedicated=sum((len(keys)+cells-1)//cells for _,keys in scenes)
    target=opts.get('target',0)
    if target and not taken and 1 not in frozen and not paired and not keep and len(pages)>1 and not marked_rows and lastfixed<=1 and target<=1+dedicated:
        extra=capacity-len(pages[1])+sum(1 for k in pages[1] if isinstance(k,str) and k in fixed)
        if extra and width*len(rows)+len(rest)<=extra:
            rest=[x for row in rows for x in row]+rest
            rows=[]
            pages[1].extend(rest[:extra])
            del rest[:extra]
    while blocks or marked_rows or rows or rest or len(pages)<=lastfixed:
        append_locks()
        if len(pages) in deferred:
            fillers,lines=deferred.pop(len(pages))
            rest.extend(fillers)
            rows.extend(lines)
        before=len(pages)
        label='分类直达' if blocks or rows or marked_rows else ('分类收纳' if packing!='none' else {'color':'色彩渐变','frequent':'常用优先','category':'分区整理'}[priority])
        screen('色彩渐变' if by_color else label,rest,rows)
        if len(pages)==before:raise ValueError('无法保留原组件所在屏，请减少专页应用')
    for name,keys in scenes:
        while keys:screen(name,keys)
    # A late lock can leave gaps after compaction. Split unlocked pages
    # without shifting fixed widgets, and never invent empty iOS pages.
    while frozen and len(pages)<=max(frozen):
        append_locks()
        if len(pages)>max(frozen):break
        for i in range(len(pages)-1,0,-1):
            if i in frozen or keep and i==1 or len(pages[i])<2:continue
            tail=pages[i][-1]
            if isinstance(tail,str) and tail in fixed:continue
            if any(isinstance(x,dict) and x.get('directCount')
                   and j+x['directCount']>=len(pages[i])-1 for j,x in enumerate(pages[i])):continue
            pages.append([pages[i].pop()])
            names.append(names[i])
            break
        else:raise ValueError('没有足够的图标保留锁定页码，请先解锁')
    request=dict(style='scenes',keep=keep,pages=pages,hidden=hidden)
    materialize_scene(state,{**opts,**request},extras,opts.get('_saved'))
    counts=Counter(cat(k) for k in stars)
    return dict(pages=pages,names=names,keep=keep,packing=packing,anchor=max(lastfixed,max(frozen,default=0)),dedicated=dedicated,
                overflow=use_rows and not compact and any(n>right for n in counts.values()))
