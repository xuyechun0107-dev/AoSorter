import unittest
from main import presentation
from core import layout,materialize

class Preview(unittest.TestCase):
    def test_explicit_app_moves_intact(self):
        x=dict(iconType='app',bundleIdentifier='com.apple.calculator',iconLists=[])
        state=[[],[x,dict(bundleIdentifier='normal')]]
        d,images=presentation(state)
        self.assertEqual(d['1-0']['kind'],'app')
        self.assertEqual(images['1-0'],'com.apple.calculator')
        self.assertFalse(d['1-0']['fixed'])
        self.assertEqual(materialize(state,layout(state)),state)
        self.assertEqual(materialize(state,[[],['1-1','1-0']])[1][1],x)

    def test_folder_and_stack(self):
        children=[dict(bundleIdentifier=str(i)) for i in range(12)]
        folder=dict(listType='folder',iconLists=[children[:7],children[7:]])
        widget=dict(gridSize='small',iconType='custom',elements=[dict(containerBundleIdentifier='com.apple.Maps'),dict(containerBundleIdentifier='com.apple.weather')])
        d,images=presentation([[],[folder,widget]])
        self.assertEqual(len(d['1-0']['thumbs']),7)
        self.assertEqual(len(d['1-0']['children']),12)
        self.assertEqual(d['1-1']['children'],['地图','天气'])
        self.assertEqual(images['1-1:0'],'com.apple.Maps')
        self.assertEqual(d['1-1']['kind'],'widget')

    def test_only_special_records_are_fixed(self):
        app=dict(iconType='app',bundleIdentifier='sample',iconLists=[])
        for extra in [dict(elements=[{}]),dict(iconLists=[[{}]]),dict(gridSize='medium'),
                      dict(listType='folder'),dict(iconType='custom'),dict(bundleIdentifier='')]:
            state=[[app],[app|extra,app]]
            desc,_=presentation(state)
            self.assertFalse(desc['0-0']['fixed'])
            self.assertTrue(desc['1-0']['fixed'])
            with self.assertRaises(ValueError):materialize(state,[['0-0'],['1-1','1-0']])
