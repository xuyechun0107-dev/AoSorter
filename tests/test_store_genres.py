"""Offline Apple lookup, consent and cache regressions. No real device or network."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import unittest
from unittest.mock import patch,Mock,AsyncMock
from urllib.parse import urlparse,parse_qs

import classify,device,main,store_genres

def response(*records):
    from unittest.mock import MagicMock
    result=MagicMock()
    result.__enter__.return_value.read.return_value=json.dumps(dict(results=records)).encode()
    return result

def record(bid,genre=6014,track=42):
    return dict(bundleId=bid,trackId=track,wrapperType='software',primaryGenreId=genre)

class StoreGenres(unittest.TestCase):
    def setUp(self):
        root=TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.home=Path(root.name)
        self.enterContext(patch.object(device,'HOME',self.home/'Backups'))
        self.http=self.enterContext(patch('urllib.request.urlopen',side_effect=AssertionError('unexpected request')))

    def test_identity_and_regions(self):
        self.http.side_effect=[response(record('org.extra'),record('org.accept'),record('org.nocode',1),
                                       record('org.wrong',track=8),record('org.untrusted',track=0),None),
                               response(record('org.nocode',6001),record('org.other',6005),record('org.accept',6007))]
        store=store_genres.Store()
        store.throttle=Mock()
        matched,error=store.lookup({'org.accept':42,'org.wrong':9,'org.nocode':0,'org.untrusted':0})
        self.assertEqual(matched,{'org.accept':(6014,42),'org.nocode':(6001,42)})
        self.assertFalse(error)
        self.assertEqual(store.throttle.call_count,2)
        q=[parse_qs(urlparse(c.args[0]).query) for c in self.http.call_args_list]
        self.assertEqual([v['country'][0] for v in q],['cn','us'])
        self.assertNotIn('org.accept',q[1]['bundleId'][0])

    def test_cache_scope_expiration_and_recovery(self):
        path=self.home/'genres.sqlite3'
        cache=store_genres.Cache(path)
        self.assertEqual(cache.read('A',['org.test'],{}),{})
        self.assertFalse(path.exists())
        with patch('store_genres.time.time',return_value=100):
            self.assertTrue(cache.save('A',{'org.test':(6014,42)}))
            self.assertEqual(cache.read('B',['org.test'],{}),{})
            self.assertEqual(cache.read('A',['org.test'],{}),{'org.test':6014})
            self.assertEqual(cache.read('A',['org.test'],{'org.test':dict(item=41)}),{})
            self.assertEqual(cache.read('A',['org.test'],{'org.test':dict(item=42)}),{'org.test':6014})
        self.assertNotIn(b'org.test',path.read_bytes())
        self.assertEqual(cache.read('A',['org.test'],{}),{})
        with patch('store_genres.time.time',return_value=100):
            self.assertEqual(cache.read('A',['org.test'],{}),{})
        path.write_bytes(b'broken')
        self.assertEqual(cache.read('A',['org.test'],{}),{})
        self.assertFalse(cache.save('A',{'org.test':(6014,42)}))

    def test_limit_and_partial_network_failure(self):
        s=store_genres.Store()
        with patch('store_genres.time.monotonic',return_value=5),patch('store_genres.time.sleep') as sleep:
            s.throttle()
            s.throttle()
            self.assertAlmostEqual(sleep.call_args.args[0],3.1)
        s.throttle=Mock()
        self.http.side_effect=[response(record('org.app1')),OSError(),TimeoutError()]
        matched,error=s.lookup({f'org.app{n}':0 for n in range(21)})
        self.assertEqual(matched,{'org.app1':(6014,42)})
        self.assertTrue(error)
        self.assertEqual(s.throttle.call_count,3)
        self.assertTrue(all(len(parse_qs(urlparse(c.args[0]).query)['bundleId'][0].split(','))<=20 for c in self.http.call_args_list))

    def test_consent_scope_dedup_and_reuse(self):
        def icon(name):return dict(displayName='XYZ',bundleIdentifier='org.'+name)
        state=[[],[icon(x) for x in ('aaa','aaa','manual','bbb','ccc','case.xctrunner')]]
        api=main.API()
        self.enterContext(patch.object(device,'capture',AsyncMock(return_value=(state,'A','18','build'))))
        self.enterContext(patch.object(device,'installed',AsyncMock(return_value={'org.lib':icon('lib')})))
        metadata=self.enterContext(patch.object(device,'store_metadata',AsyncMock(return_value={'org.ccc':dict(genre=6013)})))
        data=api.load('USB')['data']
        self.assertIn('org.lib',metadata.call_args.args[2])
        token=data['token']
        self.assertTrue(api.remember(token,'1-2','办公')['ok'])
        api._confirm=Mock(side_effect=ValueError('操作已取消'))
        keys=data['pages'][1]
        self.assertFalse(api.complete_store(token,keys)['ok'])
        self.assertFalse(api.complete_store('stale',keys)['ok'])
        self.http.assert_not_called()
        api._confirm=Mock()
        api._apple.throttle=Mock()
        self.http.side_effect=[response(record('org.aaa'),record('org.bbb',6005),record('org.manual'))]
        result=api.complete_store(token,keys)['data']
        self.assertEqual(result['matched'],2)
        self.assertEqual(api._confirm.call_args.args[-1],2)
        self.assertEqual(result['kept'],0)
        self.assertEqual([result['items'][k]['cat'] for k in keys],['游戏','游戏','办公','社交','医疗健康','开发'])
        self.assertEqual(parse_qs(urlparse(self.http.call_args.args[0]).query),dict(country=['cn'],bundleId=['org.aaa,org.bbb']))
        metadata.return_value={'org.bbb':dict(genre=6013)}
        again=main.API().load('Network')['data']
        self.assertEqual(again['items']['1-0']['cat'],'游戏')
        self.assertEqual(again['items']['1-3']['cat'],'医疗健康')
        self.http.assert_called_once()

    def test_demo_excluded_and_bundle_validation(self):
        a=main.API()
        d=a.load('demo')['data']
        self.assertFalse(a.complete_store(d['token'],d['pages'][1])['ok'])
        for bid in ('','x','bad?x','org.app,org.more','org.test.xctrunner','org.a&x=q'):
            self.assertFalse(store_genres.eligible(bid))
        self.assertTrue(classify.decide('XYZ','org.ui.xctrunner')['source']=='应用标识')

    def test_keep_device_genre_if_single_reply_has_no_genre(self):
        a=main.API()
        d=a.load('demo')['data']
        bid=a._app_id(d['token'],'1-0')
        a._store[bid]=dict(genre=6013,item=4,title='Original')
        with patch.object(a,'_confirm'),patch('classify.lookup_description',return_value=dict(genre=0,item=4,title='',description='test')):
            self.assertTrue(a.supplement(d['token'],'1-0')['ok'])
        self.assertEqual(a._store[bid],dict(genre=6013,item=4,title='Original',description='test'))
