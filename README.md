# RS-Key Display — Waveshare RP2350-LCD-1.47-B

Port RS-Key for Waveshare RP2350-LCD-1.47-B (172×320 ST7789V3, RP2350, 16 MiB flash). A/B are treated as connector variants with shared panel wiring.

## Source

The upstream RS-Key source is pinned as a Git submodule at upstream/RS-Key:

    git clone --recurse-submodules https://github.com/Alevpi/RS-Key-Display-No-touch.git
    cd RS-Key-Display-No-touch
    git checkout feature/rp2350-lcd-1.47b-clock-display
    git submodule update --init --recursive

Upstream license: AGPL-3.0-only. The root MIT license applies only to original top-level files and does not replace the upstream license.

## Automatic Windows clock synchronization

The RP2350 firmware accepts the host's Unix time and UTC offset through a vendor CTAPHID command on the FIDO interface. On Windows, the helper uses the native SetupAPI/HID interfaces; it does not depend on hidapi.

From the repository directory, install the per-user background watcher once:

    python scripts/sync-time.py --install-task

This copies the helper to the per-user LocalAppData\\RS-Key directory, registers a Task Scheduler job at user logon, and starts watching immediately. The watcher synchronizes once when the RS-Key FIDO USB interface appears, retries transient failures, and waits for the next reconnect after success. No manual clock-sync command is needed after setup.

To remove the watcher:

    python scripts/sync-time.py --uninstall-task

To synchronize the clock manually (for example, immediately after flashing), open **PowerShell as Administrator**, change to the repository directory, and run:

    python scripts/sync-time.py

PowerShell one-liner when already in the repository directory:

    python .\\scripts\\sync-time.py

The command sends the current Windows local time and UTC offset to the connected RS-Key. Keep the device connected during synchronization. A successful run prints `RS-Key time synchronized`.

The watcher is Windows-only at present. On other operating systems the one-shot command uses hidapi (python -m pip install hidapi).

## Project stages

1. Clock + display port for 172×320; upper 60% time/date, lower 40% RS-Key prompt area and «Нажмите на кнопку». Physical-button presence remains mandatory.
2. Connect actual RS-Key request and confirmation state to the lower display area without changing the security decision path.

Build status: **UF2 build successful** for the Waveshare RP2350-LCD-1.47-B. The latest firmware artifact is published by [GitHub Actions run 50594328126](https://github.com/Alevpi/RS-Key-Display-No-touch/actions/runs/50594328126). The firmware has been flashed and the display layout is accepted; hardware validation of the enlarged date and bold clock remains in progress. Do not flash an upstream display build for the 2.8-inch touch board onto this 1.47-inch target.
