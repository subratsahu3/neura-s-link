"""Zero-dependency HTTP API + static 3D dashboard server for Neura S Link."""

from __future__ import annotations

import json
import mimetypes
import os
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib import parse as urllib_parse

from . import __version__
from .bridge import NeuraSLinkBridge
from .fitness import analyze_fitness
from .physics import simulate_power_budget
from .vitals import measure_vitals
from .protocol import (
    MsgType,
    NslFrame,
    ProtocolError,
    Transport,
    decode_frame,
    encode_frame,
    manchester_encode,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
WEB_DIR = (REPO_ROOT / "web").resolve()
NETLIST_PATH = (REPO_ROOT / "hardware" / "ring_flex_netlist.json").resolve()
MAX_BODY_BYTES = 65536


def make_handler(bridge: NeuraSLinkBridge) -> type[BaseHTTPRequestHandler]:
    class NeuraHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            # Keep console logs clean and compact.
            print(f"[NSL] {self.address_string()} - {format % args}")

        def _send_json(self, status: int, payload: dict[str, Any]) -> None:
            raw = json.dumps(payload).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(raw)

        def _read_json_body(self) -> dict[str, Any]:
            raw_len = self.headers.get("Content-Length", "0")
            try:
                length = int(raw_len)
            except ValueError as exc:
                raise ValueError("Invalid Content-Length") from exc
            if length < 0 or length > MAX_BODY_BYTES:
                raise ValueError("Request body size out of bounds")
            raw = self.rfile.read(length) if length > 0 else b"{}"
            data = json.loads(raw.decode("utf-8"))
            if not isinstance(data, dict):
                raise ValueError("JSON body must be an object")
            return data

        def _serve_static(self, req_path: str) -> None:
            rel = req_path.lstrip("/") or "index.html"
            candidate = (WEB_DIR / rel).resolve()
            # Strict path traversal prevention
            if candidate != WEB_DIR and WEB_DIR not in candidate.parents:
                self._send_json(HTTPStatus.FORBIDDEN, {"error": "forbidden"})
                return
            if not candidate.is_file():
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "not found"})
                return
            mime, _ = mimetypes.guess_type(str(candidate))
            content = candidate.read_bytes()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", mime or "application/octet-stream")
            self.send_header("Content-Length", str(len(content)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(content)

        def do_GET(self) -> None:  # noqa: N802
            parsed = urllib_parse.urlparse(self.path)
            path = parsed.path

            if path == "/api/health":
                self._send_json(
                    HTTPStatus.OK,
                    {"ok": True, "service": "neura-s-link-gateway", "version": __version__},
                )
                return

            if path == "/api/ai/status":
                self._send_json(HTTPStatus.OK, bridge.ai_client.probe_status())
                return

            if path == "/api/hardware/bom":
                if not NETLIST_PATH.is_file():
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": "netlist not found"})
                    return
                netlist = json.loads(NETLIST_PATH.read_text(encoding="utf-8"))
                self._send_json(HTTPStatus.OK, netlist)
                return

            self._serve_static(path)

        def do_POST(self) -> None:  # noqa: N802
            parsed = urllib_parse.urlparse(self.path)
            path = parsed.path

            try:
                body = self._read_json_body()
            except (ValueError, json.JSONDecodeError) as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
                return

            try:
                if path == "/api/simulate":
                    self._send_json(HTTPStatus.OK, simulate_power_budget(body))
                    return

                if path == "/api/fitness/analyze":
                    report = analyze_fitness(body)
                    payload = bytes.fromhex(report["packet_payload_hex"])
                    frame = NslFrame(
                        msg_type=MsgType.FITNESS_SNAPSHOT,
                        flags=int(Transport.OPTICAL),
                        seq=bridge.next_seq(),
                        nonce=0x4654,
                        payload=payload,
                    )
                    wire = encode_frame(frame)
                    report["frame_hex"] = wire.hex()
                    report["frame_len"] = len(wire)
                    report["manchester_preview_hex"] = manchester_encode(wire[:8]).hex()
                    report["lux"] = float(body.get("lux", 500.0)) if "preset" not in body else {
                        "desk_day": 500.0,
                        "morning_run": 10000.0,
                        "hiit_outdoor": 25000.0,
                        "recovery_sleep": 40.0,
                    }.get(str(body.get("preset", "")).strip().lower(), 500.0)
                    self._send_json(HTTPStatus.OK, report)
                    return

                if path == "/api/vitals/measure":
                    report = measure_vitals(body)
                    payload = bytes.fromhex(report["packet_payload_hex"])
                    frame = NslFrame(
                        msg_type=MsgType.VITALS_STREAM,
                        flags=int(Transport.OPTICAL),
                        seq=bridge.next_seq(),
                        nonce=0x5654,
                        payload=payload,
                    )
                    wire = encode_frame(frame)
                    report["frame_hex"] = wire.hex()
                    report["frame_len"] = len(wire)
                    report["manchester_preview_hex"] = manchester_encode(wire[:8]).hex()
                    self._send_json(HTTPStatus.OK, report)
                    return

                if path == "/api/packet/encode":
                    msg_type = int(body.get("msg_type", MsgType.AI_PROMPT))
                    transport_str = str(body.get("transport", "optical")).lower()
                    transport = {
                        "optical": Transport.OPTICAL,
                        "ble": Transport.BLE,
                        "nfc": Transport.NFC,
                        "auto": Transport.AUTO,
                    }.get(transport_str, Transport.OPTICAL)
                    seq = int(body.get("seq", 1)) & 0xFFFF
                    nonce = int(body.get("nonce", 0x1234)) & 0xFFFF
                    payload = str(body.get("payload_text", "hello neura")).encode("utf-8")
                    frame = NslFrame(
                        msg_type=msg_type,
                        flags=int(transport),
                        seq=seq,
                        nonce=nonce,
                        payload=payload,
                    )
                    wire = encode_frame(frame)
                    self._send_json(
                        HTTPStatus.OK,
                        {
                            "frame": frame.to_dict(),
                            "wire_hex": wire.hex(),
                            "wire_len": len(wire),
                            "manchester_preview_hex": manchester_encode(wire[:8]).hex(),
                        },
                    )
                    return

                if path == "/api/packet/decode":
                    hex_str = str(body.get("wire_hex", "")).replace(" ", "").strip()
                    if not hex_str:
                        raise ValueError("wire_hex is required")
                    wire = bytes.fromhex(hex_str)
                    frame = decode_frame(wire)
                    self._send_json(HTTPStatus.OK, {"valid": True, "frame": frame.to_dict()})
                    return

                if path == "/api/ai/command":
                    result = bridge.process_command(body)
                    self._send_json(HTTPStatus.OK, result)
                    return

                self._send_json(HTTPStatus.NOT_FOUND, {"error": "unknown endpoint"})
            except (ProtocolError, ValueError) as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            except Exception:
                self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": "internal server error"})

    return NeuraHandler


def create_server(host: str = "127.0.0.1", port: int = 8787) -> ThreadingHTTPServer:
    bridge = NeuraSLinkBridge()
    return ThreadingHTTPServer((host, port), make_handler(bridge))


def main() -> None:
    host = os.environ.get("NSL_HOST", "127.0.0.1")
    port = int(os.environ.get("NSL_PORT", "8787"))
    server = create_server(host=host, port=port)
    print(f"Neura S Link Gateway listening on http://{host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down Neura S Link Gateway.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
