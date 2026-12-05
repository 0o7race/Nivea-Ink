"""Reproduce the four NIVEA-02 portraits from their approved full-canvas masters."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from PIL import Image

WIDTH, HEIGHT = 288, 384
MASTERS = (
    ("idle", "01-idle.webp"),
    ("greeting", "02-greeting.png"),
    ("wings", "03-wings.png"),
    ("lookback", "04-lookback.png"),
)


def convert(source):
    with Image.open(source) as image:
        if (image.size != (1086, 1448) or image.mode != "RGB" or
                image.n_frames != 1 or image.getexif().get(274, 1) != 1):
            raise ValueError(f"Expected a single full RGB 1086×1448 master: {source}")
        lightness = image.convert("L").resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS).tobytes()
    levels = bytes((value + 8) // 17 for value in lightness)
    return bytes((left << 4) | right for left, right in zip(levels[::2], levels[1::2]))


def build(masters, idle_include, target):
    packed = {pose: convert(masters / name) for pose, name in MASTERS}
    original = bytes(int(part.strip(), 0) for part in idle_include.read_text(encoding="ascii").split(",")
                     if part.strip())
    if packed["idle"] != original:
        raise ValueError("Idle master does not reproduce the original firmware portrait")
    target.mkdir(parents=True, exist_ok=False)
    records = []
    with (target / "portrait-alternates.inc").open("x", encoding="ascii", newline="\n") as include:
        for pose, name in MASTERS:
            data = packed[pose]
            (target / f"{pose}.g4").write_bytes(data)
            gray = bytes(level * 17 for byte in data for level in (byte >> 4, byte & 15))
            Image.frombytes("L", (WIDTH, HEIGHT), gray).save(target / f"{pose}.png")
            records.append({
                "pose": pose,
                "master": name,
                "master_sha256": sha256((masters / name).read_bytes()).hexdigest(),
                "g4_sha256": sha256(data).hexdigest(),
                "bytes": len(data),
                "levels": len(set(gray)),
            })
            if pose == "idle":
                continue
            include.write(f"const uint8_t {pose}Portrait[] = {{\n")
            for start in range(0, len(data), 32):
                include.write("    " + ",".join(map(str, data[start:start + 32])) + ",\n")
            include.write(f"}};\nstatic_assert(sizeof({pose}Portrait) == {WIDTH * HEIGHT // 2}, "
                          f"\"Invalid {pose} portrait size\");\n")
        include.write("const ImageView alternatePortraits[] = {\n")
        for pose, _ in MASTERS[1:]:
            include.write(f"    {{{pose}Portrait, sizeof({pose}Portrait), {WIDTH}, {HEIGHT}, "
                          f"{WIDTH // 2}, Format::Gray4}},\n")
        include.write("};\n")
    manifest = {"width": WIDTH, "height": HEIGHT, "stride": WIDTH // 2,
                "format": "G4_MSN_FIRST", "images": records}
    (target / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("masters", type=Path)
    parser.add_argument("idle_include", type=Path)
    parser.add_argument("target", type=Path)
    args = parser.parse_args()
    build(args.masters, args.idle_include, args.target)
