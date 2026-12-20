# RS-Key Display — Waveshare RP2350-LCD-1.47-B

**English** | [Русский](#русский)

A display-focused port of [RS-Key](https://github.com/TheMaxMur/RS-Key) for the **Waveshare RP2350-LCD-1.47-B** development board.

- **MCU:** Raspberry Pi RP2350
- **Display:** 1.47-inch ST7789V3, 172 × 320 pixels, portrait
- **Flash:** 16 MiB
- **Board variants:** 1.47-A and 1.47-B use the same display electronics and pinout; A/B identify connector variants.
- **Input:** no touchscreen. Physical BOOTSEL button is retained for confirmation.

## Current status

- [x] Board-specific display port and LCD initialization.
- [x] Clock and date dashboard.
- [x] Enlarged date and bold clock digits.
- [x] RS-Key status / confirmation area on the display.
- [x] Host-to-device clock synchronization over the FIDO HID interface.
- [x] Successful GitHub Actions UF2 build; the firmware has been flashed to the board.
- [ ] Verify the enlarged date and bold clock appearance on the physical display; continue hardware/UI refinement.

The display is informational. **The original physical-button confirmation/security flow is preserved.** This project does not enable the upstream `no-touch` feature and does not replace or bypass FIDO2 confirmation.

## Firmware

The firmware is built by GitHub Actions for the `feature/rp2350-lcd-1.47b-clock-display` branch.

- [Build workflow and UF2 artifacts](https://github.com/Alevpi/RS-Key-Display-No-touch/actions/workflows/rp2350-lcd-1.47-b.yml)
- [Source branch](https://github.com/Alevpi/RS-Key-Display-No-touch/tree/feature/rp2350-lcd-1.47b-clock-display)

Download the latest successful `rs-key-rp2350-lcd-1.47-b` artifact from the workflow run, extract the archive, and flash `combined.uf2` to the board using BOOTSEL / picotool. Do not use firmware built for the 2.8-inch touchscreen board.

## Clock synchronization (Windows)

The RP2350 does not have a battery-backed real-time clock. The host computer supplies the current local time and UTC offset through a vendor CTAPHID command on the RS-Key FIDO interface.

Run **PowerShell as Administrator** with the board connected.

The complete script is included in this repository: [`scripts/sync-time.py`](scripts/sync-time.py). It is a standalone Python file; no separate download or hidden attachment is required.

One-time manual synchronization, from the repository directory:

```powershell
python .\scripts\sync-time.py
```

To install the automatic watcher at Windows logon:

```powershell
python .\scripts\sync-time.py --install-task
```

The watcher starts immediately and monitors the RS-Key USB interface, synchronizing when the device becomes available. To remove the scheduled task:

```powershell
python .\scripts\sync-time.py --uninstall-task
```

The Windows helper uses native SetupAPI/HID access. On modern Windows, direct access to the FIDO HID interface requires an elevated PowerShell session. The one-shot command can be run again after flashing or reconnecting the board.

## Build from source

Clone this repository with its pinned upstream submodule:

```bash
git clone --recurse-submodules https://github.com/Alevpi/RS-Key-Display-No-touch.git
cd RS-Key-Display-No-touch
git checkout feature/rp2350-lcd-1.47b-clock-display
git submodule update --init --recursive
```

The CI workflow applies the board-specific patch to the pinned upstream source and builds Secure + Non-secure UF2 images. The upstream RS-Key source is included as a Git submodule; its license remains applicable. The root MIT license applies only to original top-level files and does not replace the upstream license.

---

## Русский

Порт проекта [RS-Key](https://github.com/TheMaxMur/RS-Key) с экранным интерфейсом для платы **Waveshare RP2350-LCD-1.47-B**.

- **Микроконтроллер:** Raspberry Pi RP2350
- **Дисплей:** 1,47″ ST7789V3, 172 × 320 пикселей, портретная ориентация
- **Flash-память:** 16 МиБ
- **Варианты платы:** 1.47-A и 1.47-B имеют одинаковую электронику дисплея и распиновку; буквы A/B обозначают варианты разъёма.
- **Ввод:** сенсорного экрана нет. Для подтверждения сохраняется физическая кнопка BOOTSEL.

## Текущий статус

- [x] Адаптация дисплея и инициализации LCD под эту плату.
- [x] Экран часов и даты.
- [x] Увеличенный вдвое шрифт даты и полужирные цифры часов.
- [x] Область состояния RS-Key и подтверждения на экране.
- [x] Синхронизация времени с компьютера через интерфейс FIDO HID.
- [x] Успешная сборка UF2 в GitHub Actions; прошивка загружена на плату.
- [ ] Проверить отображение увеличенной даты и полужирных часов на физическом дисплее; продолжить проверку и доработку интерфейса.

Экран отображает информацию. **Исходный механизм подтверждения физической кнопкой и безопасность FIDO2 сохранены.** Функция upstream `no-touch` не включается; проект не обходит и не подменяет подтверждение FIDO2.

## Прошивка

Сборка выполняется GitHub Actions из ветки `feature/rp2350-lcd-1.47b-clock-display`.

- [Сборки и готовые UF2](https://github.com/Alevpi/RS-Key-Display-No-touch/actions/workflows/rp2350-lcd-1.47-b.yml)
- [Исходный код рабочей ветки](https://github.com/Alevpi/RS-Key-Display-No-touch/tree/feature/rp2350-lcd-1.47b-clock-display)

Открой последнюю успешную сборку, скачай артефакт `rs-key-rp2350-lcd-1.47-b`, распакуй архив и прошей файл `combined.uf2` через BOOTSEL / picotool. Не используй прошивки, собранные для платы с сенсорным дисплеем 2,8″.

## Синхронизация времени (Windows)

У RP2350 нет часов реального времени с резервным питанием. Компьютер передаёт плате местное время и смещение относительно UTC через vendor-команду CTAPHID интерфейса RS-Key.

Подключи плату и открой **PowerShell от имени администратора**.

Полный исходный код скрипта находится прямо в репозитории: [`scripts/sync-time.py`](scripts/sync-time.py). Это обычный файл Python, его не нужно отдельно искать или скачивать.

Однократная ручная синхронизация из каталога репозитория:

```powershell
python .\scripts\sync-time.py
```

Установка автоматического наблюдателя, запускаемого при входе в Windows:

```powershell
python .\scripts\sync-time.py --install-task
```

Наблюдатель запускается сразу и отслеживает USB-интерфейс RS-Key, выполняя синхронизацию при появлении устройства. Удаление задачи:

```powershell
python .\scripts\sync-time.py --uninstall-task
```

В Windows скрипт использует нативные SetupAPI/HID-интерфейсы. В современных версиях Windows прямой доступ к FIDO HID требует запуска PowerShell с повышенными правами. После прошивки или переподключения платы синхронизацию можно выполнить повторно той же однострочной командой.

## Сборка из исходного кода

Клонирование репозитория вместе с закреплённым upstream-субмодулем:

```bash
git clone --recurse-submodules https://github.com/Alevpi/RS-Key-Display-No-touch.git
cd RS-Key-Display-No-touch
git checkout feature/rp2350-lcd-1.47b-clock-display
git submodule update --init --recursive
```

CI применяет аппаратный патч к закреплённой версии исходников и собирает Secure + Non-secure UF2. Исходный RS-Key подключён как Git submodule, поэтому на него продолжает распространяться его собственная лицензия. Корневая лицензия MIT относится только к оригинальным файлам верхнего уровня и не заменяет лицензию upstream.

---

**Repository:** [Alevpi/RS-Key-Display-No-touch](https://github.com/Alevpi/RS-Key-Display-No-touch) · **Target:** Waveshare RP2350-LCD-1.47-A/B
