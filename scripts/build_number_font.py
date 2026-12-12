"""Build the monospaced number font for tables from Iosevka Charon Mono (SIL OFL).

The result only holds digits and the signs used in tables, which cuts each file from
1.4 MB to a few KB. The original has a slashed zero only; the capital O has the same
size and takes its place.

Run: uv run --no-project --with fonttools python scripts/build_number_font.py
"""

import io
import urllib.request
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont

SOURCE = "https://raw.githubusercontent.com/google/fonts/main/ofl/iosevkacharonmono/IosevkaCharonMono-{}.ttf"
# No percent sign: squeezed into one digit it is hard to read, so the text font supplies it
CHARACTERS = "0123456789+-−–:.,/ \u00a0"
STATIC = Path(__file__).parents[1] / "static"

for weight in ("Regular", "Bold"):
    with urllib.request.urlopen(SOURCE.format(weight), timeout=60) as response:
        font = TTFont(io.BytesIO(response.read()))
    for table in font["cmap"].tables:
        if table.isUnicode() and ord("O") in table.cmap:
            table.cmap[ord("0")] = table.cmap[ord("O")]
    options = subset.Options(layout_features=[], hinting=False)
    subsetter = subset.Subsetter(options)
    subsetter.populate(text=CHARACTERS)
    subsetter.subset(font)
    target = STATIC / f"IosevkaCharonMono-{weight}-Numbers.ttf"
    font.save(target)
    print(f"{target.name}: {target.stat().st_size / 1024:.0f} KB")
