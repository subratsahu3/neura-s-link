"""Self-hosted AI model adapter (Ollama, OpenAI-compatible vLLM/llama.cpp, offline fallback)."""

from __future__ import annotations

import json
import os
import time
from typing import Any
from urllib import error as urllib_error
from urllib import parse as urllib_parse
from urllib import request as urllib_request

ALLOWED_HAPTICS = {"none", "tap", "double_tap", "triple_alert", "pulse_wave", "long_confirm", "sos"}
ALLOWED_LEDS = {"off", "cyan", "green", "amber", "violet", "red"}

SYSTEM_PROMPT = (
    "You are the AI brain behind Neura S Link, a zero-charge light-harvesting smart ring. "
    "Respond concisely (under 110 characters) because replies travel over a microwatt optical/BLE link. "
    "Return JSON only with keys: text (string), haptic_pattern (one of: none, tap, double_tap, "
    "triple_alert, pulse_wave, long_confirm, sos), led_color (one of: off, cyan, green, amber, violet, red), "
    "led_blinks (integer 1..5)."
)


def _validate_base_url(url: str) -> str:
    parsed = urllib_parse.urlparse(url.strip())
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError(f"Invalid AI endpoint URL scheme/host: {url!r}")
    return url.rstrip("/")


class LocalAIClient:
    """Connects to a user's self-hosted AI server with clean offline fallback."""

    def __init__(
        self,
        provider: str | None = None,
        base_url: str | None = None,
        model: str | None = None,
        timeout_s: float = 12.0,
    ) -> None:
        self.provider = (provider or os.environ.get("NSL_AI_PROVIDER", "ollama")).strip().lower()
        default_url = (
            "http://127.0.0.1:8000"
            if self.provider == "openai_compat"
            else "http://127.0.0.1:11434"
        )
        self.base_url = _validate_base_url(
            base_url or os.environ.get("NSL_AI_BASE_URL", default_url)
        )
        self.model = (
            model
            or os.environ.get(
                "NSL_AI_MODEL",
                "llama3.2" if self.provider == "ollama" else "local-model",
            )
        ).strip()
        self.timeout_s = max(1.0, float(timeout_s))

    def _auth_headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json", "Accept": "application/json"}
        api_key = os.environ.get("NSL_AI_API_KEY", "").strip()
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        return headers

    def probe_status(self) -> dict[str, Any]:
        """Short non-blocking health probe for configured local AI server."""
        if self.provider == "offline_sim":
            return {
                "provider": "offline_sim",
                "base_url": self.base_url,
                "model": "nsl-offline-sim",
                "reachable": False,
                "mode": "offline_sim",
                "available_models": [],
            }

        probe_path = "/api/tags" if self.provider == "ollama" else "/v1/models"
        url = f"{self.base_url}{probe_path}"
        req = urllib_request.Request(url, headers=self._auth_headers(), method="GET")
        try:
            with urllib_request.urlopen(req, timeout=1.5) as resp:
                raw = resp.read(65536).decode("utf-8", errors="replace")
                data = json.loads(raw)
                models: list[str] = []
                if self.provider == "ollama":
                    models = [str(m.get("name", "")) for m in data.get("models", []) if m.get("name")]
                else:
                    models = [str(m.get("id", "")) for m in data.get("data", []) if m.get("id")]
                return {
                    "provider": self.provider,
                    "base_url": self.base_url,
                    "model": self.model,
                    "reachable": True,
                    "mode": "live",
                    "available_models": models[:20],
                }
        except (urllib_error.URLError, TimeoutError, OSError, json.JSONDecodeError):
            return {
                "provider": self.provider,
                "base_url": self.base_url,
                "model": self.model,
                "reachable": False,
                "mode": "offline_fallback",
                "available_models": [],
            }

    def generate(
        self,
        prompt: str,
        context: dict[str, Any],
        low_power: bool = False,
    ) -> dict[str, Any]:
        started = time.perf_counter()
        if self.provider == "offline_sim":
            return self._offline_reply(prompt, context, low_power, started, fallback_used=False)

        user_msg = self._build_user_message(prompt, context, low_power)
        try:
            raw_content = (
                self._call_ollama(user_msg)
                if self.provider == "ollama"
                else self._call_openai_compat(user_msg)
            )
            parsed = self._parse_model_output(raw_content)
            parsed["provider"] = self.provider
            parsed["model"] = self.model
            parsed["fallback_used"] = False
            parsed["latency_ms"] = round((time.perf_counter() - started) * 1000.0, 1)
            return parsed
        except (urllib_error.URLError, TimeoutError, OSError, ValueError, KeyError, json.JSONDecodeError):
            return self._offline_reply(prompt, context, low_power, started, fallback_used=True)

    @staticmethod
    def _build_user_message(prompt: str, context: dict[str, Any], low_power: bool) -> str:
        safe_ctx = {
            "soc_pct": round(float(context.get("soc_pct", 70.0)), 1),
            "lux": round(float(context.get("lux", 500.0)), 0),
            "hr_bpm": int(context.get("hr_bpm", 72)),
            "spo2_pct": int(context.get("spo2_pct", 98)),
            "temp_c": round(float(context.get("temp_c", 36.4)), 1),
            "gesture": str(context.get("gesture", "double_tap"))[:32],
            "low_power": bool(low_power),
        }
        fitness = context.get("fitness")
        if isinstance(fitness, dict):
            safe_ctx["fitness"] = {
                "steps": int(fitness.get("steps", 0)),
                "active_kcal": int(fitness.get("active_kcal", 0)),
                "exercise_min": int(fitness.get("exercise_min", 0)),
                "stand_hours": int(fitness.get("stand_hours", 0)),
                "hrv_ms": int(fitness.get("hrv_ms", 58)),
                "readiness": int(fitness.get("readiness_score", 78)),
                "sleep_score": int(fitness.get("sleep_score", 80)),
                "hr_zone": int(fitness.get("hr_zone", 1)),
            }
        vitals = context.get("vitals")
        if isinstance(vitals, dict):
            safe_ctx["vitals"] = {
                "resp_rate_brpm": float(vitals.get("resp_rate_brpm", 12.0)),
                "ibi_ms": int(vitals.get("ibi_ms", 900)),
                "coherence_score": int(vitals.get("coherence_score", 80)),
                "sqi_pct": int(vitals.get("sqi_pct", 95)),
            }
        return f"RingTelemetry={json.dumps(safe_ctx)}\nUserPrompt={prompt.strip()[:300]}"

    def _call_ollama(self, user_msg: str) -> str:
        payload = {
            "model": self.model,
            "stream": False,
            "format": "json",
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_msg},
            ],
        }
        req = urllib_request.Request(
            f"{self.base_url}/api/chat",
            data=json.dumps(payload).encode("utf-8"),
            headers=self._auth_headers(),
            method="POST",
        )
        with urllib_request.urlopen(req, timeout=self.timeout_s) as resp:
            data = json.loads(resp.read(131072).decode("utf-8", errors="replace"))
        return str(data["message"]["content"])

    def _call_openai_compat(self, user_msg: str) -> str:
        payload = {
            "model": self.model,
            "temperature": 0.2,
            "max_tokens": 120,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_msg},
            ],
        }
        req = urllib_request.Request(
            f"{self.base_url}/v1/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers=self._auth_headers(),
            method="POST",
        )
        with urllib_request.urlopen(req, timeout=self.timeout_s) as resp:
            data = json.loads(resp.read(131072).decode("utf-8", errors="replace"))
        return str(data["choices"][0]["message"]["content"])

    @staticmethod
    def _parse_model_output(raw_content: str) -> dict[str, Any]:
        stripped = raw_content.strip()
        text = stripped
        haptic = "tap"
        led = "cyan"
        blinks = 1

        # Handle either raw JSON or JSON fenced inside markdown
        candidate = stripped
        if "{" in stripped and "}" in stripped:
            candidate = stripped[stripped.find("{") : stripped.rfind("}") + 1]
        try:
            obj = json.loads(candidate)
            if isinstance(obj, dict):
                text = str(obj.get("text", stripped)).strip()
                haptic = str(obj.get("haptic_pattern", "tap")).strip().lower()
                led = str(obj.get("led_color", "cyan")).strip().lower()
                blinks = int(obj.get("led_blinks", 1))
        except (json.JSONDecodeError, ValueError, TypeError):
            pass

        if haptic not in ALLOWED_HAPTICS:
            haptic = "tap"
        if led not in ALLOWED_LEDS:
            led = "cyan"
        blinks = max(0, min(10, blinks))
        return {
            "text": text[:120] or "OK",
            "haptic_pattern": haptic,
            "led_color": led,
            "led_blinks": blinks,
        }

    @staticmethod
    def _offline_reply(
        prompt: str,
        context: dict[str, Any],
        low_power: bool,
        started: float,
        fallback_used: bool,
    ) -> dict[str, Any]:
        p = prompt.lower().strip()
        soc = float(context.get("soc_pct", 70.0))
        lux = float(context.get("lux", 500.0))
        hr = int(context.get("hr_bpm", 72))
        spo2 = int(context.get("spo2_pct", 98))
        temp = float(context.get("temp_c", 36.4))

        if any(k in p for k in ("breath", "respir", "inhale", "exhale", "coherence", "heartbeat", "bpm", "ibi")):
            vit = context.get("vitals") if isinstance(context.get("vitals"), dict) else {}
            brpm = float(vit.get("resp_rate_brpm", 12.0))
            ibi = int(vit.get("ibi_ms", round(60000 / max(35, hr))))
            coh = int(vit.get("coherence_score", 80))
            sqi = int(vit.get("sqi_pct", 95))
            text = f"HR {hr} bpm ({ibi} ms IBI) | Breath {brpm:.1f}/min | Coh {coh}/100 | SQI {sqi}%."
            haptic = "pulse_wave" if coh >= 65 else "double_tap"
            led = "cyan" if brpm <= 16 else "amber"
            blinks = 2
        elif any(k in p for k in ("fitness", "step", "walk", "run", "workout", "ring", "kcal", "calorie", "exercise", "stand", "zone")):
            fit = context.get("fitness") if isinstance(context.get("fitness"), dict) else {}
            steps = int(fit.get("steps", 6420))
            kcal = int(fit.get("active_kcal", 310))
            ex_min = int(fit.get("exercise_min", 22))
            stand_h = int(fit.get("stand_hours", 9))
            zone = int(fit.get("hr_zone", 1))
            text = f"{steps:,} steps | {kcal} kcal | {ex_min}m ex | {stand_h}h stand | Z{zone} HR {hr}."
            haptic = "double_tap" if zone < 4 else "triple_alert"
            led = "green" if zone in (1, 2, 3) else "amber" if zone == 4 else "red"
            blinks = 2 if zone < 4 else 3
        elif any(k in p for k in ("sleep", "readiness", "recover", "hrv", "stress")):
            fit = context.get("fitness") if isinstance(context.get("fitness"), dict) else {}
            hrv = int(fit.get("hrv_ms", 58))
            sleep_s = int(fit.get("sleep_score", 80))
            ready = int(fit.get("readiness_score", 78))
            text = f"Readiness {ready}/100 | Sleep {sleep_s} | HRV {hrv} ms | SpO2 {spo2}%."
            haptic = "pulse_wave" if ready >= 65 else "long_confirm"
            led = "green" if ready >= 75 else "cyan" if ready >= 55 else "amber"
            blinks = 2
        elif any(k in p for k in ("battery", "charge", "power", "solar", "light", "lux", "energy")):
            text = f"SoC {soc:.0f}% | {lux:.0f} lux. " + (
                "Move to brighter light." if lux < 250 or soc < 30 else "Zero-charge surplus active."
            )
            haptic = "pulse_wave" if soc >= 35 else "triple_alert"
            led = "green" if soc >= 50 else "amber"
            blinks = 2
        elif any(k in p for k in ("heart", "hr", "pulse", "spo2", "health", "bio", "temp")):
            text = f"HR {hr} bpm, SpO2 {spo2}%, skin {temp:.1f}C. Vitals nominal."
            haptic = "double_tap"
            led = "green"
            blinks = 2
        elif any(k in p for k in ("alert", "urgent", "sos", "help", "emergency")):
            text = "Emergency signal queued via optical + BLE burst."
            haptic = "sos"
            led = "red"
            blinks = 5
        elif any(k in p for k in ("remind", "timer", "focus", "schedule", "note")):
            text = "Logged on companion hub. Haptic nudge set."
            haptic = "long_confirm"
            led = "violet"
            blinks = 2
        elif low_power:
            text = f"Low-power ack ({soc:.0f}%). Start Ollama for full AI."
            haptic = "tap"
            led = "amber"
            blinks = 1
        else:
            text = f"NSL sim: '{prompt.strip()[:48]}' received. Connect Ollama for live AI."
            haptic = "double_tap"
            led = "cyan"
            blinks = 1

        return {
            "text": text[:120],
            "haptic_pattern": haptic,
            "led_color": led,
            "led_blinks": blinks,
            "provider": "offline_sim",
            "model": "nsl-offline-sim",
            "fallback_used": fallback_used,
            "latency_ms": round((time.perf_counter() - started) * 1000.0, 1),
        }
