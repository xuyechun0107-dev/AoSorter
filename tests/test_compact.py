"""In-memory category and layout regressions. No device or app launch."""
from copy import deepcopy
import unittest

import classify
import scenes
from core import inventory, layout, materialize


class CompactLayout(unittest.TestCase):
    def fixture(self, categories):
        def icon(i):
            return dict(bundleIdentifier=f'org.example.test.{i}', displayName=str(i))

        apps = [icon(i) for i in range(len(categories))]
        self.state = [[icon('dock')], [icon('home'), icon('second')]]
        self.state.extend(apps[i:i+24] for i in range(0, len(apps), 24))
        self.keys = [k for page in layout(self.state)[2:] for k in page]
        self.desc = {k: dict(name=k, system=False, cat=c, sceneCat=c)
                     for k, c in zip(self.keys, categories)}

    def plan(self, mode='compact', **changes):
        opts = dict(keep=True, folders=0, count=1, pins=[], fav=[], freq={},
                    cats={}, scenes=[], packing='rows', autoCompact=True)
        if mode is not None:
            opts['categoryMode'] = mode
        before = deepcopy(self.desc)
        result = scenes.build(self.state, self.desc, opts | changes)
        self.assertEqual(self.desc, before)
        out = materialize(self.state, dict(style='scenes', **result))
        self.assertEqual(out[:2], self.state[:2])
        self.assertEqual(inventory(out), inventory(self.state))
        return result

    def test_mapping_covers_every_detailed_category(self):
        self.assertEqual(set(scenes.COMPACT), set(classify.CATEGORIES))
        self.assertEqual(len(scenes.COMPACT), 28)
        self.assertEqual(len(set(scenes.COMPACT.values())), 12)
        self.assertEqual(scenes.COMPACT['其他'], '其他')

    def test_same_category_favorites_fill_one_page_with_or_without_peers(self):
        for total in (18, 36):
            with self.subTest(total=total):
                self.fixture(['游戏'] * total)
                stars = self.keys[:18]
                result = self.plan(fav=stars)
                self.assertEqual(len(result['pages']), 3)  # Dock, protected home, favorites
                self.assertTrue(all(k in result['pages'][2] for k in stars))
                self.assertFalse(result.get('overflow'))

    def test_detailed_remains_default_after_compact_preview(self):
        self.fixture(['游戏'] * 18)
        defaults = self.plan(None, fav=self.keys)
        self.assertEqual(len(defaults['pages'][2:]), 6)
        self.plan(fav=self.keys)
        self.assertEqual(self.plan('detailed', fav=self.keys), defaults)

    def test_many_apps_need_fewer_screens(self):
        self.fixture([c for c in classify.CATEGORIES if c != '其他' for _ in range(9)])
        detailed = self.plan('detailed')
        compact = self.plan()
        self.assertLess(len(compact['pages']), len(detailed['pages']))

    def test_multi_page_folders_respect_ios_limits(self):
        self.fixture(['工具'] * 136)
        result = self.plan(packing='folders')
        out = materialize(self.state, dict(style='scenes', **result))
        folders = [item['iconLists'] for page in out[2:] for item in page
                   if item.get('listType') == 'folder']
        self.assertTrue(any(len(pages) > 1 for pages in folders))
        for pages in folders:
            self.assertLessEqual(len(pages), 15)
            self.assertTrue(all(1 <= len(page) <= 9 for page in pages))

    def test_manual_choice_merges_only_in_compact_and_keeps_dedicated_page(self):
        self.fixture(['社交'] * 4 + ['海外社交'] * 4 + ['工具', '开发'])
        manual, dedicated = self.keys[-2:]
        self.desc[manual].update(classify.decide('计算器', 'com.apple.calculator', manual='社交'))
        opts = dict(packing='folders', scenes=[dict(name='专页', keys=[dedicated])])
        compact = self.plan(**opts)
        self.assertEqual(compact['pages'][-1], [dedicated])
        self.assertEqual(compact['names'][-1], '专页')
        self.assertEqual(len(compact['pages'][2]), 1)
        self.assertCountEqual(compact['pages'][2][0]['members'], self.keys[:-1])
        detailed = self.plan('detailed', **opts)
        groups = {f['autoName']: f['members'] for f in detailed['pages'][2]}
        self.assertCountEqual(groups['社交'], self.keys[:4] + [manual])
        self.assertCountEqual(groups['海外社交'], self.keys[4:8])

    def test_paired_layouts_use_merged_category(self):
        self.fixture(['社交'] * 4 + ['海外社交'] * 4)
        for packing, direct in [('pairs', 1), ('mixed', 3)]:
            with self.subTest(packing=packing):
                result = self.plan(packing=packing, fav=self.keys[:3])
                page = result['pages'][2]
                self.assertEqual(page[0]['directCount'], direct)
                self.assertEqual(page[1:], self.keys[:direct])
                self.assertCountEqual(page[0]['members'], self.keys[direct:])
