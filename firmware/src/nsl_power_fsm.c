#include "nsl_power_fsm.h"

nsl_power_decision_t nsl_power_step(const nsl_power_inputs_t *in) {
    nsl_power_decision_t d;

    d.mode = NSL_MODE_DEEP_SLEEP;
    d.transport = NSL_TRANS_NFC;
    d.ppg_interval_s = 0U;
    d.allow_haptic = false;
    d.allow_mic = false;
    d.low_power_flag = true;

    if (in == NULL || in->soc_x100 < 1500U) {
        d.mode = NSL_MODE_CRITICAL;
        d.transport = NSL_TRANS_NFC; /* Passive host-powered recovery only */
        return d;
    }

    d.low_power_flag = (in->soc_x100 < 3000U);

    /* Preferred optical burst when hub/phone light sensor is aligned */
    if (in->tx_pending && in->optical_hub_detected && in->soc_x100 >= 2500U) {
        d.mode = NSL_MODE_BURST_TX_OPT;
        d.transport = NSL_TRANS_OPTICAL;
        d.ppg_interval_s = (in->soc_x100 >= 6000U) ? 300U : 900U;
        d.allow_haptic = (in->soc_x100 >= 3000U);
        return d;
    }

    /* Continuous 1Hz workout PPG requires healthy SoC or bright outdoor sunlight */
    if (in->workout_requested && (in->soc_x100 >= 5500U || (in->soc_x100 >= 3500U && in->lux >= 8000U))) {
        d.mode = NSL_MODE_WORKOUT_ACTIVE;
        d.transport = in->optical_hub_detected ? NSL_TRANS_OPTICAL : NSL_TRANS_BLE;
        d.ppg_interval_s = 1U; /* Real-time HR zone tracking */
        d.allow_haptic = true;
        return d;
    }

    /* Voice push-to-talk requires healthy SoC (or bright harvest) */
    if (in->ptt_requested && (in->soc_x100 >= 6000U || (in->soc_x100 >= 4500U && in->lux >= 5000U))) {
        d.mode = NSL_MODE_PTT_VOICE;
        d.transport = in->optical_hub_detected ? NSL_TRANS_OPTICAL : NSL_TRANS_BLE;
        d.ppg_interval_s = 600U;
        d.allow_haptic = true;
        d.allow_mic = true;
        return d;
    }

    /* BLE 5.4 convenience fallback when line-of-sight is unavailable */
    if (in->tx_pending && in->ble_connected && in->soc_x100 >= 4000U) {
        d.mode = NSL_MODE_BURST_TX_BLE;
        d.transport = NSL_TRANS_BLE;
        d.ppg_interval_s = 600U;
        d.allow_haptic = true;
        return d;
    }

    if (in->soc_x100 < 3500U) {
        d.mode = NSL_MODE_DEEP_SLEEP;
        d.transport = in->optical_hub_detected ? NSL_TRANS_OPTICAL : NSL_TRANS_NFC;
        d.ppg_interval_s = 0U;
        d.allow_haptic = false;
        return d;
    }

    /* Steady ambient sensing */
    d.mode = NSL_MODE_SENSE;
    d.transport = in->optical_hub_detected ? NSL_TRANS_OPTICAL : NSL_TRANS_BLE;
    d.ppg_interval_s = (in->lux >= 1000U || in->soc_x100 >= 7500U) ? 300U : 600U;
    d.allow_haptic = true;
    return d;
}
