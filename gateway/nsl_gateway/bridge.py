"""Companion bridge orchestrating ring NSL frames <-> self-hosted AI model."""

from __future__ import annotations

import secrets
import threading
from typing import Any

from .ai_client import LocalAIClient
from .protocol import (
    FLAG_ACK_REQ,
    FLAG_LOW_POWER,
    HapticPattern,
    LedColor,
    MsgType,
    NslFrame,
    ReplayGuard,
    Transport,
    decode_frame,
    encode_frame,
    manchester_encode,
    pack_ai_response,
    select_transport,
    unpack_ai_response,
)


class NeuraSLinkBridge:
    """Thread-safe ring-to-AI transaction coordinator."""

    def __init__(self, ai_client: LocalAIClient | None = None) -> None:
        self.ai_client = ai_client or LocalAIClient()
        self._replay = ReplayGuard(window_size=256)
        self._seq = 1
        self._lock = threading.Lock()

    def next_seq(self) -> int:
        with self._lock:
            val = self._seq
            self._seq = (self._seq + 1) & 0xFFFF
            return val

    def process_command(self, body: dict[str, Any]) -> dict[str, Any]:
        prompt = str(body.get("prompt", "")).strip()
        if not prompt:
            raise ValueError("prompt cannot be empty")
        if len(prompt) > 300:
            prompt = prompt[:300]

        soc_pct = max(0.0, min(100.0, float(body.get("soc_pct", 72.0))))
        lux = max(0.0, min(120000.0, float(body.get("lux", 500.0))))
        hr_bpm = max(30, min(220, int(body.get("hr_bpm", 72))))
        spo2_pct = max(70, min(100, int(body.get("spo2_pct", 98))))
        temp_c = max(30.0, min(42.0, float(body.get("temp_c", 36.4))))
        gesture = str(body.get("gesture", "double_tap"))[:32]
        optical_hub = bool(body.get("optical_hub_detected", True))
        ble_connected = bool(body.get("ble_connected", True))
        distance_cm = max(0.5, min(200.0, float(body.get("distance_cm", 10.0))))

        # 1. Select optimal transport via power FSM mirror
        transport = select_transport(
            soc_pct=soc_pct,
            optical_hub_detected=optical_hub,
            ble_connected=ble_connected,
            distance_cm=distance_cm,
        )
        low_power = soc_pct < 30.0
        flags = int(transport) | FLAG_ACK_REQ | (FLAG_LOW_POWER if low_power else 0)

        # 2. Build & encode uplink NSL v1 frame (ring -> gateway)
        uplink_seq = self.next_seq()
        uplink_nonce = secrets.randbelow(65536)
        uplink_payload = prompt.encode("utf-8")[:128]
        uplink_frame = NslFrame(
            msg_type=MsgType.AI_PROMPT,
            flags=flags,
            seq=uplink_seq,
            nonce=uplink_nonce,
            payload=uplink_payload,
        )
        uplink_wire = encode_frame(uplink_frame)

        # 3. Verify decode + replay guard
        decoded_uplink = decode_frame(uplink_wire)
        if not self._replay.check_and_record(decoded_uplink.seq, decoded_uplink.nonce):
            raise RuntimeError("Replay detected on uplink frame")

        # 4. Query user's self-hosted AI model (or deterministic offline sim)
        context: dict[str, Any] = {
            "soc_pct": soc_pct,
            "lux": lux,
            "hr_bpm": hr_bpm,
            "spo2_pct": spo2_pct,
            "temp_c": temp_c,
            "gesture": gesture,
        }
        if isinstance(body.get("fitness"), dict):
            context["fitness"] = body["fitness"]
        if isinstance(body.get("vitals"), dict):
            context["vitals"] = body["vitals"]
        ai_result = self.ai_client.generate(prompt=prompt, context=context, low_power=low_power)

        # 5. Pack & encode compact downlink AI_RESPONSE frame (gateway -> ring)
        haptic_enum = HapticPattern[ai_result["haptic_pattern"].upper()]
        led_enum = LedColor[ai_result["led_color"].upper()]
        downlink_payload = pack_ai_response(
            haptic=haptic_enum,
            led=led_enum,
            blinks=int(ai_result["led_blinks"]),
            text=ai_result["text"],
        )
        downlink_frame = NslFrame(
            msg_type=MsgType.AI_RESPONSE,
            flags=int(transport),
            seq=self.next_seq(),
            nonce=secrets.randbelow(65536),
            payload=downlink_payload,
        )
        downlink_wire = encode_frame(downlink_frame)
        manchester_preview = manchester_encode(downlink_wire[:6]).hex()

        # Estimate optical burst air-time & TX energy cost
        bitrate_kbps = 100.0 if distance_cm <= 8.0 else 50.0 if distance_cm <= 20.0 else 10.0
        total_bits = (len(uplink_wire) + len(downlink_wire)) * 8
        airtime_ms = (
            round((total_bits * 2) / bitrate_kbps, 2)  # 2x Manchester symbols
            if transport == Transport.OPTICAL
            else round(total_bits / 250.0 + 3.0, 2)  # BLE connection event overhead
        )
        burst_energy_uj = (
            round(airtime_ms * 2.0, 2) if transport == Transport.OPTICAL else round(airtime_ms * 8.5, 2)
        )

        return {
            "transport_used": transport.name.lower(),
            "low_power_flag": low_power,
            "uplink_frame": decoded_uplink.to_dict(),
            "uplink_hex": uplink_wire.hex(),
            "downlink_frame": downlink_frame.to_dict(),
            "downlink_hex": downlink_wire.hex(),
            "downlink_decoded": unpack_ai_response(downlink_payload),
            "manchester_preview_hex": manchester_preview,
            "link_stats": {
                "total_wire_bytes": len(uplink_wire) + len(downlink_wire),
                "airtime_ms": airtime_ms,
                "estimated_burst_energy_uj": burst_energy_uj,
            },
            "ai": ai_result,
        }
