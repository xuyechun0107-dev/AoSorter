import sys, unittest
from unittest.mock import patch
if sys.platform=='win32':
    import apple_service as a


@unittest.skipUnless(sys.platform=='win32','Windows service')
class ServiceTests(unittest.TestCase):
    def setUp(self):
        self.state=self.enterContext(patch.object(a,'state',return_value='running'))
        self.start=self.enterContext(patch.object(a,'start'))
        self.elevate=self.enterContext(patch.object(a,'authorized',return_value='running'))
        self.open=self.enterContext(patch.object(a.webbrowser,'open'))

    def test_running(self):
        self.assertEqual(a.ensure(),'running')
        self.start.assert_not_called()
        self.elevate.assert_not_called()

    def test_stopped(self):
        self.state.side_effect=['stopped','pending','running']
        self.assertEqual(a.ensure(),'running')
        self.start.assert_called_once()
        self.elevate.assert_not_called()

    def test_disabled_requires_consent(self):
        self.state.return_value='disabled'
        for action in ('check','start','store'):
            self.assertEqual(a.ensure(action),'disabled')
        self.elevate.assert_not_called()
        self.elevate.side_effect=['stopped','running']
        self.start.side_effect=a.pywintypes.error(5,'start','denied')
        self.assertEqual(a.ensure('enable'),'running')
        self.assertEqual([x.args[0] for x in self.elevate.call_args_list],['enable','start'])

    def test_permission(self):
        self.state.return_value='stopped'
        self.start.side_effect=a.pywintypes.error(5,'start','denied')
        self.assertEqual(a.ensure(),'permission')
        self.elevate.assert_not_called()
        self.assertEqual(a.ensure('start'),'running')
        self.elevate.assert_called_once_with('start')

    def test_cancel(self):
        self.state.return_value='disabled'
        self.elevate.side_effect=a.pywintypes.error(1223,'runas','cancelled')
        self.assertEqual(a.ensure('enable'),'cancelled')
        self.start.assert_not_called()

    def test_missing(self):
        self.state.side_effect=a.pywintypes.error(1060,'query','missing')
        self.assertEqual(a.ensure(),'missing')
        self.open.assert_not_called()
        self.assertEqual(a.ensure('store'),'missing')
        self.open.assert_called_once_with(a.STORE)

    def test_not_resumed_or_stopped(self):
        self.state.return_value='paused'
        self.assertEqual(a.ensure(),'paused')
        self.start.assert_not_called()
        self.elevate.assert_not_called()

    def test_race(self):
        self.state.side_effect=['stopped','running']
        self.start.side_effect=a.pywintypes.error(1056,'start','already started')
        self.assertEqual(a.ensure(),'running')

    def test_failure(self):
        self.state.return_value='stopped'
        self.start.side_effect=a.pywintypes.error(1068,'start','dependency')
        self.assertEqual(a.ensure(),'failed')

    def test_invalid_action(self):
        self.assertEqual(a.ensure('other'),'failed')
        self.state.assert_not_called()

    def test_check_demo(self):
        import main
        with patch.object(sys,'argv',['AoSorter','--check-demo']):
            self.assertEqual(main.API.apple_service(None),'skip')
        self.state.assert_not_called()


@unittest.skipUnless(sys.platform=='win32','Windows')
class StoreTransport(unittest.TestCase):
    def setUp(self):
        self.legacy=self.enterContext(patch.object(a,'legacy_state',side_effect=a.pywintypes.error(1060,'query','missing')))
        self.query=self.enterContext(patch('pymobiledevice3.usbmux.list_devices',return_value=[]))
        self.installed=self.enterContext(patch.object(a,'store_installed',return_value=True))
        self.start=self.enterContext(patch.object(a,'start'))
        self.open=self.enterContext(patch.object(a.webbrowser,'open'))

    def test_empty_list_is_ready(self):
        self.assertEqual(a.ensure(),'running')
        self.query.assert_awaited_once_with(usbmux_address='127.0.0.1:27015')
        self.start.assert_not_called()

    def test_no_reinstall(self):
        self.query.side_effect=ConnectionRefusedError()
        self.assertEqual(a.ensure('store'),'open_devices')
        self.open.assert_not_called()
        self.query.side_effect=None
        self.assertEqual(a.ensure(),'running')

    def test_neither(self):
        self.query.side_effect=TimeoutError()
        self.installed.return_value=False
        self.assertEqual(a.ensure(),'missing')

    def test_no_legacy_restart(self):
        self.legacy.side_effect=None
        self.legacy.return_value='stopped'
        self.assertEqual(a.ensure(),'running')
        self.start.assert_not_called()
