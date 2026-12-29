"""Offline tests for local store plists and the per-app Apple lookup."""
import json
import plistlib
import unittest
from unittest.mock import MagicMock, Mock, patch

import classify


def response(body):
    result = MagicMock()
    raw = body if isinstance(body, bytes) else json.dumps(body).encode()
    result.__enter__.return_value.read.return_value = raw
    return result


class Metadata(unittest.TestCase):
    bid = 'org.example.fixture'

    def test_genre_table_and_health(self):
        self.assertEqual(set(classify.GENRES), set(range(6000, 6028)) - {6019})
        for genre, category in [(6022, '购物'), (6025, '社交'), (6013, '医疗健康')]:
            entry = classify.decide('Example', self.bid, store={'genre': genre})
            self.assertEqual(entry['cat'], category)
        for bundle in ('com.apple.Health', 'com.apple.Fitness', 'com.apple.Mind'):
            self.assertEqual(classify.decide('Example', bundle)['cat'], '系统生活')
        self.assertEqual(classify.decide('Weather', 'com.apple.weather')['cat'], '系统生活')

    def test_numbers_are_independent(self):
        for invalid in [None, False, True, 0, -42, 6013.9, '6013.0', '5' * 5000, {}, []]:
            with self.subTest(invalid=type(invalid)):
                first = classify.parse_store(dict(genreId='6013', itemId=invalid), self.bid)
                self.assertEqual((first['genre'], first['item']), (6013, 0))
                second = classify.parse_store(dict(genreId=invalid, itemId='42'), self.bid)
                self.assertEqual((second['genre'], second['item']), (0, 42))

    def test_fallback_and_bundle_validation(self):
        store = dict(softwareVersionBundleId=self.bid, genreId='bad', genreIds=['36', 'bad', '6014', '6017'],
                     itemId='42', itemName='Test', description='Data', private='ignore')
        result = classify.parse_store(plistlib.dumps(store), self.bid)
        self.assertEqual(result, dict(genre=6014, item=42, title='Test', description='Data'))
        self.assertEqual(classify.parse_store(dict(store, genreId='6025'), self.bid)['genre'], 6025)
        self.assertEqual(classify.parse_store(dict(store, primaryGenreId='6022'), self.bid)['genre'], 6022)
        self.assertFalse(classify.parse_store(dict(store, bundleId='other'), self.bid))
        self.assertFalse(classify.parse_store(dict(store, softwareVersionBundleId='other'), self.bid))
        self.assertFalse(classify.parse_store(b'<?xml version="1.0"?><plist>', self.bid))

    def test_boilerplate_and_sharing_do_not_override_genre(self):
        for text in ('Protect your privacy', '隐私政策 Privacy policy', '分享至 Instagram 和 Facebook',
                     'Follow us at https://example.org/vpn/wireguard'):
            result = classify.decide('Example', self.bid, store=dict(genre=6007, description=text))
            self.assertEqual(result['cat'], '办公')
        for title, cat in [('Privacy Manager', '安全隐私'), ('Telegram', '海外社交')]:
            self.assertEqual(classify.decide('Example', self.bid, store=dict(genre=6007, title=title))['cat'], cat)
        entry = classify.decide('Example', self.bid, store=dict(genre=6007, description='knowledge base to take notes'))
        self.assertEqual(entry['cat'], '知识管理')

    @patch('classify.urllib.request.urlopen')
    def test_fallback_and_per_request_callback(self, urlopen):
        valid = dict(trackId=42, bundleId=self.bid, primaryGenreId='bad', genreIds=['36', '6026'],
                     trackName='Demo', description='demo', private='ignored')
        for failure in (TimeoutError(), response(b'not json'), response({'results': None}), response({'results': []})):
            events = []
            replies = iter((failure, response({'results': [None, valid]})))

            def request(url, **kwargs):
                events.append(url)
                reply = next(replies)
                if isinstance(reply, Exception):
                    raise reply
                return reply

            urlopen.side_effect = request
            result = classify.lookup_description(self.bid, 42, before_request=lambda: events.append('limit'))
            self.assertEqual(events, ['limit', 'https://itunes.apple.com/lookup?id=42&country=cn',
                                      'limit', 'https://itunes.apple.com/lookup?id=42&country=us'])
            self.assertEqual(result, dict(item=42, genre=6026, title='Demo', description='demo'))

    @patch('classify.urllib.request.urlopen')
    def test_only_explicit_exact_pair_is_accepted(self, urlopen):
        invalid = [dict(trackId=42), dict(bundleId=self.bid), dict(trackId=42, bundleId='other'),
                   dict(trackId=43, bundleId=self.bid), dict(trackId=42.0, bundleId=self.bid),
                   dict(trackId=42, bundleId=self.bid, softwareVersionBundleId='other')]
        urlopen.return_value = response({'results': invalid})
        with self.assertRaises(ValueError):
            classify.lookup_description(self.bid, 42)
        self.assertEqual(urlopen.call_count, 2)

    @patch('classify.urllib.request.urlopen')
    def test_invalid_number_or_cancelled_callback_makes_no_request(self, urlopen):
        callback = Mock(side_effect=TimeoutError())
        with self.assertRaises(ValueError):
            classify.lookup_description(self.bid, '42&test=bad', before_request=callback)
        callback.assert_not_called()
        with self.assertRaises(TimeoutError):
            classify.lookup_description(self.bid, 42, before_request=callback)
        callback.assert_called_once_with()
        urlopen.assert_not_called()
