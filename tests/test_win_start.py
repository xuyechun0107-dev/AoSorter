import unittest, sys
from unittest.mock import patch, Mock
if sys.platform == 'win32':
    import win_start as w


@unittest.skipUnless(sys.platform == 'win32', 'Windows')
class Startup(unittest.TestCase):
    def setUp(self):
        self.ask = self.enterContext(patch.object(w, 'retry', return_value=False))
        self.launch = self.enterContext(patch.object(w, 'launch', return_value=None))
        self.net = self.enterContext(patch.object(w.winreg, 'OpenKey'))
        self.version = self.enterContext(patch.object(w.winreg, 'QueryValueEx', return_value=(528040, 4)))
        self.runtime = self.enterContext(patch.object(w, 'runtime', return_value=True))
        self.enterContext(patch.object(sys, '_MEIPASS', 'src', create=True))
        self.spawn = self.enterContext(patch.object(w.subprocess, 'Popen'))

    def test_dotnet(self):
        self.version.return_value = (390000, 4)
        self.assertEqual(w.start(), 1)
        self.ask.assert_called_once_with(w.NET)
        self.runtime.assert_not_called()
        self.launch.assert_not_called()

    def test_access(self):
        self.net.side_effect = PermissionError()
        self.assertEqual(w.start(), 1)
        self.ask.assert_called_once_with(w.ACCESS)

    def test_runtime_retry(self):
        self.runtime.side_effect = [False, True]
        self.ask.return_value = True
        self.assertEqual(w.start(), 0)
        self.ask.assert_called_once_with(w.EDGE)
        self.launch.assert_called_once()
        self.spawn.assert_not_called()

    def test_loader_missing(self):
        self.runtime.side_effect = FileNotFoundError()
        self.assertEqual(w.start(), 1)
        self.ask.assert_called_once_with(w.PACKAGE)
        self.launch.assert_not_called()

    def test_missing_import(self):
        self.launch.side_effect = ImportError()
        self.assertEqual(w.start(), 1)
        self.ask.assert_called_once_with(w.PACKAGE)
        self.spawn.assert_not_called()

    def test_async_failure(self):
        browser, original = Mock(), Mock()
        self.launch.side_effect = lambda failures: w.on_ready(original, failures)(browser, None, Mock(IsSuccess=False))
        self.assertEqual(w.start(), 1)
        self.ask.assert_called_once_with(w.INIT)
        original.assert_not_called()
        browser.form.Close.assert_called_once()
        self.spawn.assert_not_called()

    def test_success(self):
        original, browser = Mock(), Mock()
        w.on_ready(original, [])(browser, None, Mock(IsSuccess=True))
        original.assert_called_once()
        browser.form.Close.assert_not_called()

    def test_no_legacy_renderer(self):
        self.launch.return_value = w.EDGE
        self.ask.return_value = True
        self.assertEqual(w.start(), 0)
        self.spawn.assert_called_once_with([sys.executable, *sys.argv[1:]])
