# Port status

## Confirmed target profile

The RP2350-LCD-1.47-A and -B are treated as the same panel/MCU electronics with a connector-variant difference, per the hardware clarification supplied for this project. The board profile uses the shared panel wiring:

| Signal | RP2350 GPIO |
|---|---:|
| LCD D/C | GP16 |
| LCD CS | GP17 |
| LCD SCLK | GP18 |
| LCD MOSI | GP19 |
| LCD RESET | GP20 |
| LCD backlight | GP21 |
| RGB LED | GP22 (unused by this firmware) |

The display is ST7789V3, 172×320; flash is 16 MiB. The upstream display driver currently hard-wires its PIO clock/data pins to GP10/GP11 and its UI geometry to 240×320. These are source-level differences, not board-TOML settings, and must be ported before using its existing display feature on this board.

## Flashable-build gate

This repository does not yet contain a flashable image. The source submodule is pinned to the upstream RS-Key commit, but the upstream display path is currently touch-dependent and hard-coded for a different panel. A correct port must:
1. Parameterize PIO SCLK/MOSI and use GP18/GP19.
2. Set panel geometry to 172×320 and validate ST7789V3 offsets/orientation.
3. Add a clock screen with an explicit time-setting source (USB host time-set is the intended first implementation; monotonic uptime alone is not wall time).
4. Keep FIDO presence on the existing physical BOOTSEL/button path, not touchscreen input.
5. Connect live request data only after the clock-only display build is tested.
6. Build the partitioned Secure + Non-secure UF2 with upstream scripts/build.sh and run the complete repository gate.

No GPIO or UI setting in this profile alone is sufficient to produce a safe firmware image; it is a hardware target description for the source port.
