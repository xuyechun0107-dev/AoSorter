"""Opt-in App Store genre lookup. Cache only per-device digests, category and expiry."""
from contextlib import closing
from http.client import HTTPException
import json
import re
import sqlite3
import ssl
import time
from urllib.parse import urlencode
import urllib.request

import certifi
import classify


TTL=30*24*60*60

def eligible(bid):
    return (isinstance(bid,str) and len(bid)<=255 and
            bool(re.fullmatch(r'[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+',bid)) and
            not bid.lower().endswith('.xctrunner'))


def key(device,bid):
    return classify.identity(device+'\0'+bid)


class Cache:
    def __init__(self,path):
        self.path=path

    def read(self,device,bids,local):
        if not self.path.exists():return {}
        try:
            with closing(sqlite3.connect(self.path,timeout=1)) as db,db:
                db.execute('DELETE FROM genres WHERE expires<=?',(time.time(),))
                entries={a:(g,t) for a,g,t in db.execute('SELECT app,genre,track FROM genres')}
        except sqlite3.Error:
            return {}
        result={}
        for bid in bids:
            app=key(device,bid)
            genre,track=entries.get(app,(None,None))
            item=local.get(bid,{}).get('item')
            if item and track!=key(app,str(item)):continue
            if genre in classify.GENRES:result[bid]=genre
        return result

    def save(self,device,genres):
        if not genres:return True
        try:
            self.path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
            with closing(sqlite3.connect(self.path,timeout=1)) as db,db:
                db.execute('CREATE TABLE IF NOT EXISTS genres(app TEXT PRIMARY KEY,genre INTEGER,track TEXT,expires REAL)')
                now=time.time()
                db.execute('DELETE FROM genres WHERE expires<=?',(now,))
                records=[]
                for bid,(genre,track) in genres.items():
                    app=key(device,bid)
                    records.append((app,genre,key(app,str(track)),now+TTL))
                db.executemany('INSERT OR REPLACE INTO genres VALUES(?,?,?,?)',records)
            return True
        except (OSError,sqlite3.Error):
            return False


class Store:
    """The API lock serializes requests. Single-app and batch share a limiter."""
    def __init__(self):
        self.next_request=0

    def throttle(self):
        delay=self.next_request-time.monotonic()
        if delay>0:time.sleep(delay)
        self.next_request=time.monotonic()+3.1

    def lookup(self,requested):
        # No names, usage, layout, Apple account or device fields in the query.
        matched={}
        offline=False
        ctx=ssl.create_default_context(cafile=certifi.where())
        for region in ('cn','us'):
            pending=[bid for bid in requested if bid not in matched and eligible(bid)]
            while pending:
                batch=[]
                while pending and len(batch)<20 and sum(map(len,batch))+len(pending[0])<=1700:
                    batch.append(pending.pop(0))
                url='https://itunes.apple.com/lookup?'+urlencode(dict(bundleId=','.join(batch),country=region))
                self.throttle()
                try:
                    with urllib.request.urlopen(url,timeout=6,context=ctx) as response:
                        raw=json.loads(response.read(4_000_000))
                    if not isinstance(raw,dict) or not isinstance(raw.get('results'),list):
                        raise ValueError()
                except (OSError,HTTPException,ValueError):
                    offline=True
                    break
                for result in raw['results']:
                    if not isinstance(result,dict):continue
                    bid=result.get('bundleId')
                    if bid not in batch or bid in matched:continue
                    track=result.get('trackId')
                    if type(track) is not int or track<=0 or requested[bid] not in (0,track):continue
                    if result.get('wrapperType','software')!='software':continue
                    genre=classify.parse_store(result,bid).get('genre')
                    if genre in classify.GENRES:matched[bid]=(genre,track)
        return matched, offline and len(matched)<len(requested)
