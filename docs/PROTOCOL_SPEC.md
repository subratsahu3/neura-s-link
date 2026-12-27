# Neura S Link — Wire Protocol Specification (NSL v1)

NSL v1 is a compact, framing-safe binary protocol shared identically across:
- **Optical Primary** (850 nm IR / Visible µLED, Manchester-OOK)
- **BLE 5.4 GATT** (custom characteristic UUID)
- **NFC Type 2 NDEF** (opaque binary record)

---

## 1. Frame Structure (12 to 140 Bytes)

```text
+---------+---------+------+-------+--------+-------+-----+-----------------+--------+
|  MAGIC  | VERSION | TYPE | FLAGS |  SEQ   | NONCE | LEN |     PAYLOAD     | CRC-16 |
|  2 B    |   1 B   | 1 B  |  1 B  |  2 B   |  2 B  | 1 B |   0 .. 128 B    |  2 B   |
+---------+---------+------+-------+--------+-------+-----+-----------------+--------+
  0x4E53    0x01      u8     u8      BE u16  BE u16   u8     TLV / UTF-8      BE u16
```

- **MAGIC:** `0x4E, 0x53` (ASCII `"NS"`) — fast sync anchor for optical streams.
- **VERSION:** `0x01`.
- **TYPE (Message Types):**
  - `0x01` `HEARTBEAT` — ring telemetry & SoC status beacon
  - `0x02` `BIOMETRICS` — packed HR, SpO₂, skin temp, lux, SoC
  - `0x03` `GESTURE` — tap/double-tap/triple-tap/tilt intent
  - `0x04` `VOICE_BURST` — compressed audio snippet chunk (ADPCM)
  - `0x05` `AI_PROMPT` — text/intent prompt uplink to gateway
  - `0x06` `FITNESS_SNAPSHOT` — 16-byte activity rings, HRV, sleep & HR zone record
  - `0x07` `VITALS_STREAM` — 12-byte live heartbeat (PPG HR/IBI/SQI) & breath rate (RSA) frame
  - `0x10` `AI_RESPONSE` — compact downlink reply + haptic/LED cue
  - `0x11` `HAPTIC_CMD` — direct feedback pattern command
  - `0x12` `ACK` — delivery confirmation (carries echoed `seq`)
  - `0x13` `TIME_SYNC` — host UTC epoch sync
  - `0x14` `WORKOUT_CMD` — start/stop continuous 1 Hz workout PPG + zone haptic alerts
  - `0x1F` `ERR_NACK` — CRC / replay / brownout rejection code
- **FLAGS (bitfield):**
  - Bits `1:0` — Transport: `00` = Optical IR/VLC, `01` = BLE 5.4, `10` = NFC, `11` = Auto/Sim
  - Bit `2` (`0x04`) — `ACK_REQ`: sender requests ACK frame
  - Bit `3` (`0x08`) — `ENCRYPTED`: AES-128-CCM payload (production mode)
  - Bit `4` (`0x10`) — `LOW_POWER`: sender is below 30% SoC, request short reply
  - Bits `7:5` — Reserved (`0`)
- **SEQ:** Big-endian 16-bit monotonic sequence number (wraps cleanly modulo 65536).
- **NONCE:** Big-endian 16-bit per-frame replay guard token. Gateways maintain a sliding window of recent `(seq, nonce)` pairs and reject duplicates.
- **LEN:** Payload byte length (`0..128`).
- **CRC-16:** Big-endian `CRC-16/CCITT-FALSE` (poly `0x1021`, init `0xFFFF`, no reflect, xorout `0x0000`) computed across bytes `[0 .. 10 + LEN - 1]`.

---

## 2. Optical Physical Layer (Manchester-OOK)

To ensure DC balance (zero visible flicker and easy AC-coupled photodiode recovery under fluorescent/LED ambient noise):
- **Preamble:** `0xAA 0xAA` (16 alternating edges for clock recovery)
- **Start-of-Frame Delimiter (SFD):** `0xD5`
- **Bit Encoding (IEEE 802.3 Manchester):**
  - Logic `1` → `10` (high-to-low transition)
  - Logic `0` → `01` (low-to-high transition)
- **Carrier Modulation:** Optional 38 kHz / 500 kHz sub-carrier notch to reject 100/120 Hz indoor room lamp flicker.
- **Adaptive Bitrate:**
  - `d ≤ 8 cm`: 100 kbps (fast burst, minimal LED on-time)
  - `8 < d ≤ 20 cm`: 50 kbps
  - `20 < d ≤ 35 cm`: 10 kbps
  - `d > 35 cm` or no optical lock: fallback to BLE 5.4

---

## 3. Compact `AI_RESPONSE` Payload Format

Downlink payload fits comfortably inside **128 bytes** so an entire AI answer + actuation fits in a single ~10–15 ms optical burst:

```text
Byte 0: haptic_id  (0=none, 1=tap, 2=double_tap, 3=triple_alert, 4=pulse_wave, 5=long_confirm, 6=sos)
Byte 1: led_color  (0=off, 1=cyan, 2=green, 3=amber, 4=violet, 5=red)
Byte 2: led_blinks (0..10)
Byte 3..N: UTF-8 concise summary (max 124 bytes, truncated cleanly on word boundary)
```

---

## 4. Compact `BIOMETRICS` Payload Format (10 Bytes Fixed)

```text
Bytes 0..1: soc_x100     (u16 BE, e.g., 7245 = 72.45%)
Bytes 2..3: lux_clamped  (u16 BE, 0..65535 lux)
Byte  4:    hr_bpm       (u8, 0..255)
Byte  5:    spo2_pct     (u8, 0..100)
Bytes 6..7: temp_c_x100  (i16 BE, e.g., 3645 = 36.45 C)
Byte  8:    imu_state    (u8: 0=still, 1=walk, 2=gesture_tap, 3=double_tap, 4=ptt_hold)
Byte  9:    power_mode   (u8 matching nsl_power_mode_t enum)
```

---

## 5. Compact `FITNESS_SNAPSHOT` Payload Format (16 Bytes Fixed)

```text
Bytes 0..1:   steps         (u16 BE, hardware pedometer count)
Bytes 2..3:   active_kcal   (u16 BE, Move ring energy)
Bytes 4..5:   exercise_min  (u16 BE, Exercise ring minutes)
Byte  6:      stand_hours   (u8, 0..24 Stand ring hours)
Byte  7:      hr_bpm        (u8, 30..230 bpm)
Byte  8:      hrv_ms        (u8, RMSSD ms, 5..250)
Byte  9:      spo2_pct      (u8, 70..100%)
Bytes 10..11: temp_delta    (i16 BE, C x 100 from baseline)
Byte  12:     activity_st   (u8: 0=rest, 1=walk, 2=run, 3=workout, 4=sleep)
Byte  13:     sleep_score   (u8, 0..100)
Byte  14:     workout_zone  (u8, 0..5 HR Zone)
Byte  15:     reserved      (u8, 0x00)
```

---

## 6. Compact `VITALS_STREAM` Payload Format (12 Bytes Fixed)

```text
Byte  0:      hr_bpm        (u8, 30..230 bpm)
Bytes 1..2:   ibi_ms        (u16 BE, inter-beat R-R interval ms)
Bytes 3..4:   resp_x10      (u16 BE, breaths/min x 10 via PPG RSA)
Byte  5:      hrv_ms        (u8, RMSSD ms)
Byte  6:      spo2_pct      (u8, 70..100%)
Byte  7:      sqi_pct       (u8, optical signal quality 0..100%)
Bytes 8..9:   temp_c_x100   (i16 BE, skin temp C x 100)
Byte  10:     breath_phase  (u8, 0..100% inhale/exhale phase)
Byte  11:     flags         (u8, bit0=guided pacer active)
```
