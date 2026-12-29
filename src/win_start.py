"""Windows-only entry point. No application or device imports until preflight passes."""
import ctypes
from pathlib import Path
import runpy
import subprocess
import sys
import winreg

NET = '未检测到可用的 .NET Framework 4.6.2 或更高版本。请通过 Windows 更新安装或修复 .NET Framework 4.8。'
EDGE = ('未检测到可用的 Microsoft Edge WebView2 Runtime。请安装或修复 Evergreen x64 运行时。\n'
        'https://developer.microsoft.com/microsoft-edge/webview2/')
INIT = 'WebView2 初始化失败。请检查临时目录写入权限、可用磁盘空间及系统策略，再修复 WebView2 Runtime。'
PACKAGE = 'AoSorter 启动组件缺失或无法加载。请从官网重新安装完整的 Windows x64 版本。'
ACCESS = '无法访问启动文件。请检查安装目录读取权限和用户临时目录写入权限。'


def retry(reason):
    if '--check-demo' in sys.argv:
        return False
    return ctypes.windll.user32.MessageBoxW(
        None, reason + '\n\n处理后点击“重试”，或点击“取消”退出。',
        'AoSorter · 启动检查', 0x35) == 4


def runtime():
    dll = Path(sys._MEIPASS)/'webview/lib/runtimes/win-x64/native/WebView2Loader.dll'
    loader = ctypes.WinDLL(str(dll))
    query = loader.GetAvailableCoreWebView2BrowserVersionString
    query.argtypes = (ctypes.c_wchar_p, ctypes.POINTER(ctypes.c_void_p))
    query.restype = ctypes.c_long
    ptr = ctypes.c_void_p()
    try:
        return query(None, ctypes.byref(ptr)) == 0 and bool(ptr.value)
    finally:
        if ptr.value:
            ctypes.windll.ole32.CoTaskMemFree(ptr)


def check():
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                            r'SOFTWARE\Microsoft\NET Framework Setup\NDP\v4\Full') as key:
            if winreg.QueryValueEx(key, 'Release')[0] < 394802:
                return NET
    except PermissionError:
        return ACCESS
    except OSError:
        return NET
    try:
        if not runtime():
            return EDGE
        for name in ('VERSION', 'ui/index.html', 'ui/apple.js', 'ui/diagnostics.js', 'ui/usb.js'):
            if not (Path(sys._MEIPASS)/name).is_file():
                return PACKAGE
    except PermissionError:
        return ACCESS
    except (OSError, AttributeError):
        return PACKAGE


def on_ready(original, failures):
    # pywebview 6.2.1 normally only logs this failure, leaving an empty window.
    def ready(browser, sender, args):
        if args.IsSuccess:
            return original(browser, sender, args)
        failures.append(INIT)
        browser.form.Close()
    return ready


def launch(failures):
    from webview.platforms import winforms
    if winforms.renderer != 'edgechromium':
        return EDGE
    from webview.platforms.edgechromium import EdgeChrome
    EdgeChrome.on_webview_ready = on_ready(EdgeChrome.on_webview_ready, failures)
    runpy.run_module('main', run_name='__main__')


def start():
    while True:
        reason = check()
        if not reason:
            break
        if not retry(reason):
            return 1
    failures = []
    try:
        reason = launch(failures)
        if failures:
            reason = failures[0]
        if not reason:
            return 0
    except PermissionError:
        reason = ACCESS
    except (ImportError, FileNotFoundError):
        reason = PACKAGE
    except Exception as exc:
        reason = '窗口启动失败（' + type(exc).__name__ + '）。请修复 WebView2 和 AoSorter 后重试。'
    # A partly initialized CLR/GUI must not be reused. Keep the setup readiness token.
    if retry(reason):
        try:
            child = subprocess.Popen([sys.executable, *sys.argv[1:]])
            if any(arg.startswith('--update-ready=') for arg in sys.argv):
                return child.wait()
            return 0
        except OSError:
            ctypes.windll.user32.MessageBoxW(None, ACCESS, 'AoSorter', 0x10)
    return 1


if __name__ == '__main__':
    sys.exit(start())
