"""Generate a neutral grid icon and Win32 File/Details metadata."""
from pathlib import Path
from PIL import Image, ImageDraw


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
    icon = Image.new('RGBA', (256, 256))
    draw = ImageDraw.Draw(icon)
    for x in (24, 144):
        for y in (24, 144):
            draw.rounded_rectangle((x, y, x + 87, y + 87), radius=16,
                                   fill='#64748b', outline='#cbd5e1', width=4)
    icon.save(build/'AoSorter.ico', sizes=[(n, n) for n in (16, 24, 32, 48, 64, 128, 256)])
    current = (root/'src'/'VERSION').read_text(encoding='ascii').strip()
    (build/'AoSorter.version').write_text(windows_version(current), encoding='utf8')
