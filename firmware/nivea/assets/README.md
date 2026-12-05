# Product UI V0.1 resources

WORK / OVERVIEW uses four approved static portraits: idle, greeting peak, wings extended, and looking back. The original built-in idle portrait comes from `ChatGPT_图像_2026年11月28日_12_59_50-3.webp` and is preserved byte for byte. Each asset is 288 × 384 with a white background, packed at four bits per pixel, left pixel in the high nibble. The renderer maps it into the panel's even-pixel-low framebuffer. All four portraits are read from firmware resources with one render buffer shared by the application.

The ASCII coverage atlas and metrics are generated from the existing `src/roboto12.h` glyphs. The preparation script expands the zlib-compressed glyphs without changing their original coverage or advance metrics. Product sizes, heavier strokes and tabular numbers are rendered at composition time. Roboto is distributed under Apache License 2.0. See [Roboto upstream](https://github.com/googlefonts/roboto-2) and the accompanying `Roboto-LICENSE.txt`.

The renderer accepts another Unicode glyph provider through `Typeface`. Source Han Sans SC is the candidate for Chinese support. This package ships the English UI. The project did not supply a licensed OpenAI Sans font or a prepared Source Han glyph atlas. Unsupported input text displays a readable English status. Open Sans in the desktop materials is a different family.

`tools/prepare_assets.py` regenerates the original assets. `tools/prepare_portraits.py` builds the static portrait set with Pillow from the four approved NIVEA-02 masters. Pass the masters directory, the checked-in `portrait-g4.inc` and a new output directory. The default and alternate images can be selected through `ArtResources::portraitAt()`. The checked-in assets build with PlatformIO alone.

