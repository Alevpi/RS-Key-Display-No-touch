#!/usr/bin/env python3
"""Synchronize the RS-Key RP2350-LCD-1.47-B clock over its FIDO CTAPHID interface.

Requires: python3 -m pip install hidapi
Run after connecting the key: python3 scripts/sync-time.py
"""
from __future__ import annotations

import datetime as dt
import secrets
import struct
import sys
import time

try:
    import hid
except ImportError:
    raise SystemExit("Missing hidapi. Install with: python3 -m pip install hidapi")

REPORT_SIZE = 64
CID_BROADCAST = 0xFFFFFFFF
CTAPHID_INIT = 0x86
CTAPHID_VENDOR_CLOCK = 0xDE  # vendor command 0x5e (inside CTAPHID's 0xc0..0xdf range)
CTAPHID_ERROR = 0xBF
USAGE_PAGE_FIDO = 0xF1D0


def report(cid: int, command: int, payload: bytes) -> bytes:
    if len(payload) > 57:
        raise ValueError("CTAPHID initial frame payload too large")
    frame = cid.to_bytes(4, "little") + bytes([command]) + len(payload).to_bytes(2, "big") + payload
    return frame.ljust(REPORT_SIZE, b"\0")


def write_report(dev, frame: bytes) -> None:
    # hidapi prepends report ID 0 for devices whose reports have no explicit ID.
    dev.write(b"\0" + frame)


def read_frame(dev, timeout_ms: int = 3000) -> bytes:
    data = bytes(dev.read(REPORT_SIZE, timeout_ms))
    if len(data) != REPORT_SIZE:
        raise TimeoutError("No complete CTAPHID response from RS-Key")
    return data


def synchronize(dev) -> None:
    nonce = secrets.token_bytes(8)
    write_report(dev, report(CID_BROADCAST, CTAPHID_INIT, nonce))
    frame = read_frame(dev)
    cid = int.from_bytes(frame[:4], "little")
    command = frame[4]
    length = int.from_bytes(frame[5:7], "big")
    payload = frame[7:7 + length]
    if command == CTAPHID_ERROR:
        raise RuntimeError(f"CTAPHID INIT rejected: {payload.hex()}")
    if command != CTAPHID_INIT or len(payload) < 12 or payload[:8] != nonce:
        raise RuntimeError("Unexpected CTAPHID INIT response")
    channel = int.from_bytes(payload[8:12], "little")

    now = dt.datetime.now().astimezone()
    unix_seconds = int(now.timestamp())
    offset = now.utcoffset()
    offset_seconds = int(offset.total_seconds()) if offset else 0
    body = struct.pack("<Qi", unix_seconds, offset_seconds)

    write_report(dev, report(channel, CTAPHID_VENDOR_CLOCK, body))
    response = read_frame(dev)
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
          f"(UTC offset {offset_seconds:+d} s)")


def main() -> int:
    devices = [
        item for item in hid.enumerate()
        if item.get("usage_page") == USAGE_PAGE_FIDO
    ]
    if not devices:
        print("FIDO CTAPHID interface not found. Check USB connection and permissions.", file=sys.stderr)
        return 2
    if len(devices) > 1:
        devices.sort(key=lambda item: (item.get("product_string") or "", item.get("interface_number", 0)))
    item = devices[0]
    dev = hid.Device(path=item["path"])
    try:
        dev.set_nonblocking(False)
        synchronize(dev)
    finally:
        dev.close()
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, RuntimeError, TimeoutError, ValueError) as exc:
        raise SystemExit(f"Clock synchronization failed: {exc}")
