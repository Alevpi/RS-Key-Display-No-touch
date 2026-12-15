# Hardware target: RP2350-LCD-1.47-B

## Confirmed from the B-revision vendor page

- MCU: RP2350.
- Flash: 16 MB.
- LCD: 1.47-inch IPS, ST7789V3, SPI, 172×320.
- USB-C device connection.

Source: [Waveshare RP2350-LCD-1.47-B wiki](https://www.waveshare.com/wiki/RP2350-LCD-1.47-B).

## GPIO verification gate

Do not commit a production board profile or flash a build until the B-revision schematic/pinout confirms all of the following:

- LCD SCLK, MOSI, CS, D/C, RESET and backlight-enable GPIOs.
- Whether the LCD controller has any board-specific offsets, inversion or RGB/BGR configuration.
- Physical button / BOOTSEL availability and polarity.
- RGB LED GPIO and any conflicts with LCD or storage.
- Whether the B revision exposes or uses a touch controller (the project UI itself does not rely on touch).

A Waveshare schematic indexed for the related **RP2350-LCD-1.47-A** shows LCD_DC=GP16, LCD_CS=GP17, LCD_CLK=GP18, LCD_DIN=GP19, LCD_RST=GP20, LCD_BL=GP21 and RGB_IO=GP22. This is a useful comparison only, **not an approved pin map for revision B**.

## Clock source gate

The RP2350 timer provides elapsed time while powered, not persistent wall-clock time. Stage 1 must choose a source for setting UTC/local time (for example a host-to-device USB time-set command) and define timezone/DST behavior before presenting the date as authoritative.
