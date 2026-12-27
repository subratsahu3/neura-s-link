#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "nsl_protocol.h"
#include "nsl_power_fsm.h"

int main(void) {
    nsl_frame_t tx;
    nsl_frame_t rx;
    uint8_t wire[NSL_MAX_FRAME_SIZE];
    uint8_t manch[64];
    int enc_len;
    nsl_status_t st;
    const char *msg = "ping-ai";

    memset(&tx, 0, sizeof(tx));
    tx.msg_type = NSL_MSG_AI_PROMPT;
    tx.flags = NSL_TRANS_OPTICAL | NSL_FLAG_ACK_REQ;
    tx.seq = 42U;
    tx.nonce = 0xBEEFU;
    tx.payload_len = (uint8_t)strlen(msg);
    memcpy(tx.payload, msg, tx.payload_len);

    enc_len = nsl_frame_encode(&tx, wire, sizeof(wire));
    assert(enc_len == (int)(NSL_HEADER_SIZE + strlen(msg) + NSL_CRC_SIZE));

    st = nsl_frame_decode(wire, (size_t)enc_len, &rx);
    assert(st == NSL_OK);
    assert(rx.seq == 42U);
    assert(rx.nonce == 0xBEEFU);
    assert(rx.payload_len == tx.payload_len);
    assert(memcmp(rx.payload, msg, rx.payload_len) == 0);

    /* Tamper check must fail CRC */
    wire[10] ^= 0x01U;
    assert(nsl_frame_decode(wire, (size_t)enc_len, &rx) == NSL_ERR_CRC);

    /* Manchester encoding: 0xA5 -> 10100101 -> 10 01 10 01 01 10 01 10 = 0x9966 */
    {
        uint8_t sample[1] = { 0xA5U };
        int mlen = nsl_manchester_encode(sample, 1U, manch, sizeof(manch));
        assert(mlen == 2);
        assert(manch[0] == 0x99U && manch[1] == 0x66U);
    }

    /* Power FSM checks */
    {
        nsl_power_inputs_t in = { 1200U, 100U, true, true, true, false, true };
        nsl_power_decision_t d = nsl_power_step(&in);
        assert(d.mode == NSL_MODE_CRITICAL && d.transport == NSL_TRANS_NFC && !d.allow_mic);
    }
    {
        nsl_power_inputs_t in = { 2800U, 400U, true, true, false, false, true };
        nsl_power_decision_t d = nsl_power_step(&in);
        assert(d.mode == NSL_MODE_BURST_TX_OPT && d.transport == NSL_TRANS_OPTICAL && d.low_power_flag);
    }
    {
        nsl_power_inputs_t in = { 7500U, 500U, false, true, true, false, true };
        nsl_power_decision_t d = nsl_power_step(&in);
        assert(d.mode == NSL_MODE_PTT_VOICE && d.allow_mic && d.transport == NSL_TRANS_BLE);
    }
    {
        nsl_power_inputs_t in = { 6200U, 10000U, false, false, false, true, true };
        nsl_power_decision_t d = nsl_power_step(&in);
        assert(d.mode == NSL_MODE_WORKOUT_ACTIVE && d.ppg_interval_s == 1U && d.allow_haptic);
    }

    printf("NSL C firmware tests PASSED\n");
    return 0;
}
