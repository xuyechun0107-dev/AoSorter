"""Windows USB diagnostics. The UI never supplies a device, path or driver."""
import asyncio
import hashlib
from pathlib import Path
import re
import subprocess
import sys
import time
import webbrowser

import apple_service
import device
from win32com.shell import shell, shellcon
import win32event
import win32process
import pywintypes

TITLE = '恢复 Apple USB 驱动？'
WARN = 'USB 会短暂断开，其他 USB 工具可能无法继续使用。请先结束同步和传输。保留旧驱动，不写入手机。'


def helper():
    from driver_digest import SHA256
    path = Path(sys._MEIPASS)/'PhoneDriver.exe'
    if hashlib.sha256(path.read_bytes()).hexdigest() != SHA256:
        raise ValueError('driver helper')
    return path


def inspect():
    p = subprocess.run([str(helper())], capture_output=True, check=True, timeout=15,
                       creationflags=subprocess.CREATE_NO_WINDOW)
    result = p.stdout.decode('ascii').strip()
    if result in ('normal','none','unknown','multiple','missing'):
        return result, '', '', ''
    m = re.fullmatch(r'conflict (libusb0|libusbk|winusb) (\d+(?:\.\d+){3}) ([0-9A-F]{64})',result)
    if not m:
        raise ValueError('driver response')
    return ('conflict', *m.groups())


def connected():
    return any(d.connection_type=='USB' for d in asyncio.run(asyncio.wait_for(device.list_devices(),3)))


def elevate(token):
    path = helper()
    if not re.fullmatch('[A-F0-9]{64}',token):
        return 'changed'
    try:
        h = shell.ShellExecuteEx(lpVerb='runas',lpFile=str(path),lpDirectory=str(path.parent),
            lpParameters='--repair '+token, fMask=shellcon.SEE_MASK_NOCLOSEPROCESS, nShow=0)['hProcess']
    except pywintypes.error as exc:
        if exc.winerror==1223:
            return 'cancelled'
        raise
    try:
        if win32event.WaitForSingleObject(h,90000)!=win32event.WAIT_OBJECT_0:
            return 'pending'
        return {10:'installed',11:'restart',12:'changed'}.get(win32process.GetExitCodeProcess(h),'failed')
    finally:
        h.Close()


def handle(api,action):
    previous = getattr(api,'_usb_offer',None)
    api._usb_offer = None
    if action not in ('check','repair','store') or apple_service.state()!='running':
        return dict(status='unavailable')
    if connected():
        return dict(status='normal' if action=='check' else 'changed')
    current = inspect()
    status,service,version,token = current
    if action=='check':
        if status in ('conflict','missing'):
            api._usb_offer=current
        return dict(status=status,service=service,version=version)
    if current!=previous:
        return dict(status='changed')
    if action=='store' and status=='missing':
        return dict(status='missing' if webbrowser.open(apple_service.STORE) else 'failed')
    if action!='repair' or status!='conflict':
        return dict(status='changed')
    try:
        api._confirm(TITLE,WARN,prefix=(service+' → Apple USB '+version,))
    except ValueError:
        return dict(status='cancelled')
    if apple_service.state()!='running' or connected() or inspect()!=current:
        return dict(status='changed')
    status=elevate(token)
    if status in ('installed','restart'):
        for _ in range(12):
            time.sleep(1)
            try:
                if connected():
                    return dict(status='connected',reboot=status=='restart')
            except Exception:
                break
    return dict(status=status)
