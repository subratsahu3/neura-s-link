#include "nsl_protocol.h"
#include <string.h>

uint16_t nsl_crc16_ccitt(const uint8_t *data, size_t len) {
    uint16_t crc = 0xFFFFU;
    size_t i;
    int bit;

    if (data == NULL && len > 0U) {
        return crc;
    }
    for (i = 0U; i < len; ++i) {
        crc ^= (uint16_t)((uint16_t)data[i] << 8);
        for (bit = 0; bit < 8; ++bit) {
            if ((crc & 0x8000U) != 0U) {
                crc = (uint16_t)((crc << 1) ^ 0x1021U);
            } else {
                crc = (uint16_t)(crc << 1);
            }
        }
    }
    return crc;
}

int nsl_frame_encode(const nsl_frame_t *frame, uint8_t *out_buf, size_t out_cap) {
    size_t body_len;
    size_t total_len;
    uint16_t crc;

    if (frame == NULL || out_buf == NULL) {
        return NSL_ERR_ARG;
    }
    if (frame->payload_len > NSL_MAX_PAYLOAD) {
        return NSL_ERR_LENGTH;
    }
    body_len = NSL_HEADER_SIZE + (size_t)frame->payload_len;
    total_len = body_len + NSL_CRC_SIZE;
    if (out_cap < total_len) {
        return NSL_ERR_LENGTH;
    }

    out_buf[0] = NSL_MAGIC_0;
    out_buf[1] = NSL_MAGIC_1;
    out_buf[2] = NSL_VERSION;
    out_buf[3] = frame->msg_type;
    out_buf[4] = frame->flags;
    out_buf[5] = (uint8_t)(frame->seq >> 8);
    out_buf[6] = (uint8_t)(frame->seq & 0xFFU);
    out_buf[7] = (uint8_t)(frame->nonce >> 8);
    out_buf[8] = (uint8_t)(frame->nonce & 0xFFU);
    out_buf[9] = frame->payload_len;

    if (frame->payload_len > 0U) {
        memcpy(&out_buf[NSL_HEADER_SIZE], frame->payload, frame->payload_len);
    }

    crc = nsl_crc16_ccitt(out_buf, body_len);
    out_buf[body_len] = (uint8_t)(crc >> 8);
    out_buf[body_len + 1U] = (uint8_t)(crc & 0xFFU);

    return (int)total_len;
}

nsl_status_t nsl_frame_decode(const uint8_t *in_buf, size_t in_len, nsl_frame_t *out_frame) {
    uint8_t payload_len;
    size_t body_len;
    uint16_t expected_crc;
    uint16_t got_crc;

    if (in_buf == NULL || out_frame == NULL) {
        return NSL_ERR_ARG;
    }
    if (in_len < (NSL_HEADER_SIZE + NSL_CRC_SIZE)) {
        return NSL_ERR_LENGTH;
    }
    if (in_buf[0] != NSL_MAGIC_0 || in_buf[1] != NSL_MAGIC_1) {
        return NSL_ERR_MAGIC;
    }
    if (in_buf[2] != NSL_VERSION) {
        return NSL_ERR_VERSION;
    }
    payload_len = in_buf[9];
    if (payload_len > NSL_MAX_PAYLOAD) {
        return NSL_ERR_LENGTH;
    }
    body_len = NSL_HEADER_SIZE + (size_t)payload_len;
    if (in_len != body_len + NSL_CRC_SIZE) {
        return NSL_ERR_LENGTH;
    }

    expected_crc = nsl_crc16_ccitt(in_buf, body_len);
    got_crc = (uint16_t)(((uint16_t)in_buf[body_len] << 8) | in_buf[body_len + 1U]);
    if (expected_crc != got_crc) {
        return NSL_ERR_CRC;
    }

    out_frame->msg_type = in_buf[3];
    out_frame->flags = in_buf[4];
    out_frame->seq = (uint16_t)(((uint16_t)in_buf[5] << 8) | in_buf[6]);
    out_frame->nonce = (uint16_t)(((uint16_t)in_buf[7] << 8) | in_buf[8]);
    out_frame->payload_len = payload_len;
    if (payload_len > 0U) {
        memcpy(out_frame->payload, &in_buf[NSL_HEADER_SIZE], payload_len);
    }
    return NSL_OK;
}

int nsl_manchester_encode(const uint8_t *in_buf, size_t in_len, uint8_t *out_syms, size_t out_cap) {
    size_t i;
    int b;
    uint16_t sym;

    if (in_buf == NULL || out_syms == NULL) {
        return NSL_ERR_ARG;
    }
    if (out_cap < in_len * 2U) {
        return NSL_ERR_LENGTH;
    }

    for (i = 0U; i < in_len; ++i) {
        sym = 0U;
        for (b = 7; b >= 0; --b) {
            uint8_t bit = (uint8_t)((in_buf[i] >> b) & 0x01U);
            /* IEEE 802.3 Manchester: 1 -> 10, 0 -> 01 */
            sym = (uint16_t)((sym << 2) | (bit ? 0x02U : 0x01U));
        }
        out_syms[i * 2U] = (uint8_t)(sym >> 8);
        out_syms[i * 2U + 1U] = (uint8_t)(sym & 0xFFU);
    }
    return (int)(in_len * 2U);
}
