# Product UI V0.1 resources

The built-in portrait is a grayscale conversion of the project file `ChatGPT_图像_2026年11月28日_12_59_50-3.webp`. The asset is 288 × 384 with a white background, packed at four bits per pixel, left pixel in the high nibble. The renderer maps it into the panel's even-pixel-low framebuffer. OVERVIEW and NIVEA share one image. The material delivered with the project contains three portrait variants and no verified animation sequence.

The ASCII coverage atlas and metrics are generated from the existing `src/roboto12.h` glyphs. The preparation script expands the zlib-compressed glyphs without changing their original coverage or advance metrics. Product sizes, heavier strokes and tabular numbers are rendered at composition time. Roboto is distributed under Apache License 2.0. See [Roboto upstream](https://github.com/googlefonts/roboto-2) and the accompanying `Roboto-LICENSE.txt`.

The renderer accepts another Unicode glyph provider through `Typeface`. Source Han Sans SC is the candidate for Chinese support. This package ships the English UI. The project did not supply a licensed OpenAI Sans font or a prepared Source Han glyph atlas. Unsupported input text displays a readable English status. Open Sans in the desktop materials is a different family.

`tools/prepare_assets.py` regenerates the font atlas using Python's standard library. Give it the portrait path to regenerate the artwork as well (requires Pillow). Regeneration is optional. The checked-in assets build with PlatformIO alone. `ArtResources` accepts a portrait and a selected action frame from a future storage provider without changing the page layout.

