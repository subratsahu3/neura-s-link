#ifndef NSL_PROTOCOL_H
#define NSL_PROTOCOL_H

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define NSL_MAGIC_0        0x4EU  /* 'N' */
#define NSL_MAGIC_1        0x53U  /* 'S' */
#define NSL_VERSION        0x01U
#define NSL_HEADER_SIZE    10U
#define NSL_CRC_SIZE       2U
#define NSL_MAX_PAYLOAD    128U
#define NSL_MAX_FRAME_SIZE (NSL_HEADER_SIZE + NSL_MAX_PAYLOAD + NSL_CRC_SIZE)

/* Message types */
typedef enum {
    NSL_MSG_HEARTBEAT   = 0x01,
    NSL_MSG_BIOMETRICS  = 0x02,
    NSL_MSG_GESTURE     = 0x03,
    NSL_MSG_VOICE_BURST      = 0x04,
    NSL_MSG_AI_PROMPT        = 0x05,
    NSL_MSG_FITNESS_SNAPSHOT = 0x06,
    NSL_MSG_VITALS_STREAM    = 0x07,
    NSL_MSG_AI_RESPONSE      = 0x10,
    NSL_MSG_HAPTIC_CMD       = 0x11,
    NSL_MSG_ACK              = 0x12,
    NSL_MSG_TIME_SYNC        = 0x13,
    NSL_MSG_WORKOUT_CMD      = 0x14,
    NSL_MSG_ERR_NACK         = 0x1F
} nsl_msg_type_t;

/* Transport bits in flags[1:0] */
typedef enum {
    NSL_TRANS_OPTICAL = 0x00,
    NSL_TRANS_BLE     = 0x01,
    NSL_TRANS_NFC     = 0x02,
    NSL_TRANS_AUTO    = 0x03
} nsl_transport_t;

#define NSL_FLAG_ACK_REQ   0x04U
#define NSL_FLAG_ENCRYPTED 0x08U
#define NSL_FLAG_LOW_POWER 0x10U

typedef enum {
    NSL_OK = 0,
    NSL_ERR_ARG = -1,
    NSL_ERR_LENGTH = -2,
    NSL_ERR_MAGIC = -3,
    NSL_ERR_VERSION = -4,
    NSL_ERR_CRC = -5
} nsl_status_t;

typedef struct {
    uint8_t msg_type;
    uint8_t flags;
    uint16_t seq;
    uint16_t nonce;
    uint8_t payload_len;
    uint8_t payload[NSL_MAX_PAYLOAD];
} nsl_frame_t;

uint16_t nsl_crc16_ccitt(const uint8_t *data, size_t len);

/* Encodes frame into out_buf (size >= NSL_HEADER_SIZE + payload_len + 2).
 * Returns encoded byte count on success, or negative nsl_status_t on error. */
int nsl_frame_encode(const nsl_frame_t *frame, uint8_t *out_buf, size_t out_cap);

/* Validates magic, version, length, and CRC-16, then decodes into out_frame. */
nsl_status_t nsl_frame_decode(const uint8_t *in_buf, size_t in_len, nsl_frame_t *out_frame);

/* Encodes raw bytes into IEEE 802.3 Manchester symbols (2 bits per input bit).
 * out_syms receives 2*in_len bytes (each byte holds 4 Manchester symbol pairs). */
int nsl_manchester_encode(const uint8_t *in_buf, size_t in_len, uint8_t *out_syms, size_t out_cap);

#ifdef __cplusplus
}
#endif

#endif /* NSL_PROTOCOL_H */
