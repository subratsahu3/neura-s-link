"""NSL v1 binary frame codec, CRC-16-CCITT, Manchester-OOK encoding, and replay guard.

Exact byte-level mirror of firmware/src/nsl_protocol.c.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from enum import IntEnum
import struct
from typing import Any

MAGIC = b"NS"
VERSION = 0x01
HEADER_SIZE = 10
CRC_SIZE = 2
MAX_PAYLOAD = 128

FLAG_ACK_REQ = 0x04
FLAG_ENCRYPTED = 0x08
FLAG_LOW_POWER = 0x10


class MsgType(IntEnum):
    HEARTBEAT = 0x01
    BIOMETRICS = 0x02
    GESTURE = 0x03
    VOICE_BURST = 0x04
    AI_PROMPT = 0x05
    FITNESS_SNAPSHOT = 0x06
    VITALS_STREAM = 0x07
    AI_RESPONSE = 0x10
    HAPTIC_CMD = 0x11
    ACK = 0x12
    TIME_SYNC = 0x13
    WORKOUT_CMD = 0x14
    ERR_NACK = 0x1F


class Transport(IntEnum):
    OPTICAL = 0x00
    BLE = 0x01
    NFC = 0x02
    AUTO = 0x03


class HapticPattern(IntEnum):
    NONE = 0
    TAP = 1
    DOUBLE_TAP = 2
    TRIPLE_ALERT = 3
    PULSE_WAVE = 4
    LONG_CONFIRM = 5
    SOS = 6


class LedColor(IntEnum):
    OFF = 0
    CYAN = 1
    GREEN = 2
    AMBER = 3
    VIOLET = 4
    RED = 5


class ProtocolError(ValueError):
    """Raised when an NSL v1 frame fails validation or replay protection."""


@dataclass(frozen=True)
class NslFrame:
    msg_type: int
    flags: int
    seq: int
    nonce: int
    payload: bytes

    @property
    def transport(self) -> Transport:
        return Transport(self.flags & 0x03)

    @property
    def ack_req(self) -> bool:
        return bool(self.flags & FLAG_ACK_REQ)

    @property
    def low_power(self) -> bool:
        return bool(self.flags & FLAG_LOW_POWER)

    def to_dict(self) -> dict[str, Any]:
        return {
            "msg_type": self.msg_type,
            "msg_type_name": MsgType(self.msg_type).name
            if self.msg_type in MsgType._value2member_map_
            else f"0x{self.msg_type:02X}",
            "flags": self.flags,
            "transport": self.transport.name.lower(),
            "ack_req": self.ack_req,
            "low_power": self.low_power,
            "seq": self.seq,
            "nonce": self.nonce,
            "payload_len": len(self.payload),
            "payload_hex": self.payload.hex(),
            "payload_text": self.payload.decode("utf-8", errors="replace"),
        }


def crc16_ccitt(data: bytes) -> int:
    """CRC-16/CCITT-FALSE (poly 0x1021, init 0xFFFF)."""
    crc = 0xFFFF
    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            if crc & 0x8000:
                crc = ((crc << 1) ^ 0x1021) & 0xFFFF
            else:
                crc = (crc << 1) & 0xFFFF
    return crc


def encode_frame(frame: NslFrame) -> bytes:
    if not (0 <= frame.msg_type <= 0xFF):
        raise ProtocolError("msg_type out of range (0..255)")
    if not (0 <= frame.flags <= 0xFF):
        raise ProtocolError("flags out of range (0..255)")
    if not (0 <= frame.seq <= 0xFFFF):
        raise ProtocolError("seq out of range (0..65535)")
    if not (0 <= frame.nonce <= 0xFFFF):
        raise ProtocolError("nonce out of range (0..65535)")
    if len(frame.payload) > MAX_PAYLOAD:
        raise ProtocolError(f"payload length {len(frame.payload)} exceeds {MAX_PAYLOAD} bytes")

    header = struct.pack(
        ">2sBBBHHB",
        MAGIC,
        VERSION,
        frame.msg_type,
        frame.flags,
        frame.seq,
        frame.nonce,
        len(frame.payload),
    )
    body = header + frame.payload
    crc = crc16_ccitt(body)
    return body + struct.pack(">H", crc)


def decode_frame(raw: bytes) -> NslFrame:
    if len(raw) < HEADER_SIZE + CRC_SIZE:
        raise ProtocolError(f"frame too short: {len(raw)} bytes")
    magic, version, msg_type, flags, seq, nonce, payload_len = struct.unpack(
        ">2sBBBHHB", raw[:HEADER_SIZE]
    )
    if magic != MAGIC:
        raise ProtocolError("invalid frame magic")
    if version != VERSION:
        raise ProtocolError(f"unsupported frame version: {version}")
    if payload_len > MAX_PAYLOAD:
        raise ProtocolError(f"payload length {payload_len} exceeds {MAX_PAYLOAD}")
    expected_total = HEADER_SIZE + payload_len + CRC_SIZE
    if len(raw) != expected_total:
        raise ProtocolError(f"frame length mismatch: got {len(raw)}, expected {expected_total}")

    body = raw[: HEADER_SIZE + payload_len]
    (got_crc,) = struct.unpack(">H", raw[HEADER_SIZE + payload_len :])
    expected_crc = crc16_ccitt(body)
    if got_crc != expected_crc:
        raise ProtocolError(f"CRC mismatch: got 0x{got_crc:04X}, expected 0x{expected_crc:04X}")

    payload = raw[HEADER_SIZE : HEADER_SIZE + payload_len]
    return NslFrame(msg_type=msg_type, flags=flags, seq=seq, nonce=nonce, payload=payload)


def manchester_encode(data: bytes) -> bytes:
    """IEEE 802.3 Manchester: bit 1 -> 10, bit 0 -> 01."""
    out = bytearray()
    for byte in data:
        sym = 0
        for b in range(7, -1, -1):
            bit = (byte >> b) & 1
            sym = (sym << 2) | (0x02 if bit else 0x01)
        out.append((sym >> 8) & 0xFF)
        out.append(sym & 0xFF)
    return bytes(out)


def pack_ai_response(haptic: HapticPattern, led: LedColor, blinks: int, text: str) -> bytes:
    blinks_clamped = max(0, min(10, int(blinks)))
    encoded = text.strip().encode("utf-8")
    max_text_bytes = MAX_PAYLOAD - 3
    if len(encoded) > max_text_bytes:
        encoded = encoded[:max_text_bytes]
        while encoded:
            try:
                encoded.decode("utf-8")
                break
            except UnicodeDecodeError:
                encoded = encoded[:-1]
    return bytes([int(haptic), int(led), blinks_clamped]) + encoded


def unpack_ai_response(payload: bytes) -> dict[str, Any]:
    if len(payload) < 3:
        raise ProtocolError("AI_RESPONSE payload must be at least 3 bytes")
    haptic_id, led_id, blinks = payload[0], payload[1], payload[2]
    text = payload[3:].decode("utf-8", errors="replace")
    return {
        "haptic_pattern": HapticPattern(haptic_id).name.lower()
        if haptic_id in HapticPattern._value2member_map_
        else "tap",
        "led_color": LedColor(led_id).name.lower()
        if led_id in LedColor._value2member_map_
        else "cyan",
        "led_blinks": blinks,
        "text": text,
    }


def select_transport(
    soc_pct: float,
    optical_hub_detected: bool,
    ble_connected: bool,
    distance_cm: float = 10.0,
) -> Transport:
    """Mirror of firmware/src/nsl_power_fsm.c transport choice."""
    if soc_pct < 15.0:
        return Transport.NFC
    if optical_hub_detected and soc_pct >= 25.0 and distance_cm <= 35.0:
        return Transport.OPTICAL
    if ble_connected and soc_pct >= 40.0:
        return Transport.BLE
    if optical_hub_detected and distance_cm <= 35.0:
        return Transport.OPTICAL
    return Transport.NFC


class ReplayGuard:
    """Sliding-window guard rejecting duplicate (seq, nonce) pairs."""

    def __init__(self, window_size: int = 256) -> None:
        self._window_size = max(16, int(window_size))
        self._seen: set[tuple[int, int]] = set()
        self._order: deque[tuple[int, int]] = deque()

    def check_and_record(self, seq: int, nonce: int) -> bool:
        key = (int(seq) & 0xFFFF, int(nonce) & 0xFFFF)
        if key in self._seen:
            return False
        if len(self._order) >= self._window_size:
            oldest = self._order.popleft()
            self._seen.discard(oldest)
        self._order.append(key)
        self._seen.add(key)
        return True
