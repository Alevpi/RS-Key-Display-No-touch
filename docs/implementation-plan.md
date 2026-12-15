# Implementation plan

## Scope and invariants

- Hardware target: Waveshare RP2350-LCD-1.47-B, RP2350, 16 MiB flash, ST7789V3 172×320 SPI panel.
- The display is an output surface. User approval remains a deliberate physical-button action.
- Do not weaken, bypass, or replace FIDO2 user-presence checks, USB transport, secure storage, cryptographic code, or denial paths in RS-Key.
- Keep this port as a small board-specific layer over the pinned upstream RS-Key source.

## Stage 1 — clock + display only

- Add a dedicated board profile only after confirming the B-revision schematic and every GPIO.
- Initialize the ST7789V3 panel and backlight using the verified board wiring.
- Layout: top 60% (192 px of 320) contains centered HH:MM:SS and date; bottom 40% (128 px) is reserved for the RS-Key prompt area and the exact instruction “Нажмите на кнопку”.
- Redraw the clock region only when the displayed second changes; redraw the lower region independently.
- Define and test the wall-clock source before claiming that the clock is correct. The RP2350 monotonic timer alone is not a real-time clock and cannot recover date/time after power loss.

## Stage 2 — live RS-Key state

- Connect the lower panel to the existing trusted-display / presence state model.
- Show the actual operation and relying-party data supplied by the device-side request, not host-provided decorative branding.
- Keep approve/deny behavior and physical confirmation in the existing RS-Key path.
- Add tests for state transitions, stale prompt clearing, timeout/deny, and display update isolation.

## Current integration notes

The upstream tree already contains an ST7789 PIO display transport and a board profile for a different Waveshare board (RP2350-Touch-LCD-2.8). Its pin assignments, touch-controller assumptions, dimensions, and wake-button wiring are not a drop-in match for the RP2350-LCD-1.47-B.

The Waveshare B-revision wiki confirms ST7789V3, SPI, 172×320, RP2350, and 16 MB flash. The publicly indexed schematic located during initial research is labelled RP2350-LCD-1.47-A, so its GPIO mapping is not treated as verified for revision B.
