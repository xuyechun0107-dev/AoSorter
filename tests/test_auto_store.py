"""End-to-end reads against fake phones, an offline storefront and temporary SQLite files."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import AsyncMock, call, patch

import device
import main
import store_genres


def icon(name):
    return dict(displayName='XYZ',bundleIdentifier='org.'+name)


class AutoStore(unittest.TestCase):
    def setUp(self):
        tmp=self.enterContext(TemporaryDirectory())
        self.enterContext(patch.object(device,'HOME',Path(tmp)/'Backups'))
        self.phone='A'
        self.state=[[icon('dock')],[icon('aaa')]]
        self.metadata={}
        self.enterContext(patch.object(device,'capture',AsyncMock(
            side_effect=lambda channel:(deepcopy(self.state),self.phone,'18','build'))))
        self.enterContext(patch.object(device,'installed',AsyncMock(
            return_value={'org.lib':icon('lib')})))
        self.enterContext(patch.object(device,'store_metadata',AsyncMock(
            side_effect=lambda *args:deepcopy(self.metadata))))
        self.enterContext(patch.object(device,'backups',return_value=[]))
        self.enterContext(patch('urllib.request.urlopen',side_effect=AssertionError('unexpected network')))
        self.confirm=self.enterContext(patch.object(main.API,'_confirm',return_value=None))
        self.lookup=self.enterContext(patch.object(store_genres.Store,'lookup',return_value=({},False)))
        self.api=main.API()

    def data(self,result):
        self.assertTrue(result['ok'],result.get('error'))
        return result['data']

    def test_consent_before_lookup_only_for_visible_unresolved_unique_apps(self):
        # Two instances of the same app, an inferred folder, a locally
        # classified app and two apps outside the Home Screen.
        folder=dict(listType='folder',displayName='游戏',
                    iconLists=[[icon('aaa'),icon('bbb')]])
        self.state[1].extend([folder,icon('ccc')])
        self.metadata={'org.bbb':dict(item=72),'org.ccc':dict(genre=6005)}
        self.confirm.side_effect=lambda *args,**kw:self.lookup.assert_not_called()
        self.lookup.return_value=({'org.aaa':(6014,71),'org.bbb':(6007,72)},False)
        first=self.data(self.api.load('USB',True))
        self.assertIs(first['storeAuto'],True)
        self.lookup.assert_called_once_with({'org.aaa':0,'org.bbb':72})
        self.assertEqual(first['storeReport']['matched'],2)
        for k in ('1-0','1-1:0','1-1:1'):
            self.assertEqual(first['items'][k]['source'],'商店分类')
        # Use a fresh API instance so only persistent settings and the cache survive.
        again=self.data(main.API().load('Network',True))
        self.assertIs(again['storeAuto'],True)
        self.assertIsNone(again['storeReport'])
        self.assertEqual(again['items']['1-1:1']['cat'],'办公')
        self.lookup.assert_called_once()
        self.state[1].append(icon('ddd'))
        self.lookup.return_value=({'org.ddd':(6005,73)},False)
        later=self.data(main.API().load('USB'))
        self.assertEqual(later['items']['1-3']['cat'],'社交')
        self.assertEqual(self.lookup.call_args_list[-1],call({'org.ddd':0}))
        self.confirm.assert_called_once()

    def test_manual_choices_survive_move_local_cache_and_new_lookups(self):
        self.state[1].append(icon('bbb'))
        self.lookup.return_value=({'org.aaa':(6014,1)},False)
        first=self.data(self.api.load('USB',True))
        self.data(self.api.remember(first['token'],'1-0','办公'))
        self.data(self.api.remember(first['token'],'1-1','其他'))
        self.state[1]=[icon('bbb'),icon('aaa'),icon('bbb'),icon('ccc')]
        self.lookup.return_value=({'org.ccc':(6005,3)},False)
        api=main.API()
        view=self.data(api.load('Network',True))
        self.assertEqual(self.lookup.call_args,call({'org.ccc':0}))
        for key,cat in [('1-0','其他'),('1-1','办公'),('1-2','其他')]:
            app=view['items'][key]
            self.assertEqual((app['source'],app['cat'],app['canComplete']),('手动指定',cat,False))
        self.metadata={'org.bbb':dict(genre=6013)}
        current=self.data(api.load('USB'))
        self.assertEqual(current['items']['1-0']['cat'],'其他')
        self.assertFalse(api.remember(view['token'],'1-0',None)['ok'])
        self.assertEqual(self.lookup.call_count,2)
        self.metadata={}
        self.data(api.remember(current['token'],'1-0',None))
        self.lookup.return_value=({'org.bbb':(6014,2)},False)
        restored=self.data(main.API().load('USB'))
        self.assertEqual(self.lookup.call_args,call({'org.bbb':0}))
        self.assertEqual(restored['items']['1-2']['cat'],'游戏')
        self.assertEqual(restored['items']['1-1']['cat'],'办公')
        self.confirm.assert_called_once()

    def test_decline_reenable_revoke_and_isolate_devices(self):
        self.confirm.side_effect=ValueError('操作已取消')
        declined=self.data(self.api.load('USB',True))
        self.assertIs(declined['storeAuto'],False)
        self.assertIsNone(declined['storeReport'])
        api=main.API()
        again=self.data(api.load('Network',True))
        self.confirm.assert_called_once()
        self.lookup.assert_not_called()
        self.confirm.side_effect=None
        self.data(api.set_store_auto(again['token'],True))
        self.assertEqual(self.confirm.call_count,2)
        self.lookup.assert_called_once_with({'org.aaa':0})
        self.phone='B'
        other=self.data(api.load('Network'))
        self.assertIs(other['storeAuto'],False)
        self.assertEqual(self.lookup.call_count,1)
        self.phone='A'
        resumed=self.data(api.load('USB',True))
        self.assertIs(resumed['storeAuto'],True)
        self.assertEqual(self.lookup.call_count,2)
        self.data(api.set_store_auto(resumed['token'],False))
        disabled=self.data(main.API().load('Network',True))
        self.assertIs(disabled['storeAuto'],False)
        self.assertEqual(self.confirm.call_count,2)
        self.assertEqual(self.lookup.call_count,2)

    def test_no_candidates_no_prompt_and_no_demo_access(self):
        self.state[1]=[icon('aaa.xctrunner')]
        clean=self.data(self.api.load('USB',True))
        self.assertIsNone(clean['storeReport'])
        demo=self.data(self.api.load('demo',True))
        self.assertFalse(self.api.set_store_auto(demo['token'],True)['ok'])
        self.confirm.assert_not_called()
        self.lookup.assert_not_called()
        self.state[1].append(icon('aaa'))
        self.data(self.api.load('USB',True))
        self.confirm.assert_called_once()
        self.lookup.assert_called_once_with({'org.aaa':0})

    def test_ordinary_settings_and_stale_token_do_not_authorize(self):
        token=self.data(self.api.load('USB'))['token']
        self.assertFalse(self.api.set_store_auto('stale',True)['ok'])
        self.assertFalse(self.api.set_store_auto(token,'true')['ok'])
        self.data(self.api.save_settings(token,dict(storeAuto=True,categoryMode='compact')))
        auto=self.data(main.API().load('Network'))
        self.assertIs(auto['storeAuto'],False)
        self.confirm.assert_not_called()
        self.lookup.assert_not_called()
        current=self.data(self.api.load('USB',True))
        self.assertFalse(self.api.save_settings(token,dict(categoryMode='detailed'))['ok'])
        self.data(self.api.save_settings(current['token'],dict(storeAuto=False,categoryMode='detailed')))
        restored=self.data(main.API().load('Network',True))
        self.assertEqual(restored['settings']['categoryMode'],'detailed')
        self.assertIs(restored['storeAuto'],True)
        self.confirm.assert_called_once()
        self.assertEqual(self.lookup.call_count,2)

    def test_one_time_query_is_not_consent_for_future_reads(self):
        local=self.data(self.api.load('USB'))
        self.data(self.api.complete_store(local['token'],['1-0']))
        self.state[1].append(icon('bbb'))
        later=self.data(main.API().load('Network'))
        self.assertIs(later['storeAuto'],False)
        self.assertIsNone(later['storeReport'])
        self.confirm.assert_called_once()
        self.lookup.assert_called_once_with({'org.aaa':0})

    def test_consent_storage_failure_keeps_layout_offline(self):
        for operation in ('store_auto','set_store_auto'):
            with self.subTest(operation=operation),patch.object(
                    self.api._settings,operation,side_effect=OSError()):
                local=self.data(self.api.load('USB',True))
                self.assertIs(local['storeAuto'],False)
                self.assertTrue(local['storeWarning'])
                self.assertIsNone(local['storeReport'])
                self.assertEqual(local['items']['1-0']['source'],'未识别')
                self.lookup.assert_not_called()
        self.confirm.assert_called_once()

    def test_offline_read_keeps_inference_and_retries_without_second_prompt(self):
        self.state[1]=[dict(listType='folder',displayName='游戏',
                            iconLists=[[icon('aaa'),icon('bbb')]])]
        self.lookup.side_effect=[({},True),({'org.aaa':(6005,1)},False)]
        offline=self.data(self.api.load('USB',True))
        self.assertTrue(offline['storeReport']['offline'])
        self.assertEqual(offline['storeReport']['kept'],2)
        self.assertEqual(offline['items']['1-0:0']['cat'],'游戏')
        retried=self.data(main.API().load('Network',True))
        self.assertEqual(retried['items']['1-0:0']['cat'],'社交')
        self.assertEqual(retried['items']['1-0:1']['cat'],'游戏')
        self.confirm.assert_called_once()
        self.assertEqual(self.lookup.call_count,2)
