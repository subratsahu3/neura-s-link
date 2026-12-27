#ifndef NSL_POWER_FSM_H
#define NSL_POWER_FSM_H

#include <stdbool.h>
#include <stdint.h>
#include "nsl_protocol.h"

#ifdef __cplusplus
extern "C" {
#endif

typedef enum {
    NSL_MODE_CRITICAL     = 0, /* <15% SoC: harvest + passive NFC only */
    NSL_MODE_DEEP_SLEEP   = 1, /* 15-35% SoC: RTC + tap wake */
    NSL_MODE_SENSE        = 2, /* 35-60% SoC: adaptive PPG/temp/IMU */
    NSL_MODE_BURST_TX_OPT = 3, /* Optical IR/VLC link transfer */
    NSL_MODE_BURST_TX_BLE   = 4, /* BLE 5.4 convenience fallback */
    NSL_MODE_PTT_VOICE      = 5, /* >=60% SoC: burst MEMS mic capture */
    NSL_MODE_WORKOUT_ACTIVE = 6  /* Continuous 1Hz HR/zone PPG + step tracking */
} nsl_power_mode_t;

typedef struct {
    uint16_t soc_x100;         /* 0..10000 => 0.00%..100.00% */
    uint16_t lux;              /* Measured ambient illuminance */
    bool optical_hub_detected; /* Photodiode sees hub/desk pad beacon */
    bool tx_pending;           /* Outgoing frame waiting */
    bool ptt_requested;        /* User double-tap-hold voice intent */
    bool workout_requested;    /* Active fitness workout session */
    bool ble_connected;        /* Companion BLE session available */
} nsl_power_inputs_t;

typedef struct {
    nsl_power_mode_t mode;
    nsl_transport_t transport;
    uint16_t ppg_interval_s;
    bool allow_haptic;
    bool allow_mic;
    bool low_power_flag;
} nsl_power_decision_t;

nsl_power_decision_t nsl_power_step(const nsl_power_inputs_t *in);

#ifdef __cplusplus
}
#endif

#endif /* NSL_POWER_FSM_H */
