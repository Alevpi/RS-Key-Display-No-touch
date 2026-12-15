# RS-Key Display — Waveshare RP2350-LCD-1.47-B

Port RS-Key for Waveshare RP2350-LCD-1.47-B (172×320 ST7789V3, RP2350, 16 MiB flash). A/B are treated as connector variants with shared panel wiring.

## Source

The upstream RS-Key source is pinned as a Git submodule at upstream/RS-Key:

    git clone --recurse-submodules https://github.com/Alevpi/RS-Key-Display-No-touch.git
    cd RS-Key-Display-No-touch
    git checkout feature/rp2350-lcd-1.47b-clock-display
    git submodule update --init --recursive

Upstream license: AGPL-3.0-only. The root MIT license applies only to original top-level files and does not replace the upstream license.

## Project stages

1. Clock + display port for 172×320; upper 60% time/date, lower 40% RS-Key prompt area and «Нажмите на кнопку». Physical-button presence remains mandatory.
2. Connect actual RS-Key request and confirmation state to the lower display area without changing the security decision path.

Build status: not yet flashable. See docs/port-status.md for concrete source-level gaps. Do not flash an upstream display build for the 2.8-inch touch board onto this 1.47-inch target.
