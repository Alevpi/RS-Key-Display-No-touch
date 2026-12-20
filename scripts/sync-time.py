#!/usr/bin/env python3
"""Synchronize the RS-Key RP2350-LCD-1.47-B clock over FIDO CTAPHID.

Windows uses the native SetupAPI + HID handle because hidapi on Windows may
hide the Microsoft FIDO collection. Other platforms use hidapi.

Examples:
  python scripts/sync-time.py                 # synchronize once
  python scripts/sync-time.py --watch         # watch USB arrivals
  python scripts/sync-time.py --install-task  # install Windows logon task
  python scripts/sync-time.py --uninstall-task
"""
from __future__ import annotations

import argparse
import datetime as dt
import secrets
import struct
import sys
import time

REPORT_SIZE = 64
CID_BROADCAST = 0xFFFFFFFF
CTAPHID_INIT = 0x86
CTAPHID_VENDOR_CLOCK = 0xDE  # vendor command 0x5e
CTAPHID_ERROR = 0xBF
VID = 0x1209
PID = 0xF1D2
WINDOWS_TASK_NAME = "RS-Key-Clock-Sync"


def report(cid: int, command: int, payload: bytes) -> bytes:
    if len(payload) > 57:
        raise ValueError("CTAPHID initial frame payload too large")
    frame = cid.to_bytes(4, "little") + bytes([command]) + len(payload).to_bytes(2, "big") + payload
    return frame.ljust(REPORT_SIZE, b"\0")


def clock_payload() -> tuple[bytes, dt.datetime, int]:
    now = dt.datetime.now().astimezone()
    offset = now.utcoffset()
    offset_seconds = int(offset.total_seconds()) if offset else 0
    return struct.pack("<Qi", int(now.timestamp()), offset_seconds), now, offset_seconds


def synchronize_transport(write_frame, read_frame) -> None:
    nonce = secrets.token_bytes(8)
    write_frame(report(CID_BROADCAST, CTAPHID_INIT, nonce))
    frame = read_frame()
    cid = int.from_bytes(frame[:4], "little")
    command = frame[4]
    length = int.from_bytes(frame[5:7], "big")
    payload = frame[7:7 + length]
    if command == CTAPHID_ERROR:
        raise RuntimeError(f"CTAPHID INIT rejected: {payload.hex()}")
    if command != CTAPHID_INIT or len(payload) < 12 or payload[:8] != nonce:
        raise RuntimeError("Unexpected CTAPHID INIT response")
    channel = int.from_bytes(payload[8:12], "little")

    body, now, offset_seconds = clock_payload()
    write_frame(report(channel, CTAPHID_VENDOR_CLOCK, body))
    response = read_frame()
    response_cid = int.from_bytes(response[:4], "little")
    response_cmd = response[4]
    response_len = int.from_bytes(response[5:7], "big")
    response_body = response[7:7 + response_len]
    if response_cid != channel:
        raise RuntimeError("Clock-sync response arrived on an unexpected channel")
    if response_cmd == CTAPHID_ERROR:
        code = response_body[0] if response_body else -1
        raise RuntimeError(f"RS-Key rejected clock synchronization (CTAPHID error 0x{code:02x})")
    if response_cmd != CTAPHID_VENDOR_CLOCK or response_len != 0:
        raise RuntimeError("Unexpected response to clock synchronization")
    print(f"RS-Key time synchronized: {now.strftime('%Y-%m-%d %H:%M:%S %Z')} "
          f"(UTC offset {offset_seconds:+d} s)", flush=True)


# ------------------------------- Windows HID -------------------------------

def windows_hid_paths() -> list[str]:
    """Enumerate present FIDO HID interfaces using the same SetupAPI layout as python-fido2."""
    import ctypes
    from ctypes import wintypes

    class GUID(ctypes.Structure):
        _fields_ = [("Data1", wintypes.DWORD), ("Data2", wintypes.WORD),
                    ("Data3", wintypes.WORD), ("Data4", ctypes.c_ubyte * 8)]

    # SetupAPI uses different packing on 32-bit and 64-bit Windows.
    setupapi_pack = 8 if ctypes.sizeof(ctypes.c_void_p) == 8 else 1

    class SP_DEVICE_INTERFACE_DATA(ctypes.Structure):
        _pack_ = setupapi_pack
        _fields_ = [("cbSize", wintypes.DWORD), ("InterfaceClassGuid", GUID),
                    ("Flags", wintypes.DWORD), ("Reserved", ctypes.POINTER(ctypes.c_ulong))]

    class SP_DEVICE_INTERFACE_DETAIL_DATA_A(ctypes.Structure):
        _pack_ = setupapi_pack
        _fields_ = [("cbSize", wintypes.DWORD), ("DevicePath", ctypes.c_byte * 1)]

    hid = ctypes.WinDLL("hid", use_last_error=True)
    setup = ctypes.WinDLL("setupapi", use_last_error=True)
    get_hid_guid = hid.HidD_GetHidGuid
    get_hid_guid.argtypes = [ctypes.POINTER(GUID)]
    get_hid_guid.restype = None
    guid = GUID()
    get_hid_guid(ctypes.byref(guid))

    get_class_devs = setup.SetupDiGetClassDevsA
    get_class_devs.argtypes = [ctypes.POINTER(GUID), ctypes.c_char_p,
                               wintypes.HWND, wintypes.DWORD]
    get_class_devs.restype = ctypes.c_void_p
    enum_interfaces = setup.SetupDiEnumDeviceInterfaces
    enum_interfaces.argtypes = [ctypes.c_void_p, ctypes.c_void_p,
                                ctypes.POINTER(GUID), wintypes.DWORD,
                                ctypes.POINTER(SP_DEVICE_INTERFACE_DATA)]
    enum_interfaces.restype = wintypes.BOOL
    get_detail = setup.SetupDiGetDeviceInterfaceDetailA
    get_detail.argtypes = [ctypes.c_void_p, ctypes.POINTER(SP_DEVICE_INTERFACE_DATA),
                           ctypes.c_void_p, wintypes.DWORD,
                           ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p]
    get_detail.restype = wintypes.BOOL
    destroy = setup.SetupDiDestroyDeviceInfoList
    destroy.argtypes = [ctypes.c_void_p]
    destroy.restype = wintypes.BOOL

    info = get_class_devs(ctypes.byref(guid), None, None, 0x12)  # PRESENT | DEVICEINTERFACE
    invalid = ctypes.c_void_p(-1).value
    if info in (None, invalid):
        raise OSError(ctypes.get_last_error(), "SetupDiGetClassDevsA failed")

    found: list[str] = []
    try:
        index = 0
        while True:
            interface = SP_DEVICE_INTERFACE_DATA()
            interface.cbSize = ctypes.sizeof(SP_DEVICE_INTERFACE_DATA)
            if not enum_interfaces(info, None, ctypes.byref(guid), index, ctypes.byref(interface)):
                error = ctypes.get_last_error()
                if error == 259:  # ERROR_NO_MORE_ITEMS
                    break
                raise OSError(error, "SetupDiEnumDeviceInterfaces failed")

            required = wintypes.DWORD()
            ctypes.set_last_error(0)
            first_ok = get_detail(info, ctypes.byref(interface), None, 0,
                                  ctypes.byref(required), None)
            first_error = ctypes.get_last_error()
            if first_ok or first_error != 122:  # ERROR_INSUFFICIENT_BUFFER is expected
                if not required.value:
                    index += 1
                    continue
                if not first_ok and first_error not in (0, 122):
                    raise OSError(first_error, "SetupDiGetDeviceInterfaceDetailA(size) failed")

            if required.value:
                buffer = ctypes.create_string_buffer(required.value)
                detail = SP_DEVICE_INTERFACE_DETAIL_DATA_A.from_buffer(buffer)
                detail.cbSize = ctypes.sizeof(SP_DEVICE_INTERFACE_DETAIL_DATA_A)
                if get_detail(info, ctypes.byref(interface), ctypes.byref(detail),
                              required.value, ctypes.byref(required), None):
                    raw_path = ctypes.string_at(ctypes.addressof(buffer) + ctypes.sizeof(wintypes.DWORD))
                    path = raw_path.decode("mbcs")
                    low = path.lower()
                    if f"vid_{VID:04x}&pid_{PID:04x}" in low and "&mi_01" in low:
                        found.append(path)
            index += 1
    finally:
        destroy(info)
    return found

def windows_synchronize(path: str) -> None:
    import ctypes
    from ctypes import wintypes

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    create_file = kernel.CreateFileW
    create_file.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                            ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD,
                            ctypes.c_void_p]
    create_file.restype = ctypes.c_void_p
    handle = create_file(path, 0xC0000000, 3, None, 3, 0, None)  # GENERIC RW, shared, OPEN_EXISTING
    if handle in (None, ctypes.c_void_p(-1).value):
        error = ctypes.get_last_error()
        if error == 5:
            raise PermissionError(
                error,
                "Windows restricts direct FIDO HID access on modern Windows; "
                "run this script from an elevated PowerShell (Run as Administrator).",
                path,
            )
        raise OSError(error, ctypes.FormatError(error), path)

    write_file = kernel.WriteFile
    write_file.argtypes = [ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD,
                           ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p]
    write_file.restype = wintypes.BOOL
    read_file = kernel.ReadFile
    read_file.argtypes = write_file.argtypes
    read_file.restype = wintypes.BOOL
    close_handle = kernel.CloseHandle
    close_handle.argtypes = [ctypes.c_void_p]
    close_handle.restype = wintypes.BOOL

    def write_frame(frame: bytes) -> None:
        packet = ctypes.create_string_buffer(b"\0" + frame)
        transferred = wintypes.DWORD()
        if not write_file(handle, packet, REPORT_SIZE + 1, ctypes.byref(transferred), None):
            error = ctypes.get_last_error()
            raise OSError(error, ctypes.FormatError(error), "WriteFile")
        if transferred.value != REPORT_SIZE + 1:
            raise OSError(f"Short HID write: {transferred.value} bytes")

    def read_frame() -> bytes:
        packet = ctypes.create_string_buffer(REPORT_SIZE + 1)
        transferred = wintypes.DWORD()
        if not read_file(handle, packet, REPORT_SIZE + 1, ctypes.byref(transferred), None):
            error = ctypes.get_last_error()
            raise OSError(error, ctypes.FormatError(error), "ReadFile")
        if transferred.value != REPORT_SIZE + 1:
            raise OSError(f"Short HID read: {transferred.value} bytes")
        data = packet.raw
        if data[0] != 0:
            raise RuntimeError(f"Unexpected HID report ID: {data[0]}")
        return data[1:]

    try:
        synchronize_transport(write_frame, read_frame)
    finally:
        close_handle(handle)


# ------------------------------- Other OSes --------------------------------

def hidapi_synchronize() -> None:
    try:
        import hid
    except ImportError as exc:
        raise SystemExit("Install hidapi on this platform: python -m pip install hidapi") from exc
    devices = [item for item in hid.enumerate(VID, PID)
               if item.get("usage_page") == 0xF1D0]
    if not devices:
        raise RuntimeError("FIDO CTAPHID interface not found")
    devices.sort(key=lambda item: (item.get("product_string") or "",
                                   item.get("interface_number", 0)))
    dev = hid.Device(path=devices[0]["path"])
    try:
        dev.set_nonblocking(False)
        synchronize_transport(
            lambda frame: dev.write(b"\0" + frame),
            lambda: bytes(dev.read(REPORT_SIZE, 3000)),
        )
    finally:
        dev.close()


def synchronize_once() -> None:
    if sys.platform == "win32":
        paths = windows_hid_paths()
        if not paths:
            raise RuntimeError("RS-Key FIDO interface (VID_1209&PID_F1D2&MI_01) not found")
        windows_synchronize(sorted(paths)[0])
    else:
        hidapi_synchronize()


# --------------------------- Automatic USB watcher --------------------------

def watch() -> None:
    if sys.platform != "win32":
        raise SystemExit("--watch is currently supported on Windows only")
    import os
    from pathlib import Path

    log_dir = Path(os.environ.get("LOCALAPPDATA", os.path.expanduser("~"))) / "RS-Key"
    log_dir.mkdir(parents=True, exist_ok=True)
    log_path = log_dir / "sync-time.log"

    def log(message: str) -> None:
        stamp = dt.datetime.now().astimezone().isoformat(timespec="seconds")
        line = f"[{stamp}] {message}"
        print(line, flush=True)
        try:
            with log_path.open("a", encoding="utf-8") as stream:
                stream.write(line + "\\n")
        except OSError:
            pass

    log("USB watcher started; waiting for RS-Key.")
    attempts: dict[str, float | None] = {}
    while True:
        try:
            paths = set(windows_hid_paths())
            for removed in set(attempts) - paths:
                del attempts[removed]
                log("RS-Key disconnected; watcher re-armed.")
            now = time.monotonic()
            for path in paths:
                due = attempts.get(path, 0.0)
                if due is not None and now >= due:
                    log("RS-Key FIDO interface detected; synchronizing.")
                    time.sleep(0.8)
                    try:
                        windows_synchronize(path)
                        attempts[path] = None
                        log("Clock synchronization succeeded.")
                    except Exception as exc:
                        log(f"Clock synchronization failed: {type(exc).__name__}: {exc}; retry in 5 s.")
                        attempts[path] = time.monotonic() + 5.0
        except Exception as exc:
            log(f"USB enumeration failed: {type(exc).__name__}: {exc}")
        time.sleep(1.0)


def install_task() -> None:
    import os
    import shutil
    import subprocess

    if sys.platform != "win32":
        raise SystemExit("--install-task is Windows-only")
    install_dir = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "RS-Key")
    os.makedirs(install_dir, exist_ok=True)
    script = os.path.join(install_dir, "sync-time.py")
    shutil.copy2(os.path.abspath(__file__), script)
    runner = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    if not os.path.isfile(runner):
        runner = sys.executable
    command = subprocess.list2cmdline([runner, script, "--watch"])
    # Stop an older watcher before replacing its script and starting the new copy.
    subprocess.run(["schtasks", "/End", "/TN", WINDOWS_TASK_NAME],
                   capture_output=True, text=True)
    result = subprocess.run(
        ["schtasks", "/Create", "/TN", WINDOWS_TASK_NAME, "/SC", "ONLOGON",
         "/RL", "HIGHEST", "/F", "/TR", command],
        capture_output=True, text=True,
    )
    if result.returncode:
        raise RuntimeError((result.stderr or result.stdout).strip())
    print(f"Installed scheduled task: {WINDOWS_TASK_NAME}", flush=True)
    started = subprocess.run(
        ["schtasks", "/Run", "/TN", WINDOWS_TASK_NAME],
        capture_output=True, text=True,
    )
    if started.returncode:
        raise RuntimeError((started.stderr or started.stdout).strip())
    print("Watcher started; it will also start automatically at next logon.", flush=True)


def uninstall_task() -> None:
    import subprocess

    if sys.platform != "win32":
        raise SystemExit("--uninstall-task is Windows-only")
    subprocess.run(
        ["schtasks", "/End", "/TN", WINDOWS_TASK_NAME],
        capture_output=True, text=True,
    )  # ignore: the task may not currently be running
    result = subprocess.run(
        ["schtasks", "/Delete", "/TN", WINDOWS_TASK_NAME, "/F"],
        capture_output=True, text=True,
    )
    if result.returncode:
        raise RuntimeError((result.stderr or result.stdout).strip())
    import os
    install_dir = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "RS-Key")
    try:
        os.remove(os.path.join(install_dir, "sync-time.py"))
        os.rmdir(install_dir)
    except FileNotFoundError:
        pass
    except OSError:
        pass
    print(f"Removed scheduled task: {WINDOWS_TASK_NAME}")


def main() -> int:
    parser = argparse.ArgumentParser(description="RS-Key USB clock synchronization")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--watch", action="store_true", help="sync automatically on USB connection")
    group.add_argument("--install-task", action="store_true", help="install automatic Windows logon watcher")
    group.add_argument("--uninstall-task", action="store_true", help="remove automatic Windows watcher")
    args = parser.parse_args()
    if args.watch:
        watch()
    elif args.install_task:
        install_task()
    elif args.uninstall_task:
        uninstall_task()
    else:
        synchronize_once()
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, RuntimeError, TimeoutError, ValueError) as exc:
        raise SystemExit(f"Clock synchronization failed: {exc}")
