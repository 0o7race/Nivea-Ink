# Open Sans 1.10 Regular

`Open-Sans-2.ttf` is the unmodified font supplied in `Open-Sans.zip`.
The font name table contains these notices:

- Digitized data copyright © 2010–2011, Google Corporation.
- Manufacturer: Ascender Corporation.
- Licensed under the Apache License, Version 2.0.

See [Apache License 2.0](Open-Sans-APACHE-2.0.txt). The OFL 1.1 used
by newer Open Sans releases is not the license stated in this file.
The generated atlas and metrics are rasterized derivatives of this font.
Include these notices and the license when distributing the atlas or firmware.

From `nivea/`, run the following using Python 3.12:

```powershell
python -m pip install Pillow==11.3.0 fonttools==4.59.2
python tools/prepare_open_sans.py
python tools/prepare_open_sans.py --output path/to/verification
```

The reference generation used FreeType 2.13.3 from the Pillow Windows wheel.
The generator writes a sorted 4-bit alpha atlas, baseline-relative metrics,
and a coverage manifest with the source hash and compiled resource budget.
It selects directly renderable mapped characters. Canvas handles no-break
space and its existing text-cluster normalization. Other missing characters
use the existing product face, including the Japanese regional variant.
