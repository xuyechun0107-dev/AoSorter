from unittest import TestCase
from core import SYSTEM_CATEGORIES, inventory, layout, materialize
from test_scenes import arrange
from test_tablet import sample, icon


class WindowsColorHome(TestCase):
    def test_system_limits_and_stars(self):
        for pad in (False, True):
            state = sample() if pad else []
            state[:] = [[icon(101)], [icon(102)], [icon(i) for i in range(15)]]
            cats = {f'2-{i}': SYSTEM_CATEGORIES[i // 4] for i in range(12)}
            # The star belongs to a system category but shares red with two regular apps.
            tones = {f'2-{i}': 40 if i in (0, 12, 13) else 700 for i in range(15)}
            original = layout(state)[1]
            for packing in ('none', 'colors'):
                for n in range(4):
                    opts = dict(priority='color', packing=packing, folders=n, count=10,
                                cats=cats, tones=tones, fav=['2-0'], firstColor='蓝色')
                    for flags in [dict(keep=True), dict(locks=[dict(index=1, row=original)]), {}]:
                        with self.subTest(pad=pad, packing=packing, n=n, flags=flags):
                            plan = arrange(state, **opts, **flags)
                            self.assertEqual(inventory(materialize(state, plan)), inventory(state))
                            home = plan['pages'][1]
                            if flags:
                                self.assertEqual(home, original)
                            groups = [x for x in home if isinstance(x, dict)
                                      and x.get('autoName') in SYSTEM_CATEGORIES]
                            self.assertEqual([g['autoName'] for g in groups],
                                             list(SYSTEM_CATEGORIES[:0 if flags else n]))
                            for g in groups:
                                self.assertTrue(all(cats[k] == g['autoName'] for k in g['members']))
                            items = [x for page in plan['pages'][1:] for x in page if x not in groups]
                            pos = items.index('2-0')
                            if packing == 'colors':
                                self.assertEqual(set(items[pos-1]['members']), {'2-12', '2-13'})
                            else:
                                self.assertLess(items.index('2-14'), pos)
                                self.assertLess(pos, items.index('2-12'))
