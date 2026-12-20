#!/usr/bin/env python3
"""Apply the RP2350-LCD-1.47-B hardware port to the pinned RS-Key submodule."""
from pathlib import Path
import sys

root = Path(sys.argv[1])
main = root / "firmware/src/main.rs"
ui = root / "crates/rsk-ui/src/lib.rs"
panel = root / "firmware/src/display_panel.rs"
display = root / "firmware/src/display.rs"
cargo = root / "firmware/Cargo.toml"
presence = root / "firmware/src/presence.rs"
rd_presence = root / "crates/rsk-display/src/presence.rs"
rd_tests = root / "crates/rsk-display/src/presence_tests.rs"
rd_lib = root / "crates/rsk-display/src/lib.rs"

def replace_once(path: Path, old: str, new: str) -> None:
    data = path.read_text()
    count = data.count(old)
    if count != 1:
        raise SystemExit(f"{path}: expected exactly one match, found {count}: {old!r}")
    path.write_text(data.replace(old, new, 1))

def replace_n(path: Path, old: str, new: str, expected: int) -> None:
    data = path.read_text()
    count = data.count(old)
    if count != expected:
        raise SystemExit(f"{path}: expected {expected} matches, found {count}: {old!r}")
    path.write_text(data.replace(old, new))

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
replace_once(panel, "        self.command(0x11, &[]);",
    """        self.command(0x01, &[]);
        block_for(Duration::from_millis(150));
        self.command(0x11, &[]);
        block_for(Duration::from_millis(150));""")
# GP21 is PWM slice 2 channel B. The upstream helper only drove compare_a,
# which left this board's backlight permanently off despite a valid PWM pin.
replace_once(display, "    cfg.compare_a = duty.min(BL_TOP);",
    "    if crate::BUILD_DISPLAY_BL_PWM_CHANNEL == 0 {\n        cfg.compare_a = duty.min(BL_TOP);\n    } else {\n        cfg.compare_b = duty.min(BL_TOP);\n    }")
# Keep the renderer's 240px logical canvas, but clip transport writes to the
# 172px glass before adding the controller's +34 column offset. Out-of-range
# ST7789 addresses are ignored; sending 240px windows would corrupt row alignment.
replace_once(panel, "const PANEL_PIXEL_FORMAT_RGB565: u8 = 0x55;",
    "const PANEL_PIXEL_FORMAT_RGB565: u8 = 0x55;\nconst PANEL_ACTIVE_W: u16 = 172;")
replace_once(panel, "Size::new(rsk_ui::PANEL_W.into(), rsk_ui::PANEL_H.into())",
    "Size::new(PANEL_ACTIVE_W.into(), rsk_ui::PANEL_H.into())")
replace_once(panel,
    "    fn present_rect(&mut self, scene: &rsk_ui::scene::Scene, rect: rsk_ui::Rect) {",
    """    fn present_rect(&mut self, scene: &rsk_ui::scene::Scene, rect: rsk_ui::Rect) {
        if rect.x >= PANEL_ACTIVE_W {
            return;
        }
        let rect = rsk_ui::Rect::new(rect.x, rect.y, rect.w.min(PANEL_ACTIVE_W - rect.x), rect.h);""")
replace_once(panel, "|| point.x >= i32::from(rsk_ui::PANEL_W)",
    "|| point.x >= i32::from(PANEL_ACTIVE_W)")
replace_n(panel, "i32::from(rsk_ui::PANEL_W)", "i32::from(PANEL_ACTIVE_W)", 4)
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


# A touchless build keeps the original BOOTSEL ButtonWait security path.
replace_once(cargo, 'display = ["rsk-device/display", "dep:rsk-display", "dep:rsk-ui", "dep:rsk-bip39", "dep:rsk-slip39", "dep:embedded-graphics"]',
    'display = ["rsk-device/display", "dep:rsk-display", "dep:rsk-ui", "dep:rsk-bip39", "dep:rsk-slip39", "dep:embedded-graphics"]\ndisplay-bootsel = ["display"]')
replace_n(presence, '#[cfg(not(feature = "display"))]',
    '#[cfg(any(not(feature = "display"), feature = "display-bootsel"))]', 9)
replace_once(presence,
    """#[cfg(any(not(feature = "display"), feature = "display-bootsel"))]
pub type Presence = ButtonPresence;""",
    """#[cfg(not(feature = "display"))]
pub type Presence = ButtonPresence;""")
replace_n(presence,
    '#[cfg(all(not(feature = "no-touch"), not(feature = "display")))]',
    '#[cfg(all(not(feature = "no-touch"), any(not(feature = "display"), feature = "display-bootsel")))]', 6)
replace_once(presence,
    """#[cfg(feature = "display")]
pub type Presence = crate::display::TouchPresence;""",
    """#[cfg(all(feature = "display", not(feature = "display-bootsel")))]
pub type Presence = crate::display::TouchPresence;
#[cfg(feature = "display-bootsel")]
pub type Presence = DisplayButtonPresence;""")

replace_once(presence,
    """#[cfg(any(not(feature = "display"), feature = "display-bootsel"))]
impl ButtonPresence {""",
    """/// BOOTSEL confirmation with a trusted, read-only request card on the LCD.
#[cfg(feature = "display-bootsel")]
pub struct DisplayButtonPresence {
    button: ButtonPresence,
    screen: crate::display::TouchPresence,
}

#[cfg(feature = "display-bootsel")]
impl DisplayButtonPresence {
    pub fn new(button: ButtonPresence, screen: crate::display::TouchPresence) -> Self {
        Self { button, screen }
    }

    /// Preserve the standard key's typed-ticket click watcher.
    pub fn poll_pressed(&mut self) -> bool {
        self.button.poll_pressed()
    }

    /// The touchless panel cannot collect a host CCID secure PIN.
    /// Return Unsupported rather than fabricating a PIN or bypassing verification.
    pub fn collect_pin_titled(
        &mut self,
        _title: &'static str,
        _min_len: usize,
        _out: &mut [u8],
    ) -> rsk_sdk::PinEntry {
        rsk_sdk::PinEntry::Unsupported
    }
}

#[cfg(feature = "display-bootsel")]
impl rsk_sdk::UserPresence for DisplayButtonPresence {
    fn request(&mut self, confirm: rsk_sdk::Confirm<'_>) -> rsk_sdk::Presence {
        let Self { button, screen } = self;
        screen.run_button_prompt(&confirm, || {
            rsk_sdk::UserPresence::request(button, confirm)
        })
    }

    fn request_ceremony(&mut self, confirm: rsk_sdk::Confirm<'_>) -> rsk_sdk::Presence {
        let Self { button, screen } = self;
        screen.run_button_prompt(&confirm, || {
            rsk_sdk::UserPresence::request_ceremony(button, confirm)
        })
    }

    fn shows_confirm(&self) -> bool {
        true
    }

    fn uv_available(&self) -> bool {
        false
    }
}

#[cfg(any(not(feature = "display"), feature = "display-bootsel"))]
impl ButtonPresence {""")

replace_once(rd_presence, "use super::*;", "use super::*;\nuse embedded_graphics::Drawable;")

replace_once(rd_presence,
    """impl<'a, P, T, H> TouchPresence<'a, P, T, H>
where""",
    """fn draw_prompt_label<P: rsk_ui::scene::FrameTarget>(
    panel: &mut P,
    label: &Label,
    y: i32,
    color: Rgb565,
    head_ellipsis: bool,
    tail_ellipsis: bool,
) {
    let value = label.as_str();
    if value.is_empty() {
        return;
    }
    let font = &embedded_graphics::mono_font::ascii::FONT_6X10;
    let draw = |panel: &mut P, text: &str, x: i32, y: i32| {
        let style = embedded_graphics::mono_font::MonoTextStyle::new(font, color);
        let _ = embedded_graphics::text::Text::new(text, EgPoint::new(x, y), style).draw(panel);
    };
    let first_capacity = if head_ellipsis { 23 } else { 26 };
    let first_len = value.len().min(first_capacity);
    if head_ellipsis {
        draw(panel, "...", 8, y);
        draw(panel, &value[..first_len], 26, y);
    } else {
        draw(panel, &value[..first_len], 8, y);
    }
    let rest = &value[first_len..];
    if !rest.is_empty() || tail_ellipsis {
        let second_capacity = if tail_ellipsis { 22 } else { 26 };
        let second_len = rest.len().min(second_capacity);
        if second_len > 0 {
            draw(panel, &rest[..second_len], 8, y + 16);
        }
        if tail_ellipsis || second_len < rest.len() {
            draw(panel, "...", 146, y + 16);
        }
    }
}

impl<'a, P, T, H> TouchPresence<'a, P, T, H>
where""")
replace_once(rd_presence,
    """    pub fn new(ui: &'a RefCell<Ui<'a, P, T, H>>) -> Self {
        Self { ui }
    }""",
    """    pub fn new(ui: &'a RefCell<Ui<'a, P, T, H>>) -> Self {
        Self { ui }
    }

    /// Draw a compact request card and hold the panel borrow while the existing
    /// BOOTSEL ButtonWait runs, preventing the ambient task from repainting it.
    pub fn run_button_prompt<F>(
        &mut self,
        confirm: &Confirm<'_>,
        wait: F,
    ) -> rsk_sdk::Presence
    where
        F: FnOnce() -> rsk_sdk::Presence,
    {
        let mut ui = self.ui.borrow_mut();
        ui.wake();
        note_activity();
        let prompt = ConfirmPrompt::new(confirm.title, confirm.primary, confirm.secondary);
        let _ = ui.panel.clear(Rgb565::BLACK);

        let header = Label::clamp(b"RS-Key request");
        draw_prompt_label(&mut ui.panel, &header, 28, Rgb565::CYAN, false, false);
        let title = Label::clamp(prompt.title.as_bytes());
        draw_prompt_label(&mut ui.panel, &title, 60, Rgb565::WHITE, false, false);

        let site = Label::clamp(b"SITE");
        draw_prompt_label(&mut ui.panel, &site, 104, Rgb565::CYAN, false, false);
        draw_prompt_label(
            &mut ui.panel, &prompt.primary, 120, Rgb565::WHITE,
            prompt.primary.truncated, false
        );

        let account = Label::clamp(b"ACCOUNT");
        draw_prompt_label(&mut ui.panel, &account, 168, Rgb565::CYAN, false, false);
        draw_prompt_label(
            &mut ui.panel, &prompt.secondary, 184, Rgb565::WHITE,
            false, prompt.secondary.truncated
        );

        let action = Label::clamp(b"Press BOOTSEL");
        draw_prompt_label(&mut ui.panel, &action, 280, Rgb565::YELLOW, false, false);
        let hint = Label::clamp(b"to confirm");
        draw_prompt_label(&mut ui.panel, &hint, 296, Rgb565::YELLOW, false, false);
        ui.shown = None;
        wait()
    }""")
replace_once(rd_tests,
    """#[test]
fn a_deny_tap_is_a_real_decline() {""",
    """#[test]
fn bootsel_request_card_draws_before_the_physical_wait() {
    let env = Env::new();
    let ui = prompt(&env, Pad::idle(), 500);
    let mut screen = TouchPresence::new(&ui);
    let confirm = sign_in();
    let mut waited = false;
    let got = screen.run_button_prompt(&confirm, || {
        waited = true;
        rsk_sdk::Presence::Confirmed
    });
    assert!(waited);
    assert_eq!(got, rsk_sdk::Presence::Confirmed);
    let u = ui.borrow();
    let glass = rsk_ui::Rect { x: 0, y: 0, w: 172, h: 320 };
    assert!(u.panel.area_pixels(glass).iter().any(|&pixel| pixel != Rgb565::BLACK));
}

#[test]
fn a_deny_tap_is_a_real_decline() {""")

replace_once(main,
    """#[cfg(not(feature = "display"))]
use presence::ButtonPresence;""",
    """#[cfg(any(not(feature = "display"), feature = "display-bootsel"))]
use presence::ButtonPresence;""")
replace_once(main,
    """    #[cfg(feature = "display")]
    let presence_ref = PRESENCE.init(RefCell::new(display::TouchPresence::new(display_ui)));""",
    """    #[cfg(feature = "display-bootsel")]
    let presence_ref = {
        let button = ButtonPresence::new_bootsel(p.BOOTSEL);
        let screen = display::TouchPresence::new(display_ui);
        PRESENCE.init(RefCell::new(presence::DisplayButtonPresence::new(button, screen)))
    };
    #[cfg(all(feature = "display", not(feature = "display-bootsel")))]
    let presence_ref = PRESENCE.init(RefCell::new(display::TouchPresence::new(display_ui)));""")

# This board has no touch or wake key. Never blank the panel; auto-lock still
# uses DEFAULT_SLEEP_MS through lock_after_ms(0), so security locking remains on.
replace_once(rd_lib, "static SLEEP_TIMEOUT_MS: AtomicU32 = AtomicU32::new(DEFAULT_SLEEP_MS);",
    "static SLEEP_TIMEOUT_MS: AtomicU32 = AtomicU32::new(0);")
replace_once(rd_lib, "SLEEP_TIMEOUT_MS.store(dcfg.sleep_secs as u32 * 1000, Ordering::Relaxed);",
    "SLEEP_TIMEOUT_MS.store(0, Ordering::Relaxed);")

# This panel has no touch keypad: suppress the optional PIN onboarding, but
# retain an existing device-PIN lock and fail closed if that lock is active.
replace_once(rd_lib, "let onboarding = !locked && !dcfg.pin_declined;",
    "let onboarding = false;")
replace_once(rd_presence,
    """        let mut ui = self.ui.borrow_mut();
        ui.wake();
        note_activity();""",
    """        let mut ui = self.ui.borrow_mut();
        ui.wake();
        if ui.locked {
            let _ = rsk_ui::render(&mut ui.frame(), &Screen::Locked);
            ui.shown = None;
            return rsk_sdk::Presence::Timeout;
        }
        note_activity();""")


# Replace the touch-board Home/menu as the ambient surface with a read-only
# clock/status dashboard. No touchscreen exists on the 1.47-B, so the ambient
# loop must not expose menu navigation. Until host wall-clock sync is wired,
# explicitly show an unsynchronized clock rather than presenting uptime as time.
status = root / "crates/rsk-display/src/status.rs"
replace_once(status, "use super::power::BREATHE_TICKS;", """use super::power::BREATHE_TICKS;
use embedded_graphics::Drawable;
use embedded_graphics::draw_target::DrawTarget;
use embedded_graphics::geometry::OriginDimensions;
use embedded_graphics::prelude::Primitive;
use embedded_graphics::Pixel;
use embedded_graphics::mono_font::{ascii::{FONT_6X10, FONT_8X13}, MonoTextStyle};
use embedded_graphics::primitives::{PrimitiveStyle, Rectangle};
use embedded_graphics::text::Text;

struct Scale2x<'a, P> {
    target: &'a mut P,
}

impl<P> OriginDimensions for Scale2x<'_, P>
where
    P: DrawTarget<Color = Rgb565> + OriginDimensions,
{
    fn size(&self) -> embedded_graphics::geometry::Size {
        let size = self.target.size();
        embedded_graphics::geometry::Size::new(
            size.width.saturating_mul(2),
            size.height.saturating_mul(2),
        )
    }
}

impl<P> DrawTarget for Scale2x<'_, P>
where
    P: DrawTarget<Color = Rgb565> + OriginDimensions,
{
    type Color = Rgb565;
    type Error = P::Error;

    fn draw_iter<I>(&mut self, pixels: I) -> Result<(), Self::Error>
    where
        I: IntoIterator<Item = Pixel<Rgb565>>,
    {
        for Pixel(point, color) in pixels {
            let area = Rectangle::new(
                EgPoint::new(point.x * 2, point.y * 2),
                embedded_graphics::geometry::Size::new(2, 2),
            );
            self.target.fill_solid(&area, color)?;
        }
        Ok(())
    }
}
""")
replace_n(status,
    """impl<'a, P, T, H> Ui<'a, P, T, H>
where
    P: rsk_ui::scene::FrameTarget,""",
    """impl<'a, P, T, H> Ui<'a, P, T, H>
where
    P: rsk_ui::scene::FrameTarget + OriginDimensions,""", 2)

replace_once(status,
    """impl<'a, P, T, H, S, R> Local<'_, 'a, P, T, H, S, R>
where
    P: rsk_ui::scene::FrameTarget,""",
    """impl<'a, P, T, H, S, R> Local<'_, 'a, P, T, H, S, R>
where
    P: rsk_ui::scene::FrameTarget + OriginDimensions,""")

replace_once(status,
    """    fn paint(&mut self, screen: Screen) {
        if let (Some(Screen::Home(previous)), Screen::Home(next)) = (self.shown, screen) {
            // Home owns stable status/nav chrome. A typed component repaint avoids
            // rebuilding it when only the status card or activity body changed.
            let _ = rsk_ui::render_home_change(&mut self.damage_frame(), &previous, &next);
        } else {
            let _ = rsk_ui::render(&mut self.frame(), &screen);
        }
        self.shown = Some(screen);
    }""",
    """fn draw_clock_digit<Q: DrawTarget<Color = Rgb565>>(
    panel: &mut Q, digit: u8, x: i32, y: i32, color: Rgb565,
) {
    const SEGMENTS: [u8; 10] = [
        0b0111111, 0b0000110, 0b1011011, 0b1001111, 0b1100110,
        0b1101101, 0b1111101, 0b0000111, 0b1111111, 0b1101111,
    ];
    // Eight-pixel strokes give the clock digits a semibold appearance.
    const RECTS: [(i32, i32, u32, u32); 7] = [
        (5, 0, 26, 8), (28, 6, 8, 24), (28, 36, 8, 24),
        (5, 58, 26, 8), (0, 36, 8, 24), (0, 6, 8, 24), (5, 29, 26, 8),
    ];
    let mask = SEGMENTS[digit as usize];
    for (index, (dx, dy, width, height)) in RECTS.iter().copied().enumerate() {
        if mask & (1 << index) != 0 {
            let rect = Rectangle::new(EgPoint::new(x + dx, y + dy), embedded_graphics::geometry::Size::new(width, height));
            let _ = rect.into_styled(PrimitiveStyle::with_fill(color)).draw(panel);
        }
    }
}

fn draw_clock_time<Q: DrawTarget<Color = Rgb565>>(panel: &mut Q, hour: u8, minute: u8) {
    let digits = [hour / 10, hour % 10, minute / 10, minute % 10];
    let starts = [2, 43, 91, 132];
    for index in 0..4 {
        Self::draw_clock_digit(panel, digits[index], starts[index], 66, Rgb565::CYAN);
    }
    let dot = PrimitiveStyle::with_fill(Rgb565::CYAN);
    for y in [86, 111] {
        let _ = Rectangle::new(EgPoint::new(83, y), embedded_graphics::geometry::Size::new(6, 6)).into_styled(dot).draw(panel);
    }
}

    fn paint(&mut self, screen: Screen) {
        let kind = match screen {
            Screen::Home(view) => view.status,
            _ => StatusKind::Boot,
        };
        let _ = self.panel.clear(Rgb565::BLACK);
        let style = MonoTextStyle::new(&FONT_6X10, Rgb565::WHITE);
        let accent = MonoTextStyle::new(&FONT_6X10, Rgb565::CYAN);
        let yellow = MonoTextStyle::new(&FONT_6X10, Rgb565::YELLOW);
        let large = MonoTextStyle::new(&FONT_8X13, Rgb565::WHITE);
        let _ = Text::new("RS-KEY", EgPoint::new(8, 20), accent).draw(&mut self.panel);
        let _ = Text::new("LOCAL TIME", EgPoint::new(8, 44), accent).draw(&mut self.panel);
        if let Some((_year, _month, _day, hour, minute, second)) = super::clock::local_components() {
            Self::draw_clock_time(&mut self.panel, hour, minute);
            let seconds = [b'0' + second / 10, b'0' + second % 10];
            let seconds = core::str::from_utf8(&seconds).unwrap_or("--");
            let _ = Text::new("SEC", EgPoint::new(64, 151), accent).draw(&mut self.panel);
            let _ = Text::new(seconds, EgPoint::new(91, 151), large).draw(&mut self.panel);
            let mut date = [b'0'; 10];
            date[0] = b'0' + ((_year / 1000) % 10) as u8;
            date[1] = b'0' + ((_year / 100) % 10) as u8;
            date[2] = b'0' + ((_year / 10) % 10) as u8;
            date[3] = b'0' + (_year % 10) as u8; date[4] = b'-';
            date[5] = b'0' + _month / 10; date[6] = b'0' + _month % 10; date[7] = b'-';
            date[8] = b'0' + _day / 10; date[9] = b'0' + _day % 10;
            let d = core::str::from_utf8(&date).unwrap_or("---- -- --");
            // Render the existing 8x13 glyphs through a 2x pixel target: the
            // date becomes exactly 16x26 per character and remains centered.
            let mut scaled = Scale2x { target: &mut self.panel };
            let _ = Text::new(d, EgPoint::new(3, 97), large).draw(&mut scaled);
        } else {
            let _ = Text::new("--:--", EgPoint::new(55, 105), large).draw(&mut self.panel);
            let _ = Text::new("NOT SYNCED", EgPoint::new(48, 151), style).draw(&mut self.panel);
        }
        let _ = embedded_graphics::primitives::Line::new(
            EgPoint::new(8, 207), EgPoint::new(164, 207)
        ).into_styled(embedded_graphics::primitives::PrimitiveStyle::with_stroke(Rgb565::CYAN, 1)).draw(&mut self.panel);
        let _ = Text::new("RS-KEY STATUS", EgPoint::new(8, 230), accent).draw(&mut self.panel);
        let status = match kind {
            StatusKind::Idle => "READY",
            StatusKind::Processing => "WORKING",
            StatusKind::Touch => "WAITING FOR BUTTON",
            StatusKind::Boot => "STARTING",
        };
        let _ = Text::new(status, EgPoint::new(8, 252), large).draw(&mut self.panel);
        let _ = Text::new("FIDO2 SECURITY ACTIVE", EgPoint::new(8, 278), style).draw(&mut self.panel);
        let _ = Text::new("PRESS BOOTSEL TO CONFIRM", EgPoint::new(8, 306), yellow).draw(&mut self.panel);
        self.shown = Some(screen);
    }""")
replace_once(status,
    """                let local_input = quiet_over && {
                    let kind = u.ambient_repaint(tick, &mut spin, &mut breathe);
                    u.handle_local_input(kind)
                };""",
    """                let _ = quiet_over;
                let _kind = u.ambient_repaint(tick, &mut spin, &mut breathe);
                // No touch controller is fitted. The dashboard is informational;
                // all approvals continue through the physical BOOTSEL path.
                let local_input = false;""")


# Host clock synchronization uses an existing CTAPHID vendor-command lane.
# It adds no USB interface and leaves the standard FIDO/CCID descriptors intact.
clock = root / "crates/rsk-display/src/clock.rs"
clock.write_text(r'''// SPDX-License-Identifier: AGPL-3.0-only
// Host-synchronized wall clock; monotonic time keeps it running between USB syncs.
use core::sync::atomic::{AtomicU32, Ordering};
use embassy_time::Instant;

static SEQ: AtomicU32 = AtomicU32::new(0);
static UNIX_LO: AtomicU32 = AtomicU32::new(0);
static UNIX_HI: AtomicU32 = AtomicU32::new(0);
static TZ_OFFSET: AtomicU32 = AtomicU32::new(0);
static BASE_MS: AtomicU32 = AtomicU32::new(0);

/// Payload: Unix seconds (u64 LE), local UTC offset in seconds (i32 LE).
/// Refuse malformed or implausible dates; never display uptime as civil time.
pub fn set_host_time(data: &[u8]) -> bool {
    if data.len() != 12 { return false; }
    let mut sec = [0u8; 8];
    sec.copy_from_slice(&data[..8]);
    let unix = u64::from_le_bytes(sec);
    let mut tz = [0u8; 4];
    tz.copy_from_slice(&data[8..12]);
    let offset = i32::from_le_bytes(tz);
    if !(1_704_067_200..4_102_444_800).contains(&unix) || !(-50_400..=50_400).contains(&offset) {
        return false;
    }
    SEQ.fetch_add(1, Ordering::AcqRel);
    UNIX_LO.store(unix as u32, Ordering::Relaxed);
    UNIX_HI.store((unix >> 32) as u32, Ordering::Relaxed);
    TZ_OFFSET.store(offset as u32, Ordering::Relaxed);
    BASE_MS.store(Instant::now().as_millis() as u32, Ordering::Relaxed);
    SEQ.fetch_add(1, Ordering::Release);
    true
}

/// Local civil components (year, month, day, hour, minute, second).
pub fn local_components() -> Option<(u16, u8, u8, u8, u8, u8)> {
    let (unix, offset, base) = loop {
        let before = SEQ.load(Ordering::Acquire);
        if before == 0 { return None; }
        if before & 1 != 0 { continue; }
        let lo = UNIX_LO.load(Ordering::Relaxed) as u64;
        let hi = UNIX_HI.load(Ordering::Relaxed) as u64;
        let tz = TZ_OFFSET.load(Ordering::Relaxed) as i32;
        let base = BASE_MS.load(Ordering::Relaxed);
        if before == SEQ.load(Ordering::Acquire) {
            break (((hi << 32) | lo), tz, base);
        }
    };
    let elapsed = (Instant::now().as_millis() as u32).wrapping_sub(base) as u64 / 1000;
    let local = (unix as i64).saturating_add(elapsed as i64).saturating_add(offset as i64);
    if local < 0 { return None; }
    let days = local / 86_400;
    let sod = (local % 86_400) as u32;
    // Howard Hinnant's proleptic-Gregorian civil_from_days, epoch 1970-01-01.
    let z = days + 719_468;
    let era = z / 146_097;
    let doe = z - era * 146_097;
    let yoe = (doe - doe/1460 + doe/36_524 - doe/146_096) / 365;
    let mut year = yoe + era * 400;
    let doy = doe - (365*yoe + yoe/4 - yoe/100);
    let mp = (5*doy + 2) / 153;
    let day = doy - (153*mp+2)/5 + 1;
    let month = mp + if mp < 10 { 3 } else { -9 };
    year += if month <= 2 { 1 } else { 0 };
    if !(0..=9999).contains(&year) { return None; }
    Some((year as u16, month as u8, day as u8,
        (sod/3600) as u8, ((sod%3600)/60) as u8, (sod%60) as u8))
}
''')

replace_once(rd_lib, "mod applets;", "pub mod clock;\nmod applets;")
replace_once(rd_lib, "pub use gates::piv_ref_title;", "pub use clock::set_host_time;\npub use gates::piv_ref_title;")

# Route the reserved logical CTAPHID vendor command 0x7e to the clock parser.
# Other management vendor commands retain their existing handler unchanged.
replace_once(root / "firmware/src/worker.rs",
'''                    Kind::Vendor => {
                        *vendor_ok = true;
                        match self.ccid.ctap_mgmt(*vcmd, &req[..*req_len]) {
                            Some(b) => b,
                            None => {
                                *vendor_ok = false;
                                &[]
                            }
                        }
                    }''',
'''                    Kind::Vendor => {
                        #[cfg(feature = "display-bootsel")]
                        if *vcmd == 0x5e {
                            *vendor_ok = rsk_display::set_host_time(&req[..*req_len]);
                            &[]
                        } else {
                            *vendor_ok = true;
                            match self.ccid.ctap_mgmt(*vcmd, &req[..*req_len]) {
                                Some(b) => b,
                                None => { *vendor_ok = false; &[] }
                            }
                        }
                        #[cfg(not(feature = "display-bootsel"))]
                        {
                            *vendor_ok = true;
                            match self.ccid.ctap_mgmt(*vcmd, &req[..*req_len]) {
                                Some(b) => b,
                                None => { *vendor_ok = false; &[] }
                            }
                        }
                    }''')

# The ambient loop repaints the read-only dashboard once per second; all status
# transitions still repaint immediately.
replace_once(status,
'''        if self.shown != Some(screen) {
            let new_surface = !same_surface(self.shown, screen);
            self.paint(screen);''',
'''        if self.shown != Some(screen) || tick.is_multiple_of(10) {
            let new_surface = !same_surface(self.shown, screen);
            self.paint(screen);''')
print("Applied RP2350-LCD-1.47-B pin ownership, backlight PWM, ST7789 init, active-area clipping and 24 MHz PIO.")
