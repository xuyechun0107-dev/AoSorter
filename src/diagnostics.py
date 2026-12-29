"""Keep diagnostic codes independent of the driver language and of device IDs."""
import sqlite3
from contextlib import closing

class ConnectionIssue(Exception):
    def __init__(self, code):
        super().__init__(code)
        self.code = code

def classify_error(exc):
    if isinstance(exc, ConnectionIssue):
        return exc.code
    if isinstance(exc, sqlite3.Error):
        return 'storage'
    if isinstance(exc, TimeoutError):
        return 'timeout'
    if isinstance(exc, PermissionError):
        return 'access'
    names = {cls.__name__ for cls in type(exc).__mro__}
    if names & {'PasswordRequiredError','PasscodeRequiredError','DeviceLockedError'}:
        return 'locked'
    if names & {'PairingError','NotPairedError','InvalidHostIDError','InvalidPairRecordError'}:
        return 'trust'
    if names & {'StartServiceError','InvalidServiceError','ServiceProhibitedError'}:
        return 'service'
    if isinstance(exc, (ConnectionError, FileNotFoundError)) or 'MuxException' in names:
        return 'transport'
    return 'read'

def check_stores(root):
    # Do not create, migrate or replace existing files during startup diagnostics.
    for name in ('Settings','Categories','StoreGenres'):
        path = root / (name+'.sqlite3')
        try:
            path.stat()
        except FileNotFoundError:
            continue
        with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True,timeout=1)) as db:
            if db.execute('PRAGMA quick_check(1)').fetchone() != ('ok',):
                raise sqlite3.DatabaseError(name)
