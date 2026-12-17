#!/usr/bin/env python3
"""Apply the RP2350-LCD-1.47-B hardware port to the pinned RS-Key submodule."""
from pathlib import Path
import sys

root = Path(sys.argv[1])
main = root / "firmware/src/main.rs"
ui = root / "crates/rsk-ui/src/lib.rs"
panel = root / "firmware/src/display_panel.rs"
display = root / "firmware/src/display.rs"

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
replace_once(ui, "pub const PANEL_W: u16 = 240;", "pub const PANEL_W: u16 = 240;")
replace_once(ui, "/// Panel geometry (Waveshare RP2350-Touch-LCD-2.8, ST7789T3, portrait).",
                 "/// Panel geometry (Waveshare RP2350-LCD-1.47-B, ST7789V3, portrait).")

# The ST7789V3 RAM is 240x320; the 172px active glass is centered at X=34.
# The 1.47-A/B panel demo performs SWRESET and waits 150 ms after SLPOUT.
replace_once(panel,
    "        self.command(0x11, &[]);\n        block_for(Duration::from_millis(10));",
    "        self.command(0x01, &[]);\n        block_for(Duration::from_millis(150));\n        self.command(0x11, &[]);\n        block_for(Duration::from_millis(150));")
# GP21 is PWM slice 2 channel B. The upstream helper only drove compare_a,
# which left this board's backlight permanently off despite a valid PWM pin.
replace_once(display, "    cfg.compare_a = duty.min(BL_TOP);",
    "    if crate::BUILD_DISPLAY_BL_PWM_CHANNEL == 0 {\\n        cfg.compare_a = duty.min(BL_TOP);\\n    } else {\\n        cfg.compare_b = duty.min(BL_TOP);\\n    }")
replace_once(panel, "        let right = rect.x + rect.w - 1;",
                   "        let x_offset = 34;\n        let left = rect.x + x_offset;\n        let right = rect.x + rect.w - 1 + x_offset;")
replace_once(panel, "            (rect.x >> 8) as u8,",
                   "            (left >> 8) as u8,")
replace_once(panel, "            rect.x as u8,",
                   "            left as u8,")
# Stay within RP2350's 150 MHz system-clock ceiling and the panel's 62.5 MHz write limit.
# Waveshare's own 1.47-inch example uses 24 MHz SPI. The PIO emits
# clk_sys/2, so use 48 MHz system clock for a conservative first hardware port.
replace_once(main, "const BUILD_DISPLAY_SYS_CLOCK_HZ: u32 = 160_000_000;",
                   "const BUILD_DISPLAY_SYS_CLOCK_HZ: u32 = 48_000_000;")
# GP18/GP19 belong exclusively to the display PIO. They must not be moved
# again by the generic backlight-PWM match; this board uses GP21 / PWM2B.
replace_once(main,
    "                (18, 1, 0) => Pwm::new_output_a(p.PWM_SLICE1, p.PIN_18, cfg),\n                (19, 1, 1) => Pwm::new_output_b(p.PWM_SLICE1, p.PIN_19, cfg),",
    "                (18, 1, 0) | (19, 1, 1) => unreachable!(\"GP18/GP19 are reserved for LCD PIO\"),")


print("Applied RP2350-LCD-1.47-B pin ownership, 24 MHz PIO, ST7789 reset timing and offsets.")
