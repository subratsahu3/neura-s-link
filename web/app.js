(() => {
  const LED_HEX = {
    off: "#334155",
    cyan: "#22d3ee",
    green: "#34d399",
    amber: "#fbbf24",
    violet: "#a78bfa",
    red: "#fb7185",
  };

  const state = {
    yaw: 0.55,
    pitch: 0.42,
    dragging: false,
    lastX: 0,
    lastY: 0,
    lux: 500,
    socPct: 68,
    ledColor: "cyan",
    ledPulse: 0.0,
    opticalBeam: 0.0,
    hapticRipple: 0.0,
    mode: "ACTIVE",
    harvestUw: 43,
  };

  // Logarithmic slider 0..100 -> 0..50000 lux (with exact inverse)
  function sliderToLux(v) {
    if (v <= 0) return 0;
    return Math.round(Math.pow(10, (v / 100) * 4.7));
  }
  function luxToSlider(lux) {
    if (lux <= 0) return 0;
    return Math.max(0, Math.min(100, (Math.log10(lux) / 4.7) * 100));
  }

  const els = {
    ringCanvas: document.getElementById("ringCanvas"),
    socChart: document.getElementById("socChart"),
    luxSlider: document.getElementById("luxSlider"),
    luxVal: document.getElementById("luxVal"),
    lightSource: document.getElementById("lightSource"),
    pvTech: document.getElementById("pvTech"),
    storageType: document.getElementById("storageType"),
    usageProfile: document.getElementById("usageProfile"),
    distSlider: document.getElementById("distSlider"),
    distVal: document.getElementById("distVal"),
    balanceBadge: document.getElementById("balanceBadge"),
    kpiHarvest: document.getElementById("kpiHarvest"),
    kpiDraw: document.getElementById("kpiDraw"),
    kpiBitrate: document.getElementById("kpiBitrate"),
    kpiDark: document.getElementById("kpiDark"),
    hudSoc: document.getElementById("hudSoc"),
    hudMode: document.getElementById("hudMode"),
    hudHarvest: document.getElementById("hudHarvest"),
    aiStatusPill: document.getElementById("aiStatusPill"),
    transportPill: document.getElementById("transportPill"),
    aiModelHint: document.getElementById("aiModelHint"),
    promptInput: document.getElementById("promptInput"),
    btnSendAi: document.getElementById("btnSendAi"),
    gestureSelect: document.getElementById("gestureSelect"),
    hrInput: document.getElementById("hrInput"),
    spo2Input: document.getElementById("spo2Input"),
    optHubCheck: document.getElementById("optHubCheck"),
    aiResponseBox: document.getElementById("aiResponseBox"),
    aiMeta: document.getElementById("aiMeta"),
    uplinkHex: document.getElementById("uplinkHex"),
    downlinkHex: document.getElementById("downlinkHex"),
    manchHex: document.getElementById("manchHex"),
    bomSummary: document.getElementById("bomSummary"),
    bomBody: document.querySelector("#bomTable tbody"),
    activityRings: document.getElementById("activityRings"),
    ringMoveVal: document.getElementById("ringMoveVal"),
    ringExVal: document.getElementById("ringExVal"),
    ringStandVal: document.getElementById("ringStandVal"),
    fitReadiness: document.getElementById("fitReadiness"),
    fitSteps: document.getElementById("fitSteps"),
    fitZone: document.getElementById("fitZone"),
    fitSleepHrv: document.getElementById("fitSleepHrv"),
    fitStepsIn: document.getElementById("fitStepsIn"),
    fitKcalIn: document.getElementById("fitKcalIn"),
    fitExIn: document.getElementById("fitExIn"),
    fitStandIn: document.getElementById("fitStandIn"),
    fitHrvIn: document.getElementById("fitHrvIn"),
    fitSleepIn: document.getElementById("fitSleepIn"),
    fitWorkoutCheck: document.getElementById("fitWorkoutCheck"),
    fitPowerNote: document.getElementById("fitPowerNote"),
    fitFrameHex: document.getElementById("fitFrameHex"),
    sleepStageBar: document.getElementById("sleepStageBar"),
    sleepStageLabels: document.getElementById("sleepStageLabels"),
    ppgCanvas: document.getElementById("ppgCanvas"),
    breathCanvas: document.getElementById("breathCanvas"),
    heartDot: document.getElementById("heartDot"),
    vitHrBadge: document.getElementById("vitHrBadge"),
    vitBreathBadge: document.getElementById("vitBreathBadge"),
    pacerOrb: document.getElementById("pacerOrb"),
    pacerPhase: document.getElementById("pacerPhase"),
    pacerSelect: document.getElementById("pacerSelect"),
    vitIbi: document.getElementById("vitIbi"),
    vitCoherence: document.getElementById("vitCoherence"),
    vitSqi: document.getElementById("vitSqi"),
    vitCost: document.getElementById("vitCost"),
    vitHrSlider: document.getElementById("vitHrSlider"),
    vitHrVal: document.getElementById("vitHrVal"),
    vitRespSlider: document.getElementById("vitRespSlider"),
    vitRespVal: document.getElementById("vitRespVal"),
    vitStatusLine: document.getElementById("vitStatusLine"),
    vitFrameHex: document.getElementById("vitFrameHex"),
    btnMeasureBurst: document.getElementById("btnMeasureBurst"),
  };

  let latestFitnessContext = {};
  let latestVitalsContext = { hr_bpm: 64, resp_rate_brpm: 11.5, ibi_ms: 938, coherence_score: 88, sqi_pct: 96 };
  let lastBeatIdx = -1;
  let burstActive = false;
  let staticMode = false;

  // --- Client-side fallback engine (for static hosting like GitHub Pages) ---
  function crc16Ccitt(bytes) {
    let crc = 0xffff;
    for (const byte of bytes) {
      crc ^= byte << 8;
      for (let i = 0; i < 8; i++) {
        crc = (crc & 0x8000) ? (((crc << 1) ^ 0x1021) & 0xffff) : ((crc << 1) & 0xffff);
      }
    }
    return crc;
  }

  function toHex(bytes) {
    return Array.from(bytes, (b) => (b & 0xff).toString(16).padStart(2, "0")).join("");
  }

  function encodeNslFrameLocal(msgType, flags, seq, nonce, payloadBytes) {
    const header = [0x4e, 0x53, 0x01, msgType, flags, (seq >> 8) & 0xff, seq & 0xff, (nonce >> 8) & 0xff, nonce & 0xff, payloadBytes.length];
    const body = header.concat(Array.from(payloadBytes));
    const crc = crc16Ccitt(body);
    return body.concat([(crc >> 8) & 0xff, crc & 0xff]);
  }

  function manchesterPreviewLocal(bytes) {
    const out = [];
    for (const byte of bytes.slice(0, 8)) {
      let sym = 0;
      for (let b = 7; b >= 0; b--) sym = (sym << 2) | (((byte >> b) & 1) ? 0x02 : 0x01);
      out.push((sym >> 8) & 0xff, sym & 0xff);
    }
    return toHex(out);
  }

  function localSimulate(params) {
    const sources = { led_indoor: [0.30, 1.0], fluorescent: [0.32, 0.96], shade: [0.50, 0.88], sunlight: [0.90, 0.78] };
    const pces = { perovskite_indoor: 0.29, asi_indoor: 0.20, gaas_multi: 0.27 };
    const stores = { supercap_100mf: [73.0, 1.8], solid_state_thin_film_3mah: [10260.0, 0.4] };
    const profiles = { idle: 6.5, balanced: 25.3, active_ai: 58.0, optical_burst: 42.0 };
    const lux = Number(params.lux || 500);
    const [kIrr, sMatch] = sources[params.light_source] || sources.led_indoor;
    const pce = pces[params.pv_tech] || 0.29;
    const [cap, leak] = stores[params.storage_type] || stores.solid_state_thin_film_3mah;
    const draw = (profiles[params.interaction_profile] || 25.3) + leak;
    const raw = (lux / 1000) * kIrr * 2.2 * 0.55 * pce * sMatch * 1000;
    const net = Math.min(10000, raw * 0.82);
    const delta = net - draw;
    const dCm = Math.max(0.5, Number(params.distance_cm || 10));
    const prxNw = 2e-3 * (7e-6 / (Math.PI * (dCm / 100) ** 2)) * (Math.cos(15 * Math.PI / 180) ** 2) * 0.78 * 1e9;
    const bitrate = (dCm <= 8 && prxNw >= 250) ? 100 : (dCm <= 20 && prxNw >= 50) ? 50 : (dCm <= 35 && prxNw >= 10) ? 10 : 0;
    let e = cap * (Number(params.initial_soc_pct || 68) / 100);
    const timeline = [];
    for (let h = 0; h <= 24; h++) {
      timeline.push({ hour: h, soc_pct: Math.max(0, Math.min(100, (e / cap) * 100)) });
      const f = h < 8 ? (lux > 100 ? 0.15 : 1) : (h <= 18 ? 1 : 0.45);
      const effNet = Math.min(10000, (lux * f / 1000) * kIrr * 2.2 * 0.55 * pce * sMatch * 1000 * 0.82);
      e = Math.max(0, Math.min(cap, e + effNet - draw));
    }
    return {
      harvest: { raw_uw: raw, net_uw: net },
      consumption: { total_uw: draw },
      balance: { delta_uw: delta, energy_positive: delta >= -0.01, dark_autonomy_hours: cap / draw },
      optical_link: { link_active: bitrate > 0, bitrate_kbps: bitrate },
      timeline,
    };
  }

  function localFitness(payload) {
    const presets = {
      desk_day: { steps: 6420, active_kcal: 310, exercise_min: 22, stand_hours: 9, hr_bpm: 70, resting_hr_bpm: 58, hrv_ms: 58, spo2_pct: 98, sleep_hours: 7.2, deep: 21, rem: 23, workout_active: false, lux: 500 },
      morning_run: { steps: 11250, active_kcal: 580, exercise_min: 42, stand_hours: 11, hr_bpm: 148, resting_hr_bpm: 56, hrv_ms: 66, spo2_pct: 98, sleep_hours: 7.8, deep: 23, rem: 24, workout_active: true, lux: 10000 },
      hiit_outdoor: { steps: 9840, active_kcal: 710, exercise_min: 48, stand_hours: 12, hr_bpm: 172, resting_hr_bpm: 55, hrv_ms: 48, spo2_pct: 97, sleep_hours: 7.0, deep: 19, rem: 22, workout_active: true, lux: 25000 },
      recovery_sleep: { steps: 2100, active_kcal: 110, exercise_min: 5, stand_hours: 5, hr_bpm: 56, resting_hr_bpm: 56, hrv_ms: 74, spo2_pct: 99, sleep_hours: 8.3, deep: 25, rem: 25, workout_active: false, lux: 40 },
    };
    const b = Object.assign({}, presets[payload.preset] || presets.desk_day, payload.preset ? {} : payload);
    const pctMax = (b.hr_bpm / 190) * 100;
    const zone = pctMax < 50 ? 0 : pctMax < 60 ? 1 : pctMax < 70 ? 2 : pctMax < 80 ? 3 : pctMax < 90 ? 4 : 5;
    const sleepScore = Math.round(Math.min(100, Math.min(45, (b.sleep_hours / 8) * 45) + 33 + Math.min(20, (b.hrv_ms / 75) * 20)));
    const ready = Math.round(Math.min(100, Math.min(30, (b.hrv_ms / 70) * 30) + 35 + (sleepScore / 100) * 25 + 10));
    const deep = b.deep || 21, rem = b.rem || 23, awake = b.sleep_hours >= 6.5 ? 6 : 11;
    const light = Math.max(10, 100 - deep - rem - awake);
    const fakePayload = [b.steps >> 8, b.steps & 255, b.active_kcal >> 8, b.active_kcal & 255, b.exercise_min >> 8, b.exercise_min & 255, b.stand_hours, b.hr_bpm, b.hrv_ms, b.spo2_pct, 0, 5, 1, sleepScore, zone, 0];
    const frame = encodeNslFrameLocal(0x06, 0x00, 1, 0x4654, fakePayload);
    return {
      lux: b.lux || state.lux,
      rings: {
        move: { value: b.active_kcal, goal: 500, pct: (b.active_kcal / 500) * 100 },
        exercise: { value: b.exercise_min, goal: 30, pct: (b.exercise_min / 30) * 100 },
        stand: { value: b.stand_hours, goal: 12, pct: (b.stand_hours / 12) * 100 },
      },
      metrics: { steps: b.steps, distance_km: Number(((b.steps * 0.76) / 1000).toFixed(2)), hr_bpm: b.hr_bpm, spo2_pct: b.spo2_pct, hrv_ms: b.hrv_ms, workout_active: Boolean(b.workout_active) },
      hr_zone: { zone },
      sleep: { score: sleepScore, duration_hours: b.sleep_hours, stages_pct: { deep, rem, light, awake } },
      readiness: { score: ready, status: ready >= 82 ? "Peak Ready" : ready >= 65 ? "Good to Train" : "Light Activity" },
      power_impact: { fitness_draw_uw: b.workout_active ? 1850 : 15.9, note: b.workout_active ? (b.lux >= 8000 ? "Outdoor light covers workout PPG!" : "Burst workout draws from storage buffer.") : "Sustainable indefinitely in 500 lux indoor light." },
      frame_hex: toHex(frame),
    };
  }

  function localVitals(payload) {
    const presets = {
      calm: { hr_bpm: 64, resp_rate_brpm: 11.5, hrv_ms: 68, spo2_pct: 99, sqi_pct: 96 },
      focus: { hr_bpm: 74, resp_rate_brpm: 14.5, hrv_ms: 52, spo2_pct: 98, sqi_pct: 94 },
      post_run: { hr_bpm: 122, resp_rate_brpm: 22.0, hrv_ms: 34, spo2_pct: 97, sqi_pct: 84 },
      stress: { hr_bpm: 96, resp_rate_brpm: 19.5, hrv_ms: 28, spo2_pct: 98, sqi_pct: 91 },
      sleep: { hr_bpm: 54, resp_rate_brpm: 10.0, hrv_ms: 78, spo2_pct: 98, sqi_pct: 97 },
    };
    const b = Object.assign({}, presets[payload.preset] || presets.calm, payload.preset ? {} : payload);
    const ibi = Math.round(60000 / Math.max(35, b.hr_bpm));
    const coh = Math.round(Math.min(100, Math.min(50, (b.hrv_ms / 75) * 50) + (b.resp_rate_brpm <= 13 ? 35 : Math.max(5, 35 - Math.abs(b.resp_rate_brpm - 10) * 2.2)) + (b.sqi_pct / 100) * 15));
    const respX10 = Math.round(b.resp_rate_brpm * 10);
    const frame = encodeNslFrameLocal(0x07, 0x00, 2, 0x5654, [b.hr_bpm, ibi >> 8, ibi & 255, respX10 >> 8, respX10 & 255, b.hrv_ms, b.spo2_pct, b.sqi_pct, 0x0e, 0x38, 50, 1]);
    return {
      heartbeat: { hr_bpm: b.hr_bpm, ibi_ms: ibi, hrv_ms: b.hrv_ms, spo2_pct: b.spo2_pct, sqi_pct: b.sqi_pct, status: b.hr_bpm <= 69 ? "Resting Optimal" : b.hr_bpm <= 95 ? "Normal" : b.hr_bpm <= 115 ? "Elevated" : "High / Exertion" },
      breath: { resp_rate_brpm: b.resp_rate_brpm, status: b.resp_rate_brpm <= 16 ? "Calm Optimal" : b.resp_rate_brpm <= 20 ? "Normal" : "Rapid / Elevated", extraction_method: "PPG Respiratory Sinus Arrhythmia (0 µW extra sensor)" },
      coherence_score: coh,
      power_cost: { burst_energy_uwh: 5.0 },
      frame_hex: toHex(frame),
    };
  }

  function localAiCommand(body) {
    const p = (body.prompt || "").toLowerCase();
    const fit = body.fitness || {};
    const vit = body.vitals || {};
    let text = `Demo sim: "${body.prompt.slice(0, 46)}" received. Run locally for Ollama/vLLM.`;
    let haptic = "double_tap", led = "cyan";
    if (/breath|respir|heart|bpm|ibi|coherence/.test(p)) {
      text = `HR ${body.hr_bpm} bpm (${vit.ibi_ms || 938} ms) | Breath ${(vit.resp_rate_brpm || 11.5).toFixed(1)}/min | Coh ${vit.coherence_score || 88}/100.`;
      haptic = "pulse_wave"; led = "cyan";
    } else if (/fit|step|kcal|ring|walk|run|exercise/.test(p)) {
      text = `${(fit.steps || 6420).toLocaleString()} steps | ${fit.active_kcal || 310} kcal | ${fit.exercise_min || 22}m ex | ${fit.stand_hours || 9}h stand.`;
      haptic = "double_tap"; led = "green";
    } else if (/solar|light|lux|battery|power|energy/.test(p)) {
      text = `SoC ${Math.round(body.soc_pct)}% | ${Math.round(body.lux)} lux. Zero-charge surplus active.`;
      haptic = "pulse_wave"; led = "green";
    }
    const enc = new TextEncoder();
    const up = encodeNslFrameLocal(0x05, 0x04, 1, 0x2233, enc.encode(body.prompt).slice(0, 128));
    const dn = encodeNslFrameLocal(0x10, 0x00, 2, 0x4455, new Uint8Array([2, 1, 2, ...enc.encode(text).slice(0, 124)]));
    return {
      transport_used: body.optical_hub_detected && body.distance_cm <= 35 ? "optical" : "ble",
      uplink_hex: toHex(up),
      downlink_hex: toHex(dn),
      manchester_preview_hex: manchesterPreviewLocal(dn),
      link_stats: { airtime_ms: 14.2, estimated_burst_energy_uj: 28.4 },
      ai: { text, provider: "browser_demo", model: "nsl-static-sim", fallback_used: true, haptic_pattern: haptic, led_color: led, led_blinks: 2 },
    };
  }

  // --- Interactive 3D Torus Smart Ring Renderer (Pure Canvas) ---
  const rctx = els.ringCanvas.getContext("2d");
  const W = els.ringCanvas.width;
  const H = els.ringCanvas.height;

  els.ringCanvas.addEventListener("pointerdown", (e) => {
    state.dragging = true;
    state.lastX = e.clientX;
    state.lastY = e.clientY;
    els.ringCanvas.setPointerCapture(e.pointerId);
  });
  els.ringCanvas.addEventListener("pointermove", (e) => {
    if (!state.dragging) return;
    state.yaw += (e.clientX - state.lastX) * 0.011;
    state.pitch = Math.max(-1.1, Math.min(1.1, state.pitch + (e.clientY - state.lastY) * 0.011));
    state.lastX = e.clientX;
    state.lastY = e.clientY;
  });
  els.ringCanvas.addEventListener("pointerup", () => { state.dragging = false; });
  els.ringCanvas.addEventListener("pointercancel", () => { state.dragging = false; });

  function project3D(x, y, z) {
    const cy = Math.cos(state.yaw), sy = Math.sin(state.yaw);
    const cp = Math.cos(state.pitch), sp = Math.sin(state.pitch);
    const x1 = x * cy + z * sy;
    const z1 = -x * sy + z * cy;
    const y2 = y * cp - z1 * sp;
    const z2 = y * sp + z1 * cp;
    const scale = 560 / (560 + z2);
    return { px: W / 2 + x1 * scale, py: H / 2 - 12 + y2 * scale, z: z2, scale };
  }

  function renderRing(ts) {
    if (!state.dragging) state.yaw += 0.0045;
    state.opticalBeam = Math.max(0, state.opticalBeam - 0.018);
    state.hapticRipple = Math.max(0, state.hapticRipple - 0.015);
    state.ledPulse = Math.max(0, state.ledPulse - 0.012);

    rctx.clearRect(0, 0, W, H);

    // Ambient light aura based on lux
    const luxNorm = Math.min(1, Math.log10(Math.max(1, state.lux) + 1) / 4.7);
    const aura = rctx.createRadialGradient(W / 2, H / 2 - 12, 20, W / 2, H / 2 - 12, 195);
    aura.addColorStop(0, `rgba(34, 211, 238, ${0.08 + luxNorm * 0.22})`);
    aura.addColorStop(0.6, `rgba(99, 102, 241, ${0.03 + luxNorm * 0.09})`);
    aura.addColorStop(1, "rgba(0,0,0,0)");
    rctx.fillStyle = aura;
    rctx.fillRect(0, 0, W, H);

    // Haptic concentric waves
    if (state.hapticRipple > 0.01) {
      for (let i = 0; i < 3; i++) {
        const prog = ((1 - state.hapticRipple) + i * 0.28) % 1;
        rctx.beginPath();
        rctx.arc(W / 2, H / 2 - 12, 95 + prog * 115, 0, Math.PI * 2);
        rctx.strokeStyle = `rgba(167, 139, 250, ${(1 - prog) * state.hapticRipple * 0.85})`;
        rctx.lineWidth = 2;
        rctx.stroke();
      }
    }

    // Build ring surface quads (outer band + inner titanium)
    const R = 96;     // Major radius
    const r = 24;     // Minor tube radius
    const uSteps = 44;
    const vSteps = 14;
    const quads = [];

    for (let i = 0; i < uSteps; i++) {
      const u0 = (i / uSteps) * Math.PI * 2;
      const u1 = ((i + 1) / uSteps) * Math.PI * 2;
      for (let j = 0; j < vSteps; j++) {
        const v0 = (j / vSteps) * Math.PI * 2;
        const v1 = ((j + 1) / vSteps) * Math.PI * 2;
        const uc = (u0 + u1) * 0.5;
        const vc = (v0 + v1) * 0.5;

        const pts = [
          [u0, v0], [u1, v0], [u1, v1], [u0, v1],
        ].map(([u, v]) => {
          const rad = R + r * Math.cos(v);
          return project3D(rad * Math.cos(u), r * Math.sin(v) * 1.45, rad * Math.sin(u));
        });

        const avgZ = (pts[0].z + pts[1].z + pts[2].z + pts[3].z) * 0.25;
        // Normal shading proxy
        const shade = Math.max(0.15, Math.min(1, 0.55 + Math.cos(vc) * 0.35 + Math.sin(uc + state.yaw) * 0.25));

        const isOuterFace = Math.cos(vc) > 0.35;
        const isInnerFace = Math.cos(vc) < -0.55;
        const isPvStrip = isOuterFace && Math.abs(Math.sin(uc * 2)) > 0.25 && Math.abs(uc - Math.PI * 1.5) > 0.35;
        const isOpticalDome = isOuterFace && Math.abs(uc - Math.PI * 1.5) <= 0.28;
        const isPpgWindow = isInnerFace && Math.abs(uc - Math.PI * 0.5) <= 0.3;

        let color;
        if (isOpticalDome) {
          const pulseBoost = state.ledPulse > 0.05 ? 1 : 0.45 + 0.2 * Math.sin(ts * 0.004);
          color = LED_HEX[state.ledColor] || LED_HEX.cyan;
          quads.push({ pts, z: avgZ, fill: color, alpha: 0.65 + pulseBoost * 0.35, stroke: true });
          continue;
        } else if (isPpgWindow) {
          color = `rgb(${Math.round(30 * shade)}, ${Math.round(215 * shade)}, ${Math.round(145 * shade)})`;
        } else if (isPvStrip) {
          // Deep indigo-solar glass that brightens with ambient lux
          const b = 75 + luxNorm * 140;
          const g = 55 + luxNorm * 120;
          const rCol = 18 + luxNorm * 35;
          color = `rgb(${Math.round(rCol * shade)}, ${Math.round(g * shade)}, ${Math.round(b * shade)})`;
        } else {
          // Grade 5 Titanium shell
          const t = Math.round(52 + 120 * shade);
          color = `rgb(${t}, ${t + 12}, ${t + 28})`;
        }
        quads.push({ pts, z: avgZ, fill: color, alpha: 1, stroke: false });
      }
    }

    quads.sort((a, b) => b.z - a.z);
    for (const q of quads) {
      rctx.beginPath();
      rctx.moveTo(q.pts[0].px, q.pts[0].py);
      rctx.lineTo(q.pts[1].px, q.pts[1].py);
      rctx.lineTo(q.pts[2].px, q.pts[2].py);
      rctx.lineTo(q.pts[3].px, q.pts[3].py);
      rctx.closePath();
      rctx.globalAlpha = q.alpha;
      rctx.fillStyle = q.fill;
      rctx.fill();
      if (q.stroke) {
        rctx.strokeStyle = "rgba(255,255,255,0.45)";
        rctx.lineWidth = 0.8;
        rctx.stroke();
      }
    }
    rctx.globalAlpha = 1;

    // Animated Optical IR/VLC data beam radiating from top transceiver dome
    const dome = project3D(0, 0, -(R + r));
    if (state.opticalBeam > 0.02) {
      const len = 110 + (1 - state.opticalBeam) * 40;
      const beamGrad = rctx.createLinearGradient(dome.px, dome.py, dome.px, dome.py - len);
      beamGrad.addColorStop(0, `rgba(34, 211, 238, ${state.opticalBeam * 0.95})`);
      beamGrad.addColorStop(1, "rgba(34, 211, 238, 0)");
      rctx.beginPath();
      rctx.moveTo(dome.px - 6, dome.py);
      rctx.lineTo(dome.px - 34, dome.py - len);
      rctx.lineTo(dome.px + 34, dome.py - len);
      rctx.lineTo(dome.px + 6, dome.py);
      rctx.closePath();
      rctx.fillStyle = beamGrad;
      rctx.fill();

      // Flying Manchester bit rings
      for (let i = 0; i < 4; i++) {
        const yOff = ((ts * 0.25 + i * 28) % len);
        rctx.beginPath();
        rctx.ellipse(dome.px, dome.py - yOff, 8 + yOff * 0.2, 3 + yOff * 0.06, 0, 0, Math.PI * 2);
        rctx.strokeStyle = `rgba(165, 243, 252, ${state.opticalBeam * (1 - yOff / len)})`;
        rctx.lineWidth = 1.6;
        rctx.stroke();
      }
    }

    // Subtle legend labels
    rctx.font = "11px system-ui, sans-serif";
    rctx.fillStyle = "rgba(148, 163, 184, 0.8)";
    rctx.fillText("PV arcs: 4×0.55 cm² • Optical: 850nm IR • Inner: PPG + Ti", 14, 22);

    requestAnimationFrame(renderRing);
  }

  // --- 24h SoC Chart ---
  function drawSocChart(timeline) {
    const c = els.socChart;
    const ctx = c.getContext("2d");
    const cw = c.width, ch = c.height;
    ctx.clearRect(0, 0, cw, ch);

    const pad = { l: 34, r: 12, t: 10, b: 22 };
    const pw = cw - pad.l - pad.r;
    const ph = ch - pad.t - pad.b;

    // Gridlines (warm editorial light palette)
    ctx.strokeStyle = "rgba(92, 100, 114, 0.16)";
    ctx.lineWidth = 1;
    ctx.font = "10px monospace";
    ctx.fillStyle = "#5c6472";
    for (const pct of [0, 25, 50, 75, 100]) {
      const y = pad.t + ph * (1 - pct / 100);
      ctx.beginPath(); ctx.moveTo(pad.l, y); ctx.lineTo(cw - pad.r, y); ctx.stroke();
      ctx.fillText(`${pct}%`, 2, y + 3);
    }

    if (!timeline || !timeline.length) return;
    const maxH = Math.max(1, timeline[timeline.length - 1].hour);

    // Fill area
    ctx.beginPath();
    timeline.forEach((pt, idx) => {
      const x = pad.l + (pt.hour / maxH) * pw;
      const y = pad.t + ph * (1 - pt.soc_pct / 100);
      if (idx === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
    });
    const lastX = pad.l + pw;
    ctx.lineTo(lastX, pad.t + ph);
    ctx.lineTo(pad.l, pad.t + ph);
    ctx.closePath();
    const grad = ctx.createLinearGradient(0, pad.t, 0, pad.t + ph);
    grad.addColorStop(0, "rgba(15, 118, 110, 0.28)");
    grad.addColorStop(1, "rgba(15, 118, 110, 0.03)");
    ctx.fillStyle = grad;
    ctx.fill();

    // Stroke curve
    ctx.beginPath();
    timeline.forEach((pt, idx) => {
      const x = pad.l + (pt.hour / maxH) * pw;
      const y = pad.t + ph * (1 - pt.soc_pct / 100);
      if (idx === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
    });
    ctx.strokeStyle = "#0f766e";
    ctx.lineWidth = 2.4;
    ctx.stroke();

    // X-axis ticks
    for (let h = 0; h <= maxH; h += 6) {
      const x = pad.l + (h / maxH) * pw;
      ctx.fillText(`${h}h`, x - 6, ch - 6);
    }
  }

  // --- API Calls ---
  let simTimer = null;
  function scheduleSimulate() {
    clearTimeout(simTimer);
    simTimer = setTimeout(runSimulation, 120);
  }

  async function runSimulation() {
    const lux = sliderToLux(Number(els.luxSlider.value));
    const distanceCm = Number(els.distSlider.value);
    state.lux = lux;
    els.luxVal.textContent = `${lux.toLocaleString()} lux`;
    els.distVal.textContent = `${distanceCm} cm`;

    const payload = {
      lux,
      light_source: els.lightSource.value,
      pv_tech: els.pvTech.value,
      storage_type: els.storageType.value,
      interaction_profile: els.usageProfile.value,
      initial_soc_pct: state.socPct,
      duration_hours: 24,
      distance_cm: distanceCm,
    };
    let data;
    try {
      if (staticMode) throw new Error("static");
      const res = await fetch("./api/simulate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      data = await res.json();
    } catch {
      staticMode = true;
      data = localSimulate(payload);
    }

    state.harvestUw = data.harvest.net_uw;
    els.kpiHarvest.textContent = `${data.harvest.net_uw.toFixed(1)} µW`;
    els.kpiDraw.textContent = `${data.consumption.total_uw.toFixed(1)} µW`;
    els.kpiBitrate.textContent = data.optical_link.link_active
      ? `${data.optical_link.bitrate_kbps} kbps`
      : "BLE fallback";
    els.kpiDark.textContent = data.balance.dark_autonomy_hours >= 24
      ? `${(data.balance.dark_autonomy_hours / 24).toFixed(1)} days`
      : `${data.balance.dark_autonomy_hours.toFixed(1)} h`;

    els.hudHarvest.textContent = `${data.harvest.net_uw >= 1000 ? (data.harvest.net_uw / 1000).toFixed(2) + " mW" : data.harvest.net_uw.toFixed(0) + " µW"}`;
    els.transportPill.textContent = data.optical_link.link_active ? "Link: Optical IR" : "Link: BLE 5.4";

    if (data.balance.energy_positive) {
      els.balanceBadge.textContent = `+${data.balance.delta_uw.toFixed(1)} µW Surplus`;
      els.balanceBadge.classList.remove("deficit");
      state.mode = "SURPLUS";
    } else {
      els.balanceBadge.textContent = `${data.balance.delta_uw.toFixed(1)} µW Deficit`;
      els.balanceBadge.classList.add("deficit");
      state.mode = "DRAINING";
    }
    els.hudMode.textContent = state.mode;
    drawSocChart(data.timeline);
  }

  // --- Daily Activity Rings Renderer ---
  function drawActivityRings(rings, readinessScore) {
    const c = els.activityRings;
    if (!c) return;
    const ctx = c.getContext("2d");
    const cx = c.width / 2, cy = c.height / 2;
    ctx.clearRect(0, 0, c.width, c.height);

    const specs = [
      { radius: 88, width: 17, color: "#e11d48", track: "rgba(225,29,72,0.13)", pct: rings.move.pct },
      { radius: 66, width: 17, color: "#65a30d", track: "rgba(101,163,13,0.14)", pct: rings.exercise.pct },
      { radius: 44, width: 17, color: "#0891b2", track: "rgba(8,145,178,0.14)", pct: rings.stand.pct },
    ];
    const start = -Math.PI / 2;

    for (const s of specs) {
      ctx.beginPath();
      ctx.arc(cx, cy, s.radius, 0, Math.PI * 2);
      ctx.strokeStyle = s.track;
      ctx.lineWidth = s.width;
      ctx.stroke();

      const frac = Math.min(1.0, Math.max(0.0, s.pct / 100));
      if (frac > 0.005) {
        ctx.beginPath();
        ctx.arc(cx, cy, s.radius, start, start + frac * Math.PI * 2);
        ctx.strokeStyle = s.color;
        ctx.lineWidth = s.width;
        ctx.lineCap = "round";
        ctx.shadowColor = s.color;
        ctx.shadowBlur = s.pct >= 100 ? 10 : 4;
        ctx.stroke();
        ctx.shadowBlur = 0;
      }
    }

    ctx.fillStyle = "#191d23";
    ctx.font = "bold 21px Georgia, serif";
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText(`${readinessScore}`, cx, cy - 5);
    ctx.fillStyle = "#5c6472";
    ctx.font = "600 9px system-ui, sans-serif";
    ctx.fillText("READY", cx, cy + 13);
    ctx.textAlign = "left";
    ctx.textBaseline = "alphabetic";
  }

  let fitTimer = null;
  function scheduleFitness() {
    clearTimeout(fitTimer);
    fitTimer = setTimeout(() => runFitnessAnalyze(), 120);
  }

  async function runFitnessAnalyze(presetName) {
    const payload = presetName
      ? { preset: presetName }
      : {
          steps: Number(els.fitStepsIn.value),
          active_kcal: Number(els.fitKcalIn.value),
          exercise_min: Number(els.fitExIn.value),
          stand_hours: Number(els.fitStandIn.value),
          hr_bpm: Number(els.hrInput.value),
          hrv_ms: Number(els.fitHrvIn.value),
          spo2_pct: Number(els.spo2Input.value),
          sleep_hours: Number(els.fitSleepIn.value),
          workout_active: els.fitWorkoutCheck.checked,
          lux: state.lux,
        };

    try {
      let d;
      try {
        if (staticMode) throw new Error("static");
        const res = await fetch("./api/fitness/analyze", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        });
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        d = await res.json();
      } catch {
        staticMode = true;
        d = localFitness(payload);
      }

      if (presetName) {
        els.fitStepsIn.value = d.metrics.steps;
        els.fitKcalIn.value = d.rings.move.value;
        els.fitExIn.value = d.rings.exercise.value;
        els.fitStandIn.value = d.rings.stand.value;
        els.hrInput.value = d.metrics.hr_bpm;
        els.spo2Input.value = d.metrics.spo2_pct;
        els.fitHrvIn.value = d.metrics.hrv_ms;
        els.fitSleepIn.value = d.sleep.duration_hours;
        els.fitWorkoutCheck.checked = d.metrics.workout_active;
        // Keep ambient light simulator synced with the chosen fitness scenario
        if (typeof d.lux === "number") {
          els.luxSlider.value = luxToSlider(d.lux).toFixed(1);
          els.lightSource.value = d.lux >= 8000 ? "sunlight" : "led_indoor";
          runSimulation();
        }
      }

      drawActivityRings(d.rings, d.readiness.score);
      els.ringMoveVal.textContent = `${d.rings.move.value}/${d.rings.move.goal} kcal`;
      els.ringExVal.textContent = `${d.rings.exercise.value}/${d.rings.exercise.goal} min`;
      els.ringStandVal.textContent = `${d.rings.stand.value}/${d.rings.stand.goal} hrs`;

      els.fitReadiness.textContent = `${d.readiness.score} • ${d.readiness.status}`;
      els.fitSteps.textContent = `${d.metrics.steps.toLocaleString()} (${d.metrics.distance_km} km)`;
      els.fitZone.textContent = `Z${d.hr_zone.zone} • ${d.metrics.hr_bpm} bpm`;
      els.fitSleepHrv.textContent = `${d.sleep.score}/100 • ${d.metrics.hrv_ms} ms`;

      els.fitPowerNote.textContent = `${d.power_impact.fitness_draw_uw} µW — ${d.power_impact.note}`;
      els.fitFrameHex.textContent = d.frame_hex;

      const st = d.sleep.stages_pct;
      els.sleepStageBar.replaceChildren();
      [
        { pct: st.deep, color: "#6366f1", title: `Deep ${st.deep}%`, op: "1" },
        { pct: st.rem, color: "#22d3ee", title: `REM ${st.rem}%`, op: "1" },
        { pct: st.light, color: "#38bdf8", title: `Light ${st.light}%`, op: "0.45" },
        { pct: st.awake, color: "#fbbf24", title: `Awake ${st.awake}%`, op: "1" },
      ].forEach((seg) => {
        const div = document.createElement("div");
        div.style.width = `${seg.pct}%`;
        div.style.background = seg.color;
        div.style.opacity = seg.op;
        div.title = seg.title;
        els.sleepStageBar.appendChild(div);
      });
      els.sleepStageLabels.textContent = `Deep ${st.deep}% • REM ${st.rem}% • Light ${st.light}% • Awake ${st.awake}%`;

      latestFitnessContext = {
        steps: d.metrics.steps,
        active_kcal: d.rings.move.value,
        exercise_min: d.rings.exercise.value,
        stand_hours: d.rings.stand.value,
        hrv_ms: d.metrics.hrv_ms,
        readiness_score: d.readiness.score,
        sleep_score: d.sleep.score,
        hr_zone: d.hr_zone.zone,
      };
    } catch (err) {
      els.fitPowerNote.textContent = `Network error: ${err.message}`;
    }
  }

  // --- Live Heartbeat (PPG) & Breath (RSA) Oscilloscope ---
  function renderVitalsWaves(ts) {
    const tSec = ts / 1000;
    const hr = Number(els.vitHrSlider.value) || 64;
    const brpm = Number(els.vitRespSlider.value) || 11.5;
    const beatPeriod = 60 / Math.max(35, hr);
    const respPeriod = 60 / Math.max(3, brpm);

    // Pulse indicator synced to actual BPM
    const beatIdx = Math.floor(tSec / beatPeriod);
    if (beatIdx !== lastBeatIdx) {
      lastBeatIdx = beatIdx;
      els.heartDot.classList.add("beat");
      setTimeout(() => els.heartDot.classList.remove("beat"), 110);
    }

    // Draw PPG waveform (6 seconds scrolling window)
    const pc = els.ppgCanvas;
    if (pc) {
      const pctx = pc.getContext("2d");
      const pw = pc.width, ph = pc.height;
      pctx.clearRect(0, 0, pw, ph);
      // Grid
      pctx.strokeStyle = "rgba(148,163,184,0.1)";
      pctx.lineWidth = 1;
      for (let gx = 0; gx < pw; gx += 45) { pctx.beginPath(); pctx.moveTo(gx, 0); pctx.lineTo(gx, ph); pctx.stroke(); }
      for (let gy = 20; gy < ph; gy += 30) { pctx.beginPath(); pctx.moveTo(0, gy); pctx.lineTo(pw, gy); pctx.stroke(); }

      const winS = 6.0;
      pctx.beginPath();
      for (let x = 0; x <= pw; x += 2) {
        const sampleT = tSec - winS + (x / pw) * winS;
        const rPhase = (2 * Math.PI * sampleT) / respPeriod;
        const localP = beatPeriod * (1 - 0.045 * Math.sin(rPhase));
        const phi = (((sampleT % localP) + localP) % localP) / localP;
        const systolic = 0.92 * Math.exp(-Math.pow((phi - 0.19) / 0.065, 2));
        const diastolic = 0.34 * Math.exp(-Math.pow((phi - 0.44) / 0.11, 2));
        const val = systolic + diastolic + 0.08 * Math.sin(rPhase);
        const y = ph - 16 - val * (ph - 34);
        if (x === 0) pctx.moveTo(x, y); else pctx.lineTo(x, y);
      }
      pctx.strokeStyle = "#fb7185";
      pctx.lineWidth = 2.2;
      pctx.shadowColor = "rgba(251,113,133,0.65)";
      pctx.shadowBlur = 8;
      pctx.stroke();
      pctx.shadowBlur = 0;
    }

    // Draw Breath waveform (12 seconds scrolling window)
    const bc = els.breathCanvas;
    if (bc) {
      const bctx = bc.getContext("2d");
      const bw = bc.width, bh = bc.height;
      bctx.clearRect(0, 0, bw, bh);
      bctx.strokeStyle = "rgba(148,163,184,0.1)";
      bctx.lineWidth = 1;
      bctx.beginPath(); bctx.moveTo(0, bh / 2); bctx.lineTo(bw, bh / 2); bctx.stroke();

      const winS = 12.0;
      bctx.beginPath();
      for (let x = 0; x <= bw; x += 2) {
        const sampleT = tSec - winS + (x / bw) * winS;
        const rPhase = (2 * Math.PI * sampleT) / respPeriod;
        const val = 0.5 + 0.5 * Math.sin(rPhase - Math.PI / 2);
        const y = bh - 14 - val * (bh - 28);
        if (x === 0) bctx.moveTo(x, y); else bctx.lineTo(x, y);
      }
      bctx.strokeStyle = "#22d3ee";
      bctx.lineWidth = 2.2;
      bctx.shadowColor = "rgba(34,211,238,0.6)";
      bctx.shadowBlur = 8;
      bctx.stroke();
      bctx.shadowBlur = 0;
    }

    // Guided breath pacer orb animation
    const pacerMode = els.pacerSelect.value;
    let orbLevel = 0.5 + 0.5 * Math.sin((2 * Math.PI * tSec) / respPeriod - Math.PI / 2);
    let phaseLabel = Math.cos((2 * Math.PI * tSec) / respPeriod - Math.PI / 2) >= 0 ? "Inhale" : "Exhale";
    if (pacerMode === "box") {
      const c = tSec % 16;
      if (c < 4) { orbLevel = c / 4; phaseLabel = "Inhale"; }
      else if (c < 8) { orbLevel = 1; phaseLabel = "Hold"; }
      else if (c < 12) { orbLevel = 1 - (c - 8) / 4; phaseLabel = "Exhale"; }
      else { orbLevel = 0; phaseLabel = "Hold"; }
    } else if (pacerMode === "relax_478") {
      const c = tSec % 19;
      if (c < 4) { orbLevel = c / 4; phaseLabel = "Inhale"; }
      else if (c < 11) { orbLevel = 1; phaseLabel = "Hold"; }
      else { orbLevel = 1 - (c - 11) / 8; phaseLabel = "Exhale"; }
    } else if (pacerMode === "resonant") {
      const c = tSec % 10;
      if (c < 5) { orbLevel = c / 5; phaseLabel = "Inhale"; }
      else { orbLevel = 1 - (c - 5) / 5; phaseLabel = "Exhale"; }
    }
    els.pacerOrb.style.transform = `scale(${(0.7 + orbLevel * 0.65).toFixed(2)})`;
    els.pacerPhase.textContent = phaseLabel;

    requestAnimationFrame(renderVitalsWaves);
  }

  let vitTimer = null;
  function scheduleVitals() {
    clearTimeout(vitTimer);
    vitTimer = setTimeout(() => runVitalsMeasure(), 120);
  }

  async function runVitalsMeasure(presetName) {
    const hrVal = Number(els.vitHrSlider.value);
    const respVal = Number(els.vitRespSlider.value);
    els.vitHrVal.textContent = `${hrVal} bpm`;
    els.vitRespVal.textContent = `${respVal.toFixed(1)} /min`;

    const payload = presetName
      ? { preset: presetName, pacer: els.pacerSelect.value }
      : {
          hr_bpm: hrVal,
          resp_rate_brpm: respVal,
          hrv_ms: Number(els.fitHrvIn.value),
          spo2_pct: Number(els.spo2Input.value),
          pacer: els.pacerSelect.value,
        };
    try {
      let d;
      try {
        if (staticMode) throw new Error("static");
        const res = await fetch("./api/vitals/measure", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        });
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        d = await res.json();
      } catch {
        staticMode = true;
        d = localVitals(payload);
      }
      if (presetName) {
        els.vitHrSlider.value = d.heartbeat.hr_bpm;
        els.vitRespSlider.value = d.breath.resp_rate_brpm;
        els.vitHrVal.textContent = `${d.heartbeat.hr_bpm} bpm`;
        els.vitRespVal.textContent = `${d.breath.resp_rate_brpm.toFixed(1)} /min`;
        els.hrInput.value = Math.round(d.heartbeat.hr_bpm);
        els.spo2Input.value = d.heartbeat.spo2_pct;
        els.fitHrvIn.value = d.heartbeat.hrv_ms;
      }

      els.vitHrBadge.textContent = `${d.heartbeat.hr_bpm} bpm • ${d.heartbeat.status}`;
      els.vitBreathBadge.textContent = `${d.breath.resp_rate_brpm.toFixed(1)} /min • ${d.breath.status}`;
      els.vitIbi.textContent = `${d.heartbeat.ibi_ms} ms`;
      els.vitCoherence.textContent = `${d.coherence_score}/100`;
      els.vitSqi.textContent = `${d.heartbeat.sqi_pct}%`;
      els.vitCost.textContent = `${d.power_cost.burst_energy_uwh} µWh`;
      els.vitStatusLine.textContent = `${d.breath.extraction_method}`;
      els.vitFrameHex.textContent = d.frame_hex;

      latestVitalsContext = {
        resp_rate_brpm: d.breath.resp_rate_brpm,
        ibi_ms: d.heartbeat.ibi_ms,
        coherence_score: d.coherence_score,
        sqi_pct: d.heartbeat.sqi_pct,
      };
    } catch (err) {
      els.vitStatusLine.textContent = `Network error: ${err.message}`;
    }
  }

  async function triggerBurstCapture() {
    if (burstActive) return;
    burstActive = true;
    els.btnMeasureBurst.disabled = true;
    state.opticalBeam = 1.0;
    state.ledColor = "green";
    state.ledPulse = 1.0;
    els.vitStatusLine.textContent = "Capturing optical PPG heartbeat & breath burst…";
    let step = 0;
    const iv = setInterval(() => {
      step++;
      els.btnMeasureBurst.textContent = `Measuring… ${step * 20}%`;
      if (step >= 5) {
        clearInterval(iv);
        runVitalsMeasure().finally(() => {
          state.hapticRipple = 1.0;
          state.opticalBeam = 1.0;
          els.btnMeasureBurst.textContent = "Measure 10s Burst";
          els.btnMeasureBurst.disabled = false;
          burstActive = false;
        });
      }
    }, 300);
  }

  async function sendAiCommand() {
    const prompt = els.promptInput.value.trim();
    if (!prompt) return;
    els.btnSendAi.disabled = true;
    els.btnSendAi.textContent = "Syncing…";
    state.ledColor = "violet";
    state.ledPulse = 1.0;

    try {
      const body = {
        prompt,
        soc_pct: state.socPct,
        lux: state.lux,
        hr_bpm: Number(els.hrInput.value),
        spo2_pct: Number(els.spo2Input.value),
        gesture: els.gestureSelect.value,
        optical_hub_detected: els.optHubCheck.checked,
        ble_connected: true,
        distance_cm: Number(els.distSlider.value),
        fitness: latestFitnessContext,
        vitals: latestVitalsContext,
      };
      let data;
      try {
        if (staticMode) throw new Error("static");
        const res = await fetch("./api/ai/command", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        });
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        data = await res.json();
      } catch {
        staticMode = true;
        data = localAiCommand(body);
      }

      const ai = data.ai;
      els.aiResponseBox.querySelector(".ai-reply-text").textContent = ai.text;
      els.aiMeta.textContent = `${data.transport_used.toUpperCase()} • ${ai.provider}/${ai.model}${ai.fallback_used ? " (fallback)" : ""} • haptic=${ai.haptic_pattern} • led=${ai.led_color}×${ai.led_blinks} • ${data.link_stats.airtime_ms} ms (${data.link_stats.estimated_burst_energy_uj} µJ)`;
      els.uplinkHex.textContent = data.uplink_hex;
      els.downlinkHex.textContent = data.downlink_hex;
      els.manchHex.textContent = data.manchester_preview_hex;

      state.ledColor = ai.led_color || "cyan";
      state.ledPulse = 1.0;
      if (data.transport_used === "optical") state.opticalBeam = 1.0;
      state.hapticRipple = 1.0;
    } catch (err) {
      els.aiResponseBox.querySelector(".ai-reply-text").textContent = `Error: ${err.message}`;
      state.ledColor = "red";
      state.ledPulse = 1.0;
    } finally {
      els.btnSendAi.disabled = false;
      els.btnSendAi.textContent = "Send via Ring";
    }
  }

  async function loadAiStatus() {
    try {
      const res = await fetch("./api/ai/status");
      if (!res.ok) throw new Error("static");
      const s = await res.json();
      if (s.reachable) {
        els.aiStatusPill.textContent = `AI: Live (${s.provider})`;
        els.aiStatusPill.classList.add("pill-live");
        els.aiModelHint.textContent = `Connected: ${s.model} @ ${s.base_url}`;
      } else {
        els.aiStatusPill.textContent = "AI: Offline Sim Fallback";
        els.aiModelHint.textContent = `Waiting for Ollama (${s.base_url}) — using local sim`;
      }
    } catch {
      staticMode = true;
      els.aiStatusPill.textContent = "AI: Interactive Web Demo";
      els.aiModelHint.textContent = "Run locally with Python to connect Ollama / vLLM";
    }
  }

  async function loadBom() {
    try {
      let res = await fetch("./api/hardware/bom");
      if (!res.ok) res = await fetch("./ring_flex_netlist.json");
      const data = await res.json();
      let totalUsd = 0;
      els.bomBody.innerHTML = "";
      for (const c of data.components || []) {
        totalUsd += Number(c.est_usd || 0);
        const tr = document.createElement("tr");
        tr.innerHTML = `<td><code>${c.ref}</code></td><td>${c.part}</td><td><code>${c.rail}</code></td><td>${c.avg_power_uw}</td><td>$${Number(c.est_usd).toFixed(2)}</td>`;
        els.bomBody.appendChild(tr);
      }
      els.bomSummary.textContent = `${data.pcb.layers}-layer rigid-flex • ${data.pcb.target_ip_rating} • ~$${totalUsd.toFixed(0)} est`;
    } catch {
      els.bomSummary.textContent = "BOM unavailable";
    }
  }

  // Event bindings
  [els.luxSlider, els.lightSource, els.pvTech, els.storageType, els.usageProfile, els.distSlider]
    .forEach((el) => el.addEventListener("input", scheduleSimulate));

  [els.fitStepsIn, els.fitKcalIn, els.fitExIn, els.fitStandIn, els.fitHrvIn, els.fitSleepIn, els.fitWorkoutCheck, els.hrInput, els.spo2Input]
    .forEach((el) => el.addEventListener("input", scheduleFitness));

  document.querySelectorAll(".fit-preset").forEach((btn) => {
    btn.addEventListener("click", () => {
      runFitnessAnalyze(btn.dataset.preset);
      state.hapticRipple = 0.8;
    });
  });

  [els.vitHrSlider, els.vitRespSlider, els.pacerSelect].forEach((el) =>
    el.addEventListener("input", scheduleVitals)
  );
  document.querySelectorAll(".vit-preset").forEach((btn) => {
    btn.addEventListener("click", () => {
      runVitalsMeasure(btn.dataset.preset);
      state.ledColor = "cyan";
      state.ledPulse = 1.0;
    });
  });
  els.btnMeasureBurst.addEventListener("click", triggerBurstCapture);

  document.getElementById("btnOpticalPulse").addEventListener("click", () => {
    state.opticalBeam = 1.0; state.ledColor = "cyan"; state.ledPulse = 1.0;
  });
  document.getElementById("btnHapticTest").addEventListener("click", () => {
    state.hapticRipple = 1.0; state.ledColor = "violet"; state.ledPulse = 1.0;
  });
  document.getElementById("btnPresetOffice").addEventListener("click", () => {
    els.luxSlider.value = luxToSlider(500).toFixed(1); els.lightSource.value = "led_indoor"; scheduleSimulate(); scheduleFitness();
  });
  document.getElementById("btnPresetSun").addEventListener("click", () => {
    els.luxSlider.value = luxToSlider(10000).toFixed(1); els.lightSource.value = "sunlight"; scheduleSimulate(); scheduleFitness();
  });
  els.luxSlider.addEventListener("input", scheduleFitness);
  els.btnSendAi.addEventListener("click", sendAiCommand);
  els.promptInput.addEventListener("keydown", (e) => { if (e.key === "Enter") sendAiCommand(); });

  // Bootstrap
  els.luxSlider.value = luxToSlider(500).toFixed(1); // exact 500 lux office default
  els.hudSoc.textContent = `${state.socPct}%`;
  loadAiStatus();
  loadBom();
  runSimulation();
  runFitnessAnalyze("desk_day");
  runVitalsMeasure("calm");
  requestAnimationFrame(renderRing);
  requestAnimationFrame(renderVitalsWaves);
})();
