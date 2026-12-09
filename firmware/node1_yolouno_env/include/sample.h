#pragma once
#include <cmath>
#include <cstdio>
#include "env_packet.h"

struct Sample {
  EnvPacket packet{};
  uint32_t sampledAtMs = 0;
  bool valid = false;
  int sensorError = 0;
};

inline bool validReading(float t, float h) {
  return std::isfinite(t) && std::isfinite(h) && t >= -40.0f && t <= 80.0f &&
         h >= 0.0f && h <= 100.0f;
}

inline bool isFresh(const Sample &sample, uint32_t now, uint32_t maxAgeMs) {
  return static_cast<uint32_t>(now - sample.sampledAtMs) <= maxAgeMs;
}

// Omit numeric readings on failure: never upload stale/NaN values as current.
inline bool encodeTelemetry(const Sample &sample, uint32_t bootId,
                            uint32_t now, char *out, size_t size) {
  const uint32_t age = now - sample.sampledAtMs;  // wrap-safe uptime duration
  int count;
  if (sample.valid) {
    count = std::snprintf(out, size,
        "{\"sample_id\":\"%08lx-%lu\",\"seq\":%lu,\"sampled_at_ms\":%lu,"
        "\"age_ms\":%lu,\"sensor_ok\":true,\"temperature\":%.2f,\"humidity\":%.2f,\"alert\":%u}",
        (unsigned long)bootId, (unsigned long)sample.packet.seq,
        (unsigned long)sample.packet.seq, (unsigned long)sample.sampledAtMs,
        (unsigned long)age, sample.packet.temperature, sample.packet.humidity,
        sample.packet.alert);
  } else {
    count = std::snprintf(out, size,
        "{\"sample_id\":\"%08lx-%lu\",\"seq\":%lu,\"sampled_at_ms\":%lu,"
        "\"age_ms\":%lu,\"sensor_ok\":false,\"sensor_error\":%d}",
        (unsigned long)bootId, (unsigned long)sample.packet.seq,
        (unsigned long)sample.packet.seq, (unsigned long)sample.sampledAtMs,
        (unsigned long)age, sample.sensorError);
  }
  return count > 0 && static_cast<size_t>(count) < size;
}
