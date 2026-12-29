import sys, unittest
from unittest.mock import Mock, patch
if sys.platform=='win32':
    import usb_driver as u


@unittest.skipUnless(sys.platform=='win32','Windows')
class Repair(unittest.TestCase):
    def setUp(self):
        self.api=Mock(_usb_offer=None)
        self.offer=('conflict','libusb0','552.0.0.0','B'*64)
        self.scan=self.enterContext(patch.object(u,'inspect',return_value=self.offer))
        self.connected=self.enterContext(patch.object(u,'connected',return_value=False))
        self.run_helper=self.enterContext(patch.object(u,'elevate',return_value='installed'))
        self.store=self.enterContext(patch.object(u.webbrowser,'open',return_value=True))
        self.state=self.enterContext(patch.object(u.apple_service,'state',return_value='running'))
        self.enterContext(patch.object(u.time,'sleep'))

    def call(self,a):
        return u.handle(self.api,a)['status']

    def test_no_offer(self):
        self.assertEqual(self.call('repair'),'changed')
        self.run_helper.assert_not_called()

    def test_other_states(self):
        for s in ['multiple','none','normal','unknown','missing']:
            self.scan.return_value=(s,'','','')
            self.assertEqual(self.call('check'),s)
            self.assertEqual(self.call('repair'),'changed')
        self.run_helper.assert_not_called()
        self.store.assert_not_called()

    def test_recheck_after_confirmation(self):
        self.scan.side_effect=[self.offer,self.offer,('conflict','libusb0','552.0.0.0','C'*64)]
        self.call('check')
        self.assertEqual(self.call('repair'),'changed')
        self.run_helper.assert_not_called()

    def test_cancel(self):
        self.call('check')
        self.api._confirm.side_effect=ValueError()
        self.assertEqual(self.call('repair'),'cancelled')
        self.run_helper.assert_not_called()
        self.assertEqual(self.call('repair'),'changed')

    def test_connected(self):
        self.connected.return_value=True
        self.assertEqual(self.call('check'),'normal')
        self.scan.assert_not_called()

    def test_connected_during_prompt(self):
        self.connected.side_effect=[False,False,True]
        self.call('check')
        self.assertEqual(self.call('repair'),'changed')
        self.run_helper.assert_not_called()

    def test_installed(self):
        self.connected.side_effect=[False,False,False,False,True]
        self.run_helper.return_value='restart'
        self.assertEqual(self.call('check'),'conflict')
        self.assertEqual(u.handle(self.api,'repair'),dict(status='connected',reboot=True))
        self.api._confirm.assert_called_once()
        self.run_helper.assert_called_once_with('B'*64)

    def test_uac(self):
        self.run_helper.return_value='cancelled'
        self.call('check')
        self.assertEqual(self.call('repair'),'cancelled')
        self.run_helper.assert_called_once()

    def test_store(self):
        self.scan.return_value=('missing','','','')
        self.call('check')
        self.store.assert_not_called()
        self.call('store')
        self.store.assert_called_once_with(u.apple_service.STORE)

    def test_service_down(self):
        self.state.return_value='disabled'
        self.assertEqual(self.call('check'),'unavailable')
        self.scan.assert_not_called()
        self.run_helper.assert_not_called()
