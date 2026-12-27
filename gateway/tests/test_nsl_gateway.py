"""Automated test suite for Neura S Link gateway, protocol codec, physics, AI client, and HTTP API."""

from __future__ import annotations

import json
import threading
import unittest
from urllib import error as urllib_error
from urllib import request as urllib_request

from gateway.nsl_gateway.ai_client import LocalAIClient
from gateway.nsl_gateway.bridge import NeuraSLinkBridge
from gateway.nsl_gateway.fitness import (
    ActivityState,
    FITNESS_PAYLOAD_SIZE,
    analyze_fitness,
    compute_hr_zone,
    pack_fitness_snapshot,
    unpack_fitness_snapshot,
)
from gateway.nsl_gateway.physics import (
    compute_harvest_uw,
    compute_optical_link,
    simulate_power_budget,
)
from gateway.nsl_gateway.protocol import (
    FLAG_ACK_REQ,
    HapticPattern,
    LedColor,
    MsgType,
    NslFrame,
    ProtocolError,
    ReplayGuard,
    Transport,
    crc16_ccitt,
    decode_frame,
    encode_frame,
    manchester_encode,
    pack_ai_response,
    select_transport,
    unpack_ai_response,
)
from gateway.nsl_gateway.server import create_server
from gateway.nsl_gateway.vitals import (
    VITALS_PAYLOAD_SIZE,
    classify_breath,
    classify_heartbeat,
    measure_vitals,
    pack_vitals_stream,
    unpack_vitals_stream,
)


class TestProtocolCodec(unittest.TestCase):
    def test_round_trip_and_crc_tamper(self) -> None:
        frame = NslFrame(
            msg_type=MsgType.AI_PROMPT,
            flags=int(Transport.OPTICAL) | FLAG_ACK_REQ,
            seq=42,
            nonce=0xBEEF,
            payload=b"ping-ai",
        )
        wire = encode_frame(frame)
        self.assertEqual(len(wire), 10 + 7 + 2)
        decoded = decode_frame(wire)
        self.assertEqual(decoded, frame)

        # Flipping one byte must fail CRC validation
        tampered = bytearray(wire)
        tampered[10] ^= 0x01
        with self.assertRaises(ProtocolError):
            decode_frame(bytes(tampered))

    def test_manchester_exact_vector(self) -> None:
        # 0xA5 = 10100101 -> 10 01 10 01 01 10 01 10 = 0x9966
        self.assertEqual(manchester_encode(b"\xA5"), b"\x99\x66")

    def test_ai_response_pack_unpack_and_utf8_safe_truncation(self) -> None:
        long_text = "A" * 160
        packed = pack_ai_response(HapticPattern.DOUBLE_TAP, LedColor.GREEN, 3, long_text)
        self.assertLessEqual(len(packed), 128)
        unpacked = unpack_ai_response(packed)
        self.assertEqual(unpacked["haptic_pattern"], "double_tap")
        self.assertEqual(unpacked["led_color"], "green")
        self.assertEqual(unpacked["led_blinks"], 3)

    def test_replay_guard_rejects_duplicate(self) -> None:
        guard = ReplayGuard(window_size=16)
        self.assertTrue(guard.check_and_record(1, 0xAAAA))
        self.assertFalse(guard.check_and_record(1, 0xAAAA))
        self.assertTrue(guard.check_and_record(2, 0xAAAA))

    def test_transport_selection_matches_fsm(self) -> None:
        self.assertEqual(select_transport(10.0, True, True, 5.0), Transport.NFC)
        self.assertEqual(select_transport(28.0, True, True, 10.0), Transport.OPTICAL)
        self.assertEqual(select_transport(55.0, False, True, 10.0), Transport.BLE)
        self.assertEqual(select_transport(55.0, True, True, 60.0), Transport.BLE)

    def test_crc16_known_check(self) -> None:
        # Standard CRC-16/CCITT-FALSE check value for "123456789" is 0x29B1
        self.assertEqual(crc16_ccitt(b"123456789"), 0x29B1)


class TestPhysicsSimulator(unittest.TestCase):
    def test_harvest_monotonic_with_lux(self) -> None:
        _, p_low = compute_harvest_uw(100, "led_indoor")
        _, p_mid = compute_harvest_uw(500, "led_indoor")
        _, p_high = compute_harvest_uw(5000, "shade")
        self.assertLess(p_low, p_mid)
        self.assertLess(p_mid, p_high)

    def test_office_balanced_is_energy_positive(self) -> None:
        res = simulate_power_budget(
            {
                "lux": 500,
                "light_source": "led_indoor",
                "pv_tech": "perovskite_indoor",
                "storage_type": "solid_state_thin_film_3mah",
                "interaction_profile": "balanced",
            }
        )
        self.assertTrue(res["balance"]["energy_positive"])
        self.assertGreater(res["harvest"]["net_uw"], res["consumption"]["total_uw"])
        self.assertEqual(len(res["timeline"]), 25)
        for pt in res["timeline"]:
            self.assertGreaterEqual(pt["soc_pct"], 0.0)
            self.assertLessEqual(pt["soc_pct"], 100.0)

    def test_optical_link_inverse_square_and_ble_fallback(self) -> None:
        near = compute_optical_link(distance_cm=5.0)
        mid = compute_optical_link(distance_cm=15.0)
        far = compute_optical_link(distance_cm=50.0)
        self.assertGreater(near["rx_power_nw"], mid["rx_power_nw"])
        self.assertTrue(near["link_active"])
        self.assertEqual(near["recommended_transport"], "optical")
        self.assertFalse(far["link_active"])
        self.assertEqual(far["recommended_transport"], "ble")


class TestBridgeAndAI(unittest.TestCase):
    def test_offline_bridge_full_pipeline(self) -> None:
        client = LocalAIClient(provider="offline_sim")
        bridge = NeuraSLinkBridge(ai_client=client)
        res = bridge.process_command(
            {
                "prompt": "Check my heart rate and solar light status",
                "soc_pct": 74,
                "lux": 600,
                "hr_bpm": 68,
                "spo2_pct": 99,
                "optical_hub_detected": True,
                "distance_cm": 8,
            }
        )
        self.assertEqual(res["transport_used"], "optical")
        self.assertFalse(res["low_power_flag"])
        self.assertIn("haptic_pattern", res["downlink_decoded"])
        self.assertGreater(len(res["uplink_hex"]), 20)
        self.assertGreater(len(res["downlink_hex"]), 20)
        self.assertGreater(res["link_stats"]["airtime_ms"], 0.0)

    def test_parse_model_output_sanitizes_invalid_enums(self) -> None:
        parsed = LocalAIClient._parse_model_output(
            '```json\n{"text":"Hi!","haptic_pattern":"EXPLODE","led_color":"NEON","led_blinks":99}\n```'
        )
        self.assertEqual(parsed["text"], "Hi!")
        self.assertEqual(parsed["haptic_pattern"], "tap")
        self.assertEqual(parsed["led_color"], "cyan")
        self.assertEqual(parsed["led_blinks"], 10)


class TestHttpServer(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.server = create_server(host="127.0.0.1", port=0)
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()

    def _get(self, path: str) -> tuple[int, bytes]:
        with urllib_request.urlopen(f"http://127.0.0.1:{self.port}{path}", timeout=3) as resp:
            return resp.status, resp.read()

    def _post(self, path: str, payload: dict) -> tuple[int, dict]:
        req = urllib_request.Request(
            f"http://127.0.0.1:{self.port}{path}",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib_request.urlopen(req, timeout=5) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))

    def test_health_static_and_traversal_block(self) -> None:
        code, raw = self._get("/api/health")
        self.assertEqual(code, 200)
        self.assertTrue(json.loads(raw)["ok"])

        code, html = self._get("/")
        self.assertEqual(code, 200)
        self.assertIn(b"Neura S Link", html)

        code, paper = self._get("/paper.html")
        self.assertEqual(code, 200)
        self.assertIn(b"Figure 1.", paper)
        self.assertIn(b"Figure 5.", paper)

        code, logo = self._get("/logo.svg")
        self.assertEqual(code, 200)
        self.assertIn(b"<svg", logo)

        # Path traversal attempt must fail with 403 or 404
        with self.assertRaises(urllib_error.HTTPError) as ctx:
            self._get("/../README.md")
        try:
            self.assertIn(ctx.exception.code, (403, 404))
        finally:
            ctx.exception.close()

    def test_fitness_analyze_endpoint(self) -> None:
        code, rep = self._post("/api/fitness/analyze", {"preset": "morning_run", "age": 30})
        self.assertEqual(code, 200)
        self.assertEqual(rep["packet_payload_bytes"], FITNESS_PAYLOAD_SIZE)
        self.assertEqual(rep["metrics"]["activity_state"], "run")
        self.assertGreaterEqual(rep["rings"]["closed_count"], 2)
        self.assertGreater(len(rep["frame_hex"]), 40)
        # Ensure NSL v1 frame decodes cleanly
        dec_code, dec = self._post("/api/packet/decode", {"wire_hex": rep["frame_hex"]})
        self.assertEqual(dec_code, 200)
        self.assertEqual(dec["frame"]["msg_type_name"], "FITNESS_SNAPSHOT")

    def test_simulate_packet_and_bom_endpoints(self) -> None:
        code, raw_bom = self._get("/api/hardware/bom")
        self.assertEqual(code, 200)
        self.assertGreater(len(json.loads(raw_bom)["components"]), 5)

        code, sim = self._post("/api/simulate", {"lux": 500})
        self.assertEqual(code, 200)
        self.assertIn("optical_link", sim)

        code, enc = self._post("/api/packet/encode", {"payload_text": "hello", "transport": "optical"})
        self.assertEqual(code, 200)
        code, dec = self._post("/api/packet/decode", {"wire_hex": enc["wire_hex"]})
        self.assertEqual(code, 200)
        self.assertTrue(dec["valid"])
        self.assertEqual(dec["frame"]["payload_text"], "hello")

    def test_vitals_measure_endpoint(self) -> None:
        code, rep = self._post("/api/vitals/measure", {"preset": "calm", "pacer": "resonant"})
        self.assertEqual(code, 200)
        self.assertEqual(rep["packet_payload_bytes"], VITALS_PAYLOAD_SIZE)
        self.assertEqual(rep["heartbeat"]["hr_bpm"], 64.0)
        self.assertEqual(rep["breath"]["resp_rate_brpm"], 11.5)
        self.assertEqual(len(rep["waveforms"]["ppg"]), 200)
        self.assertEqual(len(rep["waveforms"]["breath"]), 200)
        dec_code, dec = self._post("/api/packet/decode", {"wire_hex": rep["frame_hex"]})
        self.assertEqual(dec_code, 200)
        self.assertEqual(dec["frame"]["msg_type_name"], "VITALS_STREAM")


class TestVitalsEngine(unittest.TestCase):
    def test_vitals_stream_round_trip(self) -> None:
        packed = pack_vitals_stream(
            hr_bpm=72,
            ibi_ms=833,
            resp_rate_brpm=13.5,
            hrv_ms=61,
            spo2_pct=98,
            sqi_pct=95,
            temp_c=36.45,
            breath_phase_pct=42,
            flags=1,
        )
        self.assertEqual(len(packed), VITALS_PAYLOAD_SIZE)
        unpacked = unpack_vitals_stream(packed)
        self.assertEqual(unpacked["hr_bpm"], 72)
        self.assertEqual(unpacked["ibi_ms"], 833)
        self.assertAlmostEqual(unpacked["resp_rate_brpm"], 13.5, places=1)
        self.assertAlmostEqual(unpacked["temp_c"], 36.45, places=2)
        self.assertEqual(unpacked["flags"], 1)

    def test_classify_and_ai_breath_reply(self) -> None:
        self.assertEqual(classify_heartbeat(62)["status"], "Resting Optimal")
        self.assertEqual(classify_heartbeat(128)["status"], "High / Exertion")
        self.assertEqual(classify_breath(12.0)["status"], "Calm Optimal")
        self.assertEqual(classify_breath(24.0)["status"], "Rapid / Elevated")

        rep = measure_vitals({"preset": "stress"})
        self.assertGreater(rep["heartbeat"]["hr_bpm"], 85)
        self.assertLess(rep["coherence_score"], 75)

        bridge = NeuraSLinkBridge(ai_client=LocalAIClient(provider="offline_sim"))
        res = bridge.process_command(
            {
                "prompt": "Measure my heartbeat and breath rate",
                "hr_bpm": 64,
                "vitals": {
                    "resp_rate_brpm": 11.5,
                    "ibi_ms": 938,
                    "coherence_score": 88,
                    "sqi_pct": 96,
                },
            }
        )
        self.assertIn("HR 64 bpm", res["ai"]["text"])
        self.assertIn("Breath 11.5/min", res["ai"]["text"])


class TestFitnessEngine(unittest.TestCase):
    def test_fitness_snapshot_round_trip(self) -> None:
        packed = pack_fitness_snapshot(
            steps=10420,
            active_kcal=540,
            exercise_min=38,
            stand_hours=11,
            hr_bpm=142,
            hrv_ms=64,
            spo2_pct=98,
            temp_delta_c=0.25,
            activity_state=ActivityState.RUN,
            sleep_score=87,
            workout_zone=3,
        )
        self.assertEqual(len(packed), FITNESS_PAYLOAD_SIZE)
        unpacked = unpack_fitness_snapshot(packed)
        self.assertEqual(unpacked["steps"], 10420)
        self.assertEqual(unpacked["active_kcal"], 540)
        self.assertEqual(unpacked["activity_state"], "run")
        self.assertAlmostEqual(unpacked["temp_delta_c"], 0.25, places=2)
        self.assertEqual(unpacked["workout_zone"], 3)

    def test_hr_zones_and_ai_fitness_context(self) -> None:
        z2 = compute_hr_zone(125, age=30)
        z5 = compute_hr_zone(178, age=30)
        self.assertEqual(z2["zone"], 2)
        self.assertEqual(z5["zone"], 5)

        report = analyze_fitness({"preset": "hiit_outdoor"})
        self.assertTrue(report["power_impact"]["workout_mode_active"])
        self.assertGreaterEqual(report["readiness"]["score"], 0)
        self.assertLessEqual(report["readiness"]["score"], 100)

        client = LocalAIClient(provider="offline_sim")
        bridge = NeuraSLinkBridge(ai_client=client)
        res = bridge.process_command(
            {
                "prompt": "How are my fitness rings and steps today?",
                "hr_bpm": 148,
                "fitness": {
                    "steps": 11250,
                    "active_kcal": 580,
                    "exercise_min": 42,
                    "stand_hours": 11,
                    "hr_zone": 3,
                },
            }
        )
        self.assertIn("11,250 steps", res["ai"]["text"])
        self.assertIn("580 kcal", res["ai"]["text"])


if __name__ == "__main__":
    unittest.main()
