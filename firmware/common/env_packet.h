#pragma once
#include <stdint.h>

// ESP32 little-endian, IEEE-754 floats. Only valid readings are sent.
#pragma pack(push, 1)
struct EnvPacket {
  uint8_t version;       // 1
  uint32_t seq;          // sequence within this boot
  float temperature;    // Celsius
  float humidity;       // %RH
  uint8_t alert;         // bit 0: hot, bit 1: humid; advisory, not a relay command
};
#pragma pack(pop)
static_assert(sizeof(float) == 4, "ESP-NOW requires 32-bit floats");
static_assert(sizeof(EnvPacket) == 14, "Do not silently change the wire format");
