"""Build a per-user Windows installer from the clean PyInstaller output."""
import hashlib
import os
from pathlib import Path
import re
import subprocess
import zipfile

def build(folder, target, version, work):
    if not re.fullmatch(r'\d{1,4}\.\d{1,2}\.\d{1,2}',version) or target.exists():
        raise ValueError('Use a new target and a valid version')
    work.mkdir(parents=True,exist_ok=True)
    payload=work/'app.zip'
    with zipfile.ZipFile(payload,'x',compression=zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(folder.rglob('*')):
            if path.is_symlink() or path.is_junction():
                raise ValueError('Unsafe build input')
            if path.is_file():
                archive.write(path,path.relative_to(folder).as_posix())
    script=Path('Setup.cs').read_text('utf8').replace('@VERSION@',version).replace(
        '@HASH@',hashlib.sha256(payload.read_bytes()).hexdigest())
    source=work/'setup.g.cs'
    source.write_text(script,encoding='utf-8-sig')
    csc=Path(os.environ['SystemRoot'])/'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
    subprocess.run([str(csc),'/nologo','/platform:x64','/target:winexe','/optimize+','/debug-',
                    '/r:System.IO.Compression.dll','/r:System.IO.Compression.FileSystem.dll',
                    '/r:Microsoft.CSharp.dll','/r:System.Windows.Forms.dll',
                    '/win32icon:build/AoSorter.ico','/resource:'+str(payload)+',app.zip',
                    '/out:'+str(target),str(source)],check=True)

if __name__=='__main__':
    v=Path('src/VERSION').read_text().strip()
    build(Path('dist/AoSorter'),Path('dist')/f'AoSorter-{v}-Windows-x64-Setup.exe',v,Path('build/setup'))
