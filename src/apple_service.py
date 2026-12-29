"""Prepare the Windows Apple service without opening a phone connection."""
from contextlib import contextmanager
from pathlib import Path
from threading import Lock
import time
import webbrowser
import pywintypes
import win32api
import win32event
import win32process
import win32service as scm
from win32com.shell import shell, shellcon

NAME = 'Apple Mobile Device Service'
STORE = 'https://apps.microsoft.com/detail/9np83lwlpz9k'
LOCK = Lock()


@contextmanager
def service(rights):
    mgr = scm.OpenSCManager(None, None, scm.SC_MANAGER_CONNECT)
    try:
        handle = scm.OpenService(mgr, NAME, rights)
        try:
            yield handle
        finally:
            scm.CloseServiceHandle(handle)
    finally:
        scm.CloseServiceHandle(mgr)


def legacy_state():
    with service(scm.SERVICE_QUERY_STATUS) as handle:
        current = scm.QueryServiceStatus(handle)[1]
    if current == scm.SERVICE_RUNNING:
        return 'running'
    if current in (scm.SERVICE_START_PENDING, scm.SERVICE_STOP_PENDING):
        return 'pending'
    if current != scm.SERVICE_STOPPED:
        return 'paused'
    with service(scm.SERVICE_QUERY_CONFIG) as handle:
        return 'disabled' if scm.QueryServiceConfig(handle)[1] == scm.SERVICE_DISABLED else 'stopped'


def mux_ready():
    # Apple Devices can serve usbmux from a per-user process without any SCM service.
    # An empty list is a valid response. Never pair with, or read from, a phone here.
    import asyncio
    from pymobiledevice3.usbmux import list_devices
    async def probe():
        await asyncio.wait_for(list_devices(usbmux_address='127.0.0.1:27015'), 2)
    try:
        asyncio.run(probe())
        return True
    except Exception:
        return False


def store_installed():
    import ctypes as c
    count, length = c.c_uint(), c.c_uint()
    result = c.windll.kernel32.GetPackagesByPackageFamily(
        'AppleInc.AppleDevices_nzyj5cx40ttqa', c.byref(count), None, c.byref(length), None)
    return result in (0, 122) and count.value > 0


def state():
    try:
        status = legacy_state()
    except (pywintypes.error, OSError) as exc:
        if mux_ready():
            return 'running'
        if getattr(exc,'winerror',None)==1060 and store_installed():
            return 'open_devices'
        raise
    if status!='running' and mux_ready():
        return 'running'
    return status


def settled():
    deadline = time.monotonic() + 12
    status = state()
    while status == 'pending' and time.monotonic() < deadline:
        time.sleep(.25)
        status = state()
    return status


def start():
    with service(scm.SERVICE_START) as handle:
        scm.StartService(handle, None)


def authorized(action):
    # Only explicit button gestures reach Windows consent. No caller-supplied arguments.
    parameters = {'enable': 'config "Apple Mobile Device Service" start= demand',
                  'start': 'start "Apple Mobile Device Service"'}
    system = Path(win32api.GetSystemDirectory())
    info = shell.ShellExecuteEx(lpFile=str(system/'sc.exe'), lpDirectory=str(system),
                                lpVerb='runas', lpParameters=parameters[action],
                                fMask=shellcon.SEE_MASK_NOCLOSEPROCESS, nShow=1)
    proc = info['hProcess']
    try:
        if win32event.WaitForSingleObject(proc, 15000) != win32event.WAIT_OBJECT_0:
            return 'pending'
        code = win32process.GetExitCodeProcess(proc)
        if code not in (0, 1056):
            return 'failed'
    finally:
        proc.Close()
    return settled()


def ensure(action='check'):
    if action not in ('check','start','enable','store'):
        return 'failed'
    with LOCK:
        try:
            status = settled()
            if status == 'disabled' and action == 'enable':
                status = authorized('enable')
            if status != 'stopped':
                return status
            try:
                start()
            except pywintypes.error as exc:
                if exc.winerror == 5:
                    if action not in ('start','enable'):
                        return 'permission'
                    result = authorized('start')
                    return 'failed' if result == 'stopped' else result
                if exc.winerror != 1056:
                    raise
            status = settled()
            return 'failed' if status == 'stopped' else status
        except (pywintypes.error, OSError) as exc:
            code = getattr(exc,'winerror',None)
            if code == 1060:
                if action == 'store':
                    webbrowser.open(STORE)
                return 'missing'
            return {1223:'cancelled',1058:'disabled',5:'permission'}.get(code,'failed')
