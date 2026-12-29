"""Stage the shared application icon and Win32 File/Details metadata."""
from pathlib import Path
from shutil import copyfile


def windows_version(version):
    parts = tuple(map(int, version.split('.')))
    if len(parts) != 3 or not all(0 <= v < 65536 for v in parts):
        raise ValueError("Expected a three-part desktop version")
    numbers = parts + (0,)
    return f"""VSVersionInfo(
  ffi=FixedFileInfo(filevers={numbers}, prodvers={numbers}, mask=0x3f,
                    flags=0, OS=0x40004, fileType=1, subtype=0, date=(0, 0)),
  kids=[
    StringFileInfo([StringTable('040904B0', [
      StringStruct('FileDescription', 'AoSorter'),
      StringStruct('FileVersion', '{version}'),
      StringStruct('InternalName', 'AoSorter'),
      StringStruct('OriginalFilename', 'AoSorter.exe'),
      StringStruct('ProductName', 'AoSorter'),
      StringStruct('ProductVersion', '{version}')
    ])]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])
  ]
)
"""


if __name__ == '__main__':
    root = Path(__file__).resolve().parent
    build = root/'build'
    build.mkdir(exist_ok=True)
    copyfile(root/'设计素材'/'AoSorter.ico', build/'AoSorter.ico')
    current = (root/'src'/'VERSION').read_text(encoding='ascii').strip()
    (build/'AoSorter.version').write_text(windows_version(current), encoding='utf8')
