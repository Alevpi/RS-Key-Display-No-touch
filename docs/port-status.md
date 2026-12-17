# Port status

## Confirmed target profile

The RP2350-LCD-1.47-A and -B are treated as the same panel/MCU electronics with a connector-variant difference, per the hardware clarification supplied for this project. The official Waveshare schematic confirms the LCD signals:

| Signal | RP2350 GPIO | Peripheral use |
|---|---:|---|
| LCD D/C | GP16 | GPIO output |
| LCD CS | GP17 | GPIO output |
| LCD SCLK | GP18 | PIO clock |
| LCD MOSI | GP19 | PIO data |
| LCD RESET | GP20 | GPIO output |
| LCD backlight | GP21 | PWM slice 2 channel B |
| RGB LED | GP22 | Not used |

The controller is ST7789V3. Its internal RAM is 240×320 while the glass is 172×320; the active area is centered horizontally, so the column start offset is 34. Flash is 16 MiB. Sources: Waveshare RP2350-LCD-1.47-B wiki and 1.47-A schematic, linked from this repository's hardware notes.

## Build errors already diagnosed

The first target-specific Rust failure was ownership of GP18/GP19: the PIO constructor consumed those peripherals, then the generic backlight PWM match tried to consume them again. The target patch now marks the GP18/GP19 PWM cases unreachable; this board's backlight is GP21/PWM2B.

The PIO emits one bit per two system-clock cycles. The profile therefore sets panel SPI to 62.5 MHz and the RP2350 system clock to 125 MHz. This stays below the RP2350's 150 MHz rated ceiling and the 62.5 MHz panel write limit documented by upstream RS-Key. Do not raise either value without new hardware measurements.

## Important runtime blocker

The upstream `display` feature is a trusted touchscreen UI for the RP2350-Touch-LCD-2.8. It hard-wires the CST328/CST3530 touch controller and selects `TouchPresence`; it does not use the normal BOOTSEL presence backend. The 1.47-B has no touch controller. Merely changing the LCD pins and geometry can produce a binary, but cannot make the UI operable or preserve physical confirmation.

Never enable upstream `no-touch`: it auto-confirms user-presence requests and is not suitable for a security key.

## Remaining port requirements

1. Keep the 240×320 logical renderer separate from the 172×320 physical viewport; crop/offset correctly and test the active area.
2. Implement a display-only UI for the 1.47-B, without initializing touch I²C or a touch reset pin.
3. Keep the existing BOOTSEL physical-presence path for FIDO/CCID/OTP operations.
4. Add a real wall-clock source. The RP2350 monotonic timer alone is uptime, not date/time; a host time-set path or RTC source is required.
5. Connect live request details only after the display-only panel path is tested.
6. Build the partitioned Secure + Non-secure UF2 and run upstream checks plus the firmware-image emulator.

A successful compile is not proof of correct panel rendering or safe runtime behaviour. Physical LCD timing and visible-area alignment still need a test on the actual board.
