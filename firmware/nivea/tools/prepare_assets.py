"""Usage: python prepare_assets.py [portrait.webp]. Pillow is needed only for the portrait."""
import re
import sys
import zlib
from pathlib import Path

project = Path(__file__).resolve().parents[1]
assets = project / "assets"
assets.mkdir(exist_ok=True)

def emit(name, data):
    rows = [",".join(str(n) for n in data[i:i+32]) for i in range(0, len(data),32)]
    (assets / name).write_text(",\n".join(rows) + "\n", encoding="ascii")

source = (project.parent / "src/roboto12.h").read_text()
bitmap = bytes(int(n,16) for n in re.findall(r"0x([0-9A-Fa-f]{2})",source.split("};",1)[0]))
metrics = []
atlas = bytearray()
for row in source.split("Roboto12Glyphs[] = {")[1].split("};")[0].splitlines():
    if "{" not in row: continue
    w,h,advance,left,top,length,offset = map(int,re.findall(r"-?\d+",row.split("}")[0]))
    data = zlib.decompress(bitmap[offset:offset+length])
    assert len(data)==((w+1)//2)*h
    metrics.append(f"{{{len(atlas)},{w},{h},{advance},{left},{top}}}")
    atlas.extend(data)
assert len(metrics)==95
emit("roboto-alpha.inc",atlas)
(assets/"roboto-metrics.inc").write_text(",\n".join(metrics)+"\n",encoding="ascii")
if len(sys.argv)>1:
    from PIL import Image, ImageOps
    with Image.open(sys.argv[1]) as image:
        rgba=image.convert("RGBA")
        white=Image.new("RGBA",rgba.size,"white")
        white.alpha_composite(rgba)
        gray=ImageOps.pad(white.convert("L"),(288,384),Image.Resampling.LANCZOS,color=255)
    pixels=gray.tobytes()
    emit("portrait-g4.inc",bytes(((a+8)//17<<4)|((b+8)//17) for a,b in zip(pixels[::2],pixels[1::2])))

