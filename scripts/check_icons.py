"""Verify both native binaries contain the multi-size application mark."""
from pathlib import Path
import pefile

for path in (Path("dist/RMG Desktop/RMG Desktop.exe"),next(Path("dist").glob("RMG-Desktop-Setup-*.exe"))):
    with pefile.PE(str(path)) as pe:
        entries = pe.DIRECTORY_ENTRY_RESOURCE.entries
        icons = next(r for r in entries if r.id==3)
        groups = next(r for r in entries if r.id==14)
        images = set()
        for icon in icons.directory.entries:
            data = icon.directory.entries[0].data.struct
            images.add(pe.get_data(data.OffsetToData,data.Size))
        raw = Path("rmg_desktop/rmg.ico").read_bytes()
        for offset in range(6,6+16*int.from_bytes(raw[4:6],"little"),16):
            size = int.from_bytes(raw[offset+8:offset+12],"little")
            start = int.from_bytes(raw[offset+12:offset+16],"little")
            assert raw[start:start+size] in images, (path,offset)
        print("Verified embedded icon sizes",path)
