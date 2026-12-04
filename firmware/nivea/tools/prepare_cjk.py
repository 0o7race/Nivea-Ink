#!/usr/bin/env python3
"""Build the Nivea M5.3 flash-mapped 24 px grayscale atlas."""
import argparse
import hashlib
import json
from pathlib import Path

from fontTools import __version__ as fonttools_version
from fontTools.ttLib import TTFont
from PIL import Image, ImageFont, __version__ as pillow_version, features

ROOT = Path(__file__).resolve().parent.parent
SIZE = 24
FONT_SHA = "e2bc8a2e7f37474b774fff8db758681ece40bb6947a90d571bce9dd60671a8e4"


def required_characters():
    files = ("assets/m52-characters.txt", "src/pages.cpp", "src/sync_view.cpp",
             "checks/typography_samples.h")
    return {c for file in files for c in (ROOT / file).read_text(encoding="utf-8")
            if ord(c) >= 0xA0 and c not in "\ufeff\u200d\ufe0f\u0301\U0001f469\U0001f4bb"
            and c not in "\U00020bb7\U0001f600"}


def news_characters():
    samples = json.loads((ROOT / "checks/news_glyph_samples.json").read_text(encoding="utf-8"))
    return {c for row in samples for field in ("title", "summary") for c in row.get(field, "")
            if ord(c) >= 0xA0}


def common_chinese():
    # GB2312 level 1, a fixed, reproducible frequency-oriented common set.
    for row in range(0xB0, 0xD8):
        for col in range(0xA1, 0xFF):
            try:
                yield bytes((row, col)).decode("gb2312")
            except UnicodeDecodeError:
                continue


def write(path, text):
    path.write_bytes(text.encode("utf-8"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--font", type=Path,
                        default=ROOT / "assets/font-source/SourceHanSansCN-Regular.otf")
    parser.add_argument("--output", type=Path, default=ROOT / "assets")
    parser.add_argument("--base-coverage", type=Path,
                        help="Extend a released coverage manifest with only the NEWS sample glyphs")
    args = parser.parse_args()
    out = args.output
    out.mkdir(parents=True, exist_ok=True)
    source_hash = hashlib.sha256(args.font.read_bytes()).hexdigest()
    if source_hash != FONT_SHA:
        raise SystemExit("Unexpected source font SHA-256")
    # M5.2 coverage is a fixed floor, independent of changing UI literals.
    assets = ROOT / "assets"
    legacy = {chr(int(line.split()[0][2:], 16)) for line in
              (assets / "m52-coverage.txt").read_text(encoding="utf-8").splitlines()}
    extra = set((assets / "m53-characters.txt").read_text(encoding="utf-8"))
    required = required_characters() | {c for c in extra if ord(c) >= 160}
    names = {"SC": args.font, "JP": args.font.parent / "SourceHanSansJP-Regular.otf",
             "Latin": args.font.parent / "Roboto-Regular.ttf"}
    hashes = {k: hashlib.sha256(v.read_bytes()).hexdigest() for k, v in names.items()}
    if hashes["JP"] != "40d1b760d1135539f6b6e0ee2b9f415de6d97576f7676840b06306c7c190c074" or hashes["Latin"] != "56a45233d29f11b4dfb86d248e921939d115778f87325e7ae8cc108383d6664d":
        raise SystemExit("Unexpected JP or Latin font SHA-256")
    faces = {k: ImageFont.truetype(str(v), SIZE, layout_engine=ImageFont.Layout.BASIC)
             for k, v in names.items()}
    cmaps = {}
    for k, v in names.items():
        with TTFont(v) as font:
            cmaps[k] = set(font.getBestCmap())
    japanese = {chr(cp) for cp in range(0x3000, 0x3100) if cp in cmaps["JP"]}
    for row in range(0xb0, 0xd0):  # JIS X 0208 level 1, rows 16 through 47
        for col in range(0xa1, 0xff):
            try:
                japanese.add(bytes((row, col)).decode("euc_jp"))
            except UnicodeDecodeError:
                pass
    latin = set(chr(i) for i in range(160, 256)) | set("ŒœŸ‘’“”—–… ")
    if args.base_coverage:
        baseline = {chr(int(line.split()[0][2:], 16)) for line in
                    args.base_coverage.read_text(encoding="utf-8").splitlines()}
        chars = sorted(baseline | news_characters())
    else:
        chars = sorted(legacy | required | latin | japanese | news_characters())
    pixels, records, coverage = bytearray(), {}, []
    offsets = {}
    def raster(char, family):
        face = faces[family]
        mask, (left, top) = face.getmask2(char, mode="L", anchor="ls")
        advance = round(face.getlength(char))
        bounds = mask.getbbox()
        width = height = 0
        packed = bytearray()
        if bounds:
            bitmap = Image.frombytes("L", mask.size, bytes(mask)).crop(bounds)
            left += bounds[0]
            top += bounds[1]
            width, height = bitmap.size
            raster = bitmap.tobytes()
            for y in range(height):
                row = raster[y * width:(y + 1) * width]
                ink = [(value + 8) // 17 for value in row]
                if width % 2:
                    ink.append(0)
                packed.extend(ink[i] | ink[i + 1] << 4 for i in range(0, len(ink), 2))
        if not (0 <= advance <= 255 and -128 <= left <= 127 and -128 <= top <= 127
                and 0 <= width <= 255 and 0 <= height <= 255):
            raise SystemExit(f"Glyph metrics out of bounds U+{cp:04X}")
        data = bytes(packed)
        if data not in offsets:
            offsets[data] = len(pixels)
            pixels.extend(data)
        return offsets[data], width, height, advance, left, -top
    for char in chars:
        cp = ord(char)
        order = ("Latin", "SC", "JP") if char in latin else ("SC", "JP", "Latin")
        if 0x3040 <= cp <= 0x30ff:
            order = ("JP", "SC", "Latin")
        family = next((k for k in order if cp in cmaps[k]), None)
        if family is None:
            raise SystemExit(f"Missing glyph U+{cp:04X}")
        records[cp] = raster(char, family)
        variant = False
        if char in japanese and family != "JP":
            jp = raster(char, "JP")
            if jp != records[cp]:
                records[cp + 0x110000] = jp
                variant = True
        coverage.append(f"U+{cp:04X}\t{char}\t{family}" + ("+JP" if variant else "") + "\n")
    write(out / "cjk-alpha.inc", "".join(
        ",".join(map(str, pixels[i:i + 32])) + ",\n" for i in range(0, len(pixels), 32)))
    write(out / "cjk-metrics.inc", "".join(
        "{" + ",".join(map(str, (k, *v))) + "},\n" for k, v in sorted(records.items())))
    write(out / "cjk-coverage.txt", "".join(coverage))
    import unicodedata
    pairs = []
    for ch in chars:
        seq = unicodedata.normalize("NFD", ch)
        if len(seq) == 2 and unicodedata.normalize("NFC", seq) == ch:
            pairs.append((ord(seq[0]), ord(seq[1]), ord(ch)))
    write(out / "compose.inc", "".join("{%d,%d,%d},\n" % p for p in sorted(pairs)))
    metadata = dict(resource="Nivea Multilingual 24", source_sha256=hashes, glyphs=len(chars),
        japanese_variants=len(records)-len(chars), bitmap_bytes=len(pixels),
        record_bytes=len(records)*16, composition_pairs=len(pairs), unicode=unicodedata.unidata_version,
        pillow=pillow_version, freetype=features.version_module("freetype2"),
        fonttools=fonttools_version, size=SIZE)
    write(out / "cjk-metadata.json", json.dumps(metadata, indent=2) + "\n")
    print(json.dumps(metadata))


if __name__ == "__main__":
    main()

