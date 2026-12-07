"""Rasterize the supplied Open Sans 1.10 Regular with the firmware glyph format."""
import argparse
import hashlib
import json
import unicodedata
from pathlib import Path

from fontTools.ttLib import TTFont
from PIL import Image, ImageFont, __version__, features

ASSETS = Path(__file__).resolve().parents[1] / "assets"
EM = 24


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ASSETS)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--overview-numerals", action="store_true")
    modes.add_argument("--today-numerals", action="store_true")
    modes.add_argument("--calendar-numerals", action="store_true")
    modes.add_argument("--focus-numerals", action="store_true")
    args = parser.parse_args()
    mode = next((name for name in ("overview", "today", "calendar", "focus")
                 if getattr(args, name + "_numerals")), "")
    for em in {"overview": (29, 37, 60, 70), "today": (56, 70),
               "calendar": (76, 91), "focus": (166,), "": (EM,)}[mode]:
        rasterize(args.output, em, mode)


def rasterize(output, em, mode):
    source = ASSETS / "font-source" / "Open-Sans-2.ttf"
    with TTFont(source) as ttf:
        names = ttf["name"]
        identity = [names.getDebugName(i) for i in (1, 2, 5, 13)]
        if identity != ["Open Sans", "Regular", "Version 1.10",
                        "Licensed under the Apache License, Version 2.0"]:
            raise ValueError(f"Unexpected font identity/license: {identity}")
        cmap = ttf.getBestCmap()
        glyph_count = len(ttf.getGlyphOrder())
    face = ImageFont.truetype(str(source), em, layout_engine=ImageFont.Layout.BASIC)
    stroke = int(mode == "overview" and em >= 60)
    atlas = bytearray()
    metrics = []
    codepoints = []
    for cp in sorted(cmap):
        ch = chr(cp)
        subset = {"overview": "0123456789.%MB—?", "today": "0123456789.:+-−°CF—? ",
                  "calendar": "0123456789?", "focus": "0123456789?"}
        if mode and ch not in subset[mode]:
            continue
        if unicodedata.category(ch)[0] in "CM" or ch.isspace() and cp != 32:
            continue
        mask, (left, top) = face.getmask2(ch, mode="L", anchor="ls", stroke_width=stroke,
                                         stroke_filled=bool(stroke))
        advance = round(face.getlength(ch))
        bounds = mask.getbbox()
        width = height = 0
        if bounds:
            bitmap = Image.frombytes("L", mask.size, bytes(mask)).crop(bounds)
            width, height = bitmap.size
            left += bounds[0]
            top += bounds[1]
        if not bounds and cp != 32:
            continue
        if not (0 <= max(width, height, advance) <= 255 and advance >= 0
                and -128 <= left < 128 and -128 <= -top < 128):
            raise ValueError(f"Metric out of range at U+{cp:04X}")
        metrics.append(f"{{0x{cp:X},{len(atlas)},{width},{height},{advance},{left},{-top}}}")
        if bounds:
            pixels = bitmap.tobytes()
            for y in range(height):
                row = pixels[y * width:(y + 1) * width]
                for x in range(0, width, 2):
                    low = (row[x] + 8) // 17
                    high = (row[x + 1] + 8) // 17 if x + 1 < width else 0
                    atlas.append(low | high << 4)
        codepoints.append(f"U+{cp:04X}")
    output.mkdir(parents=True, exist_ok=True)
    rows = [",".join(map(str, atlas[i:i + 32])) for i in range(0, len(atlas), 32)]
    manifest = {
        "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "font": identity,
        "source_unicode_mappings": len(cmap),
        "source_glyphs": glyph_count,
        "pillow": __version__,
        "freetype": features.version_module("freetype2"),
        "em_px": em,
        "atlas_bytes": len(atlas),
        "metrics_bytes": len(metrics) * 16,
        "codepoints": codepoints,
    }
    if mode:
        manifest["stroke_px"] = stroke
    prefix = f"open-sans-{mode}-{em}" if mode else "open-sans"
    for name, data in (("alpha.inc", ",\n".join(rows)),
                       ("metrics.inc", ",\n".join(metrics)),
                       ("coverage.json", json.dumps(manifest, indent=2))):
        (output / f"{prefix}-{name}").write_bytes((data + "\n").encode("ascii"))


if __name__ == "__main__":
    main()
