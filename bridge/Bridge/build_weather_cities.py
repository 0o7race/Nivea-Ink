"""Build the W2 city table from GeoNames dumps and the supported H716 glyph list."""
import gzip
import json
import sys
from pathlib import Path
from zipfile import ZipFile
from io import TextIOWrapper

def lines(archive, name):
    with ZipFile(archive) as z, z.open(name) as raw:
        yield from TextIOWrapper(raw, encoding="utf-8")

_, cities, alternates, coverage, destination = sys.argv
glyphs = {chr(int(row.split()[0][2:],16)) for row in Path(coverage).read_text(encoding="utf-8").splitlines()}
rows = {}
for line in lines(cities, "cities15000.txt"):
    fields = line.rstrip("\n").split("\t")
    rows[fields[0]] = [float(fields[4]),float(fields[5]),fields[1],fields[8]]
names = {}
priority = {"zh-Hans": 3, "zh-CN": 2, "zh": 1}
for line in lines(alternates, "alternateNamesV2.txt"):
    _, ident, language, label, preferred, _, colloquial, historic, *_ = line.rstrip("\n").split("\t")
    if ident not in rows or language not in priority or colloquial or historic:
        continue
    if not 1 <= len(label) <= 24 or not set(label) <= glyphs:
        continue
    if not all("\u3400" <= c <= "\u9fff" for c in label):
        continue
    score = (priority[language], preferred == "1")
    if ident not in names or score > names[ident][0]:
        names[ident] = (score, label)
# Common simplified display forms, keyed by the source entity rather than its spelling.
for ident, label in {"1804430": "兰州", "1850147": "东京"}.items():
    if ident in rows and set(label) <= glyphs:
        names[ident] = ((4, True), label)
for ident, (_, label) in names.items():
    rows[ident].append(label)
Path(destination).write_bytes(gzip.compress(json.dumps(list(rows.values()),ensure_ascii=False,separators=(",",":")).encode(),mtime=0))
print(f"{len(names)} Chinese aliases for {len(rows)} cities")
