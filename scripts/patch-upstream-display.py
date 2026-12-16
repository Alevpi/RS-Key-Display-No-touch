#!/usr/bin/env python3
"""Apply the RP2350-LCD-1.47-B hardware port to the pinned RS-Key submodule."""
from pathlib import Path
import sys

root = Path(sys.argv[1])
main = root / "firmware/src/main.rs"
ui = root / "crates/rsk-ui/src/lib.rs"
panel = root / "firmware/src/display_panel.rs"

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

# The ST7789V3 RAM is 240x320; the 172px active glass is centered at X=34.
replace_once(panel, "        let right = rect.x + rect.w - 1;\\n        let bottom = rect.y + rect.h - 1;",
                   "        let x_offset = 34;\\n        let left = rect.x + x_offset;\\n        let right = rect.x + rect.w - 1 + x_offset;\\n        let top = rect.y;\\n        let bottom = rect.y + rect.h - 1;")
replace_once(panel, "            (rect.x >> 8) as u8,\\n            rect.x as u8,",
                   "            (left >> 8) as u8,\\n            left as u8,")
replace_once(panel, "            (rect.y >> 8) as u8,\\n            rect.y as u8,",
                   "            (top >> 8) as u8,\\n            top as u8,")
# Stay within RP2350's specified 150 MHz system-clock ceiling.
replace_once(main, "const BUILD_DISPLAY_SYS_CLOCK_HZ: u32 = 160_000_000;",
                   "const BUILD_DISPLAY_SYS_CLOCK_HZ: u32 = 150_000_000;")

print("Applied RP2350-LCD-1.47-B pins, 172x320 geometry, X offset 34 and 150 MHz clock.")
