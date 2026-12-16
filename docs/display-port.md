# RP2350-LCD-1.47-B display port

The pinned upstream display backend targets the 240x320 Waveshare touch board. This board's LCD is 172x320 and the LCD serial data pins are GP18 (SCLK) and GP19 (MOSI), not the upstream hard-coded GP10/GP11. The CI patch script applies these two hardware-specific changes to the pinned submodule before compiling.

The first hardware-port milestone is panel transport and geometry. It does not yet certify runtime rendering on physical hardware, RTC/date sourcing, or a safe physical-presence flow. Do not enable the upstream `no-touch` feature: it bypasses confirmation. Preserve the standard BOOTSEL presence path until an explicit, tested physical-confirmation implementation is integrated with the display.
