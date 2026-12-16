#!/usr/bin/env python3
"""Apply the RP2350-LCD-1.47-B hardware port to the pinned RS-Key submodule."""
from pathlib import Path
import sys

root = Path(sys.argv[1])
main = root / "firmware/src/main.rs"
ui = root / "crates/rsk-ui/src/lib.rs"

def replace_once(path: Path, old: str, new: str) -> None:
    data = path.read_text()
    count = data.count(old)
    if count != 1:
        raise SystemExit(f"{path}: expected exactly one match, found {count}: {old!r}")
    path.write_text(data.replace(old, new, 1))

# The upstream display driver was wired for the 2.8-inch touch board
# (PIO GP10/GP11). The 1.47-inch board routes LCD SCLK/MOSI to GP18/GP19.
replace_once(main, "            p.PIN_10,\n            p.PIN_11,",
                   "            p.PIN_18,\n            p.PIN_19,")
# ST7789V3 on this board exposes a 172x320 active area, not 240x320.
replace_once(ui, "pub const PANEL_W: u16 = 240;", "pub const PANEL_W: u16 = 172;")
replace_once(ui, "/// Panel geometry (Waveshare RP2350-Touch-LCD-2.8, ST7789T3, portrait).",
                 "/// Panel geometry (Waveshare RP2350-LCD-1.47-B, ST7789V3, portrait).")
print("Applied RP2350-LCD-1.47-B pinout (SCLK=GP18, MOSI=GP19) and 172x320 geometry.")
