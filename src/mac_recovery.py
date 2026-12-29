"""Restore the inline WKWebView document when macOS discards its renderer."""
import time
from i18n import tr
from collections import deque


def install(window, api, render):
    import objc
    import AppKit
    from PyObjCTools import AppHelper
    from webview.platforms.cocoa import BrowserView

    failures = deque()

    def recover(view):
        host = BrowserView.instances.get(window.uid)
        if not host or host.webview != view or api._updating:
            return
        now = time.monotonic()
        while failures and now - failures[0] > 60:
            failures.popleft()
        if len(failures) >= 2:
            alert = AppKit.NSAlert.alloc().init()
            alert.setMessageText_('AoSorter')
            alert.setInformativeText_(tr(api._language, '界面进程反复退出。重新加载后请重新读取设备。'))
            alert.addButtonWithTitle_(tr(api._language, '重新加载'))
            alert.addButtonWithTitle_(tr(api._language, '取消'))
            if alert.runModal() != AppKit.NSAlertFirstButtonReturn:
                return
            failures.clear()
        failures.append(now)
        # Reloading a string-backed view by URL can leave about:blank. Rebuild
        # the document and let the normal bridge initialise the demo under lock.
        document = render(api._language).replace('<body>', '<body data-recovered="1">', 1)
        host.load_html(document, '')

    def terminated(delegate, view):
        AppHelper.callAfter(recover, view)

    objc.classAddMethods(BrowserView.BrowserDelegate, [
        objc.selector(terminated, selector=b'webViewWebContentProcessDidTerminate:',
                      signature=b'v@:@')
    ])
