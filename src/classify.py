"""Local classification. No account fields or device identifiers in the UI."""
import hashlib
import i18n
import json
import plistlib
import re
import sqlite3
import unicodedata
import urllib.request
import ssl
import certifi
from contextlib import closing
from collections import Counter
from http.client import HTTPException
from xml.parsers.expat import ExpatError
from core import RULES, SYSTEM_APPS, SYSTEM_CATEGORIES

# Exact public identifiers take precedence over localized names and store genres.
CATALOG = {
 '工具':'com.apple.Preferences com.apple.calculator com.apple.mobiletimer com.apple.compass com.apple.measure com.apple.Magnifier com.apple.shortcuts com.apple.AppStore com.apple.Bridge com.apple.findmy com.apple.Preview com.apple.tips',
 '生活':'com.apple.weather',
 '智能生活':'com.apple.Home com.xiaomi.mihome',
 '办公':'com.apple.mobilecal com.apple.mobilemail com.apple.reminders com.apple.DocumentsApp com.apple.VoiceMemos com.apple.freeform com.apple.Pages com.apple.Keynote com.apple.Numbers com.microsoft.Office.Word com.microsoft.Office.Excel com.microsoft.Office.Outlook com.google.Gmail',
 '知识管理':'com.apple.mobilenotes com.apple.journal com.wiki.recall io.readwise com.mymind.mymind notion.id com.biji.getNotes com.microsoft.onenote',
 '财务':'com.apple.Passbook com.alipay.iphoneclient com.yourcompany.PPClient',
 '金融交易':'com.apple.stocks com.robinhood.release.Robinhood',
 '摄影':'com.apple.camera com.apple.mobileslideshow com.lemon.lvoverseas com.adobe.lrmobile com.xt.retouch',
 '社交':'com.apple.facetime com.apple.mobilephone com.apple.MobileSMS com.apple.MobileAddressBook com.tencent.xin com.tencent.mqq com.xingin.discover',
 '海外社交':'com.burbn.instagram com.facebook.Facebook com.atebits.Tweetie2 com.reddit.Reddit com.linkedin.LinkedIn net.whatsapp.WhatsApp ph.telegra.Telegraph com.toyopagroup.picaboo pinterest com.facebook.Messenger com.hammerandchisel.discord',
 'AI 助手':'com.openai.chat com.anthropic.claude ai.x.GrokApp com.bot.doubao com.facebook.hatch com.mem-labs.mem com.google.Gemini ai.perplexity.app',
 '浏览网盘':'com.apple.mobilesafari com.google.GoogleMobile com.google.chrome com.tencent.mttlite com.getdropbox.Dropbox com.microsoft.skydrive org.mozilla.ios.Firefox',
 '影音':'com.apple.tv com.apple.podcasts com.apple.Music com.apple.MobileStore com.google.ios.youtube com.netflix.Netflix com.spotify.client com.ss.iphone.ugc.Aweme tv.danmaku.bilianime com.zhiliaoapp.musically',
 '阅读':'com.apple.iBooks com.apple.news com.amazon.Lassen com.tencent.weread',
 '开发':'com.apple.TestFlight com.apple.WWDC com.apple.AppStoreConnect com.github.stormbreaker.prod com.apple.Playgrounds',
 '游戏':'com.apple.games com.roblox.robloxmobile com.mojang.minecraftpe',
 '网络工具':'net.openvpn.connect.app com.nssurge.inc.surge-ios com.liguangming.Shadowrocket com.wireguard.ios',
 '安全隐私':'com.apple.Passwords com.readid.ReadIDReady com.1password.1password com.google.Authenticator',
 '出行':'com.apple.Maps com.google.Maps com.autonavi.amap com.ubercab.UberClient',
 '学习翻译':'com.apple.Translate com.google.Translate com.duolingo.DuolingoMobile',
 '购物':'com.taobao.taobao com.360buy.jdmobile com.xunmeng.pinduoduo',
 '跨境电商':'com.alibaba.iAliexpress com.amazon.Amazon com.ebay.iphone ru.ozon.appstore',
 '医疗健康':'com.apple.Health com.apple.Fitness com.apple.Mind',
}
EXACT={bid.casefold():cat for cat,ids in CATALOG.items() for bid in ids.split()}
GENRES={6000:'办公',6001:'生活',6002:'工具',6003:'出行',6004:'生活',6005:'社交',
        6006:'学习翻译',6007:'办公',6008:'摄影',6009:'阅读',6010:'出行',6011:'影音',
        6012:'生活',6013:'医疗健康',6014:'游戏',6015:'财务',6016:'影音',6017:'学习翻译',
        6018:'阅读',6020:'医疗健康',6021:'阅读',6022:'购物',6023:'生活',6024:'购物',
        6025:'社交',6026:'开发',6027:'摄影'}
ALIASES={'银行金融':'财务','实用工具':'工具','学习翻译':'学习翻译','电脑协同':'办公','办公协同':'办公',
         '出行必备':'出行','影音视听':'影音','阅读地带':'阅读','外卖购物':'购物','社交通讯':'社交',
         '照片视频':'摄影','交易软件':'金融交易','finance':'财务','games':'游戏','action games':'游戏',
         'social networking':'社交','ai':'AI 助手','人工智能':'AI 助手','music':'影音',
         'productivity':'办公','utilities':'工具','education':'学习翻译','business':'办公'}
# Purpose phrases. Several independent terms can outweigh a broad store genre.
INTENTS={
 'AI 助手':'ai assistant|ai agent|ai chatbot|large language model|ai 助手|智能对话|人工智能助手|大语言模型|豆包|chatgpt|claude|grok|gemini|deepseek',
 '知识管理':'knowledge base|save highlights|take notes|note taking|summarize|bookmarks|知识库|读书笔记|收藏夹|笔记|知识管理',
 '海外社交':'instagram|whatsapp|snapchat|telegram|reddit|facebook|linkedin',
 '社交':'dating|chat|messenger|phone calls|social network|community|交友|聊天|社区|社交',
 '开发':'developer tools|testflight|source code|debugger|unit test|fixture source|切网测试|开发者|调试|编程|lan test',
 '安全隐私':'privacy|passwords|password manager|authenticator|identity verification|密码管理|身份验证|隐私',
 '网络工具':'vpn|proxy server|wireguard|openvpn|网络代理|网络调试',
 '跨境电商':'跨境|卖家中心|aliexpress|seller central|ozon|海外仓|amazon seller',
 '金融交易':'stock trading|crypto exchange|期货|行情|交易所|证券|买卖股票',
 '智能生活':'smart home|智能家居|智能门锁|摄像头|米家',
 '政务服务':'政务|公安|交管|税务|社保|公积金|市民服务|一网通办',
 '学习翻译':'language learning|learn languages|translation|翻译|学英语|口语练习',
 '出行':'book flights|ride hailing|taxi|酒店|机票|打车|公交|导航',
 '摄影':'photo editor|video editor|video editing|修图|剪辑|相机|拍照',
 '影音':'short drama|stream drama|short video|stream movies|短剧|追剧|听音乐',
 '医疗健康':'hospital|挂号|医院|医疗|问诊|医保',
 '浏览网盘':'web browser|cloud storage|search engine|浏览器|网盘',
}
# Store descriptions routinely include privacy boilerplate and social sharing links.
TITLE_ONLY={'privacy','隐私',*INTENTS['海外社交'].split('|')}
CATEGORIES=list(dict.fromkeys([*(k for k in RULES if k!='其他'),*CATALOG,*INTENTS,*SYSTEM_CATEGORIES,'其他']))

def norm(text):
    text=unicodedata.normalize('NFKC',str(text)).casefold()
    return ' '.join(''.join(c for c in text if unicodedata.category(c)!='Cf').split())

LOCALIZED_CATEGORIES={norm(i18n.tr(lang,c)):c for c in CATEGORIES if c!='其他' for lang in i18n.LANGS}

def intent(name,title,description,bid):
    scores=Counter()
    description=re.sub(r'(?:https?://|www\.)\S+', ' ', norm(description[:1800]))
    fields=[(norm(name),4),(norm(title),3),(description,1)]
    for cat,words in INTENTS.items():
        for phrase in words.split('|'):
            pattern=r'(?<![a-z0-9])'+re.escape(phrase)+r'(?![a-z0-9])'
            for text,weight in fields:
                if weight==1 and phrase in TITLE_ONLY:continue
                if (re.search(pattern,text) if phrase.isascii() else phrase in text):
                    scores[cat]+=weight
                    break
    if re.search(r'(?:probe|uitests|fixture source)$',norm(name)):
        return '开发'
    top=scores.most_common(2)
    if top and top[0][1]>=2 and (len(top)==1 or top[0][1]>top[1][1]):return top[0][0]

def custom_category(value):
    if not isinstance(value,str) or not value.startswith('custom:'):return False
    label=value[7:]
    return 0<len(label)<=8 and label.strip()==label and all(ord(c)>=32 for c in label)

def valid_category(value):
    return value in CATEGORIES or custom_category(value)

def decide(name,bid,folder='',store=None,manual=None):
    import scenes
    store=store or {}
    def result(cat,source,review=False):
        return dict(cat=cat,sceneCat=cat,source=source,review=review)
    if valid_category(manual):return result(manual,'手动指定')
    if bid.casefold() in SYSTEM_APPS:return result(SYSTEM_APPS[bid.casefold()],'应用标识')
    if bid.casefold() in EXACT:return result(EXACT[bid.casefold()],'应用标识')
    if bid.casefold().endswith('.xctrunner'):return result('开发','应用标识')
    official=GENRES.get(store.get('genre'))
    parent=ALIASES.get(norm(folder)) or LOCALIZED_CATEGORIES.get(norm(folder))
    purpose=intent(name,store.get('title',''),store.get('description',''),bid)
    if purpose and (not official or official in ('生活','办公','工具','学习翻译') or purpose==official):
        return result(purpose,'商店用途' if official else '用途推断',not official)
    if official:return result(official,'商店分类')
    if parent:return result(parent,'原文件夹',True)
    inferred=scenes.metadata(norm(name),bid)['sceneCat']
    if inferred!='其他':return result(inferred,'名称推断',True)
    return result('其他','未识别')

def _number(value):
    if isinstance(value,str):
        value=value.strip()
        if not re.fullmatch(r'[0-9]{1,19}',value):return 0
        value=int(value)
    return value if type(value) is int and 0<value<2**63 else 0

def _genre(record):
    for key in ('primaryGenreId','genreId','genre'):
        genre=_number(record.get(key))
        if genre in GENRES:return genre
    others=record.get('genreIds')
    if isinstance(others,(list,tuple)):
        for value in others:
            genre=_number(value)
            if genre in GENRES:return genre
    return 0

def _metadata(record,bid,*,expected_item=None):
    if not isinstance(record,dict) or not isinstance(bid,str) or not bid:return {}
    if any(record.get(key,bid)!=bid for key in ('softwareVersionBundleId','bundleId')):return {}
    if expected_item is None:
        # The device response is already keyed by bundle ID. Its plist may omit that field.
        item=_number(record.get('itemId'))
        title=record.get('itemName')
    else:
        item=record.get('trackId')
        if record.get('bundleId')!=bid or type(item) is not int or item!=expected_item:return {}
        title=record.get('trackName')
    description=record.get('description')
    return dict(genre=_genre(record),item=item,title=title[:240].strip() if isinstance(title,str) else '',
                description=description[:1800].strip() if isinstance(description,str) else '')

def parse_store(blob,bid):
    try:
        m=plistlib.loads(blob) if isinstance(blob,bytes) else blob
    except (ValueError,TypeError,OverflowError,plistlib.InvalidFileException,ExpatError):return {}
    return _metadata(m,bid)

def lookup_description(bid,item,*,before_request=None):
    # Each request carries only one public store number. The caller handles consent.
    item=_number(item)
    if not item:raise ValueError('此应用没有商店编号')
    for region in ('cn','us'):
        url=f'https://itunes.apple.com/lookup?id={item}&country={region}'
        if before_request is not None:before_request()
        try:
            with urllib.request.urlopen(url,timeout=5,context=ssl.create_default_context(cafile=certifi.where())) as response:
                result=json.loads(response.read(2_000_000))
        except (OSError,HTTPException,ValueError):continue
        if not isinstance(result,dict) or not isinstance(result.get('results'),list):continue
        for record in result['results']:
            entry=_metadata(record,bid,expected_item=item)
            if entry:return entry
    raise ValueError('商店未返回匹配的应用，已保留本地分类')

class Preferences:
    def __init__(self,path):
        self.path=path
    def get(self,device):
        if not self.path.exists():return {}
        with closing(sqlite3.connect(self.path)) as db, db:
            return dict(db.execute('SELECT app,category FROM choices WHERE device=?',(device,)))
    def set(self,device,bid,cat):
        if cat is not None and not valid_category(cat):raise ValueError('分类无效')
        self.path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute('CREATE TABLE IF NOT EXISTS choices(device TEXT, app TEXT, category TEXT, PRIMARY KEY(device,app))')
            pair=(device,identity(bid))
            if cat is None:db.execute('DELETE FROM choices WHERE device=? AND app=?',pair)
            else:db.execute('INSERT OR REPLACE INTO choices VALUES(?,?,?)',(*pair,cat))

def identity(bid):
    return hashlib.sha256(bid.encode()).hexdigest()
