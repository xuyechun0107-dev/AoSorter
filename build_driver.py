"""Build and pin the Windows-only driver utility before freezing."""
import hashlib
import os
from pathlib import Path
import subprocess

target=Path('build/PhoneDriver.exe')
target.parent.mkdir(exist_ok=True)
csc=Path(os.environ['SystemRoot'])/'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
subprocess.run([str(csc),'/nologo','/platform:x64','/target:exe','/optimize+',
                '/out:'+str(target),'PhoneDriver.cs'],check=True)
(target.parent/'driver_digest.py').write_text('SHA256 = '+repr(hashlib.sha256(target.read_bytes()).hexdigest())+'\n','ascii')
